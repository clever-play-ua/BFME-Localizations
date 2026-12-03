"""Import FoLD 2026-11-29 10:52 export, page «Woodland Realm» -> Factions/Mirkwood_reviewed.json (Mirkwood = Woodland Realm).
Rivendell / Haradwaith pages in this export are stale copies and are skipped. Dispute table 11-29: 1А «• Видобуває ресурси •»
in EVERY faction (the ✚ the editor typed is not in Albertus_Medium), 1а Beorning Lodge «• Видобуває багато ресурсів •»,
2Б 3Б 4Б 5Б 6А 7Б 8А 9А 10А, 11Б «Бурий» (also Rivendell), 12А «беорнінґ» everywhere. Plus typo fixes.
Then term passes: Mirkwood sources (льоху -> підземелля, палацова варта -> варта палацу) and every UA source (rest)."""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'review_fold14', 'AoR_UA_FoLD_2026-11-29-10-52.json')
R = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/'
F = R + 'Factions/'
NL = chr(10)
exp = json.load(open(SRC, encoding='utf-8'))
DATE, BY, FILE = exp['exported'][:10], exp['translator'], 'AoR_UA_FoLD_2026-11-29-10-52.json'
PAGE = 'Woodland Realm'
BEORN = {'CONTROLBAR:ToolTipMirkwoodBeorningCabin', 'OBJECT:MirkwoodBeorningCabinDescription'}

FIX = {
    'CONTROLBAR:MirkwoodHeroicStatueBuild': [('Загони поряд отримують +25%', 'Загони поряд отримують бонус +25%')],
    'CONTROLBAR:ToolTipConstructArnorSentryTower': [('загін лучників щоб', 'загін лучників, щоб')],
    'CONTROLBAR:ToolTipBuildMirkwoodBatteringRam': [('стіни і споруди', 'стіни й споруди')],
    'CONTROLBAR:ToolTipBuildMirkwoodBallista': [('з віддстані', 'з відстані')],  # 3Б
    'CONTROLBAR:ToolTipBuildWoodmenDruidsHorde': [('Ефективні з точки зору посилення союзних загонів', 'Посилюють союзні загони')],  # 4Б
    'CONTROLBAR:ToolTipPurchaseUpgradePotionofPotency': [('зцілєю', 'зцілює')],
    'CONTROLBAR:ToolTipBuildBeorningBerserker': [('бойовою вдачею, і суворістю', 'бойовою вдачею й суворістю')],
    'CONTROLBAR:ToolTipBuildMirkwoodSpearHorde': [('ближче і просто', 'ближче й просто')],
    'CONTROLBAR:ToolTipBuildGreenwoodSlayerHorde': [('крізь лави ворожі лави.', 'крізь ворожі лави.')],
    'CONTROLBAR:ToolTipBuildGreenwoodArcherHorde': [(  # 6А
        'Лучників війська Трандуїла з потужними довгими луками й сагайдаками, повними зазубрених стріл, ці воїни довели своє мистецтво стрільби до смертоносної досконалості.',
        'Лучники війська Трандуїла, озброєні потужними довгими луками й сагайдаками, повними зазубрених стріл, довели своє мистецтво стрільби до смертоносної досконалості.')],
    'CONTROLBAR:ToolTipHuntingSnare': [('нейтральних істот(варґи,тролі і т.д.)', 'нейтральних істот (варґів, тролів тощо)')],  # 8А
    'CONTROLBAR:MirkwoodGalionRecruit': [('він зається добре', 'він знається добре')],
    'CONTROLBAR:ToolTipGalionDorwinionRed': [('втрачають -25% броні', 'втрачають 25% броні')],  # 9А
    'CONTROLBAR:ToolTipFerenCommander': [('— Додатково ще', '— додатково ще')],
    'CONTROLBAR:ToolTipFerenSoundAlarm': [  # 10А
        ('— вони 15 сек. ЗБІЛЬШУЮТЬ швидкість руху на 25%', '— їхня швидкість руху на 15 сек. ЗБІЛЬШУЄТЬСЯ на 25%'),
        ('— вони 15 сек. ЗНИЖУЮТЬ швидкість руху на 25%', '— їхня швидкість руху на 15 сек. ЗНИЖУЄТЬСЯ на 25%')],
    'CONTROLBAR:ToolTipRadagastAiwendil': [('прогятом', 'протягом')],
    'CONTROLBAR:ToolTipSpecialPowerRenownedWarrior': [('+50% до пошкоджень, та на 25%', '+50% до пошкоджень та на 25%')],
}
LOCAL = [('льоху', 'підземелля'), ('Палацова варта', 'Варта палацу'), ('палацову варту', 'варту палацу'),
         ('палацової варти', 'варти палацу'), ('палацовій варті', 'варті палацу')]
