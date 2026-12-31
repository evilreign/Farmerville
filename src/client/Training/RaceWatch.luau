--!strict
-- Other players' races, as you see them from outside: the rooster each of them is
-- chasing and the obstacles they meet. (Their character is already there.) While you race
-- yourself you see none of it.
--
-- Nothing is sent for the hits: they follow from how the character moves (RaceFollow). To keep phones quick, only the racers nearest the camera have obstacles.
--
--   RaceWatch.start()   once, from the training Controller
--
-- The server describes a race with attributes on the racer (TrainingService):
--   Race          the round's number, set last; nil when they aren't racing
--   RaceTier      the course, so the right chicken at the right speed
--   RaceSeed      what is on the course
--   RaceNext      the same for the race that follows, while Auto is on
--   RaceRolling   it goes straight on from their last one (auto)
--   RaceBegan     server time of its first step, corrected as their steps come in
--   RaceHeat      while they are on a hot streak, what it pays extra: flames at their heels, which
--                 everyone sees who isn't racing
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
local RaceSurprises = require(script.Parent.RaceSurprises)
local Streak = require(script.Parent.Streak)

local RaceWatch = {}

local SEE = 450 -- studs from the camera to the course
local LAG = 0.15 -- seconds another player's character is behind on your screen
local SETTLE = 2.5 -- how fast a jump in where the rooster should be dies away

local FULL = if UserInputService.TouchEnabled then 1 else 3 -- racers with obstacles at a time
local FULL_SEE = 230 -- studs from the camera to such a racer
local KEEP = 25 -- a racer who has them keeps them until another is this much nearer
-- Studs of track with obstacles on it. Together less than a lap (303), or those of two laps would mix.
local AHEAD, BEHIND = 170, 80
local LINGER = 3 -- seconds that they stay after the race is over, about as long as BEHIND takes to run
local FADE, TAKEN_FADE = 1, 0.2 -- seconds that they take to fade in or out, and that corn takes when it is taken
local LIFT = 0.05 -- over the track's own surface
local KNOCK = 0.5 -- seconds that something takes to fall over
local MODEL = { hurdle = "Hurdle", bale = "Bale", mud = "Mud", corn = "Boost", roller = "Roller" }
local ROLLER_RADIUS = 1.9
local FEET = 3 -- how high the middle of a character's root part is, about

type Thing = { model: Model, parts: { BasePart }, clear: number, hitAt: number?, hitLane: number, herd: RaceSurprises.Herd?, tornado: RaceSurprises.Tornado? } -- clear: 1 can't be seen, 0 all there
-- What is on the track for one race.
type Field = { tier: number, began: number, follow: RaceFollow.Follow, things: { [number]: Thing } }
type Watched = {
	model: Model,
	race: number,
	tier: number,
	began: number,
	s: number,
	slide: number,
	running: boolean,
	follow: RaceFollow.Follow?,
	full: boolean, -- has its obstacles
	things: { [number]: Thing },
	ahead: Field?, -- the next race's, on Auto
	heat: number?, -- what their flames show
	flames: { ParticleEmitter },
}

local player = Players.LocalPlayer
local watched: { [Player]: Watched } = {}
local leftover: { { field: Field, ends: number } } = {} -- of races that are over
local folder: Folder? = nil
local started = false

local function clear(things: { [number]: Thing })
	for _, thing in things do
		thing.model:Destroy()
	end
	table.clear(things)
end

local function clearLeftover()
	for _, old in leftover do
		clear(old.field.things)
	end
	table.clear(leftover)
end

-- What is up stays for so many seconds, and then fades out.
local function leave(w: Watched, seconds: number)
	if w.follow and next(w.things) then
		table.insert(leftover, { field = { tier = w.tier, began = w.began, follow = w.follow, things = w.things }, ends = os.clock() + seconds })
		w.things = {}
	end
end

-- They won't run on into the next race after all.
local function leaveAhead(w: Watched)
	local ahead = w.ahead
	if ahead then
		w.ahead = nil
		ahead.began = Workspace:GetServerTimeNow() - LAG -- what rolls goes on from where it waited
		table.insert(leftover, { field = ahead, ends = os.clock() })
	end
end

local function setClear(thing: Thing, clear_: number)
	if thing.clear ~= clear_ then
		thing.clear = clear_
		for _, part in thing.parts do
			part.LocalTransparencyModifier = clear_
		end
	end
end

local function dropFlames(w: Watched)
	for _, e in w.flames do
		local at = e.Parent
		if at then
			at:Destroy()
		end
	end
	w.flames = {}
end

-- heat: what their streak pays extra, nil when it isn't a hot one.
local function showHeat(w: Watched, root: BasePart?, heat: number?)
	local first = w.flames[1]
	if root and heat and not (first and first:IsDescendantOf(root)) then
		dropFlames(w)
		w.flames = Streak.flames(root, Streak.heels(FEET))
	elseif heat == w.heat then
		return
	end
	w.heat = heat
	Streak.heat(w.flames, heat or 0, heat ~= nil)
end

local function drop(racer: Player)
	local w = watched[racer]
	if w then
		watched[racer] = nil
		dropFlames(w)
		leave(w, LINGER)
		leaveAhead(w)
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
	local w: Watched = { model = model, race = race, tier = tier, began = began, s = 0, slide = 0, running = false, follow = nil, full = false, things = {}, ahead = nil, heat = nil, flames = {} }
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

