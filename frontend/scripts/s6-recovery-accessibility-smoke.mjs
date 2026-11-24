import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/release/2026-11-17-be4de5c')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const resultsDir = resolve(evidenceDir, 'test-results')
const screenshotDir = resolve(evidenceDir, 'screenshots')
await Promise.all([mkdir(resultsDir, { recursive: true }), mkdir(screenshotDir, { recursive: true })])

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}),
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
const page = await context.newPage()
const uncaughtErrors = []
const consoleErrors = []
const expectedFailureConsoleErrors = []
const failedResponses = []
const externalRequests = []
page.on('pageerror', (error) => uncaughtErrors.push(error.message))
page.on('console', (message) => {
  if (message.type() !== 'error') return
  const text = message.text()
  if (/Failed to load resource: the server responded with a status of 503 \(Service Unavailable\)/.test(text)) {
    expectedFailureConsoleErrors.push(text)
    return
  }
  consoleErrors.push(text)
})
page.on('response', (response) => {
  if (response.status() >= 500) failedResponses.push({ path: new URL(response.url()).pathname, status: response.status() })
})
page.on('request', (request) => {
  if (new URL(request.url()).origin !== new URL(baseUrl).origin) externalRequests.push(request.url())
})

async function failFirst(pathname, method = 'GET') {
  let attempts = 0
  const matcher = (input) => new URL(String(input)).pathname === pathname
  const handler = async (route) => {
    if (route.request().method() !== method) return route.continue()
    attempts += 1
    if (attempts === 1) {
      return route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({
          error: { code: 'SERVICE_UNAVAILABLE', message: 'Synthetic one-time outage for retry verification.' },
          meta: { request_id: 'retry-fixture', schema_version: '1.3.0' },
        }),
      })
    }
    return route.continue()
  }
  await page.route(matcher, handler)
  return {
    attempts: () => attempts,
    remove: () => page.unroute(matcher, handler),
  }
}

async function waitForAnyVisible(selectors) {
  await Promise.race(selectors.map((selector) => page.locator(selector).first().waitFor({ state: 'visible' })))
}

async function inspectBasicAccessibility(routeName) {
  const result = await page.evaluate(() => {
    const visible = (element) => {
      if (element.closest('details:not([open])')) return false
      const style = getComputedStyle(element)
      return element.getClientRects().length > 0 && style.visibility !== 'hidden' && style.display !== 'none'
    }
    const nameOf = (element) => {
      const labelledBy = element.getAttribute('aria-labelledby')
      const labelledText = labelledBy
        ? labelledBy.split(/\s+/).map((id) => document.getElementById(id)?.textContent?.trim() || '').join(' ')
        : ''
      const labelText = 'labels' in element
        ? Array.from(element.labels || []).map((label) => label.textContent?.trim() || '').join(' ')
        : ''
      return (element.getAttribute('aria-label') || labelledText || labelText || element.innerText || element.getAttribute('alt') || element.getAttribute('title') || '').trim()
    }
    const selectors = 'a[href], button:not(:disabled), input:not(:disabled):not([type="hidden"]), select:not(:disabled), textarea:not(:disabled), summary, [tabindex="0"]'
    const controls = Array.from(document.querySelectorAll(selectors)).filter(visible)
    const unnamedControls = controls
      .filter((element) => !nameOf(element))
      .map((element) => `${element.tagName.toLowerCase()}.${String(element.className || '').toString().trim().replace(/\s+/g, '.')}`)
    const imagesWithoutAlt = Array.from(document.images).filter((image) => !image.hasAttribute('alt')).map((image) => image.src)
    return {
      h1Count: document.querySelectorAll('h1').length,
      visibleControlCount: controls.length,
      unnamedControls,
      imagesWithoutAlt,
      documentWidth: document.documentElement.scrollWidth,
      viewportWidth: window.innerWidth,
    }
  })
  assert.equal(result.h1Count, 1, `${routeName}: expected one page-level heading`)
  assert.deepEqual(result.unnamedControls, [], `${routeName}: visible interactive control is missing a name`)
  assert.deepEqual(result.imagesWithoutAlt, [], `${routeName}: image is missing alt text`)
  assert.ok(result.documentWidth <= result.viewportWidth, `${routeName}: horizontal overflow ${JSON.stringify(result)}`)

  await page.evaluate(() => {
    document.body.tabIndex = -1
    document.body.focus()
  })
  await page.keyboard.press('Tab')
  const firstTabStop = await page.evaluate(() => {
    const element = document.activeElement
    return {
      tag: element?.tagName.toLowerCase() || '',
      name: element?.getAttribute('aria-label') || element?.textContent?.trim() || '',
      isBody: element === document.body,
    }
  })
  assert.equal(firstTabStop.isBody, false, `${routeName}: Tab did not reach an interactive control`)
  const focusedControlIndices = []
  const currentVisibleControlIndex = () => page.evaluate(() => {
    const visible = (element) => {
      if (element.closest('details:not([open])')) return false
      const style = getComputedStyle(element)
      return element.getClientRects().length > 0 && style.visibility !== 'hidden' && style.display !== 'none'
    }
    const selectors = 'a[href], button:not(:disabled), input:not(:disabled):not([type="hidden"]), select:not(:disabled), textarea:not(:disabled), summary, [tabindex="0"]'
    const controls = Array.from(document.querySelectorAll(selectors)).filter(visible)
    return controls.indexOf(document.activeElement)
  })
  let index = await currentVisibleControlIndex()
  if (index >= 0) focusedControlIndices.push(index)
  for (let attempt = 0; attempt < result.visibleControlCount; attempt += 1) {
    await page.keyboard.press('Tab')
    index = await currentVisibleControlIndex()
    if (index < 0 || focusedControlIndices.includes(index)) break
    focusedControlIndices.push(index)
  }
  const keyboardTraversal = {
    visibleControls: result.visibleControlCount,
    reachedControls: focusedControlIndices.length,
    complete: focusedControlIndices.length === result.visibleControlCount,
  }
  assert.equal(keyboardTraversal.complete, true, `${routeName}: keyboard did not reach every visible control (${JSON.stringify(keyboardTraversal)})`)
  return { ...result, firstTabStop, keyboardTraversal }
}

