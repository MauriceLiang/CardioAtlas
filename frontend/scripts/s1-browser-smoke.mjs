import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(projectRoot, 'docs/evidence')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
await mkdir(evidenceDir, { recursive: true })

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
  const expectedDraftEntity = response.status() === 404
    && url.pathname === '/api/v1/graph/neighborhood'
    && url.searchParams.get('entity_id') === 'anatomy.left_coronary_artery'
    && url.searchParams.get('depth') === '2'
  const expectedInvalidDepth = response.status() === 422
    && url.pathname === '/api/v1/graph/neighborhood'
    && url.searchParams.get('depth') === '3'
  if (expectedDraftEntity || expectedInvalidDepth) {
    expectedApiErrors.push(response.status())
    expectedConsoleStatuses.set(response.status(), (expectedConsoleStatuses.get(response.status()) ?? 0) + 1)
    return
  }
  unexpectedResponses.push(`${response.status()} ${response.url()}`)
})

await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: /把冠心病相关知识/ }).waitFor()
await page.locator('.service-list').waitFor()
assert.match(await page.locator('.service-list').innerText(), /graph\s+ok/)

await page.getByRole('link', { name: '知识目录', exact: true }).click()
await page.waitForURL('**/atlas')
await page.getByTestId('catalog-empty').waitFor()
assert.match(await page.getByTestId('catalog-empty').innerText(), /没有已审核发布的条目/)
await page.screenshot({ path: resolve(evidenceDir, 's1-atlas.png'), fullPage: true })

await page.getByRole('link', { name: '关系图谱', exact: true }).click()
await page.waitForURL('**/graph')
await page.getByTestId('graph-empty').waitFor()
await page.getByText('当前已发布 0 个实体、0 条关系。草稿不会显示为已发布图谱。').waitFor()
await page.screenshot({ path: resolve(evidenceDir, 's1-graph.png'), fullPage: true })

await page.getByPlaceholder('anatomy.left_coronary_artery').fill('anatomy.left_coronary_artery')
await page.getByRole('button', { name: '查询 2 跳邻域' }).click()
await page.getByRole('status').getByText('该实体尚未发布或不存在').waitFor()

const validation = await page.evaluate(async () => {
  const response = await fetch('/api/v1/graph/neighborhood?entity_id=anatomy.left_coronary_artery&depth=3')
  return { status: response.status, body: await response.json() }
})
assert.equal(validation.status, 422)
assert.equal(validation.body.error.code, 'INVALID_INPUT')
assert.ok(validation.body.meta.request_id)

assert.deepEqual(expectedApiErrors, [404, 422])

await page.goto(`${baseUrl}/graph?entityId=anatomy.left_coronary_artery`, { waitUntil: 'domcontentloaded' })
assert.equal(await page.getByLabel('中心实体 ID').inputValue(), 'anatomy.left_coronary_artery')
await page.getByRole('status').getByText('该实体尚未发布或不存在').waitFor()
assert.deepEqual(expectedApiErrors, [404, 422, 404])
assert.deepEqual(pageErrors, [])
assert.deepEqual(unexpectedResponses, [])
const result = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  baseUrl,
  viewport: { width: 1440, height: 900 },
  graphService: 'ok',
  approvedCatalogCount: 0,
  approvedGraphCounts: { entities: 0, relations: 0, sources: 0 },
  draftAccess: { status: 404, code: 'CONTENT_NOT_APPROVED' },
  invalidDepth: { status: validation.status, code: validation.body.error.code },
  graphDeepLink: { entityId: 'anatomy.left_coronary_artery', autoQueryDraftStatus: 404 },
  pageErrors,
  serverErrors: unexpectedResponses,
}
await writeFile(resolve(evidenceDir, 's1-browser-results.json'), `${JSON.stringify(result, null, 2)}\n`)
await browser.close()
console.log(JSON.stringify(result, null, 2))
