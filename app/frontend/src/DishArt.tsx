/* No-photo fallback: a small collage of paper stamps. Every slip is a fact the card already holds: an ingredient word that appears in the
   recipe's title, its meal type, cuisine, and a vegetarian/vegan or keto label from the library's own metadata. Nothing is added or guessed. */
import type { CSSProperties } from 'react'

const ING = ['paneer', 'cheese', 'tofu', 'spinach', 'palak', 'avocado', 'tomato', 'potato', 'aloo', 'onion', 'garlic', 'ginger', 'carrot', 'cabbage', 'cauliflower', 'broccoli',
  'mushroom', 'okra', 'bhindi', 'eggplant', 'brinjal', 'cucumber', 'zucchini', 'pumpkin', 'squash', 'corn', 'peas', 'beetroot', 'lettuce', 'kale', 'mint', 'basil', 'coriander', 'methi',
  'chickpea', 'chana', 'lentil', 'dal', 'rajma', 'beans', 'moong', 'rice', 'oats', 'quinoa', 'pasta', 'noodles', 'bread', 'roti', 'naan', 'paratha', 'dosa', 'idli', 'egg', 'chicken',
  'lamb', 'mutton', 'beef', 'pork', 'fish', 'salmon', 'tuna', 'shrimp', 'prawn', 'yogurt', 'curd', 'milk', 'butter', 'cream', 'coconut', 'almond', 'peanut', 'cashew', 'walnut', 'sesame',
  'chocolate', 'coffee', 'tea', 'honey', 'lemon', 'lime', 'orange', 'mango', 'banana', 'apple', 'pear', 'peach', 'strawberry', 'blueberry', 'cranberry', 'pineapple', 'watermelon', 'berries',
  'oatmeal', 'pancake', 'tamarind', 'jaggery', 'lassi', 'smoothie']
const ING_RE = new RegExp(`\\b(${ING.join('|')})s?\\b`, 'gi')
const PLURAL_OK = new Set(['peas', 'beans', 'noodles', 'berries', 'oats'])
export const ingredientsIn = (title: string): string[] => {
  const seen: string[] = []
  for (const m of title.matchAll(ING_RE)) {
    let w = m[1].toLowerCase()
    if (PLURAL_OK.has(w + 's')) w += 's'
    if (!seen.includes(w) && w !== 'smoothie' && w !== 'lassi' && w !== 'tea' && w !== 'pancake') seen.push(w)
  }
  return seen.slice(0, 2).map(w => w[0].toUpperCase() + w.slice(1))
}
const hash = (s: string) => { let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0 }
const PAPER = ['#DCE8D6', '#F6EBC0', '#F4D6D3', '#E3DCF0', '#D6E6F0', '#F8DDC6']  // sage, pale yellow, blush, lavender, light blue, peach
// Slip positions as % of the picture: [left, top, width, rotation]
const LAYOUT: Record<number, [number, number, number, number][]> = {
  1: [[32, 18, 38, -3]],
  2: [[12, 10, 38, -4], [50, 32, 38, 3]],
  3: [[8, 4, 37, -4], [55, 7, 37, 3], [31, 38, 37, -2]],
  4: [[7, 3, 36, -4], [55, 6, 36, 3], [10, 40, 36, 2], [54, 42, 36, -3]],
}
type Slip = { kicker: string; word: string }
const slipsFor = (title: string, meals: string[], cuisines: string[], diet: string[], keto: string | null | undefined, given?: string[]): Slip[] => {
  const ing = (given?.length ? given : ingredientsIn(title)).filter(w => w.toLowerCase() !== (meals[0] ?? '').toLowerCase()).map(word => ({ kicker: 'Ingredient', word }))
  const list: Slip[] = [
    ...(ing[0] ? [ing[0]] : []),
    { kicker: 'Meal', word: meals[0] ?? 'Recipe' },
    ...(cuisines[0] ? [{ kicker: 'Cuisine', word: cuisines[0] }] : []),
    ...(ing[1] ? [ing[1]] : []),
    ...(keto === 'compatible' ? [{ kicker: 'Diet', word: 'Keto' }] : []),
    ...(diet.includes('Vegan') ? [{ kicker: 'Diet', word: 'Vegan' }] : diet.includes('Vegetarian') ? [{ kicker: 'Diet', word: 'Vegetarian' }] : []),
  ]
  return list.slice(0, 4)
}
export const artDescription = (title: string, slips: Slip[] = slipsFor(title, [], [], [], null)) =>
  `Illustration: paper stamps labelled ${slips.map(s => s.word).join(', ')}, taken from this recipe's name and details. Not a photo of the dish.`

export function DishArt({ title, meals = [], cuisines = [], diet = [], keto, ingredients, className = '' }:
  { title: string; ingredients?: string[]; meals?: string[]; cuisines?: string[]; diet?: string[]; keto?: string | null; className?: string }) {
  const slips = slipsFor(title, meals, cuisines, diet, keto, ingredients), h = hash(title), at = LAYOUT[slips.length]
  return (
    <div className={`dish-photo art ${className}`} role="img" aria-label={artDescription(title, slips)}>
      {slips.map((s, i) => {
        const [x, y, w, r] = at[i], j = (n: number) => (((h >> (n * 3)) & 7) / 7 - 0.5)
        const style = { left: `${x + j(i) * 3}%`, top: `${y + j(i + 4) * 3}%`, width: `${w}%`, transform: `rotate(${r + j(i + 8) * 5}deg)`,
          ['--paper' as string]: PAPER[(h + i) % PAPER.length], zIndex: i + 1, fontSize: `${Math.max(4.4, Math.min(8.2, 42 / Math.max(s.word.length, 5)))}cqw` } as CSSProperties
        return <span key={s.kicker + s.word} className="slip" style={style} aria-hidden><span className="slip-in"><i>{s.kicker}</i><b>{s.word}</b></span></span>
      })}
      <span className="art-tag">Illustration</span>
    </div>
  )
}
