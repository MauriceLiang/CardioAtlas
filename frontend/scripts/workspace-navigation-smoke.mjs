import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright'

const evidenceDir = resolve(process.env.CARDIOATLAS_EVIDENCE_DIR || '../docs/evidence/course-demo/2026-11-24-five-workspaces')
const screenshotDir = resolve(evidenceDir, 'screenshots')
const resultsDir = resolve(evidenceDir, 'test-results')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
await Promise.all([mkdir(screenshotDir, { recursive: true }), mkdir(resultsDir, { recursive: true })])

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}),
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const pageErrors = []
const unexpectedResponses = []
page.on('pageerror', (error) => pageErrors.push(error.message))
page.on('response', (response) => {
  if (response.status() >= 500) unexpectedResponses.push(`${response.status()} ${response.url()}`)
})
const meta = { request_id: 'workspace-navigation-fixture', schema_version: '1.3.0' }
const envelope = (data) => ({ data, meta })
await page.route('**/api/v1/**', async (route) => {
  const url = new URL(route.request().url())
  const responses = {
    '/api/v1/health': { status: 'degraded', services: { content: 'awaiting_review' }, versions: {} },
    '/api/v1/visual/manifest': { assetVersion: 'fixture', meshMappings: [], sceneIds: [], license: 'fixture only' },
    '/api/v1/catalog/entities': { items: [], total: 0, page: 1 },
    '/api/v1/symptoms': { items: [], safetyNotice: 'Fixture only. No medical content.' },
    '/api/v1/present/topics': { items: [] },
    '/api/v1/graph/stats': { entityCount: 0, relationCount: 0, sourceCount: 0, graphVersion: 'fixture' },
  }
  return route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify(envelope(responses[url.pathname] || {})),
  })
})

async function oneActiveWorkspace(expectedLabel) {
  const currentLinks = page.locator('.main-nav a[aria-current="page"]')
  await currentLinks.waitFor({ state: 'visible' })
  assert.equal(await currentLinks.count(), 1, `${expectedLabel}: exactly one workspace should be active`)
  assert.equal((await currentLinks.innerText()).trim(), expectedLabel)
}

async function assertNoHorizontalOverflow(label) {
  const size = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
  }))
  assert.ok(size.document <= size.viewport, `${label}: horizontal overflow ${JSON.stringify(size)}`)
  return size
}

