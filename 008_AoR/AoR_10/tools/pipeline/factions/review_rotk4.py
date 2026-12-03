"""Import the RotK proofread from /review/rotk/ (export 2026-11-26): missions 9, 10, 11, 13 (the last ones) ->
AoR_UK_WIP/RoTK/0{09,10,11,13}_*.json field «uk» + status «вичитано» on every row of a proofread mission.
Answers: 1А 2Б 3Б 4Б 5Б 6А 7А 8А 9Б 10А 11Б 12Б 13Б 14Б. Plus typo fixes; a trailing space of the English
(counters the game appends a number to) is kept."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rotk_reviewed import REVIEWED_MISSIONS  # noqa: E402
SRC = os.path.join(HERE, '..', 'review_rotk4', 'RotK_review_4.json')
W = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/RoTK/'
NEW = ('009', '010', '011', '013')
FIX = {
    'SCRIPT:mgfotr_tauriel027': [('відкшукати', 'відшукати')],
    'SCRIPT:mgfotr_tauriel002': [('взолікати', 'зволікати')],
    'SCRIPT:mgfotr_saenathra001': [('Опирайтеься', 'Опирайтеся')],
    'SCRIPT:mgfotr_tauriel017': [('…', '...')],
    'SCRIPT:mgfotr_tauriel018': [('…', '...')],
    'SCRIPT:mgfotr_tauriel047': [('коріння...обличчя', 'коріння... обличчя')],
    'SCRIPT:mgfotr_thranduil022': [('Рушайте до їхнього табору, викорінимо', 'Рушаймо до їхнього табору й викорінимо')],
    'SCRIPT:ObjectiveHint02_BODE': [('городян містян', 'містян')],
    'SCRIPT:Objective05_BODE': [('Бич Дорвініону', 'Бича Дорвініону')],
    'SCRIPT:mgfotr_brand012': [('нас..', 'нас...')],
    'SCRIPT:mgrotk_bardII049': [('Мій пане Залізностопе', 'Мій володарю Залізностопе')],
    'SCRIPT:mgfotr_hobbit031': [('Вітаємо, панове!', 'Вітаємо, друзі!')],
    'SCRIPT:mgfotr_khamul001': [('Гадаєш, цей ліс підвладний тобі?', 'Гадаєте, цей ліс підвладний вам?')],
    'SCRIPT:mgfotr_radagast011': [('Є та, хто має.', 'Є та, хто має таку силу.')],
    'SCRIPT:mgfotr_haldir008': [('Навіть без свого персня Сауронові його орди зрештою нас усіх знищать',
                                 'Навіть без Персня орди Саурона зрештою знищать нас усіх')],
    'SCRIPT:mgfotr_aragorn197': [('коли доба людей завалиться', 'коли настане кінець доби людей')],
    'CONTROLBAR:ToolTipDurinsChosenBODE': [('ґномські загони', 'дворфійські загони')],
    'SCRIPT:mgfotr_gimli110': [('покороче', 'покоротше')],
    'SCRIPT:mgfotr_mouth023': [('проти вартових', 'проти моїх вартових')],
    'CONTROLBAR:ToolTipDoorWardenImpenetrableWall': [('сек. Вартові брами', 'сек. вартові брами')],
    'CONTROLBAR:ToolTipGreyCompanyHunt_BG': [('Загону та дунедайн', 'Загону та дунедайнів')],
    'SCRIPT:Objective05_Scouring': [('трудової Ями', 'Робітної Ями')],
    'SCRIPT:mgfotr_gdinkeep001': [('Пане Беґінз', 'Містере Беґінз')],
    'SCRIPT:NEWRULE01': [('Правила що проголошені', 'Правила, проголошені')],
    'SCRIPT:mgfotr_ruffian041': [('Шеф нам', 'Ватажок нам')],
    'SCRIPT:mgfotr_saruman063': [('жалюгідний пес!', 'жалюгідний псе!')],
    'SCRIPT:mgfotr_saruman064': [('жалюгідний пес!', 'жалюгідний псе!')],
    'SCRIPT:mgfotr_ruffian016': [('напіврослків', 'напівросликів')],
    'SCRIPT:mgfotr_ruffian013': [('напіврослків', 'напівросликів')],
    'SCRIPT:WormTaunt01': [('Беріть їх, босе', 'Бери їх, босе')],
    'SCRIPT:mgfotr_ruffian010': [('Давай! Відкиньте', 'Давайте! Відкиньте')],
}


def clean(t):
    t = t.replace('\u2019', "'").replace('\u02bc', "'")
    return re.sub(r'(?<=\S) {2,}(?=\S)', ' ', t)


edits = {e['var']: e for e in json.load(open(SRC, encoding='utf-8'))['edits'] if e['mission'][:3] in NEW}
used, n, marked = set(), 0, 0
for m in REVIEWED_MISSIONS:
    fp = W + f'{m}_AoR_RoTK_UA.json'
    raw = open(fp, 'rb').read()
    d = json.loads(raw.decode('utf-8'))
    for r in d['strings']:
        e = edits.get(r['var'])
        if e and m in NEW:
            t = e['uk']
            for a, b in FIX.get(r['var'], []):
                assert a in t, (r['var'], a)
                t = t.replace(a, b)
            t = clean(t)
            if (r.get('en') or '').endswith(' ') and not t.endswith(' '):
                t += ' '
            r['uk'] = t
            used.add(r['var'])
            n += 1
        if (r.get('en') or '').strip() and r.get('status') != 'вичитано':
            r['status'] = 'вичитано'
            marked += 1
    indent = 1 if raw.replace(b'\r\n', b'\n').split(b'\n')[1].startswith(b' "') else 2
    json.dump(d, open(fp, 'w', encoding='utf-8', newline='\r\n' if b'\r\n' in raw[:200] else '\n'), ensure_ascii=False, indent=indent)
assert set(FIX) <= used, set(FIX) - used
print('imported', n, 'of', len(edits), '; status set on', marked, 'rows')
