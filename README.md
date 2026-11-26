# ai-video-tools

Every script that generates, builders, mixes, captions and quality-checks the
**"Most Mornings"** AI-video series — kept apart from the footage.

The tools live here. The **footage, prompts, scores and cuts** live in the working
tree `~/my-ai-video`. This repo is versioned; the working tree is data.

## Install

```bash
./install.sh          # links the aiv-* commands into ~/.local/bin
aiv-info              # from inside a project folder: what lane am I in?
```

## Lanes, not one script per episode

Six episodes used to carry six copies of the same pipeline. There are now three
implementations, and everything that differed between episodes is **data in the
project folder**:

| Lane | Used by | Pipeline |
|---|---|---|
| `scene/grid` | scenes 3, 4, 5 | every shot exactly `shot_len` (5 s), so the boundaries ARE the segments |
| `scene/timeline` | scenes 6, 7 | beats cut to speech; lengths come from `beats.tsv` |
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
| `Film/06_assembly` | `film` |
| `adult/scene-01`, `adult/train` | `adult/scene-01`, `adult/train` |

Run a command from inside the project folder, or point one at it:
`AIV_DIR=~/my-ai-video/"scene 7" aiv-build cn`.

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
| `aiv-subs` | both caption tracks from word timings |
| `aiv-title [en\|cn]` | wrap a cut in its episode card (`episode=` numbers it) |
| `aiv-prompts`, `aiv-prompts-cn` | regenerate the prompt files for every beat |
| `aiv-whatsapp` | the WhatsApp share copy |
| `aiv-verify` | probe → decode → loudness → frame sheet → ASR |
| `aiv-qa [cut\|take <clip>\|free]` | continuity gate before publishing |

A command a given episode does not have says so plainly — `scene 2` has no gain table
and no `levels.py`; the timeline lane has no `mkmix.py`.

### The film (`film/`) — run from `Film/06_assembly`

`aiv-film [en|cn|ko]` (the four-movement join) · `aiv-film-credits` (title + THE END) ·
`aiv-subs-full` (full English captions) · `aiv-subs-cn` · `aiv-film-burn` ·
`aiv-film-verify` · `aiv-film-v1` (the older 90 s builder).

### Generation, chaining, QA (`tools/`)

`aiv-generate` (Wan/QwenCloud) · `aiv-face` (Gemini) · `aiv-ref` (reference edits) ·
`aiv-local` (LTX fallback, **different venv**) · `aiv-legacy` · `aiv-chain` ·
`aiv-chain-diner` · `aiv-chain-scene5` (run these two from the working-tree root) ·
`aiv-qa-tool` · `aiv-dataset`.

### The adult branch (`adult/`)

`aiv-adult-build` (from `adult/scene-01`) · `aiv-train`, `aiv-train-eval`,
`aiv-train-bootstrap` (from `adult/train`; these run on the pod).

## Interpreters

| What | Uses |
|---|---|
| Almost everything | `.venv` in this repo (`requirements.txt`) |
| `aiv-local` | `~/.venvs/video` — torch + diffusers (`AIV_LOCAL_PY` overrides) |
| `aiv-verify`, ASR passes | the global `asr` command in `~/.local/bin` |

## Layout

```
bin/            the aiv-* commands (installed as symlinks)
lib/common.sh   the prelude: repo, python, lane, cd into the data folder
lib/aivconf.py  the one reader for build.conf, shared by the python builders
tools/          generation, chaining, QA gate, dataset builder
scene/
  grid/         fixed-grid pipeline (3, 4, 5): build, render, levels, mix, verify
  timeline/     beats-to-speech pipeline (6, 7): build, render, subs, title, qa
  wan-legacy/   scene 2's original pipeline
  levels.py     the gain table, shared by every lane
  scores/       one score composition per album of episodes
film/           the four-movement join, credits, captions
adult/          LoRA branch: dataset, training, scene-01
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

## Adding an episode

1. `mkdir ~/my-ai-video/"scene 8"`, write its `.aiv` (`scene/grid` or `scene/timeline`).
2. Add `build.conf` with its numbers, `shots.txt` + `prompts/en/`, `clips/`.
3. `aiv-mix` (or write `mix-*.txt`), `aiv-levels --write`, then `aiv-build`.
4. Timeline episodes also need `aiv-timeline` first; grid episodes need `names.txt`.

## Credentials

Referenced, never printed or committed: QwenCloud `~/.config/qwencloud/token`,
Gemini `~/.config/gemini/token`. Reference photos stay local.
