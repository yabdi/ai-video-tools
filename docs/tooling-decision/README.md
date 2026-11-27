# Tooling decision record — replace `ai-video-tools` or keep it?

**Question.** Is there an existing open-source AI-video tool that can replace this
repo, or most of it?

**Scope, revised 2026-11-26.** English-only going forward. We ship **one English
master plus one English caption track**; external services (YouTube) auto-translate
the captions for other languages. We no longer produce localised cuts of the same
edit, so `cn`/`ko` renders, per-language shot lists and per-language gain tables are
**archive, not requirements**.

Two consequences, stated so they are not rediscovered:

1. **Burned-in captions are retired from published artifacts.** `aiv-film-burn` output
   is preview-only. Pixels cannot be auto-translated.
2. **The caption track is now the translation interface.** It carries every
   non-English viewer. Its quality moved from "nice" to load-bearing.

## The seven properties

| # | Property | Weight |
|---|---|---|
| P1 | Look and identity at the beat | pass/fail gate |
| P2 | English dialogue — intelligibility and sync | pass/fail gate |
| P3 | Scene continuity across the shot list | pass/fail gate |
| P4 | Programme loudness and true peak | measured |
| P5 | Caption track — accurate and translation-ready | **P0 since the revision** |
| P6 | Reproducibility of the master | measured |
| P7 | Re-take economics — cost of one changed line | measured |

Baseline measurements and the candidate scoring sheet: [00-scorecard.md](00-scorecard.md).

## Phases

| # | Phase | Status |
|---|---|---|
| 0 | Bar + auto-translate reality check | **done** — C7 read: passes, one predictable failure (`super` → *Superheld*), see [02](02-caption-gate.md) |
| 1 | Paper triage + tiering | **done** — [01-triage.md](01-triage.md) |
| 1.5 | Instrument check | **done** — re-run after any system upgrade; see below |
| 1.6 | Re-verify the reference cuts under the **strict** gate | **done** — all four scene cuts and all three film cuts PASS, see below |
| 2a | Castcut local boot, no GPU | **done** — boots in 12–15 s, 4 node packs identified, 47 GB model set measured |
| 2b | Pod: install, weights, one clip | **done** — all four gates pass; 12.2 s warm per clip, see below |
| 3a | Can Castcut be driven **headlessly**? | **done, 2026-11-27 — no.** No clip endpoint exists; see below |
| 3b | Engine A/B, fast recipe (distilled 4-step) | **done — fails.** See below |
| 3c | Engine A/B, **dev model + CFG 3 + 20 steps** | **done — recovers, and is close.** See below |
| 3d | Two-stage upscaler at 1280×704, image guide into stage 2 | **done — works, and is the best LTX result.** See below |
| 4 | Audio A/B | not started |
| 5 | Scene continuity, 7 shots (scene 5) | not started |
| 6 | Reproduction + caption gate | not started |
| 7 | Re-take economics | not started |
| 8 | Decide + write the decision record | **done** — [08-decision-record.md](08-decision-record.md) · [.docx](08-decision-record.docx) |

Budget: **spent $1.687** in total, measured from Runpod billing rather than estimated —
24 Nov–26 Nov **$0.2226**, 27 Nov **$1.4644**. Of that, **$1.0707 was GPU and $0.6163 was
disk**: the persistent volumes billed while the pods were stopped, which is 37% of the whole
trial and the clearest argument for terminating rather than parking a pod. Both pods and
their volumes are now deleted; `list-pods` returns empty.

## Phase 1.5 — the instrument check

The trial is graded with tools that live on this machine, so a system upgrade can break
the measurement without touching the plan. It is read-only and takes under a minute.

```bash
docs/tooling-decision/instrument-check.sh          # fast
docs/tooling-decision/instrument-check.sh --deep    # also runs aiv-verify in a scratch copy
```

Exit code is 0 when nothing FAILs. The run recorded here is
[instrument-check-2026-11-26.log](instrument-check-2026-11-26.log) — **0 fail, 0 warn**,
fast and deep.

**Verified 2026-11-26 after the 08:12 full-upgrade** (kernel 7.1.5 → **7.2.15**, NVIDIA
**595.84 → 595.104.02**, node 24.22.2 → **24.22.3**, npm 12.2.2 → **12.2.3**,
libc6 8.9 → 8.12):

