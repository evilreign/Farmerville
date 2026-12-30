-- Keeps the screen covered until the place a player comes to is really there: the ground
-- under them, and the models and pictures round them. Without it they see Roblox's gray
-- "Gameplay Paused" screen and things without their pictures.
--   Loading.start(player)              once, first of all: joining, respawning and being brought
--       to an admin
--   Loading.fromOtherPlace()           they came by portal or button from a world in another place
--   Loading.travel(text, to, go, worldId?)   -> go()'s result, or nil when already on the way.
--       go() asks the server for the teleport. `to` is where it ends: with the ground there
--       loaded already, the screen is only covered if the server takes long. nil: always covered.
--       worldId: a trip through a portal to that world, which has its own look (LoadingScreen)
-- A world in another place (Shared/Config/Places.luau) is a Roblox teleport: the screen stays
-- covered until the player is gone, and src/first covers it again over there.
local ContentProvider = game:GetService("ContentProvider")
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local TeleportService = game:GetService("TeleportService")

local Cave = require(ReplicatedStorage.Shared.Config.World2Layout)
local LoadingScreen = require(ReplicatedStorage.Shared.LoadingScreen)
local Places = require(ReplicatedStorage.Shared.Config.Places)
local Worlds = require(ReplicatedStorage.Shared.Config.Worlds)
local State = require(script.Parent.State)
local Bubble = require(script.Parent.UI.Bubble)
local C = require(script.Parent.UI.Components)

local Loading = {}

local COVER = 0.45 -- seconds it takes to cover the screen
local SLOW = 0.7 -- a teleport that takes longer than this gets covered after all
local STEADY = 0.3 -- seconds the ground has to be there without a pause
local TRAVEL_LIMIT, JOIN_LIMIT = 6, 10 -- longest wait once the player is there, for a slow phone
local CAVE_LIMIT = 12 -- the same in World 2: its rock is all round the player, and without it they see the sky
local DRAW = 1 -- seconds from when that rock is there until it is drawn
-- From another place Roblox's own part of the trip was long enough already.
local ARRIVE_LIMIT, ARRIVE_PICTURES = 5, 2 -- longest wait for the land, and then for the looks of what is near
local NEAR = 250 -- studs round the player whose models are waited for
local AT_ONCE, BATCH = 4, 12 -- how many batches of models load together, and how many in each
local PAUSE_SIGN = 0.5 -- seconds of a pause before the sign about it shows

local player: Player
local travelling = false

local function rootOf(): BasePart?
	local character = player.Character
	return character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

-- Roblox sends the ground and what stands on it in the same pieces.
local function groundAt(at: Vector3): boolean
	local params = RaycastParams.new()
	params.FilterDescendantsInstances = if player.Character then { player.Character } else {}
	params.FilterType = Enum.RaycastFilterType.Exclude
	return workspace:Raycast(at + Vector3.new(0, 10, 0), Vector3.new(0, -600, 0), params) ~= nil
end

-- In the cave: rock overhead and on every side.
local function rockRound(at: Vector3): boolean
	local params = RaycastParams.new()
	params.FilterDescendantsInstances = { workspace.Terrain }
	params.FilterType = Enum.RaycastFilterType.Include
	local eye = at + Vector3.new(0, 6, 0)
	for _, slope in { 0.35, 1.2 } do
		for turn = 0, 7 do
			local a = turn * math.pi / 4
			if not workspace:Raycast(eye, Vector3.new(math.cos(a), slope, math.sin(a)) * 420, params) then
				return false
			end
		end
	end
	return true
end

local function waitFor(limit: number, done: () -> boolean): boolean
	local stop = os.clock() + limit
	while not done() do
		if os.clock() > stop then
			return false
		end
		task.wait(0.05)
	end
	return true
end

