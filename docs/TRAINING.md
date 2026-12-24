# Training grounds: the strength and speed minigames

Both are in the farm world, on the far side of the training shop from the market
(`src/shared/Config/TrainingLayout.luau`). Walk up to a sign-up spot, press E, choose how hard
and play. A round takes 15 to 40 seconds.

## Mechanical bull (strength)

A yard with three mechanical bulls. One hand holds the saddle, the other your cowboy hat. A ride is
five steps of four bucks. An arrow shows which way the next buck throws you: press that way (WASD,
arrows, D-pad, buttons on touch) as the ring closes on it. Miss, and you slide further down the side
of the bull; ride a buck well and you pull yourself back up. Slide all the way and you are bucked off.
Each step pays its Strength as you finish it, and holding on to the end pays a bit more.

Every upgrade is a new bull: Rusty, Saloon, Iron, Outlaw, Diablo and Titan looks. The bulls are built
on each player's own screen, so you see the look you own. When somebody else rides, your screen plays
the same ride from the seed and start time on the station part.

## Rooster race (speed)

An oval dirt track. You run two laps against a rooster on the inside. A and D (arrows, D-pad,
buttons) change lane. Space (W, up, A on a gamepad, JUMP) clears hurdles and mud. Hay bales have
to be dodged. Golden corn is a burst of speed, and so is a last-moment jump over a hurdle. The
obstacles are only on the racer's own screen, so everyone can race at once.

## Upgrades and XP

Each game has six tiers, bought with coins (`src/shared/Config/Upgrades.luau`, lines `bull` and
`race`). A tier's value is the XP of a flawless round, before rebirth and shop multipliers. An average
bull ride earns about three quarters of it, auto play about 60%, and standing still next to nothing.
`LevelService` owns levels, limits and multipliers (docs/LEVELS.md).

## How a round is checked

`BullRide.luau` and `RoosterRace.luau` in `src/shared/Training` are the rules, in fixed steps of
1/30 s from a seed the server picks. The client only sends which step each button was pressed on.
The server plays the same round along from that, pays for each part as it is earned, and refuses
steps that arrive sooner or later than they could have been played. This stops made-up scores. It can't tell a
person from a program that presses the buttons well.

While a round is on, the Player attribute `InMinigame` is true. The level-up animation waits for
it, and chases and flying are off.

## Files

| what | where |
|---|---|
| grounds, arches, control boxes, prompts | `src/server/World/Training.luau` |
| rounds and XP | `src/server/Services/TrainingService.luau` |
| sign-up, round, result | `src/client/Training/Controller.luau` |
| what you see while playing | `BullGame.luau`, `RaceGame.luau`, `TrainingUI.luau` beside it |
| the bulls: joints, steam, change of look | `BullRig.luau`, `BullLook.luau` beside it, `src/shared/Training/BullModels.luau` |
| bull and rider clips | `assets/animation/bull_rig.py` writes `src/shared/Clips/Bull.luau` |
| race clips | `assets/animation/training_r15.py` writes `src/shared/Clips/Training.luau` |
| models | `assets/blender/training.py` writes `assets/World1/W1Pack_Training.glb`, `bull.py` beside it writes `W1Pack_Bull.glb` |

The clips are standard KeyframeSequences like the chase ones: edit and publish them the same way
(docs/CHASE.md). Until they are published, a live game plays without them. Until the model pack is
imported, plain shapes of the same size stand in.

## Adding a cinematic

`src/client/Training/Cutscenes.luau` is called before the countdown ("intro") and after the round
("outro") for each game. Both are empty. Set `Cutscenes.handlers.strength.intro` (or `speed`,
`outro`) to a function that moves the camera and yields until it is done. A long one also needs a
higher `Config.LATE_SLACK`.
