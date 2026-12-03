"""Import the RotK proofread from /review/rotk/ (export 2026-11-23): missions 1-3 only -> AoR_UK_WIP/RoTK/00{1,2,3}_*.json
field «uk» (+ status «вичитано»). User answers: 1А «майстре гобіте», 2 «юначе» instead of «пане», 4 only missions 1-3
(ability tooltips not touched: proofread before). Plus typo fixes."""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'review_rotk2', 'RotK_review_2.json')
W = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/RoTK/'
FIX = {  # export 2026-11-24 (missions 4, 7, 12, 14); answers 1А 2А 3Б 4Б 5 own 6 own
    'SCRIPT:mgfotr_kod031': [('виконати нашу клятву', 'виконати нашу присягу')],
    'SCRIPT:mgfotr_gimli113': [('Барук Казад! (Дворфійські сокири!)', 'Барук-Кхазад!')],
    'SCRIPT:mgfotr_witchking015': [('Я досяг досконалості!', 'Я тут владарюю!')],
    'SCRIPT:mgfotr_aragorn253': [('Чим вам схилятися?', 'Чи це вам треба схилятися?')],
    'SCRIPT:CINE_2011B': [('титул якого варті', 'титул, якого варті')],
    'SCRIPT:mgfotr_sam194': [('пане Фродо', 'містере Фродо')],
    'SCRIPT:mgfotr_burodapan003': [('абміції', 'амбіції')],
    'SCRIPT:mgfotr_frodo110': [('дядьяку', 'дядьку')],
    'SCRIPT:mgfotr_aragorn383': [('Твій настанови', 'Твої настанови')],
    'SCRIPT:mgfotr_corsair044': [('по дорослому', 'по-дорослому')],
    'SCRIPT:mgfotr_halbarad041': [('Аннуміноса', 'Аннумінаса')],
    'SCRIPT:mgfotr_cassimir005': [('кров заходу', 'кров Заходу')],
    'CONTROLBAR:ToolTipBuildHaradUmbarBoatswain': [('Ефективний проти: мечники й пікінери', 'Ефективний проти мечників і пікінерів')],
    'CONTROLBAR:ToolTipBuildHaradUmbarDeckguardHorde': [('Ефективні проти: кавалерія й герої', 'Ефективні проти кавалерії та героїв')],
    'SCRIPT:mgfotr_aragorn381': [('аллен(', 'аллен (')],
    'SCRIPT:mgfotr_pelargirofficer010': [('це те що вони', 'це те, що вони')],
    'SCRIPT:mgfotr_aragorn371': [('місце щоб', 'місце, щоб')],
    'SCRIPT:mgfotr_aragorn396': [('тоді коли', 'тоді, коли')],
}


def clean(t):
    t = t.replace('\u2019', "'").replace('\u02bc', "'")
    return re.sub(r'(?<=\S) {2,}(?=\S)', ' ', t)


edits = {e['var']: e for e in json.load(open(SRC, encoding='utf-8'))['edits'] if e['mission'][:3] in ('004', '007', '012', '014')}
n = 0
for fp in [W + f'{n}_AoR_RoTK_UA.json' for n in ('004', '007', '012', '014')]:
    raw = open(fp, 'rb').read()
    d = json.loads(raw.decode('utf-8'))
    for r in d['strings']:
        e = edits.get(r['var'])
        if not e:
            continue
        t = e['uk']
        for a, b in FIX.get(r['var'], []):
            assert a in t, (r['var'], a)
            t = t.replace(a, b)
        r['uk'] = clean(t)
        r['status'] = 'вичитано'
        n += 1
    indent = 1 if raw.replace(b'\r\n', b'\n').split(b'\n')[1].startswith(b' "') else 2
    json.dump(d, open(fp, 'w', encoding='utf-8', newline='\r\n' if b'\r\n' in raw[:200] else '\n'), ensure_ascii=False, indent=indent)
print('imported', n, 'of', len(edits))
