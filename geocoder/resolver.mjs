import roadTowns from './road-towns.json' with { type: 'json' }
// Each local index has one jurisdiction and an origin in longitude, latitude.
const cityStates = {
  Chicago: 'IL',
  Skokie: 'IL',
  Bartlett: 'IL',
  'Forest Park': 'IL',
  Dolton: 'IL',
  Northbrook: 'IL',
  'Mount Prospect': 'IL',
  Evanston: 'IL',
  'Oak Park': 'IL',
  Cambridge: 'MA',
  Seattle: 'WA',
}
// Keep the city guard available when a caller loads only one local index.
for (const name of [
  'Addison',
  'Arlington Heights',
  'Barrington',
  'Bensenville',
  'Bloomingdale',
  'Brookfield',
  'Buffalo Grove',
  'Burnham',
  'Calumet Park',
  'Carol Stream',
  'Deerfield',
  'Des Plaines',
  'Downers Grove',
  'Elk Grove Village',
  'Elmhurst',
  'Flossmoor',
  'Glen Ellyn',
  'Glencoe',
  'Glendale Heights',
  'Glenview',
  'Grayslake',
  'Gurnee',
  'Hanover Park',
  'Hazel Crest',
  'Highland Park',
  'Hoffman Estates',
  'Homewood',
  'Inverness',
  'Itasca',
  'La Grange',
  'La Grange Park',
  'Lake Forest',
  'Lake Villa',
  'Lake Zurich',
  'Libertyville',
  'Lincolnwood',
  'Lombard',
  'Long Grove',
  'Lynwood',
  'Midlothian',
  'Morton Grove',
  'Mundelein',
  'Naperville',
  'Niles',
  'North Chicago',
  'Northfield',
  'Palatine',
  'Park City',
  'Park Ridge',
  'Posen',
  'Prospect Heights',
  'River Forest',
  'Riverdale',
  'Rolling Meadows',
  'Roselle',
  'Rosemont',
  'Schaumburg',
  'South Holland',
  'Streamwood',
  'Vernon Hills',
  'Villa Park',
  'Warrenville',
  'Waukegan',
  'West Chicago',
  'Western Springs',
  'Westmont',
  'Wheaton',
  'Wheeling',
  'Willowbrook',
  'Wilmette',
  'Winfield',
  'Winnetka',
  'Wood Dale',
  'Zion',
  ...roadTowns,
])
  cityStates[name] = 'IL'
const knownCities = Object.keys(cityStates)
  .sort((a, b) => b.length - a.length)
  .map((name) => name.replaceAll('.', '\\.'))
  .join('|')
