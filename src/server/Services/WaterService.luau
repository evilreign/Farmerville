-- WaterService: the well, the player's bucket, and the water in troughs.
--
--   * Holding E at your own well brings out your bucket and fills it slowly.
--     A better well (data.upgrades.well) gives more water at a time. A second
--     prompt there opens the sign that sells it (client App.luau).
--   * Holding E at your own trough pours the bucket into it. At another player's trough it
--     does the same, through a prompt of its own (HelpPrompt), because its hold time goes by
--     the helper's bucket: each helper's client sets that (client UI/WaterUI.luau).
--   * With an empty bucket the same E at a trough only takes the bucket out.
--   * A trough only works inside a closed fence (PlotService.penAt).
--
-- For animals:
--   WaterService.troughs(player) -> { { uid, x, z, yaw, sizeX, sizeZ, water,
--       capacity, penKey? } }   plot-local; penKey is nil when not fenced in
--   WaterService.drink(player, uid, amount) -> units really taken (0 when the
--       trough is empty, gone or not fenced in)
--
-- Water is saved as rec.water on the placed trough and data.bucket on the
-- player. What the client shows comes from attributes:
--   trough model  Water, WaterCapacity, TroughActive
--   Player        BucketWater, BucketCapacity (0 until the bucket is out)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local Water = require(Shared.Config.Water)
local Build = require(Shared.Util.Build)
local Bucket = require(Shared.Models.Bucket)
local Well = require(Shared.Models.Well)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local PlotService = require(script.Parent.PlotService)

local WaterService = {}

-- Called with the trough's owner and its uid after water was poured into it.
WaterService.fillHandlers = {} :: { (any, string) -> () }

local SURFACE_COLOR = Color3.fromRGB(92, 170, 196)
local REACH_SLACK = 4 -- extra studs allowed while a hold is running
local HOLD_GRACE = 2 -- seconds past the ring filling up before a hold is dropped

-- A hold in progress. At most one per player.
type Hold = {
	kind: "well" | "trough",
	owner: any, -- whose well or trough it is
	uid: string?,
	prompt: ProximityPrompt,
	elapsed: number,
	limit: number, -- gives up if the release never arrives
	poured: boolean?, -- some water went into the trough
}
local holds: { [any]: Hold } = {}

-------------------------------------------------------------------------------
-- Lookups
-------------------------------------------------------------------------------
local function plotState(player: any): any?
	local id = PlotService.getPlotId(player)
	return if id then PlotService.getPlotState(id) else nil
end

-- The placed trough `uid` on the player's plot: its record, model and config.
local function troughOf(player: any, uid: string): (any?, Model?, Water.Trough?)
	local state = plotState(player)
	local rec = state and state.records[uid]
	local info = rec and Water.TROUGHS_BY_ID[rec.id]
	if not info then
		return nil, nil, nil
	end
	return rec, state.models[uid], info
end

local function penKeyOf(player: any, rec: any): string?
	local pen = PlotService.penAt(player, rec.x, rec.z, (rec.y or 0) >= 5) -- that high it is on the barn's loft
	return if pen then pen.key else nil
end

local function bucketInfo(data: any): Water.Bucket
	return Water.BUCKETS[data.bucket.tier]
end

local function wellInfo(data: any): Water.Well
	return Water.WELLS[data.upgrades.well]
end

-- Units per second into the player's bucket at their well.
local function fillRate(data: any): number
	return bucketInfo(data).fillRate * wellInfo(data).draw
end

-------------------------------------------------------------------------------
-- What players see
-------------------------------------------------------------------------------
-- The water surface inside a trough: a slab, plus round ends for a stock tank.
local function showWater(model: Model, info: Water.Trough, water: number)
	model:SetAttribute("Water", water)
	model:SetAttribute("WaterCapacity", info.capacity)
	local folder = model:FindFirstChild("WaterSurface")
	if water <= 0 then
		if folder then
			folder:Destroy()
		end
		return
	end
	if not folder then
		folder = Build.folder("WaterSurface", model)
		local function piece(name: string, build: (any) -> Part)
			build({ Name = name, Color = SURFACE_COLOR, Reflectance = 0.08, decor = true, Parent = folder })
		end
		piece("Slab", Build.part)
		if info.basin.round then
			piece("EndA", Build.cylinder)
			piece("EndB", Build.cylinder)
		end
	end
	local basin = info.basin
	local f = math.clamp(water / info.capacity, 0, 1)
	local size = basin.floor:Lerp(basin.full, f)
	local y = basin.floorY + (basin.fullY - basin.floorY) * f
	local pivot = model:GetPivot()
	local slab = (folder :: any).Slab :: Part
	local length = if basin.round then size.X - size.Y else size.X
	slab.Size = Vector3.new(length, 0.06, size.Y)
	slab.CFrame = pivot * CFrame.new(0, y, 0)
	if basin.round then
		for name, s in { EndA = -1, EndB = 1 } do
			local cap = (folder :: any)[name] :: Part
			cap.Size = Vector3.new(0.056, size.Y, size.Y)
			cap.CFrame = pivot * CFrame.new(s * length / 2, y, 0) * CFrame.Angles(0, 0, math.rad(90))
		end
	end