| Instrument | Result |
|---|---|
| Kernel / driver module | 7.2.15 running, open kernel module 595.104.02 loaded, **no reboot pending** |
| GPU | GTX 1660 Ti, 6144 MiB, driver 595.104.02, **CUDA 13.2** |
| `ffmpeg` / `ffprobe` | 6.1.1 — **unchanged by the upgrade**, so every loudness number in [00](00-scorecard.md) still stands |
| ffmpeg filters | `ebur128`, `loudnorm`, `sidechaincompress` all present |
| repo `.venv` (3.12.3) | numpy, Pillow, `google.genai`, insightface 2.1 → all import |
| `onnxruntime` in `.venv` | 1.32.0, **CPU provider only** — face re-ID for P3 is CPU-bound, which is fine for 3 beats |
| `asr` (global, `aiv-verify`) | present, `--device cuda/cpu` |
| `~/.venvs/video` | torch 2.14.1+cu126, `cuda.is_available() == True` — the local LTX fallback still runs |
| podman | 4.9.3 / crun, healthy (docker still absent) |
| repo CLI end-to-end | `aiv-info` resolves the lane; **`aiv-levels` regenerates `gains.tsv` with all 13 rows numerically identical** to the committed file (differences: one trailing space, one trailing newline) |
| Castcut `npm` approval | survived the npm 12.2.3 bump — `No packages with unreviewed install scripts` |

One result is worth more than a tick: **the laptop runs a CUDA 13.2 driver with a cu126
torch build and sees the GPU.** That turns the Phase 2b `minCudaVersion: "12.8"` decision
from inference into evidence — a 13.2-only host will run a 12.x-built image.

Four defects found by doing it — **all fixed 2026-11-26**:

- **`aiv-info` ignored `AIV_DIR`** (fixed). It read `$PWD/.aiv` directly and was the
  only command that did; everything else resolves through `aiv_load_project`. From the
  wrong directory it did not error — it silently reported *"no .aiv profile — generic
  tools only"* and exited 0, so a check could "pass" while testing nothing. It now
  resolves `${AIV_DIR:-$PWD}` like the rest, labels the origin `(from AIV_DIR)`, and
  fails loudly on a missing directory, an empty `.aiv`, or a profile folder that does
  not exist. Still non-fatal when there is simply no `.aiv`, because that is the
  question it exists to answer. This check now exercises the `AIV_DIR` path so the
  regression cannot come back unnoticed.
- **`verify.sh` swallowed every failure it was supposed to catch** (fixed in both
  lanes). Three separate swallows: ASR (`|| true`, and in the film lane over a
  *stale-able* JSON), loudness (`grep -A4 … || true`), and decode (`|| true`). A
  verification step that cannot fail is not a verification step. Now both lanes tally
  and name what failed, and exit 1: the grid lane reports
  `decode N failed, loudness N unmeasured, asr N failed`; the film lane deletes the
  previous transcript first, reports `DECODE FAILED` / `ASR FAILED`, finishes the
  picture checks, then exits 1. Every path was proven with purpose-built broken input —
  a no-audio clip, a truncated clip, and a stub `asr` that exits 1.

- **A clean `ffmpeg` exit code is not a clean decode** (found while fixing the above,
  and the reason the decode fix could not stop at the exit code). A 40 %-truncated clip
  printed *"Invalid NAL unit size"*, *"missing picture in access unit"* and
  *"partial file"*, then **exited 0**, because ffmpeg skips the packets it cannot read.
  Both lanes now require exit 0 **and** empty `-v error` output; the film lane's failure
  line reads `DECODE FAILED (exit 0, diagnostics follow)`, which is the quirk in the
  output itself. Verified in both directions: 7 clean scene-5 clips still pass, damaged
  ones do not.

- **`scene/timeline/verify.sh` could not fail at all** (fixed). It ran
  `set -uo pipefail` — *no* `-e` — and ended on `asr … | tail -60`, so its exit code was
  that of the last ASR pass and nothing else. A broken decode, an ebur128 that printed
  nothing, or a frame sheet that was never written all continued silently. It now runs
  `-euo pipefail` and tallies named failures across probe, decode (with the
  empty-diagnostics rule), loudness, both sheets, `beats.tsv`, and both ASR passes.
  Proven with a clean synthetic cut (pass), a damaged cut (fail) and a missing
  `beats.tsv` (fail).
- **The film lane's segments check passed on a directory that did not exist** (fixed).
  The glob did not expand, the command substitutions inside `printf` returned nothing,
  and `printf` still exited 0 — so `aiv-verify` reported success while printing a row of
  blanks. It now checks `-d`, counts, and names the gap. That is what caught the real
  problem underneath: `07_masters/` had no `segments-en`, `segments-cn` or `segments-ko`
  at all. The cause was that the only code cutting them lived inline in `film/build.sh`,
  so making segments meant rebuilding the master. Extracted to `film/segments.sh`, called
  by both `build.sh` and the new `aiv-film-segments`; all three sets regenerated and the
  film cuts now pass.

