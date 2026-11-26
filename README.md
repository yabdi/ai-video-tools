# ai-video-tools

Every script that generates, builders, mixes, captions and quality-checks the
**"Most Mornings"** AI-video series — kept apart from the footage.

The tools live here. The **footage, prompts, scores and cuts** live in the working
tree `~/my-ai-video` (clips, `final.mp4`, masters, `Film/`). This repo is versioned;
the working tree is data and is not.

## Install

```bash
./install.sh          # links the aiv-* commands into ~/.local/bin
aiv-info              # from inside a project folder: what profile am I in?
```

The commands are symlinks to `bin/`, so editing a script here takes effect
immediately — there is nothing to rebuild.

## The `.aiv` contract

A project folder holds the data and a one-line `.aiv` file naming the script set
that operates on it:

```
$ cat ~/my-ai-video/"scene 7"/.aiv
scene/scene-7
```

Every `aiv-*` command reads that file, exports `AIV_TOOLS` as the script set, and
**cd's into the data folder before doing anything**. That is the whole trick: the
scripts were always written against CWD-relative paths (`clips/`, `beats.tsv`,
`final.mp4`), so moving them out of the working tree changed no path logic inside
them.

| Data folder | `.aiv` |
|---|---|
| `~/my-ai-video/scene 2` … `scene 7` | `scene/scene-2` … `scene/scene-7` |
| `~/my-ai-video/Film/06_assembly` | `film` |
| `~/my-ai-video/adult/scene-01` | `adult/scene-01` |
| `~/my-ai-video/adult/train` | `adult/train` |

Run a command from inside the project folder. To point at one from elsewhere:

```bash
AIV_DIR=~/my-ai-video/"scene 7" aiv-build cn
```

## Commands

### Per episode (`scene/scene-N/`)

These operate on the scene in the current directory.

| Command | Does |
|---|---|
| `aiv-build [en\|cn\|ko]` | concat → mix → `final.mp4` + `segments/` |
| `aiv-render <shot> [en\|cn\|ko]` | render one beat (Wan lane, scenes 2–5) |
| `aiv-render` / `aiv-render-cn` | render every missing beat (Venice lane, scenes 6–7) |
| `aiv-resume-cn` | resume an interrupted Mandarin render |
| `aiv-levels [--write]` | measure per-take gain; `--write` updates `build.sh` |
| `aiv-mix`, `aiv-mix-ko` | rebuild the duck mix graph from measured line windows |
| `aiv-score`, `aiv-room` | synthesise the score / build the room-tone bed |
| `aiv-analyze <clip>` | measure a clip's audio |
| `aiv-timeline` | cut beats to speech → `beats.tsv` (non-grid scenes) |
| `aiv-subs` | both caption tracks from word timings |
| `aiv-title [en\|cn]` | wrap a cut in its episode card |
| `aiv-prompts`, `aiv-prompts-cn` | regenerate the prompt files for every beat |
| `aiv-whatsapp` | the WhatsApp share copy |
| `aiv-verify` | probe → decode → loudness → frame sheet → ASR |
| `aiv-qa [cut\|take <clip>\|free]` | continuity gate before publishing |

A command that a given episode does not have says so plainly — `scene 2` has no
`levels.py`, `scene 6` has no `mkmix.py`.

### The film (`film/`)

Run from `~/my-ai-video/Film/06_assembly`.

| Command | Does |
|---|---|
| `aiv-film [en\|cn\|ko]` | join the four movements into the film |
| `aiv-film-credits [en\|cn\|ko]` | add the 3 s title + "THE END" card |
| `aiv-subs-full` | the full-length English caption track |
| `aiv-subs-cn` | the Mandarin caption track |
| `aiv-film-subs-v1` | the older 90 s caption builder |
| `aiv-film-burn` | burn subtitles into a cut |
| `aiv-film-verify` | verify the assembled film |
| `aiv-film-v1` | the older 90 s builder (kept for reference) |

### Generation, chaining and QA (`tools/`)

| Command | Does |
|---|---|
| `aiv-generate` | one clip with Wan 3.0 / QwenCloud |
| `aiv-face` | one face clip with Gemini |
| `aiv-ref` | edit a reference image — identity, expression, wardrobe |
| `aiv-local` | local LTX-Video fallback (**different venv**, see below) |
| `aiv-legacy` | the original single-shot generator |
| `aiv-chain` | frame-locked re-chain, Venice lane |
| `aiv-chain-diner`, `aiv-chain-scene5` | frame-locked re-chains, Wan lane |
| `aiv-qa-tool` | the QA gate with an explicit `--scene` |
| `aiv-dataset` | build the LoRA face datasets |

The chain scripts run from the **working tree root**, not a scene:

```bash
cd ~/my-ai-video && aiv-chain-diner
```

### The adult branch (`adult/`)

`aiv-adult-build` (from `adult/scene-01`), `aiv-train`, `aiv-train-eval`,
`aiv-train-bootstrap` (from `adult/train`; these three run on the pod).

## Interpreters

| What | Uses |
|---|---|
| Almost everything | `.venv` in this repo (`requirements.txt`) |
| `aiv-local` | `~/.venvs/video` — torch + diffusers (`AIV_LOCAL_PY` overrides) |
| `aiv-verify`, ASR passes | the global `asr` command in `~/.local/bin` |

`AIV_PY` overrides the repo interpreter if you need to.

## Layout

```
bin/            the aiv-* commands (installed as symlinks)
lib/common.sh   the prelude: repo, python, profile, cd into the data folder
tools/          generation, chaining, QA gate, dataset builder
scene/
  scene-2/ …    one tuned script set per episode — they are NOT one generic script:
  scene-7/      each carries that episode's per-beat gain table, beat names and
                prompt logic, which is why they are kept side by side
film/           the four-movement join, credits, captions
adult/          LoRA branch: dataset, training, scene-01
archive/        the superseded renderers kept for reference
```

Why per-episode copies instead of one parameterised script: `build.sh` contains a
per-beat gain table that `aiv-levels --write` rewrites in place, and the render
scripts differ by generation (Wan for scenes 2–5, Venice/MiniMax for 6–7). Sharing
where they were genuinely identical (`analyze_audio.py`, `verify.sh` for 3–5) would
be a worthwhile follow-up; it was not done at the move, because the priority was
that a rebuild reproduces the published cut exactly.

## Verified at the move

`aiv-build` in the moved toolchain rebuilds scene 7's English cut **byte-identical
to the published file** (`md5 669e83da…`, 202 340 ms, 75 919 396 bytes), and all
190 source clips still decode.

## Credentials

Referenced, never printed or committed: QwenCloud `~/.config/qwencloud/token`,
Gemini `~/.config/gemini/token`. Reference photos stay local.
