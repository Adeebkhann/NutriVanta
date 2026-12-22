import { chromium } from 'playwright-core'
const OUT = process.argv[2]
const b = await chromium.launch({ channel: 'msedge' })
const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: OUT, size: { width: 1280, height: 720 } } })
const p = await ctx.newPage(); p.setDefaultTimeout(6000)
import fs from 'fs'
const DUR = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')); const T0 = Date.now(); const marks = []; let last = -1, lastAt = 0
const cap = async (t, idx, tail = 0) => { if (last >= 0) { const wait = lastAt + DUR[last] * 1000 + 250 - Date.now(); if (wait > 0) await p.waitForTimeout(wait) }
  await p.evaluate(t => { let e = document.getElementById('cap'); if (!e) { e = document.createElement('div'); e.id = 'cap'
  e.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:99999;background:rgba(15,15,15,.92);color:#fff;padding:12px 26px;border-radius:999px;font:600 20px Inter,system-ui,sans-serif;box-shadow:0 10px 30px rgba(0,0,0,.35);max-width:1000px;text-align:center'; document.body.appendChild(e) } e.textContent = t }, t)
  last = idx; lastAt = Date.now(); marks[idx] = (lastAt - T0) / 1000; if (tail) await p.waitForTimeout(tail) }
const type = async (loc, v) => { await loc.click(); await loc.fill(''); await loc.pressSequentially(String(v), { delay: 28 }) }
const step = async (name, fn) => { try { await fn() } catch (e) { console.log('FAIL', name, String(e).split('\n').slice(0,3).join(' ').slice(0,260)) } }
await p.goto('http://127.0.0.1:8000/#/register'); await p.waitForTimeout(800)
await cap('NutriVanta: an India-first nutrition and meal-planning companion', 0)
await step('register', async () => { await type(p.getByLabel('Username'), 'demo' + Date.now()); await type(p.getByLabel(/^Password/), 'correct-horse-9'); await cap('Create an account. Use made-up details only.', 1); await p.getByRole('button', { name: 'Create account' }).click(); await p.waitForTimeout(1500) })
const next = async () => { await p.getByRole('button', { name: 'Next card' }).click(); await p.waitForTimeout(700) }
await step('profile', async () => {
  await p.goto('http://127.0.0.1:8000/#/profile'); await p.waitForTimeout(1200)
  await cap('Step 1: tell us about you', 2)
  await type(p.getByLabel('First name'), 'Asha'); await type(p.getByLabel('Age'), 34); await p.getByLabel('Sex').selectOption('female')
  await type(p.getByLabel('Height in cm'), 160); await type(p.getByLabel('Current weight in kg'), 70)
  await p.getByLabel('Weight goal').selectOption('loss'); await type(p.getByLabel('Target weight in kg'), 62); await p.getByLabel('Activity level').selectOption('light')
  await next(); await cap('Health answers keep the plan safe', 3)
  for (const s of await p.locator('.deck-card select').all()) await s.selectOption({ label: 'No' }).catch(() => {})
  await next(); await p.getByLabel('Food pattern').selectOption('vegetarian'); await p.getByLabel('I have nothing to leave out').check()
  await next(); await type(p.getByLabel(/Location/), 'Bhopal, Madhya Pradesh'); await cap('Your city shapes regional Indian meals', 4)
  await p.getByRole('button', { name: 'Indian', exact: true }).first().click().catch(() => {})
  await next(); await p.waitForTimeout(300)
  await p.getByRole('button', { name: /Save/ }).click(); await p.waitForTimeout(1500)
})
await step('assess', async () => {
  await p.goto('http://127.0.0.1:8000/#/dietitian'); await p.getByRole('heading', { level: 1, name: 'AI Dietitian' }).waitFor()
  await cap('Step 2: daily energy from fixed formulas', 5)
  await p.getByRole('button', { name: 'Run Assessment' }).click({ timeout: 2500 }).catch(() => {}); await p.waitForTimeout(2500)
  await p.getByRole('button', { name: 'Use this assessment' }).click({ timeout: 2500 }).catch(() => {}); await p.waitForTimeout(1500)
})
await step('plan', async () => {
  await p.getByRole('region', { name: 'Next step' }).getByRole('button', { name: 'Draft my 7-day plan' }).click()
  await p.getByRole('heading', { name: 'Week at a glance' }).waitFor({ timeout: 60000 }); await p.waitForTimeout(800)
  await cap('Step 3: a varied 7-day Indian meal plan', 6)
  await p.mouse.wheel(0, 650); await cap('Replace any dish; only that meal changes', 7)
  await p.mouse.wheel(0, -650)
  await p.getByRole('button', { name: /Approve (this version|plan)/ }).first().click(); await p.getByText(/^Approved \d{4}/).waitFor(); await cap('Step 4: you approve it. Nothing changes without your yes', 8)
})
await step('progress', async () => {
  await p.getByRole('button', { name: /Approved/ }).first().click({ timeout: 2500 }).catch(() => {}); await p.getByRole('button', { name: 'Ate it' }).first().click({ timeout: 4000 }).catch(() => {}); await p.waitForTimeout(1200)
  await p.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'My Progress', exact: true }).click(); await p.waitForTimeout(1500)
  await cap('Step 5: record what you ate', 9)
})
await step('recipes', async () => {
  await p.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Recipes', exact: true }).click(); await p.waitForSelector('.recipe-card')
  await type(p.getByLabel('Dish or ingredient'), 'palak paneer'); await cap('Browse 3,700+ recipes with honest nutrition', 10)
})
await step('ask', async () => {
  await p.getByRole('button', { name: 'Ask the AI Dietitian' }).click(); await p.waitForTimeout(1000)
  await type(p.getByLabel('Message to the AI Dietitian'), 'How much protein is in 100 g of paneer?'); await p.getByRole('button', { name: 'Send' }).click(); await p.waitForTimeout(4500)
  await cap('Ask anything. Answers come from real food data', 11)
})
await cap('NutriVanta: personal, India-first, transparent. A demo, not medical advice.', 12, 6600)
fs.writeFileSync(process.argv[4], JSON.stringify(marks))
await ctx.close(); await b.close()
