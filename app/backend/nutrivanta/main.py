"""HTTP API and static file server. Nothing a user types is logged. The only thing stored is the food profile
a person chooses to save (profiles.py)."""
from __future__ import annotations

import copy
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .accounts import AccountStore, Refused as AccountRefused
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
from .profiles import (region_notes, HEALTH_FLAGS, MAX_ITEMS, ProfileStore, Rejected, blocked, clean_foods, clean_place, clean_name, conflicts,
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
    shuffle: str = Field(default="", max_length=40, pattern=r"^[A-Za-z0-9]*$")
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


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(max_length=40)
    password: str = Field(max_length=128)
    name: str = Field(default="", max_length=60)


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
    location: str = Field(default="", max_length=60)
    regions: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=12)
    excluded_cuisines: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=12)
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


from . import dietitian_qa
from .orchestrator import respond as orchestrate
from .dietitian import (PORTION_STEPS, _meal as dietitian_meal, add_event, confirm as confirm_memory, edit_memory, forget as forget_memory, memory_arguments, memory_of, dish_counts, DietitianStore, add_weight, adjust as dietitian_adjust, approve, build_assessment,
                        extract_details, fill_missing, new_plan, options as dietitian_options, parse_intent, profile_signature,
                        progress, record as record_meal, today_index, _meal as plan_meal)

