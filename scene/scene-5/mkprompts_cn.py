#!/usr/bin/env python3
"""Write the Mandarin prompt set for scene 5 from the English set.

Every staging word stays identical to prompts/en/. Only the quoted lines change, and a
single sentence names the spoken language, so the language is the only variable between
the two cuts. The silent beat (s6-hug) gets no cn file; render.sh falls back to the English
prompt for it, which is how the two cuts share it.

    ../.venv/bin/python mkprompts_cn.py [--check]

These are movement IV's lines from Film/02_script/dialogue-en-cn-ko.md — the
lines the takes were generated from, not a later translation.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EN = os.path.join(HERE, "prompts", "en")
CN = os.path.join(HERE, "prompts", "cn")

NOTE = (" Every line of dialogue in this shot is spoken in Mandarin Chinese (putonghua),"
        " not English; keep the timing and the mouth to the Mandarin.")

# Movement IV, from the dialogue table (settled, not retranslated here).
LINES = {
    "s1-clock": ["讲的是两个陌生人偶然相遇的故事，结局很美。"],
    "s2-go": ["我得走了。我迟到了。"],
    "s3-ask": ["我还能再见到你吗？"],
    "s4-why": ["你为什么喜欢这本书？", "他们谁也不向谁要求什么，只是陪伴彼此。"],
    "s5-gift": ["你会喜欢这个结局的。"],
    "s7-smile": ["我每天早上差不多都在这儿。"],
}


def swap(paragraph: str, lines: list[str]) -> str:
    """Replace the quoted strings in order, leaving every staging word in place."""
    parts = paragraph.split('"')
    quoted = len(parts) // 2
    if quoted != len(lines):
        raise SystemExit(f"expected {len(lines)} quoted lines, found {quoted}")
    # Rebuild without the ASCII quotes: the corners carry the line instead.
    out = parts[0]
    for i, text in enumerate(lines):
        out += f"「{text}」" + parts[2 * i + 2]
    return out.rstrip() + NOTE


def main() -> None:
    check = "--check" in sys.argv
    if not check:
        os.makedirs(CN, exist_ok=True)
    for name, lines in sorted(LINES.items()):
        src = os.path.join(EN, name + ".txt")
        paras = open(src).read().strip().split("\n\n")
        hit = [i for i, p in enumerate(paras) if '"' in p]
        if len(hit) != 1:
            raise SystemExit(f"{name}: expected 1 paragraph with quotes, found {len(hit)}")
        out = list(paras)
        out[hit[0]] = swap(paras[hit[0]], lines)
        text = "\n\n".join(out) + "\n"
        dest = os.path.join(CN, name + ".txt")
        if check:
            print(f"--- {name}: {len(lines)} line(s), {len(text)} chars -> {dest}")
        else:
            with open(dest, "w") as f:
                f.write(text)
            print("wrote cn", name)
    print(f"{len(LINES)} Mandarin prompts{' (check only)' if check else ''}")


if __name__ == "__main__":
    main()
