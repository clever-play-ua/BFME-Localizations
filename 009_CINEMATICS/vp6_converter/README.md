# VP6 converter for BFME1 (EA `.vp6` movies)

`vp6_convert.py` turns any video into an EA `.vp6` movie that **The Battle for Middle-earth (BFME1)** plays, with
optional burned-in (hard) subtitles. This document records everything we learned on 2026-11-28 while getting it to
work in the game, the hard limits we hit, and the parameters of EA's own movies, so the next person does not have to
rediscover any of it.

Status: **proven in BFME1** (re-encoded `tutorialworldmap.vp6`, burned text visible, plays at 640x480 and 1024x640).

---

## 1. TL;DR

| Question | Answer |
|---|---|
| Can BFME1 play re-encoded VP6? | **Yes**, if the file matches EA's layout (see §4). Earlier attempts failed because of the file layout, not the codec. |
| Codec | VP6, minor version **`vp60`** (EA used `vp60` for full movies, `vp61` for small UI clips). Every SAGE game uses the same codec - there is no "newer codec" in BFME2/RotWK/AoR. |
| Maximum size | **1024x640 plays. 1280x720 crashes the game.** The ceiling lies between them. |
| Best quality setting | `--quality 60` (VP6 quantiser index: **higher = better**, 63 is the maximum). |
| Keyframes | `--keyint 1` (every frame is a keyframe). The only mode with **zero** artifacts in BFME1. |
| Shape | The tutorial window displays the 640x480 movie stretched to ~**1.83:1**. Encode **anamorphic**: crop the source to 1.83:1 and squeeze it into the full stored frame, no letterbox. |
| Header timing | Write EA's own value **983010 / 32767** (= 30 fps). Proven. |
| Subtitles | Either burn them in with this script, or use BFME1's **native soft subtitles** (`SubTitleBlock`, §8) - no re-encode at all. |

---

## 2. Requirements - none (the folder is self-contained)

Everything ships in this folder; copy the whole `vp6_converter` folder anywhere (even a PC without Python or ffmpeg)
and it works:

| Path | What | Source / licence |
|---|---|---|
| `vp6_convert.exe` | the converter as a single **Windows** executable (Python built in, PyInstaller) | this repo |
| `vp6_convert.py` | the same converter as a script - **Linux / macOS** (`python3`, preinstalled on both) | this repo |
| `bin/<platform>/ffmpeg[.exe]` | static ffmpeg: decoding, scaling, subtitles (libass), PSNR check | see below, GPL (licence files to be added) |
| `bin/<platform>/nihav-encoder[.exe]` | VP6 encoder writing EA's container | nihav by Kostya Shishkov, AGPL-3.0 (licence file to be added), source: https://git.nihav.org |
| `build_nihav.sh` | builds nihav-encoder on Linux / macOS (pure Rust, `cargo build`) | this repo |
| `fonts/NotoSans-Regular.ttf` | default font for burned text and subtitles (Latin + Cyrillic) | Google Noto, SIL Open Font License |

The script picks `bin/<platform>/` automatically:

| Platform folder | ffmpeg | nihav-encoder |
|---|---|---|
| `windows-x64` | 7.1 "essentials" (gyan.dev) - **tested** | **ready** (from the BlueSky EA Video Compiler pack) - **tested** |
| `linux-x64` | 6.1.1 static (eugeneware/ffmpeg-static b6.1.1) | build once with `bash build_nihav.sh` |
| `linux-arm64` | 6.1.1 static (same source) | build once with `bash build_nihav.sh` |
| `macos-x64` (Intel) | 6.1.1 static (same source) | build once with `bash build_nihav.sh` |
| `macos-arm64` (Apple Silicon) | 6.1.1 static (same source) | build once with `bash build_nihav.sh` |

All five ffmpeg builds contain what the converter uses (checked in the binaries: VP6 decoder, yuv4mpeg, `scale`,
`subtitles`/libass, `psnr`). Some Linux/macOS builds lack `drawtext`, so the `--burn-text` marker is drawn through
libass too. The Linux/macOS binaries were not run on those systems yet - only the Windows set is tested end to end.

