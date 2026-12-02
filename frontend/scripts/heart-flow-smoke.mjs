import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright'

const projectRoot = resolve(import.meta.dirname, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/course-demo/2026-11-21-live-revalidation/whole-heart-flow')
const screenshotDir = resolve(evidenceDir, 'screenshots')
const resultsDir = resolve(evidenceDir, 'test-results')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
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
  if (response.url().includes('heart.glb') || response.url().includes('hra-heart-flow-routes.json')) {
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
  await page.goto(`${baseUrl}/flow?mode=whole&phase=systemic-venous-return`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('mode') === 'whole')
  await page.locator('.heart-flow-overlay').waitFor()
  await page.locator('.heart-canvas-host[data-state="ready"]').waitFor({ timeout: 45000 })
  await page.locator('.heart-flow-demo h2').getByText('心脏血液循环', { exact: true }).waitFor()
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-model-mode'), 'reference')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'systemic-venous-return')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '2')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference'), 'false')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-path-points'), '560')
  assert.match(await page.locator('.flow-route-card').innerText(), /下腔静脉[\s\S]*右心房[\s\S]*上腔静脉/)

  let stats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(stats?.flowDemo, true)
  assert.equal(stats?.mode, 'reference')
  assert.equal(stats?.flowPhaseId, 'systemic-venous-return')
  assert.equal(stats?.flowRouteIds.length, 2)
  assert.ok((stats?.flowMeshNames || []).includes('VH_M_superior_vena_cava'))
  assert.ok((stats?.flowMeshNames || []).includes('VH_M_inferior_vena_cava_b'))
  let activeMeshes = (await page.locator('.heart-canvas-host').getAttribute('data-flow-route-meshes')).split(',')
  assert.ok(!activeMeshes.includes('VH_M_pulmonary_artery_L'))
  assert.ok(!activeMeshes.includes('VH_M_pulmonary_artery_R'))
  assert.ok(Number(stats?.triangles) > 200000, 'rendered geometry should include the existing HRA heart and vascular meshes')
  await page.screenshot({ path: resolve(screenshotDir, 'whole-heart-systemic-venous-return.png'), fullPage: false, timeout: 30000 })

  const phaseButtons = page.locator('.flow-phase-nav button')
  await phaseButtons.nth(1).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'right-heart-pulmonary-outflow')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '2')
  assert.match(await page.locator('.flow-route-card').innerText(), /右心房[\s\S]*三尖瓣[\s\S]*肺动脉干[\s\S]*左肺动脉[\s\S]*右肺动脉/)
  stats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  activeMeshes = (await page.locator('.heart-canvas-host').getAttribute('data-flow-route-meshes')).split(',')
  assert.ok(activeMeshes.includes('VH_M_pulmonary_artery_L'))
  assert.ok(activeMeshes.includes('VH_M_pulmonary_artery_R'))
  assert.ok(!activeMeshes.includes('VH_M_superior_vena_cava'))
  assert.match(await page.locator('.flow-phase-boundary').innerText(), /不表示任何一条腔静脉与某一侧肺动脉存在固定对应/)
  await page.screenshot({ path: resolve(screenshotDir, 'whole-heart-right-heart-pulmonary-outflow.png'), fullPage: false, timeout: 30000 })

  await phaseButtons.nth(2).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'pulmonary-gas-exchange')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '6')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference'), 'true')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference-phases'), 'right-heart-pulmonary-outflow,pulmonary-venous-return')
  assert.match(await page.locator('.flow-route-card').innerText(), /肺泡周围|肺部毛细血管/)
  assert.match(await page.locator('.flow-route-card').innerText(), /不以直线把肺动脉和肺静脉相连/)
  assert.match(await page.locator('.flow-demo-current').innerText(), /相邻模型内路径前进/)
  await page.getByRole('button', { name: '暂停动画' }).waitFor()
  await page.screenshot({ path: resolve(screenshotDir, 'whole-heart-lung-exchange-off-model.png'), fullPage: false, timeout: 30000 })

  await phaseButtons.nth(3).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'pulmonary-venous-return')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '4')
  assert.match(await page.locator('.flow-route-card').innerText(), /肺静脉[\s\S]*左上肺静脉[\s\S]*左下肺静脉[\s\S]*右上肺静脉[\s\S]*右下肺静脉[\s\S]*左心房/)
  stats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  activeMeshes = (await page.locator('.heart-canvas-host').getAttribute('data-flow-route-meshes')).split(',')
  assert.ok(activeMeshes.includes('VH_M_pulmonary_vein_L_sup'))
  assert.ok(activeMeshes.includes('VH_M_pulmonary_vein_R_inf'))
  assert.ok(!activeMeshes.includes('VH_M_heart_left_ventricle'))
  await page.screenshot({ path: resolve(screenshotDir, 'whole-heart-pulmonary-veins-left-atrium.png'), fullPage: false, timeout: 30000 })

  await phaseButtons.nth(4).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'left-heart-aortic-output')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '1')
  assert.match(await page.locator('.flow-route-card').innerText(), /左心房[\s\S]*二尖瓣[\s\S]*左心室[\s\S]*主动脉瓣[\s\S]*升主动脉/)
  stats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  activeMeshes = (await page.locator('.heart-canvas-host').getAttribute('data-flow-route-meshes')).split(',')
  assert.ok(!activeMeshes.includes('VH_M_pulmonary_vein_R_sup'))
  assert.ok(activeMeshes.includes('VH_M_aortic_valve'))
  await page.screenshot({ path: resolve(screenshotDir, 'whole-heart-left-heart-aortic-output.png'), fullPage: false, timeout: 30000 })

  await phaseButtons.nth(5).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'systemic-aortic-output')
  assert.match(await page.locator('.flow-route-card').innerText(), /头臂动脉[\s\S]*左颈总动脉[\s\S]*左锁骨下动脉[\s\S]*降主动脉/)
  await page.screenshot({ path: resolve(screenshotDir, 'whole-heart-aortic-output.png'), fullPage: false, timeout: 30000 })

  await phaseButtons.nth(6).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'systemic-microcirculation-return')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '6')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference'), 'true')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference-phases'), 'systemic-aortic-output,systemic-venous-return')
  assert.match(await page.locator('.flow-route-card').innerText(), /组织毛细血管[\s\S]*外周静脉[\s\S]*上、下腔静脉/)
  assert.match(await page.locator('.flow-route-card').innerText(), /不绘制虚构的躯体血管路径/)
  await page.screenshot({ path: resolve(screenshotDir, 'whole-heart-systemic-return-off-model.png'), fullPage: false, timeout: 30000 })

  await page.getByRole('button', { name: '冠脉循环' }).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'coronary-arterial-supply')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '3')
  assert.match(await page.locator('.flow-route-card').innerText(), /左前降支[\s\S]*右冠状动脉[\s\S]*左心室心肌在收缩期受压[\s\S]*后室间支未能[\s\S]*52\.1 毫米网格断档/)
  await page.screenshot({ path: resolve(screenshotDir, 'coronary-arterial-supply.png'), fullPage: false, timeout: 30000 })

  const compareSwitch = page.locator('.flow-compare-switch')
  assert.equal(await compareSwitch.getByRole('button').count(), 3)
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-flow'), 'compare')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-compare'), 'true')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-lesion-phase'), 'true')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-passes'), '2')
  assert.match(await page.locator('.flow-compare-labels').innerText(), /正常血流[\s\S]*冠状动脉阻塞/)
  assert.match(await page.locator('.coronary-compare-panel').innerText(), /正常血流与冠状动脉阻塞/)
  assert.match(await page.locator('.coronary-compare-panel').innerText(), /并排对比与粒子运动只表示方向与相对多少/)
  assert.equal(await page.locator('.coronary-state-card').count(), 2)
  assert.equal(await page.locator('.coronary-lumen-figure').count(), 1)
  assert.equal(await page.locator('.coronary-compare-panel a[href="https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes"]').count(), 1)
  stats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(stats?.coronaryFlowState, 'compare')
  assert.equal(stats?.coronaryFlowPasses, 2)
  assert.equal(stats?.coronaryLesionPhaseActive, true)
  assert.deepEqual([...(stats?.coronaryObstructedRouteIds || [])].sort(), ['left-coronary-to-lad-diagonal-a', 'left-coronary-to-lad-diagonal-b'])
  const compareVisibleParticles = stats?.flowParticleVisibleCount
  await page.screenshot({ path: resolve(screenshotDir, 'coronary-flow-compare.png'), fullPage: false, timeout: 30000 })

  await compareSwitch.getByRole('button', { name: '冠状动脉阻塞' }).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-flow'), 'obstructed')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-compare'), 'false')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-passes'), '1')
  assert.equal(await page.locator('.flow-compare-labels').count(), 0)
  assert.match(await page.locator('.flow-compare-badge').innerText(), /冠状动脉阻塞/)
  const obstructedStats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(obstructedStats?.coronaryLesionVisible, true)
  assert.equal(obstructedStats?.flowParticleVisibleCount, compareVisibleParticles, 'the obstructed pane should render the reduced particle set')
  await page.screenshot({ path: resolve(screenshotDir, 'coronary-flow-obstructed.png'), fullPage: false, timeout: 30000 })

  await compareSwitch.getByRole('button', { name: '正常血流' }).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-flow'), 'normal')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-passes'), '1')
  assert.equal(await page.locator('.flow-compare-badge').count(), 0)
  const normalStats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(normalStats?.coronaryLesionVisible, false)
  assert.ok(normalStats?.flowParticleVisibleCount > obstructedStats?.flowParticleVisibleCount, 'normal flow should show more particles than obstructed flow')
  await page.screenshot({ path: resolve(screenshotDir, 'coronary-flow-normal.png'), fullPage: false, timeout: 30000 })

  await compareSwitch.getByRole('button', { name: '并排对比' }).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-flow'), 'compare')
  assert.equal(await page.locator('.flow-compare-labels').count(), 1)

  const coronaryPhases = page.locator('.flow-phase-nav button')
  await coronaryPhases.nth(1).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'myocardial-microcirculation')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '9')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference'), 'true')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference-phases'), 'coronary-arterial-supply,coronary-venous-return')
  assert.equal(await page.locator('.coronary-compare-panel').count(), 1, 'the coronary comparison should also apply to myocardial microcirculation')
  assert.equal(await page.locator('.flow-compare-switch').count(), 1)
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-lesion-phase'), 'true')
  assert.match(await page.locator('.flow-route-card').innerText(), /冠脉小动脉和毛细血管/)
  assert.match(await page.locator('.flow-route-card').innerText(), /不把冠状动脉与冠状静脉直接连接/)
  await page.locator('.flow-route-card').scrollIntoViewIfNeeded()
  await page.screenshot({ path: resolve(screenshotDir, 'coronary-microcirculation-off-model.png'), fullPage: false, timeout: 30000 })

  await coronaryPhases.nth(2).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'coronary-venous-return')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '6')
  assert.equal(await page.locator('.coronary-compare-panel').count(), 0)
  assert.equal(await page.locator('.flow-compare-switch').count(), 0)
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-coronary-flow'), 'normal')
  assert.match(await page.locator('.flow-route-card').innerText(), /心大静脉[\s\S]*冠状静脉窦[\s\S]*右心房[\s\S]*心前静脉/)
  stats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.ok((stats?.flowMeshNames || []).includes('VH_M_coronary_sinus'))
  assert.ok((stats?.flowMeshNames || []).includes('VH_M_anterior_cardiac_vein'))
  assert.match(await page.locator('.flow-demo-boundary').innerText(), /不表示管腔内实测血流或 CFD/)

  const pauseButton = page.getByRole('button', { name: '暂停动画' })
  await pauseButton.click()
  await page.getByRole('button', { name: '播放动画' }).waitFor()
  await page.waitForTimeout(250)
  const pausedTime = await page.locator('.flow-time-label').innerText()
  await page.waitForTimeout(500)
  assert.equal(await page.locator('.flow-time-label').innerText(), pausedTime, 'paused HRA path animation time should stop advancing')
  await page.getByRole('button', { name: '从入口重播' }).click()
  assert.match(await page.locator('.flow-time-label').innerText(), /0\.0 \/ 5\.0 秒/)
  await page.getByRole('button', { name: '2×' }).click()
  assert.equal(await page.getByRole('button', { name: '2×' }).getAttribute('aria-pressed'), 'true')
  await page.getByRole('button', { name: '播放动画' }).click()
  await page.getByRole('button', { name: '暂停动画' }).waitFor()
  const resumedTime = await page.locator('.flow-time-label').innerText()
  await page.waitForFunction(
    (previousTime) => document.querySelector('.flow-time-label')?.textContent !== previousTime,
    resumedTime,
    { timeout: 10000 },
  )

  await page.screenshot({ path: resolve(screenshotDir, 'heart-flow-coronary-venous-return.png'), fullPage: false, timeout: 30000 })
  await page.goto(`${baseUrl}/mechanism?sceneId=scene.coronary_stenosis`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('mode') === 'whole')
  assert.equal(await page.locator('.heart-flow-demo').count(), 1, 'legacy mechanism route should redirect to the heart-flow demo')
  await page.goto(`${baseUrl}/explore?mode=previous&demo=coronary_stenosis`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('mode') === 'whole')
  await page.locator('.heart-flow-demo').waitFor()
  assert.equal(await page.locator('.heart-flow-demo').count(), 1, 'legacy coronary demo query should open the heart-flow demo')
  assert.ok(assetResponses.length >= 2)
  assert.ok(assetResponses.every((item) => item.status === 200), 'each HRA model or route asset response should succeed')
  assert.deepEqual([...new Set(assetResponses.map((item) => item.url))].sort(), ['/assets/heart.glb', '/assets/hra-heart-flow-routes.json'])
  assert.deepEqual(errors, [], 'browser runtime and console errors')
  assert.deepEqual(externalRequests, [], 'the route and assets should remain local')
  const result = {
    result: 'PASS',
    modelAsset: 'HRA heart.glb',
    flowScope: ['systemic venous return', 'right heart and pulmonary artery branches', 'pulmonary gas exchange', 'four pulmonary veins and left atrium', 'left-heart outflow to aorta', 'aortic branches', 'systemic tissue exchange and venous return', 'coronary arterial supply', 'myocardial microcirculation', 'coronary venous return'],
    navigation: '独立 /flow 工作区、旧 /mechanism 深链和 coronary_stenosis 查询兼容',
    phases: 10,
    wholeCirculationPhases: 7,
    coronaryPhases: 3,
    geometryRegisteredPaths: 22,
    currentPhase: stats.flowPhaseId,
    currentRoutes: stats.flowRouteIds,
    currentPathPoints: stats.flowPathPointCount,
    animatedMarkers: stats.flowParticleCount,
    renderedTriangles: stats.triangles,
    internalViewEnabled: stats.internalViewEnabled,
    assetResponses,
    pageErrors: errors,
    externalRequests: externalRequests.length,
    coronaryComparison: 'normal, obstructed, and side-by-side passes on the same HRA model',
    lesionVisibleParticles: obstructedStats?.flowParticleVisibleCount,
    normalVisibleParticles: normalStats?.flowParticleVisibleCount,
    screenshots: ['whole-heart-systemic-venous-return.png', 'whole-heart-right-heart-pulmonary-outflow.png', 'whole-heart-lung-exchange-off-model.png', 'whole-heart-pulmonary-veins-left-atrium.png', 'whole-heart-left-heart-aortic-output.png', 'whole-heart-aortic-output.png', 'whole-heart-systemic-return-off-model.png', 'coronary-arterial-supply.png', 'coronary-flow-compare.png', 'coronary-flow-obstructed.png', 'coronary-flow-normal.png', 'coronary-microcirculation-off-model.png', 'heart-flow-coronary-venous-return.png'],
    timestamp: new Date().toISOString(),
  }
  await writeFile(resolve(resultsDir, 'whole-heart-flow.json'), `${JSON.stringify(result, null, 2)}\n`)
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser.close()
}
