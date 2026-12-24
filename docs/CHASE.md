# Wild animal chase

Walk up to a wild horse or cow and a cinematic takes over:

1. **Standoff** (about 5.7 s). A western standoff: a lonely whistle and wind,
   a wide low two-shot, then extreme close-ups of your eyes and the animal's
   as both squint (the screen closes to a strip across the eyes), a low shot
   over your rope hand with a WANTED poster comparing your Speed and Strength
   with its own, and then the draw: the animal bolts and you launch after it.
2. **Chase.** Key prompts pop up one after another (W A S D; harder chases add
   Q E and then F R). If you press the right key before the ring runs out, you
   surge closer. A wrong key or a late press makes you stumble and fall back.
   Land enough hits and you reach the finale. Miss too often and it gets away.
3. **Finale.** You dive or leap and grab on. Press **Space 20 times** before the
   timing bar runs out while the animal bucks and drags you.
4. **SUCCESS! You have wrangled a Wild Horse!** with the animal's size, or **It got away...**, each with its own camera move and effects.
   On a catch you step back, swing a lasso over your head and throw it round
   the animal's neck (YOINK!).
5. **Lead it home.** In World 1 the animal walks along behind you on the
   lasso. It is only yours once you walk it back through the Zone 1 barrier
   to the hub: then it goes into your bag and the naming screen opens. You can
   only bring back one animal at a time. Teleporting, dying or leaving the zone
   any other way lets it go, and it turns wild again where it stands.
   Outside World 1 (a runaway farm animal, admin spawns) there is no barrier,
   so a catch is claimed straight away.

Gamepad players get the matching buttons. On touch screens the prompt and the
Space button are big buttons you tap.

## Stats

| Who | Where | Fields |
|---|---|---|
| Every animal species (all horses share one set, all cows another) | `Animals.SPECIES[species].stats` in `src/shared/Animals.luau` (read with `Animals.stats`) | `speed`, `strength`; cinematic knobs (name, tagline, dust colour, buck, weave) in `src/shared/Chase/AnimalStats.luau` |
| Every wild animal | Model attribute `Size`, rolled when it appears (docs/ANIMALS.md, "Size and needs") | shown on the SUCCESS screen |
| The player | Player attributes `Speed` and `Strength`, set by `LevelService` to the player's levels (`docs/LEVELS.md`) | start at 1 and 1; a rebirth raises the level limit. Admins get the animal's own stats in every chase (an even match) |

`src/shared/Chase/Difficulty.luau` turns them into one chase:

- **Your Speed against the animal's speed** sets how long each key window lasts
  (0.9 s at an even match, 0.22 s to 1.6 s), how many hits you need (3 to 20),
  how many misses you may make (0 to 4), which keys can come up and how soon
  the next prompt comes.
- **Your Strength against the animal's strength** sets the time allowed for the
  20 presses (4 s at an even match, from 1.3 s to 8 s).

Above your stats it is meant to be almost impossible: at 0.9 of the animal's
stat it's hard (0.66 s windows, 8 hits, 1 miss, 20 presses in 3.1 s), at 0.8
nearly impossible (0.46 s, 12 hits, 1 miss, 2.3 s), and by 0.6 hopeless
(0.22 s, 20 hits, no misses, 1.3 s).

Only the ratios matter, so there is no maximum on any stat. An animal with
more than 2 times your Speed or Strength (`Config.OUTMATCHED_RATIO` = 0.5)
can't be chased at all: walking up to it shows "far too fast for you" instead.

The admin menu's "no battles" switch sets the Player attribute `BattlesOff`;
while it is on, no chase starts for that admin.

## Trying it in Studio

1. Import the animals first, if you haven't yet (docs/ANIMALS.md).
2. Press **Play**. The wild animals live in the World 1 meadow ([WORLD1.md](WORLD1.md),
   `Workspace.WildAnimals`). The Output window says how many.
3. To get one right in front of you, open the Command Bar while playing (it
   runs on the client) and run:

   ```lua
   require(game.Players.LocalPlayer.PlayerScripts.Client.Chase.Controller).devSpawn()
   -- or a particular one, and size: .devSpawn("Cow_Highland", 2.5)
   ```

   To try other difficulties, change your stats (Studio only; admins always get an even match):

   ```lua
   require(game.Players.LocalPlayer.PlayerScripts.Client.Chase.Controller).devStats(20, 5)
   ```

4. Walk up to it. The chase starts within about 4.5 studs of the animal's body.

The chase animations are made for **R15** avatars. With R6 the chase still runs,
but without the player animations. (Game Settings > Avatar > R15 if needed.)

## Files

