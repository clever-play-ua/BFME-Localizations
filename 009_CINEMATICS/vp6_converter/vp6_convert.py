#!/usr/bin/env python3
"""vp6_convert.py - convert any video into an EA .vp6 movie that BFME1 (and the later SAGE games) can play.

Two commands:

  inspect   print the header and chunk statistics of .vp6 files (EA originals or our output)
  convert   video (mp4/mkv/avi/vp6/...) -> EA .vp6 (video only, VP6 codec, EA "MVhd" container)

The full background, the limits we found in BFME1 and the reference parameters of EA's own movies are in
README.md next to this script. Short version of what the converter does:

  1. ffmpeg cuts / resizes / crops the source and (optionally) burns text or an .srt into the picture,
     writing raw frames (yuv4mpeg) to a temp folder;
  2. nihav-encoder (bundled in 000_TOOLKIT/EA VIDEO COMPILER BY BLUESKY (FIXED)) encodes VP6 into the EA container;
     with --keyint 1 (default) every frame is a keyframe - the only mode that is artifact-free in BFME1;
     with --keyint N > 1 the clip is split at scene cuts (and at frames whose quality collapses) so every
     scene starts with a keyframe;
  3. the MVhd header is rewritten (frame count, largest frame, EA timing), the result is verified with ffmpeg
     (PSNR against the prepared frames) and the frame-size limits are checked.

Requirements: none beyond this folder - bin/ffmpeg.exe, bin/nihav-encoder.exe and fonts/ are bundled. Run vp6_convert.exe, or the .py with Python 3.8+.

Examples
  python vp6_convert.py inspect "F:/BFME1/data/movies/tutorialworldmap.vp6"
  python vp6_convert.py convert trailer.mkv -o tutorialworldmap.vp6 --reference F:/BFME1/data/movies/tutorialworldmap.vp6 \
         --start 40 --size 1024x640 --display-aspect 1.83 --quality 60
  python vp6_convert.py convert intro_ua.mp4 -o 200.vp6 --size 704x400 --subtitles intro_ua.srt --font "C:/Windows/Fonts/arialbd.ttf"
  python vp6_convert.py convert clip.mp4 -o test.vp6 --install "F:/BFME1/data/movies/tutorialworldmap.vp6"
"""
import argparse, collections, glob, os, re, shutil, statistics, struct, subprocess, sys, tempfile

# Everything the converter needs sits next to it (full autonomy), one folder per platform:
#   bin/<platform>/ffmpeg[.exe]          - static ffmpeg build (GPL)
#   bin/<platform>/nihav-encoder[.exe]   - VP6 encoder with EA container output (nihav, Kostya Shishkov)
#   fonts/NotoSans-Regular.ttf           - default font for burned text / subtitles (Cyrillic, SIL OFL)
# <platform> = windows-x64, linux-x64, linux-arm64, macos-x64, macos-arm64 (see README §2).
# When frozen into vp6_convert.exe (PyInstaller) the folder of the .exe is used. Tools in PATH are only a fallback.
import platform as _platform

BASE = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))


def _platform_dir():
    system = {'windows': 'windows', 'linux': 'linux', 'darwin': 'macos'}.get(_platform.system().lower(), 'linux')
    arch = 'arm64' if _platform.machine().lower() in ('arm64', 'aarch64') else 'x64'
    return '%s-%s' % (system, arch)


PLATFORM = _platform_dir()
EXE = '.exe' if PLATFORM.startswith('windows') else ''


def _tool(name, *fallbacks):
    for c in (os.path.join(BASE, 'bin', PLATFORM, name + EXE),) + fallbacks:
        if c and os.path.exists(c):
            if not EXE and not os.access(c, os.X_OK):  # files checked out from git may lose the exec bit
                try:
                    os.chmod(c, os.stat(c).st_mode | 0o111)
                except OSError:
                    pass
            return c
    return shutil.which(name) or name


FFMPEG = _tool('ffmpeg')
DEFAULT_NIHAV = _tool('nihav-encoder', os.path.join(BASE, '..', '..', '000_TOOLKIT', 'EA VIDEO COMPILER BY BLUESKY (FIXED)',
                                                    'COMPILER', 'Tools', 'VP6', 'nihav-encoder.exe') if EXE else None)
