--!strict
-- Other players' races, as you see them from outside: the rooster each of them is
-- chasing, the obstacles they meet, and over their head an arrow for every button they
-- press. (Their character is already there.) While you race yourself you see none of it.
--
-- Nothing is sent for the arrows and the hits: they follow from how the character moves
-- (RaceFollow). To keep phones quick, only the racers nearest the camera have obstacles.
--
--   RaceWatch.start()   once, from the training Controller
--
-- The server describes a race with attributes on the racer (TrainingService):
--   Race          the round's number, set last; nil when they aren't racing
--   RaceTier      the course, so the right chicken at the right speed
--   RaceSeed      what is on the course
--   RaceRolling   it goes straight on from their last one (auto)
--   RaceBegan     server time of its first step, corrected as their steps come in
--   RacePaused    server time they paused, while they read a tip of the tutorial
-- How far a rooster has got follows from those alone (RoosterRace.roosterAt).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared.Animals)
local AnimalNav = require(Shared.AnimalNav)
local Config = require(Shared.Training.Config)
local Layout = require(Shared.Config.TrainingLayout)
local Models = require(Shared.Training.Models)
local RoosterRace = require(Shared.Training.RoosterRace)
local Themes = require(Shared.Training.RaceThemes)

local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)
local RaceFollow = require(script.Parent.RaceFollow)
local RaceLook = require(script.Parent.RaceLook)
local WatchArrows = require(script.Parent.WatchArrows)

local RaceWatch = {}

local SEE = 450 -- studs from the camera to the course
local LAG = 0.15 -- seconds another player's character is behind on your screen
local SETTLE = 2.5 -- how fast a jump in where the rooster should be dies away

local FULL = if UserInputService.TouchEnabled then 1 else 3 -- racers with obstacles at a time
local FULL_SEE = 230 -- studs from the camera to such a racer
local KEEP = 25 -- a racer who has them keeps them until another is this much nearer
local AHEAD, BEHIND = 64, 8 -- studs of track with obstacles on it
local LIFT = 0.05 -- over the track's own surface
local KNOCK = 0.5 -- seconds that something takes to fall over
local MODEL = { hurdle = "Hurdle", bale = "Bale", mud = "Mud", corn = "Boost", roller = "Roller" }
local ROLLER_RADIUS = 1.9

type Thing = { model: Model, hitAt: number?, hitLane: number }
type Watched = {
	model: Model,
	race: number,
	tier: number,
	began: number,
	s: number,
	slide: number,
	running: boolean,
	follow: RaceFollow.Follow?,
	arrows: WatchArrows.Race?,
	full: boolean, -- has its obstacles
	things: { [number]: Thing },
}

local player = Players.LocalPlayer
local watched: { [Player]: Watched } = {}
local folder: Folder? = nil
local started = false

local function clear(w: Watched)
	for _, thing in w.things do
		thing.model:Destroy()
	end
	table.clear(w.things)
end

local function drop(racer: Player)
	local w = watched[racer]
	if w then
		watched[racer] = nil
		clear(w)
		if w.arrows then
			w.arrows.destroy()
		end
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
	local w: Watched = { model = model, race = race, tier = tier, began = began, s = 0, slide = 0, running = false, follow = nil, arrows = nil, full = false, things = {} }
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

-- What lies on their course, from a little behind them to a little ahead.
local function showThings(w: Watched, follow: RaceFollow.Follow, tick: number, groundY: number)
	local up = Vector3.new(0, groundY + LIFT, 0)
	local now = os.clock()
	for _, o in follow.course do
		local inSight = w.full and o.s > follow.s - BEHIND and o.s < follow.s + AHEAD and not follow.taken[o.index]
		local thing: Thing? = w.things[o.index]
		if not inSight then
			if thing then
				thing.model:Destroy()
				w.things[o.index] = nil
			end
			continue
		end
		if not thing then
			local at = (Layout.trackAt(o.s, Layout.laneOffset(o.lane)) + up) * CFrame.Angles(0, math.pi, 0)
			local model = Models.race(w.tier, MODEL[o.kind], at, folder)
			if not model then
				continue
			end
			thing = { model = model, hitAt = nil, hitLane = o.lane }
			w.things[o.index] = thing :: Thing
		end
		local it = thing :: Thing
		if follow.hit[o.index] and not it.hitAt then
			it.hitAt = now
			it.hitLane = RoosterRace.laneOf(o, RoosterRace.TIERS[w.tier], tick)
		end
		local hitAt = it.hitAt
		if hitAt and o.kind ~= "mud" then
			local t = math.min((now - hitAt) / KNOCK, 1)
			local spot = Layout.trackAt(o.s + t * 6, Layout.laneOffset(it.hitLane)) + up
			it.model:PivotTo(spot * CFrame.new(0, math.sin(t * math.pi) * 2, 0) * CFrame.Angles(-t * math.pi / 2, math.pi, 0))
		elseif o.kind == "roller" then
			local across = Layout.laneOffset(RoosterRace.laneOf(o, RoosterRace.TIERS[w.tier], tick))
			local spot = (Layout.trackAt(o.s, across) + up) * CFrame.Angles(0, math.pi, 0)
			it.model:PivotTo(spot * CFrame.new(0, ROLLER_RADIUS, 0) * CFrame.Angles(0, 0, -across / ROLLER_RADIUS) * CFrame.new(0, -ROLLER_RADIUS, 0))
		end
	end
end

local function rootOf(racer: Player): BasePart?
	local character = racer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root else nil
end

-- Their obstacles, and the arrows of what they press.
local function showRun(racer: Player, w: Watched, tick: number, groundY: number)
	local follow = w.follow
	local root = rootOf(racer)
	if not follow or not root then
		clear(w)
		return
	end
	local pressed = RaceFollow.step(follow, root.Position, tick, os.clock())
	for _, button in pressed do
		local arrows = w.arrows
		if not arrows or arrows.root ~= root then
			if arrows then
				arrows.destroy()
			end
			arrows = WatchArrows.race(root)
			w.arrows = arrows
		end
		(arrows :: WatchArrows.Race).press(button)
	end
	showThings(w, follow, tick, groundY)
end

type Near = { w: Watched, away: number }
-- The racers nearest the camera are shown in full.
local function choose(eye: Vector3)
	local near: { Near } = {}
	for racer, w in watched do
		local root = rootOf(racer)
		local away = if root then (root.Position - eye).Magnitude else math.huge
		if away < FULL_SEE then
			table.insert(near, { w = w, away = if w.full then away - KEEP else away })
		end
		w.full = false
	end
	table.sort(near, function(a: Near, b: Near): boolean
		return a.away < b.away
	end)
	for i = 1, math.min(FULL, #near) do
		near[i].w.full = true
	end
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
	local seed = racer:GetAttribute("RaceSeed")
	if type(seed) == "number" and not (now.follow and now.follow.seed == seed) then
		clear(now)
		now.follow = RaceFollow.new(seed, tier, if rolling then now.follow else nil)
	end
	now.race, now.began = race, began
	now.slide *= math.exp(-SETTLE * dt)
	now.s = s + now.slide
	now.running = not paused and s > 0 and s < RoosterRace.DISTANCE
	now.model:PivotTo(Layout.trackAt(now.s, Layout.ROOSTER_OFFSET) + Vector3.new(0, groundY, 0))
	showRun(racer, now, tick, groundY)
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
	choose(camera.CFrame.Position)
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
