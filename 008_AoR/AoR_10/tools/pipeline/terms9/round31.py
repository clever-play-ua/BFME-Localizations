"""Round 31 (2026-11-27, Rivendell proofread): Revelers = «менестрелі» everywhere (was «гуляльники» / «гуляки»);
Tom Bombadil's button «Come merry dol!» = «Приходь, веселий Том!» (rhyme; «dol» is a nonsense syllable, not a name);
Bounders' upgrade / Shirriffs = «ШИРиф» (word play, also in the campaign). Every source incl. the xlsx.  --dry."""
import os
H = os.path.dirname(os.path.abspath(__file__))
REP = [('Приходь, веселий Дол!', 'Приходь, веселий Том!'),
       ('Гуляльники', 'Менестрелі'), ('гуляльники', 'менестрелі'), ('гуляльників', 'менестрелів'), ('гуляльникам', 'менестрелям'),
       ('Гуляки', 'Менестрелі'), ('гуляки', 'менестрелі'), ('гуляк', 'менестрелів'),
       ('Ширриф', 'ШИРиф'), ('ширриф', 'ШИРиф')]


def fix(var, en, ua):
    if not ua:
        return ua
    for a, b in REP:
        ua = ua.replace(a, b)
    return ua


if __name__ == '__main__':
    a9 = open(os.path.join(H, 'apply9.py'), encoding='utf-8').read()
    exec(a9.split('EX = [')[0]); walker = a9.split('log = []')[1]
    LOGNAME = 'round31_log.txt'
    exec('log = []' + walker)