def create_app(corpus: Corpus | None = None, explorer: Explorer | None = None,
               provider: Provider | None = None, composition: Composition | None = None,
               vector_index: VectorIndex | None = None, profiles: ProfileStore | None = None,
               conversational: bool | None = None) -> FastAPI:
    corpus = corpus or Corpus()
    composition = composition or Composition()
    index = vector_index if vector_index is not None else (VectorIndex.from_cache(corpus) if os.environ.get("NUTRIVANTA_HYBRID", "1") == "1" else None)
    explorer = explorer or Explorer()
    library = RecipeLibrary()
    library.add_estimates(composition)
    explorer.library = library
    planner = Planner(library)
    profiles = profiles or ProfileStore()
    accounts = AccountStore(profiles.path.parent / "accounts.sqlite3")
    dietitian_store = DietitianStore(profiles.path.parent / "dietitian.sqlite3")
    provider = provider or provider_from_env()
    # One router call and tools, or (switched off, or no model) the fixed patterns. Tests that pin those patterns switch it off.
    conversational = os.environ.get("NUTRIVANTA_ORCHESTRATOR", "1") == "1" if conversational is None else conversational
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

    @app.get("/api/library/featured")
    def get_library_featured(request: Request):
        return {"recipes": library.featured(permitted(saved(request)))}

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
            if r.get("keto_class") == "portion_dependent":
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
        arguments["target_range"] = target
        arguments["protein_target"] = assessment and assessment.get("protein_g")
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
            # A signed-in account that has not saved yet is not a lost profile; only an anonymous token that vanished is.
            return {"profile": None, "missing": bool(token) and accounts.who(token) is None, "conflicts": [], "notices": []}
        return described(profile)

    @app.put("/api/profile")
    def put_profile(body: ProfileBody, request: Request, response: Response):
        data = body.model_dump()
        try:
            data["display_name"] = clean_name(data["display_name"])
            data["location"] = clean_place(data["location"])
            data["regions"] = list(dict.fromkeys(clean_place(x) for x in data["regions"] if x.strip()))
            for field in ("favourite_foods", "dislikes", "exclusions", "pantry"):
                data[field] = clean_foods(data[field])
        except Rejected as error:
            raise HTTPException(422, str(error)) from error
        known = {c["name"] for c in library.options()["cuisines"]}
        if not set(data["cuisines"]) <= known or not set(data["favourite_dishes"]) <= set(library.recipes):
            raise HTTPException(422, "That cuisine or dish is not in the recipe library.")
        if not set(data["excluded_cuisines"]) <= known or set(data["excluded_cuisines"]) & set(data["cuisines"]):
            raise HTTPException(422, "Excluded cuisines must be library cuisines and cannot also be preferred.")
        data["excluded_cuisines"] = list(dict.fromkeys(data["excluded_cuisines"]))
        for field in ("cuisines", "favourite_dishes", "slots"):
            data[field] = list(dict.fromkeys(data[field]))
        data["no_exclusions"] = data["no_exclusions"] and not data["exclusions"]
        data["eggs"] = data["eggs"] and data["diet"] != "vegan"
        before = request.cookies.get(COOKIE)
        token = profiles.save(before, data)
        response.set_cookie(COOKIE, token, max_age=365 * 24 * 3600, httponly=True, samesite="strict", path="/")
        saved_profile = profiles.load(token)
        accounts.rebind(before, token)
        dietitian_store.adopt(before, token)
        dietitian_store.adopt(request.cookies.get("nv_dietitian"), token)
        dietitian_store.mark_profile_changed(token, profile_signature(saved_profile))
        return described(saved_profile)

    @app.delete("/api/profile")
    def delete_profile(request: Request, response: Response):
        if token := request.cookies.get(COOKIE):
            profiles.delete(token)
        for name in (COOKIE, "nv_dietitian"):
            dietitian_store.delete(request.cookies.get(name))
        response.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict")
        response.delete_cookie("nv_dietitian", path="/", httponly=True, samesite="strict")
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

    # ---- sign-in: each account has its own profile and records ---------------------------------------------------------
    def start_session(response: Response, token: str) -> None:
        response.set_cookie(COOKIE, token, max_age=365 * 24 * 3600, httponly=True, samesite="strict", path="/")
        response.delete_cookie("nv_dietitian", path="/", httponly=True, samesite="strict")

    @app.post("/api/auth/register")
    def auth_register(body: Credentials, response: Response):
        try:
            user, token = accounts.register(body.username, body.password, body.name)
        except AccountRefused as error:
            raise HTTPException(422, str(error)) from error
        start_session(response, token)
        return {"authenticated": True, "username": user, "name": body.name.strip()}

    @app.post("/api/auth/login")
    def auth_login(body: Credentials, response: Response):
        try:
            user, name, token = accounts.login(body.username, body.password)
        except AccountRefused as error:
            raise HTTPException(429 if "Too many" in str(error) else 401, str(error)) from error
        start_session(response, token)
        return {"authenticated": True, "username": user, "name": name}

    @app.post("/api/auth/logout")
    def auth_logout(response: Response):
        for name in (COOKIE, "nv_dietitian"):
            response.delete_cookie(name, path="/", httponly=True, samesite="strict")
        return {"authenticated": False}

    @app.get("/api/auth/me")
    def auth_me(request: Request):
        who = accounts.who(request.cookies.get(COOKIE))
        return {"authenticated": who is not None, "username": who[0] if who else None, "name": who[1] if who else None}

    # ---- AI Dietitian: one saved profile, one assessment, one plan, one record of what was eaten ------------------------
    def dietitian_token(request: Request, response: Response | None = None) -> str:
        tok = request.cookies.get(COOKIE) or request.cookies.get("nv_dietitian")
        if not tok:
            tok = dietitian_store.new_token()
            if response is not None:
                response.set_cookie("nv_dietitian", tok, max_age=365 * 24 * 3600, httponly=True, samesite="strict", path="/")
        return tok

    def refused_value(error: ValueError) -> HTTPException:
        return HTTPException(422, str(error))

    def dietitian_context(request: Request, response: Response) -> tuple[str, dict | None, dict]:
        tok = dietitian_token(request, response)
        return tok, saved(request), dietitian_store.load(tok)

    def opening_text(profile: dict | None, assessment: dict) -> str:
        who = f"Hello{', ' + profile['display_name'] if profile and profile['display_name'] else ''}. "
        base = who + "I am an AI assistant, not a human dietitian or a doctor. I work from your saved profile and fixed calculations, and I can answer food questions from the library."
        if not profile:
            return base + " I don't have a profile for you yet: please set one up in My Profile first, then I can estimate your needs and plan your week."
        known = [f"{profile['diet']}{' with egg' if profile['eggs'] else ''}"]
        if profile["location"]:
            known.append(f"based in {profile['location']}")
        if profile["goal"]:
            known.append({"loss": "wanting to lose weight", "gain": "wanting to gain weight", "maintain": "keeping your weight"}[profile["goal"]])
        if profile["exclusions"]:
            known.append(f"never including {', '.join(profile['exclusions'])}")
        base += f" I already have: {'; '.join(known)}."
        if assessment["status"] == "needs_input":
            base += f" To estimate your energy needs I still need: {', '.join(assessment['missing'])}. Tell me here in your own words or add them in My Profile."
        return base

    def dietitian_summary(profile: dict | None, assessment: dict) -> dict:
        return {"has_profile": profile is not None, "name": profile["display_name"] if profile else "",
                "diet": profile["diet"] if profile else None, "eggs": profile["eggs"] if profile else None,
                "goal": profile["goal"] if profile else None, "location": profile["location"] if profile else "",
                "exclusions": profile["exclusions"] if profile else [], "cuisines": profile["cuisines"] if profile else [],
                "regions": profile["regions"] if profile else [], "excluded_cuisines": profile["excluded_cuisines"] if profile else [],
                "missing_fields": assessment["missing"] if assessment["status"] == "needs_input" else [],
                "region_notes": region_notes(profile, planner) if profile else []}

    @app.get("/api/dietitian/state")
    def get_dietitian_state(request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        assessment = build_assessment(profile)
        signature = profile_signature(profile)
        return {**state, "assessment": assessment, "assessment_reviewed": state["assessment_reviewed"] == signature,
                "opening": opening_text(profile, assessment), "profile_summary": dietitian_summary(profile, assessment),
                "today_index": today_index(state["plan_approved"]), "progress": progress(state)}

    @app.post("/api/dietitian/assess")
    def post_dietitian_assess(request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        if profile is None:
            raise HTTPException(409, "Set up your profile first: the assessment is calculated from it.")
        assessment = build_assessment(profile)
        state["assessment_reviewed"], state["needs_reassessment"] = profile_signature(profile), False
        dietitian_store.save(tok, state)
        return {"assessment": assessment, "assessment_reviewed": True}

    def draft_week(request: Request, state: dict) -> dict:
        profile = saved(request)
        if profile is None:
            raise HTTPException(409, "Set up your profile first: the plan is built from it.")
        arguments, target, shared = planning(PlanRequest(), request)
        remembered = memory_arguments(state)  # confirmed preferences and what happened to earlier plans
        arguments["dislikes"] = [*(arguments.get("dislikes") or []), *remembered["dislikes"]]
        arguments["favourites"] = [*(arguments.get("favourites") or []), *remembered["favourites"]]
        arguments["history"], arguments["excluded_ids"] = remembered["history"], remembered["excluded_ids"]
        # Each draft is a new, numbered one. It avoids the dishes of the last drafts where other eligible dishes exist, so pressing
        # "draft again" gives a different week, not the same one. The approved plan is never touched here.
        avoid: dict[str, int] = {}
        for earlier in state["draft_history"][-3:]:
            for family, n in earlier.items():
                avoid[family] = avoid.get(family, 0) + n
        runs = state["plan_runs"] + 1
        plan = new_plan(planner, arguments, target, avoid=avoid, variation=runs * 7)
        plan["notices"] = shared["notices"] + region_notes(profile, planner)
        previous = {m["recipe"]["id"] for d in (state["plan_draft"] or {}).get("days", []) for m in d["meals"] if m["recipe"]}
        now = {m["recipe"]["id"] for d in plan["days"] for m in d["meals"] if m["recipe"]}
        if previous:
            prefs = planner.preferences(**{k: v for k, v in plan["arguments"].items() if k not in ("times", "slots", "variation")})
            eligible = {s: len({planner.family(planner.library.recipes[r]) for r in planner.ranked(s, prefs, [], {})}) for s in ("lunch", "dinner")}
            plan["variety"] = {"new_dishes": len(now - previous), "kept_dishes": len(now & previous), "eligible_lunch": eligible["lunch"], "eligible_dinner": eligible["dinner"]}
            earlier = {family for h in state["draft_history"] for family in h}
            fresh = {planner.family(planner.library.recipes[r]) for r in now} - earlier
            main = lambda days: {m["recipe"]["id"] for d in days for m in d["meals"] if m["recipe"] and m["slot"] in ("lunch", "dinner")}
            main_now, main_before = main(plan["days"]), main((state["plan_draft"] or {}).get("days", []))
            if len(main_now - main_before) < 3 or (len(state["draft_history"]) >= 2 and len(fresh) < 3):
                plan["notices"].append(f"Only {eligible['lunch']} lunch and {eligible['dinner']} dinner dishes in the library fit your choices, so this draft reuses most "
                                       "of the previous dishes in a different order. I do not add dishes that break your choices or invent new ones.")
        state["draft_history"] = [*state["draft_history"][-2:], dish_counts(planner, plan)]
        state["plan_runs"], state["plan_draft"], state["needs_reassessment"], state["pending"], state["focus"] = runs, plan, False, None, None
        return plan

    @app.post("/api/dietitian/plan")
    def post_dietitian_plan(request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        plan = draft_week(request, state)
        dietitian_store.save(tok, state)
        return {"plan": plan}

    @app.post("/api/dietitian/focus")
    def post_dietitian_focus(body: dict, request: Request, response: Response):
        """The person picked a meal to talk about ("Ask why" on a meal card): later questions about "this" mean it."""
        tok, profile, state = dietitian_context(request, response)
        meal = dietitian_qa.find_meal(dietitian_qa.current_plan(state), int(body.get("day_index", -1)), str(body.get("slot")))
        if not meal or not meal["recipe"]:
            raise HTTPException(404, "That meal is not in your plan.")
        dietitian_qa.set_focus(state, int(body["day_index"]), meal)
        state["pending"] = None
        dietitian_store.save(tok, state)
        return {"focus": state["focus"]}

    @app.get("/api/dietitian/plan/options")
    def get_dietitian_options(request: Request, response: Response, day_index: int, slot: str):
        tok, profile, state = dietitian_context(request, response)
        if not state["plan_draft"]:
            raise HTTPException(404, "No meal plan found to adjust.")
        try:
            return {"options": dietitian_options(planner, state["plan_draft"], {"day_index": day_index, "slot": slot})}
        except ValueError as error:
            raise refused_value(error) from error

    @app.post("/api/dietitian/plan/adjust")
    def post_dietitian_adjust(body: dict, request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        action = body.get("action")
        try:
            if action == "approve_plan":
                return_plan = approve(state)
            elif action == "restore_approved":
                if not state["plan_approved"]:
                    raise ValueError("No approved plan to restore.")
                state["plan_draft"] = copy.deepcopy(state["plan_approved"])
                state["plan_draft"]["status"] = "draft"
                return_plan = state["plan_draft"]
            else:
                if not state["plan_draft"]:
                    raise HTTPException(404, "No meal plan found to adjust.")
                old = None
                if action == "replace":
                    try:
                        old = (dietitian_meal(state["plan_draft"], body)[1]["recipe"] or {}).get("id")
                    except ValueError:
                        old = None
                return_plan = dietitian_adjust(planner, state["plan_draft"], body)
                if old and old != body.get("recipe_id"):  # a dish swapped out is a rejection: it tilts the next draft, it is not a saved preference
                    add_event(state, "swapped_out", old, body.get("slot"), None, body.get("day_index"))
        except ValueError as error:
            raise refused_value(error) from error
        dietitian_store.save(tok, state)
        return {"plan": return_plan, "plan_draft": state["plan_draft"], "plan_approved": state["plan_approved"]}

    @app.post("/api/dietitian/log")
    def post_dietitian_log(body: dict, request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        try:
            entry = record_meal(planner, state, body)
        except ValueError as error:
            raise refused_value(error) from error
        dietitian_store.save(tok, state)
        return {"entry": entry, "progress": progress(state)}

    @app.post("/api/dietitian/weight")
    def post_dietitian_weight(body: dict, request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        try:
            add_weight(state, body.get("kg"))
        except ValueError as error:
            raise refused_value(error) from error
        dietitian_store.save(tok, state)
        return {"progress": progress(state)}

    @app.get("/api/dietitian/progress")
    def get_dietitian_progress(request: Request, response: Response):
        return progress(dietitian_context(request, response)[2])

    def memory_view(state: dict) -> dict:
        memory = memory_of(state)
        return {"confirmed": memory["confirmed"], "suggestions": memory["suggestions"],
                "note": "Only what you confirmed shapes later plans. Skips and swaps tilt a draft a little but are never saved as preferences."}

    @app.get("/api/dietitian/memory")
    def get_dietitian_memory(request: Request, response: Response):
        return memory_view(dietitian_context(request, response)[2])

    @app.post("/api/dietitian/memory/{item_id}/confirm")
    def post_dietitian_memory_confirm(item_id: str, request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        try:
            confirm_memory(state, item_id)
        except ValueError as error:
            raise HTTPException(404, str(error)) from error
        dietitian_store.save(tok, state)
        return memory_view(state)

    @app.patch("/api/dietitian/memory/{item_id}")
    def patch_dietitian_memory(item_id: str, body: dict, request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        try:
            edit_memory(state, item_id, body.get("value"))
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        dietitian_store.save(tok, state)
        return memory_view(state)

    @app.delete("/api/dietitian/memory/{item_id}")
    def delete_dietitian_memory(item_id: str, request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        try:
            forget_memory(state, item_id)
        except ValueError as error:
            raise HTTPException(404, str(error)) from error
        dietitian_store.save(tok, state)
        return memory_view(state)

    @app.delete("/api/dietitian/state")
    def delete_dietitian_state(request: Request, response: Response):
        for name in (COOKIE, "nv_dietitian"):
            dietitian_store.delete(request.cookies.get(name))
        return {"cleared": True}

    def chat_reply(message: str, request: Request, state: dict, tok: str) -> tuple[str, list[dict]]:
        """What the dietitian says to one message. Details are read by fixed patterns, plan requests are carried out on the
        draft plan, and anything else is a food question answered by the same code as Ask."""
        profile, parts, blocks = saved(request), [], []
        found, intent = extract_details(message), parse_intent(message)
        if found and profile is None:
            parts.append("I can't save those details without a profile. Please set one up in My Profile, then tell me again.")
        elif found:
            updates, applied, skipped = fill_missing(profile, found)
            if updates:
                profiles.save(request.cookies.get(COOKIE), {**profile, **updates})
                profile = saved(request)
                dietitian_store.mark_profile_changed(tok, profile_signature(profile))
                parts.append(f"I've added to your profile: {'; '.join(applied)}.")
            if skipped:
                parts.append("I did not use some of what you said: " + "; ".join(skipped) + ".")
            if updates or skipped:
                assessment = build_assessment(profile)
                if assessment["status"] == "needs_input":
                    parts.append(f"I still need: {', '.join(assessment['missing'])}.")
                elif assessment["target"]:
                    low, high = assessment["target"]
                    parts.append(f"With that, your estimated energy target is about {low if low == high else f'{low} to {high}'} kcal a day "
                                 "(an estimate). Check the assessment on this page and press 'Use this assessment' if it looks right.")
                else:
                    parts.append(" ".join(assessment["reasons"]) or "I can't give a calorie figure for your profile.")
        if intent:
            action = intent["action"]
            plan = state["plan_draft"]
            if action == "assess":
                if profile is None:
                    parts.append("I need a saved profile before I can calculate anything.")
                else:
                    state["assessment_reviewed"] = profile_signature(profile)
                    parts.append("I've recalculated your assessment; it is on this page for you to review.")
            elif action == "generate":
                if profile is None:
                    parts.append("I need a saved profile before I can plan your week.")
                else:
                    try:
                        plan = draft_week(request, state)
                        parts.append(f"I've drafted a 7-day plan from your profile with {plan['summary']['meals_planned']} meals. "
                                     f"{plan['summary']['meals_counted']} of them {'has' if plan['summary']['meals_counted'] == 1 else 'have'} a nutrition estimate. It is a draft until you approve it in My Diet Plan.")
                    except HTTPException as error:
                        parts.append(str(error.detail))
        if not intent or intent["action"] not in ("generate", "assess"):
            try:
                args = planning(PlanRequest(), request)[0] if profile else None
            except HTTPException:
                args = None
            assessment = build_assessment(profile) if profile else None
            previous = next((m["content"] for m in reversed(state["consultation"]["messages"][:-1]) if m["role"] == "user"), None)
            dctx = {"planner": planner, "comp": composition, "state": state, "profile": profile, "assessment": assessment, "args": args,
                    "provider": provider, "corpus": corpus, "index": index,
                    "ask": lambda q: ask(corpus, provider, q, composition, explorer, index, person(profile), previous_question=previous)}
            done = dietitian_qa.answer_pending(message, dctx)  # a waiting change is confirmed or dropped before anything else is read
            if done is not None:
                parts += done
            else:
                said = orchestrate(message, dctx) if conversational else None
                if said is not None:
                    parts += said.parts
                    blocks += said.blocks
                else:  # the model is not available: the fixed patterns answer what they can
                    handled = dietitian_qa.handle(message, dctx)
                    if handled:
                        parts += handled[0]
                        blocks += handled[1]
        if not parts:
            result = ask(corpus, provider, message, composition, explorer, index, person(profile),
                         previous_question=next((m["content"] for m in reversed(state["consultation"]["messages"][:-1]) if m["role"] == "user"), None))
            if result["status"] == "answered":
                parts += [s["text"] for s in result.get("statements") or []]
                blocks = [{k: c[k] for k in ("kind", "title", "summary", "columns", "rows", "notes") if k in c} for c in result.get("calculations") or []]
                if not parts and blocks:
                    parts.append(blocks[0]["summary"] or blocks[0]["title"])
                if not parts:
                    parts.append("I could not find a supported answer to that in the library.")
            else:
                parts.append(result.get("message") or "I could not find a supported answer to that in the library, so I won't guess.")
        return "\n".join(parts), blocks

    # ---- chat history: earlier conversations are kept and can be reopened ------------------------------------------------
    def thread_title(messages: list[dict]) -> str:
        first = next((m["content"] for m in messages if m["role"] == "user"), "New chat")
        return first if len(first) <= 44 else first[:43].rstrip() + "…"

    def archive_current(state: dict) -> None:
        messages = state["consultation"]["messages"]
        if messages:
            state["threads"] = [{"id": secrets.token_hex(6), "title": thread_title(messages), "updated": time.time(), "messages": messages},
                                *state.get("threads", [])][:30]
        state["consultation"]["messages"] = []
        state["consultation"].pop("working", None)  # what a chat was about does not carry into the next one
        state["pending"] = None
        state["focus"] = None

    @app.get("/api/dietitian/threads")
    def get_threads(request: Request, response: Response):
        _, _, state = dietitian_context(request, response)
        current = state["consultation"]["messages"]
        return {"current": {"title": thread_title(current), "count": len(current)} if current else None,
                "threads": [{"id": t["id"], "title": t["title"], "updated": t["updated"], "count": len(t["messages"])}
                            for t in state.get("threads", [])]}

    @app.post("/api/dietitian/threads/new")
    def new_thread(request: Request, response: Response):
        tok, _, state = dietitian_context(request, response)
        archive_current(state)
        dietitian_store.save(tok, state)
        return {"started": True}

    @app.post("/api/dietitian/threads/{thread_id}/open")
    def open_thread(thread_id: str, request: Request, response: Response):
        tok, _, state = dietitian_context(request, response)
        found = next((t for t in state.get("threads", []) if t["id"] == thread_id), None)
        if found is None:
            raise HTTPException(404, "That conversation is no longer saved.")
        rest = [t for t in state["threads"] if t["id"] != thread_id]
        state["threads"] = rest
        archive_current(state)
        state["consultation"]["messages"] = found["messages"]
        dietitian_store.save(tok, state)
        return {"opened": True}

    @app.delete("/api/dietitian/threads/{thread_id}")
    def delete_thread(thread_id: str, request: Request, response: Response):
        tok, _, state = dietitian_context(request, response)
        state["threads"] = [t for t in state.get("threads", []) if t["id"] != thread_id]
        dietitian_store.save(tok, state)
        return {"deleted": True}

    @app.post("/api/dietitian/consult")
    def post_dietitian_consult(body: dict, request: Request, response: Response):
        tok, profile, state = dietitian_context(request, response)
        message = " ".join(str(body.get("message") or "").split())
        if not message:
            raise HTTPException(422, "Message cannot be empty.")
        if len(message) > 300:
            raise HTTPException(422, "Questions must be 3 to 300 characters.")
        messages = state["consultation"]["messages"]
        messages.append({"role": "user", "content": message})
        reply, blocks = chat_reply(message, request, state, tok)
        messages.append({"role": "assistant", "content": reply, **({"blocks": blocks} if blocks else {})})
        state["consultation"]["messages"] = messages[-30:]
        dietitian_store.save(tok, state)
        return {"reply": reply, "messages": state["consultation"]["messages"], "blocks": blocks}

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
