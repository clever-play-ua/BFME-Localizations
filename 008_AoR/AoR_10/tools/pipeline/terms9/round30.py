"""Round 30 (2026-11-22, Gondor proofread, answer 3): fortress-banner hero line everywhere =
«Знижує вартість та скорочує час вербування героїв на 10%» (supersedes the 0.20 goblin wording).  --dry."""
import os, re
H = os.path.dirname(os.path.abspath(__file__))
NEW = 'Знижує вартість та скорочує час вербування героїв на 10%'
OLD = re.compile(r'Скорочує час та вартість вербування героїв на 10%|Знижує вартість та час вербування героїв на 10%'
                 r'|Знижує вартість героїв та час їх вербування на 10%')


def fix(var, en, ua):
    return OLD.sub(NEW, ua) if ua else ua


if __name__ == '__main__':
    a9 = open(os.path.join(H, 'apply9.py'), encoding='utf-8').read()
    exec(a9.split('EX = [')[0]); walker = a9.split('log = []')[1]
    LOGNAME = 'round30_log.txt'
    exec('log = []' + walker)
