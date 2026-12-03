"""Import FoLD 2026-11-28 10:52 export, page «Haradwaith» -> Factions/Angmar_reviewed.json (Haradwaith uses the Angmar slot).
The Rivendell page in this export is a stale copy (older texts than the 0.27 import) and is skipped entirely.
Labels shared with other factions are held in HOLD until the user decides (dispute table 11-28).
Then a term pass over the Angmar sources: Зодчий -> Архітектор, бронебивн -> бронебійн, Гарад -> Харад (not Гарондор)."""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'review_fold13', 'AoR_UA_FoLD_2026-11-28-10-52.json')
R = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/'
F = R + 'Factions/'
NL = chr(10)
exp = json.load(open(SRC, encoding='utf-8'))
DATE, BY, FILE = exp['exported'][:10], exp['translator'], 'AoR_UA_FoLD_2026-11-28-10-52.json'
PAGE = 'Haradwaith'

FIX = {
    'CONTROLBAR:ToolTipCaravanBlades': [('з Кханді , обмінюючи', 'з Кхандом, обмінюючи')],
    'CONTROLBAR:ToolTipCaravanArrows': [('з Умбарі , обмінюючи', 'з Умбаром, обмінюючи')],
    'CONTROLBAR:TooltipHaradSentry': [('огляду і виявляє', 'огляду й виявляє')],
}
WHOLE = {  # dispute table 11-28: 6А, 7Б
    'CONTROLBAR:HewerofRanks': 'Трощитель лав (&V)',
    'CONTROLBAR:TooltipPutridTalons': 'Після активації падальники отруюють ворогів своїми атаками, завдаючи їм періодичних пошкоджень протягом 15 сек.' + NL + 'Клікніть, щоб активувати',
}
HOLD = {'OBJECT:IsengardFortressDescription'}  # 1А: shared with Isengard/Dwarves, keep «будівельників»
TERMS = [('Зодчий', 'Архітектор'), ('Зодчого', 'Архітектора'), ('зодчих', 'архітекторів'), ('Зодчих', 'Архітекторів'),
         ('бронебивн', 'бронебійн'), ('Ближній Гарад', 'Ближній Харад'), ('Ближнього Гараду', 'Ближнього Хараду'),
         ('мумаків Гараду', 'мумаків Хараду'),
         # dispute table 11-28
         ('Дає змогу купляти', 'Дає змогу купувати'),  # 3А
         ('Дає змогу кожному загону придбати покращення «Крижані стріли»', 'Дає змогу купувати для кожного загону покращення «Крижані стріли»'),
         ('Підкорення: магуди', 'Підкорення: Магуди'),  # 4Б
         ('Торгівля: шовкові стяги', 'Торгівля: Шовкові стяги'), ('Торгівля: сталеві клинки', 'Торгівля: Сталеві клинки'),  # 5Б
         ('Торгівля: бронзові кіраси', 'Торгівля: Бронзові кіраси'),
         ('Коли дія «Проклятий бастіон» закінчується, усіх ворогів поблизу помірно відкидає',
          'Коли дія «Проклятого бастіону» закінчується, усіх ворогів поблизу трохи відкидає'),  # 8А + «трохи»
         ('Потрібна Умбарська цитадель, рівень 3' + NL + 'Ефективні проти: піхота',
          'Необхідно: Умбарська цитадель 3 рівня' + NL + 'Ефективні проти піхоти'),  # 10А
         ('Потрібні Умбарська цитадель, рівень 3, і Буродапан' + NL + 'Ефективні проти: кавалерія й герої',
          'Необхідно: Умбарська цитадель 3 рівня й Буродапан' + NL + 'Ефективні проти кавалерії та героїв'),
         ('Потрібно Святилище Зіґура, рівень 2' + NL + 'Ефективні проти героїв', 'Необхідно: Святилище Зіґура 2 рівня' + NL + 'Ефективні проти героїв'),
         ('Мисливці пропитують дротики отрутою Володарки сутінків: Завдяки чому протягом', 'Мисливці змащують дротики отрутою Володарки сутінків, тож протягом'),  # 11Б
         ('Мисливці пропитують дротики в отрутою червоного змія', 'Мисливці змащують дротики отрутою червоного змія'),
         ('Ефект триває протягом', 'Ефект триває'),  # 12А
         ('Не діє на героїв і істот(чудовиськ)', 'Не діє на героїв та чудовиськ'), ('крім героїв і чудовиськ', 'крім героїв та чудовиськ'),  # 13Б
         ('стають спеціалістами по силі', 'стають фахівцями з сили'),  # 14Б
         ('Дає змогу спеціалізуватися на силі «Дух Зіґура»', 'Культисти стають фахівцями з сили «Дух Зіґура»'),
         ('Завбільшки з споруду', 'Завбільшки зі споруду'),  # 15В
         ('Патріарх карадд виє,', 'Патріарх карадд кричить,'),  # 16А
         ]


