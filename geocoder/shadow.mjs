// Private offline evaluator. Never produce GeoResponse, send notifications, or contact providers.
import readline from 'node:readline'
import { adapt } from './adapter.mjs'
import { createRouter } from './router.mjs'
import indexes from './local/metro.json' with { type: 'json' }

export function createShadow() {
  const route = createRouter(indexes)
  return (input) => {
    const event = adapt(input)
    // No ordering guarantee across transcription workers. Never share history across events.
    const result = route(event.text, { ...event, start: undefined, end: undefined })
    const candidates = result.candidates.map(({ city, label, kind, method, latitude, longitude, score }) => ({
      city,
      label,
      kind,
      method,
      latitude,
      longitude,
      score,
    }))
    return {
      schema: 'radio-location/v1',
      id: event.id,
      mode: 'shadow',
      publish: false,
      status: result.status,
      reason: result.reason,
      basis: result.routing?.basis ?? null,
      candidates,
    }
  }
}

if (import.meta.main) {
  const inspect = createShadow()
  const aggregate = !process.argv.includes('--results')
  const counts = { received: 0, matched: 0, review: 0, unresolved: 0, invalid: 0 }
  let sequence = 0
  for await (const line of readline.createInterface({ input: process.stdin })) {
    sequence++
    let result
    try {
      if (line.length > 65536) throw Error()
      result = inspect(JSON.parse(line))
    } catch {
      result = {
        schema: 'radio-location/v1',
        mode: 'shadow',
        publish: false,
        status: 'invalid',
        candidates: [],
      }
    }
    if (aggregate) {
      counts.received++
      counts[result.status]++
      if (sequence % 100 === 0) console.log(JSON.stringify(counts))
    } else console.log(JSON.stringify({ sequence, ...result }))
  }
  if (aggregate && sequence % 100 !== 0) console.log(JSON.stringify(counts))
}