DEFAULT_FONT = os.path.join(BASE, 'fonts', 'NotoSans-Regular.ttf')

# EA's own timing values (MVhd "rate denominator / numerator"): fps = denominator / numerator
EA_TIMING = {30.0: (983010, 32767), 29.97: (982027, 32767)}
TESTED_MAX = (1024, 640)      # largest size proven to play in BFME1 (2026-11-28)
CRASHED = (1280, 720)         # crashes BFME1 (2026-11-28)
EA_MAX_FRAME = 133440         # largest frame chunk in EA's own BFME1 movies (tutorialmovesandattacks.vp6)
TESTED_MAX_FRAME = 162438     # largest frame chunk that played fine (1024x640 test)
CRASHED_FRAME = 205934        # largest frame chunk of the 1280x720 file that crashed


# ------------------------------------------------------------------------------------------------ container helpers
def read_vp6(path):
    """-> dict with header fields and chunk statistics. Handles plain EA movies (MVhd) and alpha movies (AVP6)."""
    d = open(path, 'rb').read()
    info = {'file': path, 'bytes': len(d)}
    pos = 0
    if d[:4] == b'AVP6':                      # alpha movie: 8-byte wrapper, then MVhd (colour) + AVhd (alpha)
        info['container'] = 'AVP6 (colour + alpha)'
        pos = 8
    elif d[:4] == b'MVhd':
        info['container'] = 'MVhd'
    else:
        info['container'] = 'unknown (%r)' % d[:4]
        return info
    hdr = d[pos:pos + 32]
    info['codec'] = hdr[8:12].decode('latin-1')
    (info['width'], info['height'], info['frames'], info['largest_in_header'],
     info['rate_den'], info['rate_num']) = struct.unpack('<HHIIII', hdr[12:32])
    info['fps'] = info['rate_den'] / info['rate_num'] if info['rate_num'] else 0
    counts, keys, sizes, frame_no = collections.Counter(), [], [], 0
    i = pos
    while i + 8 <= len(d):
        tag, size = d[i:i + 4], struct.unpack('<I', d[i + 4:i + 8])[0]
        if size < 8 or i + size > len(d):
            info['damaged_at'] = i
            break
        counts[tag.decode('latin-1')] += 1
        if tag in (b'MV0K', b'MV0F'):
            if tag == b'MV0K':
                keys.append(frame_no)
            sizes.append(size)
            frame_no += 1
        i += size
    gaps = [b - a for a, b in zip(keys, keys[1:])]
    info.update(chunks=dict(counts), keyframes=len(keys), keyint_median=statistics.median(gaps) if gaps else None,
                largest_frame_chunk=max(sizes) if sizes else 0, mean_frame_chunk=int(statistics.mean(sizes)) if sizes else 0)
    return info


def print_info(info):
    print(info['file'])
    for k in ('container', 'codec', 'width', 'height', 'frames', 'fps', 'rate_den', 'rate_num', 'keyframes',
              'keyint_median', 'largest_frame_chunk', 'mean_frame_chunk', 'largest_in_header', 'bytes', 'chunks',
              'damaged_at'):
        if k in info:
            v = info[k]
            if k == 'fps':
                v = '%.3f' % v
            print('  %-20s %s' % (k, v))


def ea_timing(fps):
    for f, t in EA_TIMING.items():
        if abs(fps - f) < 0.01:
            return t
    return int(round(fps * 32767)), 32767


# ------------------------------------------------------------------------------------------------ ffmpeg helpers
def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit('command failed: %s\n%s' % (' '.join(map(str, cmd)), r.stderr[-2000:]))
    return r


def probe_duration(path):
    """duration in seconds, read from ffmpeg's own banner (no ffprobe needed)"""
    r = subprocess.run([FFMPEG, '-hide_banner', '-i', path], capture_output=True, text=True)
    m = re.search(r'Duration:\s*(\d+):(\d+):([\d.]+)', r.stderr)
    if not m:
        sys.exit('cannot read the duration of %s' % path)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


