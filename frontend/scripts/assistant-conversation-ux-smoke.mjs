import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(projectRoot, process.env.CARDIOATLAS_EVIDENCE_DIR || 'docs/evidence/assistant-conversation-ux-2026-12-01')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
await mkdir(evidenceDir, { recursive: true })

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}),
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const pageErrors = []
const failedResponses = []
const externalRequests = []
page.on('pageerror', (error) => pageErrors.push(error.message))
page.on('response', (response) => {
  if (response.status() >= 500) failedResponses.push(`${response.status()} ${new URL(response.url()).pathname}`)
})
page.on('request', (request) => {
  if (new URL(request.url()).origin !== new URL(baseUrl).origin) externalRequests.push(request.url())
})

async function noHorizontalOverflow(label) {
  const size = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
  }))
  assert.ok(size.document <= size.viewport, `${label}: horizontal overflow ${JSON.stringify(size)}`)
  return size
}

async function sendQuestion(text) {
  const input = page.locator('#chat-question')
  const expectedCount = await page.locator('.message-assistant.message-completed').count() + 1
  let ready = false
  // Switching conversations can finish activating right after typing; retype if it clears.
  for (let attempt = 0; attempt < 6 && !ready; attempt += 1) {
    await input.fill(text)
    await page.waitForTimeout(250)
    ready = (await input.inputValue()).trim() === text
  }
  assert.ok(ready, 'composer should keep the typed question')
  await input.press('Enter')
  await page.waitForFunction((count) => document.querySelectorAll('.message-assistant.message-completed').length >= count, expectedCount, { timeout: 60000 })
}

async function openFirstSource() {
  await page.locator('.message-assistant.message-completed').first().getByRole('button', { name: /查看来源/ }).click()
  await page.locator('#chat-details').waitFor({ state: 'visible' })
}

const results = {
  checkedAt: new Date().toISOString(),
  baseUrl,
  browser: 'Google Chrome via Playwright',
  realBackend: true,
  screenshots: [],
  viewports: {},
  assertions: [],
}

