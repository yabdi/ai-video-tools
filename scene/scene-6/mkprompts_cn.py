#!/usr/bin/env python3
"""Write the Mandarin prompt set for scene 6 from the English set.

Every staging word stays identical to prompts/en/ — only the quoted line changes, and
the line is flagged as Mandarin so the model speaks putonghua rather than English.
Wordless beats get no `cn` file (the render falls back to the English clip).

    ../.venv/bin/python mkprompts_cn.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
EN = os.path.join(HERE, "prompts", "en")
CN = os.path.join(HERE, "prompts", "cn")

# Music of the scene, in Mandarin: his lines stay five or six syllables, hers are the
# longer ones. 「你挡我车了」 is the dry callback of the English "You were in the way of
# my cab"; 「是你问的」 lands like "You asked."
LINES = {
    "s03-hello": [
        ('Mina', 'light and dry, a young woman\'s voice', '你迟到了。'),
        ('Sal', 'low and even, an older man\'s voice', '四分钟。'),
        ('Mina', None, '我数着呢。'),
    ],
    "s04-coffee": [
        ('Sal', 'low and even, an older man\'s voice', '这是什么？'),
        ('Mina', 'light and dry, a young woman\'s voice', '咖啡。很难喝。你还是喝吧。'),
    ],
    "s05-walk-start": [
        ('Mina', 'light and dry, a young woman\'s voice', '那我们去哪儿？'),
        ('Sal', 'low and even, an older man\'s voice', '哪儿也不去。重点就是这个。'),
    ],
    "s06-what-do-you-do": [
        ('Mina', 'light and dry, a young woman\'s voice', '不开车的时候，你做什么？'),
        ('Sal', 'low and even, an older man\'s voice', '这个。'),
        ('Mina', None, '这不算回答。'),
    ],
    "s07-translate": [
        ('Mina', 'quietly, a young woman\'s voice', '我做翻译。一整天都在让别人说出我永远不会说的话。'),
    ],
    "s08-what-would-you-say": [
        ('Sal', 'low and even, an older man\'s voice', '那你会说什么？'),
        ('Mina', 'off-frame, a young woman\'s voice', '看是谁问。'),
    ],
    "s09-the-quiet": [
        ('Mina', 'light and dry, a young woman\'s voice', '二十二年。你厌倦过吗？'),
        ('Sal', 'low and even, an older man\'s voice', '不是开车。是安静。'),
    ],
    "s10-the-book": [
        ('Mina', 'light and dry, a young woman\'s voice', '送我之前，你读过吗？'),
        ('Sal', 'off-frame, an older man\'s voice', '读过两遍。'),
    ],
    "s11-gave-it-away": [
        ('Mina', 'off-frame, a young woman\'s voice', '那你还送人了？'),
        ('Sal', 'low and even, an older man\'s voice', '它在你那儿更有用。'),
    ],
    "s12-laughs": [
        ('Mina', 'still laughing, a young woman\'s voice', '这是我一年里听过最好听的话。'),
    ],
    "s13-expect": [
        ('Mina', 'light and dry, a young woman\'s voice', '你和我想的不一样。'),
        ('Sal', 'low and even, an older man\'s voice', '你想的是什么？'),
    ],
    "s15-ask": [
        ('Mina', 'light and dry, a young woman\'s voice', '我能问你件事吗？'),
        ('Sal', 'low and even, an older man\'s voice', '你一下午都在问。'),
    ],
    "s16-in-the-way": [
        ('Mina', 'light and dry, a young woman\'s voice', '那天你为什么要帮我？'),
        ('Sal', 'off-frame, an older man\'s voice', '你挡我车了。'),
    ],
    "s17-serious": [
        ('Mina', 'off-frame, a young woman\'s voice', '我说真的。'),
        ('Sal', 'low and even, an older man\'s voice', '我也是。我只想回家。'),
    ],
    "s18-you-didnt": [
        ('Mina', 'light and dry, a young woman\'s voice', '可你没有。'),
        ('Sal', 'low and even, an older man\'s voice', '没有。'),
    ],
    "s19-liar": [
        ('Mina', 'light and dry, a young woman\'s voice', '你撒谎很烂。'),
        ('Sal', 'off-frame, an older man\'s voice', '我很久没练了。'),
    ],
    "s20-cold": [
        ('Mina', 'light and dry, a young woman\'s voice', '天冷了。'),
    ],
    "s21-two-blocks": [
        ('Mina', 'light and dry, a young woman\'s voice', '我住那边。两条街。'),
    ],
    "s22-radiator": [
        ('Mina', 'light and dry, a young woman\'s voice', '有个不热的暖气，和一台很好的咖啡机。'),
    ],
    "s23-not-a-pitch": [
        ('Sal', 'low and even, an older man\'s voice', '这算什么推销。'),
        ('Mina', 'light and dry, a young woman\'s voice', '不是推销。是邀请。'),
    ],
    "s24-all-right": [
        ('Sal', 'low and even, an older man\'s voice', '好吧。'),
        ('Mina', 'light and dry, a young woman\'s voice', '这么容易。'),
        ('Sal', 'low and even, an older man\'s voice', '是你问的。'),
    ],
}


def block(lines):
    out = []
    for who, note, text in lines:
        if note:
            out.append(f"{who} says, in Mandarin Chinese (putonghua), not English, {note}: "
                       f"\u300c{text}\u300d")
        else:
            out.append(f"{who} says, in Mandarin Chinese (putonghua), not English: "
                       f"\u300c{text}\u300d")
    return "\n".join(out)


def main() -> None:
    os.makedirs(CN, exist_ok=True)
    for name in sorted(LINES):
        src = os.path.join(EN, name + ".txt")
        text = open(src).read()
        paras = text.strip().split("\n\n")
        # the dialogue is the only paragraph that names a speaker
        idx = [i for i, p in enumerate(paras) if " says" in p]
        if len(idx) != 1:
            raise SystemExit(f"{name}: expected 1 dialogue paragraph, found {len(idx)}")
        paras[idx[0]] = block(LINES[name])
        with open(os.path.join(CN, name + ".txt"), "w") as f:
            f.write("\n\n".join(paras) + "\n")
        print("wrote cn", name)
    print(f"{len(LINES)} Mandarin prompts")


if __name__ == "__main__":
    main()