def ff_escape(path):
    """path inside an ffmpeg filter argument (drawtext fontfile=..., subtitles=...)"""
    return path.replace('\\', '/').replace(':', r'\:').replace("'", r"\'")


def build_filter(a, w, h):
    """source -> picture in the DISPLAYED shape (dw x h) -> burned text/subtitles -> squeezed to the stored w x h.
    Text is drawn before the squeeze, so it has normal proportions after the game stretches the movie."""
    dar = a.display_aspect or (w / h)
    dw = int(round(h * dar / 2)) * 2
    vf = ['fps=%g' % a.fps]
    if a.fit == 'stretch':
        vf.append('scale=%d:%d:flags=lanczos' % (dw, h))
    elif a.fit == 'pad':  # keep the whole source, black bars where it does not fill the displayed frame
        vf.append('scale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos' % (dw, h))
        vf.append('pad=%d:%d:(ow-iw)/2:(oh-ih)/2:black' % (dw, h))
    else:  # crop (default): fill the displayed frame, cut what does not fit
        vf.append('scale=%d:%d:force_original_aspect_ratio=increase:flags=lanczos' % (dw, h))
        vf.append('crop=%d:%d' % (dw, h))
    if a.subtitles:
        style = 'FontName=%s,FontSize=%d,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2' % (
            a.sub_font_name, a.sub_size)
        sub = "subtitles='%s':force_style='%s'" % (ff_escape(a.subtitles), style)
        if a.font:
            sub += ":fontsdir='%s'" % ff_escape(os.path.dirname(a.font))
        vf.append(sub)
    if a.burn_text:
        # drawn through libass like the subtitles: drawtext is missing from some Linux/macOS static ffmpeg builds
        marker = "subtitles='%s'" % ff_escape(a.marker_ass)
        if a.font:
            marker += ":fontsdir='%s'" % ff_escape(os.path.dirname(a.font))
        vf.append(marker)
    if dw != w:
        vf.append('scale=%d:%d:flags=lanczos' % (w, h))  # anamorphic squeeze into the stored size
    vf.append('format=yuv420p')
    return ','.join(vf)


# ------------------------------------------------------------------------------------------------ y4m + nihav
class Y4M:
    def __init__(self, path):
        self.path = path
        with open(path, 'rb') as f:
            self.header = f.readline()
        self.w = int(re.search(rb' W(\d+)', self.header)[1])
        self.h = int(re.search(rb' H(\d+)', self.header)[1])
        self.fsize = len(b'FRAME\n') + self.w * self.h * 3 // 2
        self.n = (os.path.getsize(path) - len(self.header)) // self.fsize

    def write_range(self, dst, a, b):
        with open(self.path, 'rb') as f, open(dst, 'wb') as o:
            o.write(self.header)
            f.seek(len(self.header) + a * self.fsize)
            for _ in range(a, b):
                o.write(f.read(self.fsize))


NIHAV_EXTRA = ''  # set from --nihav-extra


def nihav_encode(nihav, src, dst, quality, keyint):
    opts = 'encoder=vp6,version=vp60,key_int=%d,quant=%d,mv_mode=hex,mv_range=30' % (keyint, quality)
    if NIHAV_EXTRA:
        opts += ',' + NIHAV_EXTRA
    run([nihav, '--input', src, '--output', dst, '--output-format', 'ea', '--ostream0', opts])


def frame_chunks(path):
    d = open(path, 'rb').read()
    i = struct.unpack('<I', d[4:8])[0]  # skip MVhd
    out = []
    while i + 8 <= len(d):
        s = struct.unpack('<I', d[i + 4:i + 8])[0]
        out.append(d[i:i + s])
        i += s
    return out


def write_ea(dst, chunks, w, h, timing):
    frames = [c for c in chunks if c[:4] in (b'MV0K', b'MV0F')]
    largest = max(len(c) for c in frames)
    head = b'MVhd' + struct.pack('<I', 32) + b'vp60' + struct.pack('<HHIIII', w, h, len(frames), largest - 8, *timing)
    with open(dst, 'wb') as o:
        o.write(head)
        for c in chunks:
            o.write(c)


