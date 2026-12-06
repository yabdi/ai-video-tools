# ai-video-tools

A data-driven pipeline for AI video scenes and films: every script that generates,
builds, mixes, captions and quality-checks a cut, kept apart from the footage.

The tools live here. The **footage, prompts, scores and cuts** live in the working
tree `~/my-ai-video`. This repo is versioned; the working tree is data.

## Install

```bash
git clone https://github.com/yabdi/ai-video-tools ai-video-tools && cd ai-video-tools
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
./install.sh          # checks what is missing, then links the 37 aiv-* commands
```

`install.sh` looks for ffmpeg/ffprobe, a usable python3, this repo's venv, and the `asr`
transcriber the verification lanes call. It links the commands either way but exits non-zero
and names what is missing, so a broken setup fails loudly instead of half-working.

**Prerequisites:** Linux or macOS, bash, ffmpeg/ffprobe on PATH, python 3.10+ (3.12 is what
this was developed on). No GPU is needed to build, mix, caption or verify — only to *generate*.

## Quickstart

```bash
cd examples/first-scene
aiv-info                          # which lane am I in? -> scene/grid
aiv-score --out score.wav --dur 10
aiv-build                         # -> final.mp4 + segments/
```

That builds a two-shot scene from solid-colour clips in about ten seconds, exercising
normalise -> concat -> mix -> master -> segment. Nothing in it needs an account. Replace
`clips/` with your own takes to make it real; `examples/first-scene/README.md` lists what
each data file is for.

## What you need accounts for

Building, mixing, captioning, verifying and segmenting are **local and free**. Generating
footage is not — the generation tools call hosted APIs and each needs its own credential,
read from a file and never printed:

| Tool | Service | Credential |
|---|---|---|
| `aiv-generate` | QwenCloud / DashScope (Wan) | `~/.config/qwencloud/token` |
| `aiv-render` | Venice (MiniMax) | `~/.config/venice/.env` |
| `aiv-face`, `aiv-qa-tool` (vision pass) | Google Gemini | `~/.config/gemini/token` |

Swapping in a different provider means editing the one `tools/` script for that lane; nothing
else in the pipeline knows which service made a clip.

## Lanes, not one script per episode

Six episodes used to carry six copies of the same pipeline. There are now three
implementations, and everything that differed between episodes is **data in the
project folder**:

| Lane | Used by | Pipeline |
|---|---|---|
| `scene/grid` | scenes 3, 4, 5 | every shot exactly `shot_len` (5 s), so the boundaries ARE the segments |
| `scene/timeline` | scenes 6, 7 | beats cut to speech; lengths come from `beats.tsv` |
| `scene/music` | music videos | cuts sit on the song's bar grid; the song is the only audio |
| `scene/wan-legacy` | scene 2 | the alley: direct concat, separate voice track, 3 cuts |

Shared by all lanes: `scene/levels.py` (the gain table) and `scene/scores/` (one file
per score, chosen per episode — `alley`, `noir`, `morning`, `episode`).

### What lives where

| | Code (this repo) | Data (`~/my-ai-video/<episode>`) |
|---|---|---|
| which lane | — | `.aiv` → `scene/grid`, `scene/timeline`, … |
| numbers | — | `build.conf` — `shot_len`, `score`, `room`, `episode`, `target`, `cap`, `score_gen`, `ref_sal`, `ref_mina` |
| per-beat gain | `aiv-levels` | `gains.tsv` (key, gain, the measured line) |
| segment labels | — | `names.txt` (grid lane) |
| the beat grid | `aiv-beats` | `beats.conf` (`bpm`, `phase`, `bar`, `bars`) |
| the cut list | `plan.py` | `shots.tsv` (`shot TAB bars`, music lane) |
| shot references | `aiv-render` | `refs.tsv` (shot → images in Image-N order) |
| graphs | — | `shots*.txt`, `mix-*.txt`, `beats*.tsv` |
| score composition | `scene/scores/*.py` | selected by `build.conf` `score_gen=` |

So a re-take changes `gains.tsv` (via `aiv-levels --write`), never a script; a new
episode is a new `build.conf` plus its shot lists and audio.

## The `.aiv` contract

A project folder holds the data and a one-line `.aiv` naming the lane:

```
$ cat ~/my-ai-video/"scene 7"/.aiv
scene/timeline
```

Every command reads it, exports `AIV_TOOLS` as the lane directory, and **cd's into the
data folder before doing anything**. That is why moving the scripts out of the working
tree changed no path logic inside them.

