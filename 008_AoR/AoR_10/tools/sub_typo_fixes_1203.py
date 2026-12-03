"""2026-12-03: typo pass over the movie subtitle lines that were edited in the review-pack .uk.srt files after 2026-11-20
(the dub-aligned texts) and had never been through the spelling pass before reaching edited.json / the game.
Same mechanics as dub_sub_fixes_1203.py: (video, cue number, old text, new text) on the .uk.srt in place;
then import_movie_srt.py.  usage: python sub_typo_fixes_1203.py [--dry]"""
import sys
from dub_sub_fixes_1203 import main as _apply, FIX as _DUB  # noqa: F401
import dub_sub_fixes_1203 as _m

FIX = [
 ('000_Overall_Game_Intro', 3, 'аботемрява поглине мене.', 'або темрява поглине мене.'),
 ('000_Overall_Game_Intro', 20, 'Але це відбудиться не сьогодні!', 'Але це відбудеться не сьогодні!'),
 ('001_AOTRCampaign_00', 1, 'Все почалося з кування великих перснів', 'Все почалося з кування великих перснів.'),
 ('001_AOTRCampaign_00', 8, 'У всі ці персні було вкладено силу й' + '\n' + 'волю аби правити кожним з народів.',
  'У всі ці персні було вкладено силу й' + '\n' + 'волю, аби правити кожним з народів.'),
 ('002_AOTRCampaign_01', 12, 'Але сталося дещо, чого' + '\n' + 'Перстень не передбачав', 'Але сталося дещо, чого' + '\n' + 'Перстень не передбачав.'),
 ('003_AOTRCampaign_01a', 16, 'Бо всі гобіти люблять, те що росте.', 'Бо всі гобіти люблять те, що росте.'),
 ('005_AOTRCampaign_02', 2, '"Мій дорогесенький."', 'Мій дорогесенький.'),
 ('005_AOTRCampaign_02', 6, 'І більбо знайшов його.', 'І Більбо знайшов його.'),
 ('007_AOTRCampaign_03_a', 11, 'Мене затримали', 'Мене затримали.'),
 ('017_AOTRCampaignTTT_01', 16, 'якщо повернешся помреш.', 'якщо повернешся, помреш.'),
 ('018_AOTRCampaignTTT_02b', 10, 'Є інший шлях. потаємний. Темний шлях.', 'Є інший шлях. Потаємний. Темний шлях.'),
 ('027_AOTRCampaignROTK_01a', 8, 'Наша єдина перевага тепер' + '\n' + 'це його гордість.', 'Наша єдина перевага тепер' + '\n' + '— це його гордість.'),
 ('034_AOTRCampaignROTK_05b', 2, 'Відступайте! На 2-й ярус!', 'Відступайте! На другий ярус!'),
]

if __name__ == '__main__':
    _m.FIX = FIX
    _apply('--dry' in sys.argv)
