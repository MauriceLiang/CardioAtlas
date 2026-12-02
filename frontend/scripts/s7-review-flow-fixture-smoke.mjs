import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/release/2026-11-17-be4de5c')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const resultsDir = resolve(evidenceDir, 'test-results')
const screenshotDir = resolve(evidenceDir, 'screenshots')
await Promise.all([mkdir(resultsDir, { recursive: true }), mkdir(screenshotDir, { recursive: true })])

const meta = { request_id: 'qa-fixture', schema_version: '1.3.0' }
const envelope = (data) => ({ data, meta })
const source = {
  id: 'source.fixture',
  title: 'QA fixture source (not a real reference)',
  url: 'https://example.test/fixture-source',
  licenseNote: 'Synthetic UI test fixture only; not a medical source.',
  checkedAt: '2026-11-17',
}
const symptom = {
  id: 'symptom.fixture_chest_discomfort',
  kind: 'symptom',
  zhName: '胸部不适（QA 夹具）',
  enName: 'Fixture chest discomfort',
  summary: 'Synthetic fixture for route and source rendering only.',
  sourceIds: [source.id],
  renderMode: 'none',
  reviewStatus: 'approved',
}
const artery = {
  id: 'anatomy.left_coronary_artery',
  kind: 'anatomy',
  zhName: '左冠状动脉（QA 夹具）',
  enName: 'Fixture left coronary artery',
  summary: 'Synthetic fixture only; not an approved medical statement.',
  sourceIds: [source.id],
  renderMode: 'mesh',
  reviewStatus: 'approved',
}
const edge = {
  id: 'relation.fixture_symptom_to_anatomy',
  fromId: symptom.id,
  toId: artery.id,
  type: 'fixture_association',
  statementId: 'statement.fixture',
  sourceIds: [source.id],
}
const graph = {
  nodes: [
    { id: symptom.id, kind: 'symptom', label: symptom.zhName },
    { id: artery.id, kind: 'anatomy', label: artery.zhName, renderMode: 'mesh' },
  ],
  edges: [edge],
  sources: [source],
  graphVersion: 'fixture-only',
}
const visualManifest = {
  assetVersion: 'fixture-only',
  meshMappings: [{ entityId: artery.id, meshNames: ['VH_M_left_coronary_artery'], renderMode: 'mesh' }],
  sceneIds: [],
  license: 'Fixture response only; local mesh remains covered by its own source license.',
}

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}),
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const errors = []
const failedResponses = []
const externalRequests = []
const requests = []
page.on('pageerror', (error) => errors.push(error.message))
page.on('response', (response) => {
  if (response.status() >= 400) failedResponses.push(`${response.status()} ${response.url()}`)
})
page.on('request', (request) => {
  requests.push(new URL(request.url()).pathname)
  if (new URL(request.url()).origin !== new URL(baseUrl).origin) externalRequests.push(request.url())
})

await page.route('**/api/v1/**', async (route) => {
  const request = route.request()
  const url = new URL(request.url())
  const path = url.pathname
  if (path === '/api/v1/health') {
    return route.fulfill({ status: 200, contentType: 'application/json',
      body: JSON.stringify(envelope({ status: 'degraded', services: { content: 'awaiting_review' }, versions: {} })) })
  }
  if (request.method() === 'GET' && path === '/api/v1/visual/manifest') {
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(envelope(visualManifest)) })
  }
  if (request.method() === 'GET' && path === '/api/v1/visual/mesh-education') {
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(envelope({
        sourceConceptId: url.searchParams.get('source_concept_id') || 'UBERON:0001626',
        title: 'QA fixture structure',
        textZh: 'Synthetic fixture only; not medical content.',
        sourceIds: [source.id],
        sources: [source],
        disclaimer: 'QA fixture only.',
      })),
    })
  }
  if (request.method() === 'GET' && path === '/api/v1/catalog/entities') {
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(envelope({ items: [symptom, artery], total: 2, page: 1 })) })
  }
  if (request.method() === 'GET' && path === `/api/v1/catalog/entities/${symptom.id}`) {
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(envelope({ entity: symptom, sourceIds: [source.id], visual: {} })) })
  }
  if (request.method() === 'GET' && path === `/api/v1/catalog/entities/${artery.id}`) {
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(envelope({ entity: artery, sourceIds: [source.id], visual: {} })) })
  }
  if (request.method() === 'GET' && path === `/api/v1/catalog/sources/${source.id}`) {
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(envelope(source)) })
  }
  if (request.method() === 'GET' && path === '/api/v1/graph/stats') {
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(envelope({ entityCount: 2, relationCount: 1, sourceCount: 1, graphVersion: 'fixture-only' })) })
  }
  if (request.method() === 'GET' && path === '/api/v1/graph/neighborhood') {
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(envelope(graph)) })
  }
  return route.fulfill({
    status: 404,
    contentType: 'application/json',
    body: JSON.stringify({ error: { code: 'NOT_FOUND', message: `No fixture for ${request.method()} ${path}` }, meta }),
  })
})

