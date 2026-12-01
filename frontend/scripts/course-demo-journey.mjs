import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright'

const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:8080'
const evidenceDir = resolve(process.env.CARDIOATLAS_COURSE_EVIDENCE_DIR || '../docs/evidence/course-demo')
const screenshotDir = resolve(evidenceDir, 'ui-journey')
const printDir = resolve(evidenceDir, 'print')
const videoDir = resolve(evidenceDir, 'video')
await Promise.all([mkdir(screenshotDir, { recursive: true }), mkdir(printDir, { recursive: true }), mkdir(videoDir, { recursive: true })])

const headless = process.env.COURSE_DEMO_HEADLESS !== 'false'
const launchArgs = process.env.COURSE_DEMO_GPU === 'true' ? ['--enable-webgl'] : ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']
const browser = await chromium.launch({
  headless,
  executablePath: process.env.CHROME_BIN || chromium.executablePath(),
  args: launchArgs,
})
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  recordVideo: { dir: videoDir, size: { width: 1440, height: 900 } },
})
const page = await context.newPage()
const pageErrors = []
const consoleErrors = []
const expectedMissingSourceErrors = []
const failedRequests = []
const badResponses = []
const expectedMissingSources = []
const routes = []
const pdfs = []
page.on('pageerror', (error) => pageErrors.push(error.message))
page.on('console', (message) => {
  if (message.type() !== 'error') return
  const text = message.text()
  if (/Failed to load resource: the server responded with a status of 404 \(Not Found\)/.test(text)
    && /\/api\/v1\/catalog\/sources\/source\.ncbi_aorta$/.test(message.location().url)) {
    expectedMissingSourceErrors.push({ path: new URL(message.location().url).pathname, text })
    return
  }
  consoleErrors.push(text)
})
page.on('requestfailed', (request) => {
  if (!/ERR_ABORTED|aborted/i.test(request.failure()?.errorText || '')) failedRequests.push({ url: request.url(), error: request.failure()?.errorText || 'unknown' })
})
page.on('response', (response) => {
  if (response.status() < 400) return
  const url = new URL(response.url())
  if (response.status() === 404 && url.pathname === '/api/v1/catalog/sources/source.ncbi_aorta') {
    expectedMissingSources.push({ path: url.pathname, status: response.status() })
    return
  }
  badResponses.push({ url: response.url(), status: response.status() })
})
page.on('framenavigated', (frame) => {
  if (frame === page.mainFrame()) {
    try { routes.push(new URL(page.url()).pathname) } catch { /* about:blank during startup */ }
  }
})
await page.addInitScript(() => {
  window.__cardioatlasPrintRequested = false
  window.print = () => { window.__cardioatlasPrintRequested = true }
})

const result = {
  result: 'FAIL',
  baseUrl,
  browser: { userAgent: '', webglRenderer: '', headless, launchArgs },
  routeSequence: routes,
  pageErrors,
  consoleErrors,
  expectedMissingSourceErrors,
  failedRequests,
  badResponses,
  pdfs,
  steps: [],
  canvasPickTested: false,
  startedAt: new Date().toISOString(),
}
let failure = null
let videoPath = null

async function screenshot(name) {
  await page.screenshot({ path: resolve(screenshotDir, `${name}.png`), fullPage: true })
}

async function navigateByLink(selector, expectedPath) {
  await page.locator(selector).click()
  await page.waitForURL((url) => url.pathname === expectedPath, { timeout: 15000 })
  await page.locator('main h1, .page-heading h1').first().waitFor({ state: 'visible', timeout: 15000 })
}

