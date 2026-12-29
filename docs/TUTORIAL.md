# The tutorial for new players

A big note at the top of the screen, marked TUTORIAL, says the one thing to do next. It always shows where:

- in the world, a big gold arrow floats over the place, and another on the ground turns towards it;
- on the left, the button to press (Market, My Farm, Inventory) beats in gold with a big arrow beside it;
- once a screen is open, a gold rim and a big arrow go to the button on it: the right tab, then Buy, or Place,
  and then the spot in the barn. For a trough: walk to Marina, press the key, press Buy, press My Farm, walk into
  the barn, press Inventory, press Place, click here.

It is written for a child who has never played: one action at a time, in a few plain words. A step ends when the
player has really done it.

| Step | What the player does |
|---|---|
| `race`, `bull` | One rooster race for Speed, one bull ride for Strength |
| `ticket` | Through the portal to World 1, and into Zone 1 with their first ticket |
| `catch` | Catches an animal and leads it out through the Meadow Gate |
| `place` | Puts it in the barn |
| `water` | Puts the water trough they start with in the barn, fills the bucket at the well, pours |
| `collect` | Waits for the first item (about 30 seconds) and collects it |
| `sell` | Sells it to Hank. A note then says that special items multiply any order |
| `upgrade` | Picks an upgrade on the note and buys it: a rooster, a bull, or boots or a lasso if they have the coins. Any upgrade counts |
| `market` | Walks round the five stalls; each keeper gets one line about what they sell |
| `buy`, `feed` | Buys a bag of feed, puts the food trough in the barn, pours |

## Why to train

Training is there to catch bigger animals, and the note says so with pictures of them (`client/Tutorial/Goals.luau`,
`client/UI/AnimalRow.luau`). It stays until they press OK, or 20 seconds.

- **Before** the race and the bull ride: "Race to get faster! Faster farmers catch bigger animals." Under it the next
  animal above their Speed or Strength, a cooler one and a huge one, each with what it takes ("Horse, Speed 62").
- **After** each: their new level, "Keep racing to catch bigger animals!" and the same row from there. It waits until the
  card with the result is closed, and doesn't come if the step ended without a round.
- **After the first catch**, a second note: "Some animals are special!", with the animal they caught as a Big, a Huge, a
  Gigantic and a Gold one, and up to how many times the coins its items bring (`SizeWorth.luau`, `Finishes.luau`). It
  comes after the naming screen. Who is past the first catch doesn't get it.
- **After the first sale**: "Special items multiply ANY order!", with what an order of 500 coins pays with a normal, Big, Gold
  and Gigantic one in it, worked out by `Orders.payout`. It is all of the pay, on every order that asks for the item.
- **After the first catch, and as the last word**: "Keep training to catch bigger animals!" with the zones they live in.

## The first upgrade

The step shows the next tier of the race, the bull, the boots and the lasso (`Steps.UPGRADES`), only those the player can
pay for now. Anything from Zone 1 sells for 260 or more, which covers the race and the bull (100 each); the test checks
that when prices change. **Pick another** goes back to the choice (`client/UI/PickRow.luau`).

## Rules

- **Nobody gets stuck.** A step that needs something the player lacks shows how to get that first: without the
  coins for feed it sends them to collect and sell, and after a lost ticket to Tilly for the free one.
- **It can't be skipped.** Steps that are done already are passed over without a word. Should a step somehow be
  impossible, it ends by itself after ten minutes of walking around in it (`GIVE_UP_SECONDS` in `Guide.luau`).
- **Saved** as `tutorial = { step, replay? }` in the player's data. Leaving half way goes on from that step.
- **Who gets it**: new players, and older saves that never had an animal, coins or a rebirth. Whoever has finished
  it, or played before there was one, never sees it.
- It hides during a chase, a training round and while naming an animal. On phones the note hides in build mode,
  but the arrows stay.
- **To see it again**: Admin menu, Admin perks on, page 2, **Replay tutorial**. What you already have doesn't
  count then, so every step waits until you do it again. Only what can't be done now is passed over: training at the
  level limit, and pouring into troughs that are full. Turn the perks off afterwards to use real tickets.

## The basics, for someone who has never played Roblox