Still true and not a defect: `onnxruntime` in the repo venv is CPU-only, so P3's face
re-ID is CPU-bound — trivial for three beats.

## Phase 1.6 — re-verify the reference set under the strict gate

The strict gate in Phase 1.5 was built on 2026-11-26, **after** the published cuts were
made. Everything in [00-scorecard.md](00-scorecard.md) was measured with tools that could
not fail, so none of the reference masters has ever actually been proven clean — the old
`|| true` checks would have passed damaged media, a dead transcript or an unmeasurable
loudness without a word.

This phase applies the new rule to the reference set, locally and free:

```bash
for d in "scene 3" "scene 4" "scene 6" "scene 7"; do AIV_DIR="$HOME/my-ai-video/$d" aiv-verify; done
AIV_DIR="$HOME/my-ai-video/Film/06_assembly" aiv-verify en   # and cn, ko
```

**Result, run 2026-11-26** (scratch copies, reference data untouched):

| Target | Result | What it proved |
|---|---|---|
| scene 3 | **PASS** 113 s | 12 clips — decode 0, loudness 0, asr 0; 10 transcribed, 2 wordless |
| scene 4 | **PASS** 112 s | 12 clips — same shape |
| scene 6 | **PASS** 115 s | strict timeline gate: decode, loudness, sheets, join sheet, both ASR passes |
| scene 7 | **PASS** 211 s | same, on the 202 s cut |
| scene 5 | **PASS** (1.5) | 7 clips |
| film `en` | **PASS** | decode OK · 15 confident segments · 19 review segments |
| film `cn` | **PASS** | decode OK · 30 confident segments · 19 review segments |
| film `ko` | **PASS** | decode OK · 17 confident segments · 19 review segments |

**First pass** found the picture and words clean everywhere, with the three film cuts
failing on a missing *derived* artifact: `07_masters/` had no `segments-en`, `segments-cn`
or `segments-ko`, although the film README describes "19 each".

**Resolved the same day.** The segments were missing because the only code that cut them
was inline in `film/build.sh`, so producing them meant rebuilding the master — nobody did,
and their absence went unnoticed. That is now one implementation in
[`film/segments.sh`](../../film/segments.sh), shared by `build.sh` step 3 and a new
`aiv-film-segments <cut>` command, so they can be regenerated from a finished master
without touching it. All three sets were cut (19 each, ~39 MB) and the film cuts re-ran
**green**.

**Verdict: every reference cut now passes the strict gate — picture, words and
segments.** The scorecard's numbers therefore stand on a proven reference set rather than
an assumed one.

Still open, same class, deliberately not done here: `segments-180s-*` (the 38-segment sets
for the 3-minute cut) are also absent, and `film/build-4.sh` still cuts them inline. Same
remedy applies; it is a separate boundary set (four movements), so it was not folded in
without being asked.

**Gate:** if a reference cut fails, the scorecard is restated *before* the trial starts
and the cut is re-cut or excluded. Do not compare a candidate against a reference that is
itself damaged — that measures the wrong thing, and the comparison would be unreproducible
later because nobody would remember the baseline was broken.

Budget: local CPU, roughly 10–15 minutes for everything not yet run.

## Phase 2b — what the pod has to prove

The first GPU spend. One session carries 2b and Phases 3–4, so the 47 GB download is paid
once.

**The card, re-read 2026-11-26 13:11.** The plan's original pick — RTX 4090 at $0.89/h —
now reports `availability: NONE`. In fact **every 24 GB card in the catalog is out of
stock**: RTX 4090, 3090, 3090 Ti, A5000, L4, RTX PRO 4000 and the PRO 6000 MIG 24 GB all
read NONE. What has stock:

| Card | VRAM | $/h | Where | Stock |
|---|---|---|---|---|
| **A40** | **48 GB** | **0.59 secure** | CA-MTL-1, EU-SE-1 | LOW |
| RTX 5090 | 32 GB | 1.39 secure / 0.69 community | EU-RO-1 | **HIGH** |
| L40 | 48 GB | 0.82 secure / 0.69 community | EUR-IS-2 | LOW |
| RTX 6000 Ada | 48 GB | 1.09 secure | US-WA-1 | LOW |
| L40S | 48 GB | 1.09 secure | OC-AU-1 | LOW |

