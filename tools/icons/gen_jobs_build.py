"""Source of the image-generation jobs: writes gen_jobs.json (sheet id, grid, cells, subjects, extra).
Edit HERE, run  python.exe -I gen_jobs_build.py , then imagegen.py sheets.  Every subject is an original design for
this game's world, described in plain terms (subject, materials, light); never name or imitate existing works."""
import json, os

J = []


def sheet(sid, accent, *cells):
    assert len(cells) == 9, sid
    J.append(dict(id=sid, grid=3, extra="Accent colour of the magical effects in this sheet: %s. " % accent,
                  cells=[c[0] for c in cells], subjects=[c[1] for c in cells]))


def crest(emblem, col):
    return "a round medallion of dark forged iron with a raised rim, embossed with %s, a faint %s glow in the recesses" % (emblem, col)


sheet("emberblade_a", "ember orange fire",
      ("skill/eb_slash", "a heavy steel greatsword cutting diagonally, leaving one thin crescent trail of orange embers"),
      ("skill/eb_cleave", "a greatsword driven point-down into cracked stone, a wave of flame bursting forward along the crack"),
      ("skill/eb_whirl", "a greatsword spinning in a full circle, drawn as a ring of blurred steel and swirling ash"),
      ("skill/eb_roar", "a visored steel helmet seen from the front, shouting, rings of orange shock-wave bursting outward"),
      ("skill/eb_leap", "an armoured plate boot slamming down on stone, slabs shattering and dust flying up"),
      ("skill/eb_ironhide", "a greatsword held upright in front of a dome-shaped translucent amber barrier"),
      ("skill/eb_rupture", "a greatsword whose whole blade burns with roaring ember fire, caught mid downward swing"),
      ("skill/eb_wrath", "a clenched plate-gauntlet fist engulfed in a pillar of fire and rising embers"),
      ("keypassive/kp_eb_edge", "the tip of a sword blade glowing white-hot like metal fresh from a forge, heat shimmer"))
sheet("emberblade_b", "ember orange fire",
      ("passive/eb_p1", "two crossed two-handed swords of polished steel"),
      ("passive/eb_p2", "a thick layered steel breastplate with heavy rivets, front view"),
      ("passive/eb_p3", "a single drop of blood glowing like a hot ember, tiny sparks around it"),
      ("passive/eb_p4", "a battered war banner on a spear, tattered dark cloth lit by orange firelight"),
      ("keypassive/kp_eb_stand", "a dented steel tower shield planted in the ground, cracked but standing firm"),
      ("spec/eb_heavy", "one very broad, massive two-handed sword resting point-down, thick blade"),
      ("spec/eb_swift", "a slender light sword drawn as three fast overlapping slashes of bright steel"),
      ("spec/eb_guard", "a sword held level across a round steel shield in a guarding stance"),
      ("crestgen/emberblade", crest("an upright greatsword over a flame", "ember-orange")))
sheet("astromancer_a", "star blue, with orange fire, pale blue frost and violet-white lightning where named",
      ("skill/as_spark", "a small crackling spark of blue-white lightning shaped like a four-pointed star"),
      ("skill/as_fireball", "a blazing fireball with a molten core and a trailing tail of flame"),
      ("skill/as_frostlance", "a long sharp lance of clear blue ice with frost mist streaming off it, flying point-first"),
      ("skill/as_chain", "a forked chain of violet-white lightning jumping between three small floating iron orbs"),
      ("skill/as_blink", "a robed figure dissolving into streaks of blue starlight while stepping through a vertical slit of light"),
      ("skill/as_frostnova", "a ring of jagged ice spikes bursting outward from an empty centre, seen at an angle from above"),
      ("skill/as_meteor", "one burning rock meteor plunging diagonally with a long fire trail"),
      ("skill/as_cataclysm", "many small burning meteors raining out of a torn glowing rift in a dark sky"),
      ("keypassive/kp_as_overload", "a cracked crystal orb overflowing with wild blue lightning"))
