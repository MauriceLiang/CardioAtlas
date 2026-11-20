import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright'

const projectRoot = resolve(import.meta.dirname, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/course-demo/2026-11-20-live-revalidation/hra-coronary-path')
const screenshotDir = resolve(evidenceDir, 'screenshots')
const resultsDir = resolve(evidenceDir, 'test-results')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const outputPath = process.env.CARDIOATLAS_SCREENSHOT || resolve(screenshotDir, 'hra-coronary-path.png')
await Promise.all([mkdir(screenshotDir, { recursive: true }), mkdir(resultsDir, { recursive: true })])

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}),
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, reducedMotion: 'no-preference' })
const errors = []
const externalRequests = []
const assetResponses = []
page.on('pageerror', (error) => errors.push(error.message))
page.on('console', (message) => {
  if (message.type() === 'error') errors.push(message.text())
})
page.on('request', (request) => {
  if (new URL(request.url()).origin !== new URL(baseUrl).origin) externalRequests.push(request.url())
})
page.on('response', (response) => {
  if (response.url().includes('heart.glb') || response.url().includes('hra-coronary-flow-routes.json')) {
    assetResponses.push({ url: new URL(response.url()).pathname, status: response.status() })
  }
})

await page.route('**/api/v1/health', (route) => route.fulfill({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify({ data: { status: 'degraded', services: { content: 'course_demo' }, versions: {} }, meta: { request_id: 'hra-flow-smoke', schema_version: '1.3.0' } }),
}))
await page.route('**/api/v1/visual/manifest', (route) => route.fulfill({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify({ data: { assetVersion: 'hra-flow-smoke', meshMappings: [], sceneIds: [], license: 'fixture only' }, meta: { request_id: 'hra-flow-smoke', schema_version: '1.3.0' } }),
}))

try {
  await page.goto(`${baseUrl}/mechanism?sceneId=scene.coronary_stenosis`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/explore' && url.searchParams.get('demo') === 'coronary_flow')
  await page.locator('.coronary-flow-overlay').waitFor()
  await page.locator('.heart-canvas-host[data-state="ready"]').waitFor({ timeout: 45000 })
  await page.getByRole('heading', { name: '冠脉血流路径' }).waitFor()
  await page.locator('.flow-route-card li strong').nth(0).getByText('升主动脉', { exact: true }).waitFor()
  await page.locator('.flow-route-card li strong').nth(1).getByText('左冠状动脉', { exact: true }).waitFor()
  await page.locator('.flow-route-card li strong').nth(2).getByText('左前降支', { exact: true }).waitFor()
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-model-mode'), 'reference')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-path-points'), '360')
  assert.match(await page.locator('.flow-demo-boundary').innerText(), /未提供管腔分割、速度场或 CFD 解/)

  const stats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(stats?.flowDemo, true)
  assert.equal(stats?.mode, 'reference')
  assert.equal(stats?.flowRouteId, 'ascending_aorta_to_lad')
  assert.equal(stats?.flowRouteLabel, '升主动脉 → 左冠状动脉 → 左前降支')
  assert.equal(stats?.flowPathPointCount, 360)
  assert.equal(stats?.flowParticleCount, 12)
  assert.ok((stats?.meshNames || []).includes('VH_M_ascending_aorta'))
  assert.ok((stats?.meshNames || []).includes('VH_M_left_coronary_artery'))
  assert.ok((stats?.meshNames || []).includes('VH_M_left_anterior_descending_artery'))
  assert.ok(Number(stats?.triangles) > 200000, 'rendered geometry should include the existing HRA heart and vascular meshes')
  assert.deepEqual(assetResponses.map((item) => item.status), [200, 200])
  assert.deepEqual(assetResponses.map((item) => item.url).sort(), ['/assets/heart.glb', '/assets/hra-coronary-flow-routes.json'])

  await page.getByRole('button', { name: '暂停动画' }).click()
  await page.waitForTimeout(250)
  const pausedTime = await page.locator('.flow-demo-current').innerText()
  await page.waitForTimeout(500)
  assert.equal(await page.locator('.flow-demo-current').innerText(), pausedTime, 'paused HRA path animation time should stop advancing')
  await page.getByRole('button', { name: '从入口重播' }).click()
  assert.match(await page.locator('.flow-demo-current').innerText(), /0\.0 \/ 5\.0 秒/)
  await page.getByRole('button', { name: '2×' }).click()
  assert.equal(await page.getByRole('button', { name: '2×' }).getAttribute('aria-pressed'), 'true')
  await page.getByRole('button', { name: '播放动画' }).click()
  const resumedTime = await page.locator('.flow-demo-current').innerText()
  await page.waitForTimeout(400)
  assert.notEqual(await page.locator('.flow-demo-current').innerText(), resumedTime, 'HRA path animation should advance after resume')

  await page.screenshot({ path: outputPath, fullPage: true })
  assert.deepEqual(errors, [], 'browser runtime and console errors')
  assert.deepEqual(externalRequests, [], 'the route and assets should remain local')
  const result = {
    result: 'PASS',
    modelAsset: 'HRA heart.glb',
    route: 'ascending aorta → left coronary artery → left anterior descending artery',
    routePoints: stats.flowPathPointCount,
    animatedMarkers: stats.flowParticleCount,
    renderedTriangles: stats.triangles,
    internalViewEnabled: stats.internalViewEnabled,
    assetResponses,
    pageErrors: errors,
    externalRequests: externalRequests.length,
    screenshot: outputPath,
    timestamp: new Date().toISOString(),
  }
  await writeFile(resolve(resultsDir, 'hra-coronary-path.json'), `${JSON.stringify(result, null, 2)}\n`)
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser.close()
}
