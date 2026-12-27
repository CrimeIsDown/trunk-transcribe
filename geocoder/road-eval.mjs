// Structural and routing checks. No private recordings or address labels required.
import assert from 'node:assert/strict'
import indexes from './local/metro.json' with { type: 'json' }
import { createRouter } from './router.mjs'
const route = createRouter(indexes)
let checks = 0
function verify(text, kind, city, latitude, longitude) {
  const r = route(text)
  assert.equal(r.status, 'review', text)
  const [c] = r.candidates
  assert.equal(c?.city, city, text)
  assert.equal(c.kind, kind, text)
  assert.ok(Math.hypot(111000 * (c.latitude - latitude), 83000 * (c.longitude - longitude)) < 150, text)
  checks++
}
for (const text of [
  'I-290 eastbound ramp from Harlem',
  'Harlem Ave at Interstate 290',
  'I-290 eastbound ran from Harlem',
  'Eisenhower at Harlem',
  '290 and Harlem',
  'Harlem / I-290',
]) {
  verify(text, 'interchange estimate', 'Forest Park', 41.8736, -87.8045)
  const r = route(text)
  assert.deepEqual(
    r.candidates.map((c) => c.city),
    ['Forest Park', 'Oak Park'],
  )
}
verify('I-290 at Harlem, Oak Park', 'interchange estimate', 'Oak Park', 41.8736, -87.8045)
verify('31st and the Ryan', 'interchange estimate', 'Chicago', 41.8363, -87.6308)
verify('Ryan at 31st St', 'interchange estimate', 'Chicago', 41.8363, -87.6308)
verify('Bishop Board at 130th', 'interchange estimate', 'Chicago', 41.6604, -87.5891)
verify('I-94 southbound at 130th', 'interchange estimate', 'Chicago', 41.6604, -87.5891)
verify('Chicago St and Center St, Elgin', 'junction', 'Elgin', 42.0372, -88.281)
verify('Jefferson and Springfield, Joliet', 'junction', 'Joliet', 41.5223, -88.1374)
verify('Austin and Garfield, Oak Park', 'junction', 'Oak Park', 41.8704, -87.7743)
verify('Main St and Crystal Lake Ave, Crystal Lake', 'junction', 'Crystal Lake', 42.2412, -88.3161)
verify('18401 Dartry Dr, Country Club Hills', 'range estimate', 'Country Club Hills', 41.555, -87.7359)
for (const text of [
  'I-290 at Michigan',
  'Unit 290 at Harlem',
  'I-290',
  'Kennedy',
  'Ryan and Harlem',
  'I-290 and Harlem Blvd',
  'I-290 south of the incident call back on Harlem',
  'I-290 at Harlem, Seattle',
  'advise at Oak Park',
  'at 266 animal complaint',
  'Medic 122 cross street of',
]) {
  assert.equal(route(text).candidates.length, 0, text)
  checks++
}
for (const text of [
  '847 Cambridge Row, Addison',
  '13908 Greenbay Ave, Burnham',
  '1680 W Goldengate Dr, Addison',
]) {
  assert.equal(route(text).candidates[0]?.kind, 'address point', text)
  checks++
}
const regional = { system: 'sc21102' }
assert.equal(route('BP Shorewood, 312 East Jefferson Street', regional).status, 'unresolved')
assert.equal(
  route('1200 block West Lincoln Highway, 1200 West Lincoln', regional).candidates[0]?.kind,
  'block estimate',
)
assert.equal(route('4000 Madison St, you said 4002?', { city: 'Skokie' }).status, 'review')
assert.equal(route('4000 Madison St, you said 4000?', { city: 'Skokie' }).status, 'matched')
for (const db of Object.values(indexes).filter((db) => db.roadsOnly)) {
  assert.ok(Object.keys(db.cross).length && Object.keys(db.streets).length, db.city)
  assert.ok(
    Object.values(db.streets)
      .flat()
      .every(([, , points]) => !points.length),
  )
}
console.log(checks + 4, 'road and ambiguity cases passed, all road-only towns have crossings and no points')