sheet("astromancer_b", "star blue",
      ("passive/as_p1", "a crystal shattering into sharp fragments from one precise strike"),
      ("passive/as_p2", "a hooded robe wrapped by three thin orbiting ribbons, one of fire, one of ice, one of lightning"),
      ("passive/as_p3", "a deep blue glass vial brimming with glowing liquid starlight"),
      ("passive/as_p4", "the head of a wooden staff sending a pin-point beam of light into a small ring target"),
      ("keypassive/kp_as_mastery", "a flame and an ice crystal intertwined in a spiral, half orange and half pale blue"),
      ("spec/as_fire", "a small burning star, a sphere of fire with a flaring corona"),
      ("spec/as_frost", "a small frozen star, a sphere of ice with long frost spikes"),
      ("spec/as_storm", "a small storm star, a dark sphere wrapped in arcs of lightning"),
      ("crestgen/astromancer", crest("a staff crowned by a four-pointed star", "star-blue")))
sheet("hunter_b", "dark teal",
      ("passive/hu_p1", "a steel crossbow bolt embedded exactly in the centre of a worn round wooden target"),
      ("passive/hu_p2", "a pair of soft dark leather boots with small teal feathers tied at the ankle, mid stride"),
      ("passive/hu_p3", "a dagger edge being honed on a whetstone, sparks flying"),
      ("passive/hu_p4", "a leather waterskin and a coil of rope tied with a teal ribbon"),
      ("keypassive/kp_hu_skirmish", "a dark hooded cloak whirling aside as a blade passes harmlessly through its trailing edge"),
      ("spec/hu_combo", "three steel daggers fanned out like a hand of cards"),
      ("spec/hu_ambush", "a deep dark hood with only two glinting teal eyes visible in its shadow"),
      ("spec/hu_venom", "a coiled viper with open jaws dripping bright green venom"),
      ("crestgen/hunter", crest("a hand crossbow crossed with a dagger", "teal")))
sheet("soulbinder_a", "pale green with violet",
      ("skill/sb_bolt", "a bolt of pale green-violet soul energy shaped like a wailing wisp, flying forward"),
      ("skill/sb_raise", "a skeletal hand and forearm rising out of grave soil, fingers spread, pale green glow"),
      ("skill/sb_spear", "a sharp spear made of one long splintered bone, flying point-first"),
      ("skill/sb_blight", "a bubbling pool of dark violet rot with withering black vapour rising"),
      ("skill/sb_explode", "a ghostly wisp bursting apart in a violet-green explosion with bone shards"),
      ("skill/sb_veil", "a translucent hooded ghost figure of pale mist, its body fading into trailing smoke"),
      ("skill/sb_curse", "a withered grey hand marked with a glowing violet curse sigil of thorny lines"),
      ("skill/sb_colossus", "the torso and skull of a towering giant skeleton built of fused bones, hollow eyes glowing green, seen from below"),
      ("keypassive/kp_sb_chorus", "five small pale green soul wisps circling together in a ring"))
sheet("soulbinder_b", "pale green with violet",
      ("passive/sb_p1", "a skeleton hand gripping the hilt of a rusted sword"),
      ("passive/sb_p2", "a ribcage wrapped protectively in pale violet mist with a faint light inside"),
      ("passive/sb_p3", "a cracked skull with violet smoke pouring from its eye sockets"),
      ("passive/sb_p4", "a small iron lantern holding a captured green soul flame"),
      ("keypassive/kp_sb_alone", "one lone pale violet soul flame standing in darkness, casting a long thin shadow"),
      ("spec/sb_legion", "three skeleton warrior skulls in rusted helmets side by side, the front one larger"),
      ("spec/sb_offering", "a ritual bone dagger lying across a shallow stone bowl of violet flame"),
      ("spec/sb_blood", "a heart wrapped in thin thorny bone ribs, glowing deep red"),
      ("crestgen/soulbinder", crest("a scythe blade curving round a skull", "pale green")))
sheet("wildsoul_a", "moss green spirit light",
      ("skill/ws_strike", "a heavy wooden totem war-club carved with a beast face, bound with leather and bone, mid swing"),
      ("skill/ws_maul", "a huge spectral bear paw with long claws swiping, moss-green spirit glow"),
      ("skill/ws_rend", "a snarling spectral wolf head with bared fangs, lunging, green spirit glow"),
      ("skill/ws_bark", "a forearm and fist covered in thick gnarled tree-bark armour with small green shoots"),
      ("skill/ws_pounce", "a spirit wolf in full leap, body stretched out, trailing green mist"),
      ("skill/ws_quake", "a deep jagged crack splitting rocky ground, stones thrown upward"),
      ("skill/ws_storm", "a dark storm cloud with three lightning bolts striking down"),
      ("skill/ws_primal", "a massive roaring bear head, ancient and scarred, crowned with antler-like branches, glowing green eyes"),
      ("keypassive/kp_ws_feral", "three deep claw slashes glowing green across a slab of dark wood"))
