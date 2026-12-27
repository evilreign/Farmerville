--!strict
-- Other players' races, as you see them from outside: the rooster each of them is
-- chasing. (Their character is already there; the rest of a race is on their own
-- screen only.) While you race yourself you see your own rooster and no others.
--
--   RaceWatch.start()   once, from the training Controller
--
-- The server describes a race with attributes on the racer (TrainingService):
--   Race          the round's number, set last; nil when they aren't racing
--   RaceTier      the course, so the right chicken at the right speed
--   RaceRolling   it goes straight on from their last one (auto)
--   RaceBegan     server time of its first step, corrected as their steps come in
--   RacePaused    server time they paused, while they read a tip of the tutorial
-- How far a rooster has got follows from those alone (RoosterRace.roosterAt).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared.Animals)
local AnimalNav = require(Shared.AnimalNav)
local Config = require(Shared.Training.Config)
local Layout = require(Shared.Config.TrainingLayout)
local RoosterRace = require(Shared.Training.RoosterRace)
local Themes = require(Shared.Training.RaceThemes)

local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)
local RaceLook = require(script.Parent.RaceLook)

local RaceWatch = {}

local SEE = 450 -- studs from the camera to the course
local LAG = 0.15 -- seconds another player's character is behind on your screen
local SETTLE = 2.5 -- how fast a jump in where the rooster should be dies away

type Watched = { model: Model, race: number, tier: number, began: number, s: number, slide: number, running: boolean }

local player = Players.LocalPlayer
local watched: { [Player]: Watched } = {}
local folder: Folder? = nil
local started = false

local function drop(racer: Player)
	local w = watched[racer]
	if w then
		watched[racer] = nil
		AnimalAnimator.setOverride(w.model, nil)
		w.model:Destroy()
	end
end

local function add(racer: Player, race: number, tier: number, began: number): Watched?
	local model = RaceLook.buildBird(tier)
	if not model then
		return nil
	end
	local home: Folder = folder or Instance.new("Folder")
	home.Name = "RaceWatch"
	home.Parent = Workspace
	folder = home
	local w: Watched = { model = model, race = race, tier = tier, began = began, s = 0, slide = 0, running = false }
	model.Name = "WatchedRooster"
	model.Parent = home
	model:AddTag(Animals.TAG)
	local rate = math.min(RoosterRace.TIERS[tier].speed / Animals.speed("Chicken", "Flee", Themes[tier].size), RoosterRace.MAX_LEG_RATE)
	AnimalAnimator.setOverride(model, function()
		if w.running then
			return "Flee", rate
		end
		return "Idle", 1
	end)
	watched[racer] = w
	return w
end

local function show(racer: Player, groundY: number, dt: number)
	local race, tier, began = racer:GetAttribute("Race"), racer:GetAttribute("RaceTier"), racer:GetAttribute("RaceBegan")
	if type(race) ~= "number" or type(tier) ~= "number" or type(began) ~= "number" or not RoosterRace.TIERS[tier] then
		drop(racer)
		return
	end
	local rolling = racer:GetAttribute("RaceRolling") == true
	local paused = tonumber(racer:GetAttribute("RacePaused"))
	local tick = (math.min(Workspace:GetServerTimeNow() - LAG, paused or math.huge) - began) / Config.TICK
	local s = RoosterRace.roosterAt(tier, tick, rolling)
	local w = watched[racer]
	if w and (w.tier ~= tier or (w.race ~= race and not rolling)) then
		drop(racer)
		w = nil
	end
	if not w then
		w = add(racer, race, tier, began)
	elseif w.race ~= race then
		-- Over the line and on: no jump back to the start.
		w.slide = w.s - RoosterRace.DISTANCE - s
	elseif w.began ~= began then
		w.slide = w.s - s
	end
	local now = watched[racer]
	if not now then
		return -- the chicken isn't imported
	end
	now.race, now.began = race, began
	now.slide *= math.exp(-SETTLE * dt)
	now.s = s + now.slide
	now.running = not paused and s > 0 and s < RoosterRace.DISTANCE
	now.model:PivotTo(Layout.trackAt(now.s, Layout.ROOSTER_OFFSET) + Vector3.new(0, groundY, 0))
end

local function update(dt: number)
	local camera = Workspace.CurrentCamera
	local centre = Layout.TRACK_CFRAME.Position
	if not camera or player:GetAttribute("Race") ~= nil or (camera.CFrame.Position - centre).Magnitude > SEE then
		for racer in watched do
			drop(racer)
		end
		return
	end
	local groundY: number? = nil
	for _, racer in Players:GetPlayers() do
		if racer ~= player and (racer:GetAttribute("Race") ~= nil or watched[racer]) then
			local y = groundY
			if not y then
				local start = Layout.trackAt(0).Position
				y = AnimalNav.ground(start.X, start.Z, 0)
				groundY = y
			end
			show(racer, y :: number, dt)
		end
	end
end

function RaceWatch.start()
	if started then
		return
	end
	started = true
	Players.PlayerRemoving:Connect(drop)
	RunService.PreRender:Connect(function(dt)
		local ok, err = pcall(update, dt)
		if not ok then
			warn("[Farmerville] watching a race: " .. tostring(err))
		end
	end)
end

return RaceWatch
