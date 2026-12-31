--!strict
-- The tutorial (docs/TUTORIAL.md): looks at what the player has and
-- where they are, shows the step they are at, and goes on when they have done it.
--   Guide.start(player)   once, from App, after the HUD
--   Guide.isRunning()     until its farewell is gone; the build lesson waits for that
--
-- Hands.luau finds the button to press when a screen is open, and near a prompt (the "E"
-- buttons in the world) the note says which key that is.
-- Steps.luau has the words and the rules, Pointer.luau the marker and the arrow, and
-- UI/TutorialCard.luau the note. The step is saved by the server (TutorialService).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local BarnPen = require(Shared.BarnPen)
local Feed = require(Shared.Config.Feed)
local Progression = require(Shared.Config.Progression)
local Shops = require(Shared.Config.Shops)
local TrainingLayout = require(Shared.Config.TrainingLayout)
local Tutorial = require(Shared.Config.Tutorial)
local Upgrades = require(Shared.Config.Upgrades)
local Water = require(Shared.Config.Water)
local World1Layout = require(Shared.Config.World1Layout)
local WorldLayout = require(Shared.Config.WorldLayout)
local Worlds = require(Shared.Config.Worlds)

local Harvest = require(script.Parent.Parent.Harvest)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local AnimalPlacer = require(script.Parent.Parent.Build.AnimalPlacer)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local Chase = require(script.Parent.Parent.Chase.Controller)
local Scout = require(script.Parent.Parent.Chase.Scout)
local Training = require(script.Parent.Parent.Training.Controller)
local AnimalPanel = require(script.Parent.Parent.UI.AnimalPanel)
local Prompts = require(script.Parent.Parent.Build.Prompts)
local ButtonHint = require(script.Parent.Parent.UI.ButtonHint)
local FingerHint = require(script.Parent.Parent.UI.FingerHint)
local Hud = require(script.Parent.Parent.UI.Hud)
local NamingScreen = require(script.Parent.Parent.UI.NamingScreen)
local PlayedBefore = require(script.Parent.Parent.UI.PlayedBefore)
local TutorialCard = require(script.Parent.Parent.UI.TutorialCard)
local Basics = require(script.Parent.Basics)
local Goals = require(script.Parent.Goals)
local Hands = require(script.Parent.Hands)
local Pointer = require(script.Parent.Pointer)
local Steps = require(script.Parent.Steps)
local Tips = require(script.Parent.Tips)

local Guide = {}

local LOOK_SECONDS = 0.25
local PRAISE_SECONDS = 1.8 -- "Well done!" between two steps
local FAREWELL_SECONDS = 25
local WHY_SECONDS = 20 -- a note about what training is for goes away by itself after this long on screen
local TRAINS: { [string]: Goals.Stat } = { race = "speed", bull = "strength" } -- the steps that are a minigame
local MARKET_REACH = 260 -- studs from the middle of the market that count as near: both training grounds too
local FARM_REACH = 190 -- from the middle of your farm
local STALL_REACH, STALL_SECONDS = 18, 2.5 -- how close, and how long, counts as visiting a stall
local KEEP_WILD = 40 -- studs another wild animal has to be nearer by before the marker moves over
local FULL = 0.9 -- a trough this full has no room worth pouring into
-- Nobody can skip, so a step that somehow can't be done ends by itself: after this many
-- seconds of walking around in it, rounds and standing still not counted.
local GIVE_UP_SECONDS = 10 * 60
local WALKED = 0.5 -- studs between two looks
local PROMPT_REACH = 16 -- studs from the marker to the prompt it is about
local CLEAR = 8 -- studs from the spot in the barn we point at to anything that stands there
local TOO_STRONG = 40 -- studs that every level an animal is above you counts for

local player: Player
local running = false
local wild: Model? = nil
local visited, atStall = 0, 0 -- stalls, seconds
local picked: string? = nil -- the upgrade they want to buy
local poured, fed = 0, 0 -- out of the bucket and out of bags of feed
local bucketBefore, bagBefore, bagLeftBefore = 0, nil :: any, 0

local function above(position: Vector3, height: number): Vector3
	return position + Vector3.new(0, height, 0)
