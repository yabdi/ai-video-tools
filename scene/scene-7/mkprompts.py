#!/usr/bin/env python3
"""Write the 34 prompts for Episode 3, second cut — "Nothing to Fix".

Same pipeline as before, with three hard rules learned from the first cut:
  * one geography for the flat — couch frame-left, table centre, radiator frame-right
    (the first cut cut a solo on Mina to a wide with Sal on the other side of the room,
    which read as him teleporting behind her);
  * a beat framed on one person says the other is out of frame;
  * tool work is shot as inserts on hands only, with the tool named — an unnamed
    "hand on the valve" made the model invent a clothes iron.

Wardrobe: Mina is in the oatmeal sweater until beat 23; from beat 24 she is in the dark
navy plush robe over a short black satin slip (carried over from the adult scene's
opening wardrobe — the wardrobe only, nothing else from that scene).

    ../.venv/bin/python mkprompts.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "prompts", "en")

SAL = ("@Image1 is Sal: a Black man in his late forties, short cropped hair, dark brown "
       "skin, a grave weathered face. He wears a black shirt with the sleeves rolled to "
       "the elbow, one thin silver chain at the collar, no coat, no cap, no badge.")
MINA = ("@Image2 is Mina: an East Asian woman in her late twenties, long dark hair, round "
        "tortoiseshell glasses, a narrow oval face. She wears an oatmeal crew-neck sweater "
        "and jeans, dark socks.")
MINA_ROBE = ("@Image2 is Mina: an East Asian woman in her late twenties, long dark hair, round "
             "tortoiseshell glasses, a narrow oval face. She wears a dark navy plush robe, "
             "open, over a short black satin slip; her feet are bare and her hair is down.")

ROOM = ("@Image3 is the location: her small New York living room at night — half-unpacked "
        "cardboard boxes, one battered armchair, a low wooden table, one warm lamp, and a "
        "cast-iron radiator under the window with the city night beyond. The couch is at "
        "frame left, the table in the centre, the radiator under the window at frame right; "
        "the whole episode keeps that geography.")
RAD = ("@Image3 is the location: the cast-iron radiator under the window, close — a brass "
       "valve at the right end, worn floorboards, the edge of a cardboard box, the city "
       "outside the glass.")
DOOR = ("@Image3 is the location: the steel door of the flat standing open onto the dim "
        "first-floor corridor, coat hooks on the wall beside it, warm light from the room.")
BATH = ("@Image3 is the location: the small bathroom — a white porcelain sink with a chrome "
        "tap, a mirror above it, a towel on a hook beside it, white tiles and a warm bulb.")
HALL = ("@Image3 is the location: the narrow hallway, with the bedroom door open on the "
        "left and warm lamplight coming out of it, the front door at the far end, worn "
        "floorboards.")

STYLE = ("Night interior, one warm lamp against cool window light, fine 35 mm film grain, "
         "shallow depth of field, muted warm grade.")
ONLY = "Two people only. No third person, nobody in the corridor, no text on screen."
SILENT = ("Nobody speaks in this shot: no dialogue, no voice-over, no narration. Only the "
          "room.")
SPACE = ("A small, real, half-moved-in flat: one room, one window, the radiator under it. "
         "No wider space than that.")

# (name, action, dialogue, location, wardrobe)  — wardrobe: 'sweater' | 'robe'
BEATS = [
    ("s01-door",
     "The frame holds one person only: Sal. He steps in from the dim corridor carrying a "
     "canvas tool bag in one hand, stops on the mat just inside, and looks up into the room. "
     "Mina is not in this shot.",
     None, DOOR, "sweater"),
    ("s02-coat",
     "Two-shot at the open door: Mina holds out one hand for his coat. Sal shrugs it off and "
     "gives it to her; she hangs it on the hook beside the door. He stands in his black "
     "shirt, the tool bag at his feet.",
     'Mina says, light and dry, a young woman\'s voice: "Give me your coat."\n'
     'Sal says, low and even, an older man\'s voice: "It\'s wet."\n'
     'Mina says: "It\'s a coat."', DOOR, "sweater"),
    ("s03-room",
     "Wide static shot of the room from the doorway: the couch at frame left, the low table "
     "in the centre, the radiator cold under the window at frame right. Sal has set the tool "
     "bag down by the table and is looking around at the boxes.",
     None, ROOM, "sweater"),
    ("s04-crouch",
     "Medium shot from low, at the radiator: Sal crouches down in front of it and lays one "
     "hand flat on the cold iron, testing it.",
     None, RAD, "sweater"),
    ("s05-howlong",
     "Two-shot at the radiator: Sal kneels in front of it at frame right, Mina stands a few "
     "steps behind him at frame left, arms folded, watching.",
     'Sal says, low: "How long?"\n'
     'Mina says: "Since October."', ROOM, "sweater"),
    ("s06-wrench",
     "Close insert on hands only: Sal\'s two hands on an adjustable wrench, fitting it over "
     "the brass valve at the end of the radiator, and turning. The valve does not move. Only "
     "his hands, the wrench, the valve and the iron are in frame.",
     'Sal says: "Valve\'s stuck. Not broken."\n'
     'Mina says, off-frame: "There\'s a difference?"\n'
     'Sal says: "There\'s always a difference."', RAD, "sweater"),
    ("s07-super",
     "Medium shot on Mina, standing with her arms folded, looking down at him off-frame.",
     'Mina says: "The super says it\'s the boiler. It\'s always the boiler."', ROOM, "sweater"),
    ("s08-eddie",
     "Two-shot at the radiator: Sal kneeling at frame right, not looking up, Mina standing at "
     "frame left.",
     'Sal says: "Who\'s the super?"\n'
     'Mina says: "Eddie. He\'s seventy. He doesn\'t come."\n'
     'Sal says: "Then it\'s the valve."', ROOM, "sweater"),
    ("s09-clean",
     "Close insert on hands only: a rag and a small wire brush in Sal\'s hands, cleaning the "
     "seized brass valve, flakes of rust falling onto the floorboards.",
     'Mina says, off-frame: "You do this a lot?"\n'
     'Sal says: "Cabs break."', RAD, "sweater"),
    ("s10-translate",
     "Medium shot on Mina, leaning against the back of the couch at frame left, talking.",
     'Mina says: "I translate. Nine hours a day of other people\'s sentences."\n'
     'Sal says, off-frame: "What kind?"', ROOM, "sweater"),
    ("s11-contracts",
     "Close shot on Mina, thinking about it, a small frown.",
     'Mina says: "Contracts. A letter somebody\'s afraid to send."', ROOM, "sweater"),
    ("s12-best",
     "Two-shot: Sal kneeling at the radiator at frame right, looking up at her for the first "
     "time; Mina standing at frame left.",
     'Sal says: "What\'s the best thing you ever translated?"\n'
     'Mina says: "A love letter. Last year. I still think about it."', ROOM, "sweater"),
    ("s13-wd40",
     "Close insert on hands only: Sal\'s hand holding a blue and yellow WD-40 spray can, the "
     "thin straw nozzle aimed into the valve, spraying; a fine mist, then his other hand "
     "working the valve. Only the hands, the can and the iron are in frame.",
     'Mina says, off-frame: "Everyone here is in a hurry to be somewhere they don\'t want '
     'to be."', RAD, "sweater"),
    ("s14-where",
     "Two-shot: Sal at the radiator at frame right with the can in his hand, Mina at frame "
     "left, and he stops what he is doing to listen.",
     'Sal says: "Where do you want to be?"\n'
     'Mina says: "Here. That\'s the problem."', ROOM, "sweater"),
    ("s15-floor",
     "Medium shot: Mina has sat down on the floor with her back against the couch at frame "
     "left, knees up, glass of water beside her; Sal is at the radiator at frame right. Both "
     "of them in frame, a clear space between them.",
     'Mina says: "I like it here. I just don\'t like nine p.m. on a Tuesday."', ROOM, "sweater"),
    ("s16-call",
     "Two-shot, the same staging: she on the floor at frame left, he at the radiator at "
     "frame right.",
     'Sal says: "So call somebody."\n'
     'Mina says: "Everyone\'s busy. That\'s the rule."', ROOM, "sweater"),
    ("s17-notbusy",
     "Close shot on Sal at the radiator, still working, not looking up.",
     'Sal says: "I\'m not busy."', RAD, "sweater"),
    ("s18-knock",
     "Medium static shot at the radiator. It knocks twice, hard, and begins to tick. Sal sits "
     "back on his heels with the wrench in one hand and watches it.",
     None, RAD, "sweater"),
    ("s19-heat",
     "Two-shot: Sal at the radiator at frame right, hand still on the iron; Mina on the floor "
     "at frame left, looking at it.",
     'Sal says: "There. An hour, it\'ll be warm."', ROOM, "sweater"),
    ("s20-hands",
     "Medium shot on Sal at the radiator, looking down at his own hands, his fingers black "
     "with grease.",
     'Sal says: "Where\'s your bathroom?"\n'
     'Mina says, off-frame: "Second door. Towel\'s on the hook."', ROOM, "sweater"),
    ("s21-wash",
     "Medium shot at the bathroom sink: Sal stands at the basin with the tap running, working "
     "the grease off his hands, then bending to splash water over his face. Steam on the "
     "mirror.",
     None, BATH, "sweater"),
    ("s22-robe",
     "Medium shot down the hallway: Mina walks past the open bedroom door carrying a dark "
     "navy robe over one arm, the warm lamplight from the bedroom on her. She is still in her "
     "sweater and jeans; she is going to change.",
     None, HALL, "sweater"),
    ("s23-out",
     "Medium shot in the living room: Sal comes back from the hallway into the room, drying "
     "his hands on a small towel. The couch at frame left is empty.",
     None, ROOM, "sweater"),
    ("s24-sofa",
     "Medium wide in the living room: Mina is sitting at the left end of the couch in a dark "
     "navy plush robe over a short black satin slip, bare feet, hair down; exactly two cups of "
     "hot chocolate on the low table in front of her, steam rising, no third cup. Sal stands at frame right, "
     "the towel over his shoulder.",
     'Mina says, light: "I made you a hot chocolate. Sit."', ROOM, "robe"),
    ("s25-cup",
     "Two-shot on the couch: Sal sits down on the couch beside her, a clear hand's width "
     "between them, and takes one of the cups. Both at the same distance from the camera, "
     "both visible to the knees, the couch in frame.",
     'Sal says: "You didn\'t have to."\n'
     'Mina says, small smile: "It\'s two minutes."', ROOM, "robe"),
    ("s26-lean",
     "Two-shot on the couch: Mina leans her shoulder into his arm; Sal drinks, both hands "
     "round the cup. Neither speaks. The radiator ticks.",
     None, ROOM, "robe"),
    ("s27-ask",
     "Close shot on Mina on the couch, her head against his shoulder, looking up at him.",
     'Mina says: "You\'re not going to ask me anything else?"', ROOM, "robe"),
    ("s28-early",
     "The frame holds one person only: Sal. He is sitting on the couch with the cup in both "
     "hands, looking at the window rather than at her. Mina is not in this shot.",
     'Sal says: "I\'ve got a four-thirty. Airport run. Regular client."', ROOM, "robe"),
    ("s29-sleep",
     "Two-shot on the couch, she still against his arm.",
     'Mina says: "Then you should sleep."\n'
     'Sal says: "Yeah."', ROOM, "robe"),
    ("s30-still",
     "Wide static shot of the room: the two of them on the couch at frame left, the table in "
     "the centre with the second cup, the ticking radiator at frame right. Neither of them "
     "moves.",
     None, ROOM, "robe"),
    ("s31-stands",
     "Medium shot: Sal sets his cup down on the table, stands up from the couch, and picks up "
     "his tool bag from beside the table.",
     None, ROOM, "robe"),
    ("s32-hug",
     "Two-shot at the open door: Sal has his coat on and they embrace — his arms round her "
     "back, her face against his shoulder, her robe over her shoulders. It lasts; neither "
     "pulls away first.",
     'Sal says, into her hair: "I\'ll fix the window next."\n'
     'Mina says: "Don\'t fix the window."', DOOR, "robe"),
    ("s33-close",
     "Medium shot from inside the flat: Sal has gone; Mina closes the steel door with one "
     "hand and stays there, her palm flat on it, her back to the room.",
     None, DOOR, "robe"),
    ("s34-call",
     "Close shot on the low table: her phone lights up with an incoming call, a name on the "
     "bright screen, beside the second cup. Mina's hand comes into frame, hovers over the "
     "phone and does not pick it up. The screen keeps ringing.",
     None, ROOM, "robe"),
]


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    for name, action, dialogue, loc, wardrobe in BEATS:
        who = MINA_ROBE if wardrobe == "robe" else MINA
        parts = [action, SAL, who, loc, ROOM_OR(loc), SPACE, STYLE, ONLY]
        if dialogue:
            parts.insert(4, dialogue)
        else:
            parts.insert(1, SILENT)
        text = "\n\n".join(parts) + "\n"
        with open(os.path.join(OUT, name + ".txt"), "w") as f:
            f.write(text)
        print("wrote", name)


def ROOM_OR(loc: str) -> str:
    if loc is DOOR:
        return ("This is the flat's entrance, seen from inside: the open steel door, the mat, "
                "the hooks, the dim corridor beyond. No third person in the corridor.")
    if loc is RAD:
        return ("The shot is at the radiator under the window: the iron, the brass valve, the "
                "boards in front of it. Nothing beyond that is in frame.")
    if loc is BATH:
        return ("This is the flat's small bathroom: one sink, one mirror, one towel, one bulb. "
                "Nobody else is in the room.")
    if loc is HALL:
        return ("This is the hallway between the rooms: the bedroom door open at frame left, "
                "the front door at the far end. Nobody else is in the hallway.")
    return ("The room is the one from the reference: couch frame-left, table centre, radiator "
            "under the window at frame right, one lamp. Nothing else in it.")


if __name__ == "__main__":
    main()
