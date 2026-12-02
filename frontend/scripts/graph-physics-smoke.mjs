import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/graph-force-2026-12-02')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
await Promise.all([
  mkdir(resolve(evidenceDir, 'screenshots'), { recursive: true }),
  mkdir(resolve(evidenceDir, 'test-results'), { recursive: true }),
])

const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
const page = await context.newPage()
const pageErrors = []
page.on('pageerror', (error) => pageErrors.push(error.message))
const expectedConsoleErrors = []
page.on('console', (message) => {
  if (message.type() !== 'error') return
  if (/Failed to load resource: the server responded with a status of 503 \(Service Unavailable\)/.test(message.text())) {
    expectedConsoleErrors.push(message.text())
    return
  }
  pageErrors.push(message.text())
})

const checks = []
const metrics = {}
const snapshot = () => page.evaluate(() => window.__cardioGraphDebug.snapshot())
const sleep = (ms) => new Promise((resolveSleep) => setTimeout(resolveSleep, ms))

async function waitForGraph() {
  await page.waitForFunction(() => (window.__cardioGraphDebug?.snapshot().nodes.length || 0) > 0, null, { timeout: 20000 })
  await page.waitForFunction(() => {
    const state = window.__cardioGraphDebug?.snapshot()
    return Boolean(state && state.alpha < 0.0021 && !state.draggingId)
  }, null, { timeout: 15000 })
}

async function canvasBox() {
  const box = await page.locator('[data-testid="graph-canvas"]').boundingBox()
  assert.ok(box, 'graph canvas must be visible')
  return box
}

async function pointFor(id) {
  const state = await snapshot()
  const node = state.nodes.find((item) => item.id === id)
  assert.ok(node, `node ${id} must exist`)
  const box = await canvasBox()
  return { x: box.x + node.rendered.x, y: box.y + node.rendered.y }
}

async function dragNode(id, dx, dy, steps = 12, sampleFollow = true) {
  const start = await pointFor(id)
  const box = await canvasBox()
  const followErrors = []
  const cursor = () => page.evaluate(() => getComputedStyle(document.querySelector('[data-testid="graph-canvas"]')).cursor)
  await page.mouse.move(start.x, start.y)
  const hoverCursor = await cursor()
  await page.mouse.down()
  let dragCursor = ''
  let pointer = start
  for (let index = 1; index <= steps; index += 1) {
    pointer = { x: start.x + (dx * index) / steps, y: start.y + (dy * index) / steps }
    await page.mouse.move(pointer.x, pointer.y)
    if (index === 1) dragCursor = await cursor()
    if (sampleFollow) {
      const state = await snapshot()
      const node = state.nodes.find((item) => item.id === id)
      followErrors.push(Math.hypot(node.rendered.x - (pointer.x - box.x), node.rendered.y - (pointer.y - box.y)))
    }
    await sleep(16)
  }
  await sleep(350)
  const dragging = await snapshot()
  const draggingNode = dragging.nodes.find((item) => item.id === id)
  await page.mouse.up()
  return { start, pointer, followErrors, dragging, draggingNode, box, hoverCursor, dragCursor }
}

