"""Layout of the movie review pack 008_AoR/.temp/movies_review: one sub-folder per campaign (story order numbers).
    0_Intro (000)  1_FotR (001-015)  2_TTT (016-026)  3_RotK (027-046)
Files keep their names NNN_<Video>.{mp4,mp3,en.srt,uk.srt}. Every tool that reads or writes the pack uses these helpers."""
import glob, os
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), '.temp', 'movies_review')
FOLDERS = [(0, 0, '0_Intro'), (1, 15, '1_FotR'), (16, 26, '2_TTT'), (27, 46, '3_RotK')]


def folder(n):
    for lo, hi, name in FOLDERS:
        if lo <= int(n) <= hi:
            return os.path.join(ROOT, name)
    return ROOT


def path(base):
    """'003_AOTRCampaign_01a.mp4' -> full path in its campaign folder (the folder is created)."""
    d = folder(os.path.basename(base)[:3])
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, os.path.basename(base))


def files(pattern='*'):
    """All pack files matching the pattern, in every campaign folder, sorted by name."""
    return sorted(glob.glob(os.path.join(ROOT, '*', pattern)) + glob.glob(os.path.join(ROOT, pattern)), key=os.path.basename)
