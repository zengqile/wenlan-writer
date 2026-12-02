import { chromium } from 'playwright-core'
import fs from 'node:fs'

const browserPath = process.env.BROWSER_PATH
const base = process.env.WENLAN_URL || 'http://127.0.0.1:8000'
const out = process.env.QA_OUT || '../artifacts'
fs.mkdirSync(out, { recursive: true })

const browser = await chromium.launch(
  browserPath ? { executablePath: browserPath, headless: true } : { channel: 'msedge', headless: true },
)
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 })
const errors = []
page.on('console', (msg) => {
  if (msg.type() === 'error') errors.push(`console: ${msg.text()}`)
})
page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))

await page.goto(`${base}/`, { waitUntil: 'networkidle' })
await page.waitForSelector('.hero h1')
await page.waitForTimeout(600)
await page.screenshot({ path: `${out}/home.png`, fullPage: true })

const textarea = page.locator('.composer textarea')
await textarea.fill('推进政务服务“一网通办”提质增效，2027年一季度前完成窗口整合与数据共享')
await page.locator('.composer .send-button').click()
await page.waitForURL(/\/write/, { timeout: 30000 })
await page.waitForSelector('.draft-title', { timeout: 120000 })
await page.waitForTimeout(1200)
await page.screenshot({ path: `${out}/workspace.png`, fullPage: false })
const draftTitle = await page.locator('.draft-title').first().innerText()
const score = await page.locator('.inline-score').first().innerText().catch(() => 'no-score')
const stages = await page.locator('.pipeline-card > strong').allInnerTexts()
const materialCount = await page.locator('.material-card').count()

await page.goto(`${base}/library`, { waitUntil: 'networkidle' })
await page.waitForTimeout(500)
await page.screenshot({ path: `${out}/library.png`, fullPage: true })

await page.goto(`${base}/history`, { waitUntil: 'networkidle' })
await page.waitForTimeout(500)
await page.screenshot({ path: `${out}/history.png`, fullPage: true })

console.log(JSON.stringify({ draftTitle, score, stages, materialCount, errors }, null, 2))
await browser.close()
