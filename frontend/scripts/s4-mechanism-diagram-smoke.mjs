import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright'

const projectRoot = resolve(import.meta.dirname, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/release/2026-11-17-be4de5c')
const screenshotDir = resolve(evidenceDir, 'screenshots')
const resultsDir = resolve(evidenceDir, 'test-results')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const outputPath = process.env.CARDIOATLAS_SCREENSHOT || resolve(screenshotDir, 'mechanism-fixture.png')
await Promise.all([mkdir(screenshotDir, { recursive: true }), mkdir(resultsDir, { recursive: true })])
const steps = [
  { stepId: 'healthy', label: '通畅血管概念', visualAction: { type: 'show_diagram', targetId: 'mechanism.coronary_stenosis', sceneId: 'scene.coronary_stenosis', parameters: { step: 'healthy' } }, sourceIds: ['source.fixture'] },
  { stepId: 'plaque', label: '斑块形成概念', visualAction: { type: 'show_diagram', targetId: 'mechanism.coronary_stenosis', sceneId: 'scene.coronary_stenosis', parameters: { step: 'plaque' } }, sourceIds: ['source.fixture'] },
  { stepId: 'narrowed', label: '管腔变窄概念', visualAction: { type: 'show_diagram', targetId: 'mechanism.coronary_stenosis', sceneId: 'scene.coronary_stenosis', parameters: { step: 'narrowed' } }, sourceIds: ['source.fixture'] },
  { stepId: 'reduced_supply_concept', label: '供血受限概念', visualAction: { type: 'show_diagram', targetId: 'mechanism.coronary_stenosis', sceneId: 'scene.coronary_stenosis', parameters: { step: 'reduced_supply_concept' } }, sourceIds: ['source.fixture'] },
]
const fixtureEnvelope = {
  data: {
    sceneId: 'scene.coronary_stenosis',
    kind: 'conceptual_coronary_stenosis',
    disclaimer: 'fixture only：医学原理示意，不代表患者真实影像，也不是定量仿真。',
    steps,
  },
  meta: { request_id: 'fixture', schema_version: '1.3.0' },
}

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}),
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' })
const errors = []
const externalRequests = []
page.on('pageerror', (error) => errors.push(error.message))
page.on('console', (message) => {
  if (message.type() === 'error') errors.push(message.text())
})
page.on('request', (request) => {
  if (new URL(request.url()).origin !== new URL(baseUrl).origin) externalRequests.push(request.url())
})
await page.route('**/api/v1/visual/scenes/scene.coronary_stenosis', (route) => route.fulfill({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify(fixtureEnvelope),
}))
await page.route('**/api/v1/health', (route) => route.fulfill({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify({
    data: { status: 'degraded', services: { content: 'awaiting_review' }, versions: {} },
    meta: { request_id: 'fixture', schema_version: '1.3.0' },
  }),
}))
// MechanismView loads the list before it follows the explicit scene deep link.
// Keep this route fixture-only so the smoke test does not depend on a live graph API.
await page.route('**/api/v1/mechanisms', (route) => route.fulfill({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify({
    data: { items: [] },
    meta: { request_id: 'fixture', schema_version: '1.3.0' },
  }),
}))
await page.route('**/api/v1/catalog/sources/source.fixture', (route) => route.fulfill({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify({
    data: {
      id: 'source.fixture',
      title: 'Fixture source (not a real reference)',
      url: 'https://example.test/fixture-source',
      licenseNote: 'Test fixture only; no external material included.',
      checkedAt: '2026-11-17',
    },
    meta: { request_id: 'fixture', schema_version: '1.3.0' },
  }),
}))

try {
  await page.goto(`${baseUrl}/mechanism?sceneId=scene.coronary_stenosis`, { waitUntil: 'domcontentloaded' })
  const diagram = page.locator('.stenosis-diagram')
  await diagram.waitFor()
  assert.equal(await diagram.getAttribute('data-stage'), 'healthy')
  assert.equal(await diagram.locator('.diagram-plaque path').count(), 0)
  assert.equal(await diagram.locator('.diagram-flow path').count(), 3)

  await page.getByRole('button', { name: '下一步' }).click()
  assert.equal(await diagram.getAttribute('data-stage'), 'plaque')
  await page.getByRole('button', { name: '上一步' }).click()
  assert.equal(await diagram.getAttribute('data-stage'), 'healthy')
  await page.getByRole('button', { name: '播放' }).click()
  await page.getByRole('status').getByText(/正在按步骤播放原理示意/).waitFor()
  await page.waitForFunction(() => document.querySelector('.stenosis-diagram')?.getAttribute('data-stage') === 'plaque', null, { timeout: 3000 })
  await page.getByRole('button', { name: '暂停' }).click()
  assert.equal(await page.getByRole('button', { name: '播放' }).getAttribute('aria-pressed'), 'false')
  await page.getByRole('button', { name: '重置' }).click()
  assert.equal(await diagram.getAttribute('data-stage'), 'healthy')

  await page.getByRole('button', { name: '斑块形成概念' }).click()
  assert.equal(await diagram.getAttribute('data-stage'), 'plaque')
  assert.equal(await diagram.locator('.diagram-plaque path').count(), 2)
  assert.equal(await diagram.locator('.diagram-flow path').count(), 1)

  await page.getByRole('button', { name: '管腔变窄概念' }).click()
  assert.equal(await diagram.getAttribute('data-stage'), 'narrowed')
  assert.equal(await diagram.locator('.diagram-flow-limited').count(), 1)
  assert.equal(await diagram.locator('.diagram-flow path').count(), 1)

  await page.getByRole('button', { name: '供血受限概念' }).click()
  assert.equal(await diagram.getAttribute('data-stage'), 'reduced_supply_concept')
  assert.match(await page.locator('.stenosis-diagram').innerText(), /不能用于判断个体病情/)
  await page.locator('.source-list summary').click()
  await page.getByRole('link', { name: 'Fixture source (not a real reference)', exact: true }).waitFor()
  assert.match(await page.locator('.source-card').innerText(), /Test fixture only/)
  await page.screenshot({ path: outputPath, fullPage: true })
  assert.deepEqual(errors, [])
  assert.deepEqual(externalRequests, [])
  const result = {
    result: 'PASS',
    fixtureOnly: true,
    timestamp: new Date().toISOString(),
    displayedStages: steps.map((step) => step.stepId),
    externalRequests: 0,
    pageErrors: [],
    screenshot: outputPath,
  }
  await writeFile(resolve(resultsDir, 'mechanism-fixture.json'), `${JSON.stringify(result, null, 2)}\n`)
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser.close()
}
