// End-to-end check against a running server, using the installed Microsoft Edge.
// Usage: npm run e2e            (server on http://127.0.0.1:8000)
//        SHOTS=<folder> npm run e2e   also saves screenshots
// A synthetic profile is saved through the API (as the Profile form does); everything after is driven through the UI.
import { AxeBuilder } from '@axe-core/playwright'
import { chromium } from 'playwright-core'

const BASE = process.env.BASE ?? 'http://127.0.0.1:8000'
const SHOTS = process.env.SHOTS
const failures = []
const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) failures.push(what) }

const NO = Object.fromEntries(['allergy', 'intolerance', 'condition', 'medication', 'pregnancy', 'diabetes', 'kidney', 'eating_disorder'].map(k => [k, 'no']))
const PROFILE = {
  display_name: 'Test Person', diet: 'vegetarian', eggs: false, age: 34, sex: 'female', height_cm: 160, weight_kg: 70, target_kg: 62,
  goal: 'loss', activity: 'light', location: 'Bhopal, Madhya Pradesh', regions: ['Bhopali', 'Malwa', 'Central', 'North', 'East', 'West'],
  excluded_cuisines: ['South Indian'], cuisines: ['Indian'], no_exclusions: true, health: NO,
}
const ROUTES = { 'AI Dietitian': '#/', 'My Diet Plan': '#/plan', 'My Progress': '#/progress', 'My Profile': '#/profile', Recipes: '#/explore', Settings: '#/settings' }

const browser = await chromium.launch({ channel: 'msedge' })