GLOBAL = [('Хатини беорнінгів', 'Оселі беорнінґів'), ('Радаґаст Карий', 'Радаґаст Бурий'), ('Карого чарівника', 'Бурого чарівника'),
          ('беорнінг', 'беорнінґ'), ('Беорнінг', 'Беорнінґ')]
RES = re.compile(r'Видобуває ресурси, що ближче стоять інші(?:\\n|\n)[ \t]*ресурсні споруди, то менше ресурсів видобувається\.?')


def res(t, var=''):
    t = RES.sub('• Видобуває ресурси •', t).replace('✚ Видобуває ресурси ✚', '• Видобуває ресурси •')
    if var in BEORN:
        t = t.replace('• Видобуває ресурси •', '• Видобуває багато ресурсів •')
    return t


def gen(t):
    t = t.replace('’', "'").replace('ʼ', "'")
    t = re.sub(r'(?<=,)(?=\S)', ' ', t)
    t = re.sub(r'\(&([a-z])\)', lambda m: f'(&{m[1].upper()})', t)
    t = re.sub(r'[ \t]{2,}', ' ', t)
    t = re.sub(r'[ \t]+(?=\n|$)', '', t)
    t = re.sub(r'(?<=\n)[ \t]+', '', t)
    return t.strip()


def terms(t, local, var=''):
    for a, b in (LOCAL if local else []) + GLOBAL:
        t = t.replace(a, b)
    return res(t, var)


if __name__ == '__main__':
    DST = {os.path.basename(p): json.load(open(p, encoding='utf-8')) for p in sorted(glob.glob(F + '*_reviewed.json'))}
    DST.setdefault('Mirkwood_reviewed.json', {'meta': {'faction': 'Mirkwood', 'page': 'Woodland Realm',
        'note': 'Community proofread lines (highest priority in the build and on the site).'}, 'strings': []})
    REV = {}
    for fn, d in DST.items():
        for r in d['strings']:
            REV.setdefault(r['var'], []).append(r)
    n_new = n_upd = n_same = n_kept = 0
    seen = set()
    for e in exp['edits']:
        if e['page'] != PAGE:
            continue
        v, master = e['var'], e.get('follows') or e['var']
        if not e.get('changed') and v in REV:
            n_kept += 1; continue
        t = e['uk']
        for a, b in FIX.get(master, []):
            if a not in t:
                print('MISS', v, a[:40]); continue
            t = t.replace(a, b); seen.add(master)
        t = terms(gen(terms(t, True, v)), True, v)
        rec = {'var': v, 'en': e['en'], 'uk': t, 'by': BY, 'date': DATE, 'file': FILE}
        if v in REV:
            for r in REV[v]:
                if r['uk'] == t: n_same += 1
                else: r.update(rec); n_upd += 1
        else:
            DST['Mirkwood_reviewed.json']['strings'].append(rec); REV[v] = [rec]; n_new += 1
    for fn, d in DST.items():
        json.dump(d, open(F + fn, 'w', encoding='utf-8', newline=NL), ensure_ascii=False, indent=1)
    print('new', n_new, 'updated', n_upd, 'same', n_same, 'kept reviewed', n_kept, 'fixes unused', set(FIX) - seen)

    changed = {}
    for p in glob.glob(R + '**/*.json', recursive=True):
        if p.endswith('vars.json'):
            continue
        raw = open(p, 'rb').read()
        try:
            d = json.loads(raw.decode('utf-8'))
        except Exception:
            continue
        local = os.path.basename(p).startswith('Mirkwood')
        cnt = [0]

        def walk(n):
            if isinstance(n, dict):
                for k in ('uk', 'uk_ai', 'sergii'):
                    if isinstance(n.get(k), str):
                        new = terms(n[k], local, str(n.get('var', '')))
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
            changed[os.path.relpath(p, R)] = cnt[0]
    print('term pass:', changed)
