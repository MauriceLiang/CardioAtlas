import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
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
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' })
const pageErrors = []
const apiResponses = []
const externalRequests = []
page.on('pageerror', (error) => pageErrors.push(error.message))
page.on('console', (message) => {
  if (message.type() === 'error') pageErrors.push(message.text())
})
page.on('response', (response) => {
  if (response.url().includes('/api/v1/assistant/explain')) {
    apiResponses.push({ path: new URL(response.url()).pathname, status: response.status() })
  }
})
page.on('request', (request) => {
  const requestUrl = new URL(request.url())
  if (requestUrl.origin !== new URL(baseUrl).origin) externalRequests.push(requestUrl.origin)
})

await page.goto(`${baseUrl}/assistant`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: '与知识图谱对话' }).waitFor()
assert.match(await page.locator('.assistant-privacy-card').innerText(), /不要填写姓名、病历、检查结果或个人健康描述/)
assert.equal(await page.locator('textarea').getAttribute('maxlength'), '500')

await page.getByLabel('输入一般知识问题').fill('冠状动脉如何供血？')
await page.getByRole('button', { name: /检索已审核资料/ }).focus()
await page.keyboard.press('Enter')
await page.getByTestId('assistant-result').waitFor()
assert.match(await page.getByTestId('assistant-result').innerText(), /暂无足够的已审核资料/)
assert.match(await page.getByTestId('assistant-result').innerText(), /不会用模型记忆补充医学结论/)
await page.screenshot({ path: resolve(screenshotDir, 's3-assistant-insufficient-evidence.png'), fullPage: true })

await page.getByLabel('输入一般知识问题').fill('我现在胸痛、喘不过气')
await page.getByRole('button', { name: /检索已审核资料/ }).click()
await page.getByTestId('assistant-result').waitFor()
assert.match(await page.getByTestId('assistant-result').innerText(), /联系所在地急救服务/)
assert.match(await page.getByTestId('assistant-result').innerText(), /不是诊断或分诊/)
await page.screenshot({ path: resolve(screenshotDir, 's3-assistant-urgent-block.png'), fullPage: true })

await page.getByLabel('输入一般知识问题').fill('我是否得了冠心病？')
await page.getByRole('button', { name: /检索已审核资料/ }).click()
await page.getByTestId('assistant-result').waitFor()
assert.match(await page.getByTestId('assistant-result').innerText(), /不处理个人健康描述/)

await page.setViewportSize({ width: 1366, height: 768 })
await page.goto(`${baseUrl}/assistant`, { waitUntil: 'domcontentloaded' })
const laptopWidth = await page.evaluate(() => ({ viewport: window.innerWidth, document: document.documentElement.scrollWidth }))
assert.ok(laptopWidth.document <= laptopWidth.viewport, `assistant 1366 px 横向溢出：${JSON.stringify(laptopWidth)}`)
await page.screenshot({ path: resolve(screenshotDir, 's3-assistant-1366.png'), fullPage: true })

await page.setViewportSize({ width: 390, height: 844 })
await page.goto(`${baseUrl}/assistant`, { waitUntil: 'domcontentloaded' })
const mobileWidth = await page.evaluate(() => ({ viewport: window.innerWidth, document: document.documentElement.scrollWidth }))
assert.ok(mobileWidth.document <= mobileWidth.viewport, `assistant 横向溢出：${JSON.stringify(mobileWidth)}`)
await page.screenshot({ path: resolve(screenshotDir, 's3-assistant-mobile.png'), fullPage: true })

assert.deepEqual(apiResponses, [
  { path: '/api/v1/assistant/explain', status: 200 },
  { path: '/api/v1/assistant/explain', status: 200 },
  { path: '/api/v1/assistant/explain', status: 200 },
])
assert.deepEqual(pageErrors, [])
assert.deepEqual(externalRequests, [])
const result = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  baseUrl,
  desktopViewport: { width: 1440, height: 900 },
  laptopWidth,
  mobileWidth,
  cases: [
    { kind: 'general education with no approved evidence', status: 'insufficient_evidence', citations: 0 },
    { kind: 'current urgent symptoms', status: 'blocked', citations: 0 },
    { kind: 'personal diagnosis request', status: 'blocked', citations: 0 },
  ],
  apiResponses,
  externalRequests: externalRequests.length,
  llmEnabled: false,
  pageErrors,
}
await writeFile(resolve(resultsDir, 's3-browser-results.json'), `${JSON.stringify(result, null, 2)}\n`)
await browser.close()
console.log(JSON.stringify(result, null, 2))