**Take the A40 48 GB secure at $0.59/h.** It is the cheapest card with stock, it has the
most VRAM of the cheap ones, and 48 GB matters: LTX-2.5 int8 is 21.5 GB and its Gemma-4
text encoder another 15.4 GB, so 37 GB of weights against a 24 GB card means constant
offload. The A40 also leaves room for Castcut's vision LLM, which otherwise contends with
ComfyUI for VRAM — Castcut's own `.env.example` warns that "a model that can't load (GPU
memory held by ComfyUI) otherwise stalls Day's queue".

Fallback if A40 capacity fails at create time: **RTX 5090** — the only card in the catalog
reading HIGH stock — at $1.39 secure. It is Blackwell, so it needs a recent PyTorch/CUDA;
that is a compatibility risk on an *install probe*, which is why it is the fallback and not
the pick. An A40 is Ampere and the least surprising thing to install on.

**What 2b must prove**, in this order, cheapest kill first:

1. **Install converges on the pod** — ComfyUI v0.43+, Castcut's four node packs, one
   keyframe, one 4 s clip, inside one session. If it does not, Tier 1 fails on setup and
   that is the answer to "how much of this repo do I keep".
2. **`insightface` is importable in ComfyUI's Python** — checked *before* any weights come
   down. Two of the four node packs (FaceAnalysis, ReActor) "install but do not load"
   without it. Ten minutes here saves an hour of download.
3. **Which engine actually renders a clip** — Castcut's clip path is LTX-2.5, not WAN 2.2.
   Confirm it on the pod rather than trusting the catalog.
4. **Wall clock per 4 s clip on an A40** — the only number that prices Phases 3–5, and the
   plan quotes none it has measured. Expect slower than the 4090 figures earlier in this
   record; A40 is Ampere.

### Result — two sessions, 2026-11-26/27

Pod **`acc5km6a8275ne`** (`castcut-2b-trial`): A40 48 GB, SECURE, EU-SE-1, CUDA 13.2,
$0.59/h, image `runpod/comfyui:2.5.0-comfyuiv0.45.0-cuda13.2`, 150 GB container disk plus a
**100 GB persistent volume at `/workspace`**. ~32 minutes of pod time across two sessions,
roughly **$0.32**. Stopped between them; the volume carries the weights, ComfyUI, the venv
with insightface, and the Castcut checkout.

| Gate | Result |
|---|---|
| 1 — install converges | **PASS.** ComfyUI **0.45.0** (1360 node classes), torch **2.13.0+cu132**, A40. Castcut cloned and running beside it; its `/api/health` reports `comfyui.ok: true` |
| 2 — `insightface` in ComfyUI's Python | **PASS.** `insightface 2.1` + `onnxruntime 1.32.0` into `.venv-cu132` under the image's own constraints; import verified; torch intact |
| 3 — which engine renders | **PASS — LTX-2.5, and it renders audio too.** One clip: **768×512, 25 fps, 3.88 s, h264 + AAC 48 kHz stereo** |
| 4 — wall clock | **PASS. Cold 172.51 s** (includes loading 37 GB of weights) — **warm 12.20 s** per 3.88 s clip. VRAM in use after a render: **32.3 GB** |

Evidence: [the clip](evidence/ltx25-smoke-768x512-3.9s.mp4), [frame at 0.5 s](evidence/ltx25-smoke-frame-0.5s.png),
[frame at 3.0 s](evidence/ltx25-smoke-frame-3.0s.png). The frames show a rain-soaked neon
alley with real motion between them — the umbrella figure crosses and turns, the car moves
on, geometry and lighting hold.

What the two sessions settled:

- **The gated download is not a risk.** Token in env, all five LTX files in ~9 min at
  ~70 MB/s, `HF_TOKEN` reads back `[redacted]`.
- **The graph was not the hard part.** The image ships
  `blueprints/Text to Video (LTX-2.5).json` (subgraph format, 42 nodes). A single-stage
  19-node distillation of it — `UNETLoader` → `LTXVDualCFGGuider` over
  `LTXVConcatAVLatent`, `ManualSigmas 0.85/0.725/0.4219/0`, `euler_ancestral`, then
  `LTXVSeparateAVLatent` into video and audio VAEs — **submitted first try with
  `node_errors: {}`**.
- **ComfyUI caches aggressively.** Re-submitting the identical graph *and seed* returned in
  **0.01 s** from cache. Any wall-clock measurement, and any "did it really re-render"
  check, must vary the seed.
- **Warm cost is the number that matters.** Once the weights are resident a clip is ~12 s,
  so Phases 3–5 are bounded by session setup (~3 min of model load), not by rendering.
- **`ComfyUI_ROOT` is the one switch** that makes Castcut see the models:
  `downloads.root: /workspace/runpod-slim/ComfyUI, source: "env"`.
