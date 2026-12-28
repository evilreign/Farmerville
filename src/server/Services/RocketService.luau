-- RocketService: the rocket to World 3 at the end of World 2 (built by World/World2/Rocket.luau).
-- Holding E at its hatch takes the player aboard, and everyone in the server is told, so that each
-- client can show the launch (client/RocketShow.luau). When the rocket is gone the trip to World 3
-- goes on. Until World 3 is open and built (Config/Worlds.luau) the hatch says "Coming soon": then
-- only admins with their perks on can launch it, to look at it, and they end up back at the hatch.
-- Every player has a launch of their own: nobody waits for the rocket to come back.
--   RocketService.start()
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Times = require(ReplicatedStorage.Shared.RocketTimes)
local Worlds = require(ReplicatedStorage.Shared.Config.Worlds)
local Ground = require(ReplicatedStorage.Shared.Util.Ground)
local Rocket = require(script.Parent.Parent.World.World2.Rocket)
local AdminList = require(script.Parent.AdminList)
local Net = require(script.Parent.Net)
local TravelService = require(script.Parent.TravelService)

local RocketService = {}

RocketService.ATTRIBUTE = "InRocket" -- on the player, from the hold until they stand somewhere again

local WORLD = 3
local BUSY = "InMinigame" -- keeps crates, animals, trades and flying out of it
-- From the hatch's prompt: the floor of the cabin, and the landing in front of the hatch.
local CABIN, LANDING = CFrame.new(0, -3, -8.6), CFrame.new(0, -3, 5)

type Ride = { character: Model, skip: boolean }
local rides: { [any]: Ride } = {}

-- The character this ride began with, while it is still alive and here.
local function aboard(player: any, ride: Ride): (Model?, BasePart?)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if rides[player] ~= ride or character ~= ride.character or not humanoid or humanoid.Health <= 0 or not root then
		return nil, nil
	end
	return character, root
end

local function stand(character: Model, at: CFrame)
	local p = at.Position + Vector3.new(0, Ground.feetToPivot(character), 0)
	character:PivotTo(CFrame.lookAt(p, p + at.LookVector))
end

local function wait(player: any, ride: Ride, seconds: number, canSkip: boolean): boolean
	local stop = os.clock() + seconds
	while os.clock() < stop and aboard(player, ride) and not (canSkip and ride.skip) do
		task.wait(0.05)
	end
	return aboard(player, ride) ~= nil
end

local function launch(player: any, hatch: CFrame)
	local ride: Ride = { character = player.Character, skip = false }
	if not ride.character then
		return
	end
	rides[player] = ride
	if not aboard(player, ride) then
		rides[player] = nil
		return
	end
	local trip = TravelService.mayVisit(player, WORLD)
	player:SetAttribute(BUSY, true)
	player:SetAttribute(RocketService.ATTRIBUTE, true)
	for _, other in Players:GetPlayers() do
		Net.fireRocket(other, { userId = player.UserId, trip = trip })
	end

	-- The player's own client walks them in. Here they are held once the hatch is shut.
	local root: BasePart? = nil
	if wait(player, ride, Times.ABOARD, false) then
		local character, held = aboard(player, ride)
		root = held;
		(root :: BasePart).Anchored = true
		stand(character :: Model, hatch * CABIN)
	end
	wait(player, ride, Times.GONE - Times.ABOARD, true)

	if root and root.Parent then
		root.Anchored = false
	end
	local character = aboard(player, ride)
	rides[player] = nil -- or the trip would find them on their way already
	if character then
		local arrived, message = false, nil :: string?
		if trip then
			arrived, message = TravelService.travel(player, WORLD)
		end
		if not arrived and player.Character == character then
			stand(character, hatch * LANDING * CFrame.Angles(0, math.pi, 0))
			if message then
				Net.notify(player, message, "error")
			else
				Net.notify(player, "That's as far as it goes for now. " .. (Worlds.get(WORLD) :: Worlds.World).name .. " is coming soon!", "info")
			end
		end
	end
	player:SetAttribute(BUSY, nil)
	player:SetAttribute(RocketService.ATTRIBUTE, nil)
end

local function serve(prompt: any)
	local world = Worlds.get(WORLD) :: Worlds.World
	prompt.ObjectText = "Rocket to " .. world.name
	prompt.ActionText = if TravelService.isReady(WORLD) then "Fly" else "Coming soon"
	prompt.Triggered:Connect(function(player)
		if player:GetAttribute(RocketService.ATTRIBUTE) then
			return
		elseif not TravelService.mayVisit(player, WORLD) and not AdminList.isAdmin(player) then
			Net.notify(player, "The rocket can't take off yet. " .. world.name .. " is coming soon!", "info")
			return
		elseif player:GetAttribute("Riding") or player:GetAttribute("RidingWith") then
			Net.notify(player, "The hatch is too small for that. Hop off first!", "error")
			return
		end
		local why = if player:GetAttribute(BUSY) then "Finish what you're doing first!" else TravelService.blocked(player)
		if why then
			Net.notify(player, why, "error")
			return
		end
		launch(player, prompt.Parent.CFrame)
	end)
end

-- The passenger has seen it before.
Net.register("SkipRocket", function(player)
	local ride = rides[player]
	if ride then
		ride.skip = true
	end
	return { ok = true, noStateChange = true }
end)

function RocketService.start()
	-- No portal or Home button in the middle of it.
	TravelService.addBlocker(function(player)
		return if rides[player] then "You're in the rocket!" else nil
	end)
	CollectionService:GetInstanceAddedSignal(Rocket.PROMPT_TAG):Connect(serve)
	for _, prompt in CollectionService:GetTagged(Rocket.PROMPT_TAG) do
		serve(prompt)
	end
end

function RocketService.release(player: any)
	rides[player] = nil
end

return RocketService
