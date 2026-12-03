"""Separate AotR launcher submod with the Ukrainian voice-over of the campaign movies (2026-12-03).

AoR plays a movie's sound from a separate file: speech.ini `DialogEvent <Filename>` -> data/audio/speech/<Filename>.mp3
(Filename from video.ini). So the submod only ships those mp3 files, nothing else (no conflict with ukrainian-localization).
For every dub 008_AoR/.temp/ua_voice/NNN_<Video>.mp3 (full mix: voice + music + effects): encode like the stock files
(mp3, 48 kHz stereo, VBR) and pad / cut to the stock file's length.
Output: 008_AoR/AoR_10_VOICE/ (data/audio/speech/*.mp3 + aotr_submod_details.json) and aor-ukrainian-voice-over_<VERSION>.zip.
usage: python build_voice_submod.py"""
import glob, hashlib, json, os, re, shutil, subprocess, zipfile

VERSION = '0.1'
SLUG = 'aor-ukrainian-voice-over'
DISPLAY = 'Українська озвучка для роликів'
DESCRIPTION = 'Український закадровий переклад для всіх роликів з кампанії'
HERE = os.path.dirname(os.path.abspath(__file__))
B008 = os.path.normpath(os.path.join(HERE, '..', '..'))
VOICE = os.path.join(B008, '.temp', 'ua_voice')
GAME = 'F:/BFME-AgeoftheRing/aotr/data/'
OUT = os.path.join(B008, 'AoR_10_VOICE')


def duration(p):
    o = subprocess.run(['ffmpeg', '-hide_banner', '-i', p], capture_output=True, text=True).stderr
    h, m, s = re.search(r'Duration: (\d+):(\d+):([\d.]+)', o).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def sha256(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def main():
    t = open(GAME + 'ini/video.ini', encoding='latin1').read()
    fname = dict(re.findall(r'(?ims)^Video\s+(\S+)\s*$.*?^\s*Filename\s*=\s*(\S+)', t))
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    sp = os.path.join(OUT, 'data', 'audio', 'speech')
    os.makedirs(sp)
    for d in sorted(glob.glob(os.path.join(VOICE, '*.mp3'))):
        fn = fname[os.path.basename(d)[:-4].split('_', 1)[1]]
        stock = GAME + f'audio/speech/{fn}.mp3'
        assert os.path.exists(stock), stock
        dur = duration(stock)
        dst = os.path.join(sp, fn + '.mp3')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', d, '-af', 'apad', '-t', f'{dur:.3f}', '-ar', '48000', '-ac', '2',
                        '-c:a', 'libmp3lame', '-q:a', '2', dst], check=True)
        print(fn, f'stock {dur:.2f}s dub {duration(d):.2f}s -> {os.path.getsize(dst) // 1024} KB', flush=True)
    shipped = sorted('data/audio/speech/' + f for f in os.listdir(sp))
    manifest = {'slug': SLUG, 'display_name': DISPLAY, 'version': VERSION, 'description': DESCRIPTION, 'author': 'Clever Play UA',
                'aotr_version': '10.0.2', 'genre': 'Submod', 'language': '',  # NOT 'Translation': the launcher allows one active translation
                'checksums': {f: {'checksum': sha256(os.path.join(OUT, *f.split('/')))} for f in shipped}, 'extra_artifacts': []}
    json.dump(manifest, open(os.path.join(OUT, 'aotr_submod_details.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    zp = os.path.join(B008, f'{SLUG}_{VERSION}.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_STORED) as z:
        for f in shipped + ['aotr_submod_details.json']:
            z.write(os.path.join(OUT, *f.split('/')), f)
    print(f'{len(shipped)} files -> {zp} ({os.path.getsize(zp) / 1048576:.0f} MB)')


if __name__ == '__main__':
    main()