| File | What |
|---|---|
| `src/shared/Chase/Config.luau` | All the timing and tuning: trigger distance, intro cues, gaps, keys, 20 presses, cooldowns |
| `src/shared/Chase/AnimalStats.luau` | Animal stats and per-creature cinematic knobs |
| `src/shared/Chase/Difficulty.luau` | Stats to chase numbers; server-side catch check |
| `src/shared/Chase/Path.luau` | Flee path planner (server) and smooth sampler (both) |
| `src/server/Services/ChaseService.luau` | Wild animals, player stats, the chase requests, the animal's run for other players |
| `src/client/Chase/Controller.luau` | The timeline. Moves the player and animal and drives everything else |
| `src/client/Chase/Cinematic.luau` | Camera shots, blends, shake, FOV and slow-motion beats |
| `src/client/Chase/Effects/` | Western film look: sepia grades, film grain and scratches, letterbox and the eye-strip close-up, heat shimmer, lens flares, blowing dust, tumbleweed, dust explosions |
| `src/client/Chase/QteUI/` | WANTED poster, brass key prompts, the Space presses on a leather strap with a burning fuse, the wooden result sign |
| `src/client/Chase/Squint.luau` | The squint in the eye close-ups (face controls, or lids on a classic face) |
| `src/shared/Chase/SoundIds.luau` | Uploaded ids of the whistle, the draw sting and the wind (files in `assets/audio`) |
| `src/client/Chase/AnimationLibrary.luau` | Loads the player clips as AnimationTracks |
| `src/shared/Chase/AnimationData.luau` | The 15 player clips as key poses (generated) |
| `src/shared/Chase/ClipBuilder.luau` | Builds a KeyframeSequence from that data |
| `assets/animation/chase_r15.py` | Generates `AnimationData.luau` and `AnimationInfo.luau`, and renders previews in `assets/previews/chase_*.png` |

The style is a western action movie: a sun-bleached sepia grade, film grain,
widescreen bars, blowing dust and tumbleweeds, the spaghetti-western eye
close-ups in the standoff, bullet time on the dive, dust explosions and lens
flares on the big moments.

### Sounds

The whistle, the draw sting and the wind are original, made by
`assets/audio/make_standoff_audio.py` (files in `assets/audio`). Upload the
three `.ogg` files in Studio and paste their ids into
`src/shared/Chase/SoundIds.luau`. Until then the chase plays silently.

Each chase picks one of three shot sets for the camera, so two chases don't
look the same. It also picks the dive or the leap for the grab, one of two
victory animations, and one of two sprint styles.

## Animations

The player's clips are standard Roblox animations: KeyframeSequences played
through the character's Animator. There are 15: Notice, Launch, Sprint,
Sprint_B, Boost, Dash, Stumble, Dive, Leap, Hold, Tug, Victory, Victory_B, Lasso and Fail.
They carry markers (`FootL`, `FootR`, `Grab`, `Impact`, `Cheer`) that trigger
the dust puffs, the impact frame and so on.

The animals play their own clips through their Animator (made in the animals
thread, see docs/ANIMALS.md): **Startle** when you spot them (the horse rears,
the cow tosses its head), **Flee** for the chase, **Struggle** while you hang
on, and **Exhausted** after a catch. The chase picks them through
`AnimalAnimator.setOverride`.

### Editing the animations

- **In Studio:** in Edit mode, run
  `require(game.ReplicatedStorage.Shared.Chase.EditorSetup).setup()` in the
  Command Bar. It adds an R15 dummy called `ChaseRig` and puts the clips where
  the Animation Editor finds them. Select ChaseRig, open the Animation Editor,
  then **... > Load** and pick a clip. Edit it and save. Then run
  `...EditorSetup).useEdits()` so Play uses your version. It copies your
  edits to `ReplicatedStorage > ChaseAnimationEdits`, which Rojo doesn't
  touch, so they stay when you save the place. Delete a clip from that folder
  to go back to the generated one.
- **In code:** each clip is a short list of key poses in
  `assets/animation/chase_r15.py`. Change it, run
  `python3 assets/animation/chase_r15.py --preview`, and check the contact sheet.

### Publishing (needed before a live game)

In Studio the clips play straight from KeyframeSequences built at runtime,
with nothing to upload. A live game can only play uploaded animations:

1. Run `EditorSetup.setup()` (above). Open `ServerStorage > RBX_ANIMSAVES > ChaseRig`.
2. Right-click each `Chase_` clip and choose **Save to Roblox**. Then copy its id.
3. Paste each id into `src/shared/Chase/AnimationIds.luau`.

Do it again for any clip you change. Until a clip has an id, a live game plays
the chase without that animation and warns once in the Output window.

## Multiplayer

The server plans the flee path once, around everything in the way and away from
the village edge and market stalls, and sends it to the chasing player. The server runs the animal along that path for everyone else.
They see it bolt with the player sprinting behind, because the player's own
client moves the character. One animal can only be chased by one player at a
time.

The client reports its hits, misses and presses. The server checks that they
add up to a catch for that chase's difficulty and that it took a believable
amount of time. `ChaseService.Caught` fires `(player, variantName, profile)` on every catch.

## The lasso

`src/server/Services/LeadService.luau` holds the led animal. Everyone sees the
rope (a Beam from the player's right hand to the animal's neck bone), and the
server walks the animal after the player with `Animals.moveTo`, so it plays its
normal Walk and Run clips. The rope doesn't pull anything.

The claim happens on `World1Service.LeftZone(player, zone, how)`: `"barrier"`
claims, anything else releases. `World1Service` and `TravelService` are looked
up by name. Without them, or when the Player attribute `World1Zone` isn't 1 or
more, a catch is claimed at once. The claim fires the `AnimalClaimed` remote,
and the client opens the naming screen after any cinematic.

While on the rope the animal has the attributes `Caught = true` and
`LedBy = userId`, and the player has `LeadingAnimal` (its name).

In the cinematic, `src/client/Chase/Lasso.luau` draws the local rope and loop,
timed by the `Chase_Lasso` clip's markers `LassoSwing`, `LassoThrow` and
`LassoTight`.

## Not done yet

- No sounds. No audio assets in the project could be checked, and they need
  ids from the Creator Store.
- The led animal walks in a straight line after you; it doesn't path around fences.
