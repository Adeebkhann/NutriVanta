import { api } from '../api'
import { Failure, Skeleton, useLoad } from '../ui'

export default function Sources() {
  const { data: a, error, retry } = useLoad(api.about, 'about')
  if (error) return <Failure message={error} retry={retry} />
  if (!a) return <Skeleton cards={3} label="Loading sources" />
  return (
    <div className="narrow">
      <header className="page-head">
        <p className="eyebrow">Transparency</p>
        <h1>Sources and limits</h1>
      </header>

      <section className="card">
        <h2>What this can't tell you</h2>
        <ul>
          <li>It is not medical, weight-management or allergy advice, and not for emergencies.</li>
          <li>No recipe has been cooked or tested by NutriVanta. The three prototype dishes were drafted by AI.</li>
          <li>Per-serving nutrition is an estimate from raw ingredient weights, shown only for a few recipes.</li>
          <li>No allergen is confirmed absent from any dish.</li>
          <li>Food records are from UK and US datasets, not Indian samples.</li>
          <li>Library guidance is mostly from the US, UK and Nordic countries. There is no Indian dietary guideline in it.</li>
          <li>A checked citation shows where a quote came from, not that it supports the sentence.</li>
          <li>Licences were checked by AI agents, not by a lawyer.</li>
        </ul>
      </section>

      <section className="card">
        <h2>Data used in this app</h2>
        <ul>
          <li><strong>Food composition, {a.composition_foods} foods:</strong> USDA FoodData Central SR Legacy (April 2018) and Foundation
            Foods, both public domain (CC0), and UK CoFID 2021 (Open Government Licence). Values are per 100 g as published.</li>
          <li><strong>Recipes:</strong> Wikibooks Cookbook, written by volunteers, <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a>.
            Those with ingredients and steps are kept. Vegetarian, egg, meat and fish labels, allergen and ingredient tags come
            from page categories and recipe words, so they can be wrong. Suitability uses the method and ingredient list plus
            estimated amounts per serving, and says “Insufficient information” where those are missing. Keto classes use
            estimated or weighed carbohydrate and are not a recommendation.</li>
          <li><strong>Recipe photos:</strong> Wikimedia Commons and Wikibooks files under CC0, public domain, CC BY or CC BY-SA, credited on each recipe.</li>
          <li><strong>Knowledge answers:</strong> the {a.sources.length} documents listed below.</li>
          <li><strong>Models:</strong> run on this computer. A language model words knowledge answers; it does not supply any number in a table.</li>
        </ul>
      </section>

      <section className="card">
        <h2>Privacy</h2>
        <p>No accounts and no sign-in. Questions and searches aren't stored or logged. If you save a profile, your display name,
          food choices and any age or yes/no health answers you give are kept on the computer that hosts this demonstration, unencrypted, and
          linked to this browser by a cookie. Use made-up details here.
          <a href="#/profile">Delete it at any time.</a> The model runs on that computer too.</p>
        <p className="meta">Model: {a.model.model ?? 'none'} ({a.model.provider}). {a.model.note}</p>
      </section>

      <h2>Knowledge library</h2>
      <p>{a.sources.length} documents, {a.passages_searchable} searchable passages. Held back: {a.passages_not_citable} badly
        extracted passages and {a.passages_held_superseded} from a superseded guideline.</p>
      <ul className="sources">
        {a.sources.map(s => (
          <li key={s.source_id} className="card">
            <div>
              <h3><a href={s.source_url} target="_blank" rel="noreferrer">{s.title}</a></h3>
              <p className="meta">{[s.author, s.publisher, s.publication_date ?? 'date not stated', s.jurisdiction].filter(Boolean).join(' · ')}</p>
              <p className="meta">
                <a href={s.licence_url} target="_blank" rel="noreferrer">{s.licence_name}</a> · {s.passages} passages
                {s.currency_status ? ` · ${s.currency_status}` : ''}
              </p>
              <p className="fine">{s.attribution_requirements}</p>
              <p className="fine">Verification: {s.verification_status}</p>
            </div>
          </li>
        ))}
      </ul>

      <section className="card">
        <h2>Not used</h2>
        <ul>{a.excluded_sources.map(s => <li key={s.source_id}>{s.title}: {s.reason}</li>)}</ul>
        <p>Indian composition tables and ICMR-NIN guidelines were never collected, because reuse permission is not established.</p>
      </section>

      <section className="card">
        <h2>Food data credits</h2>
        <p>Contains public sector information from McCance and Widdowson's Composition of Foods Integrated Dataset 2021,
          licensed under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/" target="_blank" rel="noreferrer">Open Government Licence v3.0</a>.</p>
        <p>U.S. Department of Agriculture, Agricultural Research Service. FoodData Central, fdc.nal.usda.gov (CC0 1.0).</p>
      </section>
    </div>
  )
}
