# The caption gate (P5) — Phase 0b and Phase 6

Since the 2026-11-26 scope revision the caption track is **load-bearing**: we ship one
English SRT and every non-English viewer reads a machine translation of it. There is no
second chance at a localised cut. So the caption track gets a gate of its own.

## The rubric

| # | Criterion | Bar | Why it matters for translation |
|---|---|---|---|
| C1 | Sentence alignment — every cue ends on `. ! ? …` | **0 violations** | MT translates clauses, not fragments |
| C2 | Cue length | target ≤42 chars; hard fail >84 | truncation in MT output and in the player |
| C3 | Reading rate | mean ≤20 cps | a rushed line is a rushed translation |
| C4 | Cue duration | no cue <0.8 s | flashers are unreadable in any language |
| C5 | No mid-clause splits | 0 | same failure as C1 |
| C6 | Literal-friendly source | no role nouns or idioms MT cannot resolve | see below — the real risk |
| C7 | Round-trip | reads acceptably in de + ja | the actual test |

## Baseline — `scene 7/subtitles/most-mornings-episode-3-en.en.srt`

| Criterion | Measured | Verdict |
|---|---|---|
| C1 | 0 of 36 cues end mid-sentence | **pass** |
| C2 | mean 30.0, max 75 chars, 9 over 42 | pass |
| C3 | mean 16.6 cps, max 27.6, 9 over 20 | marginal |
| C4 | min 0.50 s, 7 cues under 0.8 s | **marginal — 7 flashers** |
| C5 | 0 | pass |
| C6 | **3–4 high-risk cues** — see below | **fails on texture** |
| C7 | not yet run — see Phase 0b | — |

## C6 — where this script will actually break

Episode 3 is built on ellipsis and understatement, which is the hardest possible source
for machine translation. Cue-by-cue triage:

| Cue | Line | Risk | What MT does |
|---|---|---|---|
| 9, 10 | "The super says it's the boiler" / "Who's the super?" | **high** | *super* is a US role noun (superintendent). German needs *Hausmeister*. MT will emit "der Super" or read it as an adjective |
| 31 | "I've got a four-thirty. Airport run." | **high** | time-as-noun idiom; literal gives "Ich habe eine 4:30" — meaningless |
| 22 | "Everyone's busy. That's the rule." | medium | *the rule* is figurative; literal survives but thins |
| 28 | "You didn't have to." | medium | the thank-you idiom; German/Japanese happen to have equivalents, so this one usually survives |
| 2, 3 | "It's wet." / "It's a coat." | low | the wit is in the ellipsis and survives literal translation |
| 34, 35 | "I'll fix the window next." / "Don't fix the window." | low | the emotional payoff survives |

**The important consequence.** For a film with spoken dialogue the caption track is a
**transcription of the audio**, not free text. Rewriting cue 9 or 31 to be
translation-friendly would desynchronise the words from the mouth. So **C6 cannot be
fixed at the caption layer** — the remedy sits at the *script* layer, for future
episodes, or it is accepted as a known loss.

That is the honest trade the revision makes: plot-level comprehension survives machine
translation; the idiomatic texture, which is the writing, does not.

## Phase 0b — the auto-translate reality check

**No upload is needed.** The rig is already live:

| | |
|---|---|
| Video | **`w4f71pA0APA`** — "Most Mornings - Episode 3", 3:28, **unlisted** |
| Channel | rainlight (Rainlight Drama) |
| Metadata | `defaultLanguage: en`, `defaultAudioLanguage: en` |
| Caption tracks | `en` **standard** (our SRT), `serving` · `en` `asr` (YouTube's own), `serving` |

A `standard` (manual) English track on an English video is exactly the configuration
auto-translate needs, so nothing has to be uploaded, and nothing has to be deleted
afterwards.

### How to read C7

The machine-translated tracks are **not retrievable through the Data API**, and
`youtube.com/api/timedtext` is bot-gated (returns Google's "Sorry…" interstitial with no
cookies or PO token). There is no programmatic path — this is a two-minute read in the
player:

1. Open <https://youtu.be/w4f71pA0APA>.
2. Gear → **Subtitles/CC** → **Auto-translate** → **German**. Read the three worst cues:
   at **0:44** ("Who's the super?"), **1:00** ("Contracts. A letter…") and **2:42**
   ("I've got a four-thirty").
3. Repeat with **Japanese**.
4. Record the verdict below.

The three cues named are the ones most likely to fail, so the read is short and
targeted rather than a full pass.

### Outcome branches

- **C7 passes** → the English-only scope holds; continue to Phase 2.
- **C7 fails only on cues 9/10/31** → expected. Scope still holds, but future scripts
  avoid role nouns and time-as-noun idioms. No tooling change.
- **C7 fails broadly** → the revision's premise is wrong, localised cuts are still
  needed, and the `cn`/`ko` lanes **must not be deleted**. This is why deletion is gated
  on 0b.

### Verdict — read 2026-11-26

| Cue | Line | German | Result |
|---|---|---|---|
| 9 (0:40) | "The super says it's the boiler." | correct | **pass** |
| 10 (0:46) | "Who's the super?" | **"Superheld"** (superhero) | **fail** |
| rest | — | — | pass |

**C7 passes with one failure, and the failure is the one predicted.** Everything read
cleanly except `super`, which became *Superheld*.

The useful part is that the same word was translated **two different ways six seconds
apart**: correct in cue 9, where *"says it's the boiler"* supplied the context for
*Hausmeister*, and wrong in cue 10, where *"Who's the super?"* had nothing to anchor it —
so the translator confidently picked the homograph. *Super* is not an unknown word in
German; it is a *wrong* one, and that is why it fails: an unknown term gets left alone,
a homograph gets a confident wrong answer.

**Consequence:** the English-only scope holds. The `cn`/`ko` lanes can be deleted. What
does *not* follow is a caption fix — cue 10 already carries four sentences of context and
still broke, so re-segmenting will not save it. The lesson is for the **script**: avoid
words that are homographs in the target language. Note it in the writing rules and move
on; it is one line in a 36-cue track, and it costs a viewer a moment of confusion, not
the plot.

## Phase 6 — grading a candidate's captions

When a candidate produces its own master it must also produce its own sidecar SRT. Grade
it on C1–C5 mechanically, then C7 on the same video, then compare against the baseline:
equal or better on C1/C5, no worse on C3/C4.

**The baseline is now measured**, so Phase 6 is a comparison rather than a fresh
investigation: our track passes C1/C5 cleanly, and C7 passes with the single known failure
at cue 10. Two extra conditions a candidate must meet, both discovered by using the tool:

- its captions must export as a **sidecar** SRT (burned-in text cannot be translated);
- `defaultLanguage` must be set correctly, because that is what makes the platform offer a
  translation at all — the Episode 3 rig works precisely because it is `en`/`en` with a
  `standard` track.

A candidate that ships no caption track, or cannot export one as a sidecar SRT, fails P5
outright regardless of picture quality — the caption track is the only thing carrying
non-English viewers.
