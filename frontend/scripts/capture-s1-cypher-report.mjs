import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const reportPath = resolve(projectRoot, 'docs/evidence/s1-cypher-report.html')
const screenshotPath = resolve(projectRoot, 'docs/evidence/s1-neo4j-cypher.png')
const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
})
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
const errors = []
page.on('pageerror', (error) => errors.push(error.message))
await page.goto(pathToFileURL(reportPath).href, { waitUntil: 'load' })
await page.getByRole('heading', { name: 'Neo4j 实际查询结果' }).waitFor()
assert.equal(await page.locator('tbody tr').count(), 6)
assert.equal(await page.locator('.draft').count(), 6)
await page.getByText('rel.chd_may_present_with_chest_discomfort', { exact: false }).waitFor()
await page.getByText('source.nhlbi_chd_symptoms', { exact: false }).first().waitFor()
assert.deepEqual(errors, [])
await page.screenshot({ path: screenshotPath, fullPage: true })
const result = {
  result: 'PASS',
  timestamp: new Date().toISOString(),
  evidenceHtml: 'docs/evidence/s1-cypher-report.html',
  screenshot: 'docs/evidence/s1-neo4j-cypher.png',
  renderedRelationRows: 6,
  draftStatusesRendered: 6,
  pageErrors: errors,
}
await writeFile(resolve(projectRoot, 'docs/evidence/s1-cypher-screenshot-results.json'), `${JSON.stringify(result, null, 2)}\n`)
await browser.close()
console.log(JSON.stringify(result, null, 2))
