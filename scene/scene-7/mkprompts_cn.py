#!/usr/bin/env python3
"""Write the Mandarin prompt set for Episode 3 from the English set.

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
    "s02-coat": [
        ('Mina', 'light and dry, a young woman\'s voice', '外套给我。'),
        ('Sal', 'low and even, an older man\'s voice', '湿了。'),
        ('Mina', None, '那是外套。'),
    ],
    "s05-howlong": [
        ('Sal', 'low, an older man\'s voice', '多久了？'),
        ('Mina', 'light and dry, a young woman\'s voice', '十月开始。'),
    ],
    "s06-wrench": [
        ('Sal', 'low, an older man\'s voice', '阀门卡住了。没坏。'),
        ('Mina', 'off-frame, a young woman\'s voice', '有区别吗？'),
        ('Sal', None, '永远有区别。'),
    ],
    "s07-super": [
        ('Mina', 'light and dry, a young woman\'s voice', '管理员说这是锅炉的问题。永远是锅炉。'),
    ],
    "s08-eddie": [
        ('Sal', 'low, an older man\'s voice', '管理员是谁？'),
        ('Mina', 'light and dry, a young woman\'s voice', '埃迪。七十了。他不来。'),
        ('Sal', None, '那就是阀门。'),
    ],
    "s09-clean": [
        ('Mina', 'off-frame, a young woman\'s voice', '你常干这个？'),
        ('Sal', 'low, an older man\'s voice', '车会坏。'),
    ],
    "s10-translate": [
        ('Mina', 'light and dry, a young woman\'s voice', '我做翻译。一天九个小时，译别人的句子。'),
        ('Sal', 'off-frame, an older man\'s voice', '什么样的？'),
    ],
    "s11-contracts": [
        ('Mina', 'light, a young woman\'s voice', '合同。还有一封有人不敢寄的信。'),
    ],
    "s12-best": [
        ('Sal', 'low, an older man\'s voice', '你译过最好的东西是什么？'),
        ('Mina', 'quietly, a young woman\'s voice', '一封情书。去年。我到现在还在想。'),
    ],
    "s13-wd40": [
        ('Mina', 'off-frame, a young woman\'s voice', '这里的人都在赶着去他们不想去的地方。'),
    ],
    "s14-where": [
        ('Sal', 'low, an older man\'s voice', '你想去哪儿？'),
        ('Mina', 'light, a young woman\'s voice', '这儿。这就是问题。'),
    ],
    "s15-floor": [
        ('Mina', 'quietly, a young woman\'s voice', '我喜欢这里。我只是不喜欢周二晚上九点。'),
    ],
    "s16-call": [
        ('Sal', 'low, an older man\'s voice', '那就找个人。'),
        ('Mina', 'light, a young woman\'s voice', '大家都很忙。这是规矩。'),
    ],
    "s17-notbusy": [
        ('Sal', 'low, an older man\'s voice', '我不忙。'),
    ],
    "s19-heat": [
        ('Sal', 'low, an older man\'s voice', '好了。一个小时，就暖了。'),
    ],
    "s20-hands": [
        ('Sal', 'low, an older man\'s voice', '洗手间在哪？'),
        ('Mina', 'off-frame, a young woman\'s voice', '第二扇门。毛巾在钩子上。'),
    ],
    "s24-sofa": [
        ('Mina', 'light, a young woman\'s voice', '我给你冲了热巧克力。坐。'),
    ],
    "s25-cup": [
        ('Sal', 'low, an older man\'s voice', '你不用这样。'),
        ('Mina', 'with a small smile, a young woman\'s voice', '就两分钟。'),
    ],
    "s27-ask": [
        ('Mina', 'light, a young woman\'s voice', '你没有别的想问的了？'),
    ],
    "s28-early": [
        ('Sal', 'low, an older man\'s voice', '我四点半要起。去机场。熟客。'),
    ],
    "s29-sleep": [
        ('Mina', 'quietly, a young woman\'s voice', '那你就睡吧。'),
        ('Sal', 'low and even, an older man\'s voice', '嗯。'),
    ],
    "s32-hug": [
        ('Sal', 'low, into her hair, an older man\'s voice', '下次我修窗户。'),
        ('Mina', 'light, a young woman\'s voice', '别修窗户。'),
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
