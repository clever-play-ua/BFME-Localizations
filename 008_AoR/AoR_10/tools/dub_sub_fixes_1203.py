"""2026-12-03: bring the UA movie subtitles in line with what the dub actors said (Whisper pass, compare_dub_subs.py,
each difference checked by hand; recognition errors such as names were ignored, undubbed lines (female voices,
music-covered shouts) kept). Edits the review-pack .uk.srt files in place: (video, cue number, old text, new text).
Then: import_movie_srt.py (-> movie_subtitles/edited.json) and build_site_videos.py for the site.
usage: python dub_sub_fixes_1203.py [--dry]"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import review_pack  # noqa: E402
N = '\n'
FIX = [
 ('001_AOTRCampaign_00', 2, '3 було дано ельфам,', '3 було віддано ельфам,'),
 ('001_AOTRCampaign_00', 6, 'А 9, 9 перснів було віддано людям,', 'І 9, 9 перснів було віддано людям,'),
 ('001_AOTRCampaign_00', 11, "У землях Мордора, у полум'ї вогняної гори,", "У землях Мордору, у полум'ї вогняної гори,"),
 ('001_AOTRCampaign_00', 15, 'і свою волю панувати над усім живим.', 'свою волю панувати над усім живим.'),
 ('002_AOTRCampaign_01', 3, 'а Перстень Влади має свою власну волю.', 'та й Перстень Влади мав свою власну волю.'),
 ('002_AOTRCampaign_01', 7, 'аж доки, коли випала нагода,', 'аж доки не випала нагода'),
 ('002_AOTRCampaign_01', 8, 'він не заманив до себе нового власника.', 'і він не заманив до себе нового власника.'),
 ('002_AOTRCampaign_01', 13, '22 день вересня', '22 вересня'),
 ('003_AOTRCampaign_01a', 5, 'вже багато сотень років,', 'вже багато сотень років.'),
 ('003_AOTRCampaign_01a', 6, 'і цілком задоволені тим, що сам ігорують', 'Їх цілком влаштовує взаємне'),
 ('003_AOTRCampaign_01a', 7, 'і те що їх ігнорує світ так' + N + 'званих великих народів', 'ігнорування зі світом' + N + 'великих народів.'),
 ('003_AOTRCampaign_01a', 8, 'Хтось навіть зауважував,', 'Хтось навіть зауважив,'),
 ('003_AOTRCampaign_01a', 17, 'І так, без сумніву, всім іншим', 'І так, всім іншим'),
 ('003_AOTRCampaign_01a', 19, 'Але саме сьогодні я розумію,', 'Але саме сьогодні я зрозумів,'),
 ('003_AOTRCampaign_01a', 20, 'що немає нічого поганого в тому,', 'немає нічого поганого в тому,'),
 ('003_AOTRCampaign_01a', 21, 'щоб просто святкувати своє життя.', 'щоб святкувати своє життя.'),
 ('004_AOTRCampaign_01b', 7, 'а менше половини з вас люблю', 'а меншу половину з вас люблю'),
 ('004_AOTRCampaign_01b', 8, 'вдвічі менше, ніж ви заслуговуєте.', 'вдвічі менше, ніж заслуговуєте.'),
 ('005_AOTRCampaign_02', 10, 'подовжуючи йому життя' + N + 'й відсуваючи старість.', 'продовжуючи йому життя' + N + 'й відсуваючи старість.'),
 ('005_AOTRCampaign_02', 14, 'Але ж його знищили. Саурона знищили.', 'Але його знищили! Саурона знищили!'),
 ('009_AOTRCampaign_03_c', 5, "Ви або об'єднаєтеся, або ви загинете.", "Ви або об'єднаєтеся, або загинете."),
 ('011_AOTRCampaign_05', 4, 'Оце так видовище, нічого не скажеш.', 'Оце так видовище, аж дух перехоплює.'),
 ('015_AOTRCampaign_Credits', 1, 'Мордор. Сподіваюся всі інші' + N + 'знайдуть безпечніший шлях.', 'Сподіваюся, всі інші' + N + 'знайдуть безпечніший шлях.'),
 ('015_AOTRCampaign_Credits', 3, 'Мабуть, ми їх більше ніколи не побачимо.', 'Схоже, ми їх більше не побачимо.'),
 ('017_AOTRCampaignTTT_01', 5, 'Якщо ми не захистимо нашу країну,' + N + 'Саруман захопить її силою.', 'Якщо не захистимо нашу країну,' + N + 'Саруман захопить її силою.'),
 ('018_AOTRCampaignTTT_02b', 2, 'О поможіть нам.', 'Ох, поможіть нам!'),
 ('018_AOTRCampaignTTT_02b', 8, 'Вони вас спіймають! Спіймають!', 'Вони вас піймають! Піймають!'),
 ('020_AOTRCampaignTTT_04b', 1, 'Аж доки нарешті не повалив' + N + 'ворога і він не розбився об гору.', 'Аж доки я нарешті не повалив' + N + 'ворога і той не розбився об гору.'),
 ('020_AOTRCampaignTTT_04b', 3, 'І я блукав поза простором та часом.', 'Я блукав поза простором та часом.'),
 ('020_AOTRCampaignTTT_04b', 8, 'Мене було повернуто назад,', 'Мене повернули,'),
 ('021_AOTRCampaignTTT_05b', 4, 'Перстень Влади прямо передімною.', 'Перстень Влади прямо переді мною.'),
 ('022_AOTRCampaignTTT_06b', 7, 'Гостинність твої покоїв дещо збідніла', 'Гостинність твоїх покоїв дещо збідніла'),
 ('025_AOTRCampaignTTT_09b', 10, 'Родина польових мишей, що часом', 'Родина польових мишей, що лізуть'),
 ('025_AOTRCampaignTTT_09b', 11, 'видираються на мене й страшенно лоскочуть.', 'на мене й страшенно лоскочуть.'),
 ('025_AOTRCampaignTTT_09b', 12, 'Вони завжди чогось хочуть від мене.', 'Вічно чогось хочуть від мене.'),
 ('027_AOTRCampaignROTK_01a', 4, 'Руйнування Ізенґарду' + N + ',невдача що сповільнить його,', 'Руйнування Ізенґарду' + N + 'його сповільнить,'),
 ('027_AOTRCampaignROTK_01a', 19, 'Так, він живий.', 'Він живий.'),
 ('028_AOTRCampaignROTK_01b', 4, 'Пробач мені.', 'Пробачте мені.'),
 ('031_AOTRCampaignROTK_03a', 7, 'Менше половини від' + N + 'того, на що я розраховував.', 'Менше половини,' + N + 'ніж я розраховував.'),
]


def cue_blocks(txt):
    return re.split(r'(\n\s*\n)', txt.strip('\n'))


def main(dry):
    srts = {os.path.basename(p)[:-7]: p for p in review_pack.files('*.uk.srt')}
    by = {}
    for v, n, a, b in FIX:
        by.setdefault(v, []).append((n, a, b))
    done = miss = 0
    for v, fixes in by.items():
        p = srts[v]
        raw = open(p, encoding='utf-8-sig').read()
        crlf = '\r\n' in raw
        blocks = cue_blocks(raw.replace('\r\n', '\n'))
        cues = [i for i, x in enumerate(blocks) if '-->' in x]
        for n, a, b in fixes:
            bi = cues[n - 1]
            lines = blocks[bi].split('\n')
            head, text = lines[:2], '\n'.join(lines[2:]).strip()
            if text != a:
                print('MISS', v, n, repr(text), '!=', repr(a)); miss += 1; continue
            blocks[bi] = '\n'.join(head + [b]); done += 1
        out = ''.join(blocks) + '\n'
        if not dry:
            open(p, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(out)
    print('applied', done, 'missed', miss, '(dry)' if dry else '')


if __name__ == '__main__':
    main('--dry' in sys.argv)
