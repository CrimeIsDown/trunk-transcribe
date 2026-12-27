// One router per set of indexes. History is optional, chronological and local to this instance.
import { createResolver, cityStates, scopedText, tokenize, directions, types, stop } from './resolver.mjs'

import { chicagoSystems, regionalSystems } from './feeds.mjs'
const changed = /\b(CANCEL(?:LED|ED)?|CORRECT(?:ED|ION)|DISREGARD|NEGATIVE|WRONG|INSTEAD|NOT AT)\b/i
const seconds = 90

// A dispatch district and a house number can be transcribed as one long number.
// Only propose an exact point when the full number failed, a street type is present,
// and only one split is supported. The initial digits are never silently discarded.
function splitDistrict(text, resolve, result) {
  const m = text.match(/\bDISTRICT +(\d{5,7})\b/i)
  if (!m || changed.test(text)) return result
  const options = []
  for (let n = 1; n <= 3; n++) {
    const house = m[1].slice(n)
    if (!/^[1-9]\d{2,4}$/.test(house)) continue
    const tail = house + text.slice(m.index + m[0].length)
    const points = resolve(tail, { fuzzy: false }).candidates.filter(
      (c) =>
        c.kind === 'address point' &&
        c.method === 'exact' &&
        c.evidence.startsWith(house + ' ') &&
        types[c.evidence.split(' ').at(-1)],
    )
    for (const c of points)
      options.push({
        ...c,
        method: 'district split',
        score: c.score - 20,
        evidence: 'DISTRICT ' + m[1] + c.evidence.slice(house.length),
        proposedDistrict: m[1].slice(0, n),
      })
  }
  if (options.length !== 1) return result
  return {
    ...result,
    status: 'review',
    reason: 'Possible district and house number joined in transcription. Check the digits.',
    candidates: options,
  }
}

// Require the actual street in this turn. Never infer a number from elapsed time alone.
function echo(words, c, fuzzy) {
  const name = c.street
  if (!name || name.length < 5 || stop.has(name) || directions[name] || types[name] || /\d/.test(name)) return
  const i = words.indexOf(name.split(' ')[0])
  const end = i + name.split(' ').length
  if (i < 0 || words.slice(i, end).join(' ') !== name) return
  if (types[words[end]] && !c.label.endsWith(' ' + types[words[end]])) return
  if (words.slice(end).some((w) => /\d/.test(w) || directions[w])) return
  const dir = directions[words[i - 1]]
  if (dir && dir !== c.label.split(' ')[1]) return
  const before = words.slice(0, i - Number(Boolean(dir)))
  if (before.some((w) => /\d/.test(w))) {
    // Require a complete digit-for-digit reading anchored by the earlier address.
    const number = c.label.split(' ')[0]
    const heard = before.slice(-number.length)
    const sounds = { FOR: '4', TO: '2', TOO: '2', OH: '0', ALL: '0', ATE: '8' }
    if (
      !fuzzy ||
      !heard.some((w) => sounds[w]) ||
      heard.map((w) => sounds[w] || w).join('') !== number ||
      before
        .slice(0, -number.length)
        .some(
          (w, j) =>
            /\d/.test(w) &&
            !['FIRE', 'ENGINE', 'TRUCK', 'AMBULANCE', 'MEDIC', 'BATTALION'].includes(before[j - 1]),
        )
    )
      return
    return words.slice(before.length - number.length, end).join(' ')
  }
  if (!['TO', 'ON', 'AT', 'NEAR', 'FROM'].includes(before.at(-1)) && !types[words[end]] && words.length > end)
    return
  return name
}

