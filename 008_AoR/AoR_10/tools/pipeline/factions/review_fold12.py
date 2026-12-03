"""Import FoLD 2026-11-27 20:13 export, page «Rivendell» -> Factions/Arnor_reviewed.json. Unchanged rows whose label is
already reviewed elsewhere are skipped (the Rivendell page still showed older texts of shared labels). User answers 11-27:
1А Revelers = «менестрелі» (everywhere), 2Б the Quingar lore as written, 3Б «Лісове ремесло» everywhere, 4Б «ШИРиф» also in
the campaign (word play). Conservatory = «консерваторія» everywhere. Plus typo fixes.
After the import a global pass renames these terms in every UA source (uk / uk_ai / sergii fields only)."""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'review_fold11', 'af428445-AoR_UA_FoLD_2026-11-27-20-13.json')
R = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/'
F = R + 'Factions/'
NL = chr(10)
exp = json.load(open(SRC, encoding='utf-8'))
DATE, BY, FILE = exp['exported'][:10], exp['translator'], 'AoR_UA_FoLD_2026-11-27-20-13.json'

FIX = {
    'CONTROLBAR:ToolTipPurchaseUpgradeRivendellFortressBanners': [
        ('Знижує вартість героїв та час вербування героїв на 10%', 'Знижує вартість та скорочує час вербування героїв на 10%'),
        ('завербуваних в консерваторії', 'завербуваних у консерваторії')],
    'CONTROLBAR:TooltipPurchaseUpgradeArnorFireArrowsBattleTower': [('Надає лучникам що в середині вежі', 'Надає лучникам, що всередині вежі,')],
}
WHOLE = {'Object:ArnorTrebuchetExpansion': 'Требушет'}
TERMS = [  # (old, new) in every UA text
    ('Гуляльники', 'Менестрелі'), ('гуляльники', 'менестрелі'), ('гуляльників', 'менестрелів'), ('гуляльникам', 'менестрелям'),
    ('Гуляльник', 'Менестрель'), ('гуляльник', 'менестрель'),
    ('Ширриф', 'ШИРиф'), ('ширриф', 'ШИРиф'),
    ('Лісове вміння', 'Лісове ремесло'),
]
ARNOR = [('Оранжерея', 'Консерваторія'), ('оранжерея', 'консерваторія'), ('оранжереї', 'консерваторії'), ('оранжерею', 'консерваторію'),
         ('Сірий Загін', 'Сірий загін'), ('Сірого Загону', 'Сірого загону'), ('Гальбарад', 'Галбарад')]


def gen(t):
    t = t.replace('’', "'").replace('ʼ', "'")
    t = re.sub(r'(?<=,)(?=\S)', ' ', t)
    t = re.sub(r'\(&([a-z])\)', lambda m: f'(&{m[1].upper()})', t)
    t = re.sub(r'[ \t]{2,}', ' ', t)
    t = re.sub(r'[ \t]+(?=\n|$)', '', t)
    t = re.sub(r'(?<=\n)[ \t]+', '', t)
    return t.strip()


def terms(t, arnor=False):
    for a, b in TERMS + (ARNOR if arnor else []):
        t = t.replace(a, b)
    return t


DST = {os.path.basename(p): json.load(open(p, encoding='utf-8')) for p in sorted(glob.glob(F + '*_reviewed.json'))}
DST.setdefault('Arnor_reviewed.json', {'meta': {'faction': 'Arnor',
    'note': 'Community proofread lines (highest priority in the build and on the site).'}, 'strings': []})
REV = {}
for fn, d in DST.items():
    for r in d['strings']:
        REV.setdefault(r['var'], []).append(r)
n_new = n_upd = n_same = n_kept = 0
seen = set()
for e in exp['edits']:
    v, master = e['var'], e.get('follows') or e['var']
    if not e.get('changed') and v in REV and v not in WHOLE:
        n_kept += 1; continue  # shared label already reviewed: keep the current text
    t = WHOLE.get(v, e['uk'])
    for a, b in FIX.get(master, []):
        if a not in t:
            print('MISS', v, a[:40]); continue
        t = t.replace(a, b); seen.add(master)
    t = gen(terms(t, arnor=True))
    rec = {'var': v, 'en': e['en'], 'uk': t, 'by': BY, 'date': DATE, 'file': FILE}
    if v in REV:
        for r in REV[v]:
            if r['uk'] == t: n_same += 1
            else: r.update(rec); n_upd += 1
    else:
        DST['Arnor_reviewed.json']['strings'].append(rec); REV[v] = [rec]; n_new += 1
for fn, d in DST.items():
    json.dump(d, open(F + fn, 'w', encoding='utf-8', newline=NL), ensure_ascii=False, indent=1)
print('new', n_new, 'updated', n_upd, 'same', n_same, 'kept reviewed', n_kept, 'fixes unused', set(FIX) - seen)

# global term pass over every UA source
FIELDS = ('uk', 'uk_ai', 'sergii')
changed = {}
for p in glob.glob(R + '**/*.json', recursive=True):
    raw = open(p, 'rb').read()
    try:
        d = json.loads(raw.decode('utf-8'))
    except Exception:
        continue
    cnt = [0]
    arnor = os.path.basename(p).startswith('Arnor') or 'Menu_tooltips' in p

    def walk(n):
        if isinstance(n, dict):
            for k in FIELDS:
                if isinstance(n.get(k), str):
                    new = terms(n[k], arnor and 'LackObservato' in str(n.get('var', '')) or arnor and os.path.basename(p).startswith('Arnor'))
                    if new != n[k]:
                        n[k] = new; cnt[0] += 1
            for x in n.values(): walk(x)
        elif isinstance(n, list):
            for x in n: walk(x)
    walk(d)
    if cnt[0]:
        lines = raw.replace(b'\r\n', b'\n').split(b'\n')
        m = re.match(rb'^( +)', lines[1]) if len(lines) > 1 else None
        indent = len(m.group(1)) if m else 1
        json.dump(d, open(p, 'w', encoding='utf-8', newline='\r\n' if b'\r\n' in raw[:300] else '\n'), ensure_ascii=False, indent=indent)
        changed[os.path.relpath(p, R)] = cnt[0]
print('term pass:', changed)
