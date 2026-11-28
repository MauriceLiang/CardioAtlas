import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { dirname } from 'node:path'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const releaseEvidence = Boolean(process.env.CARDIOATLAS_EVIDENCE_DIR)
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence')
const screenshotDir = releaseEvidence ? resolve(evidenceDir, 'screenshots') : evidenceDir
const resultsDir = releaseEvidence ? resolve(evidenceDir, 'test-results') : evidenceDir
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
await Promise.all([mkdir(screenshotDir, { recursive: true }), mkdir(resultsDir, { recursive: true })])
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
    || response.url().includes('/api/v1/present/topics')) {
    apiResponses.push({ path: new URL(response.url()).pathname, status: response.status() })
  }
  if (response.status() >= 400) {
    pageErrors.push(`${response.status()} ${response.url()}`)
  }
})

async function waitForAnyVisible(selectors) {
  await Promise.race(selectors.map((selector) => page.locator(selector).first().waitFor({ state: 'visible' })))
}

const healthResponse = await page.request.get(`${baseUrl}/api/v1/health`)
assert.equal(healthResponse.status(), 200)
const health = await healthResponse.json()

await page.goto(`${baseUrl}/atlas/symptoms`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: '症状与表现学习' }).waitFor()
await waitForAnyVisible(['[data-testid="symptoms-empty"]', '.symptom-list .topic-choice'])
const symptomCount = await page.locator('.symptom-list .topic-choice').count()
assert.match(await page.locator('.education-notice').innerText(), /若急症正在发生，请联系当地急救服务/)
assert.equal(await page.locator('main input, main textarea').count(), 0)
await page.screenshot({ path: resolve(screenshotDir, 's2-symptoms.png'), fullPage: true })

await page.goto(`${baseUrl}/flow`, { waitUntil: 'domcontentloaded' })
await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('mode') === 'whole' && url.searchParams.get('phase') === 'systemic-venous-return')
await page.getByRole('heading', { name: '心脏血液循环' }).waitFor()
await page.locator('.heart-canvas-host[data-state="ready"]').waitFor({ timeout: 30000 })
assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-model-mode'), 'reference')
assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-path-points'), '560')
assert.match(await page.locator('.flow-route-card').innerText(), /下腔静脉 → 右心房/)
await page.locator('.flow-phase-nav button').filter({ hasText: '右心流出' }).click()
await page.locator('.heart-canvas-host[data-flow-phase="right-heart-pulmonary-outflow"]').waitFor({ state: 'visible' })
assert.match(await page.locator('.flow-route-card').innerText(), /右心房[\s\S]*右心室[\s\S]*肺动脉干/)
await page.screenshot({ path: resolve(screenshotDir, 's2-whole-heart-flow-3d.png'), fullPage: true })

await page.goto(`${baseUrl}/atlas/topics`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: '专题讲解与讲义' }).waitFor()
await waitForAnyVisible(['[data-testid="presentation-empty"]', '.education-list .topic-choice'])
const topicCount = await page.locator('.education-list .topic-choice').count()
const presentationEmpty = page.getByTestId('presentation-empty')
if (topicCount === 0) {
  const presentationEmptyText = await presentationEmpty.innerText()
  assert.match(presentationEmptyText, /暂无当前可用的讲解脚本/)
  assert.doesNotMatch(presentationEmptyText, /候选提示|draft|审核|批准|待审/i)
}
await page.screenshot({ path: resolve(screenshotDir, 's2-atlas-topics.png'), fullPage: true })

assert.deepEqual(apiResponses, [
  { path: '/api/v1/symptoms', status: 200 },
  { path: '/api/v1/present/topics', status: 200 },
])

const mobileWidths = []
for (const path of ['/atlas/symptoms', '/flow?mode=whole&phase=systemic-venous-return', '/atlas/topics']) {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(`${baseUrl}${path}`, { waitUntil: 'domcontentloaded' })
  await page.locator(path.startsWith('/flow') ? '.flow-viewer' : '.education-panel').first().waitFor()
  const width = await page.evaluate(() => ({ viewport: window.innerWidth, document: document.documentElement.scrollWidth }))
  assert.ok(width.document <= width.viewport, `${path} 横向溢出：${JSON.stringify(width)}`)
  mobileWidths.push({ path, ...width })
}

assert.deepEqual(pageErrors, [])
const uniqueApiResponses = [...new Map(apiResponses.map((response) => [response.path, response])).values()]
assert.deepEqual(uniqueApiResponses, [
  { path: '/api/v1/symptoms', status: 200 },
  { path: '/api/v1/present/topics', status: 200 },
])
const result = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  baseUrl,
  desktopViewport: { width: 1440, height: 900 },
  pages: ['/atlas/symptoms', '/flow', '/atlas/topics'],
  contentMode: health.data.services.content,
  availableContentCounts: { symptoms: symptomCount, presentationTopics: topicCount },
  apiResponses: uniqueApiResponses,
  apiCallCount: apiResponses.length,
  mobileWidths,
  personalHealthInputFields: 0,
  emergencyNotice: 'generic local emergency services prompt shown on symptom page',
  pageErrors,
}
await writeFile(resolve(resultsDir, 's2-browser-results.json'), `${JSON.stringify(result, null, 2)}\n`)
await browser.close()
console.log(JSON.stringify(result, null, 2))
