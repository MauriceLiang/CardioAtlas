import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright'
const mode=process.env.CALIBRATION_MODE||'after'
const base=process.env.CARDIOATLAS_BASE_URL||'http://127.0.0.1:5174'
const out=resolve(process.env.CALIBRATION_OUTPUT||'calibration-artifacts',mode)
await mkdir(out,{recursive:true})
// Actual application route; deterministic intercepted data, not backend E2E.
const items=Array.from({length:23},(_,i)=>({id:'fixture.'+i,kind:['anatomy','condition','mechanism','symptom'][i%4],zhName:['冠状动脉','冠心病','动脉粥样硬化','胸部不适'][i%4]+' · 示例 '+(i+1),summary:'仅用于前端布局及交互验证的示例内容。',sourceIds:[],renderMode:'none',reviewStatus:'draft'}))
const browser=await chromium.launch({headless:true})
const page=await browser.newPage({viewport:{width:1440,height:900},locale:'zh-CN'})
const errors=[]
page.on('pageerror',e=>errors.push(e.message))
await page.route('**/api/v1/**',async route=>{
 const url=new URL(route.request().url()),p=url.pathname,q=url.searchParams
 let data={}
 if(p.endsWith('/health'))data={status:'degraded',services:{content:'awaiting_review'},versions:{}}
 else if(p.endsWith('/visual/manifest'))data={assetVersion:'fixture',meshMappings:[],sceneIds:[],license:'fixture only'}
 else if(p.endsWith('/catalog/entities')){
  const match=items.filter(x=>(!q.get('kind')||q.get('kind')===x.kind)&&(!q.get('q')||x.zhName.includes(q.get('q'))))
  const n=Number(q.get('page')||1),size=Number(q.get('size')||20);data={items:match.slice((n-1)*size,n*size),total:match.length,page:n}
 }else if(p.includes('/catalog/entities/'))data={entity:items.find(x=>x.id===decodeURIComponent(p.split('/').at(-1))),sourceIds:[],visual:{}}
 await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({data,meta:{request_id:'calibration-fixture',schema_version:'1.3.0'}})})
})
const report={mode,fixture:true,states:[],checks:[]}
async function capture(name){
 await page.screenshot({path:resolve(out,name+'.png'),fullPage:true})
 report.states.push(name)
}
async function checkWidth(){
 const widths=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth}))
 assert.ok(widths.scroll<=widths.client+1,JSON.stringify(widths))
}
try{
 await page.goto(base+'/atlas')
 await page.locator('.entity-row').first().waitFor({state:'visible'})
 await capture('desktop-initial');await checkWidth()
 const native=page.locator('.catalog-filters select')
 if(mode==='after'){
  assert.equal(await native.count(),0)
  const combo=page.getByRole('combobox',{name:'内容类型'})
  await combo.waitFor({state:'visible'})
  // Element Plus exposes an input for accessibility; the wrapper is the pointer target.
  await page.locator('.catalog-filters .el-select__wrapper').click()
  await page.getByRole('option',{name:'疾病主题'}).waitFor({state:'visible'})
  await capture('desktop-open-select')
  await page.getByRole('option',{name:'疾病主题'}).click()
 }else{
  assert.equal(await native.count(),1)
  await native.selectOption('condition')
 }
 await page.waitForURL(u=>u.searchParams.get('kind')==='condition')
 await page.waitForFunction(()=>document.querySelectorAll('.entity-row').length===6)
 report.checks.push('filter updates URL and actual rendered rows')
 await page.locator('.entity-row').first().click()
 await page.locator('.entity-detail-panel h2').waitFor()
 await capture('desktop-detail')
 await page.getByRole('button',{name:'清除筛选'}).click()
 await page.waitForFunction(()=>document.querySelectorAll('.entity-row').length===20)
 await page.getByRole('button',{name:'下一页'}).click()
 await page.waitForURL(u=>u.searchParams.get('page')==='2')
 await page.waitForFunction(()=>document.querySelectorAll('.entity-row').length===3)
 report.checks.push('detail and pagination')
 await page.setViewportSize({width:390,height:844})
 await page.goto(base+'/atlas')
 await page.locator('.entity-row').first().waitFor()
 await checkWidth();await capture('mobile-initial')
 if(mode==='after'){
  const combo=page.getByRole('combobox',{name:'内容类型'})
  await combo.focus()
  await combo.press('ArrowDown')
  await page.getByRole('option',{name:'疾病主题'}).waitFor({state:'visible'})
  await capture('mobile-open-select')
  await combo.press('Escape')
  await page.getByRole('option',{name:'疾病主题'}).waitFor({state:'hidden'})
  report.checks.push('keyboard open and dismiss')
 }
 assert.deepEqual(errors,[])
 report.status='PASS'
}finally{
 await writeFile(resolve(out,'report.json'),JSON.stringify(report,null,2))
 console.log(JSON.stringify(report))
 await browser.close()
}
