"""Interface languages of Easy CSF Editor.  T[lang][key] -> text,  LANG_NAMES = [(code, name shown), ...].
The texts live in ASSETS/i18n.json (shared with the Rust version); ASSETS/make_assets.py copies them into assets.py, so the
one-file .exe needs no data file.  Edit i18n.json, then run ASSETS/make_assets.py.
Placeholders in {braces} must stay as they are; the word DELETE stays English; a missing key falls back to English.
check: python i18n.py"""
import json

import assets

_DATA = json.loads(assets.I18N_JSON)
T = _DATA['strings']
LANG_NAMES = [tuple(x) for x in _DATA['languages']]


def check():
    """every language has every English key, with the same {placeholders}; returns a list of problems"""
    import re
    ph = lambda s: sorted(re.findall(r'\{(\w+)\}', s))
    bad = []
    for lang, d in T.items():
        for k, v in T['en'].items():
            if k not in d:
                bad.append(f'{lang}: missing {k}')
            elif ph(d[k]) != ph(v):
                bad.append(f'{lang}: {k} placeholders {ph(d[k])} != {ph(v)}')
        bad += [f'{lang}: extra key {k}' for k in d if k not in T['en']]
    if [c for c, _ in LANG_NAMES] != list(T):
        bad.append('languages list / codes differ from strings')
    return bad


if __name__ == '__main__':
    problems = check()
    print('\n'.join(problems) or f'OK: {len(T)} languages x {len(T["en"])} keys')