-- What lies on a course, from behind the racer to a little ahead. For one that is over
-- (`from` and `to` are nil), only what is up already, until it `ends`.
local function showThings(w: Field, tick: number, groundY: number, dt: number, from: number?, to: number?, ends: number?)
	local follow = w.follow
	local up = Vector3.new(0, groundY + LIFT, 0)
	local now = os.clock()
	for _, o in follow.course do
		local thing: Thing? = w.things[o.index]
		local inSight = (if from and to then o.s > from and o.s < to else now < (ends or 0)) and not follow.taken[o.index]
		if o.kind == "hole" or not thing and (not inSight or not from) then -- there is no bridge on the oval
			continue
		end
		if not thing then
			local at = (Layout.trackAt(o.s, Layout.laneOffset(o.lane)) + up) * CFrame.Angles(0, math.pi, 0)
			-- A surprise: one row of bulls is enough for whoever only watches.
			local herd = if o.kind == "bull" then RaceSurprises.herd(w.tier, folder, true) else nil
			local tornado = if o.kind == "tornado" then RaceSurprises.tornado(folder, true, true) else nil
			local made = herd or tornado :: any
			local model = if made then made.model else Models.race(w.tier, MODEL[o.kind], at, folder)
			if not model then
				continue
			end
			local parts: { BasePart } = {}
			for _, d in if made then {} else model:GetDescendants() do -- a surprise fades by itself
				if d:IsA("BasePart") then
					table.insert(parts, d)
				end
			end
			thing = { model = model, parts = parts, clear = 0, hitAt = nil, hitLane = o.lane, herd = herd, tornado = tornado }
			w.things[o.index] = thing :: Thing
			setClear(thing :: Thing, 1)
		end
		local it = thing :: Thing
		if inSight then
			setClear(it, math.max(0, it.clear - dt / FADE))
		else
			setClear(it, it.clear + dt / (if follow.taken[o.index] then TAKEN_FADE else FADE))
			if it.clear >= 1 then
				it.model:Destroy()
				w.things[o.index] = nil
				continue
			end
		end
		if it.herd then
			it.herd.place(function(s, offset)
				return Layout.trackAt(s, offset) + up
			end, o, tick, it.clear, 0)
			continue
		elseif it.tornado then
			local across = Layout.laneOffset(RoosterRace.laneOf(o, RoosterRace.TIERS[w.tier], tick))
			it.tornado.place(Layout.trackAt(o.s, across) + up, now, 0, it.clear, across)
			continue
		end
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

-- Their obstacles.
local function showRun(racer: Player, w: Watched, tick: number, groundY: number, dt: number)
	local follow = w.follow
	local root = rootOf(racer)
	if not follow or not root then
		leave(w, 0)
		leaveAhead(w)
		return
	end
	RaceFollow.step(follow, root.Position, tick, os.clock())
	if w.full then
		showThings({ tier = w.tier, began = w.began, follow = follow, things = w.things }, tick, groundY, dt, follow.s - BEHIND, follow.s + AHEAD)
	else
		leave(w, 0)
	end
	-- Over the line they may run straight on: what is there is up in good time.
	local following = racer:GetAttribute("RaceNext")
	local past = follow.s - RoosterRace.DISTANCE
	if not w.full or type(following) ~= "number" or past + AHEAD <= 0 then
		leaveAhead(w)
		return
	end
	if w.ahead and w.ahead.follow.seed ~= following then
		leaveAhead(w)
	end
	local ahead: Field = w.ahead or { tier = w.tier, began = 0, follow = RaceFollow.new(following, w.tier), things = {} }
	w.ahead = ahead
	showThings(ahead, 0, groundY, dt, past - BEHIND, past + AHEAD)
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
		leave(now, LINGER)
		now.follow = RaceFollow.new(seed, tier, if rolling then now.follow else nil)
		if now.ahead and now.ahead.follow.seed == seed then
			now.things, now.ahead = now.ahead.things, nil
		end
	end
	now.race, now.began = race, began
	now.slide *= math.exp(-SETTLE * dt)
	now.s = s + now.slide
	now.running = not paused and s > 0 and s < RoosterRace.DISTANCE
	now.model:PivotTo(Layout.trackAt(now.s, Layout.ROOSTER_OFFSET) + Vector3.new(0, groundY, 0))
	showHeat(now, rootOf(racer), tonumber(racer:GetAttribute("RaceHeat")))
	showRun(racer, now, tick, groundY, dt)
end

local function update(dt: number)
	local camera = Workspace.CurrentCamera
	local centre = Layout.TRACK_CFRAME.Position
	if not camera or player:GetAttribute("Race") ~= nil or (camera.CFrame.Position - centre).Magnitude > SEE then
		for racer in watched do
			drop(racer)
		end
		clearLeftover()
		return
	end
	choose(camera.CFrame.Position)
	local groundY: number? = nil
	local function ground(): number
		local y = groundY
		if not y then
			local start = Layout.trackAt(0).Position
			y = AnimalNav.ground(start.X, start.Z, 0)
			groundY = y
		end
		return y :: number
	end
	for _, racer in Players:GetPlayers() do
		if racer ~= player and (racer:GetAttribute("Race") ~= nil or watched[racer]) then
			show(racer, ground(), dt)
		end
	end
	for i = #leftover, 1, -1 do
		local old = leftover[i]
		-- What rolls or falls over goes on doing so.
		showThings(old.field, (Workspace:GetServerTimeNow() - LAG - old.field.began) / Config.TICK, ground(), dt, nil, nil, old.ends)
		if not next(old.field.things) then
			table.remove(leftover, i)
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
