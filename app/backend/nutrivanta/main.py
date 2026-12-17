"""HTTP API and static file server. Nothing a user types is logged. The only thing stored is the food profile
a person chooses to save (profiles.py)."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .answer import ask
from .chat_sessions import SessionStore
from .composition import Composition
from .corpus import Corpus
from .foods import Explorer
from .hybrid import VectorIndex
from .library import RecipeLibrary, rag_notes_for
from .llm import Provider, provider_from_env
from .assessment import assess
from .personal import Person
from .planner import compare, Planner
from .profiles import (HEALTH_FLAGS, MAX_ITEMS, ProfileStore, Rejected, blocked, clean_foods, clean_name, conflicts,
                       keto_blocked, notices, plan_arguments)
from .quality import KETO_SHARE, KETO_SOURCE, fits

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=300)
    session_id: str | None = None
    reset_session: bool = False


class FilterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    excluded: list[str] = Field(default_factory=list, max_length=60)


class LibraryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str = Field(default="", max_length=80)
    cuisine: str = Field(default="", max_length=40)
    meal: str = Field(default="", max_length=40)
    diet: Literal["", "vegetarian", "vegan", "eggs", "non-vegetarian"] = ""
    tag: str = Field(default="", max_length=60)
    exclude: str = Field(default="", max_length=120)
    photo_only: bool = False
    quick: bool = False
    everyday: bool = False
    nutrition: bool = False
    quality: Literal["", "everyday", "considerations", "occasional", "insufficient"] = ""
    highlight: Literal["", "High protein", "High fibre"] = ""
    keto: Literal["", "compatible", "candidate"] = ""
    page: int = Field(default=1, ge=1, le=1000)


Slot = Literal["breakfast", "lunch", "snack", "dinner"]
RecipeId = Annotated[str, Field(max_length=20)]
Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    diet: Literal["vegetarian", "vegan", "non-vegetarian"] = "vegetarian"
    eggs: bool = False
    cuisines: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=12)
    excluded: str = Field(default="", max_length=200)
    likes: str = Field(default="", max_length=120)
    have: str = Field(default="", max_length=200)
    max_minutes: int = Field(default=0, ge=0, le=600)
    everyday: bool = True
    keto: bool = False
    make_ahead: bool = False
    times: dict[Slot, Clock] = Field(default_factory=dict)
    keep: dict[Slot, RecipeId] = Field(default_factory=dict)
    swap: Slot | None = None
    to: RecipeId | None = None
    shown: list[RecipeId] = Field(default_factory=list, max_length=200)
    variation: int = Field(default=0, ge=0, le=10000)
    slots: list[Slot] = Field(default_factory=lambda: ["breakfast", "lunch", "snack", "dinner"], min_length=1, max_length=4)


Food = Annotated[str, Field(max_length=60)]
FoodList = Annotated[list[Food], Field(max_length=MAX_ITEMS)]
COOKIE = "nv_profile"


Answer = Literal["yes", "no", "unknown", "not_asked"]


class HealthBody(BaseModel):
    """Yes/no answers only. No names of conditions or medicines are accepted."""
    model_config = ConfigDict(extra="forbid")
    allergy: Answer = "not_asked"
    intolerance: Answer = "not_asked"
    condition: Answer = "not_asked"
    medication: Answer = "not_asked"
    pregnancy: Answer = "not_asked"
    diabetes: Answer = "not_asked"
    kidney: Answer = "not_asked"
    eating_disorder: Answer = "not_asked"


assert tuple(HealthBody.model_fields) == HEALTH_FLAGS


class ProfileBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(default="", max_length=60)
    diet: Literal["vegetarian", "vegan", "non-vegetarian"] = "vegetarian"
    eggs: bool = False
    age: int | None = Field(default=None, ge=18, le=120)
    sex: Literal["", "female", "male"] = ""
    height_cm: float | None = Field(default=None, ge=120, le=230)
    weight_kg: float | None = Field(default=None, ge=30, le=300)
    target_kg: float | None = Field(default=None, ge=30, le=300)
    goal: Literal["", "loss", "gain", "maintain"] = ""
    activity: Literal["", "sedentary", "light", "moderate", "active", "very_active"] = ""
    clinician_kcal: int | None = Field(default=None, ge=1000, le=4500)
    keto: bool = False
    make_ahead: bool = False
    pantry: FoodList = Field(default_factory=list)
    health: HealthBody = Field(default_factory=HealthBody)
    everyday: bool = True
    max_minutes: Literal[0, 30, 60] = 0
    no_exclusions: bool = False
    cuisines: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=12)
    favourite_foods: FoodList = Field(default_factory=list)
    favourite_dishes: list[RecipeId] = Field(default_factory=list, max_length=MAX_ITEMS)
    dislikes: FoodList = Field(default_factory=list)
    exclusions: FoodList = Field(default_factory=list)
    times: dict[Slot, Clock] = Field(default_factory=dict)
    slots: list[Slot] = Field(default_factory=lambda: ["breakfast", "lunch", "snack", "dinner"], min_length=1, max_length=4)


class SwapRequest(FilterRequest):
    current: str = Field(max_length=20)


def create_app(corpus: Corpus | None = None, explorer: Explorer | None = None,
               provider: Provider | None = None, composition: Composition | None = None,
               vector_index: VectorIndex | None = None, profiles: ProfileStore | None = None) -> FastAPI:
    corpus = corpus or Corpus()
    composition = composition or Composition()
    index = vector_index if vector_index is not None else (VectorIndex.from_cache(corpus) if os.environ.get("NUTRIVANTA_HYBRID", "1") == "1" else None)
    explorer = explorer or Explorer()
    library = RecipeLibrary()
    library.add_estimates(composition)
    explorer.library = library
    planner = Planner(library)
    profiles = profiles or ProfileStore()
    provider = provider or provider_from_env()
    app = FastAPI(title="NutriVanta V1", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, __: RequestValidationError):
        # The default handler echoes the submitted input back; this one does not.
        hint = " Questions must be 3 to 300 characters." if request.url.path == "/api/ask" else ""
        return JSONResponse({"message": f"That request wasn't valid.{hint}"}, 422)

    @app.exception_handler(sqlite3.Error)
    async def database(_: Request, __: sqlite3.Error):
        return JSONResponse({"message": "Your saved profile couldn't be read or written, so nothing was changed or "
                                        "planned. Please retry."}, 503)

    @app.exception_handler(HTTPException)
    async def refused(_: Request, error: HTTPException):
        return JSONResponse({"message": error.detail}, error.status_code)

    def saved(request: Request) -> dict | None:
        token = request.cookies.get(COOKIE)
        return profiles.load(token) if token else None

    def permitted(profile: dict | None) -> set[str] | None:
        """The recipes a saved profile leaves in; None when nothing is saved."""
        return None if profile is None else planner.allowed(profile["diet"], profile["eggs"], profile["exclusions"])

    def person(profile: dict | None) -> Person | None:
        return None if profile is None else Person(profile["diet"], profile["eggs"], profile["exclusions"], permitted(profile))

    def screened(result: dict, who: Person | None) -> dict:
        """The demonstration dishes a saved profile rules out move to the removed list, with the reason."""
        if who is None:
            return result
        eligible, removed = [], list(result["removed"])
        for dish in result["eligible"]:
            why = [r for name in (dish["name"], *dish["ingredients"]) for r in who.reasons(name)]
            (removed.append({**dish, "reasons": list(dict.fromkeys(why))}) if why else eligible.append(dish))
        return {**result, "eligible": eligible, "removed": removed}

    sessions = SessionStore()

    @app.post("/api/ask")
    def post_ask(body: AskRequest, request: Request):
        q = body.question.strip()
        if body.reset_session and body.session_id:
            sessions.reset(body.session_id)
        prev = sessions.last_question(body.session_id)
        res = ask(corpus, provider, q, composition, explorer, index, person(saved(request)), previous_question=prev)
        calcs = res.get("calculations") or []
        summary = calcs[0].get("title", "") if calcs else res.get("status", "")
        sessions.append(body.session_id, q, summary)
        return res

    @app.post("/api/explore")
    def post_explore(body: FilterRequest, request: Request):
        try:
            return screened(explorer.filter(body.excluded), person(saved(request)))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.post("/api/swap")
    def post_swap(body: SwapRequest, request: Request):
        try:
            result = explorer.swap(body.excluded, body.current)
            if who := person(saved(request)):
                result = screened(result, who)
                ids = [d["recipe_id"] for d in result["eligible"]]
                after = [i for i in ids if i > body.current] + [i for i in ids if i < body.current]
                result["selected"] = next((d for d in result["eligible"] if after and d["recipe_id"] == after[0]), None)
                result["message"] = None if result["selected"] else "No other dish passes your saved choices and exclusions."
            return result
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.post("/api/library")
    def post_library(body: LibraryRequest, request: Request):
        profile, filters = saved(request), body.model_dump()
        allowed = permitted(profile)
        return {**library.search(**filters, allowed=allowed),
                "hidden_by_profile": 0 if allowed is None else len(library.recipes) - len(allowed)}

    @app.get("/api/library/options")
    def get_library_options(request: Request, diet: str = ""):
        return library.options(diet, permitted(saved(request)))

    @app.get("/api/library/{recipe_id}")
    def get_library_recipe(recipe_id: str, request: Request):
        profile = saved(request)
        detail = library.detail(recipe_id, composition, permitted(profile))
        if detail is None:
            raise HTTPException(404, "That recipe does not exist.")
        detail["unsuitable"] = []
        if profile:
            detail["unsuitable"] = planner.restrictions(recipe_id, profile["diet"], profile["eggs"], profile["exclusions"])
        detail["rag_notes"] = rag_notes_for(corpus, detail)
        return detail

    @app.get("/api/keto")
    def get_keto(request: Request):
        profile = saved(request)
        allowed = permitted(profile)
        categories: dict[str, list[dict]] = {"vegetarian": [], "egg": [], "non_vegetarian": []}
        compatible_count = 0
        for rid in library.order:
            if allowed is not None and rid not in allowed:
                continue
            r = library.recipes[rid]
            if set(r["meals"]) & {"Dessert", "Drink", "Sauce or dip"}:
                continue
            e = library.estimates.get(rid)
            if not e or not e["available"] or e["basis"] != "serving":
                continue
            share = e["carbs"]["energy_share"]
            if share is None or share > KETO_SHARE:
                continue
            if r["_keto"] == "compatible":
                compatible_count += 1
            item = {**library.card(r), "keto_detail": library.keto_detail(r)}
            if fits(r, "vegetarian", False):
                categories["vegetarian"].append(item)
            elif fits(r, "vegetarian", True):
                categories["egg"].append(item)
            else:
                categories["non_vegetarian"].append(item)
        return {
            "categories": categories,
            "compatible_count": compatible_count,
            "hidden_by_profile": 0 if allowed is None else len(library.recipes) - len(allowed),
            "limits": {"keto_share": KETO_SHARE, "source": KETO_SOURCE},
        }

    def planning(body: PlanRequest, request: Request):
        """The planner's arguments with the saved profile applied, or a refusal. Shared by the day and the week."""
        arguments = body.model_dump()
        profile = None
        if token := request.cookies.get(COOKIE):
            profile = profiles.load(token)
            if profile is None:  # planning now would silently drop the person's exclusions
                raise HTTPException(409, "Your saved profile couldn't be found, so no day was planned. "
                                         "Open Profile to set it up again.")
            if reason := blocked(profile):
                raise HTTPException(409, reason)
            arguments = plan_arguments(profile, arguments, body.model_fields_set)
        if arguments["keto"] and (reason := keto_blocked(profile)):
            raise HTTPException(409, reason)
        assessment = None if profile is None else assess(profile)
        shared = {"assessment": assessment, "applied": None if profile is None else {
            "exclusions": profile["exclusions"], "dislikes": profile["dislikes"], "diet": profile["diet"]},
            "notices": ["Food allergies and intolerances have not been asked, so none are assumed to be absent."]
            if profile is None else notices(profile)}
        target = assessment and assessment["target"]
        arguments["target"] = target and sum(target) / 2
        return arguments, target, shared

    def judged(result: dict, target: list[int] | None) -> dict:
        if result["day_totals"]:
            result["day_totals"]["comparison"] = compare(result["day_totals"], target)
        return result

    @app.post("/api/plan")
    def post_plan(body: PlanRequest, request: Request):
        arguments, target, shared = planning(body, request)
        return {**judged(planner.plan(**arguments), target), **shared}

    @app.post("/api/week")
    def post_week(body: PlanRequest, request: Request):
        arguments, target, shared = planning(body, request)
        for key in ("keep", "swap", "to", "shown"):
            arguments.pop(key, None)
        days = [judged(day, target) for day in planner.week(**arguments)]
        keto_week = None
        if arguments["keto"]:
            keto_days = [d["day_totals"].get("keto") for d in days if d["day_totals"]]
            complete_week = len(days) == 7 and len(keto_days) == 7 and all(k and k["status"] == "complete_ketogenic" for k in keto_days)
            keto_week = {
                "complete": complete_week,
                "status": "complete_ketogenic_week" if complete_week else "candidate_or_incomplete_week",
                "days_complete": sum(1 for k in keto_days if k and k["status"] == "complete_ketogenic"),
                "days_candidate": sum(1 for k in keto_days if k and k["status"] == "candidate_plan"),
            }
        return {"days": [{"meals": d["meals"], "day_totals": d["day_totals"]} for d in days],
                "exclusions": days[0]["exclusions"] if days else [], "keto_week": keto_week, **shared}

    def described(profile: dict) -> dict:
        dishes = [{"id": i, "title": library.recipes[i]["title"] if i in library.recipes else "No longer in the library"}
                  for i in profile["favourite_dishes"]]
        return {"profile": {**profile, "favourite_dishes": dishes}, "missing": False, "notices": notices(profile),
                "conflicts": conflicts(profile, planner), "assessment": assess(profile)}

    @app.get("/api/profile")
    def get_profile(request: Request):
        token = request.cookies.get(COOKIE)
        profile = profiles.load(token) if token else None
        if profile is None:
            return {"profile": None, "missing": bool(token), "conflicts": [], "notices": []}
        return described(profile)

    @app.put("/api/profile")
    def put_profile(body: ProfileBody, request: Request, response: Response):
        data = body.model_dump()
        try:
            data["display_name"] = clean_name(data["display_name"])
            for field in ("favourite_foods", "dislikes", "exclusions", "pantry"):
                data[field] = clean_foods(data[field])
        except Rejected as error:
            raise HTTPException(422, str(error)) from error
        known = {c["name"] for c in library.options()["cuisines"]}
        if not set(data["cuisines"]) <= known or not set(data["favourite_dishes"]) <= set(library.recipes):
            raise HTTPException(422, "That cuisine or dish is not in the recipe library.")
        for field in ("cuisines", "favourite_dishes", "slots"):
            data[field] = list(dict.fromkeys(data[field]))
        data["no_exclusions"] = data["no_exclusions"] and not data["exclusions"]
        data["eggs"] = data["eggs"] and data["diet"] != "vegan"
        token = profiles.save(request.cookies.get(COOKIE), data)
        response.set_cookie(COOKIE, token, max_age=365 * 24 * 3600, httponly=True, samesite="strict", path="/")
        return described(profiles.load(token))

    @app.delete("/api/profile")
    def delete_profile(request: Request, response: Response):
        if token := request.cookies.get(COOKIE):
            profiles.delete(token)
        response.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict")
        return {"profile": None, "missing": False, "conflicts": [], "notices": []}

    @app.get("/recipe-images/{name}")
    def get_recipe_image(name: str):
        target = (library.images / name).resolve()
        if not (target.is_file() and target.is_relative_to(library.images.resolve())):
            raise HTTPException(404, "Not found")
        return FileResponse(target)

    @app.get("/api/ingredients")
    def get_ingredients():
        return explorer.ingredient_options()

    @app.get("/api/recipes/{recipe_id}")
    def get_recipe(recipe_id: str):
        detail = explorer.detail(recipe_id)
        if detail is None:
            raise HTTPException(404, "That dish does not exist.")
        return detail

    @app.get("/api/about")
    def get_about():
        ready, note = provider.status()
        counts: dict[str, int] = {}
        for chunk in corpus.chunks.values():
            counts[chunk["source_id"]] = counts.get(chunk["source_id"], 0) + 1
        return {
            "model": {"provider": provider.name, "model": provider.model, "ready": ready, "note": note},
            "sources": [{**s, "passages": counts.get(sid, 0)} for sid, s in corpus.sources.items()],
            "excluded_sources": corpus.excluded,
            "passages_searchable": len(corpus.chunks),
            "passages_not_citable": corpus.not_citable,
            "passages_held_superseded": corpus.held_superseded,
            "recipes": len(explorer.recipes),
            "retrieval": "keyword + meaning (hybrid)" if index is not None else "keyword only",
            "composition_foods": len(composition.foods),
            "ingredient_records": len(library.ingredients_db.records),
            "excluded_proxies": len(library.ingredients_db.excluded_proxies),
        }

    @app.get("/{path:path}")
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        target = (DIST / path).resolve()
        if path and target.is_file() and target.is_relative_to(DIST.resolve()):
            return FileResponse(target)
        if not (DIST / "index.html").is_file():
            return JSONResponse({"message": "The web app is not built. Run: npm run build"}, 503)
        return FileResponse(DIST / "index.html")

    return app
