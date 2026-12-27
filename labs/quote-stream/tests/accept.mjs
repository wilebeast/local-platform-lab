// Node.js 22.12+. Only targets the local lab. Never point this at a real price service.
import assert from 'node:assert/strict'
import {setTimeout as sleep} from 'node:timers/promises'
const base = 'http://127.0.0.1:18765'
const clients = []
async function http(path, method='GET') {
  const response = await fetch(base + '/lab/' + path, {
    method, headers: {'X-Lab':'stream'}, signal: AbortSignal.timeout(3000)
  })
  assert.equal(response.status,200,path)
  return response.json()
}
function client() {
  const ws = new WebSocket(base.replace('http:', 'ws:') + '/v3/stream','market.v1')
  const queue = []
  let error
  clients.push(ws)
  ws.onmessage = e => queue.push(JSON.parse(e.data))
  ws.onerror = () => error = new Error('检查本地网关、端口和 market.v1 子协议')
  ws.onclose = e => error ??= new Error('连接提前关闭 ' + e.code)
  async function next(ms=3500) {
    const deadline = Date.now()+ms
    while (!queue.length) {
      if (error) throw error
      if (Date.now()>=deadline) throw Error('等帧超时')
      await sleep(15)
    }
    return queue.shift()
  }
  const send = (op,id,topics=['price']) => ws.send(JSON.stringify({id,op,topics}))
  async function until(test, ms=3500) {
    const end=Date.now()+ms
    while (Date.now()<end) {
      const f=await next(Math.max(1,end-Date.now()))
      if (test(f)) return f
    }
    throw Error('没有匹配的帧')
  }
  return {ws, next, send, until, queue}
}
async function first(c) {
  const hello=await c.next()
  assert.equal(c.ws.protocol,'market.v1')
  assert.equal(hello.op,'connected')
  assert.equal(hello.code,200)
  c.send('subscribe','s1')
  assert.deepEqual(await c.next(), {id:'s1',op:'subscribe',code:200,data:{topics:['price']}})
  const f=await c.next()
  assert.equal(f.op,'push')
  assert.equal(f.topic,'price')
  assert.equal(f.data.prices[0]?.price,'0.99995')
  assert.equal(f.data.prices[0]?.status,'live')
  assert(!('boot_id' in f.data) && !('calculation_id' in f.data.prices[0]))
  console.log('通过  connected → 订阅回执 → 首帧',hello.data.connection_id,f.data.prices[0].quoted_at)
}
try {
  const a=client()
  await first(a)
  // Subscribe again, then cancel. Once its ACK arrives a must stay silent.
  a.send('subscribe','again',['price','price'])
  assert.equal((await a.until(f=>f.id==='again')).code,200)
  a.send('unsubscribe','u1')
  assert.equal((await a.until(f=>f.id==='u1')).code,200)
  a.send('subscribe','bad',['price','unknown'])
  assert.equal((await a.next()).code,404)
  await sleep(1300)
  assert.equal(a.queue.length,0,'退订后或混合非法主题不得推送')
  console.log('通过  重复订阅幂等、退订后无帧、混合主题整组拒绝')
  const baseline = await http('status')
  assert.equal(baseline.upstream_streams,1)
  a.send('subscribe','s2')
  assert.equal((await a.next()).code,200)
  const b=client()
  await first(b)
  const counts=await http('status')
  assert.equal(counts.connections,baseline.connections+1)
  assert.equal(counts.subscribers,baseline.subscribers+2)
  assert.equal(counts.upstream_streams,1)
  console.log('通过  两条 WebSocket 共享一条 gRPC',counts)
  assert.equal((await fetch(base+'/lab/pause',{method:'POST'})).status,403)
  const stale=f=>f.op==='push' && f.data.prices[0]?.status==='last_known'
  try {
    assert.equal((await http('pause','POST')).paused,true)
    const [aa,bb]=await Promise.all([a.until(stale),b.until(stale)])
    assert.deepEqual(aa,bb)
    const point=aa.data.prices[0]
    assert.equal(point.valid_until-point.quoted_at,10_000)
    assert(aa.data.sampled_at>point.quoted_at)
    const next=await a.next()
    assert(next.data.sampled_at>aa.data.sampled_at)
    assert.deepEqual(next.data.prices[0],point,'新批次不能把旧报价续鲜')
    console.log('通过  暂停后仍有帧，报价时间固定',point.quoted_at,'到期',point.valid_until)
    const empty=f=>f.op==='push' && f.data.prices.length===0
    const [ea,eb]=await Promise.all([a.until(empty,12000),b.until(empty,12000)])
    assert.deepEqual(ea,eb)
    assert(ea.data.sampled_at>=point.valid_until)
    console.log('通过  全量清空，空批次截点',ea.data.sampled_at)
    assert.equal((await http('resume','POST')).paused,false)
    const live=f=>f.op==='push' && f.data.prices[0]?.status==='live'
    const [ra,rb]=await Promise.all([a.until(live),b.until(live)])
    assert.deepEqual(ra,rb)
    assert.equal(ra.data.prices[0].price,point.price)
    assert(ra.data.prices[0].quoted_at>ea.data.sampled_at)
    console.log('通过  同价恢复，报价时间前进',ra.data.prices[0].quoted_at)
  } finally {
    await http('resume','POST')
  }
} finally {
  for (const ws of clients) ws.close()
}
