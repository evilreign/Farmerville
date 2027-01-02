-- FeedService: the bag of feed in a player's hands, and the feed in troughs.
--
--   * A bag is held in both hands: right after buying one, from the inventory
--     (HoldFeed), or by pressing E at an empty-handed food trough.
--   * Holding E at your own food trough tears the top off a new bag, then tips it
--     and pours it out slowly. What is left in an opened bag is kept.
--   * A trough remembers its feed: the first one poured into it, or the last one the player
--     took out themselves for it. E pours that one, whatever bag they happen to carry (one
--     they just bought, or from the trough before). Without it, the nearest plainer one
--     (Feed.nearestOwned); that doesn't change what the trough remembers.
--   * A trough only works inside a closed fence or the barn (PlotService.penAt).
--
--   FeedService.hold(player, bagId, chosen?) -> boolean   into their hands, if they have one
--
-- For animals (see WaterService, which has the same two):
--   FeedService.troughs(player) -> { { uid, x, z, y, yaw, sizeX, sizeZ, feed, capacity, penKey? } }
--   FeedService.eat(player, uid, tier, amount) -> units really eaten
--
-- Request: HoldFeed { itemId? }   without an id, puts the bag away
--
-- Saved as rec.feed and rec.lastFeed (the bag id it remembers) on the placed trough, and
-- data.inventory with data.feedOpen
-- for the bags (Shared/Config/Feed.luau). The client goes by these attributes:
--   trough model  Feed, FeedCapacity, FeedMix, TroughActive
--   Player        FeedBag (id, nil without one), FeedLeft,
--                 FeedAction "Tear", "Pour" or "PourHigh" while it happens (client/FeedBag.luau)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local Feed = require(Shared.Config.Feed)
local Water = require(Shared.Config.Water)
local FeedBag = require(Shared.Models.FeedBag)
local FeedGrip = require(Shared.Models.FeedGrip)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local PlotService = require(script.Parent.PlotService)

local FeedService = {}

-- Called with the player and the trough's uid after some feed was poured into it.
FeedService.fillHandlers = {} :: { (any, string) -> () }

local REACH_SLACK = 4 -- extra studs allowed while a hold is running
local MIN_HOLD = 0.25
local HOLD_GRACE = 2 -- seconds past the ring filling up before a hold is dropped

-- A hold in progress. At most one per player.
type Hold = {
	uid: string,
	prompt: ProximityPrompt,
	bag: Feed.Bag,
	elapsed: number,
	duration: number,
	ripAt: number?, -- a sealed bag is opened then
	pourAt: number,
	remember: boolean, -- the trough goes on with this feed from now on
	pour: string, -- the FeedAction for it: tall troughs need the bag held higher
}
local holds: { [any]: Hold } = {}

-- The bag each player had in their hands last.
local lastBag: { [any]: string } = {}

-------------------------------------------------------------------------------
-- Lookups
-------------------------------------------------------------------------------
local function plotState(player: any): any?
	local id = PlotService.getPlotId(player)
	return if id then PlotService.getPlotState(id) else nil
end

local function troughOf(player: any, uid: string): (any?, Model?, Water.Trough?)
	local state = plotState(player)
	local rec = state and state.records[uid]
	local info = rec and Feed.TROUGHS_BY_ID[rec.id]
	if not info then
		return nil, nil, nil
	end
	return rec, state.models[uid], info
end

local function penKeyOf(player: any, rec: any): string?
	local pen = PlotService.penAt(player, rec.x, rec.z, (rec.y or 0) >= 5) -- that high it is on the barn's loft
	return if pen then pen.key else nil
end

local function owned(data: any, id: string): number
	return data.inventory[id] or 0
end

-- What is in the bag they would pour from next.
local function leftIn(data: any, bag: Feed.Bag): number
	return if owned(data, bag.id) > 0 then data.feedOpen[bag.id] or bag.units else 0
end

local function findTool(player: any): Tool?
	for _, place in { player.Character or false, player:FindFirstChildOfClass("Backpack") or false } do
		if place then
			for _, child in (place :: Instance):GetChildren() do
				if child:IsA("Tool") and child:GetAttribute("FV_FeedBag") then
					return child
				end
			end
		end
	end
	return nil