for (const [label, viewport] of [['desktop', { width: 1280, height: 860 }], ['phone', { width: 390, height: 800 }]]) {
  const context = await browser.newContext({ viewport, reducedMotion: 'reduce' })
  const page = await context.newPage()
  const errors = []
  const external = []
  page.on('console', m => m.type() === 'error' && errors.push(`${m.text()} ${m.location().url}`))
  page.on('pageerror', e => errors.push(e.message))
  page.on('request', r => !r.url().startsWith(BASE) && !r.url().startsWith('data:') && external.push(r.url()))
  const shot = async name => { if (SHOTS) await page.screenshot({ path: `${SHOTS}/${label}-${name}.png`, fullPage: true }) }
  async function audit(name) {
    await page.waitForTimeout(400)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    check(overflow <= 0, `${label} ${name}: no horizontal scroll`)
    const broken = await page.evaluate(() => [...document.querySelectorAll('img')].filter(i => i.complete && i.naturalWidth === 0).map(i => i.src))
    check(broken.length === 0, `${label} ${name}: no broken images ${broken.slice(0, 2)}`)
    const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze()
    check(violations.length === 0, `${label} ${name}: no accessibility violations ${violations.map(v => `${v.id}(${v.nodes.length}) ${v.nodes[0].target} ${v.nodes[0].any.map(x => x.message).join(' ')}`).join('; ')}`)
  }
  // Desktop: click the real navigation link. Phone: the sidebar is a collapsed bar, so set the route.
  const go = async name => {
    if (label === 'desktop') await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name, exact: true }).click()
    else await page.evaluate(h => { location.hash = h }, ROUTES[name])
  }

  // 0. A first-time visitor: no profile, an honest empty state, no raw field keys.
  await page.goto(BASE)
  await page.getByRole('heading', { level: 1, name: 'AI Dietitian' }).waitFor()
  await page.getByText('No profile yet').waitFor()
  check(!(await page.getByText(/age_years|weight_kg/).count()), `${label}: no raw field names are shown`)
  await audit('dietitian-empty')

  if (label === 'desktop') {
    const side = page.locator('aside.side')
    const w0 = (await side.boundingBox()).width, m0 = (await page.locator('.app-main').boundingBox()).x
    await side.hover()
    await page.waitForTimeout(500)
    check((await side.boundingBox()).width === w0 && (await page.locator('.app-main').boundingBox()).x === m0, `${label}: hovering the sidebar does not resize it or move the content`)
    await page.getByRole('button', { name: 'Collapse sidebar' }).click()
    await page.waitForTimeout(500)
    const narrow = (await side.boundingBox()).width
    check(narrow < w0 && (await page.locator('.app-main').boundingBox()).x >= narrow, `${label}: the sidebar collapses on request and the content follows`)
    await page.getByRole('button', { name: 'Expand sidebar' }).click()
  }

  // 1-2. Save a synthetic profile and open the AI Dietitian: it loads the profile.
  const saved = await context.request.put(`${BASE}/api/profile`, { data: PROFILE })
  check(saved.ok(), `${label}: synthetic profile saved (${saved.status()})`)
  await page.goto(BASE)
  await page.getByRole('heading', { name: 'What I know' }).waitFor()
  check(await page.getByText('Bhopal, Madhya Pradesh').first().isVisible(), `${label}: the saved location is loaded`)
  check(await page.getByText('Bhopali').first().isVisible(), `${label}: the saved regions are loaded`)
  check(await page.getByText(/not a clinician/i).first().isVisible(), `${label}: the dietitian says it is an AI`)
  check(await page.getByText(/No recipe in the library is labelled/).first().isVisible(), `${label}: unmatched regions are stated honestly`)
  await audit('dietitian')
  await shot('ai-dietitian')

  // 3. A contextual conversation: a saved weight is not overwritten, and a food question is answered.
  const msgs = () => page.locator('.chat-msg').count()
  const ask = async text => {
    const n = await msgs()
    await page.getByLabel('Message to the AI Dietitian').fill(text)
    await page.getByRole('button', { name: 'Send' }).click()
    await page.waitForFunction(k => document.querySelectorAll('.chat-msg').length >= k && !document.body.innerText.includes('Thinking…'), n + 2, { timeout: 30000 })
  }
  await ask('I am 40, female, 165 cm, 80 kg')
  const chat = await page.locator('.chat-log').innerText()
  check(!/which (city|diet)|what is your (age|weight)/i.test(chat), `${label}: it does not re-ask what the profile already holds`)
  const p1 = await (await context.request.get(`${BASE}/api/profile`)).json()
  check((p1.profile ?? p1).weight_kg === 70, `${label}: a saved weight is not overwritten by chat`)
  await ask('How much protein is in 100 g of paneer?')
  check(/paneer/i.test(await page.locator('.chat-log').innerText()), `${label}: a food question is answered in the same conversation`)
  await ask('zzqx unknowable nonsense about quarks')
  check(await page.getByLabel('Message to the AI Dietitian').isEnabled(), `${label}: the chat recovers after an unanswerable question`)

  // The failed query that started the quality repair: the dish asked about, the saved goal, no stray passage or food row.
  await ask('How much protein does egg curry provide and why do you suggest it in my diet for weight gain?')
  const eggReply = await page.locator('.chat-msg.assistant').last().innerText()
  check(/no “egg curry” recipe/.test(eggReply) && /saved goal is weight loss/.test(eggReply), `${label}: egg curry is answered honestly with the saved goal`)
  const eggAll = (await page.locator('.chat-log').innerText()).toLowerCase()
  check(!/finger millet|diet cola|weight management/.test(eggAll), `${label}: no unrelated passage or food row in the egg curry answer`)

  // 4. Assessment.
  await page.getByRole('button', { name: 'Use this assessment' }).click()
  await page.getByText('Assessment reviewed').waitFor()
  await page.getByText('How this is worked out').first().click()
  check(await page.getByText(/ICMR-NIN 2020/).first().isVisible(), `${label}: the assessment shows its method and assumptions`)

  // 5. Draft a 7-day plan.
  await page.getByRole('region', { name: 'Next step' }).getByRole('button', { name: 'Draft my 7-day plan' }).click()
  await page.getByRole('heading', { level: 1, name: 'My Diet Plan' }).waitFor()
  await page.getByRole('heading', { name: 'Week at a glance' }).waitFor()
  check((await page.locator('.day-tile').count()) === 7, `${label}: the plan has seven days`)
  check(await page.getByText('Draft: not approved yet').isVisible(), `${label}: the plan is labelled a draft`)
  const cuisines = await page.locator('.meal-row .meta').allInnerTexts()
  check(!cuisines.some(t => /South Indian|Tamil|Kerala|Andhra|Karnataka|Hyderabadi/.test(t)), `${label}: no excluded South Indian dish is planned`)
  await audit('diet-plan')
  await shot('my-diet-plan')

  // 7-8. Adjust a portion; the day total follows.
  const selects = page.locator('.meal-tools select:enabled')
  const total = () => page.locator('section[aria-label^="Day "] .card .stat-row strong').first().innerText()
  if (await selects.count()) {
    const kcalBefore = await total()
    const current = await selects.first().inputValue()
    await selects.first().selectOption(current === '2' ? '1' : '2')
    await page.waitForTimeout(800)
    const kcalAfter = await total()
    check(kcalAfter !== kcalBefore, `${label}: changing a portion changes the day total (${kcalBefore} -> ${kcalAfter})`)
  } else check(false, `${label}: at least one meal on day 1 can be resized`)
  check(await page.getByText(/meals? counted/).first().isVisible(), `${label}: totals state how many meals are counted`)

  // 6. Replace one dish; the other meals stay the same.
  const titles = () => page.locator('.meal-row h3').allInnerTexts()
  const before = await titles()
  const replaceButtons = page.getByRole('button', { name: 'Replace', exact: true })
  let replaced = false
  for (let i = (await replaceButtons.count()) - 1; i >= 0 && !replaced; i--) {
    await replaceButtons.nth(i).click()
    const use = page.getByRole('button', { name: 'Use this' }).first()
    if (await use.isVisible({ timeout: 20000 }).catch(() => false)) { await use.click(); replaced = true }
  }
  check(replaced, `${label}: a meal can be replaced from the eligible dishes`)
  await page.waitForTimeout(800)
  const after = await titles()
  const changed = after.filter((t, i) => t !== before[i]).length
  check(replaced && changed === 1, `${label}: replacing one dish changes only that dish (${changed} changed)`)

  // Talk about a planned meal: why it was chosen, a proposed replacement, and nothing changes until "yes".
  await go('AI Dietitian')
  await page.getByRole('heading', { name: 'Consultation' }).waitFor()
  await ask('Why did you suggest dinner on day 1?')
  const why = await page.locator('.chat-msg.assistant').last().innerText()
  check(/Your saved goal is weight loss/.test(why) && /Here is what led to it/.test(why), `${label}: the dietitian explains a planned meal from the profile`)
  await ask('Can I replace this with another Indian dish?')
  check(/Nothing has changed yet/.test(await page.locator('.chat-msg.assistant').last().innerText()), `${label}: a replacement is proposed, not applied`)
  await page.getByRole('button', { name: 'Yes, make that change' }).click()
  await page.waitForFunction(() => document.body.innerText.includes('Done: dinner on day 1 is now'), null, { timeout: 30000 })
  check(true, `${label}: the replacement is made only after confirmation`)
  await go('My Diet Plan')
  await page.getByRole('heading', { name: 'Week at a glance' }).waitFor()

  // 9. Approve.
  await page.getByRole('button', { name: /Approve (this version|plan)/ }).first().click()
  await page.getByText(/^Approved \d{4}/).waitFor()
  const approvedTitles = await titles()

  // 10-11. Refresh: plan and profile restore.
  await page.reload()
  await page.getByRole('heading', { name: 'Week at a glance' }).waitFor()
  check((await page.locator('.day-tile').count()) === 7, `${label}: the plan is restored after a refresh`)
  check(JSON.stringify(await titles()) === JSON.stringify(approvedTitles), `${label}: the restored plan is the approved plan`)
  const p2 = await (await context.request.get(`${BASE}/api/profile`)).json()
  check((p2.profile ?? p2).location === PROFILE.location, `${label}: the profile is restored after a refresh`)

  // 12. Record feedback; Progress follows the record only.
  await go('My Progress')
  await page.getByRole('heading', { level: 1, name: 'My Progress' }).waitFor()
  await page.getByText('no adherence figure').waitFor()
  await go('My Diet Plan')
  await page.getByRole('heading', { name: 'Week at a glance' }).waitFor()
  const tabs = await page.locator('.tabs').innerText()
  console.log('tabs:', tabs.replace(/\n/g, ' | '), '| record rows:', await page.locator('.record-row').count())
  await page.getByRole('button', { name: 'Ate it' }).first().click()
  await page.getByText('Saved.').first().waitFor()
  await go('My Progress')
  await page.getByText('recorded meals eaten as planned').waitFor()
  check(true, `${label}: progress updates after a meal is recorded`)
  await audit('progress')

  // Recipes: exact identity, keto filter, active filters, reset.
  await go('Recipes')
  await page.getByRole('heading', { name: 'Recipe explorer' }).waitFor()
  await page.getByRole('button', { name: /^Core-food meals only/ }).click()
  await page.getByLabel('Dish or ingredient').fill('palak paneer')
  await page.waitForFunction(() => /^[0-9]+ recipes?$/.test(document.querySelector('#results')?.textContent ?? '') && document.querySelectorAll('.grid h3').length <= 5, null, { timeout: 15000 })
  const hits = await page.locator('.grid h3').allInnerTexts()
  check(hits.length >= 1 && hits.every(t => /palak/i.test(t) && /paneer/i.test(t)), `${label}: "palak paneer" returns only Palak Paneer (${hits.join(' | ')})`)
  await page.getByRole('button', { name: 'Clear all' }).click()
  const more = page.getByRole('button', { name: /More filters/ })
  await page.waitForTimeout(500)
  if ((await more.getAttribute('aria-expanded')) !== 'true') await more.click()
  await page.locator('.filter-panel').waitFor()
  await page.getByRole('button', { name: /^Core-food meals only/ }).click()
  await page.locator('.filter-panel label', { hasText: /^Keto/ }).locator('select').selectOption('compatible')
  await page.getByLabel('Food pattern').selectOption('non-vegetarian')
  await page.waitForTimeout(1000)
  const ketoTags = await page.locator('.grid .tag').allInnerTexts()
  check(ketoTags.length > 0 && ketoTags.some(t => /Keto-compatible/.test(t)), `${label}: the keto filter lists keto-compatible recipes`)
  check(await page.getByRole('button', { name: /Remove filter Keto/ }).isVisible(), `${label}: an active keto filter is visible and removable`)
  check(/^\d[\d,]* recipes?$/.test(await page.locator('#results').innerText()), `${label}: a result count is shown`)
  await page.getByRole('button', { name: 'Clear all' }).click()
  await page.waitForTimeout(600)
  check((await page.getByRole('button', { name: /Remove filter/ }).count()) === 0, `${label}: reset clears every filter`)
  await page.locator('.grid img').first().waitFor()
  await audit('recipes')
  await shot('recipes')

  // Profile: location and cuisines are separate fields.
  await go('My Profile')
  await page.getByRole('heading', { name: /^Overview/ }).waitFor()
  check(await page.getByText('Bhopal, Madhya Pradesh').first().isVisible(), `${label}: the profile shows the saved location`)
  check(await page.getByText('South Indian').first().isVisible(), `${label}: the profile shows the excluded cuisine`)
  await audit('profile')
  await shot('profile')

  await go('Settings')
  await page.getByRole('heading', { name: 'Recipe library' }).waitFor()
  await page.getByText(/recipes, of which/).waitFor({ timeout: 15000 }).catch(() => {})
  check(await page.getByText(/recipes, of which/).isVisible(), `${label}: settings shows live library counts`)

  check(errors.length === 0, `${label}: no console errors ${errors.slice(0, 3).join(' | ')}`)
  check(external.length === 0, `${label}: no request leaves the app ${external.slice(0, 3)}`)
  await context.close()
}

await browser.close()
console.log(failures.length ? `\n${failures.length} check(s) failed` : '\nall checks passed')
process.exit(failures.length ? 1 : 0)