nihav for Linux/macOS: install Rust (`curl https://sh.rustup.rs -sSf | sh`), then `bash build_nihav.sh` in this
folder; it downloads the nihav sources, builds `nihav-encoder` and drops it into the right `bin/<platform>/`.
On macOS a downloaded `ffmpeg` may be blocked by Gatekeeper the first time: `xattr -d com.apple.quarantine bin/macos-*/ffmpeg`.
The script sets the executable bit itself if git checkout lost it.

Lookup order for the tools: `bin/<platform>/` first, `PATH` only as a fallback. ffprobe is not needed. Nothing has
to be installed on Windows. Verified on 2026-11-28 by running `vp6_convert.exe` from a copy of the folder with an
empty `PATH`.

Use `vp6_convert.exe ...` (Windows) and `python3 vp6_convert.py ...` (Linux/macOS) interchangeably in the examples.

Rebuild the exe after editing the script:
```
pyinstaller --onefile --clean --name vp6_convert --distpath . vp6_convert.py
```

---

## 3. Usage

### 3.1 Inspect a movie
```
python vp6_convert.py inspect "F:/BFME1/data/movies/tutorialworldmap.vp6"
python vp6_convert.py inspect "F:/BFME1/data/movies/*.vp6"
```
Prints container, codec, size, frame count, timing, keyframe count / median interval, largest frame chunk, chunk
types. Works for plain movies (`MVhd`) and alpha movies (`AVP6`).

### 3.2 Convert
```
python vp6_convert.py convert SOURCE -o OUTPUT.vp6 [options]
```

| Option | Default | Meaning |
|---|---|---|
| `--reference EA.vp6` | - | copy stored size and frame count from an EA movie (use the movie you are replacing) |
| `--size WxH` | reference, else `640x480` | stored size; multiples of 16. Max proven **1024x640**; bigger needs `--force` |
| `--display-aspect R` | `W/H` (square pixels) | the shape the game *displays*. BFME1 tutorial window: **1.83** |
| `--fit crop\|pad\|stretch` | `crop` | crop = fill the frame; pad = black bars; stretch = ignore the source shape |
| `--start S` | 0 | start time in the source (seconds) |
| `--duration S` / `--frames N` | reference / whole source | length |
| `--fps F` | 30 | output frame rate (EA movies are 30 fps) |
| `--timing ea\|native` | `ea` | `ea` writes 983010/32767 (30 fps) or 982027/32767 (29.97) like EA |
| `--quality Q` | **60** | VP6 quantiser 0-63, **higher is better** |
| `--keyint N` | **1** | 1 = every frame a keyframe (recommended). >1 = smaller file, the clip is split at scene cuts |
| `--scene-threshold T` | 0.30 | scene-cut sensitivity for `--keyint > 1` |
| `--min-psnr DB` / `--repair-rounds K` | 33 / 2 | `--keyint > 1`: frames whose quality falls below DB get their own keyframe |
| `--subtitles FILE.srt` | - | burn subtitles into the picture |
| `--sub-font-name`, `--sub-size` | Noto Sans, 22 | subtitle style (the family name must match `--font`) |
| `--burn-text TEXT` | - | burn a marker in the top-left corner (in-game test) |
| `--font FILE.ttf` | bundled `fonts/NotoSans-Regular.ttf` | font for subtitles / marker |
| `--install GAMEFILE` | - | copy the result over a game file; the old file is kept once as `*_ORIGINAL.vp6` |
| `--force` | off | allow sizes above 1024x640 |
| `--nihav-extra OPTS` | - | extra nihav VP6 options for experiments, e.g. `nohuffman` |
| `--workdir`, `--keep-temp` | temp | where the raw frames go (1024x640 x 2900 frames ≈ 2.9 GB) |

Text and subtitles are drawn **before** the anamorphic squeeze, so they have normal proportions after the game
stretches the movie.