def scene_cuts(y4m_path, threshold):
    r = run([FFMPEG, '-v', 'info', '-i', y4m_path, '-vf', "select='gt(scene,%f)',showinfo" % threshold, '-f', 'null', '-'])
    fps_line = re.search(rb'F(\d+):(\d+)', open(y4m_path, 'rb').readline())
    fps = int(fps_line[1]) / int(fps_line[2])
    return sorted({round(float(t) * fps) for t in re.findall(r'pts_time:([\d.]+)', r.stderr)})


def psnr_per_frame(vp6, y4m):
    with tempfile.TemporaryDirectory() as tmp:
        # relative stats file + cwd: no drive-letter escaping problems inside the filter string
        subprocess.run([FFMPEG, '-v', 'error', '-i', os.path.abspath(vp6), '-i', os.path.abspath(y4m), '-lavfi',
                        '[0:v]format=yuv420p[a];[a][1:v]psnr=stats_file=psnr.log', '-f', 'null', '-'],
                       capture_output=True, cwd=tmp)
        log = os.path.join(tmp, 'psnr.log')
        txt = open(log).read() if os.path.exists(log) else ''
    return [(int(m[1]) - 1, float(m[2])) for m in re.finditer(r'n:(\d+).*?psnr_avg:([\d.]+|inf)', txt) if m[2] != 'inf']


# ------------------------------------------------------------------------------------------------ commands
def cmd_inspect(a):
    for p in a.files:
        for f in sorted(glob.glob(p)) or [p]:
            print_info(read_vp6(f))


