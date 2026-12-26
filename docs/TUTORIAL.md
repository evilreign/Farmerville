# The tutorial for new players

A note at the right edge of the screen says what to do next, a marker floats over the place to go to, and a
gold arrow on the ground turns towards it. When a button on the left helps (Market, My Farm, Inventory), it
gets a pulsing gold rim. A step ends when the player has really done it.

| Step | What the player does |
|---|---|
| `race`, `bull` | One rooster race for Speed, one bull ride for Strength |
| `ticket` | Through the portal to World 1, and into Zone 1 with their first ticket |
| `catch` | Catches an animal and leads it out through the Meadow Gate |
| `place` | Puts it in the barn |
| `water` | Puts the water trough they start with in the barn, fills the bucket at the well, pours |
| `collect` | Waits for the first item (about 30 seconds) and collects it |
| `sell` | Sells it to Hank |
| `market` | Walks round the five stalls; each keeper gets one line about what they sell |
| `buy`, `feed` | Buys a bag of feed, puts the food trough in the barn, pours |

- **Nobody gets stuck.** A step that needs something the player lacks shows how to get that first: without the
  100 coins for feed it sends them to collect and sell, and after a lost ticket to Tilly for the free one.
- **Skip** asks whether to skip this step or all of it.
- **Saved** as `tutorial = { step, replay? }` in the player's data. Leaving half way goes on from that step.
- **Who gets it**: new players, and older saves that never had an animal, coins or a rebirth.
- It hides during a chase, a training round and while naming an animal, and on phones in build mode.
- **To see it again**: Admin menu, Admin perks on, page 2, **Replay the tutorial**. What you already have doesn't
  count then, so every step waits until you do it. Turn the perks off afterwards to use real tickets.

## Files

| what | where |
|---|---|
| the steps and what is saved | `src/shared/Config/Tutorial.luau` |
| words, where to point, when a step is done | `src/client/Tutorial/Steps.luau` |
| looks at the game and runs the steps | `src/client/Tutorial/Guide.luau` |
| marker and arrow | `src/client/Tutorial/Pointer.luau` |
| the note | `src/client/UI/TutorialCard.luau` |
| saving | `src/server/Services/TutorialService.luau` |
| test: `lune run tests/tutorial/check.luau` | plays all of it without Roblox |

To add a step, add its id to `Tutorial.STEPS`, and its view and goal to `Steps.luau`.