### 3.3 Recipes
Replace the World Map tutorial, best quality, Ukrainian marker:
```
python vp6_convert.py convert new_footage.mkv -o tutorialworldmap.vp6 ^
    --reference "F:/BFME1/data/movies/tutorialworldmap.vp6" --size 1024x640 --display-aspect 1.83 ^
    --burn-text "УКР ТЕСТ" --font "C:/Windows/Fonts/arialbd.ttf" ^
    --install "F:/BFME1/data/movies/tutorialworldmap.vp6"
```
Hard-subbed copy of an EA movie at its own size (the source can be the EA `.vp6` itself):
```
python vp6_convert.py convert "F:/BFME1/data/movies/tutorialworldmap_ORIGINAL.vp6" -o tutorialworldmap.vp6 ^
    --reference "F:/BFME1/data/movies/tutorialworldmap_ORIGINAL.vp6" --subtitles worldmap_ua.srt ^
    --font "C:/Windows/Fonts/arialbd.ttf"
```
Smaller file (keyframes at scene cuts, ~half the size of all-keyframes):
```
python vp6_convert.py convert clip.mp4 -o clip.vp6 --keyint 27
```

The script ends with a report: header, keyframes, largest frame, **PSNR** of every frame against the prepared
source (35+ dB clean, 40+ dB visually transparent) and warnings if the largest frame approaches the crash limit.

---

## 4. The EA `.vp6` container (what BFME1 expects)

A movie is a flat sequence of chunks: `tag (4 bytes ASCII) + size (uint32 LE, includes these 8 bytes) + payload`.

### 4.1 `MVhd` - header (32 bytes, first chunk)
| Offset | Type | Field | EA value (tutorials) |
|---|---|---|---|
| 0 | char[4] | `MVhd` | |
| 4 | u32 | chunk size | 32 |
| 8 | char[4] | codec | `vp60` |
| 12 | u16 | width | 640 |
| 14 | u16 | height | 480 |
| 16 | u32 | frame count | e.g. 2900 |
| 20 | u32 | largest frame payload (chunk size − 8) | e.g. 121851 |
| 24 | u32 | rate denominator | 983010 |
| 28 | u32 | rate numerator | 32767 |

fps = denominator / numerator. EA used three values: `983010/32767` (30.000), `983019/32767` (30.000) and
`982027/32767` (29.970).

### 4.2 Frame chunks
| Tag | Meaning |
|---|---|
| `MV0K` | VP6 **keyframe** (intra frame) |
| `MV0F` | VP6 inter frame (predicted from previous frames) |

### 4.3 Alpha movies - `AVP6`
UI clips with transparency start with an 8-byte `AVP6` wrapper, then `MVhd` (colour) and `AVhd` (alpha), and
interleave `MV0K/MV0F` (colour) with `AV0K/AV0F` (alpha) frames. The converter does **not** produce alpha movies.

### 4.4 Audio chunks (not used, not tested)
EA's audio stream uses `SCHl` (header), `SCCl` (count), `SCDl` (data), `SCEl` (end). The toolkit's `VP6SHEN`
helper renames them to `SHEN`/`SCEN`/`SDEN`, the language-tagged variant some EA games expect. **BFME1 movies carry
no audio** (tutorial voice comes from separate dialogue events), so the converter writes video only (`-an`).
Embedded audio in BFME1 remains untested.

---

## 5. Reference: EA's own BFME1 movies (`F:\BFME1\data\movies`, patch 1.06)

Measured with `vp6_convert.py inspect`. Keyframe interval is the median distance between `MV0K` chunks.

