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
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const pageErrors = []
const unexpectedResponses = []
const expectedApiErrors = []
const expectedConsoleStatuses = new Map()
page.on('pageerror', (error) => pageErrors.push(error.message))
page.on('console', (message) => {
  if (message.type() !== 'error') return
  const expectedStatus = [404, 422].find((status) => message.text().includes(`status of ${status} (`))
  if (expectedStatus && (expectedConsoleStatuses.get(expectedStatus) ?? 0) > 0) {
    expectedConsoleStatuses.set(expectedStatus, expectedConsoleStatuses.get(expectedStatus) - 1)
    return
  }
  pageErrors.push(message.text())
})
page.on('response', (response) => {
  if (response.status() < 400) return
  const url = new URL(response.url())
  const expectedInvalidDepth = response.status() === 422
    && url.pathname === '/api/v1/graph/neighborhood'
    && url.searchParams.get('depth') === '3'
  if (expectedInvalidDepth) {
    expectedApiErrors.push(response.status())
    expectedConsoleStatuses.set(response.status(), (expectedConsoleStatuses.get(response.status()) ?? 0) + 1)
    return
  }
  unexpectedResponses.push(`${response.status()} ${response.url()}`)
})

await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: /探索心脏[\s\S]*认识冠心病/ }).waitFor()
await page.locator('.home-showcase').waitFor()

await page.getByRole('link', { name: '医学百科', exact: true }).click()
await page.waitForURL('**/atlas')
await page.locator('.entity-row').first().waitFor()
await page.screenshot({ path: resolve(screenshotDir, 's1-atlas.png'), fullPage: true })

await page.getByRole('link', { name: '知识图谱', exact: true }).click()
await page.waitForURL('**/graph')
await page.locator('.graph-accessible-index summary').waitFor()
await page.screenshot({ path: resolve(screenshotDir, 's1-graph.png'), fullPage: true })

const approvedAccess = await page.evaluate(async () => {
  const response = await fetch('/api/v1/graph/neighborhood?entity_id=anatomy.left_coronary_artery&depth=2')
  return { status: response.status, body: await response.json() }
})
assert.equal(approvedAccess.status, 200)
assert.ok(approvedAccess.body.data.nodes.length > 0)

const validation = await page.evaluate(async () => {
  const response = await fetch('/api/v1/graph/neighborhood?entity_id=anatomy.left_coronary_artery&depth=3')
  return { status: response.status, body: await response.json() }
})
assert.equal(validation.status, 422)
assert.equal(validation.body.error.code, 'INVALID_INPUT')
assert.ok(validation.body.meta.request_id)

assert.deepEqual(expectedApiErrors, [422])

await page.goto(`${baseUrl}/graph?entityId=anatomy.left_coronary_artery`, { waitUntil: 'domcontentloaded' })
assert.equal(new URL(page.url()).searchParams.get('entityId'), 'anatomy.left_coronary_artery')
await page.locator('.graph-accessible-index summary').waitFor()
assert.deepEqual(expectedApiErrors, [422])
assert.deepEqual(pageErrors, [])
assert.deepEqual(unexpectedResponses, [])
const catalogResponse = await page.request.get(`${baseUrl}/api/v1/catalog/entities`)
const catalogPayload = await catalogResponse.json()
const result = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  baseUrl,
  viewport: { width: 1440, height: 900 },
  graphService: 'ok',
  approvedCatalogCount: catalogPayload.data.total,
  approvedGraphCounts: { entities: approvedAccess.body.data.nodes.length, relations: approvedAccess.body.data.edges.length },
  approvedAccess: { status: approvedAccess.status, nodes: approvedAccess.body.data.nodes.length },
  invalidDepth: { status: validation.status, code: validation.body.error.code },
  graphDeepLink: { entityId: 'anatomy.left_coronary_artery', visible: true },
  pageErrors,
  serverErrors: unexpectedResponses,
}
await writeFile(resolve(resultsDir, 's1-browser-results.json'), `${JSON.stringify(result, null, 2)}\n`)
await browser.close()
console.log(JSON.stringify(result, null, 2))
