#!/usr/bin/env python3
"""Write the Mandarin prompt set for scene 4 from the English set.

Every staging word stays identical to prompts/en/. Only the quoted lines change, and a
single sentence names the spoken language, so the language is the only variable between
the two cuts. Wordless beats (s1-diner s2-page s3-enter s5-lid s6-sees) get no cn file;
render.sh falls back to the English prompt for those, which is how the cuts share them.

    ../.venv/bin/python mkprompts_cn.py [--check]

Marquee note: beat 12 names the novel in English on purpose (the owner's call,
2026-11-22) — the proper noun stays English inside a Mandarin line.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EN = os.path.join(HERE, "prompts", "en")
CN = os.path.join(HERE, "prompts", "cn")

NOTE = (" Every line of dialogue in this shot is spoken in Mandarin Chinese (putonghua),"
        " not English; keep the timing and the mouth to the Mandarin.")

# Movement III was never translated in the dialogue table ("Pending"); these are the
# lines approved 2026-11-22, one list per beat in the order the quotes appear.
LINES = {
    "s4-order": ["咖啡，黑咖啡，带走。", "还要别的吗？"],
    "s7-cross": ["不好意思。"],
    "s8-ask": ["我能坐下吗？就坐一会儿。", "请。"],
    "s9-sit": ["西八十四街。", "你记得。"],
    "s10-names": ["米娜。", "萨尔。"],
    "s11-thanks": ["我一直没好好谢你。", "你谢过了。"],
    "s12-talk": ["这是什么书？", "Evvie Drake Starts Over."],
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
