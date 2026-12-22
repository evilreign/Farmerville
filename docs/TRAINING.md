# Training grounds: the strength and speed minigames

Both are in the farm world, on the far side of the training shop from the market
(`src/shared/Config/TrainingLayout.luau`). Walk up to a sign-up spot, press E, choose how hard
and play. A round takes 15 to 40 seconds.

## Stump pull (strength)

A yard with three stump pits. You are roped to an old stump. Hold Space, the mouse, A on a
gamepad or the PULL button to haul, and let go to ease off. Keep the marker in the green band to
work the stump loose. Haul too hard and the rope frays, then snaps. Three times a root cracks and
a ring closes: press just as it lands for a heave. After the third, the stump comes out.

## Rooster race (speed)

An oval dirt track. You run two laps against a rooster on the inside. A and D (arrows, D-pad,
buttons) change lane. Space (W, up, A on a gamepad, JUMP) clears hurdles and mud. Hay bales have
to be dodged. Golden corn is a burst of speed, and so is a last-moment jump over a hurdle. The
obstacles are only on the racer's own screen, so everyone can race at once.

## Tiers and XP

Each game has five tiers that open at levels 1, 4, 7, 12 and 18, with 1, 1.5, 2.2, 4 and 8 times the
XP. A flawless tier 1 round is 18 XP and an average one about 12, before rebirth and shop
multipliers. Losing gives a little; standing still gives next to nothing. All the numbers are in
`src/shared/Training/Config.luau`. `LevelService` owns levels, limits and multipliers
(docs/LEVELS.md).

## How a round is checked

`StumpPull.luau` and `RoosterRace.luau` in `src/shared/Training` are the rules, in fixed steps of
1/30 s from a seed the server picks. The client only sends which step each button was pressed on.
The server plays the same round again from that, works out the score itself, and refuses results
that arrive sooner or later than the round could take. This stops made-up scores. It can't tell a
person from a program that presses the buttons well.

While a round is on, the Player attribute `InMinigame` is true. The level-up animation waits for
it, and chases and flying are off.

## Files

| what | where |
|---|---|
| grounds, stumps, arches, prompts | `src/server/World/Training.luau` |
| rounds and XP | `src/server/Services/TrainingService.luau` |
| sign-up, round, result | `src/client/Training/Controller.luau` |
| what you see while playing | `StumpGame.luau`, `RaceGame.luau`, `TrainingUI.luau` beside it |
| player clips | `assets/animation/training_r15.py` writes `src/shared/Clips/Training.luau` |
| models | `assets/blender/training.py` writes `assets/World1/W1Pack_Training.glb` |

The clips are standard KeyframeSequences like the chase ones: edit and publish them the same way
(docs/CHASE.md). Until they are published, a live game plays without them. Until the model pack is
imported, plain shapes of the same size stand in.

## Adding a cinematic

`src/client/Training/Cutscenes.luau` is called before the countdown ("intro") and after the round
("outro") for each game. Both are empty. Set `Cutscenes.handlers.strength.intro` (or `speed`,
`outro`) to a function that moves the camera and yields until it is done. A long one also needs a
higher `Config.LATE_SLACK`.
