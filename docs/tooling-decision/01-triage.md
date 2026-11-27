# Phase 1 — triage

Date of sweep: **2026-11-26**. Method: `GET https://api.github.com/repos/<owner>/<repo>`,
reading `pushed_at`, `archived` and `license`. No repo is judged on stars alone.

## The sweep

Rule applied: **remove anything whose last push is older than 2025-11-26.**

| Repo | Last push | Age | Licence | Verdict |
|---|---|---|---|---|
| ComfyUI (`Comfy-Org`) | 2026-11-26 | 0 d | GPL-3.0 | keep — runtime, not candidate |
| faster-whisper | 2026-11-25 | 1 d | MIT | keep |
| LTX-2 (`Lightricks`) | 2026-11-24 | 2 d | Apache-2.0 code | keep — model |
| **Castcut** | 2026-11-23 | 3 d | MIT | **keep — Tier 1** |
| whisperX | 2026-11-21 | 5 d | BSD-2 | keep |
| **Open Cinema Studio** | 2026-11-03 | 23 d | MIT | **read-only** — one push, never tested |
| insightface | 2026-10-19 | 38 d | none declared | keep — incumbent dependency |
| musubi-tuner (`kohya-ss`) | 2026-10-31 | 26 d | none declared | keep — already in use |
| Wan2.2 | 2026-09-21 | 2 mo | Apache-2.0 | keep — model |
| continuity-director | 2026-07-20 | 4 mo | MIT | keep by rule — **not a dependency**, see below |
| ACE-Step | 2026-02-15 | 9 mo | Apache-2.0 | keep — idle, not dead |
| **stable-ts** | 2026-05-30 | 6 mo, **archived** | MIT | **REMOVED** |
| **OpenCineAgent** | 2026-10-04 | 53 d | **no licence file** | **REMOVED** |

### What the rule actually caught

**Exactly one repo, and it fails harder than the rule asks:** `stable-ts` is
**archived** — the author has retired it. Removed from the caption toolset. whisperX and
faster-whisper are both pushed this week and are not at risk.

`OpenCineAgent` was already out on Phase-1 grounds (no `LICENSE` file despite the README
claiming Apache-2.0), not on age — it is 53 days old, so the one-year rule does not reach
it.

### What the rule cannot see

Two repos pass because they are **young**, not because they are **maintained**:

| Repo | Created | Pushes |
|---|---|---|
| OpenCineAgent | 2026-10-04 | 1 (`pushed_at == created_at`) |
| Open Cinema Studio | 2026-11-03 | 1 (`pushed_at == created_at`) |

A one-push repo is a snapshot, not a project. Open Cinema Studio additionally
self-describes as an entry for Comfy's *Open Source Higgsfield* challenge — a contest
submission is one-and-done by construction.

**Amendment — accepted and applied 2026-11-26:** keep only if the last push is under a
year **and the repo has more than one push**. Under it the candidate list collapses to
Castcut alone, which matches the evidence — it has an actual commit history.

**Open Cinema Studio is therefore dropped to read-only.** It is not tested; it stays on
the reading list because the LTX-2.5 audio-in-one-pass graphs and its continuity review
are worth studying whether or not it is ever installed.

## Licensing reads (no test needed)

| Question | Answer | Effect |
|---|---|---|
| ComfyUI GPL-3.0 | Irrelevant if self-hosted; fatal if a binary is ever shipped | note only |
| LTX-2 code vs weights | Code Apache-2.0; weights carry the LTX-2.x community licence, free under $10M revenue | note only |
| Wan 2.2 | Apache-2.0, clean | none |
| ACE-Step | Apache-2.0, clean | none |
| OpenCineAgent | no licence file at all | removed |
| insightface, musubi-tuner | no declared licence — already dependencies, no new exposure | note only |

## The discriminator that matters — corrected 2026-11-26 after the 2a install

**I had this wrong.** I wrote that Castcut runs WAN 2.2 and would therefore keep your
trained Wan 2.2 LoRAs (`adult/lora/sal_lora_low.safetensors`, `mina_lora_low.safetensors`,
built with musubi-tuner). Reading its own model catalog during Phase 2a shows the real
picture:

| Engine | Role in Castcut | Size |
|---|---|---|
| **LTX-2.5** (5 files) | **the clip engine** — talking clips, conversations, Add voice | 39.7 GB |
| WAN 2.2 T2V 14B low-noise fp8 | *finishing tool only* — "Make more realistic" re-render | 22 GB |
| WAN Rapid AIO | adult two-person clips | 23 GB |

So the primary generator is **LTX-2.5**, and WAN appears only as a re-render finishing
pass and an adult-clip engine. The LoRA-portability edge is therefore **much weaker than
I claimed**: it holds only if the trial runs the WAN finishing path, not the LTX clip
path. Score it as "possible, unproven" — and note that LTX-2 is Apache-2.0 *code* with its
own LoRA trainer (`Lightricks/LTX-2`), so a Castcut future would likely mean retraining
on LTX rather than porting.

The still engine is separate: **Qwen-Image 2.1 Turbo, 7.26 GB** (the default when
installed), so the minimal first-film set is **~47 GB**, not the 40–80 GB I estimated.

## Demotions and deletions

| Item | Was | Now | Why |
|---|---|---|---|
| OpenCineAgent | candidate | **removed** | no licence, one push |
| Open Cinema Studio | candidate | **read-only** | one push, contest entry |
| stable-ts | caption engine | **removed** | archived |
| continuity-director | borrowable | **read only** | 1★ of 11.4k forks — passes the date rule but is not a dependency you should carry |
| Castcut's voice engine + lip-sync | strong card | weakened | captions are translated externally now, so dubbing is no longer the need |
| `tools/local.py` (LTX-Video 0.9.5) | fallback | dead end | two model generations behind LTX-2.5; not a candidate |

## Survivors

- **Tier 1 — Castcut.** MIT, actively developed, WAN 2.2 (keeps the LoRAs), full cut
  room. The only real candidate.
- **Open Cinema Studio — read-only.** Passes the date rule but has one push ever and is a contest entry. Read it regardless: the LTX-2.5 audio-in-one-pass
  graphs and the continuity review are worth studying whether or not it is ever installed.

Nothing else is tested. The mastering layer has no candidate and never will: per-take
gain tables, ASR-derived duck windows and byte-stable rebuilds do not exist in OSS.
