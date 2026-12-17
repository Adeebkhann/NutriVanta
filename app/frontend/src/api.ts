export type Source = {
  source_id: string; title: string; author: string | null; publisher: string | null
  publication_date: string | null; edition_or_version: string | null
  licence_name: string; licence_url: string; commercial_use_allowed: boolean
  attribution_requirements: string | null; source_url: string; retrieval_date: string | null
  jurisdiction: string | null; applicable_population: string | null; document_type: string | null
  verification_status: string; currency_status: string | null; passages?: number
}
export type Citation = {
  chunk_id: string; source_id: string; page_number: number | null; section_heading: string | null
  paragraph_reference: string | null; quote: string; original_text: string; source: Source
}
export type DataSource = {
  food_id: string; name: string; dataset: string; dataset_record: string; licence: string; licence_url: string
  url: string; attribution: string; match_confidence?: 'exact' | 'defensible_equivalent'; uncertainty_note?: string | null
  dataset_version?: string
}
export type Calculation = {
  kind: string; title: string; summary: string; columns: string[]; rows: (string | number)[][]; notes: string[]; sources: DataSource[]
}
export type AskResult =
  | { status: 'answered'; statements: { text: string; citation: Citation }[]; rejected_statements: number
      calculations?: Calculation[]; unanswered?: { question: string; message: string }[] }
  | { status: 'refused' | 'insufficient'; reason_code: string; message: string }
  | { status: 'model_unavailable' | 'model_error'; reason_code: string; message: string; passages: Citation[] }

export type Dish = {
  recipe_id: string; name: string; ingredients: string[]; dietary_tags: string[]
  verification: string; allergen_note: string; verifiable: boolean; problems: string[]
}
export type Removed = Dish & { reasons: string[] }
export type Explore = { eligible: Dish[]; removed: Removed[]; excluded: string[] }
export type Swap = Explore & { selected: Dish | null; message: string | null }
export type Ingredient = { food_id: string; name: string; recipe_count: number }
export type Detail = Dish & {
  method: string; water_ml: number; serving_note: string; author: string; checker: string | null
  review_status: string; missing: string[]
  ingredient_records: {
    food_id: string; name: string; authored_grams: number
    record: null | {
      dataset: string; version: string; source_food_id: string; description: string; match: string
      match_reason: string; licence: string; url: string; nutrient_availability: Record<string, string>
    }
  }[]
  allergens: { allergen: string; status: 'contains' | 'not_confirmed'; contains: string[]; unknown: string[] }[]
}
export type LibraryQuery = {
  q: string; cuisine: string; meal: string; diet: string; tag: string; exclude: string
  photo_only: boolean; quick: boolean; everyday: boolean; nutrition: boolean; page: number
  quality: '' | Quality; highlight: '' | 'High protein' | 'High fibre'; keto: '' | KetoStatus
}
export type KetoStatus = 'compatible' | 'candidate'
export const KETO: Record<KetoStatus, string> = { compatible: 'Keto-compatible (calculated)', candidate: 'Low-carb candidate (estimate)' }
export type Variant = { animal: string[]; leave_out: string[]; use_vegetable_stock: string[] }
export const variantText = (v: Variant) =>
  [...v.leave_out.map(x => `leave out “${x}”`), ...v.use_vegetable_stock.map(x => `use vegetable stock in “${x}”`)].join('; ')
export const duration = (minutes: number) =>
  [minutes >= 60 && `${Math.floor(minutes / 60)} h`, minutes % 60 > 0 && `${minutes % 60} min`].filter(Boolean).join(' ')