end

local function findBucket(player: any): Tool?
	for _, place in { player.Character, player:FindFirstChildOfClass("Backpack") } do
		for _, child in place:GetChildren() do
			if child:IsA("Tool") and child:GetAttribute("FV_Bucket") then
				return child
			end
		end
	end
	return nil
end

local function showBucket(player: any, data: any)
	local info = bucketInfo(data)
	local tool = findBucket(player)
	player:SetAttribute("BucketWater", data.bucket.water)
	player:SetAttribute("BucketCapacity", if tool then info.capacity else 0)
	if tool then
		Bucket.setFill(tool, data.bucket.water / info.capacity)
	end
end

-- Makes sure the player has their bucket; `equip` also puts it in their hand.
local function bringBucket(player: any, data: any, equip: boolean)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local tool = findBucket(player)
	if not tool then
		local backpack = player:FindFirstChildOfClass("Backpack")
		if not backpack then
			return
		end
		tool = Bucket.build(bucketInfo(data))
		tool.Parent = backpack
	end
	if equip and humanoid and humanoid.Health > 0 and tool.Parent ~= character then
		humanoid:EquipTool(tool)
	end
	showBucket(player, data)
end

-------------------------------------------------------------------------------
-- Prompts
-------------------------------------------------------------------------------
local startHold, finishHold

-- helps: the one for everyone else, to pour into this player's trough.
local function ensurePrompt(player: any, parent: BasePart, reach: number, kind: "well" | "trough", uid: string?, helps: boolean?): ProximityPrompt
	local name = if helps then "HelpPrompt" else "WaterPrompt"
	local existing = parent:FindFirstChild(name) :: ProximityPrompt?
	if existing then
		return existing
	end
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = name
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = reach
	prompt:SetAttribute("OwnerUserId", player.UserId)
	prompt:SetAttribute(Water.HELPS, helps)
	prompt:AddTag(Water.PROMPT_TAG)
	local function isFor(who: Player): boolean
		return (who == player) ~= (helps == true)
	end
	prompt.PromptButtonHoldBegan:Connect(function(who)
		if isFor(who) then
			startHold(who, player, kind, uid, prompt)
		end
	end)
	prompt.PromptButtonHoldEnded:Connect(function(who)
		if isFor(who) then
			finishHold(who, false)
		end
	end)
	prompt.Triggered:Connect(function(who)
		if isFor(who) then
			finishHold(who, true)
		end
	end)
	prompt.Parent = parent
	return prompt
end

-- The prompt under "Fill bucket" that offers the next well. Gone at the last one.
local function refreshUpgradePrompt(player: any, spot: BasePart, data: any)
	local prompt = spot:FindFirstChild(Water.WELL_UPGRADE_PROMPT) :: ProximityPrompt?
	if not prompt then
		local new = Instance.new("ProximityPrompt")
		new.Name = Water.WELL_UPGRADE_PROMPT
		new.ActionText = "Upgrade well"
		new.KeyboardKeyCode = Enum.KeyCode.Y -- its own buttons, so both prompts show at once
		new.GamepadKeyCode = Enum.KeyCode.ButtonY
		new.UIOffset = Vector2.new(0, 80)
		new.RequiresLineOfSight = false
		new.MaxActivationDistance = Water.WELL_REACH
		new:SetAttribute("OwnerUserId", player.UserId)
		new:AddTag(Water.PROMPT_TAG)
		new.Parent = spot
		prompt = new
	end
	local nextWell = Water.WELLS[data.upgrades.well + 1]
	prompt.Enabled = nextWell ~= nil
	prompt.ObjectText = if nextWell then "Next: " .. nextWell.name else ""
end

