import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import { chromium } from 'playwright'

const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const outputPath = process.env.CARDIOATLAS_SCREENSHOT || '/private/tmp/cardioatlas-s4-mechanism.png'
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
  executablePath: process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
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

try {
  await page.goto(`${baseUrl}/mechanism?sceneId=scene.coronary_stenosis`, { waitUntil: 'domcontentloaded' })
  const diagram = page.locator('.stenosis-diagram')
  await diagram.waitFor()
  assert.equal(await diagram.getAttribute('data-stage'), 'healthy')
  assert.equal(await diagram.locator('.diagram-plaque path').count(), 0)
  assert.equal(await diagram.locator('.diagram-flow path').count(), 3)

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
  await page.screenshot({ path: outputPath, fullPage: true })
  assert.deepEqual(errors, [])
  assert.deepEqual(externalRequests, [])
  console.log(JSON.stringify({
    result: 'PASS',
    fixtureOnly: true,
    displayedStages: steps.map((step) => step.stepId),
    externalRequests: 0,
    pageErrors: [],
    screenshot: outputPath,
  }, null, 2))
} finally {
  await browser.close()
}
