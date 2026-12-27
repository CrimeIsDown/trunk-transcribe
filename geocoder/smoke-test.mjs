// Fabricated street names, coordinates, district and speech. No bulk data or recordings.
import assert from 'node:assert/strict'
import { createMatcher } from './live-match.mjs'
import { createRouter } from './router.mjs'
import { regionalSystems } from './feeds.mjs'

const streets = { QUILLSTONE: [['W', 'DR', [123, 1, 2], []]] }
const common = { streets: {}, schools: [], stations: [], segments: [], districts: [], cross: {} }
const fixture = {
  Chicago: {
    ...common,
    origin: [-87.65, 41.9],
    streets: { TESTWOOD: [['W', 'DR', [123, 2, 3], []]] },
    cross: { 'PAPERMOON|TESTWOOD': [['ST', 'DR', 1, 1, 'N', 'W']] },
    districts: [
      [
        1,
        [0, 0, 5, 5],
        [
          [
            [0, 0],
            [0, 5],
            [5, 5],
            [5, 0],
            [0, 0],
          ],
        ],
      ],
    ],
  },
  Addison: { ...common, city: 'Addison', origin: [-88, 41.95], streets },
  Aurora: { ...common, city: 'Aurora', origin: [-88.3, 41.75] },
}
const match = createMatcher(fixture)
function check(text, system = 'chi_cpd', channel = 'Police: Dispatch Zone 1, District 1') {
  return match({ id: 1, system, channel, text })
}
const crossing = 'At Papermoon and Testwood'
assert.deepEqual(check(crossing), {
  geo: { lat: 41.90001, lng: -87.64999 },
  geo_formatted_address: 'PAPERMOON ST & TESTWOOD DR, Chicago, IL',
})
assert.equal(check(crossing, 'chi_cpd', 'Police: Dispatch-Zone 2, District 2'), null)
assert.equal(check(crossing, 'unknown', 'shared'), null)
assert.equal(check(crossing + ', correction disregard'), null)
const address = 'At 123 West Testwood Drive'
assert.equal(check(address + ' at the restaurant')?.geo_formatted_address, '123 W TESTWOOD DR, Chicago, IL')
for (const suffix of [
  '',
  ', one shell casing recovered',
  ', suspect is the target',
  ', apartment 2 behind the store',
  ', medical at the restaurant',
]) {
  assert.equal(check(address + suffix), null)
}
const shared = '123 West Quillstone Drive at the store'
for (const system of regionalSystems) {
  assert.equal(
    check('At ' + shared, system, 'Fire: Addison')?.geo_formatted_address,
    '123 W QUILLSTONE DR, Addison, IL',
  )
  assert.equal(check('Aurora, ' + shared, system, 'Fire: Addison'), null)
}
const route = createRouter(fixture)
assert.equal(route(address + ', you said 124?', { city: 'Chicago' }).status, 'review')
assert.equal(route(address + ', you said 123?', { city: 'Chicago' }).status, 'matched')
assert.equal(route('Aurora, ' + shared, { system: 'sc21102' }).status, 'unresolved')
console.log('Synthetic map checks passed without an index download')
