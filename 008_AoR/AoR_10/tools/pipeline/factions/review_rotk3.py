"""Import the RotK proofread from /review/rotk/ (export 2026-11-25): missions 5, 6, 8 -> AoR_UK_WIP/RoTK/00{5,6,8}_*.json
field «uk» + status «вичитано». The 3 rows left unticked are imported too (answer 1А); every row of a fully proofread
mission (rotk_reviewed.REVIEWED_MISSIONS) gets status «вичитано». Answers: 1А 2А 3А 4А 5Б 6Б 7Б 8Б 9А 10А 11Б 12А 13Б."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rotk_reviewed import REVIEWED_MISSIONS  # noqa: E402
SRC = os.path.join(HERE, '..', 'review_rotk3', 'RotK_review_3.json')
W = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/RoTK/'
FIX = {
    'SCRIPT:mgfotr_gandalf332': [('наковальня, на якому', 'наковальня, на якій')],
    'SCRIPT:mgfotr_gandalf375': [('чиомось', 'чимось')],
    'SCRIPT:mgfotr_gandalf373': [('доки їм не', 'доки їх не')],
    'SCRIPT:mgfotr_gondorsoldier032': [('Нам треба допомога!', 'Нам потрібна допомога!')],
    'SCRIPT:mgfotr_gandalf349': [('Лучники,терміново', 'Лучники, терміново')],
    'SCRIPT:Hint_Setup_Army': [('місто: Виведіть', 'місто: виведіть')],
    'SCRIPT:mgfotr_duinhir001': [('показати чого', 'показати, чого')],
    'SCRIPT:mgfotr_gandalf334': [('Цілимося точно', 'Цільтеся точно')],
    'SCRIPT:mgfotr_orc004': [('Босс', 'Бос')],
    'SCRIPT:mgfotr_orc005': [('босс', 'бос')],
    'SCRIPT:mgfotr_gorbag017': [('зрадливила собака', 'зрадливий пес')],
    'SCRIPT:Objective04_Shelob': [("Проб'ється", 'Пробийтеся')],
    'SCRIPT:mgfotr_gorbag045': [('і не хочу щоб ніхто не вдарив мені в спину', 'і не хочу, щоб мені вдарили в спину')],
    'SCRIPT:mgfotr_orc026': [('либідка', 'лебідка')],
    'SCRIPT:mgfotr_orc027a': [('либідка', 'лебідка')],
    'SCRIPT:mgfotr_gorbag043': [('Рухайтесь, нагору!', 'Рухайтеся нагору!')],
    'SCRIPT:mgfotr_sam172': [('"Жало"', '«Жало»')],
    'SCRIPT:mgfotr_sam170': [('це те що', 'це те, що')],
    'SCRIPT:mgfotr_uruk042': [('мала недоросля', 'мале недоросля')],
    'SCRIPT:mgfotr_eomer044': [('Вбиайте', 'Вбийте')],
    'SCRIPT:mgfotr_eomer046': [('Дунгере бився', 'Дунгер бився')],
    'SCRIPT:mgfotr_gondorsoldier036': [('Вона  жива', 'Вона ще жива')],
    'SCRIPT:mgfotr_aragorn247': [('притензій', 'претензій')],
    'SCRIPT:mgfotr_gandalf429': [('Ґандальф', 'Ґендальф')],
    'CONTROLBAR:PelennorRohirrimAimForEyesToolTip': [('рогіррімів', 'рогіримів')],
}


def clean(t):
    t = t.replace('\u2019', "'").replace('\u02bc', "'")
    return re.sub(r'(?<=\S) {2,}(?=\S)', ' ', t)


uk = json.load(open(SRC, encoding='utf-8'))['uk']
used, n, marked = set(), 0, 0
for m in REVIEWED_MISSIONS:
    fp = W + f'{m}_AoR_RoTK_UA.json'
    raw = open(fp, 'rb').read()
    d = json.loads(raw.decode('utf-8'))
    for r in d['strings']:
        t = uk.get(r['var'])
        if t is not None and m in ('005', '006', '008'):
            for a, b in FIX.get(r['var'], []):
                assert a in t, (r['var'], a)
                t = t.replace(a, b)
            r['uk'] = clean(t)
            used.add(r['var'])
            n += 1
        if (r.get('en') or '').strip() and r.get('status') != 'вичитано':
            r['status'] = 'вичитано'
            marked += 1
    indent = 1 if raw.replace(b'\r\n', b'\n').split(b'\n')[1].startswith(b' "') else 2
    json.dump(d, open(fp, 'w', encoding='utf-8', newline='\r\n' if b'\r\n' in raw[:200] else '\n'), ensure_ascii=False, indent=indent)
assert set(FIX) <= used, set(FIX) - used
print('imported', n, 'of', len(uk), '; status set on', marked, 'rows')
