// Publication rules for all local feeds. No state shared across calls.
import { createRouter } from './router.mjs'
import { chicagoSystems, regionalSystems, dispatchZone } from './feeds.mjs'
import { adapt } from './adapter.mjs'
import { cityStates, types } from './resolver.mjs'

// Reject a named Illinois town followed by a conflicting state, even when
// the speaker continues. Otherwise "in Aurora, Colorado" can yield Aurora, IL.
const otherState =
  /^(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC|Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming)\b/i
function conflictingState(text, towns) {
  for (const m of text.matchAll(towns)) {
    const rest = text.slice(m.index + m[0].length)
    if (/^\s*,/.test(rest) || /(?:^|\bin\s+|,\s*)$/i.test(text.slice(0, m.index))) {
      if (otherState.test(rest.replace(/^[,\s]+/, ''))) return true
    }
  }
  return false
}

// Dispatch centres and responder names are unreliable town hints. On a shared
// channel require a single result across the region before using a channel town.
// Two full street names and types can also identify a distinctive crossing.
function supportedArea(e, c, towns) {
  if (!regionalSystems.has(e.system)) return false
  const names = (e.channel.match(towns) || []).map((name) => name.toUpperCase())
  const hasTown = names.includes(c.city.toUpperCase()) && c.city !== 'Chicago'
  if (hasTown) return true
  if (c.kind !== 'junction' || c.city === 'Chicago' || e.system === 'willco_p25') return false
  const roads = c.evidence.split(/ (?:AND|AT) /)
  return roads.length === 2 && roads.every((road) => road.includes(' ') && types[road.split(' ').at(-1)])
}
const reject =
  /\b(?:instead|correction|incorrect|change (?:of |the )?(?:location|address)|should not|disregard|between|cancel(?:led|ed)?|not (?:on|at)|never mind|training exercise|stand by on|negative|test only|possibly by|possibly near|uncertain location|unknown location|lunch|meal|relocat(?:e|ing)|coffee break|on a break|station assignment|no longer needs?|staging|gas run|personal relief|false location|code it|training|going to court|in service|switching over|standby location|roll call|backlog|list of jobs|sensitive location)\b/i
const sensitive =
  /\b(?:domestic|abuse|rape|sexual|assaulted|minor|juvenile|suicid\w*|overdose|child\w*|daughter|son|boyfriend|girlfriend|husband|wife|mental|psych\w*|medical|injured|unconscious|victim|deceased|well[\s-]?being|welfare|patient|shelter|missing|residen\w*|apartment|apt|tenant|condo|house|basement|home|bedroom|garage|porch|backyard|landlord|caller lives|floor|hundred block|block of)\b/i