def gen(t):
    t = t.replace('’', "'").replace('ʼ', "'")
    t = re.sub(r'(?<=,)(?=\S)', ' ', t)
    t = re.sub(r'[ \t]+(?=,)', '', t)
    t = re.sub(r'\(&([a-z])\)', lambda m: f'(&{m[1].upper()})', t)
    t = re.sub(r'[ \t]{2,}', ' ', t)
    t = re.sub(r'[ \t]+(?=\n|$)', '', t)
    t = re.sub(r'(?<=\n)[ \t]+', '', t)
    return t.strip()


def terms(t):
    for a, b in TERMS:
        t = t.replace(a, b)
    return t


if __name__ == '__main__':
    DST = {os.path.basename(p): json.load(open(p, encoding='utf-8')) for p in sorted(glob.glob(F + '*_reviewed.json'))}
    DST.setdefault('Angmar_reviewed.json', {'meta': {'faction': 'Angmar', 'page': 'Haradwaith',
        'note': 'Community proofread lines (highest priority in the build and on the site).'}, 'strings': []})
    REV = {}
    for fn, d in DST.items():
        for r in d['strings']:
            REV.setdefault(r['var'], []).append(r)
    n_new = n_upd = n_same = n_kept = n_hold = 0
    seen = set()
    for e in exp['edits']:
        if e['page'] != PAGE:
            continue
        v, master = e['var'], e.get('follows') or e['var']
        if v in HOLD or master in HOLD:
            n_hold += 1; continue
        if not e.get('changed') and v in REV and v not in WHOLE:
            n_kept += 1; continue
        t = WHOLE.get(v, e['uk'])
        for a, b in FIX.get(master, []):
            if a not in t:
                print('MISS', v, a[:40]); continue
            t = t.replace(a, b); seen.add(master)
        t = terms(gen(terms(t)))
        rec = {'var': v, 'en': e['en'], 'uk': t, 'by': BY, 'date': DATE, 'file': FILE}
        if v in REV:
            for r in REV[v]:
                if r['uk'] == t: n_same += 1
                else: r.update(rec); n_upd += 1
        else:
            DST['Angmar_reviewed.json']['strings'].append(rec); REV[v] = [rec]; n_new += 1
    for fn, d in DST.items():
        json.dump(d, open(F + fn, 'w', encoding='utf-8', newline=NL), ensure_ascii=False, indent=1)
    print('new', n_new, 'updated', n_upd, 'same', n_same, 'kept reviewed', n_kept, 'held', n_hold, 'fixes unused', set(FIX) - seen)

    changed = {}
    for p in glob.glob(F + 'Angmar_*.json'):
        if p.endswith('vars.json'):
            continue
        raw = open(p, 'rb').read()
        d = json.loads(raw.decode('utf-8'))
        cnt = [0]

        def walk(n):
            if isinstance(n, dict):
                for k in ('uk', 'uk_ai', 'sergii'):
                    if isinstance(n.get(k), str):
                        new = terms(n[k])
                        if new != n[k]:
                            n[k] = new; cnt[0] += 1
                for x in n.values(): walk(x)
            elif isinstance(n, list):
                for x in n: walk(x)
        walk(d)
        if cnt[0]:
            lines = raw.replace(b'\r\n', b'\n').split(b'\n')
            m = re.match(rb'^( +)', lines[1]) if len(lines) > 1 else None
            json.dump(d, open(p, 'w', encoding='utf-8', newline='\r\n' if b'\r\n' in raw[:300] else '\n'),
                      ensure_ascii=False, indent=len(m.group(1)) if m else 1)
            changed[os.path.basename(p)] = cnt[0]
    print('term pass:', changed)