const cityEnding = new RegExp(
  '(?:^|, *| +IN +)(' + knownCities + ')(?: *,? *(IL|MA|WA))?(?: +[0-9]{5})?[.?! ]*$',
  'i',
)
const cityMention = new RegExp('(?:, *| +IN +)(' + knownCities + ')(?=[,.?!]| +IN +|$)', 'ig')
const withState = new RegExp(' +(' + knownCities + '),? +(IL|MA|WA)(?: +[0-9]{5})?[.?! ]*$', 'i')
const stateEnding =
  /, *([A-Z .'-]+?),? +(AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)(?: +[0-9]{5})?[.?! ]*$/i
function scopedText(raw, city) {
  // Never silently relocate a recognized foreign municipality into this index.
  const s = raw.trim()
  const suffix = s.match(stateEnding) || s.match(cityEnding) || s.match(withState)
  if (
    suffix &&
    (suffix[1].toUpperCase() !== city.toUpperCase() ||
      (suffix[2] && suffix[2].toUpperCase() !== cityStates[city]))
  )
    return null
  for (const m of s.matchAll(cityMention)) {
    // A responding agency can name its home town before a different destination.
    const rest = s.slice(m.index + m[0].length)
    if (
      m[0].startsWith(',') &&
      /^, *(?:AMBULANCE|ENGINE|MEDIC|TRUCK|BATTALION) +\d+ +(EN ?ROUTE|RESPONDING) +TO\b/i.test(rest)
    )
      continue
    if (m[1].toUpperCase() !== city.toUpperCase()) return null
  }
  return suffix ? s.slice(0, suffix.index) : s
}
const directions = { NORTH: 'N', SOUTH: 'S', EAST: 'E', WEST: 'W', N: 'N', S: 'S', E: 'E', W: 'W' }
Object.assign(directions, {
  NE: 'NE',
  NW: 'NW',
  SE: 'SE',
  SW: 'SW',
  NORTHEAST: 'NE',
  NORTHWEST: 'NW',
  SOUTHEAST: 'SE',
  SOUTHWEST: 'SW',
})
const types = {
  WAY: 'WAY',
  TRAIL: 'TRL',
  PLAZA: 'PLZ',
  CIRCLE: 'CIR',
  SQUARE: 'SQ',
  PK: 'PK',
  STREET: 'ST',
  AVENUE: 'AVE',
  BOULEVARD: 'BLVD',
  DRIVE: 'DR',
  ROAD: 'RD',
  PLACE: 'PL',
  COURT: 'CT',
  LANE: 'LN',
  HIGHWAY: 'HWY',
  PARKWAY: 'PKWY',
  TERRACE: 'TER',
}
for (const t of Object.values(types)) types[t] = t
const chicagoAliases = {
  KING: 'DR MARTIN LUTHER KING JR',
  MLK: 'DR MARTIN LUTHER KING JR',
  MARTINLUTHERKING: 'DR MARTIN LUTHER KING JR',
  DRMARTINLKINGJR: 'DR MARTIN LUTHER KING JR',
  LAKESHORE: 'LAKE SHORE',
}
const stop = new Set(
  (
    'A AND AT AN ON IN WITH OF IT TO THAT THE FOR THIS WHO THEY HE SHE ME YOU FROM IS WAS BY ' +
    'GO GOING HAVE GET YOUR THERE BACK HAD OUT NOT OKAY AS CAN CALLER COPY CALL DISPATCH STAND ONE TWO UNIT ' +
    'ADAM BOY CHARLIE DAVID EDDIE FRANK GEORGE MARY PAUL ROBERT TOM JOHN UNISON NUMBER TIME CHECK CLEAR RETURN ' +
    'DISTRICT ZONE BLOCK APARTMENT ROOM BUILDING MALE FEMALE BLACK WHITE VEHICLE YEAR YEARS OLD STREET ' +
    'CITYWIDE TRUCK ENGINE MAIN EMS MEDIC AMBULANCE CAR REPORT OFFICER RADIO'
  ).split(' '),
)
const units =
  'ZERO ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE THIRTEEN FOURTEEN FIFTEEN SIXTEEN SEVENTEEN EIGHTEEN NINETEEN'.split(
    ' ',
  )
const ords =
  'ZEROTH FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH'.split(
    ' ',
  )
const tens = 'XX XX TWENTY THIRTY FORTY FIFTY SIXTY SEVENTY EIGHTY NINETY'.split(' ')
function ordinal(n) {
  return n + ([11, 12, 13].includes(n % 100) ? 'TH' : { 1: 'ST', 2: 'ND', 3: 'RD' }[n % 10] || 'TH')
}

// A 5-digit number split asymmetrically before a direction can lose its
// leading digits. Keep all digits together and force review on that call.
const splitHouse = /\b(\d{3}-\d{2}|\d-\d{4}|\d{2}-\d{3}|\d{4}-\d)(?= +(NORTH|SOUTH|EAST|WEST|[NSEW])\b)/i
const gridNumber = /^\d{1,2}[NSEW]\d{3}$/
function tokenize(raw) {
  const words =
    raw
      .toUpperCase()
      .replace(new RegExp(splitHouse.source, 'gi'), (part) => part.replace('-', ''))
      .replace(/^\s*(?:-?\d+|[A-Z]\d+|FIRE ENGLEWOOD|EMS MAIN|EMS ENGLEWOOD):/gm, ' ')
      .replace(/(\d),(?=\d{3}\b)/g, '$1')
      .replace(/\b(\d{1,3})XX\b/g, '$100 BLOCK')
      .replace(/&|\//g, ' AND ')
      .replace(/\bSAINT\b/g, 'ST')
      .match(/\b\d{1,2}[NSEW]\d{3}\b|\d+(?:ST|ND|RD|TH)?|[A-Z]+/g) || []
  const tokens = []
  for (let i = 0; i < words.length; i++) {
    let w = words[i],
      n = units.indexOf(w),
      t = tens.indexOf(w)
    if (t >= 2) {
      n = t * 10
      const digit = units.indexOf(words[i + 1]),
        ord = ords.indexOf(words[i + 1])
      if (digit > 0 && digit < 10) {
        n += digit
        i++
      } else if (ord > 0 && ord < 10) {
        tokens.push(ordinal(n + ord))
        i++
        continue
      }
    }
    if (n >= 1 && n <= 13 && words[i + 1] === 'THOUSAND') {
      let total = n * 1000
      i++
      if (units.indexOf(words[i + 1]) > 0 && words[i + 2] === 'HUNDRED') {
        total += units.indexOf(words[i + 1]) * 100
        i += 2
      }
      if (words[i + 1] === 'AND') i++
      if (tens.indexOf(words[i + 1]) >= 2) total += 10 * tens.indexOf(words[++i])
      if (units.includes(words[i + 1])) total += units.indexOf(words[++i])
      tokens.push(String(total))
      continue
    }
    if (n >= 1 && words[i + 1] === 'HUNDRED') {
      i++
      let tail = 0
      if (words[i + 1] === 'AND') i++
      const j = tens.indexOf(words[i + 1])
      if (j >= 2) {
        tail = 10 * j
        i++
      }
      const ord = ords.indexOf(words[i + 1])
      if (ord > 0) {
        tokens.push(ordinal(n * 100 + tail + ord))
        i++
        continue
      }
      if (units.includes(words[i + 1])) tail += units.indexOf(words[++i])
      n = n * 100 + tail
    }
    if (ords.includes(w)) w = ordinal(ords.indexOf(w))
    else if (n >= 0) w = String(n)
    else if (w === 'OH' && /^\d+$/.test(tokens.at(-1))) w = '0'
    tokens.push(w)
  }
  // Join radio groups (64-56, 4-1-5). Never edit a digit or merge full unit IDs.
  const out = []
  for (let i = 0; i < tokens.length; i++) {
    let w = tokens[i]
    if (/^\d{1,2}$/.test(w)) {
      while (/^\d{1,2}$/.test(tokens[i + 1]) && w.length + tokens[i + 1].length <= 5) w += tokens[++i]
    }
    out.push(w)
  }
  return out
}
function sound(s) {
  return s
    .replace(/PH/g, 'F')
    .replace(/TH/g, 'T')
    .replace(/CK/g, 'K')
    .replace(/[AEIOUYHW]/g, '')
    .replace(/[CGKQ]/g, 'K')
    .replace(/[DT]/g, 'T')
    .replace(/[SZ]/g, 'S')
    .replace(/[FV]/g, 'F')
    .replace(/[BP]/g, 'P')
    .replace(/(.)\1+/g, '$1')
}
function edits(a, b) {
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i),
    older
  for (let i = 1; i <= a.length; i++) {
    const next = [i]
    for (let j = 1; j <= b.length; j++) {
      next[j] = Math.min(prev[j] + 1, next[j - 1] + 1, prev[j - 1] + (a[i - 1] !== b[j - 1]))
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && b[j - 1] === a[i - 2])
        next[j] = Math.min(next[j], older[j - 2] + 1)
    }
    older = prev
    prev = next
  }
  return prev[b.length]
}
function inside(x, y, ring) {
  let yes = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [a, b] = ring[i],
      [c, d] = ring[j]
    if (b > y !== d > y && x < ((c - a) * (y - b)) / (d - b) + a) yes = !yes
  }
  return yes
}
function district(db, x, y) {
  for (const [id, [left, bottom, right, top], rings] of db.districts) {
    if (x < left || x > right || y < bottom || y > top) continue
    if (inside(x, y, rings[0]) && !rings.slice(1).some((r) => inside(x, y, r))) return id
  }
  return null
}
const compact = (s) => s.replace(/[^A-Z0-9]/g, '')

