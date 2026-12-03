"""Coverage guard (2026-11-29): labels a player can SEE in skirmish that are still English in the built lotr.csf.

Walks the game data the way the game does, starting from every playable PlayerTemplate (playertemplate.ini):
starting fortress + builder, buildable heroes, spell book / spell store -> CommandSet -> CommandButton -> built /
summoned objects (Object=, OCL ObjectNames, horde members) -> their CommandSets ... and collects every label on the way
(TextLabel / DescriptLabel / PurchasedLabel / ConflictingLabel, object DisplayName / Description / RecruitText /
ReviveText / Hotkey). Anything Latin-only in the csf is reported.

Skipped on purpose: War of the Ring mode (WotR in the label or button name) and developer placeholders
(_Disabled, ForAI, Fake, 'LORE STRING', '??').

usage: python check_visible.py [lotr.csf] [--list out.json]     (run by build_uk_submod.py after the csf is written)
Needs the installed game ini files (AOR_INI). See COVERAGE.md."""
import collections, glob, json, os, re, struct, sys

AOR_INI = 'F:/BFME-AgeoftheRing/aotr/data/ini/'
HERE = os.path.dirname(os.path.abspath(__file__))
FACTIONS = ['Men', 'Rohan', 'Dwarves', 'Elves', 'Arnor', 'Mirkwood', 'Mordor', 'Isengard', 'Wild', 'Guldur', 'Angmar']
SKIP = re.compile(r'(?i)wotr|_disabled|forai|fake|LORE STRING|oioi|\?\?')


def read_csf(path):
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[8:12])[0]; i = 24; out = {}
    for _ in range(n):
        cnt, ln = struct.unpack('<II', b[i + 4:i + 12]); name = b[i + 12:i + 12 + ln].decode('latin1'); i += 12 + ln; val = ''
        for _ in range(cnt):
            tag = b[i:i + 4]; l = struct.unpack('<I', b[i + 4:i + 8])[0]
            val = bytes(~c & 0xff for c in b[i + 8:i + 8 + l * 2]).decode('utf-16-le'); i += 8 + l * 2
            if tag == b'WRTS':
                i += 4 + struct.unpack('<I', b[i:i + 4])[0]
        out[name] = val
    return out


def blocks(pattern, kw):
    out = {}
    for p in glob.glob(pattern, recursive=True):
        t = open(p, encoding='latin1').read()
        for m in re.finditer(r'(?ims)^' + kw + r'\s+(\S+)[^\n]*$(.*?)^End\b', t):
            out.setdefault(m.group(1).lower(), m.group(2))
    return out


def walk():
    """faction -> {label: (kind, source object/button)}"""
    CB = blocks(AOR_INI + 'commandbutton.ini', 'CommandButton')
    CS = blocks(AOR_INI + 'commandset.ini', 'CommandSet')
    OCL = blocks(AOR_INI + 'objectcreationlist.ini', 'ObjectCreationList')
    PT = blocks(AOR_INI + 'playertemplate.ini', 'PlayerTemplate')
    OBJ = {}
    for p in glob.glob(AOR_INI + 'object/**/*.ini', recursive=True) + glob.glob(AOR_INI + 'object/**/*.inc', recursive=True):
        t = open(p, encoding='latin1').read()
        for m in re.finditer(r'(?ims)^(?:Object|ChildObject|ObjectReskin)\s+(\S+)[^\n]*$(.*?)(?=^(?:Object|ChildObject|ObjectReskin)\s+\S|\Z)', t):
            OBJ.setdefault(m.group(1).lower(), m.group(2))
    labs = lambda body, keys: re.findall(r'(?im)^\s*(?:' + keys + r')\s*=\s*([A-Za-z_]+:\S+)', body)
    res = {}
    for f in FACTIONS:
        pt = PT['faction' + f.lower()]
        objs, sets, so, ss, found = collections.deque(), collections.deque(), set(), set(), {}
        for k in ('StartingBuilding', 'StartingUnit0'):
            objs.append(re.search(r'(?im)^\s*' + k + r'\s*=\s*(\S+)', pt).group(1))
        for k in ('BuildableHeroesMP', 'BuildableRingHeroesMP'):
            m = re.search(r'(?im)^\s*' + k + r'\s*=\s*(.+)$', pt)
            if m: objs.extend(m.group(1).split(';')[0].split())
        for k in ('SpellBookMp', 'PurchaseScienceCommandSetMP'):
            m = re.search(r'(?im)^\s*' + k + r'\s*=\s*(\S+)', pt)
            if m: (sets if m.group(1).lower() in CS else objs).append(m.group(1))
        while objs or sets:
            while objs:
                o = objs.popleft().lower()
                if o in so or o not in OBJ: continue
                so.add(o); b = OBJ[o]
                for l in labs(b, 'DisplayName|Description|RecruitText|ReviveText|Hotkey'): found.setdefault(l, ('object', o))
                sets.extend(re.findall(r'(?im)^\s*CommandSet\s*=\s*(\S+)', b))
                for x in re.findall(r'(?im)^\s*(?:SpawnTemplateName|ObjectName|ObjectNames|Template|UnitName|ObjectToSpawn)\s*=\s*([^;\n]+)', b):
                    objs.extend(x.split())
                for x in re.findall(r'(?im)\bOCL\s*=\s*(?:\w+\s+)?(OCL_\w+)', b) + re.findall(r'(?im)^\s*(?:CreationList|OCL)\s*=\s*(\S+)', b):
                    for y in re.findall(r'(?im)ObjectNames?\s*=\s*([^;\n]+)', OCL.get(x.lower(), '')): objs.extend(y.split())
            while sets:
                s = sets.popleft().lower()
                if s in ss or s not in CS: continue
                ss.add(s)
                for c in re.findall(r'(?im)^\s*\d+\s*=\s*(\S+)', CS[s]):
                    b = CB.get(c.lower(), '')
                    for l in labs(b, 'TextLabel|DescriptLabel|PurchasedLabel|ConflictingLabel'): found.setdefault(l, ('button', c))
                    objs.extend(re.findall(r'(?im)^\s*Object\s*=\s*(\S+)', b))
                    sets.extend(re.findall(r'(?im)^\s*CommandSet\s*=\s*(\S+)', b))
        res[f] = found
    return res


def main(csf_path, list_path=None):
    if not os.path.isdir(AOR_INI):
        print('visible check: skipped (no game ini at', AOR_INI + ')'); return
    d = read_csf(csf_path); low = {k.lower(): k for k in d}
    latin = lambda v: not re.search('[а-яіїєґ]', v, re.I) and re.search('[A-Za-z]{3}', v)
    out = {}
    for f, found in walk().items():
        for l, (kind, src) in found.items():
            k = low.get(l.lower())
            if not k or not d[k].strip() or not latin(d[k]) or SKIP.search(l + ' ' + src + ' ' + d[k]):
                continue
            out.setdefault(k, {'en': d[k], 'factions': [], 'source': src})['factions'].append(f)
    print(f'visible check: {len(out)} labels visible in skirmish are still English')
    for k, v in list(out.items())[:20]:
        print('  ENGLISH', k, '|', v['en'][:60].replace('\n', ' / '), '|', ', '.join(v['factions']))
    if list_path:
        json.dump(out, open(list_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    lp = sys.argv[sys.argv.index('--list') + 1] if '--list' in sys.argv else None
    if lp in a: a.remove(lp)
    main(a[0] if a else os.path.join(HERE, '..', '..', 'AoR_10_UK', 'lotr.csf'), lp)