| Group | Count | Codec | Size | Timing (den/num) | fps | Keyframe every | Largest frame | Example |
|---|---|---|---|---|---|---|---|---|
| Tutorials | 6 | vp60 | 640x480 | 983010/32767 | 30.000 | 30 frames | 133 440 B | `tutorialworldmap.vp6` |
| Story / campaign movies `200`-`239` | 40 | vp60 | 704x400 | 983019/32767 | 30.000 | 30 | 110 716 B | `200.vp6` |
| Online lobby faction clips | 5 | vp61 | 190x135 | 982027/32767 | 29.970 | 120 | 9 816 B | `movieonlinehomegondor.vp6` |
| Skirmish faction clips | 5 | vp61 | 110x100 | 982027/32767 | 29.970 | 120 | 4 092 B | `movieskirmishgondor.vp6` |
| Quick-match clips | 2 | vp60 | 140x140 | 982027/32767 | 29.970 | 17-30 | 11 728 B | `moviequickmatchfound.vp6` |
| Alpha portraits `101`-`170` (`AVP6`) | 117 | vp61 | 220x220 | 982027/32767 | 29.970 | - | - | `101_with_alpha.vp6` |
| Alpha book / UI (`AVP6`) | 9 | vp60 | 640x480 | 982027/32767 | 29.970 | - | - | `bookclose.vp6` |
| Alpha misc (`AVP6`) | 4 | vp60 | 384x272, 448x336, 128x128, 64x64 | 982027/32767 | 29.970 | - | - | `credits_with_alpha.vp6`, `loadingring.vp6` |

Tutorial details (originals):

| File | Frames | Length | Keyframes | Largest frame | File size |
|---|---|---|---|---|---|
| `tutorialworldmap.vp6` | 2900 | 1:36.7 | 107 | 121 860 B | 51.8 MB |
| `tutorialheroes.vp6` | 2200 | 1:13.3 | 83 | 61 460 B | 38.6 MB |
| `tutorialmovesandattacks.vp6` | 2975 | 1:39.2 | 107 | 133 440 B | 54.0 MB |
| `tutorialspecialpowers.vp6` | 2298 | 1:16.6 | 78 | 64 020 B | 46.7 MB |
| `tutorialbasesandunits.vp6` (original kept as `_tutorialbasesandunits.vp6`) | 4141 | 2:18.0 | 145 | - | 74.1 MB |
| `tutorialveterancy.vp6` (original kept as `_tutorialveterancy.vp6`) | 1952 | 1:05.1 | 70 | - | 37.0 MB |

For comparison: **Age of the Ring** (RotWK engine) ships its movies mostly at **1024x640**, `vp60`, with clean
timings (`25/1`, `24/1`, `24000/1001`) - re-encoded by the AoR team with modern tools. BFME2/RotWK originals are
704x400 `vp60` like BFME1.

---

## 6. What we found (2026-11-28)

### 6.1 Why the earlier attempts failed
The broken files from the September attempts (`tutorialveterancy.vp6`, compiled with the BlueSky batch) had:
* **1920x1072** - far above what BFME1 accepts (see 6.4);
* **no `MV0K` chunks at all** - every frame stored as `MV0F`, so the player never sees a keyframe;
* timing `30/1` instead of EA's `983010/32767`.

The codec was never the problem: it is `vp60` everywhere.

### 6.2 The working recipe
1. Decode / prepare frames with ffmpeg at the target size (yuv4mpeg, yuv420p).
2. Encode with `nihav-encoder --output-format ea --ostream0 encoder=vp6,version=vp60,key_int=…,quant=…`.
   nihav writes keyframes as `MV0K`, exactly like EA.
3. Rewrite `MVhd` bytes 24-31 to `983010, 32767`.
Variant "B" of the first test (EA timing) was verified in game. Variant "A" (nihav's own `30/1`) was not tried
in game, so the EA timing stays the default.

### 6.3 Quality - three separate problems, three fixes
| Symptom | Cause | Fix |
|---|---|---|
| Everything blocky ("low bitrate") | `quant=8` - nihav's quantiser index is **inverted**: higher = finer. | `--quality 60` (52 MB for 2900 frames at 640x480, ≈ EA's 51.8 MB) |
| Half-second block garbage after cuts and fades | nihav only places keyframes on a fixed schedule, never on a scene change; inter frames predicted across a cut/fade fall apart until the next keyframe. PSNR dropped to 16-20 dB on those frames. | split at scene cuts (ffmpeg scene score > 0.3) so every scene starts with `MV0K`, add keyframes where PSNR < 33 dB (fades) - `--keyint N` mode |
| Occasional artifacts in game although every frame checks clean (PSNR ≥ 33 dB in ffmpeg) | BFME1's old VP6 decoder decodes some of nihav's inter frames differently from ffmpeg; the error drifts until the next keyframe | **every frame a keyframe** (`--keyint 1`) - verified artifact-free in game; quality even rises (worst 42 dB) |
| Small blocks visible after the game stretches the picture | 640x480 is stretched ~2.5x on a 1440p screen; the game's decoder does no deblocking | bigger stored size: **1024x640** |

