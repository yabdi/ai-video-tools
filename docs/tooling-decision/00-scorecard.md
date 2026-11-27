# Phase 0 — the scorecard

Every baseline below was **measured on 2026-11-26** from the working tree at
`~/my-ai-video`, not quoted from a README. Where a number comes from a claim rather
than a measurement it says so.

The measurements were taken **before** the 08:12 system full-upgrade. They remain valid
because `ffmpeg` stayed at 6.1.1 through it, and the instrument check in
[README](README.md#phase-15--the-instrument-check) confirmed every grading tool still
works afterwards. Re-run that check, not these measurements, after a future upgrade.

The point of the baseline is that a candidate is graded **against the incumbent's real
defect rate**, not against an ideal. The current pipeline is not perfect; it ships
masters with 38 critical continuity findings. A replacement that also has defects is
not automatically worse.

---

## Baseline

### P1 — Look and identity at the beat

| Measure | Value | Source |
|---|---|---|
| Findings in scene 7 | **142** (38 critical, 10 high, 76 medium, 18 low) | `scene 7/qa/faults.json` |
| Distinct patterns | 12 (lane: vision 106, cv 27, lint 9) | same |
| Beats affected | 38 of 34 shots (includes `-cn` takes) | same |
| Re-shoot list | 15 items, 6 of them critical | `scene 7/qa/report.md` |

Note: `report.md` summarises "112 finding(s) in 15 pattern(s)" while `faults.json`
holds 142 findings in 12 patterns — the report and the faults file are out of step.
Reconciling them is not this phase's job, but the trial should read `faults.json`.

**The bar:** a candidate's take wins blind ≥60 % of the time against the published
take, **or** produces measurably fewer critical continuity findings on the same beat.

### P2 — English dialogue

| Measure | Value | Source |
|---|---|---|
| ASR segments across scene 7 takes | 155 | `scene 7/logs/asr-*.json` (91 files) |
| Mean `avg_logprob` | **−0.403** | same |
| Worst segment | **−1.075** | same |
| Hallucination filter threshold | −0.85 | `scene/grid/mkmix.py` |

Correction to an earlier verbal figure: the ASR cache is **91** files in scene 7, not
185 — 185 is the count of *all* files in `scene 7/logs`.

**The bar:** round-trip word error no worse than the incumbent's clean beats, and no
new sync error at the cut.

### P3 — Scene continuity

| Measure | Value | Source |
|---|---|---|
| Beats with an uncast face | 8 | `faults.json` (`cv/uncast-face`) |
| Beats with an extra body in frame | 9 | `faults.json` (`vision/extra-person`) |
| Beats with an intra-take frame jump | 9 | `faults.json` (`cv/intra-take-cut`) |

**The bar:** face-cosine drift across scene 5's 7 shots not measurably worse than the
published cut, measured with the existing InsightFace path in `tools/qa.py`.

### P4 — Loudness and true peak

| Master | Integrated | True peak | LRA |
|---|---|---|---|
| `scene 5/final.mp4` | **−10.89 LUFS** | −1.26 dBFS | 16.6 LU |
| `scene 7/final.mp4` | −14.27 LUFS | −2.32 dBFS | 7.7 LU |
| `Film/07_masters/most-mornings-180s-en.mp4` | −14.0 LUFS | −1.1 dBFS | — |

Measured twice, with `ebur128` and with `loudnorm`, agreeing to 0.1 dB.

**Finding — the scene masters are not mastered.** Only the film programme is brought to
−14.0 LUFS (`film/build.sh`). Scene 5 ships 3.1 dB hot against that target with an LRA
of 16.6 LU. So "the incumbent hits −14.0 everywhere" is not true, and a candidate
delivering −16 LUFS is not automatically worse than what scene 5 ships today.

**Consequence for the trial:** P4 must be graded **per scene**, and the target must be
declared before Phase 6 — either "as scene 7 stands" (−14.2 ±0.3) or "as the film
stands" (−14.0, TP ≤ −1.0). Pick one; do not move it after seeing the candidate.

### P5 — Caption track (P0 since the revision)

| Measure | `…-en.en.srt` | `…-cn.en.srt` |
|---|---|---|
| Cues | 36 | 30 |
| Words | 201 | 197 |
| Chars per cue, mean | 30.0 | 35.4 |
| Chars per cue, max | 75 | 92 |
| Cues over 42 chars | 9 | 11 |
| Cues not ending on sentence punctuation | **0** | **0** |

**The existing English track is already translation-friendly**: sentence-aligned, mean
30 chars, no mid-sentence splits. It is a fair bar, not a generous one. Full rubric and
procedure: [02-caption-gate.md](02-caption-gate.md).

### P6 — Reproducibility

| Measure | Value | Source |
|---|---|---|
| Cuts rebuilding md5-identical | 13 of 14 | repo `README.md` — **a claim, not re-verified** |
| The exception | scene 7 cn, stale `s33-close.mp4` reference | same |

**Not verified here, deliberately.** Proving it requires `aiv-build`, which writes
`normalized/`, `segments/` and `final.mp4` into the data folder — that would overwrite a
published master. It needs a scratch copy and explicit consent. Until then P6 is a
claim on both sides of the comparison, and the trial should not lean on it.

### P7 — Re-take economics

| Measure | scene 7 | scene 5 | scene 4 |
|---|---|---|---|
| Shots | 34 | 7 | 12 |
| Takes kept | 56 | 13 | 23 |
| Takes per shot | 1.65 | 1.86 | 1.92 |
| Gain spread (loudest to quietest take) | 5.9 dB | 10.7 dB | **11.6 dB** |
| Gain cells at 0 dB (wordless beats) | 16 of 57 | 1 of 13 | 3 of 19 |

**The gain table is doing up to 11.6 dB of work.** That is the single largest hidden
migration cost in this decision: a stack that mixes the programme without per-take gain
ships dialogue up to 11 dB out of balance, and its output would still pass a programme
loudness target. Any candidate must be checked for this specifically.

---

## Candidate scoring sheet

Score 0–5. Fill only after the phase named. Leave blank until then — no pre-scoring.

| # | Property | Baseline (measured) | Castcut | Open Cinema Studio |
|---|---|---|---|---|
| P1 | Look / identity | ≥60 % blind win **or** fewer critical faults than 38 | | |
| P2 | Dialogue | ASR mean logprob ≥ −0.40 | | |
| P3 | Continuity | drift ≤ published (scene 5) | | |
| P4 | Loudness | declared target ±0.3 dB, TP ≤ −1.0 | | |
| P5 | Captions | ≤42 chars/cue, 0 mid-sentence splits, translates as well | | |
| P6 | Reproducibility | rebuilds stably; **and** passes the strict `aiv-verify` (Phase 1.6) | | |
| P7 | Re-take cost | ≤ incumbent, gain table portable | | |
| — | **Verdict** | | | |