end

-- The spots that never move.
local SPOTS: { [string]: Vector3 } = {
	race = above(TrainingLayout.RACE_SIGN_UP.Position, 9),
	bull = above(TrainingLayout.BULLS[2].signUp.Position, 9),
	portal = above(WorldLayout.PORTAL_CFRAME.Position, 14),
	hank = above(WorldLayout.TRADING_POST_CFRAME.Position, 11),
	gate = World1Layout.toWorld(0, 11, World1Layout.BARRIER_Z),
	seller = above(World1Layout.SELLERS[1].cframe.Position, 11),
}

local function shopSpot(id: string): Vector3
	local world = workspace:FindFirstChild("World")
	local market = world and world:FindFirstChild("Market")
	local spots = market and market:FindFirstChild("ShopSpots")
	local spot = spots and spots:FindFirstChild(id)
	return above(if spot and spot:IsA("BasePart") then spot.Position else WorldLayout.MARKET_CENTER, 9)
end

local function keeperOf(id: string): string
	for _, shop in Shops do
		if shop.id == id then
			return shop.npcName
		end
	end
	return ""
end

-- The wild animal in Zone 1 to walk up to: near, and not too strong.
local function findWild(from: Vector3): Model?
	local levels = State.current.levels
	local best, bestScore = nil, math.huge
	for _, model in Scout.animals() do
		local at = model:GetPivot().Position
		if World1Layout.zoneAt(at) ~= 1 then
			continue
		end
		local stats = Animals.stats(AnimalInfo.speciesOf(model.Name))
		local score = (at - from).Magnitude
			+ TOO_STRONG * (math.max(0, stats.speed - levels.speed.level) + math.max(0, stats.strength - levels.strength.level))
			- (if model == wild then KEEP_WILD else 0)
		if score < bestScore then
			best, bestScore = model, score
		end
	end
	return best
end

-- The middle of the barn, and what tells whether a point is inside it.
local function lookAtBarn(plot: Model, plotCF: CFrame): (Vector3?, (Vector3) -> boolean)
	local model = plot:FindFirstChild("Barn")
	local tier = model and Progression.BARN_TIERS[model:GetAttribute("BarnTier") :: number]
	if not model or not model:IsA("Model") or not tier then
		return nil, function()
			return false
		end
	end
	local rel = plotCF:ToObjectSpace(model:GetPivot())
	local barn = { x = rel.X, z = rel.Z, yaw = math.atan2(-rel.LookVector.X, -rel.LookVector.Z) }
	local middle = BarnPen.centre(barn, tier)
	return plotCF:PointToWorldSpace(Vector3.new(middle.X, 8, middle.Y)), function(position)
		local p = plotCF:PointToObjectSpace(position)
		return BarnPen.contains(barn, tier, p.X, p.Z)
	end
end

-- Where nothing stands yet, as near to the middle of the barn as there is. Otherwise the middle.
local function freeSpot(middle: Vector3, taken: { Vector3 }, isInside: (Vector3) -> boolean): Vector3
	local low = middle - Vector3.new(0, 7, 0)
	for ring = 0, 4 do
		for i = 1, if ring == 0 then 1 else 8 do
			local at = low + CFrame.Angles(0, i * math.pi / 4, 0) * Vector3.new(ring * 4, 0, 0)
			local free = true
			for _, side in { Vector3.xAxis, -Vector3.xAxis, Vector3.zAxis, -Vector3.zAxis } do
				free = free and isInside(at + side * 4)
			end
			for _, other in taken do
				free = free and ((other - at) * Vector3.new(1, 0, 1)).Magnitude >= CLEAR
			end
			if free then
				return at
			end
		end
	end
	return low
end

local function lookAtHarvest(): any
	local best = nil
	for _, model in AnimalPanel.animals() do
		local variant = model:GetAttribute("Variant")
		if type(variant) ~= "string" or model:GetAttribute("Loose") then
			continue
		end
		local info = AnimalInfo.derive(variant, 1)
		if info.product then
			local ready = Harvest.isReady(model)
			local seconds = if ready then 0 else info.growSeconds - (tonumber(model:GetAttribute("Grow")) or 0)
			if not best or seconds < best.seconds then
				local _, size = model:GetBoundingBox()
				best = {
					name = tostring(model:GetAttribute("AnimalName") or "Your animal"),
					at = above(model:GetPivot().Position, size.Y + Harvest.SIGN_SIZE + 1),
					ready = ready,
					seconds = seconds,
				}
			end
		end
	end
	return best
