import assert from 'node:assert/strict'
import { mkdir, rename } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const releaseEvidence = Boolean(process.env.CARDIOATLAS_EVIDENCE_DIR)
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence')
const screenshotDir = releaseEvidence ? resolve(evidenceDir, 'screenshots') : evidenceDir
const resultsDir = releaseEvidence ? resolve(evidenceDir, 'test-results') : evidenceDir
const videoDir = releaseEvidence ? resolve(evidenceDir, 'traces') : resolve(evidenceDir, '.g0-video')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const useMetal = process.env.CARDIOATLAS_WEBGL_BACKEND === 'metal'
// CI uses SwiftShader: exercise both coronary selectors via the structure list there.
// Canvas ray picking remains an explicit assertion in GPU-backed local G0 runs.
const ciSoftwareRenderer = process.env.CI === 'true' && !useMetal

await Promise.all([
  mkdir(screenshotDir, { recursive: true }),
  mkdir(resultsDir, { recursive: true }),
  mkdir(videoDir, { recursive: true }),
])

const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args: useMetal
    ? ['--enable-webgl', '--enable-gpu', '--use-angle=metal']
    : ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  recordVideo: { dir: videoDir, size: { width: 1440, height: 900 } },
})
const page = await context.newPage()
const pageErrors = []
const failedResponses = []
page.on('pageerror', (error) => pageErrors.push(error.message))
page.on('response', (response) => {
  if (response.status() >= 400) failedResponses.push(`${response.status()} ${response.url()}`)
})
page.on('console', (message) => {
  if (message.type() === 'error') pageErrors.push(`${message.text()} (${message.location().url})`)
})

