# Wild animal chase

Walk up to a wild horse or cow and a cinematic takes over:

1. **Walk-off** (about 2 s). Seen from high above: you walk away from the
   animal to the standoff distance (at least 5 studs), turn round and square
   up, while a tumbleweed rolls along behind you. The camera cranes down into
   the standoff. Framed for any screen; a giant animal fills the frame and you
   look small beside it.
2. **Standoff** (about 7 s). A western standoff: a lonely whistle and wind,
   a wide low two-shot, then close-ups of the animal's face and then yours as both
   slowly squint (the screen closes to a strip across the face; each shot
   frames the whole face, measured per species by
   `assets/animation/chase_faces.py` into `Shared/Chase/FaceFrames.luau`, seen
   three-quarters on so an animal's side-set eyes show), with a sign in the
   black bar above them that says how lucky the find is: its rarity and the
   odds of meeting one like it, such as a Big Zebra (`Shared/WildOdds.luau`), a low shot over
   your rope hand with a WANTED poster comparing your Speed and Strength with
   its own, and then the draw: the animal bolts and you launch after it.
3. **Sprint and throw.** You close in for a couple of seconds (no keys), then
   swing the lasso and throw it on the run. The noose cinches round its neck.
4. **Tug-of-war.** It pulls against the rope and drags you along. A gauge
   along the bottom shows the knot: haul it to your end and it's caught, let
   it reach the red end (or run out the clock) and it slips free.
   - **Mash Space** to haul the rope in, hand over hand. The rope gets shorter
     on screen with every haul.
   - When it **lunges to one side** a big arrow shows the side. Press **A**
     (left) or **D** (right) in time to brace. Miss it and it rips out a
     length of rope and yanks you forward. Brace in time and the pocket
     watch winds back 0.75 s (up to 3 s in one tug), shown as a green "+0.75s".
5. **SUCCESS! You have wrangled a Wild Horse!** with the animal's size, or **It got away...**, each with its own camera move and effects.
6. **Lead it home.** In World 1 the animal walks along behind you on the
   lasso. It is only yours once you walk it back through the Zone 1 barrier
   to the hub: then it goes into your bag and the naming screen opens. You stay
   in World 1 until you take the portal home, which brings you to your farm. You can
   only bring back one animal at a time. If you teleport, die or leave the
   game or the zone any other way, it goes home: into your barn, or into your bag when it
   doesn't fit there. You name it once you're back.
   To let it go yourself, hold the red **LET GO** button for a second
   (Backspace, or View on a gamepad). It wanders off, your ticket stays good, and you can
   chase another one at once. The same animal is wary of you for 15 seconds.
   Outside World 1 (a runaway farm animal, admin spawns) there is no barrier,
   so a catch is claimed straight away.

Gamepad players haul with A or R2 and brace with the D-pad or a flick of the
left stick. On touch screens you haul by tapping anywhere on the screen (a
"TAP!" sign pops with each haul), with any number of fingers; taps closer than
1/12.5 s apart count once, so two thumbs can't out-haul a keyboard. LEFT / RIGHT
buttons brace, and LEAVE still works.

**Leaving.** A red HOLD TO LEAVE button sits at the bottom of the screen, under
the tug gauge, from the standoff until the outcome. Hold it for 0.6 s (or hold
Backspace, or the gamepad's View button) to give up: the camera and controls
come straight back, the animal gets away as if it had escaped (it runs on,
the rope disappears for watchers, and it's wary of you for a while), and a
trip ticket still counts.

**After it gets away.** You wait 15 seconds before you can chase that animal again
(`Config.ESCAPE_COOLDOWN`, about 12 of them after the last scene), and 2.5 before any other. The
sign over the animal counts it down. The wait is yours only (`src/shared/Chase/Wary.luau`): anyone
else can chase the animal at once, also while it is still running. Rejoining doesn't clear it.

## Stats

| Who | Where | Fields |
|---|---|---|
| Every animal species (all horses share one set, all cows another) | `Animals.SPECIES[species].stats` in `src/shared/Animals.luau` (read with `Animals.stats`) | `speed`, `strength`; cinematic knobs (name, tagline, dust colour, buck, weave) in `src/shared/Chase/AnimalStats.luau` |
| Every wild animal | Model attribute `Size`, rolled when it appears (docs/ANIMALS.md, "Size and needs") | shown on the SUCCESS screen |
| The player | Player attributes `Speed` and `Strength`, set by `LevelService` to the player's levels (`docs/LEVELS.md`) | start at 1 and 1; a rebirth raises the level limit. Admins play with their own stats too, unless the admin menu's "match animal stats" switch (Player attribute `MatchAnimalStats`) is on: then they get an even match |

`src/shared/Chase/Difficulty.luau` turns them into one chase:

- **What counts above you is a number of levels, not a percentage** (Alex). `Difficulty.reach` says how many levels above
  yours an animal is nearly impossible to catch. Speed and Strength each have their own, from your level in that stat:

  | Your level | up to 25 | 50 | 100 | 150 | 200 | 300 | 450 | 600 | 850 |
  |---|---|---|---|---|---|---|---|---|---|
  | Reach | 5 | 10 | 15 | 20 | 23.3 | 30 | 40 | 50 | 66.7 |

  In between it goes in straight lines, and from 150 on it is one more for every 15 levels, without end.
  Inside the reach the difficulty climbs fast at first and slower towards the end (the part of it to the power 0.7), so Hard is hard and the very best can still win at the end of it.
- **Your Strength against the animal's strength** sets how hard it pulls. Each
  haul moves the knot the same amount, so a stronger animal needs faster
  mashing: 4.5 hauls a second at an even match, 6.5 when it is a quarter of your reach above
  you, 8 at half, 9.5 at three quarters and 11 at all of it. Who braces every lunge and uses all the time gets by with about 2.5 less.
  Hauls faster than 14 a second don't count.
- **Your Speed against the animal's speed** sets its lunges: how often they
  come (every 2.1 s at an even match, 1.1 s at your whole reach), how long you have to
  brace (0.85 s, 0.45 s at half your reach, 0.32 s at all of it), how much rope a missed brace costs, and the
  time limit (10 s, 5.5 s at your whole reach, from 4 s to 14 s).
- **A stat well above the animal's helps the other one** if that is close, by up to 19% (`compensate`), fading out to
  nothing at your whole reach.
- **Below you nothing depends on the reach**: there it is still how many times the animal's level you have.
- Most people press a key 5 to 7 times a second and the fastest 10 to 12; telling left from right takes most 0.35 to 0.45 s and the fastest
  about 0.25. Simulated wins, for an animal the same part of
  the reach above you in both stats, or in one with the other even:

  | Part of the reach | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 1 |
  |---|---|---|---|---|---|---|---|
  | Average player, both | 98% | 67% | 13% | 0 | 0 | 0 | 0 |
  | Fast player, both | 100% | 100% | 100% | 85% | 53% | 8% | 0 |
  | Average player, one | 99% | 97% | 88% | 53% | 25% | 5% | 0 |
  | Fast player, one | 100% | 100% | 100% | 100% | 97% | 89% | 30% |

  The very fastest win most at the whole reach too. The sign says "Hard to catch" from about 0.25 of the reach in both stats or 0.35 in one, and "Nearly impossible"
  from 0.6 in both or 0.85 in one.
- **Phones**: at most 10.5 taps a second count, on average, so uneven taps aren't lost (`TOUCH_RATE` in QteUI). They get 0.08 s more to brace,
  because a thumb has to travel. Check: `lune run tests/chase_edge/check.luau`.

With a player at the first level limit, 50: zones 1 and 2 and the Emu and Cow are easy to fair, and the Horse (12 faster),
the Ostrich, the Buffalo and zone 4 can't be chased at all.

**The strength rule** (Alex): the weakest animal of a zone is stronger than the strongest one of the
zone before, compared by species. Size adds nothing to it. `tests/zone_strength` checks every zone in `Animals.ZONES`.

| Zone | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| World 1 | 1 to 7 | 10 to 38 | 40 to 80 | 83 to 112 | 115 to 150 | 152 to 175 | 178 to 210 | 213 to 235 | 239 to 270 |
| World 2 | 295 to 332 | 340 to 385 | 395 to 440 | 450 to 495 | 508 to 560 | 574 to 630 | 645 to 705 | 720 to 780 | 800 to 885 |

World 2 is balanced for players who come in with 300 in both (Alex), what digging out the mine takes. How that fits the level limits
is in [LEVELS.md](LEVELS.md). Its zones 4 to 9 aren't in the game yet. Speed has no such rule, and it overlaps between zones 4 and 5, 6 and 7, and 8 and 9.

There is no maximum on any stat. An animal more than 1.1 times your reach above you in Speed or Strength
(`Config.OUTMATCHED`) can't be chased at all, because nobody could win: walking up to it shows "far too fast for you" instead.

Before a chase, a wooden sign over the nearest wild animal within 45 studs shows its
Speed and Strength beside yours, and how hard it would be to catch, worked out with the
same `Difficulty.compute`. Clicking or tapping a wild animal shows the sign for that one
for 8 seconds, from up to 400 studs away (`src/client/Chase/Scout.luau`).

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

   To try other difficulties, change your stats (Studio only):

   ```lua
   require(game.Players.LocalPlayer.PlayerScripts.Client.Chase.Controller).devStats(20, 5)
   ```

4. Walk up to it. The chase starts within about 2.5 studs of the animal's body, on any side of it (`ChaseReach`), or closer
   for an animal you outclass: from 1.25x its stats (your weaker one) it shrinks gradually to
   1 stud at 4x (`Difficulty.triggerDistance`). On a ticket for a
   later zone, animals of the zones before it show a prompt (E) instead, so brushing past one
   doesn't cost the trip (`TripZone`, `scan` in the Controller).

The chase animations are made for **R15** avatars. With R6 the chase still runs,
but without the player animations. (Game Settings > Avatar > R15 if needed.)

## Files

| File | What |
|---|---|
| `src/shared/Chase/Config.luau` | All the timing and tuning: trigger distance, intro cues, the sprint, rope lengths, cooldowns |
| `src/shared/Chase/AnimalStats.luau` | Animal stats and per-creature cinematic knobs |
| `src/shared/Chase/Difficulty.luau` | Stats to tug numbers; the knot (`tugX`) and the server-side catch check |
| `src/shared/Chase/Path.luau` | Flee path planner (server) and smooth sampler (both) |
| `src/server/Services/ChaseService.luau` | Wild animals, player stats, the chase requests, the animal's run for other players |
| `src/client/Chase/Controller.luau` | The timeline. Moves the player and animal and drives everything else |
| `src/client/Chase/Cinematic.luau` | Camera shots, blends, shake, FOV and slow-motion beats |
| `src/client/Chase/InTheWay.luau` | Which fences really cover what the camera shows |
| `src/client/Chase/Effects/` | Western film look: sepia grades, film grain and scratches, letterbox and the eye-strip close-up, heat shimmer, lens flares, blowing dust, tumbleweed, dust explosions |
| `src/client/Chase/Scout.luau` | The sign over a wild animal with its Speed and Strength beside yours |
| `src/client/Chase/QteUI/` | WANTED poster, the tug gauge (braided rope, brass knot, pocket watch), the brace prompts, the wooden result sign |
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
`assets/audio/make_standoff_audio.py` (files in `assets/audio`). They are
uploaded, and their ids are in `src/shared/Chase/SoundIds.luau`. If you change
one, set its id there to 0 and run `tools/upload_clips_and_sounds.ps1` (see Publishing). A sound with
id 0 is skipped.

As the animal bolts a western tune starts: bluegrass (`ChaseMusic`) in one chase,
spaghetti western (`ChaseMusic2`) in the next. It plays through the sprint and the
tug, and fades when the animal gets away or you leave. A catch cuts it off for a short jingle
(`CatchJingle`). The Music setting turns the tune up and down, the Sounds setting the jingle.
All three are cut from takes made with ElevenLabs Music by `assets/audio/make_chase_music.py`.

Each chase picks one of three shot sets for the camera, so two chases don't
look the same. It also picks one of two sprint styles. The tug cuts between
a side-on two-shot, a low shot down the rope over your shoulder, and one from
beside the animal looking back at you; every lunge cuts to a new angle.

Props between the camera and you or the animal are hidden on your screen while
they are in the way. Fences follow a stricter rule (`Chase/InTheWay.luau`): a
panel goes only when it really covers you or the animal, never in the shot from
above, and it changes on a camera cut where it can.
`lune run tests/chase_fences/check.luau` plays the opening in fenced pens.

## Animations

The player's clips are standard Roblox animations: KeyframeSequences played
through the character's Animator. The chase plays Standoff, Launch, Sprint,
Sprint_B, Lasso (the throw), Brace (the looped lean back on the rope, heels
dug in), Heave (one haul, marker `Haul`), Slip (yanked forward by a lunge,
marker `Slip`), Victory and Fail. Notice, Boost, Dash, Stumble, Dive, Leap,
Hold, Tug and Victory_B are still generated but unused.
`assets/animation/chase_r15.py --flipcheck` checks every clip for joints that
Roblox would turn the long way round (arms swinging over the back).
They carry markers (`FootL`, `FootR`, `Grab`, `Impact`, `Cheer`) that trigger
the dust puffs, the impact frame and so on.

The animals play their own clips through their Animator (made in the animals
thread, see docs/ANIMALS.md): **Startle** when you spot them (the horse rears,
the cow tosses its head), **Squint** in the standoff close-up (its own
eyelids; held on the last frame), **Flee** for the chase and for a lunge on
the rope, **Struggle** while it fights the rope, and **Exhausted** after a
catch. The chase picks them through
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

In Studio the clips play straight from KeyframeSequences built at runtime, with nothing to
upload, so everything looks fine there. A live game can only play uploaded animations. Until then
the chase, the lasso, the rider and the mechanical bull (docs/TRAINING.md) don't move in the Roblox
app. `tools/upload_clips_and_sounds.ps1` uploads them all, and the sounds that have no id yet:

1. Have an Open Cloud API key and your user id ready, as for the animals
   (docs/ANIMALS.md, "Publishing", steps 1 and 2). The same key works.
2. Open PowerShell in the repo folder and run, with your id:

   ```
   powershell -ExecutionPolicy Bypass -File tools\upload_clips_and_sounds.ps1 -UserId 12345678
   ```

   Paste the key when it asks. Try one first with `-Only Bull_Idle`, then run it without `-Only`.
   `-DryRun` only lists what it would upload.
3. Let Rojo sync, then **File > Publish to Roblox**. Commit `AnimationIds.luau`, `SoundIds.luau` and
   `tools/clip_and_sound_ids.json`.

Run it again after any clip changes; it uploads only what is new or different. It reads the clip data
in the repo, so an edit made in the Animation Editor has to be brought into `assets/animation` first.

## Multiplayer

The server plans the flee path once, around everything in the way and away from
the village edge and market stalls, and sends it to the chasing player. The server runs the animal along that path for everyone else.
They see it bolt with the player sprinting behind, because the player's own
client moves the character. One animal can only be chased by one player at a
time.

The client reports the tug's counts: hauls, missed and braced lunges and how
long it took. The knot only ever moves by those sums
(`Difficulty.tugX`), so the server replays it, checks the lunge count fits the
time and the hauls fit the counted rate, and that the whole chase took a
believable amount of time. `ChaseService.Caught` fires `(player, variantName, profile)` on every catch.

## The lasso

`src/server/Services/LeadService.luau` holds the led animal. Everyone sees the
rope (a Beam from the player's right hand to the animal's neck bone), and the
server walks the animal after the player with `Animals.moveTo`, so it plays its
normal Walk and Run clips. The rope doesn't pull anything.

The claim happens on `World1Service.LeftZone(player, zone, how)`: `"barrier"`
claims. Anything else calls `LeadService.bringHome`: the same claim, and
`FarmAnimalService` puts the animal on the barn's ground floor if there is room. Only letting go
of it, or data that isn't loaded, makes it wild again. `World1Service` and `TravelService` are looked
up by name. Without them, or when the Player attribute `World1Zone` isn't 1 or
more, a catch is claimed at once. The claim fires the `AnimalClaimed` remote,
and the client opens the naming screen after any cinematic. Nobody is
teleported after that: the portal to Farmerville is the way home.

While on the rope the animal has the attributes `Caught = true` and
`LedBy = userId`, and the player has `LeadingAnimal` (its name).

`client/UI/LetGo.luau` is the button, and `LeadService.letGo` answers it. However an animal gets
loose, `World1Service.brokeLoose` moves it to the zone it is in now, so it roams there.

In the cinematic, `src/client/Chase/Lasso.luau` draws the local rope and loop,
timed by the `Chase_Lasso` clip's markers `LassoSwing`, `LassoThrow` and
`LassoTight`. The noose goes round the neck with a radius that grows with the
animal's `Size` (giants get a giant noose, built from rope pieces past 1.6x
the mesh). It uses the species' measured neck (`Animals.SPECIES.<S>.neck`)
when there is one, and an estimate from the neck bones otherwise.

## Not done yet

- No sounds. No audio assets in the project could be checked, and they need
  ids from the Creator Store.
- The led animal walks in a straight line after you; it doesn't path around fences.