end

-- On a bag's Tool. CHOSEN: they took it out themselves, so the next trough gets this feed.
-- PUT_AWAY: it is on the hotbar; the client takes it out again without asking the server.
local CHOSEN, PUT_AWAY = "FV_Chosen", "FV_PutAway"

-- The bag E at this trough pours from: the one they chose, else what the trough remembers,
-- else the one they have out or had last. True as well if the trough is to remember it.
local function nextBag(player: any, data: any, rec: any): (Feed.Bag?, boolean)
	local tool = findTool(player)
	local inHand = if tool then tool:GetAttribute("FV_FeedBag") :: string else nil
	if tool and inHand and tool:GetAttribute(CHOSEN) and owned(data, inHand) > 0 then
		return Feed.BAGS_BY_ID[inHand], true
	end
	local wanted = rec.lastFeed or inHand or lastBag[player]
	return Feed.nearestOwned(data.inventory, Feed.BAGS_BY_ID[wanted :: any] or Feed.BAGS[1]), rec.lastFeed == nil
end

-------------------------------------------------------------------------------
-- What players see
-------------------------------------------------------------------------------
local function showFeed(model: Model, info: Water.Trough, mix: Feed.Mix?)
	local names = {}
	for _, bag in Feed.BAGS do
		local n = if mix then mix[bag.id] or 0 else 0
		if n >= 0.5 then
			table.insert(names, string.format("%s %d", bag.rarity, math.floor(n + 0.5)))
		end
	end
	model:SetAttribute("Feed", Feed.total(mix))
	model:SetAttribute("FeedCapacity", info.capacity)
	model:SetAttribute("FeedMix", table.concat(names, " · "))
	FeedBag.showPile(model, info, mix)
end

local function showBag(player: any, data: any)
	local tool = findTool(player)
	local id = tool and tool:GetAttribute("FV_FeedBag")
	player:SetAttribute("FeedLeft", if id then leftIn(data, Feed.BAGS_BY_ID[id :: string]) else nil)
	player:SetAttribute("FeedBag", id)
end

local function putAway(player: any)
	local tool = findTool(player)
	while tool do
		tool:Destroy()
		tool = findTool(player)
	end
	player:SetAttribute("FeedBag", nil)
	player:SetAttribute("FeedLeft", nil)
end

-------------------------------------------------------------------------------
-- Holding a bag
-------------------------------------------------------------------------------
local refreshPrompts, startHold, finishHold

local function watchTool(player: any, tool: Tool)
	tool.Unequipped:Connect(function()
		tool:SetAttribute(CHOSEN, nil)
		tool:SetAttribute(PUT_AWAY, true)
		refreshPrompts(player)
	end)
	tool.Equipped:Connect(function()
		if tool:GetAttribute(PUT_AWAY) then
			tool:SetAttribute(PUT_AWAY, nil)
			tool:SetAttribute(CHOSEN, true)
			refreshPrompts(player)
		end
	end)
end

-- Into the player's hands: the bag they have out already, or a new one.
local function bringBag(player: any, data: any, bag: Feed.Bag): Tool?
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local backpack = player:FindFirstChildOfClass("Backpack")
	if not humanoid or humanoid.Health <= 0 or not backpack then
		return nil
	end
	local tool = findTool(player)
	if not tool or tool:GetAttribute("FV_FeedBag") ~= bag.id then
		putAway(player)
		tool = FeedBag.tool(bag, data.feedOpen[bag.id] ~= nil, FeedGrip.scale(character))
		FeedBag.fit(tool, character)
		watchTool(player, tool :: Tool)
		tool.Parent = backpack
	end
	(tool :: Tool):SetAttribute(PUT_AWAY, nil)
	if (tool :: Tool).Parent ~= character then
		humanoid:EquipTool(tool)
	end
	lastBag[player] = bag.id
	showBag(player, data)
	return tool
end

