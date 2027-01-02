# Farmerville

A Roblox farming game. Code lives in this repo and is synced into Roblox Studio with [Rojo](https://rojo.space).

## One-time setup

1. Install [Roblox Studio](https://create.roblox.com).
2. Install [Rokit](https://github.com/rojo-rbx/rokit) (a tool manager), then run `rokit install` in this folder to get Rojo.
3. Install the Rojo plugin in Studio: run `rojo plugin install`, or get it from the Creator Store.
4. Optional: install the Rojo extension for VS Code.

## Working on the game

1. Open a terminal in this folder and run `rojo serve`.
2. Open Roblox Studio with a new Baseplate place.
3. In the Rojo plugin, click **Connect**.
4. Press **Play**. The Output window should show "Farmerville server started" and "Farmerville client started".

Edits you save in `src/` appear in Studio right away.

## Seeing the starting world

The trees, bushes, flowers, grass, rocks, lamps, village buildings, market stalls, market props and shopkeepers are 3D meshes in `assets/` that need a one-time import in Studio (**File > Import**, or Ctrl+M). Follow [docs/ASSETS.md](docs/ASSETS.md) first. Any building, stall, prop or shopkeeper that isn't imported yet is built from parts instead.
The trees, bushes, flowers, grass, rocks and lamps are 3D meshes in `assets/` that need a one-time import in Studio (**File > Import**, or Ctrl+M). Follow [docs/ASSETS.md](docs/ASSETS.md) first. The horses and cows are rigged and animated and have their own steps in [docs/ANIMALS.md](docs/ANIMALS.md).

1. Connect Rojo as above (the lighting, sky and post effects appear straight away).
2. Bake the world once so you can see and move everything in Edit mode. In the Command Bar run `require(game.ServerScriptService.Server.Fresh).bake()`, then save the place. Every tree, building, lamp and stall is its own Model in `Workspace.World`, so you can move each one on its own. The bake also seats every object on the real terrain surface. What you change by hand stays, also when the world is baked again: see [docs/MAP_EDITING.md](docs/MAP_EDITING.md).
3. Press **Play**. If the world is baked, the server uses it; otherwise it builds the world from code. The Output window prints each step and "server ready".
4. You appear at the front of your own plot (or at the market if all 7 plots are taken). The farmers market with the shops is in the middle of the village. Press **H** to go home at any time. Set the server size to 7 players in Game Settings (Places, then the place's settings).
5. For the best look, set Studio's graphics quality high (File > Studio Settings > Rendering > Edit/Play quality level 21) so Future lighting, shadows and grass show fully.

DataStores only save in Studio if you turn on **Game Settings > Security > Enable Studio Access to API Services** (the place must be published first). Without it everything still works; progress just resets each Play.

### Day and night

A day lasts 30 minutes and a night 10 (`src/shared/DayCycle.luau`), the same for every player. `default.project.json` sets how the day looks, `src/client/DayNight.luau` how that changes at sunrise, sunset and night. For the first 3 minutes after sunrise animals at home make their items twice as fast: `src/client/UI/MorningShow.luau` announces it, and `src/client/UI/MorningBonus.luau` counts it down. Checks: `lune run tests/day_cycle/check.luau` and `tests/morning_show/check.luau`

### Controls

| Key | What it does |
|---|---|
| Walk up to a shop NPC, press **E** | Open that shop |
| Walk up to Hank beside the spawn, press **E** | See the orders, sell your items, or sell animals: click the ones to let go, which puts an X on them, then Sell in the corner. An animal pays a fifth of what one of its items sells for (`Orders.ANIMAL_SHARE`) |
| Walk up to the notice board in front of the market fountain, press **E** | Leave a suggestion. Admins with their perks on can also read the notes there and take them down |
| Walk up to the portal, press **E** (or walk into it) | Choose a world to travel to |
| With an animal on your lasso: hold **Backspace**, or the red button | Let it go |
| Walk up to Tilly beside any zone gate in World 1, press **E** | Buy zone tickets, or sell back unused ones |
| **I** | Inventory: click an item to place it (this starts build mode), or type in the search bar to find it. A red number on its button and tabs counts what is new since they last looked, and those cards say New; things taken back from the farm don't count (`src/shared/NewItems.luau`). Check: `lune run tests/new_items/check.luau` |
| **1** to **9** (or click or tap the slot) | Use what is in that slot of the bar at the bottom: hold it, or start placing it. The same again puts it away. On a gamepad **LB** and **RB** go through what can be held |
| Drag something from the inventory to the bar | Keeps it in that slot, also the next time you play. Drag a slot to another to swap them, or off the bar to put it back in the inventory. On a touch screen, hold it for a moment first; a swipe still scrolls. Check: `lune run tests/hotbar/check.luau` |
| The hammer, in slot **1** until you move it | Take out the building hammer, which is build mode. Put it away or take something else in hand to stop. Away from your own farm you can look at your items with it, but not place them (`lune run tests/build_touch/away.luau`) |
| **B** | Build mode on/off (takes the hammer out and puts it away) |
| In build mode: the board at the bottom | Click an item to place it. The buttons on top of the board show one kind of item: fences, troughs, paths, garden or decorations |
| Click something you placed on your farm | Build mode with it selected. A trough is left alone while you hold a bucket or a bag of feed, and the barn shows its sign instead |
| **H** | Teleport to your plot |
| **K** | Teleport straight to the farmers market (same as the Market button) |
| **U** | Rebirth menu |
| **P** | Shop (empty for now) |
| **N**, or News at the very top | What's new: the big changes of the last ten updates. It pops up by itself the first time you join after an update. The entries are in `src/shared/Config/Changelog.luau`; add one at the top before each publish. Check: `lune run tests/changelog/check.luau` |
| On a gamepad: **D-pad right** | Goes to the buttons on the right, and up from there to News and Settings. The D-pad moves on, **A** presses one, **B** closes what it opened and goes back to walking |
| **C**, or Emotes under Trade | Emotes: a wave and four dances. A dance goes on until you walk or jump. On a gamepad **D-pad down** opens it, the D-pad chooses, **A** starts it and **B** closes; the button shows which one to press. The clips come from `assets/animation/emotes_r15.py`, the pictures from `assets/blender/emotes.py`. Check: `lune run tests/emotes/check.luau` |
| **T** | Trade with somebody in the server |
| **J** | Animal index: every animal in the game, by size and in gold and diamond, and which ones you have caught. A red number on its button and tabs counts what was found since they last looked, and those cards say New (`src/client/NewFinds.luau`). Check: `lune run tests/new_finds/check.luau` |
| **F** | Fly on/off, admins only (Space up, Ctrl down, V fast) |
| In build mode: click | Place the selected item, or select a placed item |
| In build mode: troughs | One can't be put inside another, for water or for food: it turns red there. Side by side is fine. `src/shared/TroughSpace.luau`; check: `lune run tests/barn_walls/server.luau` |
| In build mode: drag with the mouse | Press one of your items and drag it to move it. The barn can't be moved for now (`Progression.BARN_MOVES`) |
| Release, on an animal in the inventory | Lets it go for good, after a question. It stands where you are, anyone can catch it, and it is gone after 10 minutes. Not on somebody else's farm. Check: `lune run tests/release_animal/check.luau` |
| Sort, in the inventory's Goods tab | Price (the dearest first, how it starts), Rarity, Name or Newest. Check: `lune run tests/goods_sort/check.luau` |
| In build mode on a phone | Tap an item for its buttons. It only moves after you press Move; a finger that slides over it turns the view. What you hold stands where the middle of the screen points while you walk and look around, until the check button. The white ball of a new fence follows closely, in steps of one stud. A finger on it drags it to another place on the screen. Animals are placed the same way; a big one needs the space of its pen, and only room to stand for its middle (check: `lune run tests/gigantic/check.luau`). Check: `lune run tests/build_touch/check.luau` |
| The search bar in build mode | Shows only the items that fit what you type, of every kind. A tab or the cross ends it. Not on a gamepad. Check: `lune run tests/build_screen/check.luau` |
| In build mode: **?** | The build lesson again, or the end of it (docs/TUTORIAL.md) |
| In build mode on a gamepad | What you hold stands where the middle of the screen points, while the sticks walk and look around. **RT** places or selects, **LB** and **RB** (or D-pad left and right) turn, D-pad up and down take another item, **LT** switches Snap, **B** cancels and then leaves. A selected item: **RT** moves it, **LT** moves the whole pen or path, **Y** stores it, the right stick pressed stores all the fences that hang together, **X** makes a gate. Animals are placed the same way. Check: `lune run tests/build_touch/pad.luau` |
| In build mode: move a fence | Its ends join other fences, the barn or the grid |
| **R** / **Shift+R** | Rotate 15 degrees. While you hold an item, keep it down to turn smoothly and let go at any angle; the next press lines it up again. Fences and paths keep to steps. The turn buttons on a phone and the D-pad do the same |
| **Q** / **E** | Rotate 90 degrees |
| **G** | Snap on (every 4 studs) or off (anywhere). Fences have their own, which starts off: drawn at any angle, and an end only joins a fence right beside it. Check: `lune run tests/build_touch/check.luau` |
| **Move all**, on a fence of a closed pen | Picks up the whole pen, with all that stands and lives in it. Pens that share a fence go together; one that uses the barn as a wall stays |
| **Move all**, on a path tile that touches another | Picks up the whole path: every tile that hangs together, of any kind. What stands on it stays. Check: `lune run tests/move_pen/server.luau` |
| **Store all**, on a fence that hangs together with others | Puts all of those fences in the inventory, gates too, whether they close a pen or not. The first press shows which ones and asks, the second one does it. What stands in the pen stays. The ones in red go: a fence that still has to keep an animal in stays, so an old pen can go when a newer one stands round it. When the fence you clicked is one of those, the button turns into **Pick up all**, which puts the animals behind it in the inventory and then asks about the fences again. Check: `lune run tests/move_pen/server.luau` |
| **Curved**, on a path you selected | Gives that one tile round corners and bends, or straight ones again (**Straight**). On the Paths tab it is for the tiles you place from then on. It is saved for each tile, and everyone sees it. `src/shared/PathCurves.luau`; check: `lune run tests/paths/curved.luau` |
| **M** / **Delete** | Move / store the selected item |
| **X** | Cancel |
| **Esc** | Cancel, or leave build mode |
| Fences | Click a start point, then an end point. Runs chain from the end; with Snap on, hold **Shift** to draw one at any angle |
| Inventory > Animals > **Place** | Put a caught animal on your farm (**R**, **Q**, **E** turn it, **X** cancels) |
| Click one of your animals | Its name, hunger, thirst and time until harvestable. A click on something else, such as a trough, another animal or the barn, goes to that instead. Check: `lune run tests/animal_click/check.luau` |
| Click or tap another player's animal | Its name, what it is, its size and whose it is. In build mode a click stays with building. On a gamepad, walk up to it and press **D-pad up**; **B** closes it. Checks: `lune run tests/animal_click/check.luau`, `lune run tests/menus/check.luau` |
| Click or tap another player | Their card: name, Speed, Strength and a button to ask them for a trade. An animal or one of your things in front of them goes first, and in build mode a click stays with building. On a gamepad, walk up to them and press **D-pad up**; **B** closes it. Check: `lune run tests/animal_click/check.luau` |
| Ride in an animal's menu | Get on its back and ride it round Farmerville with the walking controls. X, B on a gamepad or the Get off button to get off. The Passengers button, D-pad left on a gamepad, says whether others may hop on. Check: `lune run tests/riding/check.luau` |
| Walk up to a bench of the map, press **E** | Sit down; two fit on each. Jump to get up (**A** on a gamepad). Check: `lune run tests/benches/check.luau` |
| Walk up to an animal that is ready, press **E** | Collect its milk, eggs, wool... |
| Walk up to your well: hold **E** / press **Y** | Fill your bucket / see the next well and upgrade it |
| Food trough, hold **E** | Tear a bag of feed open and pour it in |
| Click your own fence or barn | Sign with the Sq Ft left and the total, kept up to date (your own fence opens build mode too) |
| Walk or ride right up to a gate | It opens by itself, and closes behind you. Check: `lune run tests/gate_near/check.luau` |
| Walk up to a gate, press **E** | Open or close it (it closes by itself after 8 seconds, when nobody is in the way). With an animal to collect from, a trough or the well in reach too, the gate goes first unless the other is clearly closer. Check: `lune run tests/gate_prompts/check.luau` |
| In build mode: anything with an **E** sign | Works as usual, and while the sign is up **E** no longer turns your item (**Q**, **R** and **T** do). Starting a bull ride, a race or a chase, or opening a shop, the portal, the orders or the suggestion board leaves build mode by itself. So does clicking an animal, unless one of your items is in front of it. An item you were moving stays where it was, and one you were placing stays in your inventory |
| In build mode: select a fence, **Gate** / **No gate** | Choose where a pen's gate is |

In Studio a **Dev: +100k coins** button appears for testing.

### Admin panel

Players listed in `src/server/Admins.luau` get an **Admin** button in the top-right corner. It opens a list of pages to scroll through, and each page has a button back to the list. The **Levels** page sets anybody's Speed and Strength, also of somebody who is offline (docs/LEVELS.md, "Trying it"). The other pages: fly, spawn 100 animals around you, spawn one random Normal, Big, Huge or Gigantic animal in front of you, clear them again, show your animal index full or empty (your real one is kept, and is back when the perks are off), and turn battles off so that walking up to an animal doesn't start a chase for you. There are also your farm's land at its full size, a switch that gives you the animal's own stats in every chase (off to start), arrows to try every race chicken and training bull, **Replay tutorial**, **Move map pieces**, which lets you move, turn, raise and delete trees, houses and props for good, for every server and every update (docs/MAP_EDITING.md, "In the game"), and **Performance numbers**: a box with the frame rate, draw calls, triangles, and how many animals are gliding on this device. The **Items** page sets your coins to any amount you type, or adds that many (`2.5m` works too), and gives you any item, unopened crate or animal product, as many as you type, and any bucket, well, lasso or boots. **Restart server** and **Restart all** move everyone to a new server on the version published last, after a 30 second countdown and with their farms saved (`RestartService`; only in the published game, not in Studio). The **Talk** page shows a message you type on everyone's screen, in this server or, after a question, in all servers (`AnnounceService`). Somebody in a chase or a race sees it when that is over. Check: `lune run tests/announce/check.luau`. The **Saves** page holds five separate farms: pick another one and the one you play is kept exactly as it is, nothing happens on it until you come back, and you join again in the other (`PlayerData.useSave`). Saves 2 to 5 begin as a brand new player and can be started over; save 1 is your main farm and can't be. Check: `lune run tests/saves/check.luau`. All of it, unlimited tickets included, is off each time you join, so you play as a regular player until you turn on **Admin perks** at the top of the list. With the perks on, a click on a fence of anyone's farm shows its space sign, only to look at (`lune run tests/admin/pen_sign.luau`). Checks: `lune run tests/admin/check.luau`, `lune run tests/menus/check.luau`. Turning it off again keeps what you already got. To add someone, add their Roblox username to that file. The server refuses these actions from everyone else, and puts non-admins who fly back on the ground.

## What is in the world

- **Layout** (`src/shared/Config/WorldLayout.luau`): a compact map with a small farmers market in the middle and 7 plots in a ring around it, each turned to face the market. The land between them stays low and open, so that the farms can see each other; trees and tall houses stand behind them. Check: `lune run tests/farm_views/check.luau`. Winding dirt paths (`PathNetwork.luau`) lead from every plot gate to the market's brick plaza (about 116 studs across, flush with the ground, ringed by a paved lane). There is no water: open meadow fills the countryside. Cottages, a windmill and gardens, scaled for a 5-stud player, fill the space in between, and woodland rings the village. Plots (their full 256 x 256 expansion area plus a margin and the approach to the gate) and the market are kept free of trees, bushes, flowers and rocks. `src/server/WorldBuilder.luau` builds it all and can bake it into the place.
- **Places** (`docs/PLACES.md`): Farmerville, World 1 and World 2 each get a place of their own in the experience, published from this one file.
- **World 1** (`docs/WORLD1.md`): a hub and a long meadow valley, 5,000 studs to the east, where the wild animals live.
- **Plots** (`src/server/Services/PlotService.luau`): each plot can grow from 96 x 96 to 256 x 256 studs in 10 steps, which come with rebirths. Everything placed can be moved, except the barn (for now: `Progression.BARN_MOVES`).
- **Barns** (`src/shared/Models/Barn.luau`, tiers in `src/shared/Config/Progression.luau`): 11 tiers, which come with rebirths, each with a ground floor, an upper floor and an outdoor pen. Items inside the barn move with it.
- **Pen gates** (`src/shared/PenGates.luau`): every closed pen gets a gate of the same type as its fence, free. The server picks a long section in the middle of a straight side, facing the front of the farm and clear of other things. Animals never walk through a gate, open or not.
- **Fence strength** (`FarmPens.strengthAt`, `Catalog.fenceFor`): each fence holds the animals of its own tier and below. Putting an animal behind a weaker one asks first, and then it walks out after a while. The barn holds every animal.
- **Pens joined to the barn** (`src/shared/FarmPens.luau`): fences snap to the side of the barn. A closed pen over one of the barn's gates holds that gate open, animals walk between the two, and their space adds up.
- **Space units**: 1 unit = a 4 x 4 stud square, which players see as 1 Sq Ft (`Util.sqFt`, `Util.feet`). Fence pens, barn floors and barn pens all report units. A closed pen holds twice the ground in it (`FarmPens.SPACE_MULTIPLIER`), like each floor of the barn (`BarnPen.SPACE_MULTIPLIER`): 24 x 24 studs is 72 Sq Ft.
- **Shops** (`src/shared/Config/Shops.luau`): decorations and paths (only in crates: 8 of them, restocked by chance every 10 minutes, see [docs/CRATES.md](docs/CRATES.md)), fencing (9 tiers), six water troughs with buckets and wells, Aemion Grain Food Company (six food troughs and nine kinds of animal feed) and Dusty's Training Gear.
- **Upgrades** (`docs/UPGRADES.md`): Dusty's stall in the market sells lassos and boots that make training faster, and Marina's sells buckets and wells next to the troughs. Land and barns come with rebirths, or for coins with `Progression.BY_REBIRTH = false`. The Rebirth button opens the rebirth menu.
- **Water** (`src/shared/Config/Water.luau`, `src/server/Services/WaterService.luau`): hold **E** at the well beside your barn to fill your bucket (100 to 12,000; click the well to upgrade it so it fills sooner), then hold **E** at a trough to pour it in (an empty bucket only comes out). The bucket's slot in the bar shows how full it is. Other players' troughs work too, to help them out. Troughs hold 200 to 8,000 and only work inside a closed fence.
- **Food** (`docs/FEED.md`): bags of feed, Common to Divine, are carried in your arms, torn open and poured into food troughs. Animals eat feed of their own tier or better.
- **Levels and rebirth** (`docs/LEVELS.md`): Speed and Strength level up with XP from training, up to a limit that each rebirth raises.
- **Trading** (`docs/TRADING.md`): two players in a server swap animals, goods and items. Both see both offers and both accept.
- **Training grounds** (`docs/TRAINING.md`): two minigames beside the market. Ride a mechanical bull for Strength, race a rooster for Speed.
- **Tutorial** (`docs/TUTORIAL.md`): eleven steps that take a new player round training, the first ticket, the first animal, watering, the market and feeding.
- **Goods** (`docs/ANIMALS.md`, "What they give"): every species gives an item to collect, sometimes a big, huge or gigantic one.
- **Orders and selling** (`docs/ORDERS.md`): Hank's Trading Post buys what the animals give. Ten orders, new every 5 minutes, pay 2 to 3 times the normal price.
- **Items** (`src/shared/Config/Catalog.luau`, models in `src/shared/Models/`): items are modelled from parts. Trees, bushes, flowers, grass, rocks and lamps are Blender meshes from `assets/` (see `docs/ASSETS.md`).
- **Phones** (`src/client/PhoneMode.luau`): on a phone or tablet small plants only show close by, far trees throw no shadow and the lighting may be simplified. One that still runs under 40 frames a second also loses the grass blades and the glow, and under 24 the shadows of trees and animals. Computers look the same as before.
- **Music** (`src/client/Music.luau`): a country tune in the farm world, and in World 1 one theme in three arrangements, for the meadow, jungle and savannah zones. It is quiet during chases and training. Both tunes are our own, written out in `assets/audio/make_world_music.py`; a tune plays once it has its id in `src/shared/Chase/SoundIds.luau`.
- **Sound credits** (`src/shared/Config/Credits.luau`): the page behind the button at the bottom of the settings menu (`src/client/UI/CreditsMenu.luau`), for recordings whose license asks for credit. While the list is empty there is no button. No web addresses in it: Roblox doesn't allow them in a game. Check: `lune run tests/credits/check.luau`
- **Look**: a soft, painterly style. Future lighting, soft shadows, atmosphere, bloom, colour grading, depth of field and shorter terrain grass are set in `default.project.json`, and `src/shared/Util/Style.luau` gives every part the same calm finish. The shared art rules are in `docs/ART_STYLE.md`, and the client/server contract is in `docs/NETWORK_API.md`.

## Where code goes

| Folder        | Shows up in Studio as                         | Runs on        |
|---------------|-----------------------------------------------|----------------|
| `src/server`  | `ServerScriptService.Server`                  | Server         |
| `src/client`  | `StarterPlayer.StarterPlayerScripts.Client`   | Each player    |
| `src/shared`  | `ReplicatedStorage.Shared`                    | Both (modules) |

File names decide the script type: `*.server.luau` is a Script, `*.client.luau` is a LocalScript, and plain `*.luau` is a ModuleScript.

To build a place file without Studio syncing: `rojo build -o Farmerville.rbxlx`.
