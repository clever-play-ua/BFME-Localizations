"""2026-11-29: builder recruit buttons/tooltips (Construct*Porter, slot 1 of every fortress) were never on the faction
pages and stayed English in every faction. Add them to <F>_AI_drafts.json (shipped). Also Woodland Realm resource lines:
✚ did not render in game -> «•»; Beorning Lodge really gives 1 resource / 6 s -> «• Видобуває 1 од. ресурсів кожні 6 сек. •» (user 11-29)."""
import json, re, sys
sys.path.insert(0, 'C:/Users/UserM/AppData/Local/Temp/claude/0c21dfaba1864a76/8041d2bf-1c5c-4b32-bcfe-01d2dfcf4d39/scratchpad')
import csfread
B = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/'
en = csfread.read(B + 'AoR_10_UK/lotr.csf')
CASE = {k.lower(): k for k in en}
N, LIM = '\n', 'Максимум 1 одночасно'
T = {
 'Mirkwood': {'CONTROLBAR:ConstructElvenPorter': 'Будівельник (&W)', 'CONTROLBAR:ToolTipConstructElvenPorter': 'Будує споруди',
              'CONTROLBAR:TooltipconstructelvenporterWotR': 'Будує споруди' + N + LIM},
 'Elves': {'CONTROLBAR:ConstructLorilinde': 'Лорілінде (&W)', 'CONTROLBAR:TooltipconstructLorilinde': 'Будує споруди',  # user 11-29: no «Співець дерев»
           'CONTROLBAR:TooltipconstructLorilindeWotR': 'Будує споруди' + N + LIM},
 'Mordor': {'CONTROLBAR:ConstructMordorPorter': 'Будівельник (&W)', 'CONTROLBAR:ToolTipConstructMordorPorter': 'Будує споруди',
            'CONTROLBAR:ToolTipConstructMordorPorterWotR': 'Навчання будівельника' + N + 'Будує споруди' + N + LIM},
 'Isengard': {'CONTROLBAR:ConstructIsengardPorter': 'Будівельник (&W)', 'CONTROLBAR:ToolTipConstructIsengardPorter': 'Будує споруди',
              'CONTROLBAR:ToolTipConstructIsengardPorterWotR': 'Навчання будівельника' + N + 'Будує споруди' + N + LIM,
              'CONTROLBAR:ConstructSharkeyPorter': 'Робітник-напіврослик (&W)', 'OBJECT:SharkeyPorter': 'Робітник-напіврослик',
              'CONTROLBAR:BuildRuffianHobbitWorker': 'Робітник-напіврослик (&W)'},
 'Wild': {'CONTROLBAR:ConstructWildPorter': 'Ґоблін-будівельник (&W)', 'CONTROLBAR:ToolTipConstructWildPorter': 'Будує споруди',
          'CONTROLBAR:ToolTipConstructWildPorterWotR': 'Навчання будівельника' + N + 'Будує споруди' + N + LIM},
 'Dwarves': {'CONTROLBAR:ConstructDwarvenPorter': 'Будівельник (&W)', 'CONTROLBAR:ToolTipConstructDwarvenPorter': 'Будує споруди',
             'CONTROLBAR:ToolTipConstructDwarvenPorterWotR': 'Будує споруди' + N + LIM},
 'Arnor': {'CONTROLBAR:ConstructArnorPorter': 'Будівельник Рівенделу',
           'CONTROLBAR:ToolTipConstructArnorPorter': 'Навчання будівельника Рівенделу' + N + 'Будує споруди' + N + 'Збільшує ліміт очок командування на 100 од.'},
 'Angmar': {'CONTROLBAR:ConstructAngmarPorter': 'Архітектор (&W)', 'CONTROLBAR:ToolTipConstructAngmarPorter': 'Будує споруди',
            'CONTROLBAR:ToolTipConstructAngmarPorterWotR': 'Будує споруди' + N + LIM, 'OBJECT:HaradPorterHorde': 'Архітектор'},
 'Guldur': {'CONTROLBAR:ConstructGuldurPorter': 'Прикута тінь (&W)',
            'CONTROLBAR:ToolTipConstructGuldurPorter': 'Цей безтілесний ельфійський дух може звести споруду, перш ніж зникне' + N + 'Максимум 5 одночасно',
            'CONTROLBAR:ToolTipConstructGuldurPorterWotR': 'Цей безтілесний ельфійський дух може звести споруду, перш ніж зникне' + N + 'Є джерелом Темної присутності' + N + 'Максимум 3 одночасно',
            'CONTROLBAR:ToolTipConstructGuldurPorter_Angmar': 'Цей безтілесний дух дунадана може звести споруду, перш ніж зникне' + N + 'Максимум 5 одночасно'},
 'Men': {'CONTROLBAR:IdleWorker': 'Вільний будівельник', 'CONTROLBAR:IdleWorkerDescription': 'Клікніть, щоб вибрати наступного вільного будівельника.'},
}
F = B + 'AoR_UK_WIP/Factions/'
for fac, m in T.items():
    p = F + fac + '_AI_drafts.json'
    d = json.load(open(p, encoding='utf-8')); have = {r['var']: r for r in d['strings']}
    for v, u in m.items():
        v = CASE[v.lower()]  # the csf label spelling (Tooltipconstructelvenporter)
        rec = {'var': v, 'en': en[v], 'uk_ai': u}
        if v in have: have[v].update(rec)
        else: d['strings'].append(rec)
    json.dump(d, open(p, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    print(fac, len(m))
for fn in ('Mirkwood_reviewed.json', 'Mirkwood_AI_drafts.json'):
    p = F + fn; t = open(p, encoding='utf-8').read()
    t = t.replace('✚ Видобуває багато ресурсів ✚', '• Видобуває 1 од. ресурсів кожні 6 сек. •').replace('✚ Видобуває ресурси ✚', '• Видобуває ресурси •')
    t = t.replace('Хата беорнінґів', 'Оселя беорнінґів')
    open(p, 'w', encoding='utf-8', newline='\n').write(t)
    print(fn, t.count('✚'), t.count('Дає трошки'))
