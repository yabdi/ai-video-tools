# Tooling decision record — replace ai-video-tools, or keep it?

**27 November 2026 · Yusuf Abdi · evidence from a two-day trial, $1.69 of rented compute**

---

## Recommendation

**Keep ai-video-tools. Do not replace it.**

Three findings decide it:

1. **The only viable candidate cannot be driven from a pipeline.** Castcut is a human
   workbench: it exposes 188 HTTP routes and *none of them renders a clip*. Its clip path
   needs a browser, a populated Cast → Scene → Run object graph, and an LLM.
2. **Swapping generation to open weights is not justified.** LTX-2.5 at its best honest
   recipe is *close* to the published Venice takes — same league, still not the equal — at
   **350 seconds per 5.8-second beat**, roughly 60× realtime.
3. **What the repo gives you is the thing none of them has.** Data-driven lanes, a
   verification gate that can now actually fail, per-take gain tables, and byte-reproducible
   rebuilds. No open-source project surveyed offers that combination.

What the trial *did* produce is worth keeping: a proven reference set, a stricter verifier,
a film-segments command, and one genuine upgrade you can take or leave — **LTX-2.5 on a
rented A40 as a drafting and iteration engine**, sitting behind Venice finals.

---

## The question, and what changed about it

The question was narrow: is there an existing open-source AI-video tool that can replace this
repo, or most of it?

Two things reshaped it mid-trial, and both are recorded because they change what "replace"
even means:

- **Scope narrowed to English-only.** One English master plus one English caption track;
  external services auto-translate the captions for other languages. Localised cuts stop
  being a requirement, which removes the repo's single strongest moat — and it retires
  burned-in captions from published artifacts, because pixels cannot be translated.
- **The caption track became load-bearing.** It now carries every non-English viewer, so it
  moved from nice-to-have to a gate of its own.

---

## How the decision was tested

The rule was registered before any money was spent, and each phase had a kill criterion:

| Phase | Question | Outcome |
|---|---|---|
| 0 | Fix the bar; does auto-translation actually work? | German read: passes, one homograph (super → *Superheld*) |
| 1 | Who is even eligible? | Castcut alone; Open Cinema Studio demoted to read-only |
| 1.5 | Are the measuring instruments sound? | 22 checks green; instrument check is now a script |
| 1.6 | Are the reference cuts clean under the strict gate? | All 7 cuts pass; film segments were missing and were regenerated |
| 2a | Does Castcut boot without a GPU? | Yes; 47 GB model set measured from its own catalog |
| 2b | Does the stack stand up on rented hardware? | Four gates passed; 12.2 s warm per clip |
| 3a | Can Castcut be driven headlessly? | **No — no clip endpoint exists** |
| 3b | Engine A/B, cheap recipe | Fails: identity drift, object substitution, one collapse |
| 3c | Engine A/B, honest recipe | Recovers; close, not a win |
| 3d | Two-stage upscale with an image guide | Works; best LTX output; 350 s per beat |

Phases 4–7 were designed to grade a candidate that Phase 3a had already disqualified. They
were **not run**, and this record does not pretend otherwise.

---

## Evidence

| # | Property | Bar | What was measured | Verdict |
|---|---|---|---|---|
| **P1** | Look and identity | ≥60 % blind win, or fewer than the incumbent's 38 critical faults | Three scene-7 beats conditioned on the published takes' own first frames. Distilled 4-step: fails all three. Dev + CFG 3: set and wardrobe recovered, contact still wrong. Two-stage + guide at 1280×704: both figures held, more detail, 350.4 s | **Not won.** Same league, needs re-takes; the published frame is crisper and the faces are not the actors |
| **P2** | Dialogue | Word error no worse than baseline (ASR logprob −0.40) | LTX generated audio on every run — AAC 48 kHz stereo, in the same pass | **Untested.** Nobody transcribed it |
| **P3** | Continuity | Drift across 7 shots no worse than published | Scene 5 was never rebuilt, because Castcut could not be driven | **Not tested — moot** |
| **P4** | Loudness | −14.0 ±0.3 LUFS, TP ≤ −1.0 | Reference masters measured; no candidate master was ever produced | **Not tested — moot** |
| **P5** | Captions | Sidecar SRT, sentence-aligned, translatable | Our own track: 0 of 36 cues split mid-sentence; auto-translation passes with one homograph | **Ours passes.** The candidate ships no captions we could verify headlessly |
| **P6** | Reproducibility | Rebuilds stably | ComfyUI returned an identical prompt+seed from cache in **0.01 s** | **Moot** for the candidate; a useful fact for us |
| **P7** | Re-take economics | No worse than incumbent | 350 s/beat two-stage, 88 s single-stage, 21 s distilled, against ~$0.29 a hosted Venice take | **Fails on time** |

The honest summary of that table: **one property was measured and lost, one is arguably
better, and five were never tested** because the candidate disqualified itself on
operability before the quality phases could run.

---

## Why three of the four outcomes died

- **Adopt Castcut.** Dead on Phase 3a. There is no clip endpoint; scene-runs merely
  persists a SceneRun that references Scenes and a Cast that must already exist, and
  docs/http-api.md documents prompt tools and ComfyUI admin only.