const venue =
  /\b(?:restaurant|gas station|store|shop|supermarket|mall|hotel|motel|bank|pharmacy|commercial|business|retail|market|grocery|tavern|nightclub|bar and grill|liquor|CTA|train station|red line|blue line|green line|orange line|brown line|library|airport|walmart|wal[- ]?mart|walgreen'?s?|cvs|target store|7[- ]?(?:eleven|11)|seven[- ]eleven|mcdonald'?s?|burger king|dunkin'?|starbucks|jewel|aldi'?s?|costco|mariano'?s?|dollar (?:tree|general)|family dollar|best buy|whole foods|home depot|speedway|bp|shell station|mobil|citgo|white castle|taco bell|chipotle|wendy'?s|pizza|subway|chase bank|popeye'?s|laundromat|diner|auto zone|school|college|church|theater|theatre|stadium|casino|gym|fitness|dealership|car wash|shopping center|loss prevention)\b/i

// One resolver per process. Supplying the index keeps tests fully offline.
export function createMatcher(metro) {
  const areas = Object.fromEntries(Object.entries(metro).filter(([city]) => cityStates[city] === 'IL'))
  const route = createRouter(areas)
  const towns = new RegExp(
    '\\b(?:' +
      Object.keys(areas)
        .sort((a, b) => b.length - a.length)
        .map((city) => city.replaceAll('.', '\\.'))
        .join('|') +
      ')\\b',
    'ig',
  )

  return function matchDispatch(doc) {
    const e = adapt(doc)
    if (!e.system || e.text.length < 9 || e.text.length > 520 || reject.test(e.text)) return null
    if (!/\b(?:and|at)\b|&/i.test(e.text) && !(venue.test(e.text) && /\d{2}/.test(e.text))) return null
    if (conflictingState(e.text, towns)) return null
    const cityFeed = chicagoSystems.has(e.system)
    if (e.system === 'chi_cpd' && dispatchZone.test(e.channel) && !e.districts.length) return null
    const opts = {
      ...e,
      start: undefined,
      end: undefined,
      city: undefined,
      fuzzy: cityFeed,
      allowRegionalJunction: true,
    }
    let r = route(e.text, opts)
    if (r.candidates.length !== 1) return null
    // On regional feeds the router withholds unscoped candidates. If we have
    // additional evidence, rerun with the town to retain all other review rules.
    if (!r.city) {
      const [possible] = r.candidates
      if (possible.method !== 'exact' || !supportedArea(e, possible, towns)) return null
      r = route(e.text, { ...opts, city: possible.city })
    }
    if (r.status !== 'matched' || r.candidates.length !== 1) return null
    const [c] = r.candidates
    if (c.method !== 'exact' || c.city !== r.city || !areas[c.city]) return null
    if (cityFeed && c.city !== 'Chicago') return null
    if (e.districts.length && (c.context !== 'inside' || c.score !== 98)) return null
    if (c.latitude <= 41.1 || c.latitude >= 42.55 || c.longitude <= -89.1 || c.longitude >= -87.45)
      return null
    if (
      c.city === 'Chicago' &&
      (c.latitude <= 41.6 || c.latitude >= 42 || c.longitude <= -87.9 || c.longitude >= -87.5)
    )
      return null
    if (/\bCENTRAL\b(?! PARK)/.test(c.evidence) && /\bcentral park\b/i.test(e.text)) return null
    if (/\b(?:EXPY|RAMP|FWY|ACCESS|UNKNOWN|UNNAMED)\b/.test(c.label)) return null
    if (c.kind === 'junction') {
      if (!/ (AND|AT) /.test(c.evidence) || !/^[A-Z0-9 .'-]+ & [A-Z0-9 .'-]+$/.test(c.label)) return null
    } else if (c.kind === 'address point') {
      if (
        sensitive.test(e.text) ||
        !venue.test(e.text) ||
        !/^(\d{2,5}) (NORTH|SOUTH|EAST|WEST|N|S|E|W) /.test(c.evidence)
      )
        return null
      const number = c.label.split(' ')[0]
      if (
        /\b(?:UNIVERSITY|COLLEGE|MARKET|SCHOOL|CHURCH|BANK|TARGET|MALL|STORE|BAR|AIRPORT|SHELL|FITNESS)\b/.test(
          c.label,
        )
      )
        return null
      if (
        /\b(?:724|911)\s+call|\b(?:back yard|front yard|private|unit number|inside the building|condominium|family member|inside the lobby|girlfriend|neighbor|neighbour|ex-boyfriend|her address|his address|her place|his place|bedroom|second floor|homeowner|basement|vulnerable)\b/i.test(
          e.text,
        )
      )
        return null
      if (!new RegExp('\\b' + number + '\\s+(?:NORTH|SOUTH|EAST|WEST|N|S|E|W)\\b', 'i').test(e.text))
        return null
      if (!/^\d+ [NSEW] [A-Z0-9 .'-]+$/.test(c.label)) return null
    } else return null

    return {
      geo: { lat: c.latitude, lng: c.longitude },
      geo_formatted_address: c.label + ', ' + c.city + ', IL',
    }
  }
}