### 6.4 Size limit
| Stored size | All keyframes, quality 60, 2900 frames | Largest frame | Result in BFME1 |
|---|---|---|---|
| 640x480 | 120 MB | 92 KB | plays, clean |
| **1024x640** | **197 MB** | **162 KB** | **plays, clean - the best proven setting** |
| 1280x720 | 243 MB | 206 KB | **crashes the game** |
| 1920x1072 (September) | - | 89 KB (but no keyframes) | did not play |

Whether the ceiling is the frame **size in pixels** or the **largest frame chunk** is not yet known; both stay
below the tested values with 1024x640. The script refuses anything larger than 1024x640 without `--force` and
warns when a frame chunk exceeds 162 KB.

### 6.5 Display shape (anamorphic encoding)
Measured on a 2560x1440 screenshot of the tutorial screen: the movie occupies ~1615x880 px, i.e. **~1.83:1**,
although the file is 640x480 (4:3). The game simply stretches whatever it gets into that window. Therefore:
* letterboxing a 16:9 source inside 640x480 gives a thin strip with black bars (tested - looks wrong);
* the right way: crop the source to 1.83:1 and squeeze it into the full stored frame (`--display-aspect 1.83`,
  default `--fit crop`). After the game's stretch the proportions are correct and the whole window is filled.

Campaign movies (`200`-`239`, 704x400 = 1.76:1) are full-screen; measure their on-screen shape the same way before
choosing `--display-aspect` for them.

### 6.6 Test log
All tests replaced `F:\BFME1\data\movies\tutorialworldmap.vp6` (original kept as `tutorialworldmap_ORIGINAL.vp6`).
| Test | Content | Settings | Result |
|---|---|---|---|
| B | EA world map + marker «УКР ТЕСТ» | 640x480, keyint 27, quant 8, EA timing | plays, marker visible, very blocky |
| C | Avatar trailer (4K source, from 0:40, no audio) | 640x480 letterboxed, quant 60 | plays; black bars; block garbage after cuts |
| D | same | anamorphic 1.83, scene-cut keyframes, quant 60, 62 MB | plays; ~90 % clean, occasional artifacts |
| E | same | **all keyframes**, 640x480, 120 MB | plays, **no artifacts**; fine blocks after stretch |
| F | same | **all keyframes, 1024x640**, 197 MB | **plays, best picture** |
| G | same | all keyframes, 1280x720, 243 MB | **game crashes** |

---

