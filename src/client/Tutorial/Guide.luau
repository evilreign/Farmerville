--!strict
-- The tutorial (docs/TUTORIAL.md): looks at what the player has and
-- where they are, shows the step they are at, and goes on when they have done it.
--   Guide.start(player)   once, from App, after the HUD
--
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
local Hud = require(script.Parent.Parent.UI.Hud)
local NamingScreen = require(script.Parent.Parent.UI.NamingScreen)
local TutorialCard = require(script.Parent.Parent.UI.TutorialCard)
local Pointer = require(script.Parent.Pointer)
local Steps = require(script.Parent.Steps)

local Guide = {}

local LOOK_SECONDS = 0.25
local PRAISE_SECONDS = 1.8 -- "Well done!" between two steps
local FAREWELL_SECONDS = 25
local MARKET_REACH = 260 -- studs from the middle of the market that count as near: both training grounds too
local FARM_REACH = 190 -- from the middle of your farm
local STALL_REACH, STALL_SECONDS = 18, 2.5 -- how close, and how long, counts as visiting a stall
local KEEP_WILD = 40 -- studs another wild animal has to be nearer by before the marker moves over
local FULL = 0.9 -- a trough this full has no room worth pouring into
-- Nobody can skip, so a step that somehow can't be done ends by itself: after this many
-- seconds of walking around in it, rounds and standing still not counted.
local GIVE_UP_SECONDS = 10 * 60
local WALKED = 0.5 -- studs between two looks
local TOO_STRONG = 40 -- studs that every level an animal is above you counts for

local player: Player
local wild: Model? = nil
local visited, atStall = 0, 0 -- stalls, seconds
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

-- The middle of the barn, and whether a point is inside it.
local function lookAtBarn(plot: Model, plotCF: CFrame, position: Vector3): (Vector3?, boolean)
	local model = plot:FindFirstChild("Barn")
	local tier = model and Progression.BARN_TIERS[model:GetAttribute("BarnTier") :: number]
	if not model or not model:IsA("Model") or not tier then
		return nil, false
	end
	local rel = plotCF:ToObjectSpace(model:GetPivot())
	local barn = { x = rel.X, z = rel.Z, yaw = math.atan2(-rel.LookVector.X, -rel.LookVector.Z) }
	local middle = BarnPen.centre(barn, tier)
	local p = plotCF:PointToObjectSpace(position)
	return plotCF:PointToWorldSpace(Vector3.new(middle.X, 8, middle.Y)), BarnPen.contains(barn, tier, p.X, p.Z)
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

