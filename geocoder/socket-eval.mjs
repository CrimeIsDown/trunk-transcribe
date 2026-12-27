// Run against a real process and a private, temporary socket with synthetic calls.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtempSync, rmSync, writeFileSync, readFileSync, unlinkSync } from 'node:fs'
import { createConnection } from 'node:net'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const dir = mkdtempSync(join(tmpdir(), 'transcript-map-'))
const path = join(dir, 'test.sock')
const children = new Set()
const logs = []
const text = 'At Lake Street and Sullivan Road in Aurora'
function start() {
  const child = spawn(process.execPath, ['live-server.mjs', path], { cwd: new URL('.', import.meta.url) })
  children.add(child)
  child.on('exit', () => children.delete(child))
  child.stderr.on('data', (data) => logs.push(String(data)))
  child.stdout.on('data', (data) => logs.push(String(data)))
  return child
}
async function ready(child) {
  await Promise.race([
    once(child.stdout, 'data'),
    once(child, 'exit').then(() => {
      throw Error('Startup failed')
    }),
    delay(10000, null, { ref: false }).then(() => {
      throw Error('Startup timeout')
    }),
  ])
}
async function request(line) {
  const socket = createConnection(path)
  socket.setTimeout(3000, () => socket.destroy(Error('Response timeout')))
  socket.write(line + '\n')
  let data = ''
  for await (const chunk of socket) data += chunk
  return JSON.parse(data)
}
async function stop(child, signal) {
  const ended = once(child, 'exit')
  child.kill(signal)
  await ended
}
try {
  writeFileSync(path, 'keep')
  assert.notEqual((await once(start(), 'exit'))[0], 0)
  assert.equal(readFileSync(path, 'utf8'), 'keep')
  unlinkSync(path)
  const server = start()
  await ready(server)
  assert.notEqual((await once(start(), 'exit'))[0], 0)
  const point = await request(JSON.stringify({ system: 'sc21102', channel: 'Fire', text }))
  assert.equal(point.geo_formatted_address, 'LAKE ST & SULLIVAN RD, Aurora, IL')
  assert.equal(await request('invalid JSON'), null)
  const stats = await request('{"stats":true}')
  assert.equal(stats.feeds.sc21102.matched, 1)
  assert.equal(stats.invalid, 1)
  await stop(server, 'SIGKILL')
  const restarted = start()
  await ready(restarted)
  assert.equal((await request('{"stats":true}')).received, 0)
  await stop(restarted, 'SIGTERM')
  assert.ok(!logs.join('').includes(text))
  console.log('Socket ownership, clean restart, counters and log checks passed')
} finally {
  for (const child of children) await stop(child, 'SIGKILL')
  rmSync(dir, { recursive: true, force: true })
}
