"""2026-11-29: skirmish build-menu labels that stayed English (seen in game: «Build Fortress (I)» of Woodland Realm /
Lothlorien builders). WotR-mode, Dale / Dol Amroth / Rhûn / Ruffian, *_Disabled and LORE-STRING placeholders left out."""
import json, sys
sys.path.insert(0, 'C:/Users/UserM/AppData/Local/Temp/claude/0c21dfaba1864a76/8041d2bf-1c5c-4b32-bcfe-01d2dfcf4d39/scratchpad')
import csfread
B = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/'
en = csfread.read(B + 'AoR_10_UK/lotr.csf')
N = '\n'
T = {'Elves': {
    'CONTROLBAR:ConstructElvenFortress': 'Фортеця (&I)',
    'CONTROLBAR:ToolTipConstructElvenFortress': 'Найм будівельників та вербування героїв' + N + 'Придбання покращень та прибудова додаткових споруд' + N + 'Збільшує ліміт очок командування на 100 од.',
    'CONTROLBAR:ConstructElvenBarracks': 'Гарнізон ґаладримів (&T)',
    'CONTROLBAR:ToolTipElvenBarracks': 'Тренує піхоту й лучників Лотлоріену',
    'CONTROLBAR:ConstructElvenStable': 'Зелене пасовисько (&V)',
    'CONTROLBAR:ToolTipGreenPasture': 'Тренує кавалерію Лотлоріену',
    'CONTROLBAR:ConstructEregionForge': 'Сховище Золотого лісу (&R)',
    'CONTROLBAR:ToolTipEregionForge': '• Видобуває ресурси •' + N + 'Досліджує покращення загонів Лоріену' + N + 'Збільшує ліміт очок командування на 50 од.'},
 'Arnor': {
    'CONTROLBAR:ConstructHallOfFire': 'Зала Вогню (&T)',
    'CONTROLBAR:ToolTipConstructHallOfFire': 'Третинні казарми' + N + 'Вербує менестрелів Рівенделу' + N + 'Максимум 1 одночасно'}}
for fac, m in T.items():
    p = B + 'AoR_UK_WIP/Factions/' + fac + '_AI_drafts.json'
    d = json.load(open(p, encoding='utf-8')); have = {r['var']: r for r in d['strings']}
    for v, u in m.items():
        rec = {'var': v, 'en': en[v], 'uk_ai': u}
        if v in have: have[v].update(rec)
        else: d['strings'].append(rec)
    json.dump(d, open(p, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    print(fac, len(m))
