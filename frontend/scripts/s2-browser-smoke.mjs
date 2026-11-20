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
    || response.url().includes('/api/v1/visual/scenes/scene.coronary_stenosis')
    || response.url().includes('/api/v1/present/topics')) {
    apiResponses.push({ path: new URL(response.url()).pathname, status: response.status() })
  }
  if (response.status() >= 400 && !response.url().includes('/api/v1/visual/scenes/scene.coronary_stenosis')) {
    pageErrors.push(`${response.status()} ${response.url()}`)
  }
})

await page.goto(`${baseUrl}/symptoms`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: '症状与表现学习' }).waitFor()
await page.getByTestId('symptoms-empty').waitFor()
assert.match(await page.locator('.education-notice').innerText(), /若急症正在发生，请联系当地急救服务/)
assert.equal(await page.locator('main input, main textarea').count(), 0)
await page.screenshot({ path: resolve(screenshotDir, 's2-symptoms.png'), fullPage: true })

await page.goto(`${baseUrl}/mechanism`, { waitUntil: 'domcontentloaded' })
await page.waitForURL((url) => url.pathname === '/explore' && url.searchParams.get('demo') === 'coronary_stenosis')
await page.getByRole('heading', { name: '冠脉供血与狭窄原理' }).waitFor()
await page.locator('.flow-demo-status.is-empty').waitFor()
const mechanismEmptyText = await page.locator('.flow-demo-status.is-empty').innerText()
assert.match(mechanismEmptyText, /当前没有已发布的课程示意步骤/)
assert.doesNotMatch(mechanismEmptyText, /draft|审核|批准|待审/i)
await page.screenshot({ path: resolve(screenshotDir, 's2-coronary-flow-3d.png'), fullPage: true })

await page.goto(`${baseUrl}/present`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: '专题讲解与讲义' }).waitFor()
await page.getByTestId('presentation-empty').waitFor()
const presentationEmptyText = await page.getByTestId('presentation-empty').innerText()
assert.match(presentationEmptyText, /暂无当前可用的讲解脚本/)
assert.doesNotMatch(presentationEmptyText, /候选提示|draft|审核|批准|待审/i)
await page.screenshot({ path: resolve(screenshotDir, 's2-present.png'), fullPage: true })

assert.deepEqual(apiResponses, [
  { path: '/api/v1/symptoms', status: 200 },
  { path: '/api/v1/visual/scenes/scene.coronary_stenosis', status: 404 },
  { path: '/api/v1/present/topics', status: 200 },
])

const mobileWidths = []
for (const path of ['/symptoms', '/explore?mode=previous&demo=coronary_stenosis', '/present']) {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(`${baseUrl}${path}`, { waitUntil: 'domcontentloaded' })
  await page.locator(path.startsWith('/explore') ? '.viewer-card' : '.education-panel').first().waitFor()
  const width = await page.evaluate(() => ({ viewport: window.innerWidth, document: document.documentElement.scrollWidth }))
  assert.ok(width.document <= width.viewport, `${path} 横向溢出：${JSON.stringify(width)}`)
  mobileWidths.push({ path, ...width })
}

assert.deepEqual(pageErrors, [])
const uniqueApiResponses = [...new Map(apiResponses.map((response) => [response.path, response])).values()]
assert.deepEqual(uniqueApiResponses, [
  { path: '/api/v1/symptoms', status: 200 },
  { path: '/api/v1/visual/scenes/scene.coronary_stenosis', status: 404 },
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
await writeFile(resolve(resultsDir, 's2-browser-results.json'), `${JSON.stringify(result, null, 2)}\n`)
await browser.close()
console.log(JSON.stringify(result, null, 2))
