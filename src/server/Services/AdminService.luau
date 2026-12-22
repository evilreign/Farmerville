-- AdminService: the admin panel's server side. Every action checks the list in
-- src/server/Admins.luau here, whatever the client sends.
--
--   AdminService.start()           after ChaseService
--   AdminService.isAdmin(player)
--
-- PlayerState.isAdmin tells the client to show the Admin button and allow
-- flying (src/client/UI/AdminPanel.luau, src/client/Flight.luau).
--
-- Requests, admins only:
--   AdminSpawnAnimals {}  100 wild animals around you
--   AdminClearAnimals {}  removes the ones spawned that way
--   AdminAddCoins {}      +100,000 coins for you
--
-- Characters are moved by their own client, so hiding the button can't stop a
-- cheater from flying. The server therefore watches everyone who isn't an
-- admin, and puts anybody who hangs in the air back on the ground.

local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")

local Admins = require(script.Parent.Parent.Admins)
local ChaseService = require(script.Parent.ChaseService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local AdminService = {}

AdminService.SPAWN_COUNT = 100
AdminService.MAX_SPAWNED = 300 -- at once, so repeated presses can't stall the server
AdminService.COINS = 100000

local WATCH_INTERVAL = 0.5
local GROUND_REACH = 14 -- studs below the character that count as standing or jumping
local MAX_AIR_TIME = 4 -- seconds; a real fall from 500 studs takes about 2.3
local FIND_GROUND = 5000

local allowed: { [string]: boolean } = {}
for _, name in Admins do
	allowed[string.lower(name)] = true
end

function AdminService.isAdmin(player: any): boolean
	return allowed[string.lower(player.Name)] == true
end

-------------------------------------------------------------------------------
-- Requests
-------------------------------------------------------------------------------
local function register(action: string, handler: (any) -> any)
	Net.register(action, function(player)
		if not AdminService.isAdmin(player) then
			return Net.fail("Admins only.")
		end
		return handler(player)
	end)
end

local function rootOf(player: any): BasePart?
	local character = player.Character
	return character and character:FindFirstChild("HumanoidRootPart")
end

local function spawnAnimals(player: any)
	local root = rootOf(player)
	if not root then
		return Net.fail("No character.")
	end
	local count = math.min(AdminService.SPAWN_COUNT, AdminService.MAX_SPAWNED - ChaseService.crowdSize())
	if count <= 0 then
		return Net.fail(string.format("There are already %d spawned animals. Clear them first.", AdminService.MAX_SPAWNED))
	end
	local spawning = ChaseService.spawnCrowd(root.Position, count)
	if spawning == 0 then
		return Net.fail("No animals imported yet (see docs/ANIMALS.md).")
	end
	return { ok = true, noStateChange = true, count = spawning }
end

local function clearAnimals()
	return { ok = true, noStateChange = true, count = ChaseService.clearCrowd() }
end

local function addCoins(player: any)
	PlayerData.get(player).coins += AdminService.COINS
	return { ok = true, coins = AdminService.COINS }
end

-------------------------------------------------------------------------------
-- No flying for anyone else
-------------------------------------------------------------------------------
local airborneSince: { [any]: number } = {}

local function castParams(character: Model): RaycastParams
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { character }
	params.RespectCanCollide = true
	params.IgnoreWater = false
	return params
end

local function watch(player: Player, now: number)
	local character = player.Character
	local root = rootOf(player)
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if
		AdminService.isAdmin(player)
		or not character
		or not root
		or not humanoid
		or humanoid.Health <= 0
		or humanoid.SeatPart
		or root.Anchored
	then
		airborneSince[player] = nil
		return
	end
	local params = castParams(character)
	if Workspace:Blockcast(CFrame.new(root.Position), Vector3.new(4, 1, 4), Vector3.new(0, -GROUND_REACH, 0), params) then
		airborneSince[player] = nil
		return
	end
	local since = airborneSince[player]
	if not since then
		airborneSince[player] = now
		return
	end
	if now - since < MAX_AIR_TIME then
		return
	end
	airborneSince[player] = nil
	local ground = Workspace:Raycast(root.Position, Vector3.new(0, -FIND_GROUND, 0), params)
	if ground then
		character:PivotTo(root.CFrame.Rotation + ground.Position + Vector3.new(0, 4, 0))
		root.AssemblyLinearVelocity = Vector3.zero
	else
		player:LoadCharacter() -- out over nothing: back to the spawn
	end
	Net.notify(player, "Only admins can fly.", "error")
end
AdminService._watch = watch -- for tests

function AdminService.start()
	register("AdminSpawnAnimals", spawnAnimals)
	register("AdminClearAnimals", clearAnimals)
	register("AdminAddCoins", addCoins)
	Net.addStateProvider(function(player, state)
		state.isAdmin = AdminService.isAdmin(player)
	end)
	Players.PlayerRemoving:Connect(function(player)
		airborneSince[player] = nil
	end)
	task.spawn(function()
		while true do
			task.wait(WATCH_INTERVAL)
			local now = os.clock()
			for _, player in Players:GetPlayers() do
				local ok, err = pcall(watch, player, now)
				if not ok then
					warn("[AdminService] flight check failed:", err)
				end
			end
		end
	end)
end

return AdminService