| Data folder | `.aiv` |
|---|---|
| `scene 2` | `scene/wan-legacy` |
| `scene 3`, `scene 4`, `scene 5` | `scene/grid` |
| `scene 6`, `scene 7` | `scene/timeline` |
| a music video | `scene/music` |
| `Film/06_assembly` | `film` |

Run a command from inside the project folder, or point one at it:
`AIV_DIR=~/my-ai-video/"scene 7" aiv-build cn`.

**What a project holds** — data, never code:

| File | Holds |
|---|---|
| `build.conf` | the numbers: `shot_len`, score, loudness target, `episode=`, `series=` |
| `shots.txt` | the shot list, in order, as ffmpeg concat lines |
| `gains.tsv` | the per-take gain table `aiv-levels` measures and `aiv-mix` reads |
| `names.txt` | the display name per shot, used for segment filenames |
| `refs.tsv` | which reference plates each shot gets |
| `cast.tsv` | role → display name → reference plate (read by `aiv-render`, `aiv-qa-tool`) |
| `mix-final.txt` | the ffmpeg filter graph that mixes picture audio with the score |
| `shots.tsv` | the music lane's cut list: `shot` TAB `bars`, in order |
| `beats.conf` | the music lane's grid, written by `aiv-beats` |
| `film.conf` | a film's movements, for the `film` lane (see below) |

The cast and the series name are data for the same reason the numbers are: a new character
is a line in `cast.tsv`, and the title card, share card and credits all read
`build.conf` `series=`.

## Plugins — lanes this repo does not ship

The commands resolve the lane from the `.aiv` profile, wherever that lane lives. If this
repo does not ship it, a **plugin** may: a separate repo with its own `lib/` and its own lane
folders, linked in as a subdirectory of `plugins/`.

```bash
ln -s ~/code/ai-video-tools-adult plugins/adult     # gitignored on purpose
aiv-info                                            # -> profile adult/scene-01
                                                    #    plugin  …/plugins/adult
```

Every command follows the same search: **a lane this repo ships wins**, otherwise the plugin
roots are tried in order. `AIV_PLUGINS` overrides the search with a colon-separated list of
repo roots, for when you would rather not link anything:

```bash
AIV_PLUGINS=~/code/ai-video-tools-adult aiv-build
```

`AIV_REPO` keeps pointing at *this* repo while a plugin lane runs, because the lane's scripts
find the prelude by walking up to `lib/common.sh` and the shared code — `scene/levels.py`,
`scene/scores/` — lives here. Only `AIV_TOOLS` and `AIV_BUILD_SH` point into the plugin.

`plugins/` is gitignored so a checkout can never accidentally publish a private lane. A
plugin is one repo root per directory; it needs `lib/common.sh` and the lane folder matching
the profile (`adult/scene-01/` for the profile `adult/scene-01`).

## Commands

### Per episode — run from the episode folder

| Command | Does |
|---|---|
| `aiv-build [en\|cn\|ko]` | concat → mix → `final.mp4` + `segments/` |
| `aiv-render <shot> [en\|cn\|ko]` | render one beat from `refs.tsv` (grid lane) |
| `aiv-render` / `aiv-render-cn` | render every missing beat (timeline lane, Venice) |
| `aiv-resume-cn` | resume an interrupted Mandarin render |
| `aiv-levels [--write]` | measure per-take gain; `--write` regenerates `gains.tsv` |
| `aiv-mix`, `aiv-mix-ko` | rebuild the duck mix graph from measured line windows |
| `aiv-score` | synthesise the score named by `build.conf` |
| `aiv-room` | build the room-tone bed |
| `aiv-analyze <clip>` | measure a clip's audio |
| `aiv-timeline` | cut beats to speech → `beats.tsv` |
| `aiv-subs [--offset s]` | the English caption file (SRT) from word timings |
| `aiv-title [en\|cn]` | wrap a cut in its episode card (`episode=` numbers it) |
| `aiv-prompts`, `aiv-prompts-cn` | regenerate the prompt files for every beat |
| `aiv-whatsapp` | the WhatsApp share copy |
| `aiv-beats` | find the song's bar grid → `beats.conf` (music lane) |
| `aiv-render-all [-j N]` | render every missing take, resumable, duration-checked (music lane) |
| `aiv-verify` | probe → decode → loudness → frame sheet → ASR |
| `aiv-qa [cut\|take <clip>\|free]` | continuity gate before publishing |

A command a given episode does not have says so plainly — `scene 2` has no gain table
and no `levels.py`; the timeline lane has no `mkmix.py`.