sheet("wildsoul_b", "moss green spirit light",
      ("passive/ws_p1", "a necklace of beast fangs and claws on a leather cord"),
      ("passive/ws_p2", "a thick brown fur pelt draped over a shoulder guard of bone"),
      ("passive/ws_p3", "an oak leaf struck by a tiny lightning bolt, its edges smouldering"),
      ("passive/ws_p4", "a small green sapling sprouting from grey ash, glowing softly"),
      ("keypassive/kp_ws_elder", "an ancient gnarled tree stump with a carved face and glowing green marks in the bark"),
      ("spec/ws_bear", "a calm bear head in profile made of green spirit light"),
      ("spec/ws_wolf", "a howling wolf head in profile made of green spirit light"),
      ("spec/ws_raven", "a raven with spread wings, dark feathers edged with green spirit light"),
      ("crestgen/wildsoul", crest("a bear paw print over a carved totem club", "moss-green")))
sheet("forgebody_a", "forge-ember orange",
      ("skill/fb_jab", "a cloth-wrapped fist punching forward with two motion echoes behind it"),
      ("skill/fb_palm", "an open palm thrust forward releasing a rippling shock-wave of force and dust"),
      ("skill/fb_spin", "a spinning kick drawn as a leg sweeping a full circle of fire"),
      ("skill/fb_guard", "a muscular torso whose skin has turned to dark forged iron, arms crossed in guard"),
      ("skill/fb_dash", "a bare foot stepping on glowing embers, leaving a streak of burning footprints"),
      ("skill/fb_break", "a steel-plated gauntlet fist striking upward through shattering clouds"),
      ("skill/fb_wave", "a rolling crescent-shaped wave of orange flame energy flying forward"),
      ("skill/fb_asura", "the silhouette of a meditating figure with a blazing furnace sun burning in its chest"),
      ("keypassive/kp_fb_flow", "two fists circling each other in a continuous loop of ember trails"))
sheet("forgebody_b", "forge-ember orange",
      ("passive/fb_p1", "a pair of scuffed, dented iron knuckle-dusters"),
      ("passive/fb_p2", "a bare shoulder and upper arm with bronze-coloured hardened skin"),
      ("passive/fb_p3", "the mouth of a small blacksmith's furnace glowing with white-orange coals"),
      ("passive/fb_p4", "a swirling breath of glowing vapour spiralling upward from an open hand"),
      ("keypassive/kp_fb_vajra", "a seated meditating monk figure made of gleaming gold-bronze metal"),
      ("spec/fb_fire", "a forearm with glowing molten veins running under the skin to a burning fist"),
      ("spec/fb_iron", "a heavy blacksmith's anvil of dark worn iron"),
      ("spec/fb_wind", "a spinning whirlwind of dust and loose cloth wrappings"),
      ("crestgen/forgebody", crest("a clenched fist in front of a furnace sun", "forge-orange")))
sheet("lampknight_a", "warm gold light",
      ("skill/lk_strike", "a knightly one-handed longsword with a golden crossguard, a small flare of warm light on its edge"),
      ("skill/lk_bash", "a steel heater shield slamming forward, a burst of sparks at its boss"),
      ("skill/lk_smite", "a column of golden-white light striking down from above onto cracked ground"),
      ("skill/lk_aegis", "a steel shield with a small lit lantern set in its centre, surrounded by a dome of warm golden light"),
      ("skill/lk_charge", "a shield seen from the side charging forward with long horizontal speed streaks"),
      ("skill/lk_aura", "an iron lantern with a steady flame, a ring of golden light spreading on the ground around it"),
      ("skill/lk_lance", "a spear of solid golden light flying diagonally, bright tip"),
      ("skill/lk_dawn", "a radiant rising sun disc behind an upright sword planted in the ground"),
      ("keypassive/kp_lk_retort", "a polished shield reflecting a beam of golden light back at an angle"))
