import assert from 'node:assert/strict'
import { matchDispatch } from './live-match.mjs'

const crossing = 'Traffic at Ontario and State'
function check(text, overrides) {
  return matchDispatch({
    id: 1,
    short_name: 'chi_cpd',
    channel: 'Police: Dispatch-Zone 4, Districts 1 18',
    text,
    ...overrides,
  })
}

assert.deepEqual(check(crossing), {
  geo: { lat: 41.89327, lng: -87.62812 },
  geo_formatted_address: 'ONTARIO ST & STATE ST, Chicago, IL',
})
assert.equal(
  check('At 318 West Adams at the restaurant').geo_formatted_address,
  '318 W ADAMS ST, Chicago, IL',
)
for (const text of [
  'At Ontario and State, correction disregard',
  'At Ontario and State and Madison and Clark',
  'Traffic at 95th and State',
  'At 318 West Adams, apartment 2, behind the store',
  'At 318 West Adams',
  'At 318 West Adams, medical at the restaurant',
  'At 4100 block of State Street',
  'I-290 and Harlem',
  'No further information',
  crossing + ' extra'.repeat(90),
])
  assert.equal(check(text), null, text)

assert.deepEqual(check(crossing, { channel: 'Police: Citywide 1' }), check(crossing))
assert.deepEqual(check(crossing, { short_name: 'chi_oemc', channel: 'EMS: North' }), check(crossing))
assert.equal(check(crossing, { short_name: 'suburbs' }), null)
assert.equal(check(crossing, { channel: 'Police: Dispatch-Zone 7' }), null)
const aurora = 'At Lake Street and Sullivan Road in Aurora'
for (const [short_name, channel, text, expected] of [
  ['sc21102', 'Fire', aurora, 'LAKE ST & SULLIVAN RD, Aurora, IL'],
  [
    'sc21115',
    'Patrol',
    'Sheridan Road and Greenwood Avenue in Waukegan',
    'GREENWOOD AVE & SHERIDAN RD, Waukegan, IL',
  ],
  [
    'willco_p25',
    'Central Patrol: Mokena, New Lenox, Frankfort',
    'At Nelson and Winter Park Drive',
    'NELSON RD & WINTER PARK DR, New Lenox, IL',
  ],
  [
    'chisuburbs',
    'Fire',
    'At Grand Dominion Circle and Comstock Court',
    'COMSTOCK CT & GRAND DOMINION CIR, Mundelein, IL',
  ],
  ['new', 'Fire', aurora, 'LAKE ST & SULLIVAN RD, Aurora, IL'],
])
  assert.equal(check(text, { short_name, channel })?.geo_formatted_address, expected)
for (const [short_name, channel, text] of [
  ['willco_p25', 'Central Patrol', 'At Nelson and Winter Park Drive'],
  ['sc21102', 'Fire', aurora + ', disregard'],
  ['chisuburbs', 'Fire', 'At Lake and Sullivan'],
  ['chi_oemc', 'Fire', aurora],
  ['new', 'Fire', 'At Lake Street and Sullivan Road'],
  ['new', 'Fire', 'At Lake Street and Sullivan Road, Aurora, CO'],
  ['sc21115', 'Patrol', 'Sheridan Road and Greenwood Avenue in Waukegan, correction'],
  ['sc21115', 'Patrol', 'At 4000 Madison St, Seattle, WA'],
])
  assert.equal(check(text, { short_name, channel }), null, text)
for (const [short_name, channel, text] of [
  ['chi_cpd', 'Police: Dispatch Zone 7, Districts 2 3', crossing],
  ['chi_cpd', 'Police: Dispatch Zone Seven', crossing],
  ['chi_cpd', 'Police: Citywide 1', 'Shots fired at 318 West Adams, one shell casing recovered'],
  ['chi_cpd', 'Police: Citywide 1', 'At 318 West Adams, suspect is the target'],
  ['new', 'Fire', 'At Lake Street and Sullivan Road in Aurora, CO'],
  ['new', 'Fire', 'At Lake Street and Sullivan Road in Aurora, Colorado. Units responding.'],
  ['chisuburbs', 'Fire', 'At Lake Street and Sullivan Road in Aurora, Colorado'],
  ...['sc21102', 'sc21115', 'chisuburbs', 'willco_p25'].map((s) => [
    s,
    'Fire: Dispatch-Addison',
    'Aurora, 1680 West Goldengate Drive at the store',
  ]),
])
  assert.equal(check(text, { short_name, channel }), null, text)

assert.equal(
  check('At 1680 West Goldengate Drive at the store', {
    short_name: 'sc21115',
    channel: 'Fire: Dispatch-Addison',
  })?.geo_formatted_address,
  '1680 W GOLDENGATE DR, Addison, IL',
)
console.log('Live matcher passed Chicago, regional and unknown-feed cases')