try {
  const healthResponse = await page.request.get(`${baseUrl}/api/v1/health`)
  assert.equal(healthResponse.status(), 200, 'course API health')
  const health = await healthResponse.json()
  assert.equal(health.data.services.content, 'course_demo', 'explicit course demo must be enabled')

  await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
  await page.locator('.course-demo-notice').waitFor({ state: 'visible', timeout: 20000 })
  const homeModelStartedAt = performance.now()
  await page.waitForFunction(() => document.querySelector('.home-showcase [data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready', null, { timeout: 45000 })
  result.browser.homeModelReadyMs = Math.round(performance.now() - homeModelStartedAt)
  result.steps.push({ id: 'home', status: 'PASS', visibleCourseNotice: true })
  await screenshot('01-home')
  result.browser.userAgent = await page.evaluate(() => navigator.userAgent)
  result.browser.webglRenderer = await page.evaluate(() => {
    const canvas = document.createElement('canvas')
    const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl')
    const extension = gl?.getExtension('WEBGL_debug_renderer_info')
    return extension ? gl.getParameter(extension.UNMASKED_RENDERER_WEBGL) : 'unavailable'
  })

  await navigateByLink('.main-nav a[href="/atlas"]', '/atlas')
  await page.locator('.atlas-section-nav a[href="/atlas/symptoms"]').click()
  await page.waitForURL((url) => url.pathname === '/atlas/symptoms', { timeout: 15000 })
  await page.locator('.atlas-section-nav a[aria-current="page"]').filter({ hasText: '症状学习' }).waitFor({ state: 'visible' })
  await page.locator('.symptom-list .topic-choice').first().click()
  const association = page.locator('.association-item').first()
  await association.waitFor({ state: 'visible', timeout: 20000 })
  await association.locator('.source-list summary').click()
  await association.locator('.source-card-list a').first().waitFor({ state: 'visible', timeout: 15000 })
  const sourceHref = await association.locator('.source-card-list a').first().getAttribute('href')
  assert.match(sourceHref || '', /^https:\/\//, 'symptom association source must link to HTTPS')
  result.steps.push({ id: 'symptom-and-source', status: 'PASS', sourceHref })
  await screenshot('02-symptoms-and-source')

  await association.getByRole('button', { name: '打开关系图谱' }).click()
  await page.waitForURL((url) => url.pathname === '/graph', { timeout: 15000 })
  await page.locator('.graph-accessible-index summary').click()
  const graphNode = page.locator('.graph-accessible-group').first().getByRole('button').first()
  await graphNode.waitFor({ state: 'visible', timeout: 20000 })
  await graphNode.click()
  await page.locator('.graph-selected-relation').waitFor({ state: 'visible', timeout: 15000 })
  await page.locator('.graph-selected-relation + .graph-node-summary').waitFor({ state: 'visible', timeout: 15000 })
  await screenshot('03-graph')
  const selectedGraphNode = await page.locator('.graph-selected-relation strong').first().textContent()
  await page.getByRole('link', { name: '打开百科详情' }).click()
  await page.waitForURL((url) => url.pathname === '/atlas', { timeout: 15000 })
  await page.locator('.entity-detail-panel').waitFor({ state: 'visible', timeout: 15000 })
  result.steps.push({ id: 'graph-to-atlas', status: 'PASS', selectedGraphNode })

  await page.goto(`${baseUrl}/atlas?focusSearch=1`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/atlas' && url.searchParams.get('focusSearch') === '1', { timeout: 15000 })
  const catalogSearch = page.locator('.catalog-search-field input')
  await catalogSearch.waitFor({ state: 'visible', timeout: 10000 })
  await catalogSearch.fill('左冠状动脉')
  await catalogSearch.press('Enter')
  const coronaryRow = page.locator('.entity-row').filter({ hasText: '左冠状动脉' }).first()
  await coronaryRow.waitFor({ state: 'visible', timeout: 15000 })
  await coronaryRow.click()
  await page.locator('.entity-detail-panel h2').filter({ hasText: '左冠状动脉' }).waitFor({ state: 'visible', timeout: 15000 })
  await page.locator('.entity-detail-panel .source-list summary').click()
  await page.locator('.entity-detail-panel .source-card-list a').first().waitFor({ state: 'visible', timeout: 15000 })
  await screenshot('04-atlas')
  await page.getByRole('link', { name: '在 3D 模型中定位' }).click()
  await page.waitForURL((url) => url.pathname === '/explore', { timeout: 15000 })
  const referenceModelStartedAt = performance.now()
  await page.waitForFunction(() => document.querySelector('[data-model-mode="reference"][data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready', null, { timeout: 45000 })
  result.browser.referenceModelReadyMs = Math.round(performance.now() - referenceModelStartedAt)
  const coronaryPick = page.locator('.structure-item[data-mesh-name="VH_M_left_coronary_artery"] .structure-pick')
  await coronaryPick.click()
  await page.locator('[data-testid="selected-entity"][data-entity-id="anatomy.left_coronary_artery"]').waitFor({ state: 'visible', timeout: 15000 })
  result.steps.push({ id: 'atlas-to-3d', status: 'PASS', selectedEntityId: 'anatomy.left_coronary_artery', renderer: result.browser.webglRenderer })
  await page.getByRole('button', { name: '清除选择' }).click()
  await page.locator('.empty-selection').waitFor({ state: 'visible', timeout: 5000 })
  const canvasPickPoint = await page.evaluate(() => window.__cardioAtlasDebugInstances?.reference?.pickPoint('VH_M_right_coronary_artery') ?? null)
  assert.ok(canvasPickPoint, 'right coronary artery must have a visible canvas-pick point')
  await page.mouse.click(canvasPickPoint.x, canvasPickPoint.y)
  await page.locator('[data-testid="selected-entity"][data-entity-id="anatomy.right_coronary_artery"]').waitFor({ state: 'visible', timeout: 15000 })
  result.canvasPickTested = true
  result.steps.push({ id: '3d-canvas-pick', status: 'PASS', meshName: 'VH_M_right_coronary_artery', selectedEntityId: 'anatomy.right_coronary_artery' })
  const heapBeforeCycles = await page.evaluate(() => performance.memory?.usedJSHeapSize ?? null)
  const cycleStartedAt = performance.now()
  for (let cycle = 0; cycle < 10; cycle += 1) {
    await page.getByRole('button', { name: '清除选择' }).click()
    await page.locator('.empty-selection').waitFor({ state: 'visible', timeout: 5000 })
    await coronaryPick.click()
    await page.locator('[data-testid="selected-entity"][data-entity-id="anatomy.left_coronary_artery"]').waitFor({ state: 'visible', timeout: 5000 })
  }
  const cycleDurationMs = Math.round(performance.now() - cycleStartedAt)
  const heapAfterCycles = await page.evaluate(() => performance.memory?.usedJSHeapSize ?? null)
  result.steps.push({ id: '3d-select-reset-cycles', status: 'PASS', iterations: 10, durationMs: cycleDurationMs, heapBeforeBytes: heapBeforeCycles, heapAfterBytes: heapAfterCycles })
  await screenshot('05-3d-coronary')

  await page.getByRole('link', { name: '血流演示', exact: true }).click()
  await page.waitForURL((url) => url.pathname === '/flow', { timeout: 15000 })
  await page.locator('.heart-flow-overlay').waitFor({ state: 'visible', timeout: 15000 })
  await page.locator('.heart-canvas-host[data-state="ready"]').waitFor({ timeout: 30000 })
  const cfdPanel = page.locator('.heart-flow-demo')
  await cfdPanel.waitFor({ state: 'visible', timeout: 15000 })
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-model-mode'), 'reference')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-path-points'), '560')
  assert.match(await cfdPanel.innerText(), /下腔静脉 → 右心房/)
  await page.locator('.flow-navigation .flow-phase-nav button').filter({ hasText: '右心流出' }).click()
  await page.locator('.heart-canvas-host[data-flow-phase="right-heart-pulmonary-outflow"]').waitFor({ state: 'visible', timeout: 5000 })
  assert.match(await cfdPanel.innerText(), /右心房[\s\S]*右心室[\s\S]*肺动脉干/)
  await page.getByRole('button', { name: '冠脉循环' }).click()
  await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('mode') === 'coronary', { timeout: 15000 })
  await page.locator('.flow-navigation .flow-phase-nav button').filter({ hasText: '冠状动脉供血' }).click()
  await page.locator('.heart-canvas-host[data-flow-phase="coronary-arterial-supply"]').waitFor({ state: 'visible', timeout: 5000 })
  assert.match(await cfdPanel.innerText(), /左冠状动脉[\s\S]*左前降支[\s\S]*右冠状动脉/)
  await page.getByRole('button', { name: '暂停动画' }).click()
  await page.getByRole('button', { name: '从入口重播' }).click()
  assert.match(await cfdPanel.innerText(), /0\.0 \/ 5\.0 秒/)
  result.steps.push({ id: 'whole-heart-and-coronary-flow-in-current-3d-model', status: 'PASS', phases: ['systemic-venous-return', 'right-heart-pulmonary-outflow', 'coronary-arterial-supply'], route: 'systemic veins → right heart → pulmonary arteries; pulmonary veins → left heart → aorta; coronary artery and vein paths' })
  await screenshot('06-whole-heart-flow-in-3d')

  await navigateByLink('.main-nav a[href="/assistant"]', '/assistant')
  await page.locator('#chat-question').fill('冠状动脉如何为心肌供血？')
  await page.getByRole('button', { name: '发送' }).click()
  const assistantAnswer = page.locator('.message-assistant.message-completed').last()
  await assistantAnswer.waitFor({ state: 'visible', timeout: 60000 })
  const evidenceAction = assistantAnswer.locator('.message-actions .detail-action').filter({ hasText: /查看来源|检索资料/ }).first()
  await evidenceAction.waitFor({ state: 'visible', timeout: 15000 })
  const answerMode = await assistantAnswer.locator('.excerpt-answer').count() ? '检索资料摘录' : '受控模型回答'
  result.steps.push({ id: 'assistant-with-evidence', status: 'PASS', answerMode, evidenceAction: (await evidenceAction.innerText()).trim() })
  await screenshot('07-assistant-evidence')

  await page.getByRole('button', { name: '新建对话' }).click()
  await page.locator('.chat-empty-state').waitFor({ state: 'visible' })
  await page.locator('#chat-question').fill('我现在胸痛并且呼吸困难')
  await page.getByRole('button', { name: '发送' }).click()
  const urgentAnswer = page.locator('.message-assistant.message-completed').last()
  await urgentAnswer.waitFor({ state: 'visible', timeout: 15000 })
  assert.match(await urgentAnswer.locator('.message-content').innerText(), /立即联系所在地急救服务/)
  assert.match(await urgentAnswer.locator('.message-content').innerText(), /不能判断病因或严重程度/)
  result.steps.push({ id: 'urgent-safety-case', status: 'PASS', answerMode: 'blocked' })
  await screenshot('08-urgent-safety')

  await navigateByLink('.main-nav a[href="/atlas"]', '/atlas')
  await page.locator('.atlas-section-nav a[href="/atlas/topics"]').click()
  await page.waitForURL((url) => url.pathname === '/atlas/topics', { timeout: 15000 })
  await page.locator('.atlas-section-nav a[aria-current="page"]').filter({ hasText: '专题讲解' }).waitFor({ state: 'visible' })
  const topicButtons = page.locator('.education-list .topic-choice')
  await topicButtons.first().waitFor({ state: 'visible', timeout: 15000 })
  const topicCount = await topicButtons.count()
  assert.equal(topicCount, 3, 'course handout topics')
  for (let index = 0; index < topicCount; index += 1) {
    const button = page.locator('.education-list .topic-choice').nth(index)
    const title = (await button.locator('strong').innerText()).trim()
    await button.click()
    await page.locator('.topic-step').waitFor({ state: 'visible', timeout: 15000 })
    for (const audience of ['patient', 'professional']) {
      const previousAudience = new URL(page.url()).searchParams.get('audience') || 'patient'
      await page.locator('.audience-select .el-select').click()
      await page.getByRole('option', { name: audience === 'professional' ? '专业版' : '通用版' }).click()
      if (previousAudience !== audience) {
        await page.waitForURL((url) => url.searchParams.get('audience') === audience, { timeout: 15000 })
      }
      await page.locator('.topic-loading').waitFor({ state: 'detached', timeout: 15000 })
      await page.locator('.topic-step').waitFor({ state: 'visible', timeout: 15000 })
      await page.locator('.topic-handout-actions button').waitFor({ state: 'visible', timeout: 15000 })
      const printText = await page.locator('.print-handout').innerText()
      assert.match(printText, /参考来源/)
      assert.match(printText, /不用于个人诊断/)
      await page.evaluate(() => { window.__cardioatlasPrintRequested = false })
      await page.locator('.topic-handout-actions button').click()
      assert.equal(await page.evaluate(() => window.__cardioatlasPrintRequested), true, 'print button must invoke browser print')
      await page.emulateMedia({ media: 'print' })
      const safeTitle = title.replace(/[^\p{L}\p{N}_.-]/gu, '_')
      const filename = `${safeTitle}-${audience}.pdf`
      const filePath = resolve(printDir, filename)
      const pdf = await page.pdf({ path: filePath, format: 'A4', preferCSSPageSize: true, printBackground: true })
      assert.ok(pdf.byteLength > 1000, `PDF output for ${filename}`)
      pdfs.push({ topic: title, audience, filename, bytes: pdf.byteLength, includesSource: true, includesCourseDisclaimer: true })
      await page.emulateMedia({ media: 'screen' })
    }
  }
  await screenshot('09-presentation-print')
  result.steps.push({ id: 'presentation-and-print', status: 'PASS', topicCount, pdfCount: pdfs.length })

  assert.equal(pdfs.length, 6, 'all three topics need both audience PDFs')
  assert.deepEqual(pageErrors, [], 'browser page errors')
  assert.deepEqual(consoleErrors, [], 'browser console errors')
  assert.deepEqual(failedRequests, [], 'failed requests')
  assert.deepEqual(badResponses, [], 'HTTP error responses')
  result.result = 'PASS'
} catch (error) {
  failure = error instanceof Error ? `${error.name}: ${error.message}` : String(error)
  result.failure = failure
  try { await screenshot('failure') } catch { /* preserve the original failure */ }
} finally {
  result.routeSequence = [...routes]
  result.pageErrors = [...pageErrors]
  result.consoleErrors = [...consoleErrors]
  result.expectedMissingSourceErrors = [...expectedMissingSourceErrors]
  result.expectedMissingSources = [...expectedMissingSources]
  result.failedRequests = [...failedRequests]
  result.badResponses = [...badResponses]
  result.pdfs = [...pdfs]
  result.finishedAt = new Date().toISOString()
  const video = page.video()
  await context.close()
  if (video) {
    try { videoPath = await video.path() } catch { videoPath = null }
  }
  result.videoPath = videoPath
  await writeFile(resolve(evidenceDir, 'course-demo-journey.json'), JSON.stringify(result, null, 2) + '\n')
  await browser.close()
}

console.log(JSON.stringify(result, null, 2))
if (failure) process.exitCode = 1