-- chosen: they picked this bag to pour, so the next trough gets it. Not so for one just bought.
function FeedService.hold(player: any, bagId: string, chosen: boolean?): boolean
	local data = PlayerData.get(player)
	local bag = Feed.BAGS_BY_ID[bagId]
	if not data or not bag or owned(data, bagId) < 1 or holds[player] then
		return false
	end
	local tool = bringBag(player, data, bag)
	if tool and chosen then
		tool:SetAttribute(CHOSEN, true)
	end
	refreshPrompts(player)
	return tool ~= nil
end

-------------------------------------------------------------------------------
-- Prompts
-------------------------------------------------------------------------------
local function ensurePrompt(player: any, parent: BasePart, reach: number, uid: string): ProximityPrompt
	local existing = parent:FindFirstChild("FeedPrompt") :: ProximityPrompt?
	if existing then
		return existing
	end
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "FeedPrompt"
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = reach
	prompt:SetAttribute("OwnerUserId", player.UserId)
	prompt:AddTag(Water.PROMPT_TAG) -- the client hides other players' ones
	prompt.PromptButtonHoldBegan:Connect(function(who)
		if who == player then
			startHold(player, uid, prompt)
		end
	end)
	prompt.PromptButtonHoldEnded:Connect(function(who)
		if who == player then
			finishHold(player, false)
		end
	end)
	prompt.Triggered:Connect(function(who)
		if who == player then
			finishHold(player, true)
		end
	end)
	prompt.Parent = parent
	return prompt
end

-- When the feed starts to run in a hold that begins now.
local function pourStart(data: any, bag: Feed.Bag): number
	return Feed.TILT_SECONDS + if data.feedOpen[bag.id] then 0 else Feed.TEAR_SECONDS
end

-- Sets every prompt's text, hold time and whether it shows: the ring fills in
-- exactly the time the feed needs. Left alone during a hold, because changing a
-- prompt then would cancel it.
function refreshPrompts(player: any)
	local state = plotState(player)
	local data = PlayerData.get(player)
	if not state or not data or holds[player] then
		return
	end
	for uid, rec in state.records do
		local info = Feed.TROUGHS_BY_ID[rec.id]
		local model = state.models[uid]
		local root = model and model.PrimaryPart
		if info and root then
			local bag = nextBag(player, data, rec)
			local prompt = ensurePrompt(player, root, info.size.X / 2 + Feed.TROUGH_REACH, uid)
			local amount = if bag then math.min(leftIn(data, bag), info.capacity - Feed.total(rec.feed)) else 0
			prompt.ObjectText = info.name
			prompt.Enabled = amount > 1e-3 and model:GetAttribute("TroughActive") == true
			if bag then
				prompt.ActionText = "Pour " .. bag.name
				prompt.HoldDuration = math.max(pourStart(data, bag) + amount / (bag.units / Feed.POUR_SECONDS), MIN_HOLD)
			end
		end
	end
end

-- Runs after anything on the plot changes.
local function refreshPlot(player: any)
	local state = plotState(player)
	if not state then
		return
	end
	for uid, rec in state.records do
		local info = Feed.TROUGHS_BY_ID[rec.id]
		local model = state.models[uid]
		if info and model then
			model:SetAttribute("TroughActive", penKeyOf(player, rec) ~= nil)
			showFeed(model, info, rec.feed)
		end
	end
	refreshPrompts(player)
end
FeedService.refresh = refreshPlot

-------------------------------------------------------------------------------
-- Tearing and pouring
-------------------------------------------------------------------------------
local function setAction(player: any, action: string?)
	if player:GetAttribute("FeedAction") ~= action then
		player:SetAttribute("FeedAction", action)
		local tool = findTool(player)
		if tool and tool.Parent == player.Character and action ~= "Tear" then
			FeedBag.regrip(tool, player.Character, action :: any)
		end
	end
end

-- Bags came or went without being bought or poured (a trade): one that is no longer theirs
-- leaves their hands.
function FeedService.bagsChanged(player: any)
	local data = PlayerData.get(player)
	if data and holds[player] and owned(data, holds[player].bag.id) < 1 then
		holds[player] = nil -- it was about to be poured
		setAction(player, nil)
	end
	local tool = findTool(player)
	if data and tool and owned(data, tool:GetAttribute("FV_FeedBag") :: string) < 1 then
		putAway(player)
	end
	refreshPrompts(player)