- **Pack installs have no button in the API.** `/api/comfyui/install` exposes only `done`,
  `use-root`, `restore-pictures`, `copy-folders`. ComfyUI-Manager v4's real surface is
  `/v2/…`, and `install/git_url` takes a **raw URL body** but is gated by
  `allow_git_url_install = False` in `user/__manager/config.ini`. Video Helper Suite — the
  one pack needed to *output* a clip — was installed straight into `custom_nodes`
  instead. The other three (pose, face, ReActor) are check-only and still absent.
- **No LLM.** Ollama is absent, so Castcut's vision checks stay unavailable; they are
  advisory for Phases 3–4, and enabling one is a decision, not a blocker.

**Still unproven, and it matters:** the clip above came from a hand-built graph, **not
from Castcut's own graph builder**. Phase 3 must drive Castcut itself, so its render path
is the first thing that phase tests.

Operational notes for the next session: ComfyUI listens on **loopback `:18188`** behind a
password proxy on 8188, so drive it from inside the pod; restart it by killing the port
owner (a `pkill -f main.py` self-matches and kills the calling shell); the SSH *proxy*
refuses `scp` but the **direct** endpoint (`root@<ip> -p <port>`, changes each start) works
with `~/.ssh/runpod_wan`. The persistent volume is host-pinned, so a restart needs an A40
free in EU-SE-1, and storage bills while stopped — **its rate is not covered by any read in
this record**.

## Phase 3a — can Castcut be driven headlessly? Answered: no

Read 2026-11-27 against the running app on the pod. The full POST surface is **188 routes**
(`src/app/api/**/route.ts`). The ones that could plausibly render a clip, and what they
actually do:

| Route | What it is |
|---|---|
| `compose`, `generate`, `duo` | **stills** — `subjectMode`, hints, styles, `model` |
| `video-prompt` | writes a *prompt* for a video from an image/action/camera — and **requires an LLM** |
| `scene-runs` | `writeSceneRun(scope, body.run)` — **persists** a `SceneRun`; it does not render it |
| `comfyui/jobs` | queues a graph you already built — no graph builder behind it |

`SceneRun` (`src/lib/day/scene-run.ts`) carries `castId` and `items: SceneRunItem[]`, so a
run can only reference **Cast and Scene objects that already exist**, and those are
internal TypeScript types with no create endpoint documented. `docs/http-api.md` documents
prompt tools and ComfyUI admin only — **no clip endpoint anywhere**.

**Verdict: Castcut is a human workbench, not a pipeline component.** Rendering a clip
headlessly means fabricating Cast → Scene → Run through its internal data model, and its
prompt path wants an LLM we do not have on the pod. Within a bounded trial that is not
worth attempting, and more importantly it is *decision-relevant on its own*: this repo's
whole value is being data-driven, CLI-invoked and byte-reproducible. Anything that needs a
browser tab and a person is a different kind of tool.

**What this does to the decision rule.** "Adopt" and the original "hybrid — adopt as the
front end" both assumed Castcut could be driven. It cannot, except by a human in a browser.
So the live outcomes narrow to:

- **hybrid in the other direction** — keep `aiv-*` as the pipeline, keep Castcut as a manual
  exploration toy, or
- **reject + keep the repo, swap only generation** to open weights (which is exactly what
  3b now tests).

Phase 3 therefore splits. **3a is answered; 3b is the quality question that survives it.**

## Phase 3b — the engine A/B. Result: fails at the fast recipe

Three scene-7 beats rendered on LTX-2.5 with **the published take's own first frame as the
conditioning image**, so only the model differs: `s01-door` (wide, one figure entering),
`s13-wd40` (hands-only insert), `s27-ask` (close, two figures). Prompt = each beat's own
prompt with the `@ImageN` reference blocks stripped. Recipe: distilled transformer int8,
`ManualSigmas 0.85/0.725/0.4219/0`, `euler_ancestral`, **768×448, 145 frames, 25 fps, CFG 1**.
Wall clock: **117 s cold, 21.1 s per beat warm**.

| Beat | What LTX-2.5 did | Verdict |
|---|---|---|
| `s01-door` | Right action — a man enters with the tool bag — but **a different man** by 3 s, and the flat has changed: bluer walls, different furniture, no silver chain | **fail** on identity and set |
| `s13-wd40` | Hands, a spray can, spraying — but the **radiator valve became a chrome tap**, the room became a bluish exterior, and a long white streak crosses the frame | **fail** on object fidelity |
| `s27-ask` | **Total collapse: a crowd of people with raised hands.** Nothing from the prompt or the conditioning frame survives | **fail** |

