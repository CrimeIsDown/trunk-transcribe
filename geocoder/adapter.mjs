// Accept a trunk-transcribe search hit, a worker event with metadata and
// txt_nosrc, or a flat {id, text, system, ...} from another project.
export function adapt(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw Error('invalid input')
  const m = input.metadata ?? input
  const text = input.text ?? input.transcript_plaintext
  const id = input.id
  if (
    !['number', 'string'].includes(typeof id) ||
    String(id).length > 160 ||
    !String(id).trim() ||
    typeof text !== 'string' ||
    !text.trim() ||
    text.length > 6000
  )
    throw Error('invalid event')
  const system = m.short_name ?? m.system
  const channel =
    m.channel ?? [m.talkgroup_tag, m.talkgroup_group, m.talkgroup_description].filter(Boolean).join(' · ')
  if (typeof channel !== 'string' || channel.length > 1200 || (system != null && typeof system !== 'string'))
    throw Error('invalid channel')
  const district =
    system === 'chi_cpd' && channel.match(/\bDispatch[\s-]*Zone\s+\d+,?\s+Districts?\s+(\d+(?:\s+\d+)*)\s*$/i)
  const districts = district ? district[1].trim().split(/\s+/).map(Number) : []
  return {
    id,
    text,
    system,
    channel,
    districts,
    talkgroup: m.talkgroup,
    start: m.start_time ?? m.start,
    end: m.stop_time ?? m.end,
    city: input.city,
  }
}