end

local function openBag(player: any, data: any, bag: Feed.Bag)
	if data.feedOpen[bag.id] == nil then
		data.feedOpen[bag.id] = bag.units
		PlayerData.markDirty(player)
	end
	local tool = findTool(player)
	if tool and player.Character then
		FeedBag.rip(tool, player.Character)
	end
end

-- Pours up to `seconds` worth. False when nothing more can go in.
local function pour(player: any, data: any, hold: Hold, seconds: number): boolean
	local bag = hold.bag
	local rec, model, info = troughOf(player, hold.uid)
	if not rec or not model or not info or not penKeyOf(player, rec) or not data.feedOpen[bag.id] then
		return false
	end
	local left = leftIn(data, bag)
	local amount = math.min(bag.units / Feed.POUR_SECONDS * seconds, left, info.capacity - Feed.total(rec.feed))
	if amount <= 0 then
		return false
	end
	local mix: Feed.Mix = rec.feed or {}
	mix[bag.id] = (mix[bag.id] or 0) + amount
	rec.feed = mix
	if hold.remember then
		rec.lastFeed = bag.id
		local tool = findTool(player)
		if tool then
			tool:SetAttribute(CHOSEN, nil) -- the next trough gets its own feed again
		end
	end
	if left - amount > 1e-6 then
		data.feedOpen[bag.id] = left - amount
	else
		-- Empty: throw the bag away.
		data.feedOpen[bag.id] = nil
		local count = owned(data, bag.id) - 1
		data.inventory[bag.id] = if count > 0 then count else nil
		putAway(player)
	end
	showFeed(model, info, mix)
	showBag(player, data)
	PlayerData.markDirty(player)
	return true
end

-- Moves a hold on by `dt` seconds: first the tear, then the feed.
local function advance(player: any, hold: Hold, dt: number)
	local data = PlayerData.get(player)
	if not data then
		return
	end
	local before = hold.elapsed
	hold.elapsed += dt
	local now = hold.elapsed
	if hold.ripAt and now >= hold.ripAt then
		hold.ripAt = nil
		openBag(player, data, hold.bag)
	end
	local seconds = now - math.max(before, hold.pourAt)
	local running = false
	if seconds > 0 then
		running = pour(player, data, hold, seconds)
	end
	if now >= hold.pourAt - Feed.TILT_SECONDS then
		setAction(player, hold.pour)
	end
	local tool = findTool(player)
	if tool then
		FeedBag.pour(tool, running)
	end
end

local function withinReach(player: any, prompt: ProximityPrompt): boolean
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local part = prompt.Parent
	if not root or not part or not part:IsA("BasePart") then
		return false
	end
	return (root.Position - part.Position).Magnitude <= prompt.MaxActivationDistance + REACH_SLACK
end

function startHold(player: any, uid: string, prompt: ProximityPrompt)
	local data = PlayerData.get(player)
	if holds[player] or not data or not withinReach(player, prompt) then
		return
	end
	local rec, _, info = troughOf(player, uid)
	if not rec or not info then
		return
	end
	local bag, remember = nextBag(player, data, rec)
	if not bag or not bringBag(player, data, bag) then
		return
	end
	local sealed = data.feedOpen[bag.id] == nil
	local pourAction = FeedGrip.pourAt(player.Character, info.size.Y)
	holds[player] = {
		uid = uid,
		prompt = prompt,
		bag = bag,
		elapsed = 0,
		duration = prompt.HoldDuration,
		ripAt = if sealed then Feed.RIP_AT else nil,
		pourAt = pourStart(data, bag),
		remember = remember,
		pour = pourAction,
	}
	setAction(player, if sealed then "Tear" else pourAction)
end