### The film (`film/`) — run from `Film/06_assembly`

`aiv-build [en|cn|ko]` (the 90 s cut, from `film.conf`) · `aiv-film [en|cn|ko]` (the same
builder on `film-180.conf`, the four-movement 3:05 cut) · `aiv-film-credits` (series card +
THE END) · `aiv-film-segments` (re-cut the English review segments from an existing master,
without rebuilding it — **English only by policy**: a localised cut ships the caption file
instead, which the platform translates) · `aiv-film-burn` · `aiv-film-verify`.
`AIV_FILM_CONF` picks the manifest for any of them.

**The film is data.** The manifest in the assembly folder carries the shape:

```
len1=30.000                # movement 1 is exactly this long, whatever its shots measured
grid_len=5.000             # every later movement contributes whole grid steps
names=segments-90.txt      # segment names, one per line, in order

en  <master>  <segment dir>  <boundary shot list>  path|len;path|len;…
```

Add a movement by adding `path|len` to the row, or add a cut by adding a row. Both the
join and the segmentation read it, so `aiv-build`, `aiv-film` and `aiv-film-segments` share
one implementation of the boundaries.

### Generation, chaining, QA (`tools/`)

`aiv-generate` (Wan/QwenCloud) · `aiv-face` (Gemini) · `aiv-ref` (reference edits) ·
`aiv-local` (LTX fallback, **different venv**) · `aiv-legacy` · `aiv-chain` ·
`aiv-chain-diner` (run from the working-tree root) ·
`aiv-qa-tool`.

## Interpreters

| What | Uses |
|---|---|
| Almost everything | `.venv` in this repo (`requirements.txt`) |
| `aiv-local` | `~/.venvs/video` — torch + diffusers (`AIV_LOCAL_PY` overrides) |
| `aiv-verify`, ASR passes | the `asr` command — [tools/asr.py](tools/asr.py) in this repo, with its own deps in [requirements-asr.txt](requirements-asr.txt) |

`asr` is a single file: faster-whisper, prints the confidence numbers with each segment so
you can tell invented speech from real speech. Install it into its own venv and put it on
PATH, or point the lanes at any transcriber with the same CLI:

```bash
python3 -m venv ~/.venvs/asr && ~/.venvs/asr/bin/pip install -r requirements-asr.txt
./install.sh --with-asr        # links tools/asr.py as `asr` in ~/.local/bin
```

## Layout

```
bin/            the aiv-* commands (installed as symlinks)
lib/common.sh   the prelude: repo, python, lane, cd into the data folder
lib/aivconf.py  the one reader for build.conf, shared by the python builders
tools/          generation, chaining, QA gate, and asr.py (the transcriber)
examples/       first-scene (smallest project that builds), music-loop (the music lane)
scene/
  grid/         fixed-grid pipeline (3, 4, 5): build, render, levels, mix, verify
  timeline/     beats-to-speech pipeline (6, 7): build, render, subs, title, qa
  music/        bar-grid music videos: beats, plan, build, render-all, verify
  wan-legacy/   scene 2's original pipeline
  levels.py     the gain table, shared by every lane
  scores/       one score composition per album of episodes
film/           the join builder (manifest-driven), segments, credits, captions
```

## Verified

Proved, not asserted: all 14 cuts (6 episodes × en/cn, plus scene 2's ko and scene 3's
ko) were rebuilt through the new lanes and compared byte-for-byte with the published
`final*.mp4`.

**13 of 14 are md5-identical.** The fourteenth, scene 7's Mandarin, cannot build at all
for a pre-existing reason: its `shots-cn.txt` still names the replaced `s33-close.mp4`
take. The Mandarin master for Episode 3 is stale behind the English one, as its README
says.

The refactor also **repaired a latent drift** it exposed: `scene 4` and `scene 5` had
no Mandarin rows in their gain table, so every cn take fell back to 0 dB and their
published cn cuts could no longer be reproduced (the pre-refactor code produced the
same wrong audio). `aiv-levels --write` measured the cn takes into `gains.tsv`, and both
cuts now rebuild byte-identical to what shipped.

## The music lane — cuts on the song, not on a shot length

`scene/music` builds a music video: the picture is cut to the song's bar grid, the song is
the only audio, and there is no dialogue to level, no score to synthesise and no ducking
to graph. It exists because the grid lane's fixed `shot_len` cannot hold a musical grid
(126 BPM in 4/4 is 1.905 s a bar, 134.62 BPM is 1.783) and its mix stage is built around
native dialogue.

