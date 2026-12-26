"""What the skills for life outside fights do, in plain words (D-211 S3, docs/specs/ability-text.md).

Such a skill has no rule of its own: the engine rolls for it and the story shows what comes of it. So its
words can't be written from data and are kept here, by skill id: the lead, then a bullet for each thing the
lead leaves out. `HELPS` names the rolls a skill helps with. Nothing here may promise what no rule does
(D-218). `skill_cards.py` adds the roll, the cost and what the skill does in a fight.
"""

from __future__ import annotations

from pantheon.ui.cli import new_cards

SAYS: dict[str, tuple[str, ...]] = {
    # Flame
    "kindle": (
        "Heat something until it gives way.",
        "It can soften a hinge, burn through a rope or melt ice.",
    ),
    "searing_mark": ("Put a glowing mark on a person or a foe.", "You always know where the marked one is."),
    "warm_hearth": ("Make a fire that is good to rest by.",),
    "read_the_embers": (
        "Make a flash of fire from your hand.",
        "It lights up a dark place for a moment, or can be seen from miles away as a signal.",
    ),
    "y_candle": ("Make a small flame on your fingertip.", "It gives light and a little warmth."),
    "y_dry_out": ("Dry wet things in a minute.", "It works on clothes, firewood or a whole wet camp."),
    "y_cook_through": ("Cook a meal or boil water with your bare hands.",),
    "y_smoke_signal": ("Send up a tall column of coloured smoke.", "People can see it from miles away."),
    "y_fire_rune": ("Draw a rune that makes a weapon hot.", "Your numbers in a fight stay the same."),
    "ember_keep": (
        "Carry a burning coal in your hand all day without being hurt.",
        "With it you can light any fire again.",
    ),
    "smoulder": ("Keep a fire burning low all night.", "It needs no more wood."),
    "what_the_ashes_saw": (
        "Look into the ashes of a fire that has gone out.",
        "You see what happened around it in its last hour.",
    ),
    # Frost
    "ice_bridge": ("Make a bridge of ice over water or a gap.",),
    "y_chill_drink": ("Cool food or a drink.", "Cooled food keeps for a week."),
    "y_frost_lock": (
        "Freeze something shut, such as a lock, a hinge or a mouth.",
        "It stays shut until the ice melts.",
    ),
    "y_frozen_breath": (
        "Find living things that are hiding.",
        "Your breath turns white wherever the air is warmed by a body.",
    ),
    "y_frost_rune": ("Draw a rune that makes a weapon cold.", "Your numbers in a fight stay the same."),
    "rime_sign": ("Leave a mark of frost that only you can see.", "It lasts a day."),
    "snowstride": ("Walk on snow and ice without sinking in or slipping.",),
    "hold_the_hour": ("Keep one danger, such as the cold or a fever, from hurting you.",),
    # Water
    "x_greenwarden_call_rain": ("Make it rain where you are.", "The rain puts out open fires."),
    "y_make_water": ("Fill a bottle with water from the air.",),
    "y_clean_water": ("Make any water safe to drink.",),
    "y_wash": ("Wash dirt and poison off a person, a room or a wound.",),
    "dowse": ("Find the nearest fresh water.", "It can be above the ground or below it."),
    "fish_call": ("Bring fish to your line or net.",),
    "what_the_river_saw": ("Ask a river, a lake or other water what has passed by it.",),
    # Storm
    "feel_the_charge": ("Feel who near you is about to act.",),
    "call_the_spark": (
        "Make a small spark of lightning.",
        "It can light a fire, start a machine or wake someone who sleeps.",
    ),
    "x_wildblood_wild_shift": (
        "Change how your magic looks: fire, ice, lightning or another element.",
        "What it does in a fight stays the same.",
    ),
    "y_static_hair": (
        "Feel metal that moves near you.",
        "You also feel live wires and traps that work with lightning before you touch them.",
    ),
    "y_spark_lamp": ("Make a light that crackles and lasts all night.",),
    "y_jumpstart": ("Start a machine, wake a sleeper or get a stopped heart to beat again.",),
    "y_storm_rune": ("Draw a rune of lightning on armour.", "Your numbers in a fight stay the same."),
    "weather_eye": ("Know what the weather will be for the next day.",),
    "charged_grip": ("Make your hands stick to rock and rope when you climb.",),
    "turn_the_weather": ("Keep one kind of weather, such as a snowstorm, from hurting you.",),
    # Wind
    "read_the_air": ("Hear every voice and step in a building or a valley.",),
    "wind_path": ("Leap far, or fall slowly.", "It can take you over a gap or down from a height."),
    "x_wayfinder_pathsense": ("Know the fastest safe way to a place.", "You don't get lost."),
    "x_wayfinder_mark_the_trail": ("Leave signs that only your friends can read.",),
    "y_breeze": ("Make a light wind.", "It can cool a room, clear away smoke or fill a sail."),
    "y_whisper": ("Send a few words to someone you can see.", "Nobody else hears them."),
    "y_scent_on_the_wind": ("Smell things from far away, such as smoke, blood or rain.",),
    "t2_wayfinder_far_sight": (
        "See a place that is far away, for a minute.",
        "It can be as far as a day's walk from you.",
    ),
    "gust": ("Send a puff of wind at something.", "It can put out a candle or scatter papers."),
    "scentscatter": ("Blow your scent away.", "Dogs and beasts that follow your scent lose you."),
    "word_on_the_wind": ("Ask the wind what was said in this place today.",),
    # Stone
    "masons_touch": ("Shape stone with your hands as if it were clay.",),
    "feel_the_footfall": (
        "Feel every step on the ground near you.",
        "This tells you who is coming and where a hidden room is.",
    ),
    "y_stone_seat": ("Raise a bench, a table or a step out of the ground.",),
    "y_dig": ("Open a hole or a tunnel in earth.", "You dig as fast as you walk."),
    "y_stone_tell": ("Ask a stone what it has seen.",),
    "stone_flick": (
        "Shoot a small stone with a flick of your finger.",
        "It can break a window, ring a bell or knock down a key.",
    ),
    "firm_ground": ("Make mud, sand or a bog firm enough to walk on.",),
    "open_the_seam": ("Open a gap in a stone wall, as wide as a finger, and look through it.",),
    # Iron
    "read_the_steel": ("Find the weak spot in a weapon, armour or anything of metal.",),
    "bend_the_bar": ("Bend metal bars, open chains or force a metal gate.",),
    "x_marshal_resupply": ("Give a friend new arrows.",),
    "x_runesmith_rune_of_edge": (
        "Draw a rune that makes a weapon sharper.",
        "Your numbers in a fight stay the same.",
    ),
    "x_runesmith_rune_of_ward": (
        "Draw a rune that makes armour stronger.",
        "Your numbers in a fight stay the same.",
    ),
    "x_runesmith_masterwork": (
        "Turn one of your items into a fine piece of work that people admire.",
        "Your numbers in a fight stay the same.",
    ),
    "y_polish": ("Polish, sharpen and oil every blade you and your friends carry.",),
    "y_magnet_hand": ("Pull a small metal thing to your hand, such as a key, a coin or a knife.",),
    "y_compass_needle": ("Know where north is, and where the nearest large piece of metal is.",),
    "assayers_touch": ("Tell real metal from fake.", "It works on coins and rings, and shows a weak lock."),
    "lockfeel": ("Feel how a lock looks on the inside.",),
    "true_ring": ("Tap a metal thing and learn who carried it last.",),
    # Growth
    "overgrowth": ("Make vines grow fast and strong.", "They can pull down a wall or make a ladder."),
    "x_greenwarden_wild_shelter": (
        "Grow a shelter out of living plants.",
        "You can take a [[full_rest|full rest]] in it anywhere in the wild.",
    ),
    "y_quicken": (
        "Make a plant grow as much in a minute as it does in a season.",
        "It can give fruit or shade, or grow into a ladder.",
    ),
    "y_bloom_flowers": ("Make flowers open around you.", "They calm people and animals."),
    "y_bountiful_field": ("Make a field or a garden give twice as much this year.",),
    "y_moss_bed": ("Grow a soft bed of moss to rest on.",),
    "greenfind": ("Find plants you can eat and common herbs near you.",),
    "green_remedy": (
        "Make a simple medicine from wild plants.",
        "It makes a weak poison or a fever less bad.",
    ),
    "ask_the_oldest_tree": ("Ask an old tree who or what has passed by it.",),
    "set_a_table": ("Grow enough food that hunger can't hurt you.",),
    # Beast
    "keen_nose": ("Smell who and what is near you, even if it hides.",),
    "badgers_dig": ("Dig with your hands through earth or a rotten door.",),
    "x_skinchanger_beast_shape": ("Turn into an animal.", "As an animal you can't speak."),
    "x_wildkin_bonded_beast": ("Call an animal that is your friend.",),
    "x_wildkin_call_the_pack": ("Call two wild animals to you.", "They don't fight for you."),
    "x_wildkin_shared_senses": ("See and smell what your animal sees and smells.",),
    "y_animal_call": ("Call the animals of one kind that are near you.", "They come to you."),
    "y_cat_s_eyes": ("See in the dark.",),
    "wolfs_ear": ("Hear as well as a dog.", "You can hear whispers through a wall."),
    "beastcalm": ("Calm one animal that is afraid or angry.",),
    "errand_crow": ("Send a bird to look at a place ahead of you.",),
    "low_voices": ("Ask an animal what it has seen.",),
    # Light
    "lantern_eye": ("See what is really there.", "Nothing near you can hide or look like something else."),
    "x_inquisitor_interrogate": ("Ask a person one question that they must answer truly.",),
    "x_inquisitor_reconstruct": ("See what happened in this place during the last day.",),
    "x_oathknight_sermon": ("Speak for your god to a crowd.", "The people stop and listen to you."),
    "y_light": ("Make a steady light that follows you.",),
    "y_sunbeam": (
        "Gather light into one bright beam.",
        "It can start a fire, warm a room or be seen as a signal.",
    ),
    "y_find_the_path": ("Make a glowing line that shows you the way out.",),
    "y_light_rune": (
        "Draw a rune on a thing that makes it glow when you say so.",
        "Its light shows what is invisible near it.",
    ),
    "sun_clock": ("Always know what time it is.", "You also wake up when you want to."),
    "glimmer": ("Make a small thing glow softly for a day.",),
    "plain_speech": ("Make a person say plainly what they mean, for a minute.",),
    # Shadow
    "case_the_mark": ("Learn what a person or a foe carries and what it is afraid of.",),
    "pick_the_dark": ("Open a lock from the inside, through the dark in it.",),
    "x_cutpurse_borrowed_face": ("Look like someone you have seen, for one scene of the story.",),
    "y_dim": ("Put out every light near you.",),
    "y_shadow_puppet": ("Move a shadow on a wall.", "It can scare someone or make them look away."),
    "y_night_eyes": ("See in the dark as well as you see in the evening.",),
    "y_hide_item": ("Hide a small thing in your shadow.", "Nobody else can find it there."),
    "y_silent_rune": ("Draw a rune on boots or armour so that they make no sound.",),
    "shadecloak": ("Become hard to see in a shadow while you stand still.",),
    "shutter_shade": ("Make a window or a lantern dark, so that nobody outside sees its light.",),
    "borrow_a_face": ("Look like someone you have seen.",),
    "door_in_the_dark": ("Put your head into one shadow and look out of another one.",),
    # Life
    "count_the_pulse": ("Feel every living thing near you, and how badly each is hurt.",),
    "x_votary_prayer": ("Ask your god one question.", "Your god may answer it, or may not."),
    "freshen": ("Take away the tiredness of a bad night.", "One person feels as if they had slept well."),
    "small_mending": ("Close a small cut or heal a bruise in a minute.", "This gives no HP back."),
    "name_the_sickness": ("Learn what sickness or wound a person has, and what would cure it.",),
    "strong_stomach": ("Keep one sickness or poison from hurting you.",),
    # Death
    "grave_sense": ("Know where the dead lie near you, and who is going to die soon.",),
    "hasten_rot": ("Make armour, rope or wood rot until it falls apart.",),
    "y_preserve": ("Keep a dead body or food from rotting.",),
    "y_cold_hands": ("Cool a drink, or make a wound hurt less.",),
    "deaths_tale": ("Learn how and when a dead body died.",),
    "gravecalm": ("Calm a ghost or a dead body that walks.", "It stays quiet for one night."),
    "three_questions": ("Sit with a dead person and ask them a question.",),
    "still_watch": ("Look at a place ahead of you through the eyes of someone who died there.",),
    # Mind
    "quiet_word": ("Read a person's mind and get one true answer.",),
    "read_the_omens": ("See signs of what is about to happen.",),
    "x_arcanist_glamour": ("Make a person or a thing look like something else, for one scene of the story.",),
    "x_seer_glimpse_ahead": ("See a moment ahead how something you want to do will go.",),
    "x_seer_prophecy": (
        "Ask one question about tomorrow.",
        "The answer is true, but it can be hard to understand.",
    ),
    "x_seer_dream_walk": ("Go into the dream of someone who sleeps and speak with them.",),
    "x_seer_unveil": (
        "See through every disguise, illusion and lie near you.",
        "This lasts for one scene of the story.",
    ),
    "x_seer_weak_point": ("See where a foe is weak.",),
    "y_remember": ("Remember exactly something you once saw or heard.",),
    "y_finding_rune": ("Draw a rune on a thing.", "From then on you can always find it."),
    "clear_mind": ("Make your mind calm for slow work that needs care, such as aiming or opening a lock.",),
    "mindnote": ("Leave a short thought in a person's mind.", "They remember it later."),
    "surface_thoughts": ("Hear what a person is trying not to say.",),
    # Song
    "hear_the_lie": ("Know when someone near you lies.",),
    "resonance": (
        "Break things with one loud note.",
        "It can break glass, crack stone or open a sealed door.",
    ),
    "x_cantor_last_rite": ("Give a ghost its rest, or call it up to speak.",),
    "x_cantor_truce": ("Ask your foes to stop and let you talk.",),
    "x_cantor_rumour": ("Start a story that the whole town tells by the next morning.",),
    "y_hum": ("Hum a tune that calms animals and babies.",),
    "y_echo": ("Make your voice come from any place you can see.",),
    "bellcall": ("Sing a note that only your friends hear.", "They hear it from up to a mile away."),
    "worksong": ("Sing so that a group works faster, such as when they dig, row or build.",),
    "everyone_listen": (
        "Hold the attention of a crowd.",
        "Nobody in it looks at the thing you don't want them to see.",
    ),
    "catchy_tune": ("Start a tune that spreads through a place, and hear the gossip that people sing back.",),
    # Binding
    "evil_eye": ("See every curse, oath and debt that a person has.",),
    "cats_cradle": ("Tie two people to a promise.", "Whoever breaks the promise is cursed."),
    "x_arcanist_seal": ("Seal a door, a chest or a book.", "Only you can open it."),
    "x_hexer_bargain": ("Make a deal with a spirit or a person.", "Both of you must do what you promised."),
    "y_tie_off": ("Tie a knot that nobody else can untie.",),
    "y_promise_thread": ("Know if a person means to keep their word.",),
    "y_alarm_rune": ("Draw a rune on a door or a chest.", "You know it when someone opens it."),
    "t2_hexer_true_name": ("Learn the true name of a foe.",),
    "thread_seal": ("Seal a letter, a door or a box.", "Later you can tell if someone opened it."),
    "knotread": ("Learn who tied a knot or sealed a letter, and when.",),
    "fair_terms": (
        "Ask a person one question for a price.",
        "They must give you the answer, and you must pay the price.",
    ),
    # Space
    "measured_space": ("Know exactly how far away everything is.",),
    "reach_through": ("Reach through a wall or a door with your arm.",),
    "x_riftwalker_rift_sense": (
        "Feel every [[rift|rift]] within a day's walk.",
        "You know how dangerous each one is and what comes out of it.",
    ),
    "x_riftwalker_seal_the_seam": ("Close a small [[rift|rift]].",),
    "x_riftwalker_call_through": ("Pull a thing you know to you from any place you have been.",),
    "x_riftwalker_shortcut": (
        "Make a journey half as long.",
        "Something may follow you through the way you open.",
    ),
    "y_pocket": ("Keep a few small things in a hidden space that only you can reach.",),
    "y_measure": ("Know exactly how far, how heavy or how big something is.",),
    "y_sleight_of_space": ("Make two small things that you can see change places.",),
    "y_returning_rune": ("Draw a rune on a weapon so that it flies back to your hand after you throw it.",),
    "t2_arcanist_window": ("Look at any place where you have stood before, for a minute.",),
    "waymark": ("Mark a place.", "From then on you always know the way back to it."),
    "lightpack": ("Make your bag half as heavy.",),
    "familiar_door": ("Open a gap as wide as a finger and look through it at a place ahead of you.",),
    "deep_pocket": ("Hide a thing where nobody who searches you can find it.",),
    # Blood
    "red_mist": ("Smell blood, so that you know every hurt creature near you.",),
    "y_blood_oath": ("Seal a promise with blood.", "You know it when someone breaks it."),
    "bloodread": (
        "Taste a drop of blood and learn whose it is.",
        "You learn who their people and family are, and if they are healthy.",
    ),
    "blood_bar": ("Put a drop of your blood on a door.", "Nobody else can open it for one night."),
    "follow_the_drop": ("Taste a drop of blood and see where the one who lost it went.",),
    # Spirit
    "x_gravewalker_old_counsel": ("Ask one of your dead family for advice.",),
    "x_hexer_familiar": ("Send a small spirit to spy for you.",),
    "y_spirit_sight": ("See the ghosts and spirits near you.",),
    "y_call_a_spirit": ("Call a spirit that lives in this place and talk to it.",),
    "spiritward": ("Keep small spirits away from your camp for one night.",),
    "spirit_offering": ("Give a spirit of this place a small gift.", "It is friendly to you for a day."),
    "leave_the_chair": ("Leave your body as a spirit and look at a place ahead.", "Your body stays behind."),
    # No affinity
    "x_arcanist_marginalia": (
        "Read any writing or magic sign.",
        "When you see a spell, you know what it will do.",
    ),
    "x_cantor_silver_tongue": ("Find the right words to get a person to agree with you.",),
    "x_cutpurse_patter": ("Talk so that someone looks at you and not at something else.",),
    "x_elementalist_attune": ("Feel which elements are strong in a place and which are weak.",),
    "x_elementalist_elemental_shift": (
        "Change how your magic looks: fire, ice, lightning or another element.",
        "What it does in a fight stays the same.",
    ),
    "x_gearwright_tinker": ("Build a small machine from things you find around you.",),
    "x_hearthwright_field_kit": ("Make a potion, a salve or a tool from what you have.",),
    "x_hearthwright_reforge": ("Repair a broken item.",),
    "x_hearthwright_hot_meal": ("Cook a warm meal for you and your friends.",),
    "x_marshal_orders": ("Tell a friend what to do.",),
    "x_sellsword_watchful": ("Watch for danger near you.",),
    "x_spellblade_stored_spell": (
        "Make one of your spells glow in your weapon.",
        "What you do in a fight stays the same.",
    ),
    "x_wayfinder_spotter": ("Show your friends where to shoot.",),
    # With a fight rule: the words for outside a fight.
    "slip_the_knot": ("Undo any knot or rope that you can see. You don't roll for it.",),
    "x_cutpurse_back_way": ("Find another way out of a place.",),
    "x_hearthwright_quick_fix": ("Repair armour or a weapon.",),
    "x_riftwalker_doorway": ("Open a door in the air and step through it to a place you can see.",),
    "y_feather_fall": ("Fall from any height without being hurt.",),
    "y_mind_blank": (
        "For an hour, nobody can read your mind or tell that you are lying. You don't roll for it.",
    ),
    "y_soothe": ("End pain, a fever or a hangover.",),
    "y_suggestion": ("Put one small idea into a person's head.",),
    "y_vigour": ("Work, walk or dance for a whole day without getting tired.",),
    "y_warm_blood": ("Never feel cold for a day.", "Your fingers and toes don't go numb either."),
    "y_water_breathing": (
        "You and up to 3 others you touch can breathe under water for one scene of the story.",
    ),
    "y_water_walk": ("You and up to 3 others you touch can walk on water for one scene of the story.",),
    "y_work_song": ("Sing so that people work twice as fast, for one scene of the story.",),
}

# The rolls a skill helps with, where canon gives a bonus. The engine gives one to any roll that names the
# skill, by its rank.
HELPS: dict[str, str] = {
    "charged_grip": "climb",
    "clear_mind": "do something slow that needs care",
    "lockfeel": "pick a lock",
    "shadecloak": "hide or sneak",
    "x_cantor_silver_tongue": "get a person to agree with you",
    "x_gravewalker_old_counsel": "do what the advice was about",
    "y_bloom_flowers": "get a person or an animal to like you",
}

for _words in new_cards.ALL:  # MF15 (D-247).
    SAYS.update(_words.says)
    HELPS.update(_words.helps)
