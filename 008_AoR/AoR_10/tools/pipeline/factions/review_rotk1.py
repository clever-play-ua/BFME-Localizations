"""Import the RotK proofread from /review/rotk/ (export 2026-11-23): missions 1-3 only -> AoR_UK_WIP/RoTK/00{1,2,3}_*.json
field «uk» (+ status «вичитано»). User answers: 1А «майстре гобіте», 2 «юначе» instead of «пане», 4 only missions 1-3
(ability tooltips not touched: proofread before). Plus typo fixes."""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'review_rotk1', 'RotK_review_1.json')
W = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/RoTK/'
FIX = {
    'SCRIPT:mgfotr_sauron011': [('не дасть вам того, з того що ви прагнете', 'не дасть вам того, чого ви прагнете')],
    'SCRIPT:mgfotr_aragorn229': [('І ввін так', 'І він так')],
    'SCRIPT:mgfotr_beregond007': [('але вити можеш', 'але ти можеш'), ('майстер гобіте', 'майстре гобіте')],
    'SCRIPT:mgfotr_celebrimbor022': [('Беріть зброю та йдіть, до мене!', 'Беріть зброю та йдіть до мене!')],
    'SCRIPT:mtcivfruitseller02': [('юний пане', 'юначе')],
    'SCRIPT:mtcivodos01': [('шановний пане', 'юначе')],
}


def clean(t):
    t = t.replace('\u2019', "'").replace('\u02bc', "'")
    return re.sub(r'(?<=\S) {2,}(?=\S)', ' ', t)


edits = {e['var']: e for e in json.load(open(SRC, encoding='utf-8'))['edits'] if e['mission'][:3] in ('001', '002', '003')}
n = 0
for fp in sorted(glob.glob(W + '00[123]_AoR_RoTK_UA.json')):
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
