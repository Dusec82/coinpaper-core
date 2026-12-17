"""Validate the public runtime contract before notifying downstream editions."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(tag=None):
    agent = re.search(r'"Coinpaper-Core/([^"]+)"', (ROOT / 'scripts/quotes.py').read_text())
    if not agent or not re.fullmatch(r'\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?', agent[1]):
        raise ValueError('invalid user agent version')
    version = agent[1]
    if tag is not None and tag != 'v' + version:
        raise ValueError('release tag differs from user agent')
    for name in ('README.md', 'README.ru.md'):
        if (ROOT/name).read_text().splitlines()[0] != '# Coinpaper Core · ' + version:
            raise ValueError('incorrect version in ' + name)
    expected = {'LICENSE', 'ORIGIN.md', 'assets.json', 'build.sh', 'tools/build_cities.py',
                'scripts/quotes.py', 'scripts/cities.py', 'data/cities.db', 'data/NOTICE.md',
                'data/SunCalc-LICENSE.txt', 'data/SunCalc.mjs'}
    for pattern in ('*.qml', '*.js', '*.frag', '*.frag.qsb'):
        expected.update(p.name for p in ROOT.glob(pattern) if p.name != 'Demo.qml')
    if (ROOT/'runtime.txt').read_text().splitlines() != sorted(expected):
        raise ValueError('review runtime.txt for missing or unexpected entries')
    for name in expected:
        path = ROOT/name
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError('invalid runtime file: ' + name)
    print('v' + version, len(expected), 'runtime files')


if __name__ == '__main__':
    check(sys.argv[1] if len(sys.argv) > 1 else None)
