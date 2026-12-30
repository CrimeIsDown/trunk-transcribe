// Unknown feeds need an explicit municipality. Keep metrics bounded by grouping them.
export const chicagoSystems = new Set(['chi_cpd', 'chi_oemc', 'chi_cfd'])
export const regionalSystems = new Set(['sc21102', 'sc21115', 'chisuburbs', 'willco_p25'])
export const dispatchZone = /\bdispatch[\s-]*zone\b/i