-- Everything Steps.luau wants to know. nil while the player has no body.
local function look(step: string): Steps.Look?
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not root or not root:IsA("BasePart") then
		return nil
	end
	local s = State.current
	local position = root.Position
	local inWorld1 = World1Layout.contains(position)
	local plotInfo, plot = State.plotInfo(), State.plotModel()

	local at: { [string]: Vector3? } = table.clone(SPOTS) :: any
	at.water, at.feed = shopSpot("water"), shopSpot("feed")
	local water, feed = 0, 0
	local troughs: { water: Steps.Trough?, feed: Steps.Trough? } = {}
	local room = { water = 0, feed = 0 } -- in the emptiest one that works, as a share of it
	local inBarn = false
	if plot and plotInfo then
		at.barn, inBarn = lookAtBarn(plot, plotInfo.cframe, position)
		local well = plot:FindFirstChild("WellSpot", true)
		at.well = if well and well:IsA("BasePart") then above(well.Position, 7) else at.barn
		local folder = plot:FindFirstChild("Items")
		local items: { Instance } = if folder then folder:GetChildren() else {}
		for _, model in items do
			local id = tostring(model:GetAttribute("ItemId"))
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
	end

	local placed, inBag = 0, 0
	for _, animal in s.animals do
		if not animal.placed then
			inBag += 1
		end
		if animal.placed and not animal.placed.loose then
			placed += 1
		end
	end
	local bags, ownsWater, ownsFeed = 0, false, false
	for id, n in s.inventory :: { [string]: number } do
		if Feed.BAGS_BY_ID[id] then
			bags += n
		end
		ownsWater = ownsWater or Water.TROUGHS_BY_ID[id] ~= nil
		ownsFeed = ownsFeed or Feed.TROUGHS_BY_ID[id] ~= nil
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
		},
		inWorld1 = inWorld1,
		nearMarket = (position - WorldLayout.MARKET_CENTER).Magnitude < MARKET_REACH,
		nearFarm = plotInfo ~= nil and (position - plotInfo.center).Magnitude < FARM_REACH,
		hasFarm = plotInfo ~= nil,
		inBarn = inBarn,
		building = BuildMode.active or AnimalPlacer.active,
		leading = if leading then tostring(leading) else nil,
		inBag = inBag,
		speedMaxed = s.levels.speed.level >= s.levels.speed.limit,
		strengthMaxed = s.levels.strength.level >= s.levels.strength.limit,
		waterFull = troughs.water ~= nil and troughs.water.works and room.water < 1 - FULL,
		feedFull = troughs.feed ~= nil and troughs.feed.works and room.feed < 1 - FULL,
		hasTicket = type(tickets) == "number" and tickets > 0,
		freeTicket = s.freeTicket,
		bucketWater = tonumber(player:GetAttribute("BucketWater")) or 0,
		ticketPrice = (Worlds.zone(1, 1) :: Worlds.Zone).price,
		troughPrice = math.max(Water.TROUGHS[1].price, Feed.TROUGHS[1].price),
		feedPrice = bag.price,
		feedName = bag.name,
		waterTrough = troughs.water,
		feedTrough = troughs.feed,
		ownsWaterTrough = ownsWater,
		ownsFeedTrough = ownsFeed,
		harvest = lookAtHarvest(),
		stall = if stallId then { id = stallId, name = keeperOf(stallId) } else nil,
		at = at,
	}
end

-- A round, a chase or a naming box has the whole screen: nothing shows and nothing moves on.
local function busy(): boolean
	return player:GetAttribute("InMinigame") == true or Training.isActive() or Chase.isBusy() or NamingScreen.isOpen()
end

local function hide()
	TutorialCard.hide()
	Pointer.set(nil)
	Hud.setHint(nil)
end

-- On a phone the turning buttons of build mode are where the note is.
local function noteFits(): boolean
	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	return not (touch and BuildMode.active)
end

function Guide.start(who: Player)
	player = who
	local step: string = Tutorial.DONE
	local replay = false
	local fromServer: Tutorial.Saved? = nil
	local began: Steps.Counts? = nil -- the counts when this step began
	local praiseUntil: number? = nil
	local farewellUntil = 0
	local running = false
	local walked, lastAt = 0, nil :: Vector3? -- seconds of walking around in this step

	local function goTo(to: string)
		step = to
		began, praiseUntil = nil, nil
		visited, atStall = 0, 0
		walked = 0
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
				step = string.format("Step %d of %d", Tutorial.indexOf(step) or 1, #Tutorial.STEPS),
				title = if praise then "Well done!" else view.title,
				text = if praise then "On to the next one." else view.text,
			})
		else
			TutorialCard.hide()
		end
		Pointer.set(if praise then nil else view.at, view.label)
		Hud.setHint(if praise then nil else view.button)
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
				TutorialCard.show({
					title = "You're a farmer now!",
					text = "Keep training, catch stronger animals in the next zones, and grow your farm. Bubbles over your animals show when they're hungry or thirsty.",
					button = "Got it",
					onButton = function()
						farewellUntil = 0
					end,
				})
			end
			return true
		end
		watchPouring()
		local seen = if busy() then nil else look(step)
		if not seen then
			hide()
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
		end
		local praise = praiseUntil ~= nil
		if praiseUntil and now >= praiseUntil then
			goTo(firstToDo(Tutorial.after(step), seen))
			return true
		end
		showStep(Steps.view(step, seen), praise)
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
		local replayed = saved.replay == true and saved.step == Tutorial.STEPS[1]
		if (first or replayed) and saved.step ~= Tutorial.DONE then
			step, replay = saved.step, saved.replay == true
			began, praiseUntil = nil, nil
			visited, atStall = 0, 0
			walked = 0
			run()
		end
	end
	State.Changed:Connect(refresh)
	refresh()
end

return Guide