Evidence: [s01](evidence/ab-s01-door-published-top-ltx-bottom.png) ·
[s13](evidence/ab-s13-wd40-published-top-ltx-bottom.png) ·
[s27](evidence/ab-s27-ask-published-top-ltx-bottom.png) (top = published Venice take,
bottom = LTX-2.5). Clips filed alongside.

**What this does and does not say.** It is a fair test of the *recipe we could run cheaply*:
the distilled 4-step model, one stage, 768×448, CFG 1. What it does **not** test is
LTX-2.5's ceiling — the blueprint's own pipeline is **two-stage with the latent upscaler**,
and the repo also ships a **non-distilled `dev` transformer (bf16)** where CFG above 1
actually engages. Note that CFG 1 means the negative prompt does nothing, which is a
plausible partial cause of the `s27-ask` collapse.

So the honest finding: **the fast recipe is not production-grade for these shots**, and
switching generation on it would be a regression. Whether the dev model at higher steps and
CFG closes the gap is **untested and testable**: ~20 GB more download, a recipe change, one
short session — roughly **1 hour and $0.60**.

**Standing after 3a + 3b:** the two outcomes that survive are *hybrid in reverse* (keep
`aiv-*`, treat Castcut as a manual toy) and *reject + swap generation* — and the second one
now needs its own evidence before it can be claimed.

## Phase 3c — the honest recipe. Result: it recovers, and it is close

Same three beats, same conditioning frames and prompts, two variables changed: the
**non-distilled `dev` transformer** (int8, 21 GB) and **CFG 3** (so the negative prompt
actually engages), at **20 steps** via `LTXVScheduler` instead of the distilled 4-step
schedule. Wall clock: **176.5 s cold, 88.2 s per beat warm** — 4× the distilled cost.

| Beat | Distilled 4-step (3b) | Dev + CFG 3 + 20 steps (3c) |
|---|---|---|
| `s01-door` | different man, different flat | **the right hallway** — peeling walls, yellow doorway, coat hooks — right action, right bag; face close but not exact, silver chain missing |
| `s13-wd40` | valve became a chrome tap, room became outdoors | **the right room and the right white column radiator**, NYC night through the blinds, WD-40 can present — but the **can lies on the radiator while the hand grips air above it** |
| `s27-ask` | **total collapse** — a crowd with raised hands | **fully recovered** — Sal and Mina on the couch, her head leaning, the lamp, the blinds, the navy robe |

Evidence: [s01](evidence/dev-cmp-s01-published-top-dev-bottom.png) ·
[s13](evidence/dev-cmp-s13-published-top-dev-bottom.png) ·
[s27](evidence/dev-cmp-s27-published-top-dev-bottom.png) (top = published Venice take,
bottom = LTX-2.5 dev).

**So the collapse in 3b was a guidance problem, not a model ceiling.** At CFG 3 the dev
model holds set, wardrobe and object identity across all three beats; what it still misses
is *contact* — a hand on a can, a face that is exactly the actor — which is precisely the
class of fault the incumbent has too (38 critical continuity faults, 15 re-shoots, 1.65
takes per shot).

**Verdict on P1 as measured:** LTX-2.5 does not *win* the A/B. The published Venice takes are
crisper and hold identity better; LTX at its honest recipe is in the same league but needs
the same re-take discipline, at 88 s per 5.8 s beat (~15× realtime on an A40) rather than
~$0.29 a take. So the plan's rule applies — **P1 not won → do not switch the generation
lane.**

What survives that is more useful than a yes/no:

- **The open engine is viable for drafts and iteration**, at ~21 s a beat on the cheap recipe
  and ~88 s on the honest one, versus a hosted per-take fee. That is a real change to how a
  scene gets explored, even if finals stay on Venice.
- **The two-stage blueprint (latent upscaler, 1280×704) is still untested.** 3c ran
  single-stage at 768×448. That is the remaining lever on picture quality, and it is the one
  thing that could still move P1 — ~30 min of work, no new download.

## Phase 3d — the two-stage upscaler, done properly. It works.

First attempt was inconclusive because my own wiring broke it: stage 2 got text-only
conditioning and a sigma schedule starting at 1.0 (a full re-noise), so the refine pass
regenerated from noise without the image binding and the ×2 latent upscale softened what was
left. **It came out worse than single-stage — a graph bug, recorded as such.**

The fix is one node: `LTXVAddGuide` at frame 0, inserted between the latent upsampler and
stage 2, with stage 2's guider driven from that guide's conditioning. Sample at 640×352,
upscale ×2 to 1280×704, refine with the blueprint's own 9-step schedule, dev model, CFG 3.