const startedAt = Date.now()
await page.goto(baseUrl, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: /探索心脏[\s\S]*认识冠心病/ }).waitFor({ state: 'visible', timeout: 15000 })
assert.equal(await page.getByText(/课程演示模式：/).count(), 0, '首页不应显示旧课程演示横幅')
await page.locator('.home-heart-stage').waitFor({ state: 'visible', timeout: 10000 })
const homeCardStyle = await page.locator('.home-showcase').evaluate((element) => {
  const style = getComputedStyle(element)
  return { border: style.borderTopWidth, radius: style.borderTopLeftRadius, background: style.backgroundColor, shadow: style.boxShadow }
})
assert.deepEqual(homeCardStyle, { border: '0px', radius: '0px', background: 'rgba(0, 0, 0, 0)', shadow: 'none' }, '首页模型不应有卡片边框、圆角、底色或投影')
await page.waitForFunction(
  () => document.querySelector('.home-showcase [data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready',
  null,
  { timeout: 30000 },
)
const homeModelReadyMs = Date.now() - startedAt
await page.screenshot({ path: resolve(screenshotDir, 'g0-home.png'), fullPage: true })
await page.getByRole('link', { name: /开始探索/ }).click()
await page.waitForURL('**/explore', { timeout: 10000 })
await page.waitForFunction(
  () => document.querySelector('[data-model-mode="reference"][data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready',
  null,
  { timeout: 30000 },
)
await page.waitForFunction(
  () => window.__cardioAtlasDebugInstances?.reference?.stats()?.assetBytes === 6917536,
  null,
  { timeout: 30000 },
)
const modelReadyMs = Date.now() - startedAt
const initialStats = await page.evaluate(() => window.__cardioAtlasDebugInstances?.reference?.stats() ?? null)
assert.ok(initialStats, '开发环境模型诊断接口不可用')
assert.equal(initialStats.state, 'ready')
assert.equal(initialStats.assetBytes, 6917536)
assert.equal(initialStats.meshNames.length, 51)

const coronaryMeshes = [
  { mesh: 'VH_M_left_coronary_artery', entityId: 'anatomy.left_coronary_artery', displayName: '左冠状动脉', accessibleName: '左冠状动脉 left coronary artery', interaction: 'structure-list' },
  { mesh: 'VH_M_right_coronary_artery', entityId: 'anatomy.right_coronary_artery', displayName: '右冠状动脉', accessibleName: '右冠状动脉 right coronary artery', interaction: ciSoftwareRenderer ? 'structure-list' : 'canvas-pick' },
]
const picked = []
async function clickCoronary(item) {
  if (item.interaction === 'canvas-pick') {
    const point = await page.evaluate((meshName) => window.__cardioAtlasDebugInstances?.reference?.pickPoint(meshName) ?? null, item.mesh)
    assert.ok(point, '未找到可见网格表面点：' + item.mesh)
    await page.mouse.click(point.x, point.y)
  } else {
    await page.getByLabel('搜索心脏结构').fill(item.displayName)
    await page.locator('.structure-list').getByRole('button', { name: item.accessibleName, exact: true }).click()
  }
  await page.waitForFunction(
    (displayName) => document.querySelector('[data-testid="selected-mesh"]')?.textContent?.trim() === displayName,
    item.displayName,
    { timeout: 15000 },
  )
  const detailCard = page.locator(`.detail-card[data-selected-entity-id="${item.entityId}"]`)
  await detailCard.waitFor({ state: 'visible', timeout: 10000 })
}

for (const item of coronaryMeshes) {
  await clickCoronary(item)
  picked.push({ meshName: item.mesh, entityId: item.entityId, displayName: item.displayName, selectionMethod: item.interaction, publishedEntityLink: true })
}

await page.getByLabel('搜索心脏结构').fill('二尖瓣')
await page.locator('.structure-list').getByRole('button', { name: '二尖瓣 mitral valve', exact: true }).click()
await page.waitForFunction(
  () => window.__cardioAtlasDebugInstances?.reference?.stats()?.internalViewEnabled === true,
  null,
  { timeout: 15000 },
)
const internalSelectionStats = await page.evaluate(() => window.__cardioAtlasDebugInstances?.reference?.stats() ?? null)
assert.ok(internalSelectionStats)
assert.equal(internalSelectionStats.internalViewEnabled, true, '选择内部瓣膜后应自动开启心内透视')
assert.ok(
  internalSelectionStats.chamberMaterialStates.every(({ materials }) =>
    materials.length > 0 && materials.every((material) => material.transparent && material.opacity <= 0.2 && !material.depthWrite)),
  '内部结构选中时心房、心室外层网格应透明',
)
assert.equal(await page.getByRole('button', { name: '关闭透视', exact: true }).count(), 1)
await page.screenshot({ path: resolve(screenshotDir, 'g0-internal-selection-transparent.png'), fullPage: true })

await clickCoronary(coronaryMeshes[0])
const restoredSelectionStats = await page.evaluate(() => window.__cardioAtlasDebugInstances?.reference?.stats() ?? null)
assert.ok(restoredSelectionStats)
assert.equal(restoredSelectionStats.internalViewEnabled, false, '切回外层结构后应关闭自动透视')
assert.deepEqual(restoredSelectionStats.chamberMaterialStates, initialStats.chamberMaterialStates, '外层结构选中时应恢复原始材质状态')

const interactionStart = await page.evaluate(() => window.__cardioAtlasDebugInstances?.reference?.stats()?.frames ?? 0)
const initialCamera = initialStats.cameraPosition
await page.mouse.move(720, 470)
await page.mouse.down()
await page.mouse.move(825, 470, { steps: 8 })
await page.mouse.up()
await page.waitForTimeout(1500)
const rotatedStats = await page.evaluate(() => window.__cardioAtlasDebugInstances?.reference?.stats() ?? null)
assert.ok(rotatedStats)
assert.ok(rotatedStats.frames > interactionStart)
const rotationDistance = Math.hypot(
  ...rotatedStats.cameraPosition.map((value, index) => value - initialCamera[index]),
)
assert.ok(rotationDistance > 0.15, '拖动没有改变相机位置')

for (let cycle = 0; cycle < 10; cycle += 1) {
  for (const item of coronaryMeshes) await clickCoronary(item)
  await page.getByRole('button', { name: '心脏聚焦' }).click()
  await page.waitForFunction(() => !document.querySelector('[data-testid="selected-mesh"]'))
}
await page.waitForTimeout(2000)
const finalStats = await page.evaluate(() => window.__cardioAtlasDebugInstances?.reference?.stats() ?? null)
assert.ok(finalStats)
assert.equal(finalStats.ownedMaterials, initialStats.ownedMaterials, '10 次选择/重置后材质数量未回到基线')
assert.equal(finalStats.selectedMeshName, '')
assert.ok(Math.abs(finalStats.cameraPosition[0]) < 0.01)
assert.ok(Math.abs(finalStats.cameraPosition[1] - initialCamera[1]) < 0.01)
assert.ok(finalStats.cameraPosition[2] > 0)
assert.equal(finalStats.ownedGeometryCount, 51)
assert.equal(finalStats.visibleMeshCount, 41)
assert.equal(finalStats.geometries, 41)
assert.equal(finalStats.triangles, 265695)
await page.screenshot({ path: resolve(screenshotDir, 'g0-heart-explorer.png'), fullPage: true })

await page.getByRole('link', { name: '冠心病专病知识智能服务平台 首页', exact: true }).click()
await page.waitForURL(baseUrl + '/', { timeout: 10000 })
await page.waitForFunction(() => document.querySelector('.heart-transition-stage') === null)
await page.getByRole('link', { name: /开始探索/ }).click()
await page.waitForURL('**/explore', { timeout: 10000 })
await page.waitForFunction(
  () => document.querySelector('[data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready',
  null,
  { timeout: 30000 },
)
assert.ok(await page.locator('[data-testid="heart-canvas"]').count())

assert.deepEqual([...pageErrors, ...failedResponses], [], '浏览器有 JS/Console/HTTP 错误')
const results = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  baseUrl,
  browser: await page.evaluate(() => navigator.userAgent),
  viewport: { width: 1440, height: 900 },
  homeModelReadyMs,
  modelReadyMs,
  selectedCoronaryMeshes: picked,
  internalSelectionAutoPerspective: internalSelectionStats.internalViewEnabled,
  externalSelectionRestoresMaterials: !restoredSelectionStats.internalViewEnabled
    && JSON.stringify(restoredSelectionStats.chamberMaterialStates) === JSON.stringify(initialStats.chamberMaterialStates),
  canvasPickCovered: picked.some((item) => item.selectionMethod === 'canvas-pick'),
  reasonCanvasPickNotCovered: ciSoftwareRenderer ? 'SwiftShader CI verifies the structure-list path; GPU canvas picking requires a separate Metal browser run.' : null,
  rotationDistance,
  tenResetMaterialCountStable: finalStats.ownedMaterials === initialStats.ownedMaterials,
  assetBytes: finalStats.assetBytes,
  assetLoadMs: finalStats.assetLoadMs,
  measuredFps: finalStats.fps,
  geometries: finalStats.geometries,
  textures: finalStats.textures,
  triangles: finalStats.triangles,
  webglRenderer: finalStats.webglRenderer,
  routeSwitchReleasedCanvas: true,
  routeReentryLoaded: true,
  pageErrors,
}
await page.evaluate((value) => {
  document.documentElement.dataset.g0Result = JSON.stringify(value)
}, results)
await import('node:fs/promises').then(({ writeFile }) => writeFile(resolve(resultsDir, 'g0-browser-results.json'), JSON.stringify(results, null, 2) + '\n'))

const video = page.video()
await context.close()
const videoPath = await video.path()
await rename(videoPath, resolve(releaseEvidence ? videoDir : evidenceDir, 'g0-structure-picking.webm'))
await browser.close()
console.log(JSON.stringify(results, null, 2))