-- completed: the prompt's ring filled up, so top up what the last frames missed.
function finishHold(player: any, completed: boolean)
	local hold = holds[player]
	if not hold then
		return
	end
	-- The two "let go" signals can arrive in either order.
	if completed or hold.elapsed >= hold.duration - 0.5 then
		advance(player, hold, 0.5)
	end
	holds[player] = nil
	setAction(player, nil)
	local data = PlayerData.get(player)
	local tool = findTool(player)
	if tool then
		FeedBag.pour(tool, false)
	elseif data then
		-- That one is empty: on to the next of its kind, or a plainer one.
		local rec = troughOf(player, hold.uid)
		local bag = if rec then nextBag(player, data, rec) else nil
		if bag and bag.tier <= hold.bag.tier then
			bringBag(player, data, bag)
		end
	end
	refreshPrompts(player)
	Net.pushState(player)
	for _, handler in FeedService.fillHandlers do
		handler(player, hold.uid)
	end
end

function FeedService.step(dt: number)
	for player, hold in holds do
		if hold.elapsed + dt > hold.duration + HOLD_GRACE or not withinReach(player, hold.prompt) then
			finishHold(player, false)
		else
			local tool = findTool(player)
			if tool and tool.Parent ~= player.Character then
				finishHold(player, false) -- they put the bag away
			else
				advance(player, hold, dt)
			end
		end
	end
end

-------------------------------------------------------------------------------
-- For animals
-------------------------------------------------------------------------------
function FeedService.troughs(player: any): { any }
	local out = {}
	local state = plotState(player)
	if not state then
		return out
	end
	for uid, rec in state.records do
		local info = Feed.TROUGHS_BY_ID[rec.id]
		if info then
			table.insert(out, {
				uid = uid,
				x = rec.x,
				z = rec.z,
				y = rec.y or 0, -- plot-local height: 5 or more is a barn loft
				yaw = rec.yaw,
				sizeX = info.size.X,
				sizeZ = info.size.Z,
				sizeY = info.size.Y, -- the rim height
				feed = rec.feed,
				capacity = info.capacity,
				penKey = penKeyOf(player, rec),
			})
		end
	end
	return out
end

-- A whole herd eats from one trough at the same time, so it is drawn again a few times a
-- second and not for every bite.
local SHOW_EVERY = 0.25
local showing: { [any]: boolean } = setmetatable({}, { __mode = "k" }) :: any -- by record
local function showSoon(player: any, uid: string)
	local rec = troughOf(player, uid)
	if showing[rec] then
		return
	end
	showing[rec] = true
	task.delay(SHOW_EVERY, function()
		showing[rec] = nil
		local now, model, info = troughOf(player, uid)
		if now == rec and model and info then
			showFeed(model, info, rec.feed)
			refreshPrompts(player)
		end
	end)
end

function FeedService.eat(player: any, uid: string, tier: number, amount: number): number
	local rec, model, info = troughOf(player, uid)
	if not rec or not model or not info or not rec.feed or not (amount > 0) or not penKeyOf(player, rec) then
		return 0
	end
	local eaten = Feed.take(rec.feed, tier, amount)
	if eaten > 0 then
		if not next(rec.feed) then
			rec.feed = nil
		end
		PlayerData.markDirty(player)
		showSoon(player, uid)
	end
	return eaten
end

-------------------------------------------------------------------------------
-- Lifecycle
-------------------------------------------------------------------------------
local function watchCharacter(player: Player)
	player.CharacterAdded:Connect(function()
		finishHold(player, false)
		putAway(player) -- a respawn empties the hands; the bag is still in the inventory
		refreshPrompts(player)
	end)
end

-- Call before players are added, so the first LayoutChanged isn't missed.
function FeedService.start()
	local watched: { [Player]: boolean } = {}
	PlotService.LayoutChanged.Event:Connect(function(player)
		if not watched[player] then
			watched[player] = true
			watchCharacter(player)
		end
		refreshPlot(player)
	end)
	Players.PlayerRemoving:Connect(function(player)
		holds[player] = nil
		lastBag[player] = nil
		watched[player] = nil
	end)
	RunService.Heartbeat:Connect(FeedService.step)
	Net.register("HoldFeed", function(player, payload)
		if payload.itemId == nil then
			finishHold(player, false)
			putAway(player)
			refreshPrompts(player)
			return { ok = true, noStateChange = true }
		end
		local id = Net.check.string(payload.itemId)
		if not id or not FeedService.hold(player, id, true) then
			return Net.fail("You can't hold that right now.")
		end
		return { ok = true, noStateChange = true }
	end)
end

return FeedService