| | 3.0 s frame |
|---|---|
| published Venice take | sharp, both faces right |
| LTX single-stage, 768×448 | right pair and room, softer — [see](evidence/s27-singlestage-vs-twostage.png) |
| **LTX two-stage + guide, 1280×704** | **both figures held, wardrobe and glasses correct, lamp and blinds right, visibly more detail than single-stage** — [three-way](evidence/s27-threeway-published-single-guided.png) |

**Wall clock: 350.4 s for one 5.8 s beat** — about 60× realtime, including cold model load;
the single-stage dev beat was 88.2 s. Output 1280×704, 6.12 s.

**Verdict:** the guide is what carries identity through a refine, and with it the two-stage
recipe produces a legitimate shot rather than a failure. It is still not the equal of the
published take — the faces are plausible but not the actors, and the render is smoother than
a Venice frame — so **P1 remains not-won**. But the gap is now "needs a re-take", not
"cannot do it", which is the same place the incumbent lives.

**Cost is the real objection.** 350 s per beat against ~$0.29 a hosted take, on a $0.59/h
card, is 60× realtime: a 34-beat episode is ~3.3 hours of pod time (~$2) plus model-load
overhead per session. Cheap for exploration, not for finishing.

### Operational notes from this phase

- **A fresh pod means no models.** The image ships weights on the persistent volume, not in
  the image; a new pod re-downloads all of them (~36 GB here, ~25 min at 20–28 MB/s).
- **Video Helper Suite does not register from a plain `git clone`** on this image — its
  package directory is absent, so its nodes never appear. Core `CreateVideo` + `SaveVideo`
  (format `auto`) works instead, at the cost of the audio mux.
- **The A40 host can lose all free GPUs**, and a host-pinned persistent volume cannot start
  anywhere else. That is why 3d ran on a replacement pod.
- **The direct SSH port changes on every start** — re-read it from the pod before `scp`.

## Phases 3–8 — goal and gate, in order

| # | Goal | What it verifies | Cost |
|---|---|---|---|
| **3** | Does the candidate's take look as good as the published one? | 3 scene-7 beats (wide / close / hands-only) rendered through Castcut's own path — Castcut's storyboard→keyframe→LTX clip, i.e. its strongest recipe, not a weakened one — against the published Venice H3 takes, graded blind with `tools/qa.py`'s rubric. Gate: ≥60 % blind win, **or** fewer than the incumbent's 38 critical continuity faults | in-session |
| **4** | Does the audio path hold up? | ASR round-trip WER against the baseline (mean logprob −0.40), whether LTX's native audio arrives usable, and whether the duck graph still has work to do. Gate: intelligibility no worse, and we know exactly what replaces `aiv-mix` if anything does | in-session |
| **5** | Does identity survive a sequence, not just a beat? | Scene 5's 7 shots rebuilt through Castcut's casting layer; identity drift measured with the InsightFace path. This is a real model mismatch: our `refs.tsv` gives per-shot reference plates, Castcut gives one character plate plus places. Gate: drift not measurably worse than the published cut | +1 h |
| **6** | Can its output pass *our* gate rather than merely look nice? | `aiv-verify` (now strict) on its master — loudness, true peak, decode-with-empty-diagnostics, segment boundaries — plus a **sidecar** SRT with `defaultLanguage` set, graded C1–C5 mechanically and C7 on the candidate's own track. Gate: passes, or the failure shows exactly how much glue we still keep | +1 h billed, mostly CPU |
| **7** | What does a re-take actually cost? | One line changed → time and money to a new master, and whether `gains.tsv` plus the ASR/duck pipeline port at all. Gate: ≤ incumbent, and the per-take gain table survives or its replacement is named | +30 min |
| **8** | Decide, and write it down | The evidence against the registered rule, one of three outcomes — hybrid, adopt-for-new-work, or simplify-and-keep — written as a `.docx` for markup | free |

Ordering rationale: 3 is the cheapest way to lose (look is the one thing no amount of glue
fixes); 4 and 5 are the two failure modes these tools admit to in their own docs; 6 is the
only phase that can force the hybrid outcome; 7 answers the question actually asked on a
Tuesday; 8 turns it into a decision instead of an opinion.

## Phase 8 — the decision, written

The record is [08-decision-record.md](08-decision-record.md), and
[08-decision-record.docx](08-decision-record.docx) is the same content generated for markup
via `md2docx` — markdown stays the source of truth, the `.docx` is the artifact. It carries
the recommendation, the phase table, the P1–P7 evidence with what was *not* tested, why three
of the four outcomes died, the drafting-engine upgrade, the spend, and three `ACTION:` markers
for the genuinely open items.