-- Sets every prompt's text, hold time and whether it shows. The ring on a
-- prompt fills in exactly the time the water needs. Left alone during a hold,
-- because changing a prompt then would cancel it.
local function refreshPrompts(player: any)
	local state = plotState(player)
	local data = PlayerData.get(player)
	if not state or not data or holds[player] then
		return
	end
	local bucket = bucketInfo(data)
	local spot = state.barn and state.barn:FindFirstChild("WellSpot", true)
	if spot then
		local prompt = ensurePrompt(player, spot, Water.WELL_REACH, "well", nil)
		local missing = bucket.capacity - data.bucket.water
		prompt.ObjectText = wellInfo(data).name
		prompt.ActionText = if missing > 0 then "Fill bucket" else "Bucket is full"
		prompt.HoldDuration = math.max(missing / fillRate(data), Water.MIN_HOLD)
		refreshUpgradePrompt(player, spot, data)
	end
	for uid, rec in state.records do
		local info = Water.TROUGHS_BY_ID[rec.id]
		local model = state.models[uid]
		local root = model and model.PrimaryPart
		if info and root then
			local reach = info.size.X / 2 + Water.TROUGH_REACH
			if not root:FindFirstChild("HelpPrompt") then
				-- Never changed here again: the rest is up to each helper's client.
				local help = ensurePrompt(player, root, reach, "trough", uid, true)
				help.ObjectText = player.DisplayName .. "'s trough"
				help.ActionText = "Pour water"
				help.HoldDuration = Water.pourSeconds(bucket, bucket.capacity, math.huge)
			end
			local prompt = ensurePrompt(player, root, reach, "trough", uid)
			local room = info.capacity - (rec.water or 0)
			prompt.ObjectText = info.name
			prompt.ActionText = Water.pourText(data.bucket.water)
			prompt.HoldDuration = Water.pourSeconds(bucket, data.bucket.water, room)
			prompt.Enabled = room > 0 and model:GetAttribute("TroughActive") == true
		end
	end
end

-- Barns are always built with the first well. Puts the player's own there.
local function fitWell(state: any, data: any)
	local spot = state.barn and state.barn:FindFirstChild("WellSpot", true)
	local old = spot and spot.Parent
	if old and old:GetAttribute("WellTier") ~= data.upgrades.well then
		Well.replace(old, data.upgrades.well)
	end
end

-- Runs after anything on the plot changes: which troughs are fenced in, their
-- water, and the prompts (a new barn has a new well).
local function refreshPlot(player: any)
	local state = plotState(player)
	if not state then
		return
	end
	for uid, rec in state.records do
		local info = Water.TROUGHS_BY_ID[rec.id]
		local model = state.models[uid]
		if info and model then
			model:SetAttribute("TroughActive", penKeyOf(player, rec) ~= nil)
			showWater(model, info, rec.water or 0)
		end
	end
	local data = PlayerData.get(player)
	if data then
		fitWell(state, data)
	end
	refreshPrompts(player)
end
WaterService.refresh = refreshPlot

-------------------------------------------------------------------------------
-- Moving water
-------------------------------------------------------------------------------
-- Moves up to `seconds` worth of water for a hold.
local function pump(player: any, hold: Hold, seconds: number)
	local data = PlayerData.get(player)
	if not data then
		return
	end
	local info = bucketInfo(data)
	local bucket = data.bucket
	if hold.kind == "well" then
		bucket.water = math.min(info.capacity, bucket.water + fillRate(data) * seconds)
	else
		local rec, model, trough = troughOf(hold.owner, hold.uid :: string)
		if not rec or not model or not trough or not penKeyOf(hold.owner, rec) then
			return
		end
		local water = rec.water or 0
		local amount = math.min(info.pourRate * seconds, bucket.water, trough.capacity - water)
		if amount <= 0 then
			return
		end
		bucket.water -= amount
		rec.water = water + amount
		hold.poured = true
		showWater(model, trough, rec.water)
		PlayerData.markDirty(hold.owner)
	end
	showBucket(player, data)
	PlayerData.markDirty(player)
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

function startHold(player: any, owner: any, kind: "well" | "trough", uid: string?, prompt: ProximityPrompt)
	local data = PlayerData.get(player)
	if holds[player] or not data or not withinReach(player, prompt) then
		return
	end
	local seconds = prompt.HoldDuration
	if owner ~= player then
		-- The prompt here doesn't know this helper's bucket.
		local rec, _, info = troughOf(owner, uid :: string)
		if not rec or not info then
			return
		end
		seconds = Water.pourSeconds(bucketInfo(data), data.bucket.water, info.capacity - (rec.water or 0))
	end
	bringBucket(player, data, true)
	holds[player] = { kind = kind, owner = owner, uid = uid, prompt = prompt, elapsed = 0, limit = seconds + HOLD_GRACE }
end

