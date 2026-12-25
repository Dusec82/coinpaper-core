"""Refresh tests/sky_reference.json from JPL Horizons. Needs network access."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.cities import search

CITIES = ('Moscow', 'Tromsø', 'New York', 'Singapore', 'Sydney')
# Solstices, equinoxes and ordinary days at varied hours and lunar phases.
TIMES = ('2024-01-25T21:00', '2024-07-12T09:00', '2025-03-20T03:00', '2025-06-21T15:00',
         '2025-09-07T18:00', '2025-12-21T06:00', '2026-02-24T17:00', '2026-06-21T00:00',
         '2026-09-23T12:00', '2026-12-25T18:00', '2028-05-02T20:00', '2030-10-19T04:00')


def horizons(body, city, days):
    query = {
        'format': 'json', 'COMMAND': f"'{body}'", 'OBJ_DATA': 'NO', 'EPHEM_TYPE': 'OBSERVER',
        'CENTER': "'coord@399'", 'COORD_TYPE': 'GEODETIC',
        'SITE_COORD': f"'{city['lon']},{city['lat']},0'",
        'TLIST': ' '.join(f"'{d}'" for d in days), 'TIME_TYPE': 'UT',
        'QUANTITIES': "'4,10'", 'APPARENT': 'REFRACTED', 'CSV_FORMAT': 'YES',
    }
    with urlopen('https://ssd.jpl.nasa.gov/api/horizons.api?' + urlencode(query), timeout=60) as reply:
        text = json.load(reply)['result']
    if '$$SOE' not in text:
        raise SystemExit(text)
    rows = [[v.strip() for v in line.split(',')]
            for line in text.split('$$SOE')[1].split('$$EOE')[0].strip().splitlines()]
    assert len(rows) == len(days), text
    return [[float(v) for v in row[3:6]] for row in rows]


def main():
    stamps = [int(datetime.fromisoformat(t).replace(tzinfo=timezone.utc).timestamp()) for t in TIMES]
    days = [s/86400 + 2440587.5 for s in stamps]
    cases = []
    for name in CITIES:
        match = search(name)[0]
        city = {'lat': match['lat'], 'lon': match['lon']}
        sun, moon = horizons(10, city, days), horizons(301, city, days)
        for time, stamp, s, m in zip(TIMES, stamps, sun, moon):
            cases.append({'city': name, **city, 'time': time+'Z', 'ms': stamp*1000,
                          'sun': s[:2], 'moon': m[:2], 'illuminated': m[2]})
    head = {'source': 'JPL Horizons, https://ssd.jpl.nasa.gov/horizons/',
            'units': 'refracted [azimuth, altitude] in degrees, illuminated in percent'}
    body = ',\n'.join('  ' + json.dumps(c, ensure_ascii=False) for c in cases)
    (ROOT / 'tests/sky_reference.json').write_text(
        json.dumps(head)[:-1] + ', "cases": [\n' + body + '\n]}\n')


if __name__ == '__main__':
    main()
