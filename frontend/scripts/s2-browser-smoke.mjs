import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { dirname } from 'node:path'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(projectRoot, 'docs/evidence')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const pageErrors = []
const apiResponses = []
page.on('pageerror', (error) => pageErrors.push(error.message))
page.on('response', (response) => {
  if (response.url().includes('/api/v1/symptoms')
    || response.url().includes('/api/v1/mechanisms')
    || response.url().includes('/api/v1/present/topics')) {
    apiResponses.push({ path: new URL(response.url()).pathname, status: response.status() })
  }
  if (response.status() >= 400) pageErrors.push(`${response.status()} ${response.url()}`)
})

await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: /把冠心病相关知识/ }).waitFor()

await page.getByRole('link', { name: '症状学习' }).click()
await page.waitForURL('**/symptoms')
await page.getByTestId('symptoms-empty').waitFor()
assert.match(await page.locator('.education-notice').innerText(), /若急症正在发生，请联系当地急救服务/)
assert.equal(await page.locator('main input, main textarea').count(), 0)
await page.screenshot({ path: resolve(evidenceDir, 's2-symptoms.png'), fullPage: true })

await page.getByRole('link', { name: '供血机制' }).click()
await page.waitForURL('**/mechanism')
await page.getByTestId('mechanism-empty').waitFor()
await page.screenshot({ path: resolve(evidenceDir, 's2-mechanism.png'), fullPage: true })

await page.getByRole('link', { name: '宣教讲解' }).click()
await page.waitForURL('**/present')
await page.getByTestId('presentation-empty').waitFor()
assert.match(await page.getByTestId('presentation-empty').innerText(), /不依赖 LLM/)
await page.screenshot({ path: resolve(evidenceDir, 's2-present.png'), fullPage: true })

assert.deepEqual(apiResponses, [
  { path: '/api/v1/symptoms', status: 200 },
  { path: '/api/v1/mechanisms', status: 200 },
  { path: '/api/v1/present/topics', status: 200 },
])

const mobileWidths = []
for (const path of ['/symptoms', '/mechanism', '/present']) {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(`${baseUrl}${path}`, { waitUntil: 'domcontentloaded' })
  await page.locator('.education-panel').waitFor()
  const width = await page.evaluate(() => ({ viewport: window.innerWidth, document: document.documentElement.scrollWidth }))
  assert.ok(width.document <= width.viewport, `${path} 横向溢出：${JSON.stringify(width)}`)
  mobileWidths.push({ path, ...width })
}

assert.deepEqual(pageErrors, [])
const uniqueApiResponses = [...new Map(apiResponses.map((response) => [response.path, response])).values()]
assert.deepEqual(uniqueApiResponses, [
  { path: '/api/v1/symptoms', status: 200 },
  { path: '/api/v1/mechanisms', status: 200 },
  { path: '/api/v1/present/topics', status: 200 },
])
const result = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  baseUrl,
  desktopViewport: { width: 1440, height: 900 },
  pages: ['/symptoms', '/mechanism', '/present'],
  approvedContentCounts: { symptoms: 0, mechanisms: 0, presentationTopics: 0 },
  apiResponses: uniqueApiResponses,
  apiCallCount: apiResponses.length,
  mobileWidths,
  personalHealthInputFields: 0,
  emergencyNotice: 'generic local emergency services prompt shown on symptom page',
  pageErrors,
}
await writeFile(resolve(evidenceDir, 's2-browser-results.json'), `${JSON.stringify(result, null, 2)}\n`)
await browser.close()
console.log(JSON.stringify(result, null, 2))