try {
  await page.goto(`${baseUrl}/atlas?entityId=${encodeURIComponent(symptom.id)}`, { waitUntil: 'domcontentloaded' })
  await page.getByRole('heading', { name: symptom.zhName }).waitFor()
  await page.locator('.entity-sources .source-list summary').click()
  await page.getByRole('link', { name: source.title, exact: true }).waitFor()
  assert.match(await page.locator('.entity-sources .source-card').innerText(), /not a medical source/)
  await page.locator('.related-entity-list button').filter({ hasText: artery.zhName }).click()
  await page.waitForURL((url) => url.pathname === '/atlas' && url.searchParams.get('entityId') === artery.id)
  await page.getByRole('heading', { name: artery.zhName }).waitFor()
  await page.getByRole('button', { name: '查看图谱' }).click()
  await page.locator('.graph-drawer-panel').waitFor({ state: 'visible' })
  await page.locator('.graph-drawer-panel .chat-subgraph-relations').waitFor({ state: 'visible' })
  assert.match(await page.locator('.graph-drawer-panel').innerText(), /2 个实体 · 1 条关系/)
  await page.locator('.graph-drawer-open').click()
  await page.waitForURL((url) => url.pathname === '/graph' && url.searchParams.get('entityId') === artery.id)
  await page.locator('.graph-accessible-index summary').click()
  await page.getByRole('button', { name: artery.zhName, exact: true }).waitFor()
  await page.getByRole('button', { name: artery.zhName, exact: true }).click()
  await page.getByRole('heading', { name: '实体详情' }).waitFor()
  await page.locator('.graph-relation-rail .source-list summary').click()
  await page.getByRole('link', { name: source.title, exact: true }).waitFor()
  await page.locator('.graph-relation-rail').getByRole('link', { name: '在 3D 中定位' }).click()
  await page.waitForURL((url) => url.pathname === '/explore' && url.searchParams.get('entityId') === artery.id)
  await page.locator('[data-model-mode="reference"][data-testid="asset-loading"][data-state="ready"]').waitFor({ timeout: 30000 })
  await page.waitForFunction((entityId) => document.querySelector('[data-testid="selected-entity"]')?.getAttribute('data-entity-id') === entityId, artery.id)
  assert.equal(await page.locator('[data-testid="selected-mesh"]').innerText(), '左冠状动脉')

  const screenshot = resolve(screenshotDir, 's7-review-flow-fixture.png')
  await page.screenshot({ path: screenshot, fullPage: true })
  assert.deepEqual(errors, [])
  assert.deepEqual(failedResponses, [])
  assert.deepEqual(externalRequests, [])
  const result = {
    result: 'PASS',
    fixtureOnly: true,
    checkedAt: new Date().toISOString(),
    journey: [
      `/atlas?entityId=${symptom.id} with related entry and source`,
      '/atlas?entityId=anatomy.left_coronary_artery',
      '/graph?entityId=anatomy.left_coronary_artery with node details and source',
      '/explore?entityId=anatomy.left_coronary_artery with HRA mesh focus',
    ],
    fixtureSource: source.id,
    externalRequests: 0,
    failedResponses,
    pageErrors: errors,
    requestPaths: [...new Set(requests)],
    screenshot,
  }
  await writeFile(resolve(resultsDir, 's7-review-flow-fixture.json'), `${JSON.stringify(result, null, 2)}\n`)
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser.close()
}
