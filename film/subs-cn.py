#!/usr/bin/env python3
"""Build the Mandarin caption track by translating the English cues, in place.

The screenplay's beat grid does not move between language cuts — only the words do — so
a translated cut needs no new timing pass: read the English credits-cut SRT, keep every
cue number and timecode exactly, and swap the text. Re-ASR-ing would invent new
boundaries for no gain and would have to be re-checked at every cut.

    ../../.venv/bin/python subs-cn.py           # -> ../08_deliverables/subtitles/most-mornings-credits-cn.srt
    ../../.venv/bin/python subs-cn.py --check   # verify the table still matches the English file

The source is `most-mornings-credits-en.srt` (35 cues, +3 s for the cards). If the
English track is rebuilt, re-run this: the cue count assert is what catches a drift.

Lines come from Film/02_script/dialogue-en-cn-ko.md (movements I, II, IV) and the
approved movement III set (2026-11-22). The novel's title stays English by decision —
it is a proper noun and the character names it as printed on the cover.
"""
import argparse
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
SUB = HERE.parent / "08_deliverables" / "subtitles"
SRC = SUB / "most-mornings-credits-en.srt"
OUT = SUB / "most-mornings-credits-cn.srt"

# Cue order must match SRC one-for-one; the assert below is the contract.
CN = [
    "救命！谁来帮帮我！放开我！",              # 1  scream, off
    "救命！谁来帮帮我！放开我！",              # 2  scream, in the alley
    "放开她！警察已经拐过来了！",              # 3
    "谢谢你……谢谢你救了我。",                  # 4
    "快点，我的车就在这儿。",                  # 5
    "快上车，别淋雨了。",                      # 6
    "去哪儿？",                                # 7  off — front seat
    "西八十四街。",                            # 8
    "你没事了。",                              # 9
    "我到了。",                                # 10
    "我看着你进去。",                          # 11
    "谢谢你……为这一切。",                      # 12
    "进来吧，你都湿透了。我给你泡杯热茶。",    # 13
    "你太客气了。可我得回去干活了。",          # 14
    "好好睡一觉。",                            # 15
    "咖啡，黑咖啡，带走。",                    # 16
    "还要别的吗？",                            # 17 off — counterman
    "不好意思。",                              # 18
    "我能坐下吗？就坐一会儿。",                # 19
    "请。",                                    # 20
    "西八十四街。",                            # 21
    "你记得。",                                # 22
    "米娜。",                                  # 23
    "萨尔。",                                  # 24
    "我一直没好好谢你。",                      # 25
    "你谢过了。",                              # 26
    "这是什么书？",                            # 27
    "Evvie Drake Starts Over.",                # 28 proper noun, kept in English
    "讲的是两个陌生人偶然相遇的故事，结局很美。",  # 29
    "我得走了。我迟到了。",                    # 30
    "我还能再见到你吗？",                      # 31
    "你为什么喜欢这本书？",                    # 32
    "他们谁也不向谁要求什么，只是陪伴彼此。",  # 33
    "你会喜欢这个结局的。",                    # 34
    "我每天早上差不多都在这儿。",              # 35
]

# Off-screen voices are italicised, exactly as in the English track.
ITALIC = {1, 7, 17}


def build(src_text: str) -> str:
    blocks = [b for b in src_text.strip().split("\n\n") if b.strip()]
    if len(blocks) != len(CN):
        raise SystemExit(f"{SRC.name} has {len(blocks)} cues but the table has {len(CN)} "
                         f"— the English track was rebuilt; re-check the mapping")
    out = []
    for i, (block, text) in enumerate(zip(blocks, CN), 1):
        lines = block.split("\n")
        number, timing = lines[0], lines[1]
        body = f"<i>{text}</i>" if i in ITALIC else text
        out.append(f"{number}\n{timing}\n{body}")
    return "\n\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="build in memory and compare with the file on disk")
    args = ap.parse_args()
    if not SRC.exists():
        print(f"missing {SRC}", file=sys.stderr)
        return 1
    text = build(SRC.read_text())
    if args.check:
        disk = OUT.read_text() if OUT.exists() else ""
        if disk == text:
            print(f"ok: {OUT.name} matches ({len(CN)} cues)")
            return 0
        print(f"DIFFERS: {OUT} is stale — re-run without --check", file=sys.stderr)
        return 2
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(f"wrote {OUT} ({len(CN)} cues)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