**Decision: keep `ai-video-tools`.** The replacement was rejected — first on operability
(3a), then on quality and cost (3b–3d). What the trial leaves behind: a proven reference set,
a verifier that can fail, one segments implementation, and a measured answer to the
open-weights question.

## Remaining phases — sequence and duration

Estimates as of 2026-11-27, built on measured numbers rather than guesses: a **warm LTX
clip is 12.2 s**, **cold start ~160 s** of model load, a pod takes ~2–3 min to reach
RUNNING, and the A40 bills **$0.59/h**.

| Phase | What it does | Pod time | Cost | Wall clock |
|---|---|---|---|---|
| **3a** | Headless rendering through Castcut — *answered, no* | 27 min | $0.27 | **done** |
| **3b** | Engine A/B on the fast recipe — *answered: fails* | 40 min | $0.39 | **done** |
| **3c** | LTX-2.5 ceiling — dev bf16 transformer, two-stage + upscaler, CFG > 1 | 45–60 min | $0.45–0.60 | 1–1.5 h |
| **4** | Audio A/B — ASR round-trip WER vs baseline, listen to LTX's native audio, does the duck graph still have work | +15–30 min (same session) | $0.15–0.30 | 1–1.5 h |
| **5** | Scene continuity — scene 5's 7 shots through Castcut's casting layer, InsightFace drift | 1–1.5 h | $0.60–0.90 | 2–3 h |
| **6** | Reproduction + caption gate — strict `aiv-verify` on its master, sidecar SRT graded C1–C5/C7 | ~30 min | ~$0.30 | 1.5 h |
| **7** | Re-take economics — one line changed → new master; does `gains.tsv` port | ~30 min | ~$0.30 | 1.5 h |
| **8** | Decide under the registered rule, write the `.docx` | none | — | 1.5 h |

**Totals from here: ~3–4 hours of pod time ($1.50–2.50) across 2 sessions, ~7–9 hours of
agent work, plus ~1.5 hours of your time** (the blind A/B, the listening pass, and the
final read). Phase 3a is spent: 27 minutes, $0.27, and it removed the largest unknown.

Three things the numbers say that the plan did not expect:

- **GPU time is not the cost.** Six beats plus a seven-shot sequence is minutes of
  sampling. The estimate is dominated by *integration* — driving Castcut's undocumented
  HTTP API, which is TypeScript-internal and has no CLI.
- **Phase 3a already paid for itself.** The trial's biggest unknown was "can this thing be
  driven", and 27 minutes and $0.27 answered it: it cannot. That is the *hybrid-or-reject*
  outcome arriving early, and it moved the remaining question from "which workbench" to
  "is the open engine good enough" — which is cheaper to answer and is what 3b does.
- **Every phase after 3 shrinks.** 4 shares 3's session with models warm; 6 and 7 are
  mostly local CPU; 8 touches no hardware.

Sequencing rule: **do not start 5 until 3 lands.** If Castcut cannot render its own beat,
Phases 5–7 have nothing to test, and the honest answer is the hybrid or the reject path.

## Decision rule, registered before any spend

- **Precondition:** no candidate is graded against a reference that has not itself
  passed the strict gate. Phase 1.6 exists for exactly this — comparing against a
  damaged master would measure the wrong thing.
- Tier 1 passes **P1–P3** and the caption half of **P6** → go to Phase 7. There is no
  Tier 2 to escalate to; Open Cinema Studio is read-only (see [01](01-triage.md)).
- **P6 is now a real gate.** `aiv-verify` fails on unmeasurable loudness, damaged
  decode and missing transcripts, so "passes `aiv-verify`" is evidence rather than the
  absence of complaints. That cuts both ways: the reference cuts must be re-run under
  the same rule before their numbers are trusted (Phase 1.6).
- Tier 1 passes P1–P5 but fails **P4/P6** (mastering) → **hybrid**: adopt it as the
  front end, keep `aiv-build` / `aiv-levels` / `aiv-verify` as the mastering spine.
- Tier 1 fails **P1** (look) → **reject**, and take the low-risk default:
  stay on this repo, delete the `cn`/`ko` lanes, swap only generation to Wan 2.2.
- Nothing passes → the reject path is the answer, and the trial still paid for itself
  by proving the generation swap.

## What this is not

Not a comparison of feature lists, and not a plan to migrate the back catalogue. The
14 published cuts are the reference set the whole trial is graded against; re-rendering
them destroys the reference.