-- completed: the prompt's ring filled up, so top up what the last frames missed.
function finishHold(player: any, completed: boolean)
	local hold = holds[player]
	if not hold then
		return
	end
	-- The two "let go" signals can arrive in either order.
	if completed or hold.elapsed >= hold.limit - HOLD_GRACE - 0.5 then
		pump(player, hold, 0.5)
	end
	holds[player] = nil
	refreshPrompts(player)
	if hold.owner ~= player then
		refreshPrompts(hold.owner) -- less room for their own bucket
	end
	if hold.uid and hold.poured then
		for _, handler in WaterService.fillHandlers do
			handler(hold.owner, hold.uid)
		end
	end
end

function WaterService.step(dt: number)
	for player, hold in holds do
		hold.elapsed += dt
		if hold.elapsed > hold.limit or not withinReach(player, hold.prompt) then
			finishHold(player, false)
		else
			pump(player, hold, dt)
		end
	end
end

-- The shop sold a better bucket, or an admin took any other one: swap the one the player has out, water and all.
function WaterService.setBucketTier(player: any, tier: number)
	local data = PlayerData.get(player)
	if not data or not Water.BUCKETS[tier] then
		return
	end
	finishHold(player, false)
	data.bucket.tier = tier
	data.bucket.water = math.min(data.bucket.water, Water.BUCKETS[tier].capacity) -- an admin's can be smaller
	PlayerData.markDirty(player)
	local tool = findBucket(player)
	if tool then
		local inHand = tool.Parent == player.Character
		tool:Destroy()
		bringBucket(player, data, inHand)
	end
	refreshPrompts(player)
end

-- The player bought a better well: put it up in place of the old one.
function WaterService.refreshWell(player: any)
	finishHold(player, false)
	local state, data = plotState(player), PlayerData.get(player)
	if state and data then
		fitWell(state, data)
	end
	refreshPrompts(player)
end

-------------------------------------------------------------------------------
-- For animals
-------------------------------------------------------------------------------
function WaterService.troughs(player: any): { any }
	local out = {}
	local state = plotState(player)
	if not state then
		return out
	end
	for uid, rec in state.records do
		local info = Water.TROUGHS_BY_ID[rec.id]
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
				water = rec.water or 0,
				capacity = info.capacity,
				penKey = penKeyOf(player, rec),
			})
		end
	end
	return out
end

-- A whole herd drinks from one trough at the same time, so it is drawn again a few times a
-- second and not for every sip.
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
			showWater(model, info, rec.water or 0)
			refreshPrompts(player)
		end
	end)
end

function WaterService.drink(player: any, uid: string, amount: number): number
	local rec, model, info = troughOf(player, uid)
	if not rec or not model or not info or not (amount > 0) or not penKeyOf(player, rec) then
		return 0
	end
	local water = rec.water or 0
	local taken = math.min(amount, water)
	if taken <= 0 then
		return 0
	end
	rec.water = water - taken
	PlayerData.markDirty(player)
	showSoon(player, uid)
	return taken
end

-------------------------------------------------------------------------------
-- Lifecycle
-------------------------------------------------------------------------------
-- A respawn empties the backpack, so a bucket with water in it comes back.
local function watchCharacter(player: Player)
	local function onCharacter(character: Model)
		character:WaitForChild("Humanoid", 10)
		local data = PlayerData.get(player)
		if data and player.Character == character then
			if data.bucket.water > 0 then
				bringBucket(player, data, false)
			else
				showBucket(player, data)
			end
		end
	end
	player.CharacterAdded:Connect(onCharacter)
	if player.Character then
		task.spawn(onCharacter, player.Character)
	end
end

-- Call before players are added, so the first LayoutChanged isn't missed.
function WaterService.start()
	local watched: { [Player]: boolean } = {}
	PlotService.LayoutChanged.Event:Connect(function(player)
		if not watched[player] then
			-- The first change is the plot being claimed, once data has loaded.
			watched[player] = true
			watchCharacter(player)
		end
		refreshPlot(player)
	end)
	Players.PlayerRemoving:Connect(function(player)
		holds[player] = nil
		watched[player] = nil
	end)
	RunService.Heartbeat:Connect(WaterService.step)
	-- The bucket's slot in the numbered bar. A player who died without water in it has none.
	Net.register("HoldBucket", function(player)
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if not humanoid or humanoid.Health <= 0 or player:GetAttribute("InMinigame") then
			return Net.fail("You can't hold anything right now.")
		end
		bringBucket(player, PlayerData.get(player), true)
		return { ok = true, noStateChange = true }
	end)
end

return WaterService