sheet("lampknight_b", "warm gold light",
      ("passive/lk_p1", "the riveted boss of a round steel shield, close view, battle-worn"),
      ("passive/lk_p2", "two armoured gauntlet hands cupped around a small candle flame"),
      ("passive/lk_p3", "a sword blade catching golden holy flame along one edge"),
      ("passive/lk_p4", "a wax-sealed rolled oath scroll tied with a golden cord"),
      ("keypassive/kp_lk_weight", "a brass balance scale, one pan holding a small flame, the other a heavy iron weight"),
      ("spec/lk_ward", "a large tower shield with spread golden wings behind it"),
      ("spec/lk_judge", "a heavy iron war hammer wreathed in golden fire"),
      ("spec/lk_guide", "a tall lantern on a carrying pole held high, casting warm rays"),
      ("crestgen/lampknight", crest("a lantern above a sword and shield", "warm golden")))
sheet("pactbinder_a", "dark ember red with violet",
      ("skill/pb_hexbolt", "a bolt of dark red-violet cursed flame with a ringed core, flying forward"),
      ("skill/pb_bind", "a horned fiend skull of black basalt with glowing lava cracks, rising from a summoning circle of embers"),
      ("skill/pb_lash", "a whip made of glowing red-hot chain links cracking in an S curve"),
      ("skill/pb_chains", "two heavy dark iron chains crossing in an X, links glowing violet"),
      ("skill/pb_ward", "a blood-red wax seal talisman on a parchment strip inside a thin crimson barrier shell"),
      ("skill/pb_step", "a jagged vertical tear in space edged with violet fire, darkness inside"),
      ("skill/pb_rain", "streaks of dark red abyssal fire raining down onto a burning circle on the ground"),
      ("skill/pb_gate", "a massive stone gate standing open, lava light and red smoke pouring out between its doors"),
      ("keypassive/kp_pb_blood", "a hand pressing a bleeding palm onto the page of an open book, red glow"))
sheet("pactbinder_b", "dark ember red with violet",
      ("passive/pb_p1", "an open leather-bound grimoire with abstract glowing red marks on its pages, no readable letters"),
      ("passive/pb_p2", "a charred amulet shaped like a small horned mask on a chain"),
      ("passive/pb_p3", "a flame that is half bright red and half deep violet-black, burning in an iron dish"),
      ("passive/pb_p4", "an iron collar with red-hot spikes and a broken chain"),
      ("keypassive/kp_pb_full", "five small glowing red sigil stones arranged in a ring, all lit"),
      ("spec/pb_brute", "the head and shoulders of a hulking lava brute, basalt skin with molten cracks, heavy jaw"),
      ("spec/pb_imps", "three small grinning horned imps clustered together, ember-red skin"),
      ("spec/pb_wraith", "a hooded spectre of cold blue mist bound in iron shackles"),
      ("crestgen/pactbinder", crest("an open grimoire under a horned sigil", "ember-red")))
sheet("status_a", "the colour natural to each effect",
      ("status/stun", "a dented steel helmet with three small sparks orbiting above it"),
      ("status/freeze", "a clenched hand frozen solid inside a block of clear blue ice"),
      ("status/root", "a leather boot held fast by thorny roots growing out of the ground"),
      ("status/fear", "one pale terrified eye wide open, surrounded by darkness and violet tendrils"),
      ("status/burn", "a single fierce orange flame, tall and flickering"),
      ("status/poison", "a drop of bright green venom with sickly green fumes"),
      ("status/bleed", "three red claw cuts with drops of blood"),
      ("status/rot", "a decaying skull half crumbled into violet dust"),
      ("status/chill", "one large intricate snowflake of pale blue ice"))
sheet("status_b", "the colour natural to each effect",
      ("status/slow", "an iron shackle with a heavy ball and chain"),
      ("status/vulnerable", "a cracked, split steel breastplate with a glowing pink-violet fracture"),
      ("status/weaken", "a broken sword with a snapped blade, dull grey"),
      ("status/stealth", "a hooded cloak fading into transparent mist, half invisible, pale blue-grey"),
      ("buff/immune", "a standing figure's silhouette inside a perfect sphere of white spectral light"),
      ("buff/deathless", "a heart of glowing ember wearing a small golden crown"),
      ("buff/unstoppable", "a flexed armoured arm bursting an iron shackle apart"),
      ("buff/freecast", "a swirl of blue-violet arcane energy spiralling into a bright centre"),
      ("buff/lifesteal", "a red heart with a stream of blood flowing into it"))