const routeResults = []

// Home: recover the source asset after a one-time 503.
await page.emulateMedia({ reducedMotion: 'reduce' })
let assetAttempts = 0
const assetMatcher = (input) => new URL(String(input)).pathname === '/assets/heart-realistic-neshallads.glb'
const assetHandler = async (route) => {
  assetAttempts += 1
  if (assetAttempts === 1) return route.fulfill({ status: 503, body: 'temporary fixture outage' })
  return route.continue()
}
await page.route(assetMatcher, assetHandler)
await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
await page.getByRole('heading', { name: /看见结构/ }).waitFor()
await page.getByRole('alert').getByRole('button', { name: '重试' }).click()
await page.waitForFunction(() => document.querySelector('.home-showcase [data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready', null, { timeout: 30000 })
assert.equal(assetAttempts, 2)
const reducedMotionState = await page.evaluate(() => {
  const canvas = document.querySelector('[data-testid="heart-canvas"]')
  const stats = window.__cardioAtlasDebug?.stats?.() || {}
  return {
    canvasPreference: canvas?.getAttribute('data-reduced-motion') || '',
    preference: stats.reducedMotion,
    dampingEnabled: stats.dampingEnabled,
  }
})
assert.deepEqual(reducedMotionState, { canvasPreference: 'true', preference: true, dampingEnabled: false })
routeResults.push({ route: '/', recoveredAfter: 'model asset retry', attempts: assetAttempts, reducedMotion: reducedMotionState, accessibility: await inspectBasicAccessibility('/') })
await page.unroute(assetMatcher, assetHandler)
await page.emulateMedia({ reducedMotion: 'no-preference' })
await page.waitForFunction(() => {
  const stats = window.__cardioAtlasDebug?.stats?.() || {}
  return stats.reducedMotion === false && stats.dampingEnabled === true
}, null, { timeout: 15000 })
const restoredMotionState = await page.evaluate(() => {
  const stats = window.__cardioAtlasDebug?.stats?.() || {}
  return { preference: stats.reducedMotion, dampingEnabled: stats.dampingEnabled }
})
assert.deepEqual(restoredMotionState, { preference: false, dampingEnabled: true })
routeResults[0].motionPreferenceRestored = restoredMotionState

// Explore: retry the approved visual mapping manifest while the local model remains usable.
let routeState = await failFirst('/api/v1/visual/manifest')
await page.goto(`${baseUrl}/explore`, { waitUntil: 'domcontentloaded' })
await page.getByRole('alert').getByRole('button', { name: '重试映射清单' }).click()
await page.waitForFunction(() => document.querySelector('[role="alert"] .text-action') === null)
await page.locator('[data-testid="asset-loading"][data-state="ready"]').waitFor({ timeout: 30000 })
assert.equal(routeState.attempts(), 2)
routeResults.push({ route: '/explore', recoveredAfter: 'visual manifest retry', attempts: routeState.attempts(), accessibility: await inspectBasicAccessibility('/explore') })
await routeState.remove()

// Each API page recovers from one temporary service error through its visible Retry control.
const pageCases = [
  { path: '/atlas/symptoms', endpoint: '/api/v1/symptoms', heading: '症状与表现学习', ready: () => waitForAnyVisible(['[data-testid="symptoms-empty"]', '.symptom-list .topic-choice']) },
  { path: '/atlas', endpoint: '/api/v1/catalog/entities', heading: '知识目录', ready: () => waitForAnyVisible(['[data-testid="catalog-empty"]', '.entity-row']) },
  { path: '/graph', endpoint: '/api/v1/graph/stats', heading: '知识图谱', ready: () => waitForAnyVisible(['[data-testid="graph-empty"]', '.graph-accessible-index button']) },
  { path: '/atlas/topics', endpoint: '/api/v1/present/topics', heading: '专题讲解与讲义', ready: () => waitForAnyVisible(['[data-testid="presentation-empty"]', '.education-list .topic-choice']) },
]

for (const testCase of pageCases) {
  routeState = await failFirst(testCase.endpoint)
  await page.goto(`${baseUrl}${testCase.path}`, { waitUntil: 'domcontentloaded' })
  await page.getByRole('heading', { name: testCase.heading }).waitFor()
  await page.getByRole('alert').getByRole('button', { name: '重试' }).click()
  await testCase.ready()
  assert.equal(routeState.attempts(), 2, `${testCase.path}: expected one failed attempt and one retry`)
  routeResults.push({ route: testCase.path, recoveredAfter: `${testCase.endpoint} retry`, attempts: routeState.attempts(), accessibility: await inspectBasicAccessibility(testCase.path) })
  await routeState.remove()
}

// Assistant: retry a failed explain request after a general education question.
routeState = await failFirst('/api/v1/assistant/explain', 'POST')
await page.goto(`${baseUrl}/assistant`, { waitUntil: 'domcontentloaded' })
await page.getByLabel('输入一般知识问题').fill('冠状动脉如何供血？')
await page.getByRole('button', { name: /检索教学资料/ }).click()
await page.getByRole('alert').getByRole('button', { name: '重试' }).click()
await page.getByTestId('assistant-result').waitFor()
assert.equal(routeState.attempts(), 2)
routeResults.push({ route: '/assistant', recoveredAfter: 'explain retry', attempts: routeState.attempts(), accessibility: await inspectBasicAccessibility('/assistant') })
await routeState.remove()

// Mobile layout and a11y name checks across every page route.
const mobileWidths = []
const refreshedRoutes = []
for (const path of ['/', '/explore', '/flow?mode=coronary&phase=coronary-arterial-supply', '/atlas', '/atlas/symptoms', '/atlas/topics', '/graph', '/assistant']) {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(`${baseUrl}${path}`, { waitUntil: 'domcontentloaded' })
  await page.locator('h1').first().waitFor()
  const headingBeforeRefresh = await page.locator('h1').first().innerText()
  await page.reload({ waitUntil: 'domcontentloaded' })
  await page.locator('h1').first().waitFor()
  assert.equal(await page.locator('h1').first().innerText(), headingBeforeRefresh, `${path}: page heading changed after deep-link refresh`)
  const width = await page.evaluate(() => ({ viewport: window.innerWidth, document: document.documentElement.scrollWidth }))
  assert.ok(width.document <= width.viewport, `${path}: mobile horizontal overflow ${JSON.stringify(width)}`)
  mobileWidths.push({ path, ...width })
  refreshedRoutes.push(path)
}

await page.setViewportSize({ width: 1440, height: 900 })
await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
await page.getByRole('link', { name: /开始探索/ }).click()
await page.waitForURL('**/explore')
await page.goBack()
await page.waitForURL(`${baseUrl}/`)
await page.getByRole('heading', { name: /看见结构/ }).waitFor()
await page.goForward()
await page.waitForURL('**/explore')
await page.getByRole('heading', { name: '解剖结构' }).waitFor()
const historyNavigation = ['home → explore', 'back → home', 'forward → explore']

assert.deepEqual(uncaughtErrors, [])
assert.deepEqual(consoleErrors, [], 'browser console errors')
assert.deepEqual(externalRequests, [])
assert.deepEqual(failedResponses.map(({ status }) => status), [503, 503, 503, 503, 503, 503, 503])
const result = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  baseUrl,
  routeResults,
  refreshedRoutes,
  historyNavigation,
  expectedTransientFailures: failedResponses,
  mobileWidths,
  uncaughtErrors,
  consoleErrors,
  expectedFailureConsoleErrorCount: expectedFailureConsoleErrors.length,
  externalRequests: externalRequests.length,
  scope: 'accessible names/headings/alt, Tab traversal of all detected visible controls, and reduced-motion damping behavior; not a full WCAG audit',
}
await writeFile(resolve(resultsDir, 's6-recovery-accessibility.json'), `${JSON.stringify(result, null, 2)}\n`)
await browser.close()
console.log(JSON.stringify(result, null, 2))