export type Quality = 'everyday' | 'considerations' | 'occasional' | 'insufficient'
export const QUALITY: Record<Quality, string> = {
  everyday: 'Everyday suitable', considerations: 'Suitable with considerations',
  occasional: 'Occasional choice', insufficient: 'Insufficient information',
}
export type Diet = 'vegetarian' | 'vegan' | 'non-vegetarian'
export type Answer = 'yes' | 'no' | 'unknown' | 'not_asked'
export type HealthKey = 'allergy' | 'intolerance' | 'condition' | 'medication' | 'pregnancy' | 'diabetes' | 'kidney' | 'eating_disorder'
export type Card = {
  id: string; title: string; cuisines: string[]; meals: string[]; diet: string[]; total_minutes: number | null; per_serving: null | { basis: 'serving' | 'recipe'; energy: number | null; protein: number | null; carbohydrate: number | null; net_carbohydrate: number | null }
  time_text: string | null; allergens: string[]; photo: null | { url: string; creator: string; licence: string; shows?: string | null }
  quality: Quality; highlights: string[]; keto: KetoStatus | null; wait_minutes: number; variant: Variant | null; collection: string
}
export type LibraryResult = { total: number; page: number; page_size: number; recipes: Card[]; hidden_by_profile: number }
type Count = { name: string; count: number }
export type LibraryOptions = { cuisines: Count[]; meals: Count[]; tags: Count[]; total: number; everyday: number; with_nutrition: number; with_photo: number; keto: Record<KetoStatus, number> }
export type RagNote = {
  topic: string; quote: string; source: Source; page_number: number | null; section_heading: string | null
}
export type LibraryRecipe = Omit<Card, 'photo' | 'quality' | 'keto' | 'collection'> & {
  waits: string[]
  keto: null | { status: KetoStatus | null; label: string | null; note: string; limits: { keto: number; low_carb: number }
    source: { name: string; url: string }
    carbs: { total: number | null; fibre: number | null; net: number | null; energy_share: number | null; net_method: string | null } }
  quality: { level: Quality; label: string; reasons: string[]; notes: string[] }; unsuitable: string[]; animal: string[]
  description: string; ingredients: { text?: string; group?: string }[]; steps: string[]; servings: string | null
  ingredient_tags: string[]; unknown_contents: string[]; contains_alcohol: boolean; missing: string[]
  photo: null | { url: string; creator: string; licence: string; licence_url: string | null; page_url: string; shows?: string | null }
  source: { name: string; authors: string; url: string; history_url: string; revision: number; retrieved: string
    licence: string; licence_url: string; changes: string }
  evidence: { columns: string[]; ingredient_count: number
    rows: { ingredient: string; food: string; values: (number | null)[]; source: DataSource }[] }
  alternatives: Card[]
  nutrition:
    | { available: true; basis: 'serving' | 'recipe'; servings: number | null; columns: string[]; per_serving: (number | null)[]; not_counted: string[]; datasets: string[]; salt_unknown: boolean; weighed: boolean
        rows: { ingredient: string; food: string; grams: number }[] }
    | { available: false; reasons: string[] }
  rag_notes?: RagNote[]
}
export type KetoItem = Card & { keto_detail: NonNullable<LibraryRecipe['keto']> }
export type KetoCollection = {
  categories: { vegetarian: KetoItem[]; egg: KetoItem[]; non_vegetarian: KetoItem[] }
  compatible_count: number; hidden_by_profile: number
  limits: { keto_share: number; source: { name: string; url: string } }
}
export type Slot = 'breakfast' | 'lunch' | 'snack' | 'dinner'
export type PlanPrefs = {
  diet: Diet; eggs: boolean; cuisines: string[]; excluded: string; likes: string; have: string
  max_minutes: number; everyday: boolean; keto: boolean; make_ahead: boolean; times: Record<Slot, string>; slots: Slot[]
}
export type PlanRequest = PlanPrefs & {
  keep: Partial<Record<Slot, string>>; swap: Slot | null; to: string | null; shown: string[]; variation: number
}
export type PortionIngredient = { text: string; grams: number | null; kind: 'scaled' | 'grams' | 'unmeasured' | 'whole' }
export type Portion = {
  servings: number; grams: number | null; recipe_servings: number | null
  energy: number | null; protein: number | null; carbohydrate: number | null; fat: number | null; fibre: number | null
  ingredients: PortionIngredient[]; not_known: string[]
}
export type TargetComparison = { status: 'above' | 'below' | 'close' | 'unknown'; difference: number | null; target: number[] }
export type KetoDaySummary = {
  status: 'complete_ketogenic' | 'candidate_plan' | 'exceeds_keto' | 'unknown'
  carb_share: number | null; carbohydrate_g: number | null; complete: boolean; all_weighed: boolean
}
export type DayTotals = {
  counted: number; meals: number; energy: number | null; protein: number | null
  carbohydrate: number | null; fat: number | null; fibre: number | null; comparison?: TargetComparison; keto?: KetoDaySummary
}
export type Assessment = {
  status: 'estimate' | 'clinician' | 'needs_input' | 'withheld'; missing: string[]; reasons: string[]; limitations: string[]; method: string
  resting: number[] | null; daily: number[] | null; target: number[] | null; protein_g: number | null
  guidance: null | { title: string; summary: string; rows: string[][]; notes: string[] }
}
export type Meal = {
  slot: Slot; label: string; time: string; recipe: Card | null; reasons: string[]; missing: string[]
  alternatives: Card[]; start_by: string | null; note: string | null; portion: Portion | null
}
export type Plan = { assessment: Assessment | null; day_totals: DayTotals | null; meals: Meal[]; exclusions: { food: string; removed: number }[]; not_used: string[]; notices: string[]
  applied: null | { exclusions: string[]; dislikes: string[]; diet: string } }