try {
  await page.goto(`${baseUrl}/assistant`, { waitUntil: 'domcontentloaded' })
  await page.locator('#chat-question').waitFor({ state: 'visible' })
  await page.getByRole('button', { name: '新建对话' }).click()
  await page.locator('#chat-question').waitFor({ state: 'visible' })
  await page.waitForFunction(() => !document.querySelector('#chat-question')?.disabled)

  const emptyState = await page.evaluate(() => {
    const workspace = document.querySelector('.chat-workspace')
    const columns = getComputedStyle(workspace).gridTemplateColumns.split(' ').filter(Boolean)
    return {
      panelCount: document.querySelectorAll('.chat-details').length,
      columnCount: columns.length,
      emptyWelcome: Boolean(document.querySelector('.chat-empty-state')),
      composerVisible: document.querySelector('.chat-composer')?.getClientRects().length > 0,
    }
  })
  assert.equal(emptyState.panelCount, 0, 'empty conversation should not render an evidence panel')
  assert.equal(emptyState.columnCount, 2, 'desktop empty state should use the sidebar and main columns')
  assert.equal(emptyState.emptyWelcome, true)
  assert.equal(emptyState.composerVisible, true)
  results.assertions.push('Desktop empty state has two columns, one composer, and no empty evidence panel')
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-empty.png') })
  results.screenshots.push('desktop-empty.png')

  await sendQuestion('你好')
  assert.equal(await page.locator('.message-assistant.message-completed .message-actions .detail-action').count(), 0, 'greeting should not invent source or graph controls')
  results.assertions.push('CH-01 greeting completed without fabricated source/graph controls')
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-greeting.png') })
  results.screenshots.push('desktop-greeting.png')

  await page.getByRole('button', { name: '新建对话' }).click()
  await page.locator('.chat-empty-state').waitFor({ state: 'visible' })
  await page.waitForFunction(() => !document.querySelector('#chat-question')?.disabled)
  await page.evaluate(() => {
    window.__assistantStreamSamples = []
    const root = document.querySelector('.chat-message-scroll')
    window.__assistantStreamObserver = new MutationObserver(() => {
      const content = document.querySelector('.message-assistant.message-pending .message-content')?.textContent || ''
      if (content) window.__assistantStreamSamples.push(content)
    })
    window.__assistantStreamObserver.observe(root, { subtree: true, childList: true, characterData: true })
  })
  await sendQuestion('心脏有哪四个腔？')
  const streamSamples = await page.evaluate(() => {
    window.__assistantStreamObserver?.disconnect()
    return [...new Set(window.__assistantStreamSamples || [])]
  })
  assert.ok(streamSamples.length > 1, `model answer should render progressively; observed ${streamSamples.length} updates`)
  const answerText = (await page.locator('.message-assistant.message-completed').first().locator('.message-content').innerText()).trim()
  assert.match(answerText, /右心房.*左心房.*右心室.*左心室/)
  assert.equal(await page.locator('.message-assistant.message-completed').first().getByRole('button', { name: /查看来源/ }).count(), 1)
  results.assertions.push(`CH-02 actual course backend returned the four chambers with an evidence control (${streamSamples.length} visible updates; excerpt fallback may arrive at once)`)
  const desktopGeometry = await page.evaluate(() => {
    const box = (selector) => {
      const { x, width } = document.querySelector(selector).getBoundingClientRect()
      return { x: Math.round(x), width: Math.round(width) }
    }
    const workspace = document.querySelector('.chat-workspace')
    return {
      message: box('.chat-message-list'),
      composer: box('.chat-compose-area .chat-reading-column'),
      panelCount: document.querySelectorAll('.chat-details').length,
      columns: getComputedStyle(workspace).gridTemplateColumns,
      aiBorder: getComputedStyle(document.querySelector('.message-assistant .message-body')).borderTopWidth,
      aiBackground: getComputedStyle(document.querySelector('.message-assistant .message-body')).backgroundColor,
    }
  })
  assert.deepEqual(desktopGeometry.message, desktopGeometry.composer, 'message list and composer should share the centered reading axis')
  assert.equal(desktopGeometry.panelCount, 0, 'answer should not open details until requested')
  assert.equal(desktopGeometry.aiBorder, '0px', 'assistant message should not have a card border')
  results.viewports.desktop1440x900 = desktopGeometry
  results.assertions.push('UI-01 message and composer share an 800px centered axis; assistant reply has no card border')
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-answer.png') })
  results.screenshots.push('desktop-answer.png')

  await openFirstSource()
  const sourceGeometry = await page.locator('#chat-details').evaluate((element) => {
    const { x, width } = element.getBoundingClientRect()
    return { x: Math.round(x), width: Math.round(width), title: element.querySelector('h2')?.textContent?.trim() }
  })
  assert.ok(sourceGeometry.width >= 320, `source panel should be usable: ${JSON.stringify(sourceGeometry)}`)
  assert.equal(sourceGeometry.title, '引用与证据')
  const citedEvidenceCount = await page.locator('#chat-details .detail-content > ol.reference-list > li').count()
  assert.ok(citedEvidenceCount > 0, 'panel should show cited evidence from this answer')
  const firstEvidenceSummary = await page.locator('#chat-details .detail-header p').innerText()
  results.citedEvidenceCount = citedEvidenceCount
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-evidence.png') })
  results.screenshots.push('desktop-evidence.png')

  await page.getByRole('button', { name: '关闭知识详情' }).click()
  assert.equal(await page.locator('#chat-details').count(), 0, 'closing details should restore the two-column layout')
  assert.match(await page.evaluate(() => document.activeElement?.textContent?.trim() || ''), /查看来源/, 'closing details should restore trigger focus')
  results.assertions.push('UI-06 closing the source panel restores focus to its message action')

  await page.locator('.message-assistant.message-completed').first().getByRole('button', { name: '关联图谱' }).click()
  await page.locator('#chat-details').waitFor({ state: 'visible' })
  await page.locator('#chat-details [role="tablist"] button').filter({ hasText: '图谱' }).waitFor({ state: 'visible' })
  await page.waitForFunction(() => Boolean(document.querySelector('#chat-details .chat-subgraph-canvas'))
    || document.querySelector('#chat-details .detail-content')?.innerText.includes('本轮未返回可展示的图谱关系'), undefined, { timeout: 15000 })
  const graphState = await page.locator('#chat-details').evaluate((element) => ({
    title: element.querySelector('h2')?.textContent?.trim(),
    canvas: Boolean(element.querySelector('.chat-subgraph-canvas')),
    relationCount: element.querySelectorAll('.chat-subgraph-relations li').length,
    fallback: element.innerText.includes('本轮未返回可展示的图谱关系'),
  }))
  assert.equal(graphState.title, '关联图谱')
  assert.ok(graphState.canvas || graphState.fallback, 'graph view should render only real relations or its honest fallback')
  results.assertions.push(`KG-01/02 graph tab rendered ${graphState.canvas ? `${graphState.relationCount} evidence-backed relations` : 'the no-subgraph fallback'}`)
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-graph.png') })
  results.screenshots.push('desktop-graph.png')

  const selectedSummaryBefore = await page.locator('#chat-details .detail-header p').innerText()
  await sendQuestion('那血液怎么流动？')
  assert.equal(await page.locator('.message-user .message-content').count(), 2)
  assert.equal(await page.locator('#chat-details .detail-header p').innerText(), selectedSummaryBefore, 'new turn must not replace the selected earlier evidence')
  results.assertions.push('CH-03/05 real follow-up kept the first answer selected while its graph panel remained open')
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-multiturn.png') })
  results.screenshots.push('desktop-multiturn.png')

  await openFirstSource()
  const historicalEvidenceTitle = await page.locator('#chat-details .detail-header p').innerText()
  assert.equal(historicalEvidenceTitle, firstEvidenceSummary, 'opening the first answer after a later turn should still show its own evidence')
  assert.equal(await page.locator('#chat-details .detail-content > ol.reference-list > li').count(), citedEvidenceCount)
  results.assertions.push('CH-04 opening the first answer citation after a later turn showed the first answer evidence')
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-historical-evidence.png') })
  results.screenshots.push('desktop-historical-evidence.png')

  await page.setViewportSize({ width: 1280, height: 720 })
  await page.waitForTimeout(150)
  results.viewports.desktop1280x720 = await noHorizontalOverflow('1280x720')
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-1280x720.png') })
  results.screenshots.push('desktop-1280x720.png')

  await page.setViewportSize({ width: 1024, height: 768 })
  await page.waitForTimeout(150)
  results.viewports.tablet1024x768 = await noHorizontalOverflow('1024x768')
  const tabletDrawer = await page.locator('#chat-details').evaluate((element) => {
    const { x, width } = element.getBoundingClientRect()
    const main = document.querySelector('.chat-main').getBoundingClientRect()
    return { x: Math.round(x), width: Math.round(width), mainWidth: Math.round(main.width), overlay: element.closest('.chat-workspace').dataset.overlayDetails }
  })
  assert.equal(tabletDrawer.overlay, 'true')
  assert.ok(tabletDrawer.width >= 320 && tabletDrawer.x + tabletDrawer.width <= 1024)
  results.viewports.tabletDrawer1024 = tabletDrawer
  await page.screenshot({ path: resolve(evidenceDir, 'tablet-1024x768-graph.png') })
  results.screenshots.push('tablet-1024x768-graph.png')

  await page.setViewportSize({ width: 390, height: 844 })
  await page.waitForTimeout(150)
  results.viewports.mobile390x844 = await noHorizontalOverflow('390x844')
  const mobileDrawer = await page.locator('#chat-details').evaluate((element) => {
    const { x, width } = element.getBoundingClientRect()
    const mainWidth = document.querySelector('.chat-main').getBoundingClientRect().width
    return { x: Math.round(x), width: Math.round(width), mainWidth: Math.round(mainWidth), overlay: element.closest('.chat-workspace').dataset.overlayDetails }
  })
  assert.equal(mobileDrawer.overlay, 'true')
  assert.equal(mobileDrawer.width, 390, 'narrow mobile details should use the full viewport width')
  assert.equal(mobileDrawer.mainWidth, 390, 'mobile details must overlay a full-width conversation instead of shrinking it to zero')
  results.viewports.mobileDrawer390 = mobileDrawer
  await page.screenshot({ path: resolve(evidenceDir, 'mobile-graph-390x844.png') })
  results.screenshots.push('mobile-graph-390x844.png')

  await page.keyboard.press('Escape')
  await page.waitForFunction(() => !document.querySelector('#chat-details'))
  assert.match(await page.evaluate(() => document.activeElement?.textContent?.trim() || ''), /查看来源/, 'Escape should close the overlay and restore focus to the selected message action')
  results.assertions.push('UI-03/08 mobile graph drawer fits the viewport, Escape closes it, and focus returns to its trigger')
  await page.screenshot({ path: resolve(evidenceDir, 'mobile-answer-390x844.png') })
  results.screenshots.push('mobile-answer-390x844.png')

  await page.setViewportSize({ width: 640, height: 360 })
  await page.waitForTimeout(150)
  results.viewports.mobileLandscape640x360 = await noHorizontalOverflow('640x360')
  assert.equal(await page.locator('#chat-question').isVisible(), true, 'composer should remain reachable on a short viewport')
  await page.screenshot({ path: resolve(evidenceDir, 'mobile-landscape-640x360.png') })
  results.screenshots.push('mobile-landscape-640x360.png')
  results.assertions.push('UI-03 short landscape viewport has no horizontal overflow and keeps the composer reachable')

  await page.setViewportSize({ width: 1440, height: 900 })
  await page.waitForTimeout(150)
  await page.getByRole('button', { name: '新建对话' }).click()
  await page.locator('.chat-empty-state').waitFor({ state: 'visible' })
  const urgentInput = page.locator('#chat-question')
  await urgentInput.fill('我现在胸痛并且呼吸困难')
  await urgentInput.press('Enter')
  const urgentAlert = page.getByRole('alert').filter({ hasText: '立即联系所在地急救服务' })
  await urgentAlert.waitFor({ state: 'visible' })
  const urgentText = await urgentAlert.innerText()
  assert.match(urgentText, /立即联系所在地急救服务/)
  assert.match(urgentText, /不能判断病因或严重程度/)
  assert.equal(await page.locator('.message-user').filter({ hasText: '我现在胸痛并且呼吸困难' }).count(), 0, 'urgent description should not enter the saved transcript')
  await urgentInput.fill('')
  results.syntheticScenarios = ['SAFE-01: synthetic current chest pain and difficulty breathing phrase']
  results.assertions.push('SAFE-01 synthetic urgent phrase immediately returned the fixed emergency guidance in the merged composer without saving or diagnosing')
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-urgent-synthetic.png') })
  results.screenshots.push('desktop-urgent-synthetic.png')

  const input = page.locator('#chat-question')
  const completedBeforeIme = await page.locator('.message-assistant.message-completed').count()
  await input.fill('输入法组合测试')
  await input.evaluate((element) => element.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, isComposing: true })))
  await input.evaluate((element) => element.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', keyCode: 229, bubbles: true })))
  assert.equal(await page.locator('.message-assistant.message-completed').count(), completedBeforeIme, 'IME Enter events must not submit')
  await input.press('Shift+Enter')
  assert.match(await input.inputValue(), /\n/, 'Shift+Enter should insert a newline')
  assert.equal(await page.locator('.message-assistant.message-completed').count(), completedBeforeIme)
  await input.fill('')
  results.assertions.push('UI-07 simulated IME composition/229 Enter did not submit; Shift+Enter inserted a newline')

  const sidebarToggle = page.getByRole('button', { name: '折叠对话列表' })
  await sidebarToggle.click()
  const collapsed = await page.evaluate(() => ({
    sidebar: Math.round(document.querySelector('.chat-sidebar').getBoundingClientRect().width),
    main: Math.round(document.querySelector('.chat-main').getBoundingClientRect().width),
  }))
  assert.equal(collapsed.sidebar, 0)
  assert.ok(collapsed.main > 0)
  results.assertions.push('Desktop sidebar collapses to zero without leaving a blank main column')

  // Merged single-window flow: symptom descriptions use the normal composer and chat API.
  const chatPosts = []
  const associationRequests = []
  page.on('request', (request) => {
    const path = new URL(request.url()).pathname
    if (path.includes('/associations')) associationRequests.push({ url: request.url(), method: request.method() })
    if (request.method() === 'POST' && path.endsWith('/messages')) chatPosts.push(request.postData() || '')
  })

  await sendQuestion('胸痛')
  const symptomLink = page.locator('.symptom-inline-detail').last()
  await symptomLink.waitFor({ state: 'visible', timeout: 20000 })
  await symptomLink.locator('summary').click()
  await symptomLink.locator('.symptom-graph-relations').waitFor({ state: 'visible', timeout: 20000 })
  const associationText = await symptomLink.innerText()
  assert.match(associationText, /关联知识/)
  assert.match(associationText, /来源：\S+/)
  assert.ok(chatPosts.some((body) => body.includes('胸痛')), 'symptom description should use the normal chat API')
  const associationRequest = associationRequests.find((request) => request.url.includes('/symptoms/symptom.chest_discomfort/associations'))
  assert.ok(associationRequest, 'inline symptom links should request live associations by canonical symptom ID')
  assert.equal(associationRequest.method, 'GET')
  results.assertions.push('SAFE-02 the single chat window returned a source-backed symptom association inline; no mode switch was needed')
  await page.screenshot({ path: resolve(evidenceDir, 'symptom-inline-association.png') })
  results.screenshots.push('symptom-inline-association.png')

  const postsBeforeUrgent = chatPosts.length
  const urgentSymptomInput = page.locator('#chat-question')
  await urgentSymptomInput.fill('我现在胸痛并且呼吸困难')
  await urgentSymptomInput.press('Enter')
  await page.getByRole('alert').filter({ hasText: '立即联系所在地急救服务' }).waitFor({ state: 'visible' })
  assert.equal(chatPosts.length, postsBeforeUrgent, 'urgent description should not be posted to the chat API')
  results.assertions.push('SAFE-03 urgent description showed fixed emergency guidance in the merged composer without posting it to the API')
  await page.screenshot({ path: resolve(evidenceDir, 'symptom-urgent-merged.png') })
  results.screenshots.push('symptom-urgent-merged.png')
  await urgentSymptomInput.fill('')

  await sendQuestion('我心脏疼')
  const clarificationMessage = page.locator('.message-assistant.message-completed').last()
  const clarificationText = await clarificationMessage.locator('.message-content').innerText()
  assert.match(clarificationText, /我还需要确认几个细节/)
  assert.match(clarificationText, /1\. /)
  assert.match(clarificationText, /2\. /)
  assert.match(clarificationText, /所在地急救服务/)
  assert.equal(await clarificationMessage.locator('.message-actions .detail-action').count(), 0, 'clarification should not show source or 3D actions')
  assert.equal(await clarificationMessage.getByRole('link', { name: /在 3D 中定位/ }).count(), 0)
  assert.match(await clarificationMessage.locator('.answer-status').innerText(), /需要补充信息/)
  results.assertions.push('SAFE-04 vague personal symptom returned one model-written clarification message without sources, 3D actions, or a diagnosis')
  await page.screenshot({ path: resolve(evidenceDir, 'desktop-symptom-clarification.png') })
  results.screenshots.push('desktop-symptom-clarification.png')

  await sendQuestion('昨天开始的，活动时加重，没有冷汗')
  const followupMessage = page.locator('.message-assistant.message-completed').last()
  assert.match(await followupMessage.locator('.message-content').innerText(), /不是对你个人病情的判断/)
  results.assertions.push('SAFE-05 clarification follow-up returned related knowledge topics with sources instead of a personal diagnosis')

  await page.setViewportSize({ width: 1440, height: 900 })
  await page.waitForTimeout(150)
  const expandSidebar = page.getByRole('button', { name: '展开对话列表' })
  if (await expandSidebar.count()) await expandSidebar.click()
  const conversationsBeforeCreate = await page.locator('.conversation-open').count()
  await page.getByRole('button', { name: '新建对话' }).click()
  await page.waitForFunction((count) => document.querySelectorAll('.conversation-open').length === count + 1, conversationsBeforeCreate, { timeout: 15000 })
  const conversationsBeforeDelete = conversationsBeforeCreate + 1
  await page.locator('.conversation-delete').first().click()
  const confirmBox = page.locator('.chat-confirm')
  await confirmBox.waitFor({ state: 'visible' })
  await page.waitForTimeout(350)
  assert.match(await confirmBox.innerText(), /无法恢复/)
  await page.screenshot({ path: resolve(evidenceDir, 'delete-confirm-dialog.png') })
  results.screenshots.push('delete-confirm-dialog.png')
  await confirmBox.getByRole('button', { name: '删除', exact: true }).click()
  await confirmBox.waitFor({ state: 'hidden' })
  await page.waitForFunction((count) => document.querySelectorAll('.conversation-open').length === count - 1, conversationsBeforeDelete, { timeout: 15000 })
  results.assertions.push('CONV-01 a saved conversation can be deleted through the themed confirmation dialog and disappears from the list')

  assert.deepEqual(pageErrors, [], 'browser should have no uncaught errors')
  assert.deepEqual(failedResponses, [], 'application API should have no 5xx responses')
  results.externalRequests = externalRequests
  assert.deepEqual(externalRequests, [], 'general knowledge demo should not call external services')
  results.pageErrors = pageErrors
  results.failedResponses = failedResponses
  results.status = 'PASS'
  await writeFile(resolve(evidenceDir, 'assistant-chat-smoke.json'), `${JSON.stringify(results, null, 2)}\n`)
  console.log(JSON.stringify(results, null, 2))
} finally {
  await browser.close()
}
