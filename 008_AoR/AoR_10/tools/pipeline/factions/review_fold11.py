"""Import FoLD 2026-11-27 09:45 export, page «Lothlorien» only (the other pages in the file are old browser saves of
already imported pages) -> Factions/Elves_reviewed.json (labels reviewed on other pages are updated in their own file).
User answers 11-27: 7Б «списом», 8А «дерево маллорн», 9В «Призив лорілінде», 10Б «Те, що Є/БУЛО/БУДЕ», 11А, 12Б;
1А «Світло Еаренділа» everywhere, 2 «сильванські», 3А «Сховище» everywhere, 4А «мапа», 5А generic tower text for all
factions + «Можна додатково розмістити», 6А «будівельників» (label shared with Gondor). Plus typo fixes.
Also: the spell book tooltip «Дари Лоріену» (RingPowers_Skirmish_strings.json) gets the UA names of Cúthalion/Megilherdir."""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'review_fold11', 'AoR_UA_FoLD_2026-11-27-09-45.json')
R = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/'
F = R + 'Factions/'
NL = chr(10)
exp = json.load(open(SRC, encoding='utf-8'))
DATE, BY, FILE = exp['exported'][:10], exp['translator'], os.path.basename(SRC)
ROW = {}
for p in glob.glob(F + '*_AoR_UA.html'):
    D = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', open(p, encoding='utf-8').read(), re.S).group(1))
    for n in D['nodes']:
        for x in n['rows']:
            if 'ref' not in x:
                ROW.setdefault(x['v'], x)

TOWER = "Оборонна вежа, що стріляє по ворогах, які наближаються" + NL + "Можна додатково розмістити лучників, щоб збільшити пошкодження"
FIX = {
    'CONTROLBAR:ToolTipPurchaseUpgradeElvenFortressEarendilLorien': [('силу(чари)', 'силу')],
    'CONTROLBAR:ToolTipPurchaseUpgradeElvenFortressFlamingMunitions': [('місце на карті:', 'місце мапи:')],
    'CONTROLBAR:ToolTipHandmaidenGoldenWoodGlaive': [('глефою(списом)', 'списом')],
    'OBJECT:GMirrorDescription': [('покращення Лотлоріена', 'покращення Лотлоріену')],
    'CONTROLBAR:ElvenLorienCelebornRecruit': [('з молоду', 'змолоду')],
    'CONTROLBAR:ToolTipConstructTalan': [('маллорнів,що поблизу', 'маллорнів, що поблизу,')],
    'CONTROLBAR:ToolTipPurchaseUpgradeMenFortressBanners': [('вартість лорілінде на 20%', 'вартість будівельників на 20%')],
    'CONTROLBAR:ToolTipEntMootLorien': [],
}
WHOLE = {'OBJECT:GenericSentryTowerDescription': TOWER}
# 8А: «дерево маллорн» in the mallorn tooltips
MALLORN = [('ресурсів дерева маллорна', 'ресурсів дерева маллорн'), ('Перетворює дерево маллорна', 'Перетворює дерево маллорн'),
           ('броню маллорна', 'броню дерева маллорн'), ('ресурсів маллорна', 'ресурсів дерева маллорн')]
GLOBAL = [('Провід Еаренділа', 'Світло Еаренділа'), ('Сільванськ', 'Сильванськ'), ('сільванськ', 'сильванськ'),
          ('Коморі Золотого', 'Сховищі Золотого'), ('Комора Золотого', 'Сховище Золотого'), ('Комори Золотого', 'Сховища Золотого'),
          ('2 велетенських орлів', '2 велетенських орли')] + MALLORN


def gen(t):
    t = t.replace('’', "'").replace('ʼ', "'")
    t = re.sub(r'(?<=,)(?=\S)', ' ', t)
    t = re.sub(r'\(&([a-z])\)', lambda m: f'(&{m[1].upper()})', t)
    t = re.sub(r'[ \t]{2,}', ' ', t)
    t = re.sub(r'[ \t]+(?=\n|$)', '', t)
    t = re.sub(r'(?<=\n)[ \t]+', '', t)
    return t.strip()


DST = {os.path.basename(p): json.load(open(p, encoding='utf-8')) for p in sorted(glob.glob(F + '*_reviewed.json'))}
DST.setdefault('Elves_reviewed.json', {'meta': {'faction': 'Elves',
    'note': 'Community proofread lines (highest priority in the build and on the site).'}, 'strings': []})
REV = {}
for fn, d in DST.items():
    for r in d['strings']:
        REV.setdefault(r['var'], []).append((fn, r))
n_new = n_upd = n_skip = 0
seen = set()


def put(v, en, t):
    global n_new, n_upd, n_skip
    rec = {'var': v, 'en': en, 'uk': t, 'by': BY, 'date': DATE, 'file': FILE}
    if v in REV:
        for _fn, r in REV[v]:  # a label may sit in several *_reviewed.json: keep them all in step
            if r['uk'] == t:
                n_skip += 1
            else:
                r.update(rec); n_upd += 1
    else:
        DST['Elves_reviewed.json']['strings'].append(rec); REV[v] = [('Elves_reviewed.json', rec)]; n_new += 1


for e in exp['edits']:
    if e['page'] != 'Lothlorien':
        continue
    v, master = e['var'], e.get('follows') or e['var']
    t = WHOLE.get(master, e['uk'])
    for a, b in FIX.get(master, []):
        if a not in t:
            print('MISS', v, a[:40]); continue
        t = t.replace(a, b); seen.add(master)
    for a, b in GLOBAL:
        t = t.replace(a, b)
    put(v, e['en'] or ROW.get(v, {}).get('en', ''), gen(t))
for v, t in WHOLE.items():  # the shared tower text, also where the export did not touch it
    for _fn, r in REV.get(v, []):
        r['uk'] = t
for fn, d in DST.items():
    json.dump(d, open(F + fn, 'w', encoding='utf-8', newline=NL), ensure_ascii=False, indent=1)
print('new', n_new, 'updated', n_upd, 'same', n_skip, 'fixes unused', {k for k, x in FIX.items() if x} - seen)

# spell book «Дари Лоріену»: hero ability names were left in English
p = R + 'RingPowers_Skirmish_strings.json'
raw = open(p, 'rb').read(); d = json.loads(raw.decode('utf-8'))
for s in d['strings']:
    if s['var'] == 'CONTROLBAR:ToolTipAmrothKnights':
        for k in ('uk', 'uk_ai'):
            if s.get(k):
                s[k] = s[k].replace('Cúthalion', '«Тугий лук»').replace('Megilherdir', '«Володар меча»')
        print('AmrothKnights:', s['uk'][:200])
indent = 1 if raw.replace(b'\r\n', b'\n').split(b'\n')[1].startswith(b' "') else 2
json.dump(d, open(p, 'w', encoding='utf-8', newline='\r\n' if b'\r\n' in raw[:200] else '\n'), ensure_ascii=False, indent=indent)