try {
  await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
  const navLabels = await page.locator('.main-nav a').allInnerTexts()
  assert.deepEqual(navLabels.map((label) => label.trim()), ['心脏探索', '血流演示', '医学百科', '知识图谱', '智能问答'])
  await page.screenshot({ path: resolve(screenshotDir, 'workspace-home-desktop.png'), fullPage: true })

  const workspaceRoutes = [
    { label: '心脏探索', path: '/explore', heading: '解剖结构' },
    { label: '血流演示', path: '/flow', heading: '血流演示' },
    { label: '医学百科', path: '/atlas', section: '知识目录' },
    { label: '知识图谱', path: '/graph', heading: '知识图谱' },
    { label: '智能问答', path: '/assistant', heading: '智能问答' },
  ]
  for (const item of workspaceRoutes) {
    await page.locator('.main-nav a').filter({ hasText: item.label }).click()
    await page.waitForURL((url) => url.pathname === item.path)
    if (item.heading) await page.getByRole('heading', { name: item.heading, exact: true }).waitFor({ state: 'visible' })
    if (item.section) {
      const sectionLink = page.locator('.atlas-section-nav a[aria-current="page"]')
      await sectionLink.waitFor({ state: 'visible' })
      assert.equal((await sectionLink.innerText()).trim(), item.section)
    }
    await oneActiveWorkspace(item.label)
    await assertNoHorizontalOverflow(item.path)
  }

  await page.locator('.main-nav a').filter({ hasText: '医学百科' }).click()
  await page.locator('.atlas-section-nav').waitFor({ state: 'visible' })
  assert.deepEqual(
    (await page.locator('.atlas-section-nav a').allInnerTexts()).map((label) => label.trim()),
    ['知识目录', '症状学习', '专题讲解'],
  )
  await page.locator('.atlas-section-nav a[href="/atlas/symptoms"]').click()
  await page.waitForURL((url) => url.pathname === '/atlas/symptoms')
  await oneActiveWorkspace('医学百科')
  assert.equal(await page.locator('.atlas-section-nav a[aria-current="page"]').innerText(), '症状学习')
  await page.locator('.atlas-section-nav a[href="/atlas/topics"]').click()
  await page.waitForURL((url) => url.pathname === '/atlas/topics')
  assert.equal(await page.locator('.atlas-section-nav a[aria-current="page"]').innerText(), '专题讲解')
  await page.screenshot({ path: resolve(screenshotDir, 'workspace-atlas-desktop.png'), fullPage: true })

  assert.equal(await page.getByRole('link', { name: '搜索解剖结构' }).count(), 0, 'global structure search entry should be removed')
  await page.goto(`${baseUrl}/atlas?focusSearch=1`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/atlas' && url.searchParams.get('focusSearch') === '1')
  const searchInput = page.getByLabel('搜索本目录中的知识条目')
  assert.equal(await searchInput.evaluate((input) => document.activeElement === input), true, 'search shortcut should focus the catalog input')
  await searchInput.fill('冠状动脉')
  await searchInput.press('Enter')
  await page.waitForURL((url) => url.pathname === '/atlas' && url.searchParams.get('q') === '冠状动脉')
  assert.equal(await searchInput.inputValue(), '冠状动脉')

  await page.locator('.main-nav a').filter({ hasText: '血流演示' }).click()
  await page.waitForURL((url) => url.pathname === '/flow')
  await page.getByRole('button', { name: '冠脉循环' }).click()
  await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('mode') === 'coronary')
  await page.locator('.flow-phase-nav button').filter({ hasText: '冠状动脉供血' }).click()
  await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('phase') === 'coronary-arterial-supply')
  assert.equal(await page.locator('.flow-phase-nav button[aria-current="step"]').count(), 1)
  await page.screenshot({ path: resolve(screenshotDir, 'workspace-flow-desktop.png'), fullPage: true })

  await page.goto(`${baseUrl}/flow?mode=coronary&phase=invalid-phase`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('mode') === 'coronary' && url.searchParams.get('phase') === 'coronary-arterial-supply')
  await page.goto(`${baseUrl}/flow?mode=invalid&phase=invalid-phase`, { waitUntil: 'domcontentloaded' })
  await page.waitForURL((url) => url.pathname === '/flow' && url.searchParams.get('mode') === 'whole' && url.searchParams.has('phase'))
  const normalizedWholePhase = new URL(page.url()).searchParams.get('phase')
  await page.screenshot({ path: resolve(screenshotDir, 'workspace-flow-normalized.png'), fullPage: true })

  const legacyCases = [
    { path: '/symptoms?symptomId=symptom.demo', pathname: '/atlas/symptoms', query: ['symptomId', 'symptom.demo'] },
    { path: '/present?topicId=topic.demo&audience=professional', pathname: '/atlas/topics', query: ['audience', 'professional'] },
    { path: '/mechanism?step=3', pathname: '/flow', query: ['mode', 'whole'] },
    { path: '/mechanism?mode=coronary&phase=coronary-arterial-supply&sceneId=scene.demo', pathname: '/flow', query: ['phase', 'coronary-arterial-supply'] },
    { path: '/explore?mode=reference&demo=coronary_stenosis&sceneId=scene.demo', pathname: '/flow', query: ['mode', 'whole'] },
  ]
  for (const item of legacyCases) {
    await page.goto(`${baseUrl}${item.path}`, { waitUntil: 'domcontentloaded' })
    await page.waitForURL((url) => url.pathname === item.pathname && url.searchParams.get(item.query[0]) === item.query[1])
    if (item.pathname === '/flow') {
      assert.ok(new URL(page.url()).searchParams.has('phase'), `${item.path}: phase should normalize from the manifest`)
    }
  }

  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(`${baseUrl}/atlas/symptoms`, { waitUntil: 'domcontentloaded' })
  await page.locator('.atlas-workspace').waitFor({ state: 'visible' })
  const atlasMobileSize = await assertNoHorizontalOverflow('mobile atlas')
  await page.screenshot({ path: resolve(screenshotDir, 'workspace-atlas-mobile.png'), fullPage: true })
  await page.goto(`${baseUrl}/flow?mode=coronary&phase=coronary-arterial-supply`, { waitUntil: 'domcontentloaded' })
  await page.getByRole('heading', { name: '血流演示', exact: true }).waitFor({ state: 'visible' })
  const flowMobileSize = await assertNoHorizontalOverflow('mobile flow')
  const mobileFlowOrder = await page.evaluate(() => ({
    navigation: Number(getComputedStyle(document.querySelector('.flow-navigation')).order),
    viewer: Number(getComputedStyle(document.querySelector('.flow-viewer')).order),
  }))
  assert.ok(mobileFlowOrder.navigation < mobileFlowOrder.viewer, 'mobile flow selectors should appear before the 3D canvas')
  await page.screenshot({ path: resolve(screenshotDir, 'workspace-flow-mobile.png'), fullPage: true })

  assert.deepEqual(pageErrors, [], 'no uncaught browser errors')
  assert.deepEqual(unexpectedResponses, [], 'no unexpected server errors')
  const result = {
    result: 'PASS',
    fixtureOnly: true,
    checkedAt: new Date().toISOString(),
    baseUrl,
    topLevelNavigation: navLabels.map((label) => label.trim()),
    atlasSections: ['知识目录', '症状学习', '专题讲解'],
    flowState: { mode: 'coronary', phase: 'coronary-arterial-supply', invalidFallbackPhase: normalizedWholePhase },
    legacyRoutes: legacyCases.map((item) => item.path),
    mobileWidths: { atlas: atlasMobileSize, flow: flowMobileSize },
    mobileFlowOrder,
    pageErrors,
    unexpectedResponses,
    screenshots: [
      'workspace-home-desktop.png', 'workspace-atlas-desktop.png', 'workspace-flow-desktop.png',
      'workspace-flow-normalized.png', 'workspace-atlas-mobile.png', 'workspace-flow-mobile.png',
    ],
  }
  await writeFile(resolve(resultsDir, 'workspace-navigation.json'), `${JSON.stringify(result, null, 2)}\n`)
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser.close()
}