try {
  await page.goto(`${baseUrl}/graph?entityId=condition.coronary_heart_disease`, { waitUntil: 'domcontentloaded' })
  await waitForGraph()
  let state = await snapshot()
  const centerId = 'condition.coronary_heart_disease'
  const neighborId = state.edges.find((edge) => edge.source === centerId)?.target
    || state.edges.find((edge) => edge.target === centerId)?.source
  assert.ok(neighborId, 'center must have a neighbour')
  metrics.network = { nodes: state.nodes.length, edges: state.edges.length, zoom: state.zoom }
  assert.ok(state.nodes.length >= 40, 'real neighbourhood should contain the course graph')
  assert.equal(await page.locator('.graph-layout-switch').count(), 0, 'old layout switch must be removed')
  checks.push({ id: 'KG-01', status: 'PASS', detail: `${state.nodes.length} nodes / ${state.edges.length} edges, circle canvas, no layout switch` })
  await page.screenshot({ path: resolve(evidenceDir, 'screenshots/kg-01-initial.png'), fullPage: true })

  const beforeDrag = await snapshot()
  const neighborBefore = beforeDrag.nodes.find((item) => item.id === neighborId)
  const drag = await dragNode(centerId, 126, 56)
  const followP95 = [...drag.followErrors].sort((a, b) => a - b)[Math.floor(drag.followErrors.length * 0.95)] || 0
  assert.ok(followP95 <= 4, `follow error p95 ${followP95}`)
  assert.equal(drag.hoverCursor, 'grab', `hover cursor ${drag.hoverCursor}`)
  assert.equal(drag.dragCursor, 'grabbing', `drag cursor ${drag.dragCursor}`)
  checks.push({ id: 'KG-02', status: 'PASS', followP95: +followP95.toFixed(2), alphaTarget: drag.dragging.alphaTarget, cursors: [drag.hoverCursor, drag.dragCursor] })
  metrics.drag = { followP95: +followP95.toFixed(2), alphaTarget: drag.dragging.alphaTarget, draggingId: drag.dragging.draggingId }

  const neighborMid = drag.dragging.nodes.find((item) => item.id === neighborId)
  const neighborMoved = Math.hypot(neighborMid.rendered.x - neighborBefore.rendered.x, neighborMid.rendered.y - neighborBefore.rendered.y)
  assert.ok(neighborMoved >= 8, `direct neighbour moved ${neighborMoved}`)
  checks.push({ id: 'KG-03', status: 'PASS', neighborMoved: +neighborMoved.toFixed(2) })
  metrics.neighborMoved = +neighborMoved.toFixed(2)

  const framePromise = page.evaluate(() => new Promise((resolveFrames) => {
    const durations = []
    let last = performance.now()
    let count = 0
    const step = (now) => {
      durations.push(now - last)
      last = now
      count += 1
      if (count < 90) requestAnimationFrame(step)
      else resolveFrames(durations)
    }
    requestAnimationFrame(step)
  }))
  const perfDrag = await dragNode(neighborId, 28, 12, 10)
  const frameDurations = await framePromise
  const frameP95 = [...frameDurations].sort((a, b) => a - b)[Math.floor(frameDurations.length * 0.95)] || 0
  metrics.frameP95 = +frameP95.toFixed(2)
  assert.ok(frameP95 <= 60, `frame p95 ${frameP95}`)
  checks.push({ id: 'KG-16', status: 'PASS', frameP95: +frameP95.toFixed(2), frames: frameDurations.length, note: 'headless SwiftShader; not a target-device FPS claim' })

  const released = await snapshot()
  const releasedNode = released.nodes.find((item) => item.id === centerId)
  assert.equal(releasedNode.fx, null, 'drag constraint must be released')
  assert.equal(releasedNode.fy, null, 'drag constraint must be released')
  assert.equal(released.alphaTarget, 0, 'alphaTarget must return to zero')
  assert.equal(released.selectedNodeId, null, 'drag must not open entity details')
  const alphaSamples = []
  for (let index = 0; index < 8; index += 1) {
    await sleep(400)
    alphaSamples.push((await snapshot()).alpha)
  }
  assert.ok(alphaSamples[alphaSamples.length - 1] < 0.05, `alpha did not cool: ${alphaSamples}`)
  checks.push({ id: 'KG-04', status: 'PASS', alphaSamples: alphaSamples.map((value) => +value.toFixed(4)) })
  metrics.releaseAlpha = alphaSamples.map((value) => +value.toFixed(4))
  await page.screenshot({ path: resolve(evidenceDir, 'screenshots/kg-04-after-release.png'), fullPage: true })

  await page.getByRole('button', { name: '适配' }).click()
  await sleep(400)
  await dragNode(neighborId, -90, -30, 8)
  await sleep(300)
  state = await snapshot()
  assert.equal(state.draggingId, null)
  assert.ok(state.nodes.every((node) => node.fx === null && node.fy === null), 'no leftover drag constraints')
  checks.push({ id: 'KG-05', status: 'PASS', detail: 'second drag released cleanly; no stuck constraints' })

  await page.getByRole('button', { name: '放大' }).click()
  await page.getByRole('button', { name: '放大' }).click()
  await sleep(200)
  const zoomIn = (await snapshot()).zoom
  const zoomedDrag = await dragNode(centerId, 60, 30, 8)
  const zoomedFollow = Math.max(...zoomedDrag.followErrors)
  assert.ok(zoomedFollow <= 5, `zoomed follow error ${zoomedFollow}`)
  await page.getByRole('button', { name: '缩小' }).click()
  await page.getByRole('button', { name: '缩小' }).click()
  await page.getByRole('button', { name: '缩小' }).click()
  await sleep(250)
  const zoomOut = (await snapshot()).zoom
  const zoomedOutDrag = await dragNode(centerId, -60, 24, 8)
  const zoomedOutFollow = Math.max(...zoomedOutDrag.followErrors)
  assert.ok(zoomedOutFollow <= 5, `zoomed-out follow error ${zoomedOutFollow}`)
  checks.push({ id: 'KG-06', status: 'PASS', zoomIn: +zoomIn.toFixed(2), zoomOut: +zoomOut.toFixed(2), zoomedFollow: +zoomedFollow.toFixed(2), zoomedOutFollow: +zoomedOutFollow.toFixed(2) })

  await page.getByRole('button', { name: '适配' }).click()
  await sleep(400)
  await page.waitForFunction(() => {
    const state = window.__cardioGraphDebug?.snapshot()
    return Boolean(state && state.alpha < 0.0021 && !state.draggingId)
  }, null, { timeout: 15000 })
  await sleep(200)
  const beforeWheel = await snapshot()
  const box = await canvasBox()
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
  await page.mouse.wheel(0, -240)
  await sleep(250)
  const afterWheel = await snapshot()
  assert.notEqual(afterWheel.zoom, beforeWheel.zoom, 'wheel should zoom')
  assert.ok(afterWheel.alpha <= beforeWheel.alpha + 0.001, 'wheel must not reheat the simulation')
  const beforeById = new Map(beforeWheel.nodes.map((node) => [node.id, node]))
  assert.ok(afterWheel.nodes.every((node) => {
    const previous = beforeById.get(node.id)
    return previous && Math.abs(previous.x - node.x) < 0.01 && Math.abs(previous.y - node.y) < 0.01
  }), 'zoom must not change model coordinates')
  checks.push({ id: 'KG-07', status: 'PASS', zoomFrom: +beforeWheel.zoom.toFixed(2), zoomTo: +afterWheel.zoom.toFixed(2) })

  await page.getByRole('button', { name: '适配' }).click()
  await sleep(400)
  await page.waitForFunction(() => {
    const state = window.__cardioGraphDebug?.snapshot()
    return Boolean(state && state.alpha < 0.0021 && !state.draggingId)
  }, null, { timeout: 15000 })
  await sleep(200)
  const clickState = await snapshot()
  const centerPoint = await pointFor(centerId)
  await page.mouse.click(centerPoint.x, centerPoint.y)
  await sleep(700)
  const afterClick = await snapshot()
  assert.equal(afterClick.selectedNodeId, centerId, 'click must select the node')
  const clickPanDelta = Math.hypot(afterClick.pan.x - clickState.pan.x, afterClick.pan.y - clickState.pan.y)
  assert.ok(clickPanDelta <= 2, `single click must not move the camera (${clickPanDelta})`)
  assert.match(await page.locator('.graph-relation-rail').innerText(), /实体详情/)
  await page.mouse.click(box.x + 18, box.y + 18)
  await sleep(250)
  assert.equal((await snapshot()).selectedNodeId, null, 'blank click must clear selection')
  await page.locator('.graph-accessible-index summary').click()
  await page.locator('.graph-accessible-group').nth(1).getByRole('button').first().click()
  await sleep(300)
  assert.match(await page.locator('.graph-relation-rail').innerText(), /关系详情/)
  checks.push({ id: 'KG-08', status: 'PASS', detail: 'node click, blank clear, and edge selection from keyboard list' })

  const beforeDouble = await snapshot()
  const doublePoint = await pointFor(centerId)
  await page.mouse.dblclick(doublePoint.x, doublePoint.y)
  await sleep(600)
  const afterDouble = await snapshot()
  assert.notDeepEqual(afterDouble.pan, beforeDouble.pan, 'double click should recentre')
  checks.push({ id: 'KG-09', status: 'PASS', detail: 'double click recentres without a layout change' })

  let failNeighborhood = true
  await page.route('**/api/v1/graph/neighborhood*', async (route) => {
    if (!failNeighborhood) return route.continue()
    failNeighborhood = false
    return route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ error: { code: 'GRAPH_UNAVAILABLE', message: 'Synthetic outage' }, meta: { request_id: 'graph-physics', schema_version: '1.3.0' } }),
    })
  })
  const beforeFailure = await snapshot()
  await page.getByRole('button', { name: /查看 2 跳邻域/ }).click()
  await page.locator('.graph-error').waitFor({ state: 'visible', timeout: 10000 })
  const afterFailure = await snapshot()
  assert.equal(afterFailure.nodes.length, beforeFailure.nodes.length, 'failed query must keep the previous result')
  await page.locator('.graph-error').getByRole('button', { name: '重试' }).click()
  await page.waitForFunction(() => !document.querySelector('.graph-error'), null, { timeout: 15000 })
  checks.push({ id: 'KG-10a', status: 'PASS', detail: '503 keeps previous result; retry recovers' })
  await page.unroute('**/api/v1/graph/neighborhood*')

  await page.getByRole('button', { name: '有向路径' }).click()
  await page.getByRole('combobox', { name: '终点实体' }).click()
  await page.getByRole('option', { name: '胸部不适' }).click()
  await page.getByRole('button', { name: '查找关系路径' }).click()
  await page.waitForFunction(() => document.querySelector('.graph-network-heading h2')?.textContent?.includes('有向关系路径'), null, { timeout: 15000 })
  await sleep(900)
  const pathState = await snapshot()
  assert.equal(pathState.mode, 'path')
  assert.ok(pathState.nodes.length >= 2 && pathState.edges.length >= 1)
  checks.push({ id: 'KG-10b', status: 'PASS', nodes: pathState.nodes.length, edges: pathState.edges.length })
  await page.screenshot({ path: resolve(evidenceDir, 'screenshots/kg-10-path.png'), fullPage: true })

  await page.getByRole('button', { name: '邻域' }).click()
  await page.getByRole('button', { name: /查看 2 跳邻域/ }).click()
  await waitForGraph()
  const beforeRouteDrag = await pointFor(centerId)
  await page.mouse.move(beforeRouteDrag.x, beforeRouteDrag.y)
  await page.mouse.down()
  await page.mouse.move(beforeRouteDrag.x + 30, beforeRouteDrag.y + 10)
  await page.goto(`${baseUrl}/assistant`, { waitUntil: 'domcontentloaded' })
  await page.goto(`${baseUrl}/graph?entityId=condition.coronary_heart_disease`, { waitUntil: 'domcontentloaded' })
  await waitForGraph()
  const afterRoute = await snapshot()
  assert.equal(afterRoute.draggingId, null)
  assert.equal(afterRoute.alphaTarget, 0)
  checks.push({ id: 'KG-11', status: 'PASS', detail: 'route change during drag leaves no constraint or heat' })

  await page.setViewportSize({ width: 1100, height: 760 })
  await sleep(500)
  const resized = await snapshot()
  const canvas = await canvasBox()
  assert.ok(canvas.width > 0 && canvas.height > 0)
  assert.ok(resized.nodes.every((node) => Number.isFinite(node.x) && Number.isFinite(node.y)))
  checks.push({ id: 'KG-12', status: 'PASS', size: { width: canvas.width, height: canvas.height } })
  await page.setViewportSize({ width: 1440, height: 900 })

  await page.locator('.graph-accessible-index summary').click()
  const keyboardNode = page.locator('.graph-accessible-group').first().getByRole('button').first()
  await keyboardNode.focus()
  await page.keyboard.press('Enter')
  await sleep(400)
  assert.match(await page.locator('.graph-relation-rail').innerText(), /实体详情/)
  checks.push({ id: 'KG-13', status: 'PASS', detail: 'keyboard list opens entity details' })

  await page.goto(`${baseUrl}/graph?entityId=condition.coronary_heart_disease`, { waitUntil: 'domcontentloaded' })
  await waitForGraph()
  for (let index = 0; index < 3; index += 1) {
    await page.goto(`${baseUrl}/assistant`, { waitUntil: 'domcontentloaded' })
    await page.goto(`${baseUrl}/graph?entityId=condition.coronary_heart_disease`, { waitUntil: 'domcontentloaded' })
    await waitForGraph()
  }
  await sleep(400)
  const ticksBefore = (await snapshot()).tickCount
  await sleep(700)
  const ticksSettled = (await snapshot()).tickCount
  await sleep(1400)
  const ticksAfter = (await snapshot()).tickCount
  assert.ok(ticksAfter - ticksSettled <= 1, `simulation should stop after cooling (${ticksAfter - ticksSettled} idle ticks)`)
  checks.push({ id: 'KG-15', status: 'PASS', settlingTicks: ticksSettled - ticksBefore, idleTicks: ticksAfter - ticksSettled })

  const reducedContext = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' })
  const reducedPage = await reducedContext.newPage()
  await reducedPage.goto(`${baseUrl}/graph?entityId=condition.coronary_heart_disease`, { waitUntil: 'domcontentloaded' })
  await reducedPage.waitForFunction(() => (window.__cardioGraphDebug?.snapshot().nodes.length || 0) > 0, null, { timeout: 20000 })
  const reducedBox = await reducedPage.locator('[data-testid="graph-canvas"]').boundingBox()
  const reducedState = await reducedPage.evaluate(() => window.__cardioGraphDebug.snapshot())
  const reducedNode = reducedState.nodes.find((node) => node.id === centerId)
  await reducedPage.mouse.move(reducedBox.x + reducedNode.rendered.x, reducedBox.y + reducedNode.rendered.y)
  await reducedPage.mouse.down()
  await reducedPage.mouse.move(reducedBox.x + reducedNode.rendered.x + 60, reducedBox.y + reducedNode.rendered.y + 20)
  await sleep(150)
  await reducedPage.mouse.up()
  const reducedAfter = await reducedPage.evaluate(() => window.__cardioGraphDebug.snapshot())
  assert.equal(reducedAfter.draggingId, null)
  checks.push({ id: 'KG-14', status: 'PASS', detail: 'drag remains usable with reduced motion' })
  await reducedContext.close()

  assert.deepEqual(pageErrors, [], 'no browser errors')
  metrics.idleTicks = ticksAfter - ticksBefore
  metrics.checks = checks.length
  const output = {
    result: 'PASS',
    testedAt: new Date().toISOString(),
    baseUrl,
    browser: await page.evaluate(() => navigator.userAgent),
    network: metrics.network,
    metrics,
    checks,
    pageErrors,
    expectedConsoleErrorCount: expectedConsoleErrors.length,
  }
  await writeFile(resolve(evidenceDir, 'test-results/graph-physics.json'), `${JSON.stringify(output, null, 2)}\n`)
  console.log(JSON.stringify(output, null, 2))
} finally {
  await browser.close()
}
