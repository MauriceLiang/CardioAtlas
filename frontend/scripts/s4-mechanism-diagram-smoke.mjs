import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright'

const projectRoot = resolve(import.meta.dirname, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/course-demo/2026-11-20-live-revalidation/coronary-flow-3d/actual-cfd')
const screenshotDir = resolve(evidenceDir, 'screenshots')
const resultsDir = resolve(evidenceDir, 'test-results')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const outputPath = process.env.CARDIOATLAS_SCREENSHOT || resolve(screenshotDir, 'coronary-flow-actual-cfd.png')
await Promise.all([mkdir(screenshotDir, { recursive: true }), mkdir(resultsDir, { recursive: true })])

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}),
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'no-preference' })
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
  if (response.url().includes('coronary-cfd-')) assetResponses.push({ url: new URL(response.url()).pathname, status: response.status() })
})

await page.route('**/api/v1/health', (route) => route.fulfill({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify({ data: { status: 'degraded', services: { content: 'course_demo' }, versions: {} }, meta: { request_id: 'local-cfd-smoke', schema_version: '1.3.0' } }),
}))
await page.route('**/api/v1/visual/manifest', (route) => route.fulfill({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify({ data: { assetVersion: 'cfd-flow-smoke', meshMappings: [], sceneIds: [], license: 'fixture only' }, meta: { request_id: 'local-cfd-smoke', schema_version: '1.3.0' } }),
}))

try {
  await page.goto(`${baseUrl}/mechanism?sceneId=scene.coronary_stenosis&step=narrowed`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/explore' && url.searchParams.get('demo') === 'coronary_cfd')
  await page.locator('.coronary-flow-overlay').waitFor()
  await page.locator('.heart-canvas-host[data-state="ready"]').waitFor({ timeout: 30000 })
  await page.getByRole('heading', { name: '公开 CFD 冠脉流场' }).waitFor()
  await page.getByText(/70 条积分轨迹/).waitFor()

  const stats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(stats?.flowDemo, true)
  assert.equal(stats?.flowTrajectoryCount, 70)
  assert.equal(stats?.flowParticleCount, 70)
  assert.ok(Number(stats?.triangles) >= 41974, 'rendered triangle count should include the CFD vessel boundary')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-cfd-trajectories'), '70')
  assert.match(await page.locator('.viewer-credit').innerText(), /VMR 0140_H_CORO_KD/)
  assert.match(await page.locator('.flow-case-note').innerText(), /川崎病相关冠状动脉瘤研究案例/)
  assert.match(await page.locator('.flow-demo-boundary').innerText(), /预先积分后回放/)
  assert.deepEqual(assetResponses.map((item) => item.status), [200, 200])

  await page.getByRole('button', { name: '暂停血流' }).click()
  await page.waitForTimeout(250)
  const pausedTime = await page.locator('.flow-demo-current').innerText()
  await page.waitForTimeout(550)
  assert.equal(await page.locator('.flow-demo-current').innerText(), pausedTime, 'paused CFD playback time should stop advancing')
  await page.getByRole('button', { name: '重置周期' }).click()
  assert.match(await page.locator('.flow-demo-current').innerText(), /0\.000 \/ 0\.603 秒/)
  await page.getByRole('button', { name: '2×' }).click()
  assert.equal(await page.getByRole('button', { name: '2×' }).getAttribute('aria-pressed'), 'true')
  await page.getByRole('button', { name: '播放血流' }).click()
  const resumedTime = await page.locator('.flow-demo-current').innerText()
  await page.waitForTimeout(500)
  assert.notEqual(await page.locator('.flow-demo-current').innerText(), resumedTime, 'CFD playback time should advance after resume')

  await page.screenshot({ path: outputPath, fullPage: true })
  assert.deepEqual(errors, [])
  assert.deepEqual(externalRequests, [])
  const result = {
    result: 'PASS',
    actualCfdAssets: true,
    timestamp: new Date().toISOString(),
    sourceCase: '0140_H_CORO_KD',
    sourceDataSha256: 'dfda0cb5691876f3bfdacf43535e5c3e0f1c16f20ade423303020b936fe30d59',
    renderedTriangles: stats.triangles,
    trajectories: stats.flowTrajectoryCount,
    animatedParticles: stats.flowParticleCount,
    assetResponses,
    pageErrors: errors,
    externalRequests: externalRequests.length,
    screenshot: outputPath,
  }
  await writeFile(resolve(resultsDir, 'coronary-flow-actual-cfd.json'), `${JSON.stringify(result, null, 2)}\n`)
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser.close()
}
