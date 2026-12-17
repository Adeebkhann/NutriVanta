import { useState } from 'react'
import { api, duration, KETO, QUALITY, type KetoItem } from '../api'
import { Failure, Skeleton, useLoad } from '../ui'
import { Photo } from './Library'

type Cat = 'vegetarian' | 'egg' | 'non_vegetarian'
const CATS: { key: Cat; label: string; desc: string }[] = [
  { key: 'vegetarian', label: 'Vegetarian', desc: 'No meat, fish or egg in ingredient names.' },
  { key: 'egg', label: 'Egg-based', desc: 'Vegetarian dishes that include egg.' },
  { key: 'non_vegetarian', label: 'Non-vegetarian', desc: 'Poultry, fish, seafood or meat dishes.' },
]

function KetoCard({ item }: { item: KetoItem }) {
  const c = item.keto_detail.carbs
  return (
    <a className="card dish recipe-card" href={`#/dish/${item.id}`}>
      <div className="photo-clip"><Photo recipe={item} /></div>
      <div className="card-body">
        <h3>{item.title}</h3>
        <p className="meta">{[...item.cuisines, ...item.meals].join(' · ') || 'Meal not stated'}</p>
        <p className="meta">{item.diet.join(' · ')}{item.time_text ? ` · ${item.time_text}` : ''}{item.wait_minutes ? ` · about ${duration(item.wait_minutes)} waiting` : ''}</p>
        {item.keto && <p className="tag">{KETO[item.keto]}</p>}
        <p className="meta">{QUALITY[item.quality]}</p>
        {item.per_serving && (
          <p className="tag">
            {item.per_serving.energy === null ? 'Energy not reported' : `${Math.round(item.per_serving.energy)} kcal`} ·{' '}
            {item.per_serving.protein === null ? 'Protein not reported' : `${Math.round(item.per_serving.protein)} g protein`} ·{' '}
            {c.net === null ? `Total carbs ${c.total ?? 'not reported'} g` : `${c.net} g net carbs`}
            {c.energy_share !== null && ` (${Math.round(c.energy_share * 100)}% carb energy)`}
          </p>
        )}
        <p className="fine credit">Source: {item.collection} (CC BY-SA 4.0)</p>
      </div>
    </a>
  )
}

export default function Keto() {
  const { data, error, retry } = useLoad(api.keto, 'keto-collection')
  const [cat, setCat] = useState<Cat>('vegetarian')

  const list = data ? data.categories[cat] : []
  return (
    <>
      <header className="page-head">
        <p className="eyebrow">Ketogenic recipes</p>
        <h1>Keto recipe collection</h1>
        <p className="lede">
          Verified recipes with at most 10% of energy from carbohydrate, separated into vegetarian, egg-based and non-vegetarian categories.
        </p>
        <p className="panel panel-caution">
          Not medical advice or a recommendation. A ketogenic diet can be unsafe with diabetes (especially SGLT2 inhibitors ending in -gliflozin, or insulin), kidney disease, pregnancy or eating disorders.
        </p>
      </header>

      <section className="card" aria-label="Keto categories">
        <div className="chips" role="group" aria-label="Keto diet category">
          {CATS.map(c => (
            <button key={c.key} className={cat === c.key ? 'chip on' : 'chip'} aria-pressed={cat === c.key} onClick={() => setCat(c.key)}>
              {c.label}{data ? ` (${data.categories[c.key].length})` : ''}
            </button>
          ))}
        </div>
        <p className="fine">{CATS.find(c => c.key === cat)?.desc}</p>
        {data && (
          <p className="fine">
            Threshold: ≤ {Math.round(data.limits.keto_share * 100)}% carbohydrate energy (<a href={data.limits.source.url} target="_blank" rel="noreferrer">{data.limits.source.name}</a>).{' '}
            {data.compatible_count === 0
              ? 'All dishes currently shown are estimated from cups, spoons or counts rather than all-gram weights.'
              : `${data.compatible_count} stated-weight keto-compatible dishes available.`}
            {data.hidden_by_profile > 0 && ` ${data.hidden_by_profile} library recipes are hidden by your saved profile restrictions.`}
          </p>
        )}
      </section>

      {error && <Failure message={error} retry={retry} />}
      {!data && !error && <Skeleton cards={4} label="Loading keto recipes" />}
      {data && (
        <section aria-labelledby="keto-results">
          <div className="section-head"><h2 id="keto-results" role="status">{list.length} {list.length === 1 ? 'recipe' : 'recipes'}</h2></div>
          {list.length === 0
            ? <p className="panel panel-neutral">No supported recipes in this category fit your saved profile restrictions.</p>
            : <div className="grid stagger">{list.map(item => <KetoCard key={item.id} item={item} />)}</div>}
        </section>
      )}
    </>
  )
}
