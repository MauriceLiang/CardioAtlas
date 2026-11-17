import assert from 'node:assert/strict'
import { mkdir, rename } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(projectRoot, 'docs/evidence')
const videoDir = resolve(evidenceDir, '.g0-video')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'

await mkdir(evidenceDir, { recursive: true })
await mkdir(videoDir, { recursive: true })

const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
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
await page.getByRole('heading', { name: /把冠心病相关知识/ }).waitFor({ state: 'visible', timeout: 15000 })
await page.locator('.service-list').waitFor({ state: 'visible', timeout: 10000 })
await page.screenshot({ path: resolve(evidenceDir, 'g0-home.png'), fullPage: true })
await page.getByRole('link', { name: '打开 3D 解剖' }).click()
await page.waitForURL('**/explore', { timeout: 10000 })
await page.waitForFunction(() => document.querySelector('[data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready', null, { timeout: 30000 })

const modelReadyMs = Date.now() - startedAt
const initialStats = await page.evaluate(() => window.__cardioAtlasDebug?.stats() ?? null)
assert.ok(initialStats, '开发环境模型诊断接口不可用')
assert.equal(initialStats.state, 'ready')
assert.equal(initialStats.assetBytes, 6917536)
assert.equal(initialStats.meshNames.length, 51)

const coronaryMeshes = [
  { mesh: 'VH_M_left_coronary_artery', entity: 'anatomy.left_coronary_artery' },
  { mesh: 'VH_M_right_coronary_artery', entity: 'anatomy.right_coronary_artery' },
]
const picked = []
async function clickCoronary(item) {
  const point = await page.evaluate((meshName) => window.__cardioAtlasDebug?.pickPoint(meshName) ?? null, item.mesh)
  assert.ok(point, '未找到可见网格表面点：' + item.mesh)
  await page.mouse.click(point.x, point.y)
  await page.waitForFunction(
    (entityId) => document.querySelector('[data-testid="selected-entity"]')?.getAttribute('data-entity-id') === entityId,
    item.entity,
    { timeout: 5000 },
  )
}

for (const item of coronaryMeshes) {
  await clickCoronary(item)
  picked.push({ meshName: item.mesh, entityId: item.entity })
}

const interactionStart = await page.evaluate(() => window.__cardioAtlasDebug?.stats()?.frames ?? 0)
const initialCamera = initialStats.cameraPosition
await page.mouse.move(720, 470)
await page.mouse.down()
await page.mouse.move(825, 470, { steps: 8 })
await page.mouse.up()
await page.waitForTimeout(1500)
const rotatedStats = await page.evaluate(() => window.__cardioAtlasDebug?.stats() ?? null)
assert.ok(rotatedStats)
assert.ok(rotatedStats.frames > interactionStart)
const rotationDistance = Math.hypot(
  ...rotatedStats.cameraPosition.map((value, index) => value - initialCamera[index]),
)
assert.ok(rotationDistance > 0.15, '拖动没有改变相机位置')

for (let cycle = 0; cycle < 10; cycle += 1) {
  for (const item of coronaryMeshes) await clickCoronary(item)
  await page.getByRole('button', { name: '重置' }).click()
  await page.waitForFunction(() => document.querySelector('[data-testid="selected-mesh"]')?.textContent === '尚未选择结构')
}
await page.waitForTimeout(2000)
const finalStats = await page.evaluate(() => window.__cardioAtlasDebug?.stats() ?? null)
assert.ok(finalStats)
assert.equal(finalStats.ownedMaterials, initialStats.ownedMaterials, '10 次选择/重置后材质数量未回到基线')
assert.equal(finalStats.selectedMeshName, '')
assert.ok(Math.abs(finalStats.cameraPosition[0]) < 0.01)
assert.ok(Math.abs(finalStats.cameraPosition[1]) < 0.01)
assert.ok(finalStats.cameraPosition[2] > 0)
assert.equal(finalStats.geometries, 51)
assert.equal(finalStats.triangles, 317624)
await page.screenshot({ path: resolve(evidenceDir, 'g0-heart-explorer.png'), fullPage: true })

await page.getByRole('link', { name: '首页', exact: true }).click()
await page.waitForURL(baseUrl + '/', { timeout: 10000 })
await page.waitForFunction(() => document.querySelector('[data-testid="heart-canvas"]') === null)
await page.getByRole('link', { name: '打开 3D 解剖' }).click()
await page.waitForFunction(() => document.querySelector('[data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready', null, { timeout: 30000 })
assert.ok(await page.locator('[data-testid="heart-canvas"]').count())

assert.deepEqual([...pageErrors, ...failedResponses], [], '浏览器有 JS/Console/HTTP 错误')
const results = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  baseUrl,
  browser: await page.evaluate(() => navigator.userAgent),
  viewport: { width: 1440, height: 900 },
  modelReadyMs,
  selectedCoronaryMeshes: picked,
  rotationDistance,
  tenResetMaterialCountStable: finalStats.ownedMaterials === initialStats.ownedMaterials,
  assetBytes: finalStats.assetBytes,
  assetLoadMs: finalStats.assetLoadMs,
  measuredFps: finalStats.fps,
  geometries: finalStats.geometries,
  textures: finalStats.textures,
  triangles: finalStats.triangles,
  routeSwitchReleasedCanvas: true,
  routeReentryLoaded: true,
  pageErrors,
}
await page.evaluate((value) => {
  document.documentElement.dataset.g0Result = JSON.stringify(value)
}, results)
await import('node:fs/promises').then(({ writeFile }) => writeFile(resolve(evidenceDir, 'g0-browser-results.json'), JSON.stringify(results, null, 2) + '\n'))

const video = page.video()
await context.close()
const videoPath = await video.path()
await rename(videoPath, resolve(evidenceDir, 'g0-demo.webm'))
await browser.close()
console.log(JSON.stringify(results, null, 2))
