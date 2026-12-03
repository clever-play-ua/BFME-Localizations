"""Coverage guard (2026-11-29): every Ukrainian text the site SHOWS (faction pages Factions/*_AoR_UA.html and hero pages
heroes_web/*.html) must be exactly what the game gets (built lotr.csf). A mismatch means the page is stale (rebuild the
pages) or a proofread line did not reach the game (see the proofread check in build_uk_submod.py). See COVERAGE.md.
usage: python check_site_vs_game.py [lotr.csf]"""
import collections, glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from check_visible import read_csf  # noqa: E402
WIP = os.path.join(HERE, '..', '..', 'AoR_UK_WIP')
norm = lambda t: re.sub(r'\s+', ' ', re.sub(r'\\+n', '\n', t or '')).strip()


def main(csf):
    d = read_csf(csf); low = {k.lower(): k for k in d}
    rows, bad = 0, collections.defaultdict(list)
    for p in glob.glob(os.path.join(WIP, 'Factions', '*_AoR_UA.html')) + glob.glob(os.path.join(WIP, 'heroes_web', '*.html')):
        m = re.search(r'<script id="data" type="application/json">(.*?)</script>', open(p, encoding='utf-8').read(), re.S)
        if not m: continue
        for n in json.loads(m.group(1))['nodes']:
            for x in n['rows']:
                k = low.get(x['v'].lower()); u = x.get('uk') or ''
                if 'ref' in x or not k or not u: continue
                rows += 1
                if norm(u) != norm(d[k]):
                    bad[os.path.basename(p)].append((x['v'], norm(u)[:60], norm(d[k])[:60]))
    print(f'site vs game: {rows} rows, {sum(map(len, bad.values()))} differ')
    for f, v in bad.items():
        for e in v[:5]:
            print('  DIFFERS', f, *e, sep=' | ')
    return bad


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '..', 'AoR_10_UK', 'lotr.csf'))
