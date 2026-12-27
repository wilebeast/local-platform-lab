// Node 22.12+. Keep subscriptions alive between commands from load_trial.py.
import assert from 'node:assert/strict'
import { randomBytes } from 'node:crypto'
import { get } from 'node:http'
import { createInterface } from 'node:readline'

const ports = process.argv.slice(2).map(Number)
assert.equal(ports.length, 3)
assert(ports.every(p => Number.isInteger(p) && p > 1024 && p < 65536))
const active = new Map()
const batches = new Map([
  ['heavy', [3, 9]], ['light', [3, 1]], ['batch', [6, 4]],
  ['slow', [1, 9]], ['probe', [1, 4]]
])

function port(gate) {
  assert(Number.isInteger(gate) && ports[gate], 'invalid gateway')
  return ports[gate]
}

async function expectRefusal(gate) {
  // Native WebSocket errors omit the HTTP status of a rejected upgrade.
  const status = await new Promise((resolve, reject) => {
    const req = get({
      host: '127.0.0.1', port: port(gate), path: '/v3/stream', agent: false,
      headers: {
        Connection: 'Upgrade', Upgrade: 'websocket', 'Sec-WebSocket-Version': '13',
        'Sec-WebSocket-Key': randomBytes(16).toString('base64'),
        'Sec-WebSocket-Protocol': 'market.v1'
      }
    }, res => { res.resume(); resolve(res.statusCode) })
    req.on('error', reject)
    req.on('upgrade', (_, socket) => { socket.destroy(); reject(Error('unexpected upgrade')) })
  })
  assert.equal(status, 503)
}

async function connect(id, gate, count, slow) {
  assert(!active.has(id), 'duplicate client id')
  const topics = Array.from({length: count}, (_, i) => 'T' + (i + 1))
  const last = new Map()
  const stats = {id, gate, node: null, topics: count, frames: 0, bytes: 0, seen: 0}
  const ws = new WebSocket('ws://127.0.0.1:' + port(gate) + '/v3/stream', 'market.v1')
  active.set(id, {ws, stats})

  // A failure even after the first push invalidates the entire measurement.
  ws.onerror = e => { throw Error('client ' + id + ' failed', {cause: e.error}) }
  ws.onclose = e => { throw Error('unexpected close for client ' + id + ': ' + e.code) }
  await new Promise(resolve => {
    let state = 'connected'
    ws.onmessage = ({data}) => {
      const m = JSON.parse(data)
      assert.equal(m.op, state)
      if (state === 'connected') {
        assert.equal(ws.protocol, 'market.v1')
        assert.equal(m.code, 200)
        assert(m.node === 'A' || m.node === 'B')
        stats.node = m.node
        state = 'subscribe'
        ws.send(JSON.stringify({op: 'subscribe', topics, slow}))
      } else if (state === 'subscribe') {
        assert.equal(m.code, 200)
        state = 'push'
      } else {
        const bytes = Buffer.byteLength(data)
        assert.equal(bytes, 512)
        assert(topics.includes(m.topic) && Number.isFinite(m.price))
        // Queues may drop frames. Gaps are valid, duplicates and reordering are not.
        assert(Number.isSafeInteger(m.seq) && m.seq > (last.get(m.topic) ?? -1))
        last.set(m.topic, m.seq)
        stats.seen = last.size
        stats.bytes += bytes
        if (++stats.frames === 1) resolve()
      }
    }
  })
}

async function drop(id) {
  const {ws} = active.get(id)
  assert.equal(ws.readyState, WebSocket.OPEN)
  await new Promise(resolve => {
    ws.onclose = resolve
    ws.close(1000)
  })
  active.delete(id)
}

async function run({action, id, gate}) {
  if (action === 'stats') return
  if (action === 'reject') return expectRefusal(gate)
  assert(Number.isSafeInteger(id))
  if (action === 'drop') {
    assert(Number.isInteger(gate) && gate > 0 && gate <= active.size)
    return Promise.all(Array.from({length: gate}, (_, i) => drop(id + i)))
  }
  assert(batches.has(action), 'unknown command')
  const [size, count] = batches.get(action)
  await Promise.all(Array.from({length: size}, (_, i) =>
    connect(id + i, gate ?? i % 3, count, action === 'slow')))
}

for await (const line of createInterface({input: process.stdin})) {
  const cmd = JSON.parse(line)
  const timer = setTimeout(() => {
    console.error('client command timed out:', cmd.action)
    process.exit(2)
  }, 8000)
  await run(cmd)
  clearTimeout(timer)
  console.log(JSON.stringify({at_ms: Date.now(), clients: Array.from(active.values(), c => c.stats)}))
}
const drainTimer = setTimeout(() => process.exit(2), 8000)
await Promise.all(Array.from(active.keys(), drop))
clearTimeout(drainTimer)