sheet("stat_a", "the colour natural to each subject",
      ("stat/dmg", "two crossed steel longswords with leather-wrapped hilts"),
      ("stat/core", "one raised sword blade flashing with a bright glint of power"),
      ("stat/basic", "a clenched leather-wrapped fist, front view"),
      ("stat/dot", "a heap of glowing orange embers slowly burning"),
      ("stat/overpower", "a massive iron warhammer head smashing down with a shock-wave ring"),
      ("stat/minion", "a skeletal hand raised in command with three small soul wisps above it"),
      ("stat/frost", "a jagged shard of pale blue ice with frost breath"),
      ("stat/lightning", "one bright forked lightning bolt, blue-white"),
      ("stat/shadow", "a dark crescent moon dripping violet-black shadow"))
sheet("stat_b", "the colour natural to each subject",
      ("stat/attackspeed", "three fast parallel sword slashes, streaks of steel light"),
      ("stat/movespeed", "a leather boot with small ember-orange wings at the ankle"),
      ("stat/dodge", "a cloaked figure leaning sharply aside as an arrow passes by"),
      ("stat/dr", "a sturdy round shield of wood and iron, front view"),
      ("stat/armor", "a steel cuirass with shoulder straps, front view"),
      ("stat/barrier", "a translucent hexagonal shell of blue-white energy around a small glowing core"),
      ("stat/resall", "a shield divided into quarters glowing faintly red, blue, yellow and green"),
      ("stat/resfire", "an iron shield with flames licking harmlessly round its edge"),
      ("stat/thorns", "a round shield covered in long sharp iron spikes"))
sheet("stat_c", "the colour natural to each subject",
      ("stat/critchance", "an arrow striking the exact centre of a round target, splinters flying"),
      ("stat/critdmg", "a sword point piercing through a cracked stone orb, shards bursting out the far side"),
      ("stat/life", "a glowing red heart of ember-lit glass"),
      ("stat/lifeonkill", "a red heart with a single bright drop falling from it"),
      ("stat/healing", "an open hand cupping a warm golden-green healing light"),
      ("stat/cdr", "an antique brass hourglass with glowing sand"),
      ("stat/resource", "a spiral of flowing blue-white energy forming a ring"),
      ("stat/maxresource", "a round-bottomed glass flask filled with glowing blue liquid"),
      ("stat/generic", "an upward-pointing arrowhead of pale golden light"))
sheet("affix_a", "the colour natural to each subject",
      ("affix/molten", "a lump of lava rock dripping orange magma"),
      ("affix/frozen", "a cluster of sharp ice crystals with a cold blue glow, about to burst"),
      ("affix/shocking", "a dark iron orb crackling with lightning arcs in all directions"),
      ("affix/plagued", "a puddle of bubbling yellow-green corrosive slime with fumes"),
      ("affix/shadow", "a slowly drifting orb of violet-black shadow with a trailing tail"),
      ("affix/waller", "a short wall of rough stone blocks rising out of the ground"),
      ("affix/vortex", "a swirling blue-grey vortex pulling dust and stones inward"),
      ("affix/chilling", "a curling breath of freezing mist full of tiny ice crystals"),
      ("affix/shielded", "a horned monster skull inside a golden dome-shaped energy shield"))
sheet("affix_b", "the colour natural to each subject",
      ("affix/armored", "a horned monster skull wearing thick riveted grey iron plates"),
      ("affix/vampiric", "a pair of long fangs dripping dark red blood"),
      ("affix/hasted", "a clawed monster foot sprinting with pale green speed streaks"),
      ("affix/summoner", "skeletal hands rising from the ground toward a green glowing sigil"),
      ("affix/teleporter", "a monster's clawed hand reaching out of a small violet portal"),
      ("affix/enraged", "a snarling horned beast face with burning red eyes and steaming breath"),
      ("affix/splitting", "a creature's skull splitting down the middle into two halves with a pink-violet glow"),
      ("shrine/damage", "a small weathered stone shrine idol holding a red-orange flame in its hands"),
      ("shrine/guard", "a small weathered stone shrine idol holding an iron shield, steel-blue glow"))