Before the first step a new player is asked one question: "Have you played Roblox before?" (`client/UI/PlayedBefore.luau`).
**Yes** goes to the first step. **No, teach me** goes through the basics first (`client/Tutorial/Basics.luau`): walk, look
around, jump, zoom, walk to a gold ball and use its prompt, open the bag, close it, and open and close Roblox's own menu.

- Each shows how on their device: moving pictures of the keys, mouse or gamepad on the note (`client/UI/KeyPictures.luau`),
  or a finger that moves where theirs should go (`client/UI/FingerHint.luau`). They are drawn with plain frames.
- A step ends when they have done it, or by itself after 40 seconds. Without room for the ball that step is left out.
- The question and the basics are saved as the steps `ask` and `basics`, before the first one, so the question comes once.
  Leaving in the middle of the basics starts them again. **Replay tutorial** starts with the question too.

## Tips in the minigames

The first race and the first bull ride stop for a tip when something new comes up: what to do and with which key,
swipe or button, for the device they play on (`client/Tutorial/Tips.luau`). Any key or tap goes on, after a 3, 2, 1.

- Everything stops together: the run, obstacles, discs, clips, music and score (`client/Training/Lesson.luau`).
  The server stops the round's clock too (`TrainPause`), so reading never counts as time or as cheating. It allows
  that only in the tutorial, ten times a round and 70 seconds at a time. After 60 the game goes on by itself.
- Tips come while the player is at or before the step the minigame belongs to, each once.
- Catching an animal can't stop half way, because other players see the animal too. Its tip comes before it starts.
- A tip ends 286 units down the screen, or 252 without a second line, above what comes at the player. On a phone held
  sideways it goes over the bars at the top instead, except the one about the grip bar, which is
  just its text and "Tap to go on" there, between that bar and the loops.

## The lesson in build mode

The first time a player is in build mode with empty hands, thirteen short steps go through every button: pick, move,
turn, place, Move, cancel, Store, the fence and decoration tabs, drawing a fence, Gate, Snap and Done
(`client/Tutorial/BuildLesson.luau`). It has the same note and arrows, and the words for a phone, a computer or a gamepad.

- **Nothing can get lost.** The player gets a gnome and three pieces of fence to practise with, which only they can
  see. `client/Build/Practice.luau` answers in the server's place, and their own things can't be picked up meanwhile.
- **The tutorial for new players goes first**, and so does something the player is already placing.
- **The X closes it**, and so does the **?** on the board, which also starts it again. Leaving build mode half way goes
  on from that step next time. Finished or closed, it is saved as `buildLesson = true` and doesn't come by itself
  again. Players from before the lesson get it once.
- Test: `lune run tests/build_lesson/check.luau` does what every note says on all three, stops at every step, and
  presses anything but the right thing.

## Files

| what | where |
|---|---|
| the steps and what is saved | `src/shared/Config/Tutorial.luau` |
| words, where to point, when a step is done | `src/client/Tutorial/Steps.luau` |
| what training is for: which animals to show | `src/client/Tutorial/Goals.luau` |
| looks at the game and runs the steps | `src/client/Tutorial/Guide.luau` |
| which button is next on the open screen | `src/client/Tutorial/Hands.luau` |
| marker and arrow in the world | `src/client/Tutorial/Pointer.luau` |
| rim and arrow on a button | `src/client/UI/ButtonHint.luau`, `src/client/UI/HintArrow.luau` |
| tips in the minigames, and the pause | `src/client/Tutorial/Tips.luau`, `src/client/Training/Lesson.luau` |
| the note | `src/client/UI/TutorialCard.luau`, `src/client/UI/PickRow.luau` |
| saving | `src/server/Services/TutorialService.luau` |
| test: `lune run tests/tutorial/check.luau` | plays all of it without Roblox |
| test: `lune run tests/tutorial/goals.luau` | the animals shown at every level |
| test: `lune run tests/tutorial/basics.luau` | the basics on a computer, a phone and a gamepad |
| test: `lune run tests/tutorial/buttons.luau` | the buttons that Hands looks for exist |
| test: `lune run tests/lessons/check.luau` | the pause, with the real server code and a slow network |

To add a step, add its id to `Tutorial.STEPS`, and its view and goal to `Steps.luau`.
