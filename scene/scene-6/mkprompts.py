#!/usr/bin/env python3
"""Write the 25 prompt files for scene 6 — Central Park.

One beat per file, 6 s each. Ref convention (order matters):
  @Image1 = Sal, @Image2 = Mina, @Image3 = the location plate.
Model reads quoted lines aloud, so every prompt carries real dialogue and nothing
shouty/caps (a caps imperative gets spoken — learned on scene-01 v2).
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "prompts", "en")

SAL = ("@Image1 is Sal: a Black man in his late forties, short cropped hair, dark brown skin, "
       "a grave weathered face. He wears a long black wool overcoat over a black shirt, one thin "
       "silver chain at his collar, no hat, no badge, his hands in his coat pockets.")
MINA = ("@Image2 is Mina: an East Asian woman in her late twenties, long dark hair, round "
        "tortoiseshell glasses, a narrow oval face, thin lips. She wears a charcoal wool overcoat "
        "open over an oatmeal crew-neck sweater, jeans and dark boots.")
PATH = ("@Image3 is the location: a wide curving path in Central Park in late autumn, a thick "
        "carpet of fallen orange leaves, bare elms, low golden sun, Manhattan rooftops hazy "
        "beyond the trees.")
MALL = ("@Image3 is the location: the long straight Mall in Central Park in late autumn, an "
        "avenue of tall elms, golden light raking across the gravel path, green park lamps, "
        "hazy buildings at the end of the avenue.")
BENCH = ("@Image3 is the location: a black iron bench on a leaf-covered path beside Central "
         "Park's lake, low golden sun behind the water, the far dark shore beyond, fallen leaves "
         "everywhere, a few bare branches overhead.")

STYLE = ("Late autumn, low golden sunlight, long shadows, thin haze, cool shadows against warm "
         "highlights, fine 35 mm film grain, shallow depth of field, natural muted colour.")
ONLY = "Two people only. No third person anywhere in the park, no text on screen."

SOUND_NONE = "Their mouths stay closed; no speech, only the wind in the branches and leaves underfoot."

BEATS = [
    # (id, camera/action, dialogue, location)
    ("s01-arrive",
     "Wide static shot, long lens, compressed perspective. Sal walks toward the camera along the "
     "path from the middle distance, unhurried, hands in his coat pockets, looking down at the "
     "leaves, then lifting his head to look ahead. He is alone on the path. The low sun behind "
     "him rims his shoulders.",
     SOUND_NONE, PATH),
    ("s02-waits",
     "Medium static shot. Mina stands beside the black iron bench with a paper coffee cup in one "
     "hand and a phone in the other. She glances at the phone, puts it away in her coat pocket, "
     "looks down the path and sees him off-frame; her face lifts slightly and she stays where "
     "she is.",
     SOUND_NONE, PATH),
    ("s03-hello",
     "Two-shot, medium, both standing in profile to the camera on the leaf-covered path. Mina "
     "walks the last few steps to Sal and stops at arm's length. Neither of them reaches out.",
     'Mina says, light and dry, a young woman\'s voice: "You\'re late."\n'
     'Sal says, low and even, an older man\'s voice: "Four minutes."\n'
     'Mina says: "I counted."', PATH),
    ("s04-coffee",
     "Close two-shot at hip height on the path. Mina holds out a paper coffee cup; Sal takes it, "
     "their fingers not quite touching. Steam rises off the cup between them.",
     'Sal says: "What is it?"\n'
     'Mina says: "Coffee. It\'s terrible. Drink it anyway."', PATH),
    ("s05-walk-start",
     "Wide shot from behind them, camera tracking slowly forward as they walk away along the path "
     "side by side, a little apart, leaves turning under their boots. Their backs are to the "
     "camera and they never turn around.",
     'Mina says: "So where are we going?"\n'
     'Sal says: "Nowhere. That\'s the point."', PATH),
    ("s06-what-do-you-do",
     "Side-on tracking two-shot, camera moving with them as they walk left to right along the "
     "path, leaves kicking up at their feet, bare trees passing behind them.",
     'Mina says: "What do you do when you\'re not driving?"\n'
     'Sal says: "This."\n'
     'Mina says: "That\'s not an answer."', PATH),
    ("s07-translate",
     "Close shot, Mina walking, looking ahead rather than at him, seen from Sal\'s side slightly "
     "ahead of her. The low sun catches the rim of her glasses.",
     'Mina says, quietly: "I translate. All day I make other people say things I\'d never say."',
     PATH),
    ("s08-what-would-you-say",
     "Close shot on Sal walking, looking ahead, listening, the path soft and out of focus behind "
     "him. He does not turn his head.",
     'Sal says: "What would you say?"\n'
     "Mina's voice, off-frame: \"Depends who's asking.\"", PATH),
    ("s09-the-quiet",
     "Medium two-shot from the side under the elms of the Mall, long shadows lying across the "
     "gravel, the two of them walking steadily left to right.",
     'Mina says: "Twenty-two years. Do you ever get tired of it?"\n'
     'Sal says: "Not the driving. The quiet."', MALL),
    ("s10-the-book",
     "Close shot on Mina walking, glancing sideways at him as she asks, leaves drifting past "
     "between the camera and her.",
     'Mina says: "Did you read it before you gave it to me?"\n'
     'Sal says, off-frame: "Twice."', PATH),
    ("s11-gave-it-away",
     "Close shot on Sal walking, one shoulder lifting in a small shrug, his eyes on the path "
     "ahead.",
     'Mina says, off-frame: "And you still gave it away?"\n'
     'Sal says: "It was doing you more good."', PATH),
    ("s12-laughs",
     "Medium close shot on Mina in the open air of the park; she laughs, surprised out of her, "
     "looking down at the leaves and then back at him. Behind her are bare elms, the leaf-covered "
     "path and hazy rooftops in the low sun. Her glasses slip a little down her nose and stay there.",
     'Mina says, still laughing: "That\'s the nicest thing anyone\'s said to me in a year."',
     PATH),
    ("s13-expect",
     "Medium two-shot, both stopped in the path, facing each other three-quarters on, a few "
     "leaves drifting down between them. Neither of them moves to walk on yet.",
     'Mina says: "You\'re not what I expected."\n'
     'Sal says: "What did you expect?"', PATH),
    ("s14-bench-wide",
     "Wide static shot of the bench beside the lake with the late sun on the water. Sal sits at "
     "the right end of the bench, Mina beside him with a little space between them, paper cups "
     "in their hands. They look out at the water. Camera locked, no movement.",
     SOUND_NONE, BENCH),
    ("s15-ask",
     "Medium two-shot on the bench from the path side. Mina turns on the seat to face Sal, one "
     "knee drawn up onto the bench, her cup balanced on the arm. Sal is sitting beside her, "
     "turned toward her.",
     'Mina says: "Can I ask you something?"\n'
     'Sal says: "You\'ve been asking all afternoon."', BENCH),
    ("s16-in-the-way",
     "Medium close shot on Mina sitting on the bench in the open air, the lake soft and bright "
     "behind her and bare trees above, her hands wrapped around the cup. Sal sits beside her at the "
     "edge of the frame, also seated on the bench.",
     'Mina says: "Why\'d you help me that night?"\n'
     'Sal says, off-frame: "You were in the way of my cab."', BENCH),
    ("s17-serious",
     "Close shot on Sal on the bench, looking out at the water, not smiling, his cup held in both "
     "hands.",
     "Mina's voice, off-frame: \"I'm serious.\"\n"
     'Sal says: "So am I. I wanted to get home."', BENCH),
    ("s18-you-didnt",
     "Two-shot on the bench, the two of them sitting side by side facing the water in profile to "
     "the camera. A beat of silence with only the water moving, then Mina turns her head slightly "
     "toward him.",
     'Mina says: "You didn\'t, though."\n'
     'Sal says: "No."', BENCH),
    ("s19-liar",
     "Close shot on Mina on the bench, studying him, a small smile she does not try to hide.",
     'Mina says: "You\'re a terrible liar."\n'
     'Sal says, off-frame: "I\'m out of practice."', BENCH),
    ("s20-cold",
     "Medium shot on Mina sitting on the bench; she pulls her coat tighter around herself and looks "
     "down the path away from the water. Sal sits at the far end of the same bench, soft focus at "
     "the edge of the frame, the only other person in the shot.",
     'Mina says: "It\'s getting cold."', BENCH),
    ("s21-two-blocks",
     "Medium wide from the path: Mina stands up from the bench, cup in hand, and looks off down "
     "the path to the right. Sal stays seated, looking up at her.",
     'Mina says: "I live two blocks that way."', BENCH),
    ("s22-radiator",
     "Two-shot: Mina standing beside the bench with her coat closed and her eyes on the path away "
     "from him, Sal seated, still holding his cup.",
     'Mina says: "There\'s a radiator that doesn\'t work and a very good coffee machine."', BENCH),
    ("s23-not-a-pitch",
     "Medium two-shot from slightly below, Sal seated on the bench looking up at Mina standing over "
     "him, the low sun behind her head. Behind them the bench, the leaf-covered path, the water and "
     "bare trees; it is outdoors in the park.",
     'Sal says: "That\'s a strange sales pitch."\n'
     'Mina says: "It\'s not a pitch. It\'s an invitation."', BENCH),
    ("s24-all-right",
     "Two-shot at eye level: Sal still seated, Mina standing. He looks at her a long beat, then "
     "nods once and stands, picking up his cup.",
     'Sal says: "All right."\n'
     'Mina says: "That was easy."\n'
     'Sal says: "You asked."', BENCH),
    ("s25-walk-off",
     "Wide static shot of the path beside the lake. Mina slips her hand through Sal's arm and "
     "they walk away from the bench toward frame right, into the low sun, and out of the frame. "
     "Camera locked, no movement.",
     SOUND_NONE, BENCH),
]


SEATED_BLOCK = ("Both of them are seated on the black iron bench and stay seated through the "
                "whole shot; nobody stands up, nobody gets up, their feet stay on the ground. "
                "The bench holds nobody else; no third person sits beside them or stands anywhere "
                "behind them.")

OPEN_AIR = ("The scene is outdoors in Central Park in the open air: trees, path, water and "
            "distant buildings behind them. There is no wall, no interior, no studio backdrop, "
            "no flat grey background anywhere in the frame.")
NEEDS_AIR = {"s12-laughs", "s16-in-the-way", "s23-not-a-pitch"}
NEEDS_SEATED = {"s15-ask", "s16-in-the-way", "s18-you-didnt", "s20-cold"}


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    for name, action, dialogue, loc in BEATS:
        parts = [action, SAL, MINA, loc, dialogue]
        if name in NEEDS_AIR:
            parts.insert(1, OPEN_AIR)
        if name in NEEDS_SEATED:
            parts.insert(1, SEATED_BLOCK)
        parts += [STYLE, ONLY]
        text = "\n\n".join(parts) + "\n"
        with open(os.path.join(OUT, name + ".txt"), "w") as f:
            f.write(text)
        print("wrote", name)


if __name__ == "__main__":
    main()
