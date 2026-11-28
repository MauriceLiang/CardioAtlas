import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright'

const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
const evidenceDir = resolve(process.env.CARDIOATLAS_COURSE_EVIDENCE_DIR || '../docs/evidence/course-demo')
await mkdir(evidenceDir, { recursive: true })
const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROME_BIN || chromium.executablePath(),
  args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const errors = []
page.on('pageerror', (error) => errors.push(error.message))
const passed = []

async function visit(route) {
  const response = await page.goto(baseUrl + route, { waitUntil: 'domcontentloaded' })
  assert.equal(response?.status(), 200, route)
  await page.locator('main h1').first().waitFor({ state: 'visible', timeout: 20000 })
  await page.locator('.course-demo-notice').waitFor({ state: 'visible', timeout: 20000 })
  passed.push(route.split('?')[0])
}

try {
  const health = await page.request.get(baseUrl + '/api/v1/health')
  assert.equal(health.status(), 200)
  const status = await health.json()
  assert.equal(status.data.services.content, 'course_demo', 'must only run against an explicit local course preview')

  await visit('/')
  await page.waitForFunction(() => document.querySelector('.home-showcase [data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready', null, { timeout: 45000 })
  await page.screenshot({ path: resolve(evidenceDir, 'home.png') })

  await visit('/atlas')
  await page.locator('.entity-row').first().waitFor({ state: 'visible', timeout: 20000 })
  await page.locator('.entity-row').first().click()
  await page.locator('.entity-detail-panel h2').waitFor({ state: 'visible' })

  await visit('/atlas/symptoms')
  await page.locator('.symptom-list .topic-choice').first().waitFor({ state: 'visible', timeout: 15000 })
  await page.locator('.symptom-list .topic-choice').first().click()
  await page.locator('.association-item').first().waitFor({ state: 'visible', timeout: 15000 })
  await page.screenshot({ path: resolve(evidenceDir, 'symptoms.png') })

  await visit('/graph?entityId=condition.coronary_heart_disease')
  await page.locator('.graph-accessible-index button').first().waitFor({ state: 'visible', timeout: 20000 })
  await page.screenshot({ path: resolve(evidenceDir, 'graph.png') })

  await visit('/flow?mode=whole&phase=systemic-venous-return')
  await page.locator('.heart-flow-demo').waitFor({ state: 'visible', timeout: 15000 })
  await page.locator('.heart-canvas-host[data-state="ready"]').waitFor({ timeout: 30000 })
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-model-mode'), 'reference')
  assert.equal(await page.locator('.heart-canvas-host').getAttribute('data-flow-path-points'), '560')
  const venousReturnText = await page.locator('.flow-route-card').innerText()
  assert.match(venousReturnText, /下腔静脉[\s\S]*右心房/)
  assert.doesNotMatch(venousReturnText, /右心室|肺动脉干/, 'systemic venous return must not jump ahead to pulmonary outflow')
  await page.getByRole('button', { name: /右心流出/ }).click()
  await page.waitForFunction(() => location.search.includes('phase=right-heart-pulmonary-outflow'))
  assert.match(await page.locator('.flow-route-card').innerText(), /右心室[\s\S]*肺动脉干/)
  await page.getByRole('button', { name: '暂停动画' }).click()
  await page.getByRole('button', { name: '从入口重播' }).click()
  assert.match(await page.locator('.flow-demo-current').innerText(), /0\.0 \/ 5\.0 秒/)

  await visit('/assistant')
  await page.locator('#assistant-question').fill('冠状动脉为心肌供血吗')
  await page.locator('.assistant-panel button[type="submit"]').click()
  await page.locator('[data-testid="assistant-result"]').waitFor({ state: 'visible', timeout: 15000 })
  await page.locator('.assistant-evidence-list li').first().waitFor({ state: 'visible', timeout: 15000 })

  await visit('/atlas/topics?topicId=topic.coronary_stenosis&audience=patient')
  await page.locator('.topic-step').waitFor({ state: 'visible', timeout: 15000 })
  await page.locator('.topic-handout-actions button').waitFor({ state: 'visible' })
  await page.getByLabel('讲解版本').selectOption('professional')
  await page.locator('.topic-step').waitFor({ state: 'visible', timeout: 15000 })
  await page.locator('.topic-handout-actions button').waitFor({ state: 'visible' })

  // Render all three actual candidate teaching topics in both educational voices.
  // A successful PDF is not clinical approval or a full manual pagination audit.
  const topicResponse = await page.request.get(baseUrl + '/api/v1/present/topics')
  assert.equal(topicResponse.status(), 200)
  const availableTopics = (await topicResponse.json()).data.items
  assert.equal(availableTopics.length, 3)
  const printedTopics = []
  for (const topic of availableTopics) {
    for (const audience of ['patient', 'professional']) {
      await visit('/atlas/topics?topicId=' + encodeURIComponent(topic.id) + '&audience=' + audience)
      await page.locator('.topic-step').waitFor({ state: 'visible', timeout: 15000 })
      await page.locator('.topic-handout-actions button').waitFor({ state: 'visible', timeout: 15000 })
      await page.emulateMedia({ media: 'print' })
      const filename = topic.id.replace(/[^a-z0-9_.-]/g, '_') + '-' + audience + '.pdf'
      const pdf = await page.pdf({
        path: resolve(evidenceDir, filename), format: 'A4',
        preferCSSPageSize: true, printBackground: true,
      })
      assert.ok(pdf.byteLength > 1000, 'PDF generation failed for ' + filename)
      printedTopics.push({ topicId: topic.id, audience, bytes: pdf.byteLength, filename })
      await page.emulateMedia({ media: 'screen' })
    }
  }

  await visit('/explore?mode=reference&entityId=anatomy.left_coronary_artery')
  await page.waitForFunction(
    () => document.querySelector('[data-model-mode="reference"][data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready',
    null, { timeout: 45000 },
  )
  await page.locator('.structure-list').waitFor({ state: 'visible' })
  await page.screenshot({ path: resolve(evidenceDir, 'explore.png') })

  assert.deepEqual(errors, [], 'browser runtime errors')
  const output = { result: 'PASS', routes: [...new Set(passed)], pageErrors: errors, testedContentMode: status.data.services.content, printedTopics, time: new Date().toISOString() }
  await writeFile(resolve(evidenceDir, 'course-demo-browser-results.json'), JSON.stringify(output, null, 2) + '\n')
  console.log(JSON.stringify(output, null, 2))
} finally {
  await browser.close()
}