sheet("misc_a", "the colour natural to each subject",
      ("shrine/haste", "a small weathered stone shrine idol with wings of wind, pale green glow"),
      ("shrine/fortune", "a small weathered stone shrine idol holding a bowl of gold coins, golden glow"),
      ("shrine/flow", "a small weathered stone shrine idol pouring an endless stream of blue water from a jar"),
      ("shrine/wrath", "a small weathered stone shrine idol struck by a violet-white lightning bolt"),
      ("hud/evade", "a hooded figure rolling low to one side, leaving a blurred trail"),
      ("stat/burning", "a sword whose edge leaves a trail of small flames"),
      ("stat/luck", "a four-leafed sprig of gold lying on a few gold coins, golden glint"),
      ("stat/xp", "an open old book with a small bright flame of light rising from its pages, no readable letters"),
      ("hud/townportal", "a free-standing ring of ember-orange fire, a doorway of flame with a warm village light inside"))

# Single paintings use independent cache keys so the existing sheets stay intact.
J.extend([
    {
        "id": "soulbinder_command",
        "grid": 1,
        "cells": [
            "skill/sb_golem_cmd"
        ],
        "subjects": [
            "a spectral hand suspending a command sigil over a hulking golem"
        ],
        "prompt": "Use case: stylized-concept. A single original Ashen Abyss Soulbinder game icon. Square source painting on perfectly solid pure black RGB 0,0,0 for later extraction. Centered, isolated subject fills 80 percent, generous unbroken black margin all around including the glow. AAA dark gothic fantasy, painterly realistic 3D render, sculptural chiaroscuro, crisp boldly massed shapes readable at 48px. Warm upper-left key, icy blue rim from behind right, near-black shadows, aged ivory bone, pitted dark iron. Saturation reserved for magic. No scene, floor, text, letters, numbers, UI, border, frame, watermark or surrounding circle. Active skill Command Golem. One compact triangular composition. In the upper half a large ghostly skeletal hand in three-quarter view, palm downward, entering diagonally from upper left, wrist dissolves into wisps; fingers curved in an imperious puppeteer gesture. A brilliant pale mint-green downward chevron sigil floats directly below its palm, short soul-light filaments binding a hulking golem below. Lower half a massive hunched brute bust, craggy asymmetric rock and bone shoulders, tiny deep-set glowing green eyes, head bowed beneath the sign. Thin violet shadow wisps at silhouette. The light of the hand rakes across the rock. Clear separation of hand and servant even at thumbnail size."
    },
    {
        "id": "soulbinder_heart",
        "grid": 1,
        "cells": [
            "keypassive/kp_sb_golemheart"
        ],
        "subjects": [
            "a bloodstone golem heart bound in iron and bone, split by green soul-fire"
        ],
        "prompt": "Use case: stylized-concept. A single original Ashen Abyss Soulbinder game icon. Square source painting on perfectly solid pure black RGB 0,0,0 for later extraction. Centered, isolated subject fills 80 percent, generous unbroken black margin all around including the glow. AAA dark gothic fantasy, painterly realistic 3D render, sculptural chiaroscuro, crisp boldly massed shapes readable at 48px. Warm upper-left key, icy blue rim from behind right, near-black shadows, aged ivory bone, pitted dark iron. Saturation reserved for magic. No scene, floor, text, letters, numbers, UI, border, frame, watermark or surrounding circle. Keystone passive Golem Heart. One big chunky heart-shaped mineral with two uneven rounded lobes, a cleft at the top and tapered point, forged from dark garnet bloodstone with glowing deep carmine fractures inside. Captive in a partial ribcage of three curving yellowed bone claws, riveted to battered black iron braces with tiny tarnished brass rivets hugging its sides. A single brilliant pale soul-green fissure burns through its center and releases a small curl of green ghost flame from the cleft. Front three-quarter view slightly tilted. Precious and ominous. Emphasize simple iconic heart silhouette, wet translucent fractured ruby planes, porous bone and scratched iron. No anatomical gore, no chains, no wings."
    }
])

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_jobs.json")
json.dump(J, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote %s: %d sheets, %d cells" % (out, len(J), sum(len(j["cells"]) for j in J)))
