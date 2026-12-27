// Node 22.12+, commands from routes_trial.py. Only the three loopback forwards are allowed.
import { randomBytes } from 'node:crypto'
import { get } from 'node:http'
import { createInterface } from 'node:readline'
import assert from 'node:assert/strict'
const ports = process.argv.slice(2).map(Number)
assert.equal(ports.length, 3)
assert(ports.every(p => Number.isInteger(p) && p > 1024 && p < 65536))
const active = new Map()

async function run({action, id, gate}) {
  if (action === 'bad_protocol') {
    // Node's WebSocket error event omits the HTTP status. Read the upgrade response.
    const status = await new Promise((resolve, reject) => {
      const req = get({
        host: '127.0.0.1', port: ports[gate], path: '/v3/stream', agent: false,
        headers: {
          Connection: 'Upgrade', Upgrade: 'websocket', 'Sec-WebSocket-Version': '13',
          'Sec-WebSocket-Key': randomBytes(16).toString('base64'),
          'Sec-WebSocket-Protocol': 'lab.unsupported'
        }
      }, res => { res.resume(); resolve(res.statusCode) })
      req.on('error', reject)
      req.on('upgrade', (_, socket) => { socket.destroy(); reject(Error('bad protocol accepted')) })
    })
    assert.equal(status, 400)
    return
  }
  if (action === 'live') {
    // Observe a new frame on every existing subscription, including the original nine.
    await Promise.all([...active.values()].map(ws => new Promise((resolve, reject) => {
      assert.equal(ws.readyState, WebSocket.OPEN)
      ws.addEventListener('message', event => {
        const m = JSON.parse(event.data)
        if (m.op === 'push' && m.topic === 'price' && m.data.prices[0]?.status === 'live') resolve()
        else reject(Error('expected a fresh quote'))
      }, {once: true})
    })))
    return
  }
  // Start the entire batch in one event-loop turn. Slots are selected upstream.
  if (action === 'burst' || action === 'drain') {
    await Promise.all(Array.from({length: 30}, (_, i) =>
      run({action: action === 'burst' ? 'open' : 'drop', id: id+i, gate: i%3})))
    return
  }
  if (action === 'drop') {
    assert(active.get(id)?.readyState === WebSocket.OPEN)
    const ws = active.get(id)
    await new Promise(resolve => {
      ws.onclose = resolve
      ws.close(1000)
    })
    active.delete(id)
    return
  }
  assert.equal(action, 'open')
  assert(!active.has(id) && ports[gate])
  const ws = new WebSocket('ws://127.0.0.1:' + ports[gate] + '/v3/stream', 'market.v1')
  active.set(id, ws)
  await new Promise((resolve, reject) => {
    let state = 'connected'
    ws.onerror = ws.onclose = () => reject(Error('WebSocket closed early'))
    ws.onmessage = event => {
      if (state === 'done') return
      const m = JSON.parse(event.data)
      if (state === 'connected' && m.op === state && m.code === 200 && ws.protocol === 'market.v1') {
        ws.send(JSON.stringify({id:'s1',op:'subscribe',topics:['price']}))
        state = 'subscribe'
      } else if (state === 'subscribe' && m.op === state && m.code === 200 && m.id === 's1') {
        state = 'push'
      } else if (state === 'push' && m.op === state && m.topic === 'price' && m.data.prices[0]?.status === 'live') {
        state = 'done'
        resolve()
      } else reject(Error('unexpected frame in ' + state))
    }
  })
}

try {
  for await (const line of createInterface({input:process.stdin})) {
    const timer = setTimeout(() => process.exit(2), 6000)
    await run(JSON.parse(line))
    clearTimeout(timer)
    console.log(active.size)
  }
} finally {
  for (const ws of active.values()) ws.close()
}