end

local function looseSpot(): Vector3?
	for _, model in AnimalPanel.animals() do
		if model:GetAttribute("Loose") then
			local _, size = model:GetBoundingBox()
			return above(model:GetPivot().Position, size.Y + 1)
		end
	end
	return nil
end

-- The plainest feed that one of their animals eats.
local function feedFor(animals: { any }): Feed.Bag
	local tier = nil
	for _, animal in animals do
		tier = math.min(tier or math.huge, Feed.tierOfSpecies(AnimalInfo.speciesOf(animal.variant)))
	end
	return Feed.BAGS[tier or 1]
end

-- A bucket only empties by pouring, and so does a bag that stays in your hands.
local function watchPouring()
	local bucket = tonumber(player:GetAttribute("BucketWater")) or 0
	poured += math.max(0, bucketBefore - bucket)
	bucketBefore = bucket
	local bag, left = player:GetAttribute("FeedBag"), tonumber(player:GetAttribute("FeedLeft")) or 0
	if bag ~= nil and bag == bagBefore then
		fed += math.max(0, bagLeftBefore - left)
	end
	bagBefore, bagLeftBefore = bag, left
end

local function total(counts: { [string]: number }): number
	local sum = 0
	for _, n in counts do
		sum += tonumber(n) or 0
	end
	return sum
end

local function isTouch(): boolean
	return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
end

-- At the prompt the marker is about, or a barn door that is shut in their way: which key to use.
local function atPrompt(view: Steps.View): Steps.View?
	if not view.at then
		return nil
	end
	local best, nearest = nil, PROMPT_REACH
	for _, prompt in Prompts.all() do
		local part = prompt.Parent
		local at = if part and part:IsA("Attachment") then part.WorldPosition elseif part and part:IsA("BasePart") then part.Position else nil
		if not at or not prompt.Enabled or prompt.Name == Water.WELL_UPGRADE_PROMPT or prompt.Name == "PlayerCardPrompt" or prompt.Name == AnimalPanel.PROMPT then
			continue
		end
		local away = ((at - view.at) * Vector3.new(1, 0, 1)).Magnitude
		if prompt.ActionText == "Open" and view.label == "Your barn" then
			best = prompt
			break
		elseif away < nearest and prompt.ActionText ~= "Open" and prompt.ActionText ~= "Close" then
			best, nearest = prompt, away
		end
	end
	if not best then
		return nil
	end
	local hold = best.HoldDuration > 0
	local key = if string.find(UserInputService:GetLastInputType().Name, "^Gamepad")
		then string.gsub(best.GamepadKeyCode.Name, "^Button", "")
		else best.KeyboardKeyCode.Name
	local shown = table.clone(view)
	shown.text = if isTouch() then (if hold then "Hold your finger on the sign" else "Tap the sign") else (if hold then "Hold " else "Press ") .. key
	shown.detail = best.ActionText
	return shown
end