export function createRouter(
  indexes,
  engines = new Map(Object.entries(indexes).map(([city, db]) => [city, createResolver(db)])),
) {
  let history = []
  return function route(text, options = {}) {
    const { system, talkgroup, channel = '', districts = [], fuzzy = true, start, end, id } = options
    const chicago = chicagoSystems.has(system) || districts.length > 0
    const regional = regionalSystems.has(system)
    const eligible = Object.keys(cityStates).filter((city) => scopedText(text, city) !== null)
    const named = eligible.length === 1 ? eligible[0] : null
    const words = tokenize(text)
    const empty = { city: null, status: 'unresolved', normalized: words.join(' '), candidates: [], hints: [] }
    const timed = system && talkgroup != null && Number.isFinite(start)
    if (timed) history = history.filter((h) => h.end >= start - seconds)
    const same = (h) => h.system === system && h.talkgroup === talkgroup
    const previous = timed
      ? history.filter((h) => same(h) && h.end <= start && (id == null || id !== h.id))
      : []
    if (timed && changed.test(text)) history = history.filter((h) => !same(h))
    if (!eligible.length || (named && !engines.has(named)))
      return { ...empty, reason: 'Conflicting cities or destination outside the loaded areas' }
    if (options.city && (!engines.has(options.city) || (named && named !== options.city)))
      return { ...empty, reason: 'Named city or state conflicts with the selected area' }
    const scope = options.city || named || (chicago ? 'Chicago' : null)
    const conflict = named && ((chicago && named !== 'Chicago') || (regional && cityStates[named] !== 'IL'))
    const areas = [...engines.keys()]
      .sort()
      .filter((city) => (scope ? city === scope : !regional || cityStates[city] === 'IL'))
    if (!areas.length) return { ...empty, reason: 'No index for this service area' }
    const reason = options.city
      ? 'Selected city'
      : named
        ? 'Named destination'
        : chicago
          ? 'Chicago dispatch'
          : regional
            ? 'Regional dispatch'
            : 'Area unknown'
    // Shared channels can include unindexed communities. Use their names only to rank ties.
    const preferred = areas.filter((city) =>
      new RegExp('\\b' + city.replaceAll('.', '\\.') + '\\b', 'i').test(channel),
    )
    // On shared feeds, a town immediately before the address or in a fire
    // department name is a tie breaker only. It can describe a responding unit.
    const mentioned =
      !scope && regional
        ? areas.filter((city) =>
            new RegExp('\\b' + city.replaceAll('.', '\\.') + '(?:, +\\d| +FIRE\\b)', 'i').test(text),
          )
        : []
    // Don't send an explicit "Town, 123..." to a neighboring town just
    // because that is where the road file happens to include a range.
    const located = new Map()
    for (const town of mentioned) {
      const pattern = new RegExp('\\b' + town.replaceAll('.', '\\.') + ', +(\\d{1,5})\\b', 'ig')
      for (const m of text.matchAll(pattern)) {
        if (!located.has(m[1])) located.set(m[1], new Set())
        located.get(m[1]).add(town)
      }
    }
    const matches = areas.map((city) => {
      const resolve = engines.get(city)
      let r = resolve(text, {
        districts: city === 'Chicago' ? districts : [],
        fuzzy,
        allowRegionalJunction: Boolean(scope && options.allowRegionalJunction),
        areaHint: Boolean(scope) || preferred.includes(city) || mentioned.includes(city),
      })
      if (fuzzy && !r.candidates.length && scope) r = splitDistrict(text, resolve, r)
      return r
    })
    const candidates = matches
      .flatMap((r) => r.candidates)
      .filter((c) => {
        const towns = c.street && located.get(c.label.split(' ')[0])
        return !towns || towns.has(c.city)
      })
      .sort(
        (a, b) =>
          b.score - a.score ||
          Number(mentioned.includes(b.city)) - Number(mentioned.includes(a.city)) ||
          Number(preferred.includes(b.city)) - Number(preferred.includes(a.city)),
      )
    const best = candidates[0]
    const lead = matches.find((r) => r.city === best?.city) || matches[0]
    const r = {
      ...lead,
      city: scope,
      candidates: candidates.slice(0, 5),
      hints: best ? [] : [...new Set(matches.flatMap((x) => x.hints))].slice(0, 5),
      routing: { basis: reason, areas, preferred, mentioned },
    }
    if (!best && matches.some((x) => x.candidates.length)) {
      r.status = 'unresolved'
      r.reason = 'Address conflicts with the town immediately before its number'
      return r
    } else if (!best && r.hints.length) r.reason = 'Street name only. No unique point.'
    if (best && (!scope || conflict || changed.test(text))) {
      r.status = 'review'
      r.reason = conflict
        ? 'Destination conflicts with dispatch area'
        : changed.test(text)
          ? 'Possible cancellation or correction'
          : candidates.some((c) => c.city !== best.city)
            ? 'Multiple cities fit. Confirm the dispatch area.'
            : 'City unconfirmed. Other towns may be outside coverage.'
    }
    if (!timed || conflict || changed.test(text)) return r
    if (best) {
      if (
        lead.status === 'matched' &&
        best.kind === 'address point' &&
        best.method === 'exact' &&
        (scope || preferred.includes(best.city)) &&
        (!candidates[1] || best.score - candidates[1].score >= 10) &&
        Number.isFinite(end) &&
        end > start
      )
        history.push({ system, talkgroup, id, end, point: best })
      return r
    }
    if (
      words.includes('NOT') ||
      words.some((w) => ['AND', 'OR', 'BLOCK', 'INTERSECTION', 'BETWEEN'].includes(w))
    )
      return r
    const recent = previous.filter((h) => areas.includes(h.point.city)).sort((a, b) => b.end - a.end)
    if (
      !recent.length ||
      recent.some(
        (h) =>
          h.point.city !== recent[0].point.city ||
          h.point.latitude !== recent[0].point.latitude ||
          h.point.longitude !== recent[0].point.longitude ||
          h.point.label !== recent[0].point.label,
      )
    )
      return r
    const prior = recent[0]
    const evidence = echo(words, prior.point, fuzzy)
    if (!evidence) return r
    const age = start - prior.end
    r.status = 'review'
    r.reason = 'Street repeated on the same channel. Verify the address from ' + age + ' s earlier.'
    r.candidates = [
      {
        ...prior.point,
        score: 60,
        context: 'unknown',
        method: 'earlier call',
        evidence,
        source: { id: prior.id, ageSeconds: age, evidence: prior.point.evidence },
      },
    ]
    return r
  }
}
