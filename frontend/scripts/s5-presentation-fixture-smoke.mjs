import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { spawnSync } from 'node:child_process'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/release/2026-11-17-be4de5c')
const screenshotDir = resolve(evidenceDir, 'screenshots')
const printDir = resolve(evidenceDir, 'print')
const resultsDir = resolve(evidenceDir, 'test-results')
const screenshotPath = resolve(screenshotDir, 'presentation-fixture.png')
const pdfPath = process.env.CARDIOATLAS_PDF_PATH || resolve(printDir, 'presentation-fixture-a4.pdf')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
await Promise.all([
  mkdir(screenshotDir, { recursive: true }),
  mkdir(printDir, { recursive: true }),
  mkdir(resultsDir, { recursive: true }),
])

const meta = { request_id: 'fixture', schema_version: '1.3.0' }
const envelope = (data) => ({ data, meta })
const source = {
  id: 'source.fixture',
  title: 'Fixture source (not a real reference)',
  url: 'https://example.test/fixture-source',
  licenseNote: 'Test fixture only; no external material included.',
  checkedAt: '2026-11-17',
}
const responseForTopic = (audience) => envelope({
  id: 'topic.fixture',
  revision: 'fixture-1',
  title: 'QA fixture: 固定讲义打印检查',
  audience,
  steps: [{
    id: 'step.fixture',
    factIds: ['statement.fixture'],
    text: audience === 'patient' ? '通用版夹具段落，用于版式检查。' : '专业版夹具段落，用于版式检查。',
    sourceIds: [source.id],
    visualAction: { type: 'none', targetId: 'mechanism.fixture' },
  }],
  teachBackQuestions: ['Fixture question: does this content print?'],
  sourceIds: [source.id],
  disclaimer: 'QA fixture only. Not reviewed medical content and not for teaching use.',
})
const responseForHandout = (audience) => envelope({
  title: 'QA fixture: 固定讲义打印检查',
  summary: '测试数据，不包含医学内容。',
  sections: [
    { heading: '版式段落 A', body: '仅用于自动化分页测试，不包含医学信息。'.repeat(4) },
    { heading: '版式段落 B', body: `当前讲解版本：${audience}。${'用于检查换行、段落留白与页面边界。'.repeat(8)}` },
    { heading: '版式段落 C', body: 'Fixture only. No medical content.'.repeat(5) },
  ],
  sources: [source],
  revision: 'fixture-1',
  disclaimer: 'QA fixture only. Not reviewed medical content and not for teaching use.',
})

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}),
})
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' })
const errors = []
const externalRequests = []
const detailAudiences = []
page.on('pageerror', (error) => errors.push(error.message))
page.on('console', (message) => {
  if (message.type() === 'error') errors.push(message.text())
})
page.on('request', (request) => {
  if (new URL(request.url()).origin !== new URL(baseUrl).origin) externalRequests.push(request.url())
})
await page.route('**/api/v1/**', async (route) => {
  const url = new URL(route.request().url())
  if (url.pathname === '/api/v1/health') {
    return route.fulfill({ status: 200, contentType: 'application/json',
      body: JSON.stringify(envelope({ status: 'degraded', services: { content: 'awaiting_review' }, versions: {} })) })
  }
  if (url.pathname === '/api/v1/present/topics' && route.request().method() === 'GET') {
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(envelope({ items: [{ id: 'topic.fixture', title: 'QA fixture: 固定讲义打印检查', revision: 'fixture-1', purpose: 'layout only' }] })),
    })
  }
  if (url.pathname === '/api/v1/present/topics/topic.fixture' && route.request().method() === 'GET') {
    const audience = url.searchParams.get('audience') === 'professional' ? 'professional' : 'patient'
    detailAudiences.push(audience)
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(responseForTopic(audience)) })
  }
  if (url.pathname === '/api/v1/present/topics/topic.fixture/handout' && route.request().method() === 'GET') {
    const audience = url.searchParams.get('audience') === 'professional' ? 'professional' : 'patient'
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(responseForHandout(audience)) })
  }
  if (url.pathname === '/api/v1/catalog/sources/source.fixture' && route.request().method() === 'GET') {
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(envelope(source)) })
  }
  return route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ error: { code: 'NOT_FOUND', message: 'fixture route not found' }, meta }) })
})

try {
  await page.goto(`${baseUrl}/atlas/topics?topicId=topic.fixture&audience=patient`, { waitUntil: 'domcontentloaded' })
  await page.getByRole('heading', { name: 'QA fixture: 固定讲义打印检查' }).waitFor()
  await page.getByText('通用版夹具段落，用于版式检查。').waitFor()
  await page.locator('.source-list summary').click()
  await page.getByRole('link', { name: source.title, exact: true }).waitFor()
  assert.match(await page.locator('.source-card').innerText(), /Test fixture only/)
  await page.screenshot({ path: screenshotPath, fullPage: true })

  await page.getByLabel('讲解版本').selectOption('professional')
  await page.waitForURL((url) => url.pathname === '/atlas/topics' && url.searchParams.get('audience') === 'professional')
  await page.getByText('专业版夹具段落，用于版式检查。').waitFor()
  await page.reload({ waitUntil: 'domcontentloaded' })
  await page.getByText('专业版夹具段落，用于版式检查。').waitFor()
  assert.ok(detailAudiences.includes('patient') && detailAudiences.includes('professional'))

  await page.emulateMedia({ media: 'print' })
  assert.equal(await page.locator('.print-handout').evaluate((element) => getComputedStyle(element).display), 'block')
  await page.pdf({ path: pdfPath, format: 'A4', preferCSSPageSize: true, printBackground: true })
  const info = spawnSync('pdfinfo', [pdfPath], { encoding: 'utf8' })
  assert.equal(info.status, 0, `pdfinfo failed: ${info.stderr}`)
  assert.match(info.stdout, /Pages:\s*[1-9]\d*/)
  assert.match(info.stdout, /Page size:.*A4/i)
  assert.deepEqual(errors, [])
  assert.deepEqual(externalRequests, [])

  const result = {
    result: 'PASS',
    fixtureOnly: true,
    checkedAt: new Date().toISOString(),
    deepLink: '/atlas/topics?topicId=topic.fixture&audience=patient',
    audienceRouteValues: detailAudiences,
    sourceCard: 'fixture title, URL, license note, and check date rendered',
    print: { format: 'A4', pdfInfo: info.stdout.trim(), path: pdfPath },
    errors,
    externalRequests: externalRequests.length,
    screenshot: screenshotPath,
  }
  await writeFile(resolve(resultsDir, 'presentation-print-fixture.json'), `${JSON.stringify(result, null, 2)}\n`)
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser.close()
}
