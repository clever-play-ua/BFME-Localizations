# exec'd from make_site.py: site/review/missed/ - proofreading page for the labels that never reached the faction pages
# (AoR_UK_WIP/Factions/Missed_AI_drafts.json, 2026-11-29). Same UI as /review/rotk/: EN | UA editable | ✓, grouped,
# saved in localStorage, «Export JSON» -> {exported, edits: [{var, group, en, uk, reviewed}]}. Rows already proofread
# (in Factions/*_reviewed.json) are not listed.
import glob, json as _jm
_mp = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/AoR_UK_WIP/Factions/'
_mdone = set()
for _f in glob.glob(_mp + '*_reviewed.json'):
    _mdone.update(r['var'] for r in _jm.load(open(_f, encoding='utf-8'))['strings'])
_mrows = [{'v': s['var'], 'm': s['group'], 'en': s['en'], 'uk': s.get('uk') or s['uk_ai'], 'n': s.get('factions', '')}
          for s in _jm.load(open(_mp + 'Missed_AI_drafts.json', encoding='utf-8'))['strings'] if s['var'] not in _mdone]
_src = open(os.path.join(SITE, 'review', 'rotk', 'index.html'), encoding='utf-8').read()
_head, _rest = _src.split('<script>const R=', 1)
_js = _rest.split(';', 1)[1]  # everything after the rows array
_mpage = (_head.replace('<title>Вичитка RotK</title>', '<title>Вичитка: пропущені рядки</title>')
         .replace('<b>Вичитка «Повернення Короля»</b>', '<b>Вичитка: рядки, яких не було на сторінках фракцій</b>')
         .replace('<div id="list"><h2>Усі 14 завдань кампанії «Повернення Короля» вичитано. Дякуємо!</h2></div>', '<div id="list"></div>')
         + '<script>const R=' + _jm.dumps(_mrows, ensure_ascii=False) + ';' + _js)
_mpage = (_mpage.replace("const K='rotk-review-v1'", "const K='missed-review-v1'")
         .replace("mission:x.m", "group:x.m,factions:x.n")
         .replace("'RotK_review_'", "'AoR_UA_missed_'"))
os.makedirs(os.path.join(SITE, 'review', 'missed'), exist_ok=True)
open(os.path.join(SITE, 'review', 'missed', 'index.html'), 'w', encoding='utf-8').write(_mpage)
print('review missed:', len(_mrows), 'rows')
