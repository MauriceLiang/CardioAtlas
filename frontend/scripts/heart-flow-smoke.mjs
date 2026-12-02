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

  const stenosisPanel = page.locator('.coronary-stenosis-panel')
  const stenosisButtons = stenosisPanel.getByRole('list', { name: '冠脉狭窄原理步骤' }).getByRole('button')
  assert.equal(await stenosisButtons.count(), 4)
  const initialLumen = await stenosisPanel.locator('.diagram-lumen').getAttribute('d')
  for (const [index, step] of ['healthy', 'plaque', 'narrowed', 'reduced_supply'].entries()) {
    await stenosisButtons.nth(index).click()
    await stenosisPanel.locator(`figure[data-step="${step}"]`).waitFor()
  }
  assert.notEqual(await stenosisPanel.locator('.diagram-lumen').getAttribute('d'), initialLumen, 'conceptual lumen shape should change across the four teaching steps')
  assert.match(await stenosisPanel.innerText(), /不代表真实病灶、狭窄比例、定量供血或流体仿真/)
  assert.equal(await stenosisPanel.locator('a[href="https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes"]').count(), 1)
  await stenosisPanel.scrollIntoViewIfNeeded()
  await page.screenshot({ path: resolve(screenshotDir, 'coronary-stenosis-principle.png'), fullPage: false, timeout: 30000 })

  const blockageToggle = page.locator('.flow-blockage-toggle')
  await blockageToggle.click()
  const blockagePoint = await page.evaluate(() => window.__cardioAtlasDebug?.pickPoint('VH_M_right_coronary_artery'))
  assert.ok(blockagePoint, 'a visible right coronary point should be pickable')
  await page.mouse.click(blockagePoint.x, blockagePoint.y)
  await page.waitForTimeout(400)
  let blockageStats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(blockageStats.blockagePointCount, 1)
  assert.deepEqual(blockageStats.blockageMeshNames, ['VH_M_right_coronary_artery'])
  assert.match(await page.locator('.coronary-blockage-list').innerText(), /右冠状动脉主干/)
  assert.match(await page.locator('.coronary-blockage-panel').innerText(), /斑块累积是冠心病的主要原因之一/)
  assert.match(await page.locator('.coronary-blockage-panel').innerText(), /不是影像、狭窄百分比、流量计算或个人诊断/)
  await page.screenshot({ path: resolve(screenshotDir, 'coronary-blockage-point.png'), fullPage: false, timeout: 30000 })

  const nonCoronaryPoint = await page.evaluate(() => window.__cardioAtlasDebug?.pickPoint('VH_M_heart_left_ventricle'))
  if (nonCoronaryPoint) await page.mouse.click(nonCoronaryPoint.x, nonCoronaryPoint.y)
  await page.waitForTimeout(250)
  blockageStats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(blockageStats.blockagePointCount, 1, 'non-coronary meshes must not accept blockage points')
  assert.match(await page.locator('.coronary-blockage-notice').innerText(), /不是可标记的冠状动脉分支/)
  await page.getByRole('button', { name: /移除右冠状动脉主干/ }).click()
  await page.waitForTimeout(250)
  blockageStats = await page.evaluate(() => window.__cardioAtlasDebug?.stats())
  assert.equal(blockageStats.blockagePointCount, 0)
  await blockageToggle.click()

  const coronaryPhases = page.locator('.flow-phase-nav button')
  await coronaryPhases.nth(1).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'myocardial-microcirculation')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '9')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference'), 'true')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-reference-phases'), 'coronary-arterial-supply,coronary-venous-return')
  assert.equal(await page.locator('.coronary-stenosis-panel').count(), 0, 'the stenosis concept panel should only appear during coronary arterial supply')
  assert.match(await page.locator('.flow-route-card').innerText(), /冠脉小动脉和毛细血管/)
  assert.match(await page.locator('.flow-route-card').innerText(), /不把冠状动脉与冠状静脉直接连接/)
  await page.locator('.flow-route-card').scrollIntoViewIfNeeded()
  await page.screenshot({ path: resolve(screenshotDir, 'coronary-microcirculation-off-model.png'), fullPage: false, timeout: 30000 })

  await coronaryPhases.nth(2).click()
  await page.locator('.heart-canvas-host').evaluate((host) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-phase'), 'coronary-venous-return')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-routes'), '6')
  assert.equal(await page.locator('.coronary-stenosis-panel').count(), 0)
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
    stenosisPrincipleSteps: 4,
    screenshots: ['whole-heart-systemic-venous-return.png', 'whole-heart-right-heart-pulmonary-outflow.png', 'whole-heart-lung-exchange-off-model.png', 'whole-heart-pulmonary-veins-left-atrium.png', 'whole-heart-left-heart-aortic-output.png', 'whole-heart-aortic-output.png', 'whole-heart-systemic-return-off-model.png', 'coronary-arterial-supply.png', 'coronary-stenosis-principle.png', 'coronary-microcirculation-off-model.png', 'heart-flow-coronary-venous-return.png'],
    timestamp: new Date().toISOString(),
  }
  await writeFile(resolve(resultsDir, 'whole-heart-flow.json'), `${JSON.stringify(result, null, 2)}\n`)
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser.close()
}
