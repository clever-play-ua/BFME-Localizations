"""RotK campaign missions fully proofread on /review/rotk/ and imported (0.22: 1-3, 0.23: 4 7 12 14, 0.24: 5 6 8,
0.25: 9 10 11 13 = the whole campaign). Used by site_review_rotk.py (these missions are no longer listed) and
site_overview.py (marked «Вичитано»)."""
REVIEWED_MISSIONS = tuple(f'{n:03}' for n in range(1, 15))