```bash
cd examples/music-loop
./make-demo.sh      # three 8 s takes + a 24 s click track at exactly 120 BPM
aiv-beats           # -> 120.0 BPM, bar 2.000 s, writes beats.conf
aiv-build           # -> final.mp4 + one segment per cut
aiv-verify          # decode, loudness, every take long enough, frame sheet
```

| File | Holds |
|---|---|
| `build.conf` | `song=`, `punch=`, `split_bars=`, `target=`, `peak=`, `grade=`, `fade_*`, `duration=`, `resolution=` |
| `beats.conf` | written by `aiv-beats`: `bpm= phase= bar= bars=` |
| `shots.tsv` | `<shot> TAB <bars>` — the cut list, in order; an optional third column is the take length to render (a 2-bar insert can be a 4 s take) |
| `refs.tsv` | `<shot> TAB <plate> <plate>` — Image-N order, only the people in frame |
| `prompts/<shot>.txt` | one prompt per shot; a music video has no line to re-shoot |
| `clips/<shot>.mp4` | one take per shot |

`plan.py` turns the bar counts into cut times from the first downbeat (cut 0 is time 0,
cut *n* is `phase + Σbars × bar`), splits each shot into `split_bars` chunks with the
second chunk punched in (`punch=0.85`), so consecutive cuts read as two camera angles
rather than a repeated take. Every segment gets the same grade — that is what makes
separately rendered takes look like one film — then the concat is a stream copy and the
song is mastered underneath: static gain to `target=`, a true-peak limiter at `peak=`,
fades at both ends, and one measured correction pass, because peak-limited material
lands under the target by a fraction of a unit.

`aiv-beats` estimates tempo from the **phase coherence** of the transients — not a pulse
sum, which prefers double tempo, and not an autocorrelation peak, which is too broad to
resolve 1 % on a 4-minute track — and resolves the octave against a broad prior around
120 BPM. It prints that coherence: below ~0.15 the grid is a guess, and `--bpm`/`--phase`
are there to be set by hand. `plan.py` then refuses a shot list that does not add up to
the song within one bar, so a wrong grid is caught before an encoding pass, not after.

Generation is the same `aiv-generate` as everywhere else: `aiv-render <shot>` for one
take, `aiv-render-all` for the pool (default 8 in flight, resumable, per-take retry, and a
duration probe on every file that lands — a truncated take is the failure a frame sheet
does not show).

`model=auto` is the default and it is a cost rule: a shot with **no plate** (aerial,
insert, crowd) has nothing to keep consistent, so it renders on `wan2.2-t2v-plus` at 480P
($0.02/s, fixed 5 s); a shot **with** a plate is identity work and stays on Wan 3.0's
reference images ($0.07/s at 720P). `aiv-render-all --check` prints the model, resolution
and cost per take from `lib/prices.tsv` — a dated snapshot, not a quote. Pin `model=` and
`resolution=` in `build.conf` to override.

One Wan 2.2 gotcha worth the README line: it rejects a `duration` field and picks its own
resolution, so the cheap call is `aiv-generate --model wan2.2-t2v-plus --size 832*480
--duration auto`. Without `--size` it returns 1080P and bills $0.10/s.

The continuity gate works here too, because it reads the cast and the cut table rather
than the drama's naming: with a `cast.tsv` (role, display, plate) and the `cuts.tsv` the
build writes, `aiv-qa-tool --scene . --all --no-vision` re-identifies faces against the
plates and flags a duplicate or a stranger per shot — free, local, no model call, and
about ten minutes for forty shots on a laptop CPU.

## Adding an episode

1. `mkdir ~/my-ai-video/"scene 8"`, write its `.aiv` (`scene/grid`, `scene/timeline` or
   `scene/music`).
2. Add `build.conf` with its numbers, `shots.txt` + `prompts/en/`, `clips/`.
3. `aiv-mix` (or write `mix-*.txt`), `aiv-levels --write`, then `aiv-build`.
4. Timeline episodes also need `aiv-timeline` first; grid episodes need `names.txt`.

## Credentials

Referenced, never printed or committed. Each generation tool reads its own file:
`~/.config/qwencloud/token`, `~/.config/venice/.env`, `~/.config/gemini/token`. Reference
photos and footage stay local — nothing but the prompt and the reference images you choose
to send leaves the machine.

## Licence

MIT — see [LICENSE](LICENSE). The *code* is yours to use, change and redistribute.

That does not cover what it talks to: the hosted generation services have their own terms,
and any model weights you run locally keep their own licences. Nothing here ships weights.