def cmd_convert(a):
    nihav = a.nihav or DEFAULT_NIHAV
    if not os.path.exists(nihav):
        sys.exit('nihav-encoder not found: %s (use --nihav)' % nihav)
    if not a.font and os.path.exists(DEFAULT_FONT):
        a.font = DEFAULT_FONT
    global NIHAV_EXTRA
    NIHAV_EXTRA = a.nihav_extra or ''
    ref = read_vp6(a.reference) if a.reference else None
    if a.size:
        w, h = map(int, a.size.lower().split('x'))
    elif ref:
        w, h = ref['width'], ref['height']
    else:
        w, h = 640, 480
    if w % 16 or h % 16:
        sys.exit('width and height must be multiples of 16 (VP6 macroblocks): %dx%d' % (w, h))
    if w * h > TESTED_MAX[0] * TESTED_MAX[1] and not a.force:
        sys.exit('%dx%d is above the largest size proven in BFME1 (%dx%d; %dx%d crashed). Use --force to try anyway.'
                 % (w, h, TESTED_MAX[0], TESTED_MAX[1], CRASHED[0], CRASHED[1]))
    if a.frames:
        nframes = a.frames
    elif a.duration:
        nframes = int(round(a.duration * a.fps))
    elif ref:
        nframes = ref['frames']
    else:
        nframes = int((probe_duration(a.input) - (a.start or 0)) * a.fps)
    timing = ea_timing(a.fps) if a.timing == 'ea' else (int(round(a.fps * 1000)), 1000)
    print('source  %s' % a.input)
    print('output  %s  %dx%d  %d frames @ %g fps  quality %d  keyint %d  display aspect %s  fit %s'
          % (a.output, w, h, nframes, a.fps, a.quality, a.keyint, a.display_aspect or 'square pixels', a.fit))

    work = a.workdir or tempfile.mkdtemp(prefix='vp6conv_')
    os.makedirs(work, exist_ok=True)
    try:
        y4m = os.path.join(work, 'frames.y4m')
        cmd = [FFMPEG, '-v', 'error', '-y']
        if a.start:
            cmd += ['-ss', str(a.start)]
        if a.burn_text:  # yellow marker, top-left, whole clip (ASS script sized to the displayed picture)
            dw = int(round(h * (a.display_aspect or (w / h)) / 2)) * 2
            a.marker_ass = os.path.join(work, 'marker.ass')
            with open(a.marker_ass, 'w', encoding='utf-8') as f:
                f.write('[Script Info]\nScriptType: v4.00+\nPlayResX: %d\nPlayResY: %d\nWrapStyle: 2\n\n'
                        '[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, '
                        'BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n'
                        'Style: Marker,%s,%d,&H0000FFFF,&H00000000,&H00000000,1,1,3,0,7,20,20,20\n\n'
                        '[Events]\nFormat: Layer, Start, End, Style, Text\n'
                        'Dialogue: 0,0:00:00.00,9:59:59.00,Marker,%s\n'
                        % (dw, h, a.sub_font_name, max(16, h // 14), a.burn_text.replace('\n', r'\N')))
        cmd += ['-i', a.input, '-an', '-vf', build_filter(a, w, h), '-frames:v', str(nframes), '-f', 'yuv4mpegpipe', y4m]
        print('1/3 preparing frames (ffmpeg)...', flush=True)
        run(cmd)
        src = Y4M(y4m)
        if src.n < nframes:
            print('    note: the source gave only %d frames (asked for %d)' % (src.n, nframes))

        print('2/3 encoding VP6 (nihav)...', flush=True)
        if a.keyint == 1:
            enc = os.path.join(work, 'all.vp6')
            nihav_encode(nihav, y4m, enc, a.quality, 1)
            chunks = frame_chunks(enc)
            write_ea(a.output, chunks, w, h, timing)
        else:
            cuts = scene_cuts(y4m, a.scene_threshold)
            for rnd in range(a.repair_rounds + 1):
                bounds = [0] + [c for c in cuts if 0 < c < src.n] + [src.n]
                chunks = []
                for k, (s, e) in enumerate(zip(bounds, bounds[1:])):
                    part, enc = os.path.join(work, 'p%d.y4m' % k), os.path.join(work, 'p%d.vp6' % k)
                    src.write_range(part, s, e)
                    nihav_encode(nihav, part, enc, a.quality, a.keyint)
                    chunks += frame_chunks(enc)
                    os.remove(part)
                write_ea(a.output, chunks, w, h, timing)
                if rnd == a.repair_rounds:
                    break
                bad = [n for n, p in psnr_per_frame(a.output, y4m) if p < a.min_psnr and n not in cuts]
                print('    round %d: %d scene cuts, %d weak frames get their own keyframe' % (rnd, len(cuts), len(bad)), flush=True)
                if not bad:
                    break
                cuts = sorted(set(cuts) | set(bad))

        print('3/3 checking...', flush=True)
        info = read_vp6(a.output)
        ps = [p for _, p in psnr_per_frame(a.output, y4m)]
        if ps:
            ps.sort()
            info['psnr_worst'], info['psnr_median'] = round(ps[0], 1), round(ps[len(ps) // 2], 1)
        print_info(info)
        if ps:
            print('  %-20s worst %.1f dB, median %.1f dB (35+ is clean, 40+ is near-transparent)'
                  % ('quality (PSNR)', info['psnr_worst'], info['psnr_median']))
        lf = info['largest_frame_chunk']
        if lf > CRASHED_FRAME * 0.97:
            print('  WARNING: largest frame %d bytes - the 1280x720 test that crashed BFME1 had %d.' % (lf, CRASHED_FRAME))
        elif lf > TESTED_MAX_FRAME:
            print('  WARNING: largest frame %d bytes - above the largest frame proven in BFME1 (%d).' % (lf, TESTED_MAX_FRAME))
        elif lf > EA_MAX_FRAME:
            print('  note: largest frame %d bytes - bigger than any EA original (%d), but within the tested %d.'
                  % (lf, EA_MAX_FRAME, TESTED_MAX_FRAME))

        if a.install:
            dst = a.install
            if os.path.exists(dst):
                backup = os.path.splitext(dst)[0] + '_ORIGINAL.vp6'
                if not os.path.exists(backup):
                    shutil.copyfile(dst, backup)
                    print('backup  %s' % backup)
            shutil.copyfile(a.output, dst)
            print('installed  %s' % dst)
    finally:
        if not a.keep_temp and not a.workdir:
            shutil.rmtree(work, ignore_errors=True)


def main():
    p = argparse.ArgumentParser(description='Convert videos to EA .vp6 for BFME1 (see README.md).',
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)

    i = sub.add_parser('inspect', help='show header and chunk statistics of .vp6 files')
    i.add_argument('files', nargs='+', help='.vp6 files or glob patterns')
    i.set_defaults(func=cmd_inspect)

    c = sub.add_parser('convert', help='convert a video to EA .vp6')
    c.add_argument('input', help='source video (anything ffmpeg reads, including EA .vp6)')
    c.add_argument('-o', '--output', required=True, help='output .vp6')
    c.add_argument('--reference', help='EA .vp6 to copy size and frame count from (e.g. the movie you replace)')
    c.add_argument('--size', help='stored size WxH, multiples of 16 (default: reference size or 640x480; max proven 1024x640)')
    c.add_argument('--display-aspect', type=float,
                   help='aspect ratio the game DISPLAYS the movie at (BFME1 tutorial window ~1.83). The picture is cropped/padded '
                        'to this shape and then squeezed into --size (anamorphic). Default: same as --size (square pixels)')
    c.add_argument('--fit', choices=('crop', 'pad', 'stretch'), default='crop',
                   help='crop = fill the frame (default), pad = black bars, stretch = ignore the source shape')
    c.add_argument('--start', type=float, help='start time in the source, seconds')
    c.add_argument('--duration', type=float, help='length in seconds')
    c.add_argument('--frames', type=int, help='exact frame count (overrides --duration / --reference)')
    c.add_argument('--fps', type=float, default=30.0, help='output frame rate (EA uses 30; default 30)')
    c.add_argument('--timing', choices=('ea', 'native'), default='ea',
                   help='header timing: ea = 983010/32767 for 30 fps like EA (proven), native = fps*1000/1000')
    c.add_argument('--quality', type=int, default=60, choices=range(0, 64), metavar='0-63',
                   help='VP6 quantiser: HIGHER IS BETTER (63 best, 60 default; 8 is visibly blocky)')
    c.add_argument('--keyint', type=int, default=1,
                   help='keyframe interval. 1 = every frame is a keyframe (default, the only artifact-free mode in BFME1). '
                        '>1 = smaller files; the clip is split at scene cuts so each scene starts with a keyframe')
    c.add_argument('--scene-threshold', type=float, default=0.30, help='scene-cut sensitivity for --keyint > 1 (ffmpeg scene score)')
    c.add_argument('--min-psnr', type=float, default=33.0, help='--keyint > 1: frames below this get their own keyframe')
    c.add_argument('--repair-rounds', type=int, default=2, help='--keyint > 1: how many repair passes')
    c.add_argument('--subtitles', help='.srt / .ass to burn into the picture (hard subtitles)')
    c.add_argument('--sub-font-name', default='Noto Sans', help='font family for --subtitles (must match --font)')
    c.add_argument('--sub-size', type=int, default=22, help='font size for --subtitles')
    c.add_argument('--burn-text', help='text to burn in the top-left corner (quick in-game test marker)')
    c.add_argument('--font', help='font file (.ttf/.otf) for --burn-text / --subtitles (default: the bundled fonts/NotoSans-Regular.ttf)')
    c.add_argument('--install', help='copy the result over this game file (the old one is kept once as *_ORIGINAL.vp6)')
    c.add_argument('--force', action='store_true', help='allow sizes above the proven 1024x640')
    c.add_argument('--nihav', help='path to nihav-encoder (default: bin/<platform>/ next to this script)')
    c.add_argument('--nihav-extra', help='extra VP6 encoder options for experiments, comma-separated, e.g. "nohuffman" '
                                         '(see: nihav-encoder --query-encoder-options vp6)')
    c.add_argument('--workdir', help='folder for temporary frames (default: system temp, deleted afterwards)')
    c.add_argument('--keep-temp', action='store_true', help='keep the temporary folder')
    c.set_defaults(func=cmd_convert)

    a = p.parse_args()
    a.func(a)


if __name__ == '__main__':
    main()