-- Everything Steps.luau wants to know, and Hands.luau about placing. nil while the player has no body.
local function look(step: string): (Steps.Look?, Hands.Aim)
	local aim: Hands.Aim = { floor = nil, touch = isTouch(), inBarn = function()
		return false
	end }
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not root or not root:IsA("BasePart") then
		return nil, aim
	end
	local s = State.current
	local position = root.Position
	local inWorld1 = World1Layout.contains(position)
	local plotInfo, plot = State.plotInfo(), State.plotModel()

	local at: { [string]: Vector3? } = table.clone(SPOTS) :: any
	at.water, at.feed, at.training = shopSpot("water"), shopSpot("feed"), shopSpot("training")
	local water, feed = 0, 0
	local troughs: { water: Steps.Trough?, feed: Steps.Trough? } = {}
	local room = { water = 0, feed = 0 } -- in the emptiest one that works, as a share of it
	local inBarn = false
	if plot and plotInfo then
		at.barn, aim.inBarn = lookAtBarn(plot, plotInfo.cframe)
		inBarn = aim.inBarn(position)
		local taken = {}
		local well = plot:FindFirstChild("WellSpot", true)
		at.well = if well and well:IsA("BasePart") then above(well.Position, 7) else at.barn
		local folder = plot:FindFirstChild("Items")
		local items: { Instance } = if folder then folder:GetChildren() else {}
		for _, model in items do
			local id = tostring(model:GetAttribute("ItemId"))
			if model:IsA("Model") then
				table.insert(taken, model:GetPivot().Position)
			end
			local kind = if Water.TROUGHS_BY_ID[id] then "water" elseif Feed.TROUGHS_BY_ID[id] then "feed" else nil
			if not kind or not model:IsA("Model") then
				continue
			end
			local works = model:GetAttribute("TroughActive") == true
			local holds = (Water.TROUGHS_BY_ID[id] or Feed.TROUGHS_BY_ID[id]).capacity
			local share = 1 - (tonumber(model:GetAttribute(if kind == "water" then "Water" else "Feed")) or 0) / holds
			if works then
				water += tonumber(model:GetAttribute("Water")) or 0
				feed += tonumber(model:GetAttribute("Feed")) or 0
			end
			local best = (troughs :: any)[kind]
			if not best or (works and (not best.works or share > (room :: any)[kind])) then
				(room :: any)[kind] = if works then share else 0
				(troughs :: any)[kind] = { at = above(model:GetPivot().Position, 6), works = works }
			end
		end
		if at.barn then
			aim.floor = freeSpot(at.barn, taken, aim.inBarn)
		end
	end

	local placed, inBag, bagged = 0, 0, nil :: string?
	for _, animal in s.animals do
		if not animal.placed then
			inBag += 1
			bagged = bagged or animal.uid
		end
		if animal.placed and not animal.placed.loose then
			placed += 1
		end
	end
	local bags, ownsWater, ownsFeed = 0, nil :: string?, nil :: string?
	for id, n in s.inventory :: { [string]: number } do
		if Feed.BAGS_BY_ID[id] then
			bags += n
		end
		ownsWater = if n > 0 and Water.TROUGHS_BY_ID[id] then id else ownsWater
		ownsFeed = if n > 0 and Feed.TROUGHS_BY_ID[id] then id else ownsFeed
	end

	local zone = player:GetAttribute("World1Zone")
	local leading = player:GetAttribute("LeadingAnimal")
	if step == "catch" then
		wild = if inWorld1 and not leading then findWild(position) else nil
		if wild then
			local _, size = wild:GetBoundingBox()
			at.wild = above(wild:GetPivot().Position, size.Y + 1)
		end
	end
	local stallId = Steps.STALLS[visited + 1]
	if stallId then
		at.stall = shopSpot(stallId)
	end
	if #s.animals > 0 and placed + inBag == 0 then
		at.loose = looseSpot()
	end
	local upgrades: { Steps.Upgrade } = {}
	for _, line in Steps.UPGRADES do
		local tier = s.upgrades[line.id] + 1
		local info = Upgrades.BY_ID[line.id].tiers[tier]
		if info then
			table.insert(upgrades, { id = line.id, tier = tier, price = info.cost })
		end
	end
	local bag = feedFor(s.animals)
	local tickets = player:GetAttribute("TicketsZone1")
	return {
		counts = {
			speed = (s.levels.speed.level - 1) * 1e9 + s.levels.speed.xp,
			strength = (s.levels.strength.level - 1) * 1e9 + s.levels.strength.xp,
			zone = if type(zone) == "number" and zone >= 1 then 1 else 0,
			animals = #s.animals,
			placed = placed,
			water = water,
			feed = feed,
			poured = poured,
			fed = fed,
			goods = total(s.goods),
			coins = s.coins,
			bags = bags,
			stalls = visited,
			upgrades = total(s.upgrades) - #Upgrades.LINES, -- each line starts at tier 1
		},
		inWorld1 = inWorld1,
		nearMarket = (position - WorldLayout.MARKET_CENTER).Magnitude < MARKET_REACH,
		nearFarm = plotInfo ~= nil and (position - plotInfo.center).Magnitude < FARM_REACH,
		hasFarm = plotInfo ~= nil,
		inBarn = inBarn,
		building = BuildMode.active or AnimalPlacer.active,
		leading = if leading then tostring(leading) else nil,
		inBag = inBag,
		bagged = bagged,
		speedMaxed = s.levels.speed.level >= s.levels.speed.limit,
		strengthMaxed = s.levels.strength.level >= s.levels.strength.limit,
		waterFull = troughs.water ~= nil and troughs.water.works and room.water < 1 - FULL,
		feedFull = troughs.feed ~= nil and troughs.feed.works and room.feed < 1 - FULL,
		upgrades = upgrades,
		picked = picked,
		hasTicket = type(tickets) == "number" and tickets > 0,
		freeTicket = s.freeTicket,
		bucketWater = tonumber(player:GetAttribute("BucketWater")) or 0,
		ticketPrice = (Worlds.zone(1, 1) :: Worlds.Zone).price,
		troughPrice = math.max(Water.TROUGHS[1].price, Feed.TROUGHS[1].price),
		feedPrice = bag.price,
		feedId = bag.id,
		waterTroughId = Water.TROUGHS[1].id,
		feedTroughId = Feed.TROUGHS[1].id,
		waterTrough = troughs.water,
		feedTrough = troughs.feed,
		ownsWaterTrough = ownsWater,
		ownsFeedTrough = ownsFeed,
		harvest = lookAtHarvest(),
		stall = if stallId then { id = stallId, name = keeperOf(stallId) } else nil,
		at = at,
	}, aim