- **Hybrid — Castcut as the front end, aiv-* as the mastering spine.** Dies with it. A
  front end that cannot be scripted cannot be a pipeline stage.
- **Reject and swap generation to open weights.** Survives on capability, fails on cost and
  on quality. LTX-2.5 can make a legitimate shot; it cannot yet make *your* shot without the
  same re-take discipline you already have, and each beat costs a minute of GPU instead of
  thirty cents.
- **Hybrid in reverse — keep aiv-* as the pipeline, treat a workbench as a manual
  exploration tool.** **This survives**, and is what the recommendation rests on.

---

## The one upgrade worth taking

Not a replacement — an addition. **LTX-2.5 dev on a rented A40, used for drafts and re-take
exploration, with finals still shot on Venice.**

| | |
|---|---|
| Hardware | A40 48 GB, secure cloud, **$0.59/h** |
| Recipe | dev transformer int8, CFG 3 (so the negative engages), 20 steps, LTXVImgToVideo |
| Draft quality | single-stage 768×448, **88 s per 5.8 s beat** |
| Best quality | two-stage with LTXVAddGuide at frame 0, 1280×704, **350 s per beat** |
| Cheap exploration | distilled 4-step, **21 s per beat** — quality is not publication-grade |
| Setup | ~47 GB of weights on a pod; ~10–25 min to download; ComfyUI 0.45.0 |

The value is iteration: 21 seconds to see whether a staging idea works, instead of a hosted
call per attempt. It is **not** a cost saving at final quality — 350 s a beat on $0.59/h is
about the same order as the hosted fee, before your time.

---

## What the trial fixed regardless

These stand whatever the decision, and they are arguably the most durable outcome:

- **Verification can now fail.** Three verifiers swallowed their own failures: || true on
  ASR, on loudness, and on decode. Worse, a clean ffmpeg exit code is not a clean decode —
  a 40 %-truncated clip printed "Invalid NAL unit size" and still exited 0. All three now
  require exit 0 **and** empty diagnostics, name what failed, and exit 1.
- **aiv-info honours AIV_DIR** like every other command. It used to read $PWD and
  silently report "generic tools only", so a check could pass while testing nothing.
- **Film segments have one implementation.** film/segments.sh, called by build.sh and
  exposed as aiv-film-segments, so review segments can be re-cut from a finished master
  without rebuilding it — which is why they had gone missing unnoticed.
- **The reference set is proven, not assumed.** All four scene cuts and all three film cuts
  pass the strict gate; three segments-* sets were regenerated.

---

## Cost

Measured from Runpod billing, not estimated: **$1.687** in total.

| Component | Amount |
|---|---|
| GPU time | $1.0707 |
| Disk | $0.6163 |
| **Total** | **$1.6870** |

**Disk was 37 % of the trial** — persistent volumes billing while the pod was stopped. Both
pods and both volumes are now deleted; list-pods returns empty. The lesson generalises:
park a pod and you keep paying for its disk, and a host-pinned volume cannot be started
elsewhere if its host fills up.

---

## Open items

[[Rotate the Hugging Face token when convenient — it was passed inline once into a pod environment because no runpodctl was installed to read it from file. Not urgent; the pod is deleted.]]

[[The segments-180s-* review sets for the 3-minute cut are still missing, and film/build-4.sh still cuts them inline. Same remedy as the 90-second cuts.]]

[[P2 (dialogue), P3 (continuity) and P4 (loudness) were never tested against LTX. If the drafting-engine upgrade is taken up, P2 is the one worth closing first — it is the cheapest and the audio exists already.]]

- The HF_TOKEN Runpod secret (zwm56h6vw2) remains in the account, encrypted and reusable.
  Delete it when the drafting lane is retired.
- Phase 6's caption gate is written and ready but was never pointed at a candidate.

---

## Appendix A — reproducing the key measurements

1. The reference set under the strict gate, locally and free: for each of scene 3,
   scene 4, scene 6 and scene 7, run aiv-verify with AIV_DIR pointing at that folder;
   then once more in Film/06_assembly for the en cut.

2. The instruments that do the grading:
   docs/tooling-decision/instrument-check.sh --deep

3. The review segments for one cut: from Film/06_assembly, run aiv-film-segments en


The LTX graphs are recorded in the plan at docs/tooling-decision/README.md, phases 2b, 3b,
3c and 3d, with node-level detail.

---

## Appendix B — evidence index

| File | What it shows |
|---|---|
| evidence/ltx25-smoke-768x512-3.9s.mp4 | First successful LTX render, with audio |
| evidence/dev-cmp-s01-published-top-dev-bottom.png | s01-door: published vs LTX dev |
| evidence/dev-cmp-s13-published-top-dev-bottom.png | s13-wd40: published vs LTX dev |
| evidence/dev-cmp-s27-published-top-dev-bottom.png | s27-ask: published vs LTX dev |
| evidence/ab-s27-ask-published-top-ltx-bottom.png | The distilled-recipe collapse |
| evidence/s27-threeway-published-single-guided.png | Published · single-stage · guided two-stage |
| evidence/s27-singlestage-vs-twostage.png | The unguided two-stage failure (my graph bug) |
| instrument-check-2026-11-26.log | The instrument check as run |

All paths are relative to docs/tooling-decision/.
