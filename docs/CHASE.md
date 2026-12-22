# Wild animal chase

Walk up to a wild horse or cow and a cinematic takes over:

1. **Intro** (about 2.7 s). The camera swoops in as you spot the animal. A title
   card shows its name and how your Speed and Strength compare with its own.
   The animal bolts in a burst of dust and you launch after it.
2. **Chase.** Key prompts pop up one after another (W A S D; harder chases add
   Q E and then F R). If you press the right key before the ring runs out, you
   surge closer. A wrong key or a late press makes you stumble and fall back.
   Land enough hits and you reach the finale. Miss too often and it gets away.
3. **Finale.** You dive or leap and grab on. Press **Space 20 times** before the
   timing bar runs out while the animal bucks and drags you.
4. **SUCCESS! You have wrangled a Wild Horse!** with the animal's size, or **It got away...**, each with its own camera move and effects.
5. **Naming.** After a catch the player names the animal, and it is in their bag
   under Animals.

Gamepad players get the matching buttons. On touch screens the prompt and the
Space button are big buttons you tap.

## Stats

| Who | Where | Fields |
|---|---|---|
| Every animal species (all horses share one set, all cows another) | `Animals.SPECIES[species].stats` in `src/shared/Animals.luau` (read with `Animals.stats`) | `speed`, `strength`; cinematic knobs (name, tagline, dust colour, buck, weave) in `src/shared/Chase/AnimalStats.luau` |
| Every wild animal | Model attribute `Size`, rolled when it appears (docs/ANIMALS.md, "Size and needs") | shown on the SUCCESS screen |
| The player | Player attributes `Speed` and `Strength`, set by `ChaseService` to `Config.PLAYER_DEFAULTS` (10 and 10) | nothing raises them yet |

`src/shared/Chase/Difficulty.luau` turns them into one chase:

- **Your Speed against the animal's speed** sets how long each key window lasts
  (1.05 s at an even match), how many hits you need (3 to 9), how many misses
  you may make (1 to 4) and which keys can come up.
- **Your Strength against the animal's strength** sets the time allowed for the
  20 presses (4 s at an even match, from 2.2 s to 8 s).

With the default stats, a horse (speed 14, strength 9) is a hard chase with
0.81 s windows and 6 hits, but the grab is easy (4.3 s for 20 presses). A cow
(speed 7, strength 15) is an easy chase with 1.37 s windows and 4 hits, but a
tough grab (3.1 s for 20 presses).

## Trying it in Studio

1. Import the animals first, if you haven't yet (docs/ANIMALS.md).
2. Press **Play**. The server spawns two wild animals in each meadow between
   the market and the farms (`Workspace.WildAnimals`). The Output window says
   how many.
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

4. Walk up to it. The chase starts within about 9 studs of the animal's body.

The chase animations are made for **R15** avatars. With R6 the chase still runs,
but without the player animations. (Game Settings > Avatar > R15 if needed.)

## Files

| File | What |
|---|---|
| `src/shared/Chase/Config.luau` | All the timing and tuning: trigger distance, intro cues, gaps, keys, 20 presses, cooldowns |
| `src/shared/Chase/AnimalStats.luau` | Animal stats and per-creature cinematic knobs |
| `src/shared/Chase/Difficulty.luau` | Stats to chase numbers; server-side catch check |
| `src/shared/Chase/Path.luau` | Flee path planner (server) and smooth sampler (both) |
| `src/server/Services/ChaseService.luau` | Wild animal spawns, player stats, the chase requests, the animal's run for other players |
| `src/client/Chase/Controller.luau` | The timeline. Moves the player and animal and drives everything else |
| `src/client/Chase/Cinematic.luau` | Camera shots, blends, shake, FOV and slow-motion beats |
| `src/client/Chase/Effects/` | Comic layer (ink outlines, afterimages, sound-effect words, comic panels, impact frames), letterbox, speed lines, vignette, flashes, colour grades, blur, depth of field, dust, shockwaves, sparks, trails, finale aura, success burst |
| `src/client/Chase/QteUI/` | VS title screen, key prompts, chase meter, the Space bar, result splash (comic style) |
| `src/client/Chase/AnimationLibrary.luau` | Loads the player clips as AnimationTracks |
| `src/shared/Chase/AnimationData.luau` | The 14 player clips as key poses (generated) |
| `src/shared/Chase/ClipBuilder.luau` | Builds a KeyframeSequence from that data |
| `assets/animation/chase_r15.py` | Generates `AnimationData.luau` and `AnimationInfo.luau`, and renders previews in `assets/previews/chase_*.png` |

The style is action movie / comic book / anime: ink outlines on the player
and the animal, freeze frames with comic panels and captions on the bolt,
bullet time on the dive, impact frames, afterimages, sound-effect words in
the world (WHOOSH!, ZOOM!, GOTCHA!, NEIGH!/MOO!), manga speed lines, and a
fighting-game "VS" title screen. A Perfect key hit plays an anime dash.

Each chase picks one of three shot sets for the camera, so two chases don't
look the same. It also picks the dive or the leap for the grab, one of two
victory animations, and one of two sprint styles.

## Animations

The player's clips are standard Roblox animations: KeyframeSequences played
through the character's Animator. There are 14: Notice, Launch, Sprint,
Sprint_B, Boost, Dash, Stumble, Dive, Leap, Hold, Tug, Victory, Victory_B and Fail.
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
amount of time. A caught animal stays for a few seconds and then leaves its
meadow, and a new one turns up there about 45 seconds later.
`ChaseService.Caught` fires `(player, variantName, profile)` for whatever
should happen on a catch later (taming, adding it to the farm). Right now a
catch only shows a "You caught..." message.

## Not done yet

- No sounds. No audio assets in the project could be checked, and they need
  ids from the Creator Store.
- Catching doesn't give you anything yet.