export type WeekDay = { meals: Meal[]; day_totals: DayTotals | null }
export type KetoWeekSummary = { complete: boolean; status: string; days_complete: number; days_candidate: number }
export type WeekPlan = { days: WeekDay[]; assessment: Assessment | null; exclusions: { food: string; removed: number }[]; notices: string[]
  keto_week?: KetoWeekSummary | null; applied: null | { exclusions: string[]; dislikes: string[]; diet: string } }
export type Profile = {
  display_name: string; diet: Diet; eggs: boolean; everyday: boolean; max_minutes: number; no_exclusions: boolean
  age: number | null; keto: boolean; make_ahead: boolean
  sex: '' | 'female' | 'male'; height_cm: number | null; weight_kg: number | null; target_kg: number | null
  goal: '' | 'loss' | 'gain' | 'maintain'; activity: '' | 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active'; clinician_kcal: number | null
  pantry: string[]; health: Record<HealthKey, Answer>
  cuisines: string[]; favourite_foods: string[]; favourite_dishes: { id: string; title: string }[]
  dislikes: string[]; exclusions: string[]; times: Record<Slot, string>; slots: Slot[]
}
export type ProfileInput = Omit<Profile, 'favourite_dishes'> & { favourite_dishes: string[] }
export type Account = { profile: Profile | null; missing: boolean; conflicts: string[]; notices: string[]; assessment?: Assessment | null }
export type About = {
  model: { provider: string; model: string | null; ready: boolean; note: string }
  sources: Source[]; excluded_sources: { source_id: string; title: string; reason: string }[]
  passages_searchable: number; passages_not_citable: number; passages_held_superseded: number; recipes: number; composition_foods: number
}

async function request<T>(path: string, body?: unknown, signal?: AbortSignal, method = 'POST'): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, body === undefined ? { signal, method: method === 'DELETE' ? method : 'GET' } : {
      method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
    })
  } catch (error) {
    if ((error as Error).name === 'AbortError') throw error
    throw new Error("Can't reach the NutriVanta server. Check that it is running, then retry.")
  }
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) throw new Error(data?.message ?? 'Something went wrong. Please retry.')
  return data as T
}

export const api = {
  ask: (question: string, signal?: AbortSignal, session_id?: string) =>
    request<AskResult>('/api/ask', { question, ...(session_id ? { session_id } : {}) }, signal),
  explore: (excluded: string[]) => request<Explore>('/api/explore', { excluded }),
  swap: (excluded: string[], current: string) => request<Swap>('/api/swap', { excluded, current }),
  ingredients: () => request<Ingredient[]>('/api/ingredients'),
  recipe: (id: string) => request<Detail>(`/api/recipes/${encodeURIComponent(id)}`),
  about: () => request<About>('/api/about'),
  library: (query: LibraryQuery) => request<LibraryResult>('/api/library', query),
  plan: (body: PlanRequest) => request<Plan>('/api/plan', body),
  week: (body: PlanRequest) => request<WeekPlan>('/api/week', body),
  profile: () => request<Account>('/api/profile'),
  saveProfile: (profile: ProfileInput) => request<Account>('/api/profile', profile, undefined, 'PUT'),
  deleteProfile: () => request<Account>('/api/profile', undefined, undefined, 'DELETE'),
  libraryOptions: (diet = '') => request<LibraryOptions>(`/api/library/options${diet ? `?diet=${encodeURIComponent(diet)}` : ''}`),
  libraryRecipe: (id: string) => request<LibraryRecipe>(`/api/library/${encodeURIComponent(id)}`),
  keto: () => request<KetoCollection>('/api/keto'),
}
