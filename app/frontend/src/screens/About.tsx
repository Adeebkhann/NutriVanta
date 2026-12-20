import { api } from '../api'
import { useLoad } from '../ui'

export default function About() {
  const options = useLoad(() => api.libraryOptions(), 'about-options')
  const o = options.data
  return (
    <section className="page-shell about">
      <header className="page-head">
        <p className="eyebrow">About</p>
        <h1>About NutriVanta</h1>
        <p className="lede">An AI-assisted meal planner for adults, built Indian-first. It is a demonstration, not a clinic.</p>
      </header>
      <div className="about-grid">
        <section className="card"><h2>What it does</h2>
          <p>It estimates your daily energy needs from your profile, drafts a seven-day plan from the recipe library, and lets you swap dishes and portions. The AI Dietitian answers food questions and explains its choices.</p></section>
        <section className="card"><h2>What it is not</h2>
          <p>It is not medical, weight or allergy advice, and not for emergencies. Estimates are not clinical. Speak to a doctor or dietitian about your health.</p></section>
        <section className="card"><h2>How nutrition is shown</h2>
          <ul>
            <li><strong>Calculated:</strong> every ingredient could be counted for one serving.</li>
            <li><strong>Partial (at least):</strong> only an unstated amount of oil, ghee, butter, sugar or lemon juice is missing. The figure is a lower bound and is not used to check your target.</li>
            <li><strong>Not calculable:</strong> it cannot be worked out from the ingredient list. It is never counted as zero.</li>
          </ul>
          <p>A week is checked against your estimate only when every meal can be calculated.</p></section>
        <section className="card"><h2>Where the data comes from</h2>
          <p>Recipes come from the Wikibooks Cookbook, Forkue and NutriVanta’s own keto specifications. Nutrition values come from USDA SR Legacy and UK CoFID. Wikibooks recipes are written by volunteers and have not been tested; diet and allergen labels come from ingredient names and can be wrong.</p>
          <p><a href="#/sources">Full source register and limits</a></p></section>
        <section className="card"><h2>The recipe library</h2>
          {o ? <p>{o.total.toLocaleString('en-IN')} recipes, of which {o.with_nutrition.toLocaleString('en-IN')} have a nutrition estimate and {o.with_photo.toLocaleString('en-IN')} have a photo. Counts are read live from the library.</p> : <p>Counting the library…</p>}
          <p><strong>Core-food meals</strong> are breakfast, soup, salad, main or side dishes that use vegetables, pulses, whole grains, egg, chicken or fish, with no sweetener listed and no deep-frying. That does not mean a recipe is healthy; each recipe shows its own suitability.</p>
          <p>Photos come from Wikimedia Commons contributors. Each photo’s author and licence is shown when you point at or focus a recipe.</p></section>
        <section className="card"><h2>Original specifications</h2>
          <p>Some recipes are original NutriVanta specifications with gram amounts. They are calculated, not cooked and tasted in a kitchen, and are labelled that way wherever they appear.</p></section>
        <section className="card"><h2>Your data</h2>
          <p>Your account, profile, plans, records and chats are stored on this server against your account. Use made-up details: this demo is not for real health information. You can clear your Dietitian history in Settings, and deleting your profile removes your choices.</p></section>
        <section className="card"><h2>The AI Dietitian</h2>
          <p>It is an AI assistant. Numbers come from fixed calculations and the food-composition tables; the language model only explains. It suggests changes and waits for your yes before changing your plan.</p></section>
      </div>
    </section>
  )
}
