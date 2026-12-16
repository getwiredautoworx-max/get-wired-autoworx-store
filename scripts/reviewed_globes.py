"""Reviewed copy for ASC globes. Keep original captions as identity guards."""
import json
from copy import deepcopy

EDITS = json.loads(r'''{
 "GWAG-059": [
  "LED GLOBE FESTOON 12-24V 16 LEDS CAN BUS 10X31MM LED CHIP 4014 BASE SV8.5",
  null,
  "LED festoon globe • 12–24V • 10 × 31 mm",
  "16 type 4014 LEDs and an SV8.5 base. Listed for CAN bus applications. Check that the holder takes a 31 mm globe.",
  null
 ],
 "GWAG-060": [
  "LED GLOBE FESTOON 12-24V 16 LEDS CAN BUS 10X36MM LED CHIP 4014 BASE SV8.5",
  null,
  "LED festoon globe • 12–24V • 10 × 36 mm",
  "16 type 4014 LEDs and an SV8.5 base. Listed for CAN bus applications. Check that the holder takes a 36 mm globe.",
  null
 ],
 "GWAG-061": [
  "LED GLOBE FESTOON 12-24V 12 LEDS CAN BUS 10X39MM LED CHIP 4014 BASE SV8.5",
  null,
  "LED festoon globe • 12–24V • 10 × 39 mm",
  "12 type 4014 LEDs and an SV8.5 base. Listed for CAN bus applications. Check that the holder takes a 39 mm globe.",
  null
 ],
 "GWAG-062": [
  "LED GLOBE FESTOON 12-24V 12 LEDS CAN BUS 10X41MM LED CHIP 4014 BASE SV8.5",
  null,
  "LED festoon globe • 12–24V • 10 × 41 mm",
  "12 type 4014 LEDs and an SV8.5 base. Listed for CAN bus applications. Check that the holder takes a 41 mm globe.",
  null
 ],
 "GWAG-090": [
  "GLOBE WEDGE 21/5W 12V W21/5W WX3X16Q T20 12V",
  "21/5W, 5W",
  "W21/5W wedge globe • 12V • 21/5W",
  "T20 wedge globe with a WX3x16q base. Match the base and both wattage ratings to the existing globe.",
  "21/5W"
 ],
 "GWAG-091": [
  "BLISTER PACK GLOBE WEDGE 21/5W 12V W21/5W WX3X16Q T20 12V",
  "21/5W, 5W",
  "W21/5W wedge globe • 12V • 21/5W • Blister pack",
  "Blister-packed T20 wedge globe with a WX3x16q base. Check the socket and both wattage ratings before ordering.",
  "21/5W"
 ],
 "GWAG-095": [
  "GLOBE WEDGE P27/7W AMERICAN TYPE",
  "7W",
  "P27/7W wedge globe • American type",
  "American-type wedge globe with a P27/7W designation. Confirm the socket and operating voltage before ordering.",
  "27/7W"
 ],
 "GWAG-097": [
  "12V BULBS DC OFFSET 21/5W 12V HDIAO P21/5W BAY15D 12V",
  "21/5W, 5W",
  "P21/5W offset double-contact globe • 12V • 21/5W",
  "BAY15d base with offset pins and two contacts. Match the pin position and voltage to your existing globe.",
  "21/5W"
 ],
 "GWAG-100": [
  "GLOBE DOUBLE CONTACT 21W/4W 12V 150 DEG P21/4W BAZ15D 12V CLEAR",
  "21W, 4W",
  "P21/4W clear double-contact globe • 12V • 21/4W",
  "Clear globe with a BAZ15d base and 150° pin spacing. Check the base code and pin angle before ordering.",
  "21/4W"
 ],
 "GWAG-113": [
  "GLOBES FESTOON 12V 10W(10) (30X10MM)",
  "10W",
  "Festoon globe • 12V • 10W • 30 × 10 mm",
  "30 mm long and 10 mm across. Compare the dimensions and 12V rating with the globe you’re replacing.",
  null
 ],
 "GWAG-115": [
  "GLOBE FESTOON 12V 10W(10) (39X11.5MM)",
  "10W",
  "Festoon globe • 12V • 10W • 39 × 11.5 mm",
  "39 mm long and 11.5 mm across. Compare the dimensions and 12V rating with the globe you’re replacing.",
  null
 ],
 "GWAG-116": [
  "GLOBE FESTOON 24V 18W 44X11MM",
  "18W",
  "Festoon globe • 24V • 18W • 44 × 11 mm",
  "44 mm long and 11 mm across. Compare the dimensions and 24V rating with the globe you’re replacing.",
  null
 ],
 "GWAG-122": [
  "DOUBLE CONTACT GLOBES P21/5W 24V P21/5W BAY15D 24V",
  "5W",
  "P21/5W double-contact globe • 24V • 21/5W",
  "24V double-contact globe with a BAY15d base. Check the vehicle voltage and both wattage ratings before ordering.",
  "21/5W"
 ]
}''')
HELD = {'GWAG-114','GWAG-137','GWAG-138'}


def revise(row):
    ref = row['publicSku']
    if ref not in EDITS:
        return row
    source, old, title, text, watts = EDITS[ref]
    value = row['specifications'].get('Wattage')
    if (row['title'], row['description'], value) == (title, text, watts or old):
        return row
    if row['description'] != source or value != old or row['category'] != 'Automotive Globes':
        raise ValueError('Recheck changed globe source: ' + ref)
    result = deepcopy(row)
    result.update(title=title, description=text)
    if watts:
        result['specifications']['Wattage'] = watts
    return result


def review_catalogue(payload):
    rows = payload['records']
    refs = [row['publicSku'] for row in rows]
    globes = {ref for ref in refs if ref.startswith('GWAG-')}
    if len(refs) != len(set(refs)) or globes != {f'GWAG-{i:03d}' for i in range(1,159)} - HELD:
        raise ValueError('Duplicate SKU or changed globe inventory')
    return {**payload, 'records': [revise(row) for row in rows]}
