import { chromium } from 'playwright-core'
const OUT = process.argv[2]
const b = await chromium.launch({ channel: 'msedge' })
const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: OUT, size: { width: 1280, height: 720 } } })
const p = await ctx.newPage(); p.setDefaultTimeout(6000)
const cap = async (t, ms = 2600) => { await p.evaluate(t => { let e = document.getElementById('cap'); if (!e) { e = document.createElement('div'); e.id = 'cap'
  e.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:99999;background:rgba(15,15,15,.92);color:#fff;padding:12px 26px;border-radius:999px;font:600 20px Inter,system-ui,sans-serif;box-shadow:0 10px 30px rgba(0,0,0,.35);max-width:1000px;text-align:center'; document.body.appendChild(e) } e.textContent = t }, t); await p.waitForTimeout(Math.round(ms * 0.42)) }
const type = async (loc, v) => { await loc.click(); await loc.fill(''); await loc.pressSequentially(String(v), { delay: 28 }) }
const step = async (name, fn) => { try { await fn() } catch (e) { console.log('FAIL', name, String(e).split('\n').slice(0,3).join(' ').slice(0,260)) } }
await p.goto('http://127.0.0.1:8000/#/register'); await p.waitForTimeout(800)
await cap('NutriVanta: an India-first nutrition and meal-planning companion', 3200)
await step('register', async () => { await type(p.getByLabel('Username'), 'demo' + Date.now()); await type(p.getByLabel(/^Password/), 'correct-horse-9'); await cap('Create a free account. Use made-up details only.', 1800); await p.getByRole('button', { name: 'Create account' }).click(); await p.waitForTimeout(1500) })
const next = async () => { await p.getByRole('button', { name: 'Next card' }).click(); await p.waitForTimeout(700) }
await step('profile', async () => {
  await p.goto('http://127.0.0.1:8000/#/profile'); await p.waitForTimeout(1200)
  await cap('Step 1: tell us about you, a few questions at a time', 2200)
  await type(p.getByLabel('First name'), 'Asha'); await type(p.getByLabel('Age'), 34); await p.getByLabel('Sex').selectOption('female')
  await type(p.getByLabel('Height in cm'), 160); await type(p.getByLabel('Current weight in kg'), 70)
  await p.getByLabel('Weight goal').selectOption('loss'); await type(p.getByLabel('Target weight in kg'), 62); await p.getByLabel('Activity level').selectOption('light')
  await cap('Age, height, weight and your goal', 1800)
  await next(); await cap('Health questions keep the plan safe', 1500)
  for (const s of await p.locator('.deck-card select').all()) await s.selectOption({ label: 'No' }).catch(() => {})
  await next(); await p.getByLabel('Food pattern').selectOption('vegetarian'); await p.getByLabel('I have nothing to leave out').check()
  await cap('Vegetarian first: foods you never want are strictly left out', 2200)
  await next(); await type(p.getByLabel(/Location/), 'Bhopal, Madhya Pradesh'); await cap('Your city and cuisines shape regional Indian meals', 2200)
  await p.getByRole('button', { name: 'Indian', exact: true }).first().click().catch(() => {})
  await next(); await cap('Meal times fit your day', 1400)
  await p.getByRole('button', { name: /Save/ }).click(); await p.waitForTimeout(1500)
})
await step('assess', async () => {
  await p.goto('http://127.0.0.1:8000/#/dietitian'); await p.getByRole('heading', { level: 1, name: 'AI Dietitian' }).waitFor()
  await cap('Step 2: your estimated daily energy, worked out by fixed formulas, not guessed', 2200)
  await p.getByRole('button', { name: 'Run Assessment' }).click({ timeout: 2500 }).catch(() => {}); await p.waitForTimeout(2500)
  await p.getByRole('button', { name: 'Use this assessment' }).click({ timeout: 2500 }).catch(() => {}); await p.waitForTimeout(1500)
  await cap('Every number shows how it was calculated', 2000)
})
await step('plan', async () => {
  await p.getByRole('region', { name: 'Next step' }).getByRole('button', { name: 'Draft my 7-day plan' }).click()
  await p.getByRole('heading', { name: 'Week at a glance' }).waitFor({ timeout: 60000 }); await p.waitForTimeout(800)
  await cap('Step 3: a varied 7-day Indian meal plan, each dish with its nutrition', 2800)
  await p.mouse.wheel(0, 650); await cap('Replace any dish; only that meal changes', 2400)
  await p.mouse.wheel(0, -650)
  await p.getByRole('button', { name: /Approve (this version|plan)/ }).first().click(); await p.getByText(/^Approved \d{4}/).waitFor(); await cap('Step 4: you approve it. Nothing changes without your yes', 2600)
})
await step('progress', async () => {
  await p.getByRole('button', { name: /Approved/ }).first().click({ timeout: 2500 }).catch(() => {}); await p.getByRole('button', { name: 'Ate it' }).first().click({ timeout: 4000 }).catch(() => {}); await p.waitForTimeout(1200)
  await p.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'My Progress', exact: true }).click(); await p.waitForTimeout(1500)
  await cap('Step 5: record what you ate. Progress follows the real record', 2600)
})
await step('recipes', async () => {
  await p.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Recipes', exact: true }).click(); await p.waitForSelector('.recipe-card')
  await type(p.getByLabel('Dish or ingredient'), 'palak paneer'); await cap('Browse 3,700+ recipes with photos or stamp art, and honest nutrition', 3000)
})
await step('ask', async () => {
  await p.getByRole('button', { name: 'Ask the AI Dietitian' }).click(); await p.waitForTimeout(1000)
  await type(p.getByLabel('Message to the AI Dietitian'), 'How much protein is in 100 g of paneer?'); await p.getByRole('button', { name: 'Send' }).click(); await p.waitForTimeout(4500)
  await cap('Ask anything. Answers come from real food data, not guesses', 3000)
})
await cap('NutriVanta: personal, India-first, transparent. A demo, not medical advice.', 3500)
await ctx.close(); await b.close()
