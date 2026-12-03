"""Compare the UA subtitles (.temp/movies_review/NNN_<Video>.uk.srt) with what the dub actors said (Whisper,
.temp/whisper_dubs/NNN_<Video>.json, see whisper_dubs.py).
The whole subtitle word stream of a video is aligned to the whole recognised word stream (difflib on normalised words:
digits -> words, у/в, і/й, усе/все, ґ/г, case and punctuation ignored), so words do not leak between cues. Every
differing span is attributed to the subtitle cue it belongs to. Cues with no recognised voice at all (e.g. the female
lines the actors did not dub) are listed separately and kept as they are.
-> .temp/whisper_dubs/compare.json [{video, n, start, end, sub, heard, diffs:[[sub_part, heard_part]]}] + compare.txt
usage: python compare_dub_subs.py"""
import difflib, glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import review_pack  # noqa: E402
from import_movie_srt import read  # noqa: E402
B = os.path.join(HERE, '..', '..')
W = os.path.join(B, '.temp', 'whisper_dubs')
NUM = {'1': 'один', '2': 'два', '3': 'три', '4': 'чотири', '5': "п'ять", '6': 'шість', '7': 'сім', '8': 'вісім',
       '9': "дев'ять", '10': 'десять', '12': 'дванадцять', '20': 'двадцять', '100': 'сто', '1000': 'тисяча'}
EQ = {'в': 'у', 'й': 'і', 'все': 'усе', 'всі': 'усі', 'всього': 'усього', 'всіх': 'усіх', 'вже': 'уже', 'від': 'від',
      'зі': 'з', 'із': 'з', 'од': 'від'}


def toks(t):
    t = t.lower().replace('’', "'").replace('ʼ', "'").replace('`', "'").replace('ґ', 'г')
    out = []
    for w in re.findall(r"[\w']+", t):
        w = NUM.get(w, w).strip("'")
        out.append(EQ.get(w, w))
    return out


def raw_words(t):
    return re.findall(r"[\w'’ʼ-]+", t)


def main():
    srts = {os.path.basename(p)[:-7]: p for p in review_pack.files('*.uk.srt')}
    out = []
    for wj in sorted(glob.glob(os.path.join(W, '[0-9]*.json'))):
        base = os.path.basename(wj)[:-5]
        if base not in srts:
            continue
        cues = [{'start': a, 'end': b, 'text': t} for a, b, t in read(srts[base])]
        segs = json.load(open(wj, encoding='utf-8'))['segments']
        hw = []  # Whisper splits «полум'ї» into «полум» + «'ї»: glue apostrophe pieces back
        for s in segs:
            for w in s['words']:
                t = w['word'].strip()
                if hw and (t[:1] in "'’ʼ" or hw[-1][0][-1:] in "'’ʼ"):
                    hw[-1] = (hw[-1][0] + t, hw[-1][1], w['end'])
                elif toks(t):
                    hw.append((t, w['start'], w['end']))
        H = [toks(w)[0] for w, _, _ in hw]
        S, owner = [], []
        for i, c in enumerate(cues):
            for w in toks(c['text']):
                S.append(w); owner.append(i)
        diffs = [[] for _ in cues]
        heard = [[] for _ in cues]
        sm = difflib.SequenceMatcher(None, S, H, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            ci = owner[i1] if i1 < len(owner) else owner[-1]
            if i2 > i1:  # words of the heard span go to the cue owning the subtitle words
                for k, j in enumerate(range(j1, j2)):
                    heard[owner[min(i1 + int(k * (i2 - i1) / max(j2 - j1, 1)), i2 - 1)]].append(hw[j][0])
            else:  # extra heard words: to the previous subtitle word's cue
                ci = owner[i1 - 1] if i1 > 0 else 0
                for j in range(j1, j2): heard[ci].append(hw[j][0])
            if op != 'equal':
                diffs[ci].append([' '.join(S[i1:i2]), ' '.join(H[j1:j2])])
        for i, c in enumerate(cues):
            out.append({'video': base, 'n': i + 1, 'start': c['start'], 'end': c['end'], 'sub': c['text'],
                        'heard': ' '.join(heard[i]), 'diffs': diffs[i], 'voiced': bool(heard[i])})
    json.dump(out, open(os.path.join(W, 'compare.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(os.path.join(W, 'compare.txt'), 'w', encoding='utf-8') as o:
        for r in out:
            if r['diffs'] or not r['voiced']:
                o.write(f"{r['video']} #{r['n']} {r['start']:.1f}-{r['end']:.1f}{'' if r['voiced'] else '  NO VOICE'}\n"
                        f"  SUB: {r['sub'].replace(chr(10), ' / ')}\n  HRD: {r['heard']}\n"
                        + ''.join(f"    [{a}] -> [{b}]\n" for a, b in r['diffs']) + '\n')
    print(len(out), 'cues,', sum(bool(r['diffs']) for r in out), 'with differences,', sum(not r['voiced'] for r in out), 'with no voice')


if __name__ == '__main__':
    main()
