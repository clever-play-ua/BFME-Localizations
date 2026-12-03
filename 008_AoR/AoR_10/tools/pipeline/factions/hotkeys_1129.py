"""2026-11-29: hero recruit button titles = CONTROLBAR:GenericRecruitHero «Recruit %s» + the hero's Hotkey label
(Object ... Hotkey = CONTROLBAR:<Hero>Hotkey). 218 of 254 Hotkey labels were English in every faction (never on the
faction pages). Names come from the already translated OBJECT names with the same English text; the rest by hand.
Written to Factions/Heroes_AI_drafts.json (shipped)."""
import json, re, sys, collections
sys.path.insert(0, 'C:/Users/UserM/AppData/Local/Temp/claude/0c21dfaba1864a76/8041d2bf-1c5c-4b32-bcfe-01d2dfcf4d39/scratchpad')
import csfread
B = 'C:/Users/UserM/Documents/GitHub/BFME-Localizations/008_AoR/'
d = csfread.read(B + 'AoR_10_UK/lotr.csf')
s = json.load(open(B + 'AoR_10/strings.json', encoding='utf-8')); s = s if isinstance(s, list) else s['strings']
EN = {r['var']: r['en'] for r in s}
cy = lambda x: bool(re.search('[а-яіїєґ]', x or '', re.I))
MAN = {'Captain': 'Капітан', 'Elegost': 'Елеґост', 'Fellbeast': 'Крилатий жах', 'King Thranduil': 'Король Трандуїл',
       'Smaug the Magnificent': 'Смоґ Величний', 'Arwen': 'Арвен', 'Círdan': 'Кірдан', 'Arveleg': 'Арвелеґ', 'Argeleb': 'Арґелеб',
       'Morgomir': 'Морґомір', 'Hwaldar': 'Гвалдар', 'Rogash': 'Роґаш', 'Karsh': 'Карш', 'Khamûl the Easterling': 'Хамул Істерлінґ',
       'Akhôrahil': 'Ахорагіл', 'The Real Azog': 'Справжній Азоґ', 'Azog': 'Азоґ', 'The Witch-king': 'Король-чаклун',
       'King Brand, King of Dale': 'Король Бранд, король Дейла', 'Thrór': 'Трор', 'Bolg': 'Болґ', 'Imrahil': 'Імрагіль',
       'Radagast the Brown': 'Радаґаст Бурий', 'Balchar Fragarach': 'Балхар Фраґарах', 'Gildor': 'Ґілдор',
       'Lord Dáin Ironfoot': 'Володар Дайн Залізностоп', 'Lord Hirluin': 'Лорд Гірлуїн', 'Hurin of the Keys': 'Гурін Ключник',
       'Erland of Brandford': 'Ерланд із Брендфорда', 'Arathorn': 'Араторн', 'Amroth': 'Амрот', 'King Oropher': 'Король Орофер',
       'Hadhod the Dwarf': 'Дворф Гадгод', 'Beorn the Skin-changer': 'Беорн Перевертень',
       'The Golden King of Abrakhân': 'Золотий король Абрахану', 'Rómestámo the Blue': 'Роместамо Синій',
       'Morinehtar the Blue': 'Моринегтар Синій', 'Arvedui, King of Arthedain': 'Арведуї, король Артедайну',
       'Aranarth, Prince of Arthedain': 'Аранарт, принц Артедайну', 'The Treasonous Champion': 'Зрадливий чемпіон',
       'Frodo Baggins': 'Фродо Беґінз', 'Lothíriel': 'Лотіріель', 'Amrothos': 'Амротос', 'Erchirion': 'Ерхіріон', 'Elphir': 'Елфір'}
by = collections.defaultdict(collections.Counter)
for k, e in EN.items():
    u = d.get(k)
    if u and cy(u) and k.startswith('OBJECT:'):
        by[e.strip()][u.strip()] += 1
out = {}
for k, v in d.items():
    if not re.search(r'(?i)hot ?key', k) or cy(v) or k == 'CONTROLBAR:GandalfNewMountCampaignNoHotkey':
        continue
    hk = re.search(r'\(&(\w)\)', v) or re.search(r'&(\w)', v)
    name = re.sub(r'\s*\(&\w\)', '', v).replace('&', '').strip()
    ua = MAN.get(name) or (by[name].most_common(1)[0][0] if by.get(name) else None)
    assert ua, name
    out[k] = (v, ua + (f' (&{hk.group(1).upper()})' if hk else ''))
p = B + 'AoR_UK_WIP/Factions/Heroes_AI_drafts.json'
dd = json.load(open(p, encoding='utf-8')); have = {r['var']: r for r in dd['strings']}
for k, (e, u) in out.items():
    rec = {'var': k, 'en': e, 'uk_ai': u}
    if k in have: have[k].update(rec)
    else: dd['strings'].append(rec)
json.dump(dd, open(p, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(len(out), 'hotkey labels ->', p)
