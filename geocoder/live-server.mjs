// One private, short-lived connection per transcript. Only totals go to logs.
import { chicagoSystems, regionalSystems } from './feeds.mjs'
import { createServer, createConnection } from 'node:net'
import { lstatSync, unlinkSync } from 'node:fs'
import { createMatcher } from './live-match.mjs'
import metro from './local/metro.json' with { type: 'json' }

const matchDispatch = createMatcher(metro)
const path = process.argv[2]
if (!path?.startsWith('/')) throw Error('Pass a private absolute socket path')
process.umask(0o077)
const feeds = new Map(
  [...chicagoSystems, ...regionalSystems, 'other'].map((name) => [name, { received: 0, matched: 0 }]),
)
const counts = {
  feeds: Object.fromEntries(feeds),
  received: 0,
  addresses: 0,
  crossings: 0,
  skipped: 0,
  invalid: 0,
}
const server = createServer((socket) => {
  let line = '',
    done = false
  socket.setTimeout(500, () => socket.destroy())
  socket.on('error', () => socket.destroy())
  socket.setEncoding('utf8')
  socket.on('data', (chunk) => {
    if (done) return
    line += chunk
    if (line.length > 8192) {
      counts.invalid++
      socket.destroy()
      return
    }
    if (!line.includes('\n')) return
    done = true
    let reply = null
    try {
      const event = JSON.parse(line)
      if (event?.stats === true) reply = counts
      else {
        const result = matchDispatch({
          id: 1,
          text: event.text,
          short_name: event.system,
          channel: event.channel,
        })
        const feed = feeds.get(event.system) ?? feeds.get('other')
        feed.received++
        counts.received++
        if (result) {
          feed.matched++
          if (result.geo_formatted_address.includes(' & ')) counts.crossings++
          else counts.addresses++
        } else counts.skipped++
        reply = result
      }
    } catch {
      counts.invalid++
    }
    socket.end(JSON.stringify(reply) + '\n')
  })
})
server.maxConnections = 32
// A killed process can leave an inode. Only the dedicated socket volume is writable.
try {
  const st = lstatSync(path)
  if (!st.isSocket() || st.uid !== process.getuid()) throw Error('Unexpected socket path')
  // A second start must not detach the running matcher from its workers.
  await new Promise((resolve, reject) => {
    const probe = createConnection({ path })
    probe.once('connect', () => {
      probe.destroy()
      reject(Error('Matcher already running'))
    })
    probe.once('error', (err) => (err.code === 'ECONNREFUSED' ? resolve() : reject(err)))
    probe.setTimeout(1000, () => probe.destroy(Error('Socket probe timed out')))
  })
  const current = lstatSync(path)
  if (st.ino !== current.ino || st.dev !== current.dev) throw Error('Socket changed during startup')
  unlinkSync(path)
} catch (e) {
  if (e.code !== 'ENOENT') throw e
}
server.listen(path, () => console.log('Regional map matcher ready'))
setInterval(() => console.log(JSON.stringify(counts)), 300000).unref()
process.on('SIGTERM', () => server.close(() => process.exit(0)))
