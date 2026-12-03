import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const repoRoot = resolve(scriptDir, '../..')
const evidenceDir = resolve(repoRoot, process.env.CARDIOATLAS_HOME_FLIGHT_EVIDENCE || 'docs/evidence/home-immersive-2026-12-03')
const screenshotDir = resolve(evidenceDir, 'screenshots')
const baseUrl = process.env.CARDIOATLAS_BASE_URL || 'http://127.0.0.1:5174'
await mkdir(screenshotDir, { recursive: true })

const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
})
const result = {
  result: 'FAIL',
  baseUrl,
  viewport: { width: 1440, height: 900 },
  checks: {},
  samples: [],
  consoleErrors: [],
  startedAt: new Date().toISOString(),
}
let failure = null

async function openPage({ width = 1440, height = 900, reducedMotion = 'no-preference' } = {}) {
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()) })
  await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
  await page.waitForFunction(
    () => document.querySelector('.home-showcase [data-testid="asset-loading"]')?.getAttribute('data-state') === 'ready',
    null,
    { timeout: 45000 },
  )
  await page.waitForTimeout(500)
  return { context, page, errors }
}

try {
  {
    const { context, page, errors } = await openPage()
    await page.screenshot({ path: resolve(screenshotDir, 'home.png') })

    const home = await page.evaluate(() => {
      const card = document.querySelector('.home-showcase')
      const stage = document.querySelector('.home-heart-stage')
      const canvas = stage?.querySelector('canvas')
      const style = getComputedStyle(card)
      const stageRect = stage.getBoundingClientRect()
      const canvasRect = canvas.getBoundingClientRect()
      return {
        heading: document.querySelector('h1')?.innerText,
        hint: document.querySelector('.home-model-hint')?.innerText,
        creditCount: document.querySelectorAll('.home-model-credit').length,
        disclaimer: document.querySelector('.home-model-disclaimer')?.innerText,
        card: { border: style.borderTopWidth, radius: style.borderTopLeftRadius, background: style.backgroundColor, shadow: style.boxShadow },
        stage: { x: stageRect.x, y: stageRect.y, width: stageRect.width, height: stageRect.height },
        canvas: { x: canvasRect.x, y: canvasRect.y, width: canvasRect.width, height: canvasRect.height },
        stageBackground: getComputedStyle(stage).backgroundColor,
        hostBackground: getComputedStyle(stage.querySelector('.heart-canvas-host')).backgroundColor,
        headingBar: Boolean(document.querySelector('.home-showcase-heading')),
      }
    })
    assert.match(home.heading, /探索心脏[\s\S]*认识冠心病/)
    assert.match(home.hint, /拖动旋转/)
    assert.equal(home.creditCount, 0)
    assert.match(home.disclaimer, /医学教育用途/)
    assert.deepEqual(home.card, { border: '0px', radius: '0px', background: 'rgba(0, 0, 0, 0)', shadow: 'none' })
    assert.equal(home.stageBackground, 'rgba(0, 0, 0, 0)')
    assert.equal(home.hostBackground, 'rgba(0, 0, 0, 0)')
    assert.equal(home.headingBar, false)
    assert.ok(Math.abs(home.stage.x - home.canvas.x) <= 1)
    assert.ok(Math.abs(home.stage.y - home.canvas.y) <= 1)
    assert.ok(Math.abs(home.stage.width - home.canvas.width) <= 1)
    assert.ok(Math.abs(home.stage.height - home.canvas.height) <= 1)
    result.checks.home = home

    const beforeDrag = await page.evaluate(() => window.__cardioAtlasDebugInstances?.showcase?.stats()?.cameraPosition)
    const box = await page.locator('.home-heart-stage canvas').boundingBox()
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    await page.mouse.down()
    await page.mouse.move(box.x + box.width / 2 + 60, box.y + box.height / 2 + 24, { steps: 6 })
    await page.mouse.up()
    await page.waitForTimeout(250)
    const afterDrag = await page.evaluate(() => window.__cardioAtlasDebugInstances?.showcase?.stats()?.cameraPosition)
    assert.notDeepEqual(afterDrag, beforeDrag)
    result.checks.drag = { before: beforeDrag, after: afterDrag }

    const source = await page.locator('.home-heart-stage').boundingBox()
    await page.getByRole('link', { name: /开始探索/ }).click()
    await page.locator('.explore-flight').waitFor({ state: 'attached', timeout: 5000 })
    const atClick = await page.evaluate(() => {
      const frame = document.querySelector('.explore-flight')
      const frameRect = frame?.getBoundingClientRect()
      return {
        route: location.pathname,
        frame: frameRect && { x: frameRect.x, y: frameRect.y, width: frameRect.width, height: frameRect.height },
        inline: frame && {
          x: parseFloat(frame.style.left),
          y: parseFloat(frame.style.top),
          width: parseFloat(frame.style.width),
          height: parseFloat(frame.style.height),
        },
      }
    })
    assert.ok(atClick.inline, '飞行快照必须出现')
    assert.ok(Math.abs(atClick.inline.x - source.x) <= 1)
    assert.ok(Math.abs(atClick.inline.y - source.y) <= 1)
    assert.ok(Math.abs(atClick.inline.width - source.width) <= 1)
    assert.ok(Math.abs(atClick.inline.height - source.height) <= 1)
    if (atClick.route === '/') {
      assert.ok(Math.abs(atClick.frame.x - source.x) <= 1)
      assert.ok(Math.abs(atClick.frame.y - source.y) <= 1)
      assert.ok(Math.abs(atClick.frame.width - source.width) <= 1)
      assert.ok(Math.abs(atClick.frame.height - source.height) <= 1)
    }
    result.checks.atClick = { source, ...atClick }
    await page.screenshot({ path: resolve(screenshotDir, 'flight-01-start.png') })

    await page.locator('.explore-flight').evaluate((image) => image.complete && image.naturalWidth > 0
      ? true
      : new Promise((resolve) => { image.addEventListener('load', () => resolve(true), { once: true }) }))
    const frameSrc = await page.locator('.explore-flight').getAttribute('src')
    const alpha = await page.evaluate(async (src) => {
      const image = new Image()
      await new Promise((resolve, reject) => { image.onload = resolve; image.onerror = reject; image.src = src })
      const canvas = document.createElement('canvas')
      canvas.width = image.width
      canvas.height = image.height
      const context = canvas.getContext('2d')
      context.drawImage(image, 0, 0)
      const corners = [[0, 0], [image.width - 1, 0], [0, image.height - 1], [image.width - 1, image.height - 1]]
        .map(([x, y]) => Array.from(context.getImageData(x, y, 1, 1).data))
      return { width: image.width, height: image.height, corners }
    }, frameSrc)
    assert.ok(alpha.corners.every((corner) => corner[3] === 0), '快照四角必须为透明')
    result.checks.snapshot = { srcLength: frameSrc.length, ...alpha }

    const startedAt = Date.now()
    const samples = []
    for (let i = 0; i < 20; i++) {
      await page.waitForTimeout(100)
      samples.push(await page.evaluate((ms) => {
        const frame = document.querySelector('.explore-flight')
        const wrap = document.querySelector('.heart-canvas-wrap')
        const stage = document.querySelector('.heart-transition-stage')
        const frameRect = frame?.getBoundingClientRect()
        const stageRect = stage?.getBoundingClientRect()
        return {
          ms,
          route: location.pathname,
          frame: frameRect ? { x: frameRect.x, y: frameRect.y, width: frameRect.width, height: frameRect.height } : null,
          frameOpacity: frame ? Number(getComputedStyle(frame).opacity) : null,
          canvasOpacity: wrap ? Number(getComputedStyle(wrap).opacity) : null,
          viewClass: document.querySelector('.explore-view')?.className || '',
          target: stageRect ? { x: stageRect.x, y: stageRect.y, width: stageRect.width, height: stageRect.height } : null,
        }
      }, Date.now() - startedAt))
    }
    result.samples = samples
    const landed = samples.find((sample) => sample.viewClass.includes('is-landed'))
    assert.ok(landed, '快照必须落地')
    assert.ok(Math.abs(landed.frame.x - landed.target.x) <= 2)
    assert.ok(Math.abs(landed.frame.y - landed.target.y) <= 2)
    assert.ok(Math.abs(landed.frame.width - landed.target.width) <= 2)
    assert.ok(Math.abs(landed.frame.height - landed.target.height) <= 2)
    const early = samples.filter((sample) => sample.viewClass.includes('is-entering') && !sample.viewClass.includes('is-handoff-ready'))
    assert.ok(early.length > 0, '必须采样到飞行阶段')
    assert.ok(early.every((sample) => sample.canvasOpacity === 0), '交接前 HRA 画布必须完全透明')
    const handoff = samples.find((sample) => sample.viewClass.includes('is-handoff-ready'))
    assert.ok(handoff, '落地且模型就绪后必须进入交接')
    const handoffProgress = samples.find((sample) =>
      sample.viewClass.includes('is-handoff-ready') && sample.canvasOpacity > 0 && sample.canvasOpacity < 1)
    assert.ok(handoffProgress, '交接过程中 HRA 画布必须逐渐显现')

    await page.waitForFunction(() => !document.querySelector('.explore-flight'), null, { timeout: 5000 })
    await page.waitForTimeout(300)
    const final = await page.evaluate(() => ({
      route: location.pathname,
      overlayCount: document.querySelectorAll('.explore-flight').length,
      canvasOpacity: Number(getComputedStyle(document.querySelector('.heart-canvas-wrap')).opacity),
    }))
    assert.equal(final.route, '/explore')
    assert.equal(final.overlayCount, 0)
    assert.equal(final.canvasOpacity, 1)
    result.checks.final = final
    await page.screenshot({ path: resolve(screenshotDir, 'explore.png') })
    result.consoleErrors.push(...errors)
    await context.close()
  }

  {
    const { context, page, errors } = await openPage()
    await page.route('**/assets/heart.glb', async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 2000))
      await route.continue()
    })
    await page.getByRole('link', { name: /开始探索/ }).click()
    await page.locator('.explore-flight').waitFor({ state: 'attached', timeout: 5000 })
    await page.waitForTimeout(1300)
    const slow = await page.evaluate(() => {
      const frame = document.querySelector('.explore-flight')
      const wrap = document.querySelector('.heart-canvas-wrap')
      const rect = frame?.getBoundingClientRect()
      return {
        overlayCount: document.querySelectorAll('.explore-flight').length,
        frame: rect && { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
        canvasOpacity: wrap ? Number(getComputedStyle(wrap).opacity) : null,
        viewClass: document.querySelector('.explore-view')?.className || '',
      }
    })
    assert.equal(slow.overlayCount, 1)
    assert.equal(slow.canvasOpacity, 0)
    assert.ok(slow.viewClass.includes('is-landed'))
    assert.ok(!slow.viewClass.includes('is-handoff-ready'))
    await page.screenshot({ path: resolve(screenshotDir, 'slow-load-waiting.png') })
    await page.waitForFunction(() => !document.querySelector('.explore-flight'), null, { timeout: 8000 })
    const slowFinal = await page.evaluate(() => ({
      overlayCount: document.querySelectorAll('.explore-flight').length,
      canvasOpacity: Number(getComputedStyle(document.querySelector('.heart-canvas-wrap')).opacity),
    }))
    assert.equal(slowFinal.overlayCount, 0)
    assert.equal(slowFinal.canvasOpacity, 1)
    result.checks.slowLoad = { waiting: slow, final: slowFinal }
    result.consoleErrors.push(...errors)
    await context.close()
  }

  {
    const { context, page, errors } = await openPage({ width: 390, height: 844 })
    await page.screenshot({ path: resolve(screenshotDir, 'home-mobile.png') })
    const mobileHome = await page.evaluate(() => ({
      touchHint: getComputedStyle(document.querySelector('.home-hint-touch')).display,
      pointerHint: getComputedStyle(document.querySelector('.home-hint-pointer')).display,
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }))
    assert.equal(mobileHome.touchHint, 'inline')
    assert.equal(mobileHome.pointerHint, 'none')
    assert.ok(mobileHome.scrollWidth <= mobileHome.innerWidth)
    await page.getByRole('link', { name: /开始探索/ }).click()
    await page.waitForURL('**/explore')
    await page.waitForTimeout(700)
    const mobile = await page.evaluate(() => ({
      overlayCount: document.querySelectorAll('.explore-flight').length,
      viewClass: document.querySelector('.explore-view')?.className || '',
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }))
    assert.equal(mobile.overlayCount, 0)
    assert.ok(mobile.scrollWidth <= mobile.innerWidth)
    await page.screenshot({ path: resolve(screenshotDir, 'explore-mobile.png') })
    result.checks.mobile = { home: mobileHome, explore: mobile }
    result.consoleErrors.push(...errors)
    await context.close()
  }

  {
    const { context, page, errors } = await openPage({ reducedMotion: 'reduce' })
    await page.getByRole('link', { name: /开始探索/ }).click()
    await page.waitForURL('**/explore')
    await page.waitForTimeout(400)
    const reduced = await page.evaluate(() => ({
      overlayCount: document.querySelectorAll('.explore-flight').length,
      viewClass: document.querySelector('.explore-view')?.className || '',
    }))
    assert.equal(reduced.overlayCount, 0)
    assert.ok(!reduced.viewClass.includes('is-entering'))
    result.checks.reducedMotion = reduced
    result.consoleErrors.push(...errors)
    await context.close()
  }

  {
    const { context, page, errors } = await openPage()
    await page.getByRole('link', { name: /开始探索/ }).click()
    await page.waitForURL('**/explore')
    await page.waitForTimeout(250)
    await page.goBack()
    await page.waitForURL(`${baseUrl}/`)
    await page.getByRole('heading', { name: /探索心脏[\s\S]*认识冠心病/ }).waitFor({ timeout: 5000 })
    await page.waitForTimeout(300)
    const back = await page.evaluate(() => ({
      route: location.pathname,
      overlayCount: document.querySelectorAll('.explore-flight').length,
    }))
    assert.equal(back.overlayCount, 0)
    result.checks.backNavigation = back
    result.consoleErrors.push(...errors)
    await context.close()
  }

  {
    const { context, page, errors } = await openPage()
    await page.getByRole('link', { name: /开始探索/ }).click()
    await page.locator('.explore-flight').waitFor({ state: 'attached', timeout: 5000 })
    await page.waitForTimeout(250)
    await page.setViewportSize({ width: 1200, height: 700 })
    await page.waitForTimeout(500)
    const resized = await page.evaluate(() => ({
      overlayCount: document.querySelectorAll('.explore-flight').length,
      viewClass: document.querySelector('.explore-view')?.className || '',
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }))
    assert.equal(resized.overlayCount, 0)
    assert.ok(!resized.viewClass.includes('is-entering'))
    assert.ok(resized.scrollWidth <= resized.innerWidth)
    result.checks.resizeDuringFlight = resized
    result.consoleErrors.push(...errors)
    await context.close()
  }

  {
    const { context, page, errors } = await openPage()
    await page.route('**/assets/heart.glb', () => new Promise(() => {}))
    await page.getByRole('link', { name: /开始探索/ }).click()
    await page.waitForURL('**/explore')
    await page.waitForTimeout(1500)
    assert.equal(await page.locator('.explore-flight').count(), 1)
    await page.waitForFunction(() => !document.querySelector('.explore-flight'), null, { timeout: 11000 })
    const timedOut = await page.evaluate(() => ({
      overlayCount: document.querySelectorAll('.explore-flight').length,
      viewClass: document.querySelector('.explore-view')?.className || '',
      assetState: document.querySelector('[data-model-mode="reference"][data-testid="asset-loading"]')?.getAttribute('data-state'),
    }))
    assert.equal(timedOut.overlayCount, 0)
    assert.ok(!timedOut.viewClass.includes('is-entering'))
    assert.equal(timedOut.assetState, 'loading')
    result.checks.handoffTimeout = timedOut
    result.consoleErrors.push(...errors)
    await context.close()
  }

  result.result = 'PASS' 
} catch (error) {
  failure = error instanceof Error ? `${error.name}: ${error.message}` : String(error)
  result.failure = failure
} finally {
  result.finishedAt = new Date().toISOString()
  await writeFile(resolve(evidenceDir, 'flight-results.json'), `${JSON.stringify(result, null, 2)}\n`)
  await browser.close()
}

console.log(JSON.stringify(result, null, 1))
if (failure) process.exitCode = 1