end

local function levelsNow(): Goals.Levels
	local levels = State.current.levels
	return { speed = levels.speed.level, strength = levels.strength.level }
end

-- A round or a chase has the whole screen: nothing shows and nothing moves on. So it is while
-- they name an animal, but for a hint at the button there.
local function busy(): boolean
	return player:GetAttribute("InMinigame") == true or Tips.isOpen() or Training.isPlaying() or Chase.isBusy() or NamingScreen.isOpen()
end

local function hide()
	TutorialCard.hide()
	FingerHint.set(nil)
	Pointer.set(nil)
	Hud.setHint(nil)
	ButtonHint.set(nil)
end

-- On a phone the turning buttons of build mode are where the note is.
local function noteFits(): boolean
	return not (isTouch() and BuildMode.active)
end

function Guide.isRunning(): boolean
	return running or State.current.tutorial.step ~= Tutorial.DONE
end

function Guide.start(who: Player)
	player = who
	local step: string = Tutorial.DONE
	local replay = false
	local fromServer: Tutorial.Saved? = nil
	local began: Steps.Counts? = nil -- the counts when this step began
	local praiseUntil: number? = nil
	local farewellUntil = 0
	-- What the training is for: before a minigame, after it, and after the first catch.
	local why: { note: Goals.Note, left: number, after: boolean, next: Goals.Note? }? = nil
	local toldWhy: string? = nil -- the step it was last told before
	local levelsBefore: Goals.Levels? = nil -- when this step began
	local walked, lastAt = 0, nil :: Vector3? -- seconds of walking around in this step

	local function goTo(to: string)
		step = to
		Tips.step = to
		began, praiseUntil, why = nil, nil, nil
		visited, atStall = 0, 0
		walked, picked = 0, nil
		wild = nil
		if to == Tutorial.DONE then
			farewellUntil = os.clock() + FAREWELL_SECONDS
		end
		task.spawn(function()
			-- Left unsaved, a finished tutorial would be back next time.
			for _ = 1, 4 do
				if step ~= to or Net.request("TutorialStep", { step = to }).ok then
					return
				end
				task.wait(3)
			end
		end)
	end

	-- From this step on, past every one that is done already.
	local function firstToDo(from: string, seen: Steps.Look): string
		local to = from
		while to ~= Tutorial.DONE and Steps.isDone(to, seen, seen.counts, replay) do
			to = Tutorial.after(to)
		end
		return to
	end

	local function showStep(view: Steps.View, praise: boolean)
		if noteFits() then
			TutorialCard.show({
				step = string.format("%d of %d", Tutorial.indexOf(step) or 1, #Tutorial.STEPS),
				text = if praise then "Well done!" else view.text,
				detail = if praise then nil else view.detail,
				choices = if praise then nil else view.choices,
				onPick = function(id)
					picked = id
				end,
				button = if view.again and not praise then "Pick another" else nil,
				onButton = function()
					picked = nil
				end,
			})
		else
			TutorialCard.hide()
		end
		Pointer.set(if praise then nil else view.at, view.label)
		Hud.setHint(if praise then nil else view.button)
	end

	-- The one thing to do now: a button on the screen that is open, or else a key at the marker,
	-- or else the way there.
	local function showNext(seen: Steps.Look, aim: Hands.Aim, praise: boolean)
		local view = Steps.view(step, seen)
		local press = Hands.next(view.want, aim)
		ButtonHint.set(if press and not praise then press.button else nil, if press then press.text else nil)
		if press then
			view = { text = press.text, at = press.at, label = press.label }
		else
			view = atPrompt(view) or view
		end
		showStep(view, praise)
	end

	-- What they gained by doing this step, and what more of it brings.
	local function tellAfter(seen: Steps.Look, start: Steps.Counts)
		local stat = TRAINS[step] :: Goals.Stat?
		local note, next = nil, nil
		if stat and (seen.counts :: any)[stat] > (start :: any)[stat] then
			local levels = levelsNow()
			note = Goals.after(stat, levels, if levelsBefore then (levels :: any)[stat] - (levelsBefore :: any)[stat] else 0)
		elseif step == "catch" and seen.counts.animals > start.animals then
			local newest = State.current.animals[#State.current.animals]
			note = Goals.caught(AnimalInfo.speciesOf(newest.variant), levelsNow())
			next = Goals.special(newest.variant)
		elseif step == "sell" and seen.counts.coins > start.coins and #State.current.animals > 0 then
			note = Goals.orders(State.current.animals[1].variant)
		end
		why = if note then { note = note, left = WHY_SECONDS, after = true, next = next } else nil
	end

	local function endWhy()
		local next = (why :: any).next
		why = if next then { note = next, left = WHY_SECONDS, after = true } else nil
	end

	-- Shows it until they press OK. The cards of the minigame itself go first.
	local function showWhy(dt: number, aim: Hands.Aim)
		local this = why :: any
		if Training.hasCard() then
			if not this.after then
				why = nil -- they are at the sign-up already
				return
			end
			local press = Hands.next(nil, aim)
			TutorialCard.hide()
			Pointer.set(nil)
			Hud.setHint(nil)
			ButtonHint.set(if press then press.button else nil, if press then press.text else nil)
			return
		end
		-- What they sold it in is still open, over the note.
		local open = if step == "sell" then Hands.next(nil, aim) else nil
		if open then
			TutorialCard.hide()
			ButtonHint.set(open.button, open.text)
			return
		end
		this.left -= dt
		if this.left <= 0 or not noteFits() then
			endWhy()
			return
		end
		Pointer.set(nil)
		Hud.setHint(nil)
		ButtonHint.set(nil)
		TutorialCard.show({
			step = string.format("%d of %d", Tutorial.indexOf(step) or 1, #Tutorial.STEPS),
			text = this.note.text,
			detail = this.note.detail,
			animals = this.note.animals,
			button = "OK",
			onButton = function()
				if why == this then
					endWhy()
					TutorialCard.hide()
				end
			end,
		})
	end

	-- What comes before the first step. A new player is asked whether they need the basics.
	local function tickBefore(dt: number)
		if busy() then
			PlayedBefore.close()
			hide()
		elseif step == Tutorial.ASK then
			hide()
			PlayedBefore.ask(function(yes)
				if step == Tutorial.ASK then
					goTo(if yes then Tutorial.STEPS[1] else Tutorial.BASICS)
				end
			end)
		else
			local view = Basics.look(player, dt)
			if not view then
				hide()
				goTo(Tutorial.STEPS[1])
				return
			end
			TutorialCard.show({ step = view.step, text = view.text, detail = view.detail, picture = view.picture })
			FingerHint.set(view.finger)
			Pointer.set(view.at, view.label)
			Hud.setHint(view.hint)
			ButtonHint.set(view.button, view.buttonText)
		end
	end

	-- One look at the game. False when the tutorial is over.
	local function tick(dt: number): boolean
		local now = os.clock()
		if step == Tutorial.DONE then
			if now >= farewellUntil then
				hide()
				return false
			end
			if busy() then
				hide()
			else
				Pointer.set(nil)
				Hud.setHint(nil)
				ButtonHint.set(nil)
				local note = Goals.farewell(levelsNow())
				TutorialCard.show({
					text = note.text,
					detail = note.detail,
					animals = note.animals,
					button = "Got it",
					onButton = function()
						farewellUntil = 0
					end,
				})
			end
			return true
		end
		if step == Tutorial.ASK or step == Tutorial.BASICS then
			tickBefore(dt)
			return true
		end
		watchPouring()
		local seen, aim
		if not busy() then
			seen, aim = look(step)
		end
		if not seen then
			hide()
			local naming = if NamingScreen.isOpen() then Hands.naming() else nil
			if naming then
				ButtonHint.set(naming.button, naming.text)
			end
			return true
		end
		if step == "market" and seen.stall and not seen.inWorld1 then
			local spot = seen.at.stall :: Vector3
			local character = player.Character :: Model
			local near = ((character:GetPivot().Position - spot) * Vector3.new(1, 0, 1)).Magnitude < STALL_REACH
			atStall = if near then atStall + dt else 0
			if atStall >= STALL_SECONDS then
				visited, atStall = visited + 1, 0
			end
		end
		if not began then
			local to = firstToDo(step, seen)
			if to ~= step then
				goTo(to)
				return true
			end
			levelsBefore = levelsNow()
			local stat = TRAINS[step] :: Goals.Stat?
			if stat and toldWhy ~= step then
				toldWhy = step
				why = { note = Goals.before(stat, levelsNow()), left = WHY_SECONDS, after = false }
			end
		end
		local here = (player.Character :: Model):GetPivot().Position
		if lastAt and (here - lastAt).Magnitude > WALKED then
			walked += dt
		end
		lastAt = here
		local start = began or table.clone(seen.counts)
		began = start
		Steps.lower(start, seen.counts)
		if not praiseUntil and (walked >= GIVE_UP_SECONDS or Steps.isDone(step, seen, start, replay)) then
			praiseUntil = now + PRAISE_SECONDS
			tellAfter(seen, start)
			if why then
				praiseUntil = now -- that is praise enough
			end
		end
		if why then
			showWhy(dt, aim)
			return true
		end
		local praise = praiseUntil ~= nil
		if praiseUntil and now >= praiseUntil then
			goTo(firstToDo(Tutorial.after(step), seen))
			return true
		end
		showNext(seen, aim, praise)
		return true
	end

	local function run()
		if running then
			return
		end
		running = true
		task.spawn(function()
			local last = os.clock()
			while true do
				local now = os.clock()
				local ok, more = pcall(tick, now - last)
				last = now
				if not ok then
					warn("[Farmerville] The tutorial stopped:", more)
					hide()
				end
				if not ok or not more then
					break
				end
				task.wait(LOOK_SECONDS)
			end
			running = false
		end)
	end

	-- The server's word counts when it changes: at the start, and when an admin replays it.
	local function refresh()
		local saved = State.current.tutorial
		if not State.received or (fromServer and fromServer.step == saved.step and fromServer.replay == saved.replay) then
			return
		end
		local first = fromServer == nil
		fromServer = saved
		local replayed = saved.replay == true and saved.step == Tutorial.ASK
		if (first or replayed) and saved.step ~= Tutorial.DONE then
			step, replay = saved.step, saved.replay == true
			Tips.begin(step)
			Basics.stop()
			PlayedBefore.close()
			began, praiseUntil, why, toldWhy = nil, nil, nil, nil
			visited, atStall = 0, 0
			walked, picked = 0, nil
			run()
		end
	end
	State.Changed:Connect(refresh)
	refresh()
end

return Guide
