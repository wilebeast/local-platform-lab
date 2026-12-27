// Optional browser-level acceptance. Installs nothing; requires Playwright and Chrome.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const base='http://127.0.0.1:18765'
const until=(page,id,expected,timeout=6000)=>page.waitForFunction(
  ([id,expected])=>document.getElementById(id)?.textContent===expected,[id,expected],{timeout})
async function exercise(){
  const browser=await chromium.launch({channel:'chrome',headless:true})
  const errors=[]
  const tabs=[]
  try {
    for(const width of [1366,390]){
      const page=await browser.newPage({viewport:{width,height:900}})
      tabs.push(page)
      page.on('pageerror',e=>errors.push(e.message))
      await page.goto(base)
      await until(page,'connection','已连接')
      await until(page,'source','运行中')
      await until(page,'freshness','未订阅')
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
      await page.click('#subscribe')
      await until(page,'freshness','实时报价')
      assert.equal(await page.textContent('#price'),'0.99995')
      const frames=await page.locator('#log pre').allTextContents()
      assert.deepEqual(frames.reverse().slice(0,4).map(v=>JSON.parse(v).op),['connected','subscribe','subscribe','push'])
    }
    const [a,b]=tabs
    for(const p of tabs){
      await until(p,'streams','1')
      await p.waitForFunction(()=>Number(document.getElementById('subscribers').textContent)>=2)
    }
    if(process.env.LAB_SHOT) await a.screenshot({path:process.env.LAB_SHOT+'/live.png'})
    console.log('通过  桌面与手机宽度、两标签页订阅、上游流数 1')
    await a.click('#toggle')
    for(const p of tabs) await until(p,'freshness','末次报价')
    const old=await a.textContent('#quoted')
    if(process.env.LAB_SHOT) await b.screenshot({path:process.env.LAB_SHOT+'/last.png'})
    for(const p of tabs){
      await until(p,'freshness','报价已过期',14000)
      assert.equal(await p.textContent('#connection'),'已连接')
      assert.equal(await p.textContent('#price'),'—')
      await p.waitForFunction(()=>[...document.querySelectorAll('#log pre')].some(x=>JSON.parse(x.textContent).data?.prices?.length===0))
    }
    console.log('通过  两页都展示末次报价，到期清价，连接仍在')
    await b.click('#toggle')
    for(const p of tabs) {
      await until(p,'freshness','实时报价')
      assert.notEqual(await p.textContent('#quoted'),old)
      assert.equal(await p.textContent('#price'),'0.99995')
    }
    await a.click('#subscribe')
    await until(a,'freshness','未订阅')
    const previous=await b.textContent('#sampled')
    await b.waitForFunction(old=>document.querySelector('#sampled').textContent!==old,previous,{timeout:4000})
    assert.equal(await a.textContent('#price'),'—')
    assert.equal(await b.textContent('#freshness'),'实时报价')
    assert.deepEqual(errors,[])
    console.log('通过  同价新时刻、独立退订、另一端仍收新帧，JS 报错 0')
  }finally{
    await browser.close()
    await fetch(base+'/lab/resume',{method:'POST',headers:{'X-Lab':'stream'},signal:AbortSignal.timeout(3000)})
  }
}
exercise().catch(e=>{console.error(e);process.exitCode=1})
