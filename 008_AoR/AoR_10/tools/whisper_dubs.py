"""Transcribe the Ukrainian dubs (008_AoR/.temp/ua_voice/NNN_<Video>.mp3) with faster-whisper large-v3, word timestamps.
-> 008_AoR/.temp/whisper_dubs/NNN_<Video>.json {segments: [{start, end, text, words: [{start, end, word}]}]}
Used to bring the UA subtitles (.temp/movies_review/*.uk.srt) in line with what the actors actually said (2026-12-03).
usage: python whisper_dubs.py [names...]   (already transcribed files are skipped)"""
import glob, json, os, sys, time
import site
for _sp in site.getsitepackages():  # pip nvidia-cublas-cu12 / -cudnn-cu12 DLLs are not on the DLL search path by default
    for _sub in ('nvidia/cublas/bin', 'nvidia/cudnn/bin', 'nvidia/cuda_nvrtc/bin'):
        _d = os.path.join(_sp, 'Lib', 'site-packages', _sub) if not _sp.endswith('site-packages') else os.path.join(_sp, _sub)
        if os.path.isdir(_d):
            os.add_dll_directory(_d); os.environ['PATH'] = _d + os.pathsep + os.environ['PATH']
from faster_whisper import WhisperModel
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
SRC = os.path.join(B, '.temp', 'ua_voice')
OUT = os.path.join(B, '.temp', 'whisper_dubs')
os.makedirs(OUT, exist_ok=True)
files = sorted(glob.glob(os.path.join(SRC, '*.mp3')))
if sys.argv[1:]:
    files = [f for f in files if any(a in os.path.basename(f) for a in sys.argv[1:])]
model = WhisperModel('large-v3', device='cuda', compute_type='int8_float16')
for f in files:
    dst = os.path.join(OUT, os.path.basename(f)[:-4] + '.json')
    if os.path.exists(dst):
        continue
    t = time.time()
    segs, info = model.transcribe(f, language='uk', word_timestamps=True, beam_size=5, vad_filter=True,
                                  condition_on_previous_text=False)
    out = [{'start': round(s.start, 2), 'end': round(s.end, 2), 'text': s.text.strip(),
            'words': [{'start': round(w.start, 2), 'end': round(w.end, 2), 'word': w.word} for w in (s.words or [])]}
           for s in segs]
    json.dump({'file': os.path.basename(f), 'duration': info.duration, 'segments': out}, open(dst, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(os.path.basename(f), len(out), 'segments', round(time.time() - t), 's', flush=True)
print('done')