// A nickname or interstate must be paired with a connected street across a short,
// constrained gap. Only suggest the interchange, never a side, exit or travel lane.
const roadAliases = {
  'DAN RYAN': ['RYAN'],
  'BISHOP FORD': ['BISHOP BOARD'],
  'LAKE SHORE DRIVE': ['LSD', 'LAKESHORE DRIVE'],
  'CHICAGO SKYWAY': ['SKYWAY'],
  'I-290': ['EISENHOWER', 'IKE'],
  'I-55': ['STEVENSON'],
}
const gapWords = new Set(
  'AND AT ON OFF FROM NEAR TO THE OF BY A THEN RAMP RAN EXIT ENTRANCE EXPRESSWAY EXPY INBOUND OUTBOUND NORTHBOUND SOUTHBOUND EASTBOUND WESTBOUND IB OB NB SB EB WB'.split(
    ' ',
  ),
)
function compileRamps(rows) {
  const byWord = new Map()
  for (const [route, cross, t, x, y] of rows || []) {
    const forms = route.startsWith('I-')
      ? ['I ' + route.slice(2), 'INTERSTATE ' + route.slice(2), route.slice(2)]
      : [route]
    for (const form of [...forms, ...(roadAliases[route] || [])]) {
      const key = form.split(' ')[0]
      if (!byWord.has(key)) byWord.set(key, [])
      byWord.get(key).push({ route, form, cross, t, x, y })
    }
  }
  return byWord
}
export function createResolver(db) {
  const city = db.city || 'Chicago'
  const [lon, lat] = db.origin || [-87, 41]
  const ramps = compileRamps(db.ramps)
  const aliases = city === 'Chicago' ? chicagoAliases : {}
  const scale = 1.1132 * Math.cos((lat * Math.PI) / 180)
  const metres = (a, b) => Math.hypot((a.x - b.x) * scale, (a.y - b.y) * 1.11)
  const seattle = city === 'Seattle'
  const suburban = city !== 'Chicago' && !seattle && db.segments.length > 0
  const names = new Set([...Object.keys(db.streets), ...Object.keys(db.cross).flatMap((s) => s.split('|'))])
  const exact = new Map([...names].map((n) => [compact(n), n]))
  // A road layer may have a different canonical spelling ("GREEN BAY"
  // vs "GREENBAY"). Never let a junction alias hide address records.
  const census = suburban && db.localJunctions === false
  const addresses = census ? new Map(Object.keys(db.streets).map((n) => [compact(n), n])) : exact
  const lexicon = (map) =>
    [...map]
      .filter(([key]) => /^[A-Z]{4,}$/.test(key))
      .map(([key, name]) => ({ key, name, phone: sound(key) }))
  const lex = lexicon(exact)
  const addressLex = census ? lexicon(addresses) : lex
  function lookup(heard, fuzzy, explicit = false, addressOnly = false) {
    const k = compact(heard)
    if (!k || (stop.has(heard) && !explicit)) return []
    const alias = aliases[k],
      match = alias || (addressOnly ? addresses : exact).get(k)
    if (match) return [{ name: match, loss: 0, method: alias && match !== heard ? 'alias' : 'exact' }]
    if (
      !fuzzy ||
      [
        'STATUS',
        'STAGE',
        'ADVISE',
        'ADVISED',
        'ANIMAL',
        'MEDICAL',
        'DISPATCH',
        'AVAILABLE',
        'DISPATCHER',
      ].includes(k) ||
      !/^[A-Z]{4,16}$/.test(k)
    )
      return []
    const phone = sound(k),
      hits = []
    for (const item of addressOnly ? addressLex : lex) {
      if (Math.abs(k.length - item.key.length) > 3) continue
      const sounds = phone.length >= 2 && phone === item.phone
      if (!sounds && k[0] !== item.key[0]) continue
      const d = edits(k, item.key),
        ratio = d / Math.max(k.length, item.key.length)
      if (d > 1 && !(sounds && ratio <= 0.55) && !(k.length >= 6 && ratio <= 0.34)) continue
      hits.push({
        name: item.name,
        loss: Math.round(10 + ratio * 30 - (sounds ? 5 : 0)),
        method: sounds ? 'sound' : 'spelling',
      })
    }
    return hits.sort((a, b) => a.loss - b.loss).slice(0, 8)
  }

  return function resolve(
    raw,
    { districts = [], fuzzy = true, areaHint = false, allowRegionalJunction = false } = {},
  ) {
    const scoped = scopedText(raw, city)
    if (scoped === null)
      return {
        city,
        status: 'unresolved',
        reason: 'Named city or state conflicts with the selected area',
        normalized: '',
        hints: [],
        candidates: [],
      }
    const words = tokenize(scoped),
      hits = [],
      hints = new Set()
    const phrase = (i, j) => words.slice(i, j).join(' ')
    function add(c) {
      c.district = district(db, c.x, c.y)
      c.context =
        !districts.length || !c.district ? 'unknown' : districts.includes(c.district) ? 'inside' : 'outside'
      c.score += c.context === 'inside' ? 6 : c.context === 'outside' ? -9 : 0
      c.latitude = +(lat + c.y / 1e5).toFixed(5)
      c.longitude = +(lon + c.x / 1e5).toFixed(5)
      c.city = city
      hits.push(c)
    }
    // Longest exact name wins over prefixes such as Central in Central Park.
    function streets(pos, step, allowFuzzy, explicit = false, addressOnly = false) {
      const options = []
      let suffix = ''
      if (step < 0 && types[words[pos]]) suffix = types[words[pos--]]
      for (let len = 5; len >= 1; len--) {
        const start = step > 0 ? pos : pos - len + 1,
          end = start + len
        if (start < 0 || end > words.length) continue
        const heard = phrase(start, end)
        if (/\b(AND|AT|ON|FROM|IN)\b/.test(heard)) continue
        const matches = lookup(heard, false, explicit || Boolean(suffix || types[words[end]]), addressOnly)
        if (matches.length) {
          for (const m of matches)
            options.push({ ...m, heard, type: suffix || (step > 0 ? types[words[end]] : '') || '' })
          return options
        }
      }
      const heard = words[pos]
      if (!heard || !allowFuzzy || directions[heard] || types[heard]) return []
      return lookup(heard, true, false, addressOnly).map((m) => ({
        ...m,
        heard,
        type: suffix || (step > 0 ? types[words[pos + 1]] : '') || '',
      }))
    }

    function interchange(i) {
      for (const { route, form, cross, t, x, y } of ramps.get(words[i]) || []) {
        const j = i + form.split(' ').length
        if (phrase(i, j) !== form) continue
        const bare = /^\d+$/.test(form)
        if (
          bare &&
          ['I', 'INTERSTATE', 'UNIT', 'ENGINE', 'CAR', 'TRUCK', 'AMBULANCE', 'MEDIC'].includes(words[i - 1])
        )
          continue
        const width = cross.split(' ').length
        for (const step of [-1, 1]) {
          for (let gap = 0; gap <= 6; gap++) {
            const a = step === 1 ? j + gap : i - gap - width
            if (a < 0 || a + width > words.length) break
            const suffix = step === -1 && types[words[a + width - 1]] === t ? 1 : 0
            const begin = a - suffix
            if (begin >= 0 && phrase(begin, begin + width) === cross) {
              const heardType = types[words[begin + width]]
              if (heardType && t && heardType !== t) break
              if (bare && !gap && !/^\d{3}$/.test(form)) break
              const start = Math.min(i, begin),
                end = Math.max(j, begin + width + Number(!!heardType))
              const label = route + ' / ' + [cross, t].filter(Boolean).join(' ')
              const correction = form === 'BISHOP BOARD' || words.slice(start, end).includes('RAN')
              add({
                label,
                key: label,
                kind: 'interchange estimate',
                method: correction ? 'possible ramp transcription' : 'ramp network',
                score: correction ? 78 : 86,
                loss: correction ? 8 : 0,
                evidence: phrase(start, end),
                start,
                end,
                x,
                y,
              })
              break
            }
            if (!gapWords.has(words[step === 1 ? a : i - gap - 1])) break
          }
        }
      }
    }
    function address(i) {
      if (['I', 'INTERSTATE'].includes(words[i - 1])) return

      const grid = gridNumber.test(words[i])
      const number = grid ? words[i] : +words[i]
      if (!number || number > (city === 'Chicago' ? 13999 : 99999) || (!grid && words[i][0] === '0')) return
      // Never salvage the last three digits of a spaced county grid number.
      if (i >= 2 && /^[NSEW]$/.test(words[i - 1]) && /^\d{1,2}$/.test(words[i - 2])) return
      let j = i + 1
      const block = words[j] === 'BLOCK'
      if (block && grid) return
      if (block) {
        j++
        if (words[j] === 'OF') j++
      }
      const dir =
        directions[words[j]] &&
        !addresses.has(compact(words[j] + ' ' + (words[j + 1] || ''))) &&
        !(types[words[j + 1]] && addresses.has(words[j]))
          ? directions[words[j]]
          : undefined
      if (dir) j++
      const on = words[j] === 'ON'
      if (on) j++
      const cue = dir || block || on || ['AT', 'TO', 'OF', 'FROM', 'NEAR', 'ON'].includes(words[i - 1])
      if (!words[j]) return
      const options = streets(
        j,
        1,
        fuzzy &&
          !(!cue && /^(90|94|55|57|80|88|190|290|294|355)$/.test(words[i])) &&
          (cue || number >= 1000 || (city !== 'Chicago' && (i === 0 || types[words[j + 1]]))),
        Boolean(dir || block || (i === 0 && words.length <= 5)),
        true,
      )
      // With a municipality clue, an exact house number and street type can
      // support a wider spelling search. Bound this to small suburban lexicons.
      if (
        (areaHint || grid) &&
        fuzzy &&
        city !== 'Chicago' &&
        !seattle &&
        !block &&
        (grid || number >= 100)
      ) {
        for (let n = 1; n <= 3; n++) {
          const t = types[words[j + n]]
          if (!t) continue
          const heard = phrase(j, j + n),
            key = compact(heard)
          if (!/^[A-Z]{7,24}$/.test(key) || addresses.has(key)) continue
          for (const { key: k, name } of addressLex) {
            if (!k.startsWith(key.slice(0, 2)) || Math.abs(k.length - key.length) > 2) continue
            if (n > 1 && name.split(' ')[0] !== words[j]) continue
            if (edits(key, k) > 3) continue
            if (
              db.streets[name]?.some(
                ([, type, points]) =>
                  type === t && points.some((v, index) => index % 3 === 0 && v === number),
              )
            )
              options.push({ name, heard, type: t, loss: 26, method: 'number and type' })
          }
        }
      }
      for (const m of options) {
        const after = j + m.heard.split(' ').length + (m.type ? 1 : 0)
        const post = city !== 'Chicago' ? directions[words[after]] : undefined
        // Unit check-ins often put a dispatcher name between the unit ID and STATUS.
        if (m.name === 'CROSS' && m.type === 'ST' && words[after] === 'OF') continue
        if (!cue && !m.type && words[after] === 'STATUS') continue
        // Avoid accepting only the first word of a longer typed street name.
        if (
          !cue &&
          !m.type &&
          /^[A-Z]+$/.test(words[after] || '') &&
          types[words[after + 1]] &&
          !stop.has(words[after]) &&
          !directions[words[after]]
        )
          continue
        const standalone = i === 0 && after + (post ? 1 : 0) === words.length
        if (number < 100 && !cue && (city === 'Chicago' || (!standalone && !m.type))) continue
        if (!dir && !post && /^\d/.test(m.name) && !on && !block && !standalone && !m.type) continue
        if (!cue && !m.type && number < 1000 && words.length > 4) continue
        if (!cue && !m.type && m.loss && words.length > 4 && m.loss > 16) continue
        // A short repeat can't change an explicit block and street type
        // into a precise house on a namesake street.
        if (!m.type && !block && i > 0) {
          const width = after - i
          const earlier = words
            .slice(0, i)
            .some(
              (w, k) =>
                w === words[i] &&
                words[k + 1] === 'BLOCK' &&
                phrase(k + 2, k + width + 1) === phrase(i + 1, after) &&
                types[words[k + width + 1]],
            )
          if (earlier) continue
        }
        const evidence = phrase(i, after + (post ? 1 : 0))
        for (const [d, t, points, ranges, tail = '', postal = false] of db.streets[m.name] || []) {
          if (seattle && ((!post && tail) || (!dir && d))) continue
          if (
            (dir && d !== dir && !(postal && !d && tail === dir)) ||
            (m.type && m.type !== t) ||
            (post && post !== tail)
          )
            continue
          const base = [d, m.name === 'DR MARTIN LUTHER KING JR' ? 'MARTIN LUTHER KING JR' : m.name, t, tail]
            .filter(Boolean)
            .join(' ')
          const code = block ? Math.floor(number / 100) * 100 + ' BLOCK' : String(number)
          const common = {
            label: code + ' ' + base,
            key: [code, d, m.name, tail].filter(Boolean).join(' '),
            street: m.name,
            evidence,
            method: m.method,
            missing: !dir && !post,
            weak: !cue && !m.type && !standalone,
            start: i,
            end: j,
            loss: m.loss,
          }
          const score =
            92 - (postal ? 12 : 0) - m.loss - (dir || post || (!d && !tail) ? 0 : 6) - (common.weak ? 4 : 0)
          let count = 0
          if (!block)
            for (let p = 0; p < points.length; p += 3) {
              if (points[p] !== number) continue
              add({
                ...common,
                x: points[p + 1],
                y: points[p + 2],
                kind: postal ? 'postal area' : 'address point',
                score,
              })
              count++
            }
          if (count) continue
          // Road-only towns have no building records. Require both a town
          // clue and a street type for approximate spellings.
          if (
            db.roadsOnly &&
            ((!areaHint && !m.type) ||
              (m.loss &&
                !(
                  areaHint &&
                  m.type &&
                  number >= 100 &&
                  m.heard.length >= 6 &&
                  edits(compact(m.heard), compact(m.name)) <= 3
                )))
          )
            continue
          const parts = []
          for (let p = 0; p < ranges.length; p += 6) {
            const a = ranges[p],
              b = ranges[p + 1],
              low = Math.min(a, b),
              high = Math.max(a, b)
            const floor = Math.floor(number / 100) * 100
            if (
              block
                ? low > floor + 99 || high < floor
                : low > number || high < number || (a % 2 === b % 2 && a % 2 !== number % 2)
            )
              continue
            const n = block ? (Math.max(low, floor) + Math.min(high, floor + 99)) / 2 : number
            const r = a === b ? 0.5 : (n - a) / (b - a)
            parts.push([
              Math.round(ranges[p + 2] * (1 - r) + ranges[p + 4] * r),
              Math.round(ranges[p + 3] * (1 - r) + ranges[p + 5] * r),
            ])
          }
          if (block && parts.length) {
            const avg = (k) => Math.round(parts.reduce((s, p) => s + p[k], 0) / parts.length)
            add({
              ...common,
              x: avg(0),
              y: avg(1),
              kind: 'block estimate',
              score: score - (db.roadsOnly ? 18 : 3),
            })
          } else
            for (const [x, y] of parts)
              add({ ...common, x, y, kind: 'range estimate', score: score - (db.roadsOnly ? 20 : 10) })
        }
      }
    }
    function junction(i) {
      if (words.slice(Math.max(0, i - 4), i).includes('BETWEEN')) return
      const trailing =
        seattle && directions[words[i - 1]] && types[words[i - 2]] ? directions[words[i - 1]] : ''
      const leftEnd = words[i - 1] === 'JUST' || trailing ? i - 2 : i - 1
      const left = streets(leftEnd, -1, fuzzy)
      const offset = words[i] === 'OFF' && words[i + 1] === 'OF' ? 2 : 1
      const right = streets(i + offset, 1, fuzzy)
      const dir = directions[words[i + offset]]
      if (dir && !right.some((m) => m.heard.includes(' '))) {
        const directed = streets(i + offset + 1, 1, suburban && fuzzy)
        if (directed.length) right.splice(0, right.length, ...directed.map((m) => ({ ...m, dir })))
      }
      for (const a of left) {
        a.dir = directions[words[leftEnd - a.heard.split(' ').length - (a.type ? 1 : 0)]]
        a.post = trailing
      }
      if (seattle)
        for (const b of right)
          b.post =
            directions[words[i + offset + (b.dir ? 1 : 0) + b.heard.split(' ').length + (b.type ? 1 : 0)]]
      // A bare number before AND can be a numbered street or a unit. Review only.
      if (fuzzy && words[i] === 'AND' && /^\d{1,3}$/.test(words[i - 1]) && +words[i - 1] <= 138) {
        left.push({
          name: ordinal(+words[i - 1]),
          heard: words[i - 1],
          type: 'ST',
          loss: 14,
          method: 'ordinal',
        })
      }
      for (const a of left)
        for (const b of right) {
          // Two possible transcription errors need an actual shared node,
          // matching road types, and at least one very close spelling.
          if (
            a.loss &&
            b.loss &&
            !((db.localJunctions ?? suburban) && a.type && b.type && Math.min(a.loss, b.loss) <= 14)
          )
            continue
          const reverse = a.name > b.name
          const pair = reverse ? [b, a] : [a, b]
          const id = pair.map((m) => m.name).join('|')
          for (const [ta, tb, x, y, da, dbDir, pa, pb] of db.cross[id] || []) {
            if ((pair[0].post && pair[0].post !== pa) || (pair[1].post && pair[1].post !== pb)) continue
            if (
              (pair[0].dir && pair[0].dir !== da && (!suburban || da)) ||
              (pair[1].dir && pair[1].dir !== dbDir && (!suburban || dbDir))
            )
              continue
            if ((pair[0].type && pair[0].type !== ta) || (pair[1].type && pair[1].type !== tb)) continue
            const fixed = a.loss ? a : b
            const key = a.name + ' & ' + b.name
            const placePenalty = pair.some((m, k) => !m.type && /^\d/.test(m.name) && [ta, tb][k] === 'PL')
              ? 3
              : 0
            add({
              key,
              label: pair
                .map((m, k) =>
                  [seattle ? [da, dbDir][k] : '', m.name, [ta, tb][k], [pa, pb][k]].filter(Boolean).join(' '),
                )
                .join(' & '),
              x,
              y,
              kind: 'junction',
              score: 92 - a.loss - b.loss - placePenalty - (census ? 4 : 0),
              method: fixed.loss
                ? fixed.method
                : placePenalty
                  ? 'possible Place'
                  : words[i] === 'OFF'
                    ? 'proximity'
                    : 'exact',
              loss: a.loss + b.loss,
              evidence: [a.dir, a.heard, a.type, a.post, words[i], b.dir, b.heard, b.type, b.post]
                .filter(Boolean)
                .join(' '),
              start: i - 1,
              end: i + 1,
            })
          }
        }
    }
    for (let i = 0; i < words.length; i++) {
      if (ramps.has(words[i])) interchange(i)
      if (/^\d+$/.test(words[i]) || gridNumber.test(words[i])) address(i)
      if (
        ['AND', 'AT', 'FROM', 'OFF'].includes(words[i]) ||
        (suburban && words[i] === 'IN' && types[words[i - 1]])
      )
        junction(i)
      if (words[i] === 'SCHOOL')
        for (const [name, address, x, y] of db.schools) {
          const short = name.replace(/ (ES|HS)$/, '')
          if (phrase(Math.max(0, i - short.split(' ').length), i) !== short) continue
          const supported = words.includes(address.split(' ')[0])
          add({
            label: name + ' SCHOOL · ' + address,
            key: address,
            x,
            y,
            kind: 'school',
            method: 'landmark',
            evidence: short + ' SCHOOL',
            score: supported ? 96 : 78,
            start: i - 1,
            end: i,
            loss: 0,
          })
        }
      if (words[i] === 'LINE')
        for (const [name, colors, x, y] of db.stations) {
          if (!colors.includes(words[i - 1]) || !district(db, x, y)) continue
          const place = name.split('/')[0]
          const before = phrase(Math.max(0, i - 6), i - 1).replace(/ STREET$/, '')
          if (before !== place && !before.endsWith(' ' + place)) continue
          const label = name + ' · ' + words[i - 1] + ' LINE'
          add({
            label,
            key: label,
            x,
            y,
            kind: 'station',
            method: 'landmark',
            score: 87,
            evidence: place + ' ' + words[i - 1] + ' LINE',
            start: i - 2,
            end: i,
            loss: 0,
          })
        }
    }
    if (!hits.length) {
      for (let i = 0; i < words.length; i++) {
        if (words.length > 4 && !['ON', 'NEAR', 'AT'].includes(words[i - 1]) && !types[words[i + 1]]) continue
        for (const m of streets(i, 1, false)) if (!directions[m.name] || m.type) hints.add(m.name)
      }
    }
    const ranked = []
    for (const h of hits.sort((a, b) => b.score - a.score)) {
      if (ranked.some((c) => c.label === h.label && metres(c, h) < 45)) continue
      ranked.push(h)
    }
    const [best, second] = ranked
    let reason = 'No supported address or connected street pair',
      status = 'unresolved'
    if (hints.size) reason = 'Street name only. No unique point.'
    if (best) {
      status = 'review'
      const conflicts = ranked.some(
        (c) =>
          c !== best &&
          c.start !== best.start &&
          c.loss === 0 &&
          (metres(best, c) > 120 ||
            ((words.includes('OR') || (c.kind === 'junction' && best.kind === 'junction')) &&
              best.key.split(' & ').sort().join('|') !== c.key.split(' & ').sort().join('|'))) &&
          c.score >= 72,
      )
      if (conflicts) reason = 'Different locations in this transmission'
      else if (second && best.score - second.score < 10) reason = 'Competing locations score too closely'
      else if (words.some((w) => ['DISREGARD', 'CORRECTION', 'CANCEL', 'CANCELED', 'CORRECTED'].includes(w)))
        reason = 'Cancellation or correction language'
      else if (
        best.street &&
        [...scoped.matchAll(/\b(?:YOU SAID|DID YOU SAY|CONFIRM(?:ING)?)\s+(\d{3,5})\b/gi)].some(
          (m) => m[1] !== best.label.split(' ')[0],
        )
      )
        reason = 'Different house number in a readback. Verify the digits.'
      else if (splitHouse.test(raw)) reason = 'Split house number. Confirm all digits.'
      else if (gridNumber.test(best.label.split(' ')[0]))
        reason = 'County grid number. Confirm prefix and digits.'
      else if (words.includes('STAGING')) reason = 'Possible staging area rather than incident location'
      else if (best.context === 'outside') reason = 'Outside the supplied dispatch districts'
      else if (best.kind === 'interchange estimate')
        reason = 'Approximate interchange. Verify roadway, direction and ramp.'
      else if (best.loss) reason = 'Possible transcription correction. Check the audio.'
      else if (best.kind.includes('estimate')) reason = 'Only an approximate street location'
      else if (best.kind === 'postal area')
        reason = 'Unincorporated postal area. Confirm jurisdiction and directional order.'
      else if (suburban && best.kind === 'junction' && !allowRegionalJunction)
        reason = 'Suburban road junction. Confirm crossing and direction.'
      else if (seattle && best.kind === 'junction')
        reason = 'Seattle street junction. Confirm crossing and direction.'
      else if (best.method === 'possible Place') reason = 'Numbered Place inferred without an explicit suffix'
      else if (best.method === 'proximity') reason = 'Nearby junction inferred from relative phrasing'
      else if (best.method === 'landmark') reason = 'Landmark reference. Check its role in the call.'
      else if (best.weak && best.context !== 'inside') reason = 'Number could be a unit or other identifier'
      else if (
        best.missing &&
        ranked.some(
          (c) => c !== best && c.start === best.start && metres(best, c) > 120 && c.context === best.context,
        )
      )
        reason = 'Missing direction with multiple possible locations'
      else if (best.score < 85) reason = 'Insufficient evidence for a single location'
      else {
        status = 'matched'
        reason = 'Unique supported location mention'
      }
    }
    return {
      city,
      status,
      reason,
      normalized: words.join(' '),
      hints: [...hints].slice(0, 5),
      candidates: ranked.slice(0, 5).map(({ x, y, start, end, loss, weak, missing, ...c }) => c),
    }
  }
}

export { cityStates, scopedText, tokenize, directions, types, stop }