-- One of each model near `at` that wasn't `seen` yet, the nearest first.
local function modelsNear(at: Vector3, seen: { [string]: boolean }): { MeshPart }
	local found: { [string]: { part: MeshPart, distance: number } } = {}
	for _, part in workspace:GetDescendants() do
		if not part:IsA("MeshPart") or part.Transparency >= 1 then
			continue
		end
		local distance = math.max(0, (part.Position - at).Magnitude - part.Size.Magnitude / 2)
		if distance > NEAR then
			continue
		end
		-- The name too: the same shape can wear another picture (SurfaceAppearance).
		local key = part.MeshId .. "|" .. part.TextureID .. "|" .. part.Name
		local best = found[key]
		if not seen[key] and (not best or distance < best.distance) then
			found[key] = { part = part, distance = distance }
		end
	end
	local list = {}
	for key, one in found do
		seen[key] = true
		table.insert(list, one)
	end
	table.sort(list, function(a, b)
		return a.distance < b.distance
	end)
	local parts = {}
	for i, one in list do
		parts[i] = one.part
	end
	return parts
end

local function loadModels(parts: { MeshPart }, stop: number)
	local nextOne, working = 1, AT_ONCE
	for _ = 1, AT_ONCE do
		task.spawn(function()
			while nextOne <= #parts and os.clock() < stop do
				local batch = table.move(parts, nextOne, math.min(nextOne + BATCH - 1, #parts), 1, {})
				nextOne += BATCH
				pcall(ContentProvider.PreloadAsync, ContentProvider, batch)
			end
			working -= 1
		end)
	end
	waitFor(stop - os.clock(), function()
		return working == 0
	end)
end

-- Waits until the player stands on loaded ground and what is near has its looks, but never
-- longer than `limit` seconds. `pictures`: the longest for those looks alone. The rest comes in
-- while they play.
local function settle(limit: number, pictures: number?)
	local stop = os.clock() + limit
	local start = rootOf()
	local inCave = start ~= nil and Cave.contains(start.Position)
	local drawn = 0
	if inCave then
		if not pictures then
			stop += CAVE_LIMIT - TRAVEL_LIMIT
		end
		waitFor(stop - os.clock(), function()
			local root = rootOf()
			return root == nil or not Cave.contains(root.Position) or rockRound(root.Position)
		end)
		drawn = os.clock() + DRAW -- the models load meanwhile
	end
	local since: number? = nil
	waitFor(stop - os.clock(), function()
		local root = rootOf()
		if not root or player.GameplayPaused or not groundAt(root.Position) then
			since = nil
			return false
		end
		since = since or os.clock()
		return os.clock() - (since :: number) >= STEADY
	end)
	if pictures then
		stop = os.clock() + pictures
	end
	local seen = {}
	-- Twice: more may have come in during the first.
	for _ = 1, 2 do
		local root = rootOf()
		if not root or os.clock() >= stop then
			break
		end
		loadModels(modelsNear(root.Position, seen), stop)
	end
	task.wait(math.max(0, drawn - os.clock()))
end

function Loading.travel(text: string, to: Vector3?, go: () -> any, worldId: number?): any
	if travelling then
		return nil
	end
	travelling = true
	local release: (() -> ())? = nil
	local asking = true
	local root = rootOf()
	local from = root and root.Position
	if to and groundAt(to) then
		task.delay(SLOW, function()
			if asking then
				release = LoadingScreen.hold(text, COVER, worldId)
			end
		end)
	else
		release = LoadingScreen.hold(text, COVER, worldId)
		task.wait(COVER)
	end
	if release then
		LoadingScreen.keepOver()
	end
	local ok, result = pcall(go)
	asking = false
	if release then
		if ok and result and result.ok then
			-- The new position reaches us a moment after the reply.
			waitFor(1, function()
				local now = rootOf()
				return now ~= nil and (from == nil or (now.Position - from).Magnitude > 40)
			end)
			settle(TRAVEL_LIMIT)
		end
		release()
	end
	travelling = false
	if not ok then
		error(result, 0)
	end
	return result
end

local function join()
	local release = LoadingScreen.joining or LoadingScreen.hold("Welcome to Farmerville!", 0)
	local began = os.clock()
	waitFor(20, function()
		return State.received and rootOf() ~= nil
	end)
	-- The server puts them on their farm.
	local plot = State.plotInfo()
	if plot then
		waitFor(5, function()
			local root = rootOf()
			return root ~= nil and (root.Position - plot.cframe.Position).Magnitude < 250
		end)
	end
	local ready = os.clock()
	if Loading.fromOtherPlace() then
		settle(ARRIVE_LIMIT, ARRIVE_PICTURES)
	else
		settle(JOIN_LIMIT)
	end
	release()
	-- For finding out where the time goes, in the console (F9).
	print(string.format("[Loading] game files %.1fs, farm data %.1fs, land and pictures %.1fs", workspace.DistributedGameTime - (os.clock() - began), ready - began, os.clock() - ready))
end

-- Someone who dies in World 1 comes back on their farm, thousands of studs away.
local function respawned(character: Model)
	local root = character:WaitForChild("HumanoidRootPart", 10) :: BasePart?
	if not root or LoadingScreen.isShown() or (groundAt(root.Position) and not player.GameplayPaused) then
		return
	end
	local release = LoadingScreen.hold(if Places.holds(Worlds.HOME) then "Back to the farm..." else "Back to the start...", 0)
	task.wait(0.5) -- the server moves them from the market to their farm
	settle(TRAVEL_LIMIT)
	release()
end

-- An admin brings them (server AdminService): the attribute is there until they have been moved,
-- or until it turned out that they couldn't be.
local BROUGHT = "BroughtTo"
local function brought()
	local by = player:GetAttribute(BROUGHT)
	if not by or travelling then
		return
	end
	travelling = true
	local root = rootOf()
	local from = root and root.Position
	local release = LoadingScreen.hold(string.format("%s is bringing you over...", tostring(by)), COVER)
	waitFor(15, function()
		return player:GetAttribute(BROUGHT) == nil
	end)
	-- The new position reaches us a moment after that.
	waitFor(1, function()
		local now = rootOf()
		return now ~= nil and (from == nil or (now.Position - from).Magnitude > 40)
	end)
	settle(TRAVEL_LIMIT)
	release()
	travelling = false
end

-- The server takes them to another place by itself, for one: joined a friend in a world they can't
-- be in yet. In every other trip Loading.travel has the screen covered already.
local CHANGING = "ChangingPlace" -- server PlaceTravel
local function changing()
	local worldId = player:GetAttribute(CHANGING)
	local world = Worlds.get(worldId)
	if not world or travelling then
		return
	end
	travelling = true
	local release = LoadingScreen.hold("Traveling to " .. world.name .. "...", COVER, if worldId ~= Worlds.HOME then worldId else nil)
	task.delay(COVER, LoadingScreen.keepOver)
	while player:GetAttribute(CHANGING) do
		task.wait(0.1)
	end
	release()
	travelling = false
end

function Loading.fromOtherPlace(): boolean
	local ok, data = pcall(function()
		return TeleportService:GetLocalPlayerTeleportData()
	end)
	return ok and type(data) == "table" and type(data.trip) == "table"
end

-- Walking or flying into land that isn't there yet still pauses the player. A small sign
-- says so, in place of Roblox's screen.
local function watchPauses()
	local _, root = C.screen("FV_Paused", 48)
	local sign = Bubble.create({
		Name = "Paused",
		text = "Loading the land around you...",
		kind = "info",
		icon = true,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.35),
		Visible = false,
		Parent = root,
	})
	local since: number? = nil
	while true do
		since = if player.GameplayPaused and not LoadingScreen.isShown() then since or os.clock() else nil
		sign.frame.Visible = since ~= nil and os.clock() - since >= PAUSE_SIGN
		task.wait(0.1)
	end
end

function Loading.start(localPlayer: Player)
	player = localPlayer
	pcall(function()
		GuiService:SetGameplayPausedNotificationEnabled(false)
	end)
	task.spawn(join)
	task.spawn(watchPauses)
	player.CharacterAdded:Connect(respawned)
	player:GetAttributeChangedSignal(BROUGHT):Connect(brought)
	player:GetAttributeChangedSignal(CHANGING):Connect(changing)
	task.spawn(changing)
end

return Loading