### 6.7 Test environment
Everything in this document was verified on one machine, 2026-11-28:
* **BFME1 patch 1.06** (`_patch106.big`), with an HD mod installed (`F:\BFME1\HD\`, `lang\BTFME1_HD.big`) and the
  Ukrainian localization; English voice pack (`lang\englishaudio.big`).
* Screen **2560x1440**; the tutorial movie window measured ~1615x880 px on it (§6.5).
* Test movie: `data\movies\tutorialworldmap.vp6` (Tutorial → World Map), replaced as a loose file.
* Encoders: `bin/windows-x64/nihav-encoder.exe` and `bin/windows-x64/ffmpeg.exe` (§6.11).
The 1024x640 limit and the stretch factor may differ on other installs (no HD mod, other resolutions, other patch
levels); re-check with the same test movie when in doubt.

### 6.8 How BFME1 finds a movie
* The movie definitions live in `video.ini` inside `ini.big` (285 entries), e.g.
  ```
  Video TutorialWorldMap
      Filename = TutorialWorldMap
      Comment = "Tutorial movie for living world map."
  End
  ```
  `Filename` is resolved to `data\movies\<filename>.vp6` (case-insensitive). BFME1's movies are **loose files**
  in `data\movies\`, not packed in a `.big`.
* **Replacing a movie** = overwriting that file under the same name. No INI change is needed - this is the
  method used for every test here.
* **Adding a new movie** (new name) needs a new `Video` entry. Never edit `ini.big` itself: ship an overriding
  `video.ini` in the patch/localization archive instead (the same rule as for every other INI change in this repo).
* Subtitle INIs (`SubTitleBlock`, §8) are matched by the same name (`SubTitleBlock TutorialWorldMap`).

### 6.9 Open questions / next tests
| Question | How to test | Why it matters |
|---|---|---|
| Is the crash caused by **pixels** or by the **largest frame chunk**? | encode 1152x640 and 1024x704 at quality 60, and 1280x720 at a low quality (`--quality 30`, small chunks) | tells whether a bigger picture is possible at lower quality |
| Does nihav's own timing **`30/1`** play? (variant "A", never tried in game) | `--timing native` | if yes, the header patch is unnecessary |
| Native **24 fps** instead of converting to 30 | `--fps 24 --timing native` | film sources without duplicated frames |
| Does **`nohuffman`** remove the inter-frame drift? | `--keyint 27 --nihav-extra nohuffman` | would allow small files (≈ EA size) without all-keyframes |
| **Embedded audio** in a BFME1 movie | mux EA audio chunks (`SCHl`/`SCDl`…, see `VP6SHEN`, BlueSky batch) | dubbed movies without separate dialogue events |
| Screen shape of the **campaign movies** (`200`-`239`, 704x400) | screenshot in game, measure as in §6.5 | the right `--display-aspect` for them |
| Do **alpha** movies (`AVP6`) re-encode the same way? | nihav has no alpha output; would need a separate muxer | UI animations, portraits |
| Official **On2** encoder (gx.exe) vs nihav | BlueSky batch with the On2 codec installed | fallback if nihav ever produces an unplayable file |

### 6.10 Time and disk space
* Encoding 2900 frames at 640x480 took ~3 minutes on the test machine; 1024x640 all-keyframes noticeably
  longer (not timed precisely). nihav runs on one CPU core.
* Raw frames for the work step: 640x480 x 2900 ≈ 1.3 GB, 1024x640 x 2900 ≈ 2.9 GB in the temp folder
  (`--workdir` to put them elsewhere; deleted afterwards).
* Output: ≈ 52 MB (640x480, keyframe every 27), 120 MB (640x480 all keyframes), 197 MB (1024x640 all
  keyframes) for 1:36.7 of video.

### 6.11 Tool versions (as tested)
| Tool | Version |
|---|---|
| ffmpeg, Windows | 7.1 "essentials" build, gyan.dev (static) |
| ffmpeg, Linux / macOS | 6.1.1 static, eugeneware/ffmpeg-static release b6.1.1 (bundled, not yet run on those systems) |
| nihav-encoder, Windows | binary from the BlueSky "EA Video Compiler (fixed)" pack, file date 2024-01-22 |
| nihav source (for `build_nihav.sh`) | git.nihav.org snapshot (HEAD at build time) |
| Python for the exe | 3.10 (PyInstaller 6.21) |
When updating a tool, re-run one in-game test (B or F from §6.6) before trusting it.

## 7. Encoder notes (nihav)
`nihav-encoder --query-encoder-options vp6`:
* `key_int 0-128` - keyframe interval (0 = automatic, 1 = all keyframes)
* `[no]huffman` - Huffman entropy coding (untested in BFME1; default left as is)
* `version vp60|vp61|vp62` - use `vp60` (what EA used for full movies)
* `quant -1-63` - fixed quantiser, **63 = best quality**
* `mv_mode full|dia|hex`, `mv_range 0-30` - motion search (the script uses `hex`, 30)
* `[no]fast`

The BlueSky batch files in the same toolkit go another way (ffmpeg → XviD AVI → `gx.exe` with the official On2 VP6
codec → `nihav` remux → QuickBMS muxer). That path needs the On2 codec installed in Windows and was not needed for
the results above. If a future file shows decoder problems that `--keyint 1` cannot solve, encoding with the
official On2 encoder is the next thing to try.

---

## 7a. Building nihav-encoder

nihav (https://git.nihav.org, Kostya Shishkov, AGPL-3.0) is published as source only - there are no official
binaries. It is written in **pure Rust without C libraries**, so a build needs nothing but the Rust toolchain.
The Windows binary in `bin/windows-x64/` comes from the BlueSky pack and is the tested one; Linux and macOS binaries
have to be built.

### Source layout
`nihav-encoder` is a separate repository that refers to the codec crates by relative path (`../nihav-core`, ...),
so it must sit **inside** the `nihav` checkout:
```
nihav/                    <- https://git.nihav.org/?p=nihav.git
  nihav-core/ nihav-duck/ ... (codec crates; VP6 lives in nihav-duck)
  nihav-encoder/          <- https://git.nihav.org/?p=nihav-encoder.git
```
`git clone` over https does not work on that server; download gitweb snapshots instead:
```
curl -L -o nihav.tgz         "https://git.nihav.org/?p=nihav.git;a=snapshot;h=HEAD;sf=tgz"
curl -L -o nihav-encoder.tgz "https://git.nihav.org/?p=nihav-encoder.git;a=snapshot;h=HEAD;sf=tgz"
```

### On Linux / macOS (local)
```
curl https://sh.rustup.rs -sSf | sh      # Rust, once
bash build_nihav.sh                      # in this folder
```
The script downloads both snapshots, nests them, runs `cargo build --release` in `nihav/nihav-encoder` and copies
the result to `bin/<platform>/nihav-encoder` (platform detected from `uname`). Check:
`bin/<platform>/nihav-encoder --query-encoder-options vp6` must list `key_int`, `version`, `quant`.

### On Windows (local, if the bundled binary ever has to be replaced)
Install Rust from https://rustup.rs, unpack the two snapshots as above, then in `nihav\nihav-encoder`:
`cargo build --release` → `target\release\nihav-encoder.exe` → `bin\windows-x64\`.

### Cross-compiling
* **Linux from anywhere**: the static musl targets need no system libraries:
  `rustup target add x86_64-unknown-linux-musl aarch64-unknown-linux-musl`, then
  `cargo build --release --target x86_64-unknown-linux-musl` (aarch64 needs a linker, e.g. `cargo zigbuild`
  from `cargo install cargo-zigbuild` + `pip install ziglang`).
* **macOS** binaries are only reliable when built **on a Mac**: linking needs Apple's SDK. On one Mac both
  architectures can be built: `rustup target add x86_64-apple-darwin aarch64-apple-darwin` and
  `cargo build --release --target <target>` for each (optionally `lipo -create` them into one universal binary).

### On GitHub Actions (all four binaries without owning a Mac)
Yes - GitHub provides macOS runners (`macos-14` / `macos-15` are Apple Silicon and can also build the Intel target,
as above) and Linux runners (`ubuntu-24.04` x64, `ubuntu-24.04-arm` arm64; arm64 runners are free for public
repositories). A workflow like this (save as `.github/workflows/build-nihav.yml`, run it from the Actions tab, then
download the artifacts into `bin/`):
```yaml
name: build-nihav
on: workflow_dispatch
jobs:
  build:
    strategy:
      matrix:
        include:
          - { os: ubuntu-24.04,     target: x86_64-unknown-linux-musl,  dir: linux-x64 }
          - { os: ubuntu-24.04-arm, target: aarch64-unknown-linux-musl, dir: linux-arm64 }
          - { os: macos-14,         target: x86_64-apple-darwin,        dir: macos-x64 }
          - { os: macos-14,         target: aarch64-apple-darwin,       dir: macos-arm64 }
    runs-on: ${{ matrix.os }}
    steps:
      - uses: dtolnay/rust-toolchain@stable
        with: { targets: "${{ matrix.target }}" }
      - name: fetch sources
        run: |
          for r in nihav nihav-encoder; do
            curl -sSL -o $r.tgz "https://git.nihav.org/?p=$r.git;a=snapshot;h=HEAD;sf=tgz"
            mkdir $r && tar -xzf $r.tgz -C $r --strip-components=1
          done
          mv nihav-encoder nihav/
      - name: musl tools (Linux)
        if: runner.os == 'Linux'
        run: sudo apt-get update && sudo apt-get install -y musl-tools
      - name: build
        run: cd nihav/nihav-encoder && cargo build --release --target ${{ matrix.target }}
      - uses: actions/upload-artifact@v4
        with:
          name: nihav-encoder-${{ matrix.dir }}
          path: nihav/nihav-encoder/target/${{ matrix.target }}/release/nihav-encoder
```
After downloading, put each file into `bin/<dir>/nihav-encoder` (artifacts lose the executable bit; the converter
restores it, or `chmod +x`).

### Licences to ship with the binaries
Both tools are copyleft: ffmpeg static builds are GPL, nihav is AGPL-3.0. When the binaries are redistributed, add
their licence texts (and the nihav source link) to this folder.

## 8. Alternative: native soft subtitles (no re-encode)
BFME1 already has a subtitle system for movies - EA uses it for the tutorials and campaign intros. Each movie can
have an INI block (copies in `000_TOOLKIT/movies/*.ini`):
```
SubTitleBlock TutorialWorldMap
    FontName = Albertus MT
    FontPitch = 38
    SubTitleType = CINEMA
    LineTable = 0.0 0.03125 0.0625 ...
    SubTitle = Label: MTutori_GonO039a Color: R:255 G:255 B:255 Style: SOLID Align: CENTER Line:12  StartFrame: 142 EndFrame 252
    ...
End
```
The text comes from the CSF label `SUBTITLE:<Label>`; frames are counted at the movie's own frame rate. All 118
labels used by these INIs are already translated in the Ukrainian toolkit strings. Note the syntax differs from
BFME2/RotWK/AoR, which use `SubTitles <Video>` with `SubTitle = Label:X ... StartFrame:N EndFrame:M` (see
`009_CINEMATICS/subtitles/game/`). Soft subtitles follow the game's font substitution rules (one font for all
UI text - see the font notes of the BFME1 localization), so they never fight the rest of the interface.

Use hard subtitles (this script) when you replace the picture anyway, need text the INI system cannot show, or want
the subtitles to look exactly the same everywhere.

---

## 9. Related work in this repo (BFME2 / RotWK / Age of the Ring)
The same container is used by the later games; tools and data from the AoR Ukrainian localization:
| Path | What |
|---|---|
| `008_AoR/AoR_10/tools/ea_vp6_tool.py` | reads EA `.vp6` and strips the **embedded audio** chunks (AoR movies carry their audio inside the file, unlike BFME1's); used to build the review pack |
| `008_AoR/AoR_10/tools/build_movie_review.py` | AoR movie → mp4 (picture from the `.vp6`, voice from the DialogEvent mp3) for proofreading |
| `009_CINEMATICS/subtitles/game/` | AoR **soft subtitles**: `SubTitles <Video>` INIs + `SUBTITLE:` strings (RotWK syntax, §8) |
| `009_CINEMATICS/README.md` | the AoR cinematics package (videos, srt, JSON, game files) |
AoR's own movies are 1024x640 `vp60` with modern timings (§5) - the RotWK engine plays them; that is where the
1024x640 size for the BFME1 test came from.

## 10. Files
| File | What |
|---|---|
| `vp6_convert.exe` | the converter, standalone (`inspect`, `convert`) |
| `vp6_convert.py` | the converter source |
| `bin/<platform>/ffmpeg`, `bin/<platform>/nihav-encoder` | bundled tools (Windows, Linux, macOS; x64 / arm64) |
| `build_nihav.sh` | builds nihav-encoder on Linux / macOS |
| `fonts/NotoSans-Regular.ttf` | bundled default font |
| `README.md` | this document |
| `../../000_TOOLKIT/EA VIDEO COMPILER BY BLUESKY (FIXED)/` | original source of nihav-encoder; gx.exe, On2 codec installer, BlueSky batch files |
| `../../000_TOOLKIT/movies/*.ini` | EA's BFME1 movie subtitle INIs |
