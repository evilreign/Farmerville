--!strict
-- The rooster race: the whole game as plain numbers, one fixed step at a time.
-- The client steps it as you play; the server steps the same thing again from
-- what you pressed, so it works out what you earned itself (docs/TRAINING.md).
--
-- You run by yourself, on a course of your own round Farmerville (LongCourse) that others
-- see as laps of the oval. Left and right change lane, jump clears hurdles
-- and mud. Bales have to be dodged, and so do rollers, which cross from lane to
-- lane. Golden corn is a burst of speed, and so is clearing a hurdle at the last
-- moment. Beat the rooster. (What each of them looks like depends on the tier:
-- Training/RaceThemes.)
--
-- Two of the rows are surprises: a stampede of bulls that crosses the track, and a tornado that
-- sweeps two lanes and leaves the third alone. Neither can be jumped, and neither is ever on
-- a bridge or right after one, where you would see it late. The racer gets a sign and a shout first.
--
-- On one bridge a race the boards give way ahead of you, in whichever lane you are in or heading
-- for just before you get there. Go round the hole: jumping does not help. Whoever falls in
-- climbs out at its far end, some seconds later.
--
-- Every row you get past cleanly and every corn you grab adds one to your streak, and
-- so does a close call: getting out of the way of something at the last moment, which is a
-- little burst of speed too. The streak pays more XP the longer it is, up to MOST. A tumble
-- puts it back to nothing. On Auto it goes on into the next race.
--
-- `base` is how much of the round's XP you have earned so far, 0 to 1. `share` is what is paid:
-- the same with the streak's extra, up to MAX_SHARE. A good player gets about as much as
-- without a streak (PAYS), so the race stays level with the bull (docs/LEVELS.md).
--
-- Only + - * / and comparisons, so every machine gets the same answer.

local Bridges = require(script.Parent.Bridges)
local Config = require(script.Parent.Config)
local Layout = require(script.Parent.Parent.Config.TrainingLayout)

local RoosterRace = {}
RoosterRace.__index = RoosterRace

local TICK = Config.TICK
RoosterRace.TICK = TICK
RoosterRace.LAPS = 3 -- of the oval, as others see it: a race starts and ends at its line
RoosterRace.MAX_LEG_RATE = 2.6 -- above this a chicken's legs are a blur
RoosterRace.DISTANCE = Layout.TRACK_LENGTH * RoosterRace.LAPS
RoosterRace.ACCEL = 17 -- studs per second squared
RoosterRace.LANE_EASE = 18 -- how quickly you ease into another lane: over the line between two after 0.1 s, there after 0.3
RoosterRace.JUMP_TICKS = 19
RoosterRace.JUMP_CLEAR_FROM = 2 -- in the air enough to clear things from this step of the jump...
RoosterRace.JUMP_CLEAR_TO = 17 -- ...to this one
RoosterRace.PERFECT_TICKS = 6 -- jumped at most this many steps before the hurdle
RoosterRace.LOOSE_CORN = 0.75 -- how often there is one between two rows as well
RoosterRace.BOOST_TICKS = 12 -- short, for there are many: all of them make a race as quick as half as many of 32 did
RoosterRace.BOOST = 1.32
RoosterRace.PERFECT_BOOST_TICKS = 15
RoosterRace.CLOSE_TICKS = 9 -- out of its way at most this many steps before you pass it: a close call
RoosterRace.CLOSE_BOOST_TICKS = 7 -- shorter still, or races would get shorter and pay more a minute
RoosterRace.SAFE_TICKS = 24 -- after a tumble nothing can trip you for this long
RoosterRace.MAX_TICKS = 80 * 30 -- with the countdown and Config.LATE_SLACK, less than Config.ROUND_LIMIT
RoosterRace.FIRST_ROW = 46
RoosterRace.LAST_ROW = 22 -- nothing this close to the finish
RoosterRace.HOLE = 12 -- studs of boards that give way
RoosterRace.HOLE_SEEN = 0.95 -- seconds before it that they do, for a runner at full speed...
RoosterRace.HOLE_NEAR = 26 -- ...but no closer than this
RoosterRace.FALL_TICKS = 38 -- from falling in to running again
RoosterRace.HERD = 4 -- lanes from one bull of a stampede to the next: there is always a way between them
RoosterRace.SURPRISES = { 0.2, 0.52 } -- how far into a race each of the two may come

-- Lane 1 is the inside of the oval, which is on your right as you run.
RoosterRace.LEFT = 1
RoosterRace.RIGHT = 2
RoosterRace.JUMP = 3

-- Shares of a round's XP; they add up to 1.
RoosterRace.ROW_SHARE = 0.6 -- all the rows together
RoosterRace.CORN_SHARE = 0.15 -- all the corn together, however much there is
RoosterRace.PERFECT_SHARE = 0.1 -- for a last-moment jump over 6 hurdles in 10
RoosterRace.FINISH_SHARE = 0.05
RoosterRace.WIN_SHARE = 0.1
-- The hot streak, as on the bull (BullRide), but there is three times as much to get right in a race.
RoosterRace.EXTRA = 0.02 -- each thing in a row pays this much more XP...
RoosterRace.MOST = 0.4 -- ...up to this much
RoosterRace.HOT = 5 -- things in a row that make a hot streak, which shows
RoosterRace.PAYS = 0.78 -- of the XP, without a streak
RoosterRace.MAX_SHARE = RoosterRace.PAYS * (1 + RoosterRace.MOST)
-- What a step leaves of it: e^-EASED, without math.exp, which not every machine rounds the same.
local EASED = RoosterRace.LANE_EASE * TICK
local LANE_DECAY = 1 / (1 + EASED + 0.48 * EASED * EASED + 0.235 * EASED * EASED * EASED)

export type Tier = {
	speed: number, -- your running speed, studs per second
	rooster: number, -- the rooster's speed as a share of yours
	gap: number, -- studs between obstacle rows
	-- How often each kind of row comes up, out of their sum.
	bales: number,
	hurdles: number,
	mixed: number, -- a bale, a hurdle and mud side by side
	corn: number,
	rollers: number,
	rollSpeed: number, -- lanes per second
}
RoosterRace.TIERS = {
	{ speed = 26, rooster = 0.93, gap = 30, bales = 36, hurdles = 26, mixed = 20, corn = 18, rollers = 0, rollSpeed = 0 },
	{ speed = 26.5, rooster = 0.935, gap = 30, bales = 30, hurdles = 32, mixed = 18, corn = 20, rollers = 0, rollSpeed = 0 },
	{ speed = 27, rooster = 0.94, gap = 30, bales = 30, hurdles = 34, mixed = 18, corn = 18, rollers = 0, rollSpeed = 0 },
	{ speed = 28, rooster = 0.943, gap = 30, bales = 30, hurdles = 30, mixed = 20, corn = 18, rollers = 4, rollSpeed = 0.5 },
	{ speed = 28.5, rooster = 0.945, gap = 30, bales = 26, hurdles = 28, mixed = 20, corn = 18, rollers = 8, rollSpeed = 0.6 },
	{ speed = 29.5, rooster = 0.948, gap = 30, bales = 24, hurdles = 28, mixed = 18, corn = 16, rollers = 12, rollSpeed = 0.7 },
	{ speed = 30, rooster = 0.95, gap = 30, bales = 24, hurdles = 26, mixed = 18, corn = 16, rollers = 16, rollSpeed = 0.7 },
	{ speed = 31, rooster = 0.955, gap = 30.5, bales = 26, hurdles = 24, mixed = 20, corn = 16, rollers = 14, rollSpeed = 0.8 },
	{ speed = 31.5, rooster = 0.96, gap = 30.5, bales = 24, hurdles = 26, mixed = 20, corn = 15, rollers = 15, rollSpeed = 0.8 },
	{ speed = 32.5, rooster = 0.963, gap = 31, bales = 20, hurdles = 28, mixed = 20, corn = 15, rollers = 17, rollSpeed = 0.9 },
	{ speed = 33, rooster = 0.965, gap = 31, bales = 18, hurdles = 26, mixed = 22, corn = 14, rollers = 20, rollSpeed = 0.9 },
	{ speed = 34, rooster = 0.968, gap = 31.5, bales = 20, hurdles = 24, mixed = 24, corn = 14, rollers = 18, rollSpeed = 1 },
	{ speed = 34.5, rooster = 0.97, gap = 31.5, bales = 22, hurdles = 22, mixed = 26, corn = 13, rollers = 17, rollSpeed = 1 },
	{ speed = 35.5, rooster = 0.973, gap = 32, bales = 24, hurdles = 22, mixed = 26, corn = 12, rollers = 16, rollSpeed = 1.1 },
	{ speed = 36, rooster = 0.975, gap = 32, bales = 24, hurdles = 20, mixed = 28, corn = 12, rollers = 16, rollSpeed = 1.1 },
	{ speed = 37, rooster = 0.98, gap = 32.5, bales = 18, hurdles = 22, mixed = 26, corn = 13, rollers = 21, rollSpeed = 1.2 },
	{ speed = 38, rooster = 0.985, gap = 33, bales = 14, hurdles = 24, mixed = 22, corn = 14, rollers = 26, rollSpeed = 1.3 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 16, hurdles = 22, mixed = 24, corn = 13, rollers = 28, rollSpeed = 1.4 },
	-- World 2: as long and as fast as the 18th, because a round's pay rests on its length. What lies on the course differs.
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 16, hurdles = 24, mixed = 24, corn = 13, rollers = 26, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 18, hurdles = 22, mixed = 22, corn = 13, rollers = 28, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 20, hurdles = 22, mixed = 24, corn = 13, rollers = 24, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 16, hurdles = 20, mixed = 26, corn = 13, rollers = 28, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 14, hurdles = 26, mixed = 24, corn = 13, rollers = 26, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 18, hurdles = 24, mixed = 22, corn = 13, rollers = 26, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 16, hurdles = 26, mixed = 22, corn = 13, rollers = 26, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 22, hurdles = 20, mixed = 24, corn = 13, rollers = 24, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 14, hurdles = 24, mixed = 24, corn = 13, rollers = 28, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 18, hurdles = 22, mixed = 26, corn = 13, rollers = 24, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 16, hurdles = 24, mixed = 22, corn = 13, rollers = 28, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 20, hurdles = 20, mixed = 24, corn = 13, rollers = 26, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 16, hurdles = 22, mixed = 26, corn = 13, rollers = 26, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 20, hurdles = 22, mixed = 22, corn = 13, rollers = 26, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 14, hurdles = 24, mixed = 26, corn = 13, rollers = 26, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 18, hurdles = 20, mixed = 24, corn = 13, rollers = 28, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 16, hurdles = 26, mixed = 24, corn = 13, rollers = 24, rollSpeed = 1.4 },
	{ speed = 39, rooster = 0.987, gap = 33.5, bales = 16, hurdles = 22, mixed = 24, corn = 13, rollers = 28, rollSpeed = 1.4 },
} :: { Tier }

export type ObstacleKind = "hurdle" | "bale" | "mud" | "corn" | "roller" | "bull" | "tornado" | "hole"
-- row: which row it belongs to; 0 = a loose corn between rows.
-- phase: where in its crossing a roller starts.
-- way: 1 or -1, the way the bulls run: up through the lanes, or down.
-- open: a hole that is there. Until then its lane means nothing.
-- bridge: it stands on one, and looks the part. swings: a roller that hangs from above.
export type Obstacle = { s: number, lane: number, kind: ObstacleKind, index: number, row: number, phase: number, way: number, bridge: boolean, swings: boolean, open: boolean? }
export type Event = { kind: string, obstacle: Obstacle? }

export type Sim = typeof(setmetatable(
	{} :: {
		tier: Tier,
		seed: number,
		tick: number,
		s: number,
		v: number,
		lane: number, -- where you are heading, 1 to 3 from the inside
		lanePos: number, -- where you are
		laneV: number, -- how fast you go across, lanes per second
		jump: number, -- steps into a jump, 0 = on the ground
		boost: number,
		safe: number,
		falling: number, -- steps until they are out of the hole again
		hole: Obstacle?, -- the one they are beside
		rolling: boolean, -- it follows another race on auto: nobody starts from a standstill
		rooster: number,
		roosterDone: number?, -- the step it crossed the line
		obstacles: { Obstacle },
		nextObstacle: number,
		rows: number,
		hurdles: number,
		cornTotal: number,
		rowHit: boolean, -- tripped in the row you are passing
		rowClose: boolean, -- got out of the way of something in it at the last moment
		movedFrom: number, -- where you were across the track when you last changed lane...
		movedAt: number, -- ...and on which step
		streak: number, -- things right in a row, those of the races before on Auto included
		closes: number, -- close calls
		base: number, -- share of the full XP earned, without the streak's extra: 0 to 1
		share: number, -- what is paid, with it: up to MAX_SHARE
		corn: number,
		hits: number,
		perfects: number,
		cleared: number,
		events: { Event }, -- what happened this step (for effects)
		done: boolean,
		won: boolean,
	},
	RoosterRace
))

-- Which half of the way round Farmerville a race runs: 0 or 1. The server picks the seeds
-- so that they take turns (TrainingService).
function RoosterRace.half(seed: number): number
	return seed % 2
end

-- Rows of obstacles. Every row leaves a way through: a free lane or something
-- to jump. There is one on top of every bridge, and never one just over the top, where
-- you would see it late: those next to it are a normal gap away.
local CLOSEST, FURTHEST = 0.9, 1.25 -- of the tier's gap
local ON_BOARDS = 2 -- studs onto a bridge from its foot
local OVERDUE = 60
-- Which bridge's boards give way in a race: where its middle is, or nil if none of them is whole in it.
-- `turn`: whose turn it is before the first. Never the one with something that swings.
local SWINGS = 2 -- what is left of the turn, by three, for that one
local function weakBridge(seed: number, turn: number): number?
	local from = RoosterRace.half(seed) * RoosterRace.DISTANCE
	local whole = {}
	for _, bridge in Bridges.LIST do
		local there = bridge.s - from
		if there <= 0 then
			continue
		end
		turn += 1
		if turn % 3 == SWINGS then
			continue
		end
		if there - Bridges.REACH > RoosterRace.FIRST_ROW and there + Bridges.REACH < RoosterRace.DISTANCE then
			table.insert(whole, there)
		end
	end
	return whole[math.floor(seed / 2) % math.max(1, #whole) + 1]
end
local CLEAR_BEFORE, CLEAR_AFTER = 52, 16 -- studs without a bridge round a surprise
local function nextTo(ways: { number }, lane: number): boolean
	for _, way in ways do
		if math.abs(way - lane) <= 1 then
			return true
		end
	end
	return false
end
function RoosterRace.course(seed: number, tierIndex: number): { Obstacle }
	local tier = RoosterRace.TIERS[tierIndex]
	local rng = Random.new(seed)
	local out: { Obstacle } = {}
	local s = RoosterRace.FIRST_ROW
	local row = 0
	local from = RoosterRace.half(seed) * RoosterRace.DISTANCE
	local function add(at: number, lane: number, kind: ObstacleKind, inRow: number, phase: number?, swings: boolean?, way: number?)
		local there = from + at
		table.insert(out, {
			s = at,
			lane = lane,
			kind = kind,
			index = #out + 1,
			row = inRow,
			phase = phase or 0,
			way = way or 1,
			bridge = Bridges.between(there + ON_BOARDS, there - ON_BOARDS) ~= nil,
			swings = swings == true,
		})
	end
	local bales = tier.bales
	local hurdles = bales + tier.hurdles
	local mixed = hurdles + tier.mixed
	local corn = mixed + tier.corn
	local total = corn + tier.rollers
	-- What is on top of the bridges takes turns: something to go round, something to jump
	-- and, where things roll at all, something that swings.
	local turn = rng:NextInteger(0, 2)
	local bridge = Bridges.after(from) -- the next one to come
	local weak = weakBridge(seed, turn)
	-- The lanes that lead through the row before (all of them when you jump it), and where it was.
	local before: { number }?, beforeAt = nil, 0
	local clear = 0 -- no loose corn before this: it would hang over the hole
	-- Drawn apart from the rest, so that they change nothing about the other rows.
	local fate = Random.new(seed + 104729)
	local surprises: { ObstacleKind } = if fate:NextNumber() < 0.5 then { "bull", "tornado" } else { "tornado", "bull" }
	local due = {}
	for i, share in RoosterRace.SURPRISES do
		due[i] = (share + fate:NextNumber(0, 0.12)) * RoosterRace.DISTANCE
	end
	local surprised = 0
	while s < RoosterRace.DISTANCE - RoosterRace.LAST_ROW do
		local top, gives = false, false
		if bridge and from + s > bridge.s - tier.gap * CLOSEST then
			s = bridge.s - from
			bridge = Bridges.after(bridge.s)
			turn += 1
			top = true
			gives = s == weak
		end
		row += 1
		-- The first rows teach one thing each: dodge, jump, corn.
		local roll = rng:NextNumber() * total
		roll = if top then ({ 0, bales, if tier.rollers > 0 then corn else hurdles })[turn % 3 + 1]
			elseif row == 1 then 0
			elseif row == 2 then bales
			elseif row == 3 then mixed
			else roll
		local free = rng:NextInteger(1, 3)
		local ways = if roll < bales then { free }
			elseif roll < hurdles then { 1, 2, 3 }
			elseif roll < mixed then { free, 6 - free - (free % 3 + 1) }
			elseif roll < corn then { free }
			else {} -- a roller: which side is free depends on when you get there
		-- A row of corn stays, or there would be too few boosts, unless the surprise is long overdue.
		local surprise: ObstacleKind? = nil
		if not top and due[surprised + 1] and s >= due[surprised + 1] + (if roll >= mixed and roll < corn then OVERDUE else 0) and not Bridges.between(from + s - CLEAR_BEFORE, from + s + CLEAR_AFTER) then
			surprised += 1
			surprise = surprises[surprised]
			if surprise == "tornado" then
				free = if fate:NextNumber() < 0.5 then 1 else 3
			end
			ways = if surprise == "tornado" then { free } else {}
		end
		if gives then
			ways = { 1, 2, 3 }
		end
		-- Loose corn halfway between two rows, at most a lane from a way through each, so
		-- that you can get every one.
		if before and rng:NextNumber() < RoosterRace.LOOSE_CORN then
			local lanes = {}
			for lane = 1, 3 do
				if lane == 2 or nextTo(before, lane) and nextTo(ways, lane) then -- the middle is next to every lane
					table.insert(lanes, lane)
				end
			end
			add(math.max(beforeAt + (s - beforeAt) * (if gives then 0.4 else 0.5), clear), lanes[rng:NextInteger(1, #lanes)], "corn", 0)
		end
		before, beforeAt = ways, s
		if gives then
			add(s, 2, "hole", row)
			clear = s + RoosterRace.HOLE + 7
			if roll >= corn then
				rng:NextNumber() -- what the roller would have drawn, so that the rest stays as it was
			end
		elseif surprise == "tornado" then -- `lane` is the first of the two it sweeps
			add(s, if free == 1 then 2 else 1, "tornado", row, fate:NextNumber(0, 2))
		elseif surprise == "bull" then
			add(s, 2, "bull", row, fate:NextNumber(0, RoosterRace.HERD), false, if fate:NextNumber() < 0.5 then 1 else -1)
		elseif roll < bales then -- blocked in every lane but one
			for lane = 1, 3 do
				if lane ~= free then
					add(s, lane, "bale", row)
				end
			end
		elseif roll < hurdles then -- a hurdle right across
			for lane = 1, 3 do
				add(s, lane, "hurdle", row)
			end
		elseif roll < mixed then -- one of each
			local other = free % 3 + 1
			add(s, free, "hurdle", row)
			add(s, other, "bale", row)
			add(s, 6 - free - other, "mud", row)
		elseif roll < corn then
			add(s, free, "corn", row)
			add(s, free % 3 + 1, "mud", row)
		else
			add(s, 2, "roller", row, rng:NextNumber(0, 4), top)
		end
		s += tier.gap * rng:NextNumber(CLOSEST, FURTHEST)
	end
	return out
end

-- How quickly the bulls of a stampede cross, lanes per second.
function RoosterRace.herdSpeed(tier: Tier): number
	return 2 + tier.rollSpeed * 0.5
end

-- Which lane an obstacle is in at a step (fractions while a roller crosses). Of a stampede:
-- where the bull nearest to the lane `near` is, which can be beyond the track.
local SWEEP = 0.9 -- how often a tornado goes from one of its lanes to the other in a second
local SWING = 0.8 -- how long it takes for one swing, so that it is not much quicker than a roller
function RoosterRace.laneOf(o: Obstacle, tier: Tier, tick: number, near: number?): number
	if o.kind == "bull" then
		local lane = near or 2
		local d = (o.phase + o.way * tick * TICK * RoosterRace.herdSpeed(tier) - lane) % RoosterRace.HERD
		return lane + (if d < RoosterRace.HERD / 2 then d else d - RoosterRace.HERD)
	elseif o.kind == "tornado" then
		local w = (o.phase + tick * TICK * SWEEP) % 2
		local u = if w < 1 then w else 2 - w
		return o.lane + u * u * (3 - 2 * u)
	end
	if o.kind ~= "roller" then
		return o.lane
	end
	if o.swings then -- slow at the ends and quick in the middle, like anything on a rope
		local w = (o.phase + tick * TICK * tier.rollSpeed * SWING) % 4
		local u = if w < 2 then w / 2 else 2 - w / 2
		return 1 + 2 * u * u * (3 - 2 * u)
	end
	local t = (o.phase + tick * TICK * tier.rollSpeed) % 4
	return if t < 2 then 1 + t else 5 - t
end

function RoosterRace.new(seed: number, tierIndex: number): Sim
	local obstacles = RoosterRace.course(seed, tierIndex)
	local corn, hurdles, rows = 0, 0, 0
	local lastHurdle = 0
	for _, o in obstacles do
		rows = math.max(rows, o.row)
		if o.kind == "corn" then
			corn += 1
		elseif o.kind == "hurdle" and o.row ~= lastHurdle then
			hurdles += 1
			lastHurdle = o.row
		end
	end
	local tier = RoosterRace.TIERS[tierIndex]
	return setmetatable({
		tier = tier,
		seed = seed,
		tick = 0,
		s = 0,
		v = tier.speed * 0.4,
		lane = 2,
		lanePos = 2,
		laneV = 0,
		jump = 0,
		boost = 0,
		safe = 0,
		falling = 0,
		hole = nil :: Obstacle?,
		rolling = false,
		rooster = 0,
		roosterDone = nil :: number?,
		obstacles = obstacles,
		nextObstacle = 1,
		rows = rows,
		hurdles = hurdles,
		cornTotal = corn,
		rowHit = false,
		rowClose = false,
		movedFrom = 2,
		movedAt = -RoosterRace.CLOSE_TICKS - 1,
		streak = 0,
		closes = 0,
		base = 0,
		share = 0,
		corn = 0,
		hits = 0,
		perfects = 0,
		cleared = 0,
		events = {},
		done = false,
		won = false,
	}, RoosterRace) :: any
end

-- Auto: the next race, run straight on from the finish line of the last one.
function RoosterRace.carryOn(old: Sim, seed: number, tierIndex: number): Sim
	local sim = RoosterRace.new(seed, tierIndex)
	sim.rolling = true
	sim.s = math.max(0, old.s - RoosterRace.DISTANCE)
	sim.v, sim.boost, sim.jump, sim.safe = old.v, old.boost, old.jump, old.safe
	sim.lane, sim.lanePos, sim.laneV = old.lane, old.lanePos, old.laneV
	sim.streak, sim.movedFrom, sim.movedAt = old.streak, old.movedFrom, old.movedAt - old.tick
	return sim
end

-- The extra XP that the streak is worth now, 0 to MOST.
function RoosterRace.bonus(self: Sim): number
	return math.min(RoosterRace.MOST, self.streak * RoosterRace.EXTRA)
end

local function earn(self: Sim, part: number)
	self.base = math.min(1, self.base + part)
	self.share = math.min(RoosterRace.MAX_SHARE, self.share + part * RoosterRace.PAYS * (1 + RoosterRace.bonus(self)))
end

-- How near is a hit: in lanes, from the middle of it.
function RoosterRace.reach(o: Obstacle): number
	return if o.kind == "roller" or o.kind == "bull" then 0.6 elseif o.kind == "tornado" then 0.7 else 0.5
end
local reach = RoosterRace.reach

local function fall(self: Sim, o: Obstacle)
	self.hits += 1
	self.streak, self.boost, self.jump = 0, 0, 0
	self.falling = RoosterRace.FALL_TICKS
	self.lane = o.lane -- straight down, and out at the end
	self.hole = nil
	table.insert(self.events, { kind = "hole", obstacle = o })
end

local function meet(self: Sim, o: Obstacle)
	local lane = RoosterRace.laneOf(o, self.tier, self.tick, self.lanePos)
	local near = math.abs(self.lanePos - lane) < reach(o)
	if near then
		local flying = self.jump >= RoosterRace.JUMP_CLEAR_FROM and self.jump <= RoosterRace.JUMP_CLEAR_TO
		if o.kind == "corn" then
			self.corn += 1
			earn(self, RoosterRace.CORN_SHARE / self.cornTotal)
			self.streak += 1
			self.boost = math.max(self.boost, RoosterRace.BOOST_TICKS)
			table.insert(self.events, { kind = "corn", obstacle = o })
		elseif (o.kind == "hurdle" or o.kind == "mud") and flying then
			if o.kind == "hurdle" and self.jump <= RoosterRace.PERFECT_TICKS then
				self.perfects += 1
				local enough = math.max(self.hurdles * 0.6, 1)
				earn(self, RoosterRace.PERFECT_SHARE * math.max(0, math.min(1, enough - self.perfects + 1)) / enough)
				self.boost = math.max(self.boost, RoosterRace.PERFECT_BOOST_TICKS)
				table.insert(self.events, { kind = "perfect", obstacle = o })
			else
				table.insert(self.events, { kind = "clear", obstacle = o })
			end
		elseif o.kind == "hole" then -- in the air or not
			self.rowHit = true
			fall(self, o)
		elseif self.safe <= 0 then
			self.hits += 1
			self.rowHit = true
			self.streak = 0
			self.boost = 0
			self.safe = RoosterRace.SAFE_TICKS
			self.v *= if o.kind == "hurdle" then 0.45 elseif o.kind == "mud" then 0.55 else 0.25
			table.insert(self.events, { kind = o.kind, obstacle = o })
		end
	elseif o.kind ~= "corn" and o.kind ~= "hurdle" and self.tick - self.movedAt <= RoosterRace.CLOSE_TICKS and math.abs(self.movedFrom - RoosterRace.laneOf(o, self.tier, self.tick, self.movedFrom)) < reach(o) then
		self.rowClose = true -- it would have hit you where you were a moment ago
	end
	-- The last one in its row: did you get past cleanly?
	local after = self.obstacles[o.index + 1]
	if o.row > 0 and not (after and after.row == o.row) then
		if not self.rowHit then
			self.cleared += 1
			earn(self, RoosterRace.ROW_SHARE / self.rows)
			self.streak += 1
			if self.rowClose then
				self.closes += 1
				self.streak += 1
				self.boost = math.max(self.boost, RoosterRace.CLOSE_BOOST_TICKS)
				table.insert(self.events, { kind = "close", obstacle = o })
			end
		end
		self.rowHit, self.rowClose = false, false
	end
end

-- How far the rooster has got after `tick` steps (fractions are fine). It runs the same
-- whatever the racer does, so anyone watching can work it out. Matches step().
function RoosterRace.roosterAt(tierIndex: number, tick: number, rolling: boolean): number
	local tier = RoosterRace.TIERS[tierIndex]
	local t = math.max(0, tick)
	local slow = if rolling then 0 else math.min(t, 29) -- the steps of its start
	local steps = slow * 0.5 + slow * (slow + 1) / 120 + (t - slow)
	return math.min(steps * tier.speed * tier.rooster * TICK, RoosterRace.DISTANCE)
end

-- One step, with the action pressed on it (or nil).
function RoosterRace.step(self: Sim, action: number?)
	if self.done then
		return
	end
	table.clear(self.events)
	self.tick += 1
	local lane = self.lane
	if self.falling > 0 then
		action = nil
	end
	if action == RoosterRace.LEFT then
		self.lane = math.min(3, self.lane + 1)
	elseif action == RoosterRace.RIGHT then
		self.lane = math.max(1, self.lane - 1)
	elseif action == RoosterRace.JUMP and self.jump == 0 then
		self.jump = 1
		table.insert(self.events, { kind = "jump" })
	end
	if self.lane ~= lane then
		self.movedFrom, self.movedAt = self.lanePos, self.tick
	end
	if self.jump > 0 then
		self.jump += 1
		if self.jump > RoosterRace.JUMP_TICKS then
			self.jump = 0
			table.insert(self.events, { kind = "land" })
		end
	end
	-- A critically damped spring: it sets off and arrives gently, and a press halfway across
	-- bends the way you are going instead of breaking it off.
	local gap = self.lanePos - self.lane
	local pull = (self.laneV + RoosterRace.LANE_EASE * gap) * TICK
	self.laneV = (self.laneV - RoosterRace.LANE_EASE * pull) * LANE_DECAY
	self.lanePos = self.lane + (gap + pull) * LANE_DECAY

	local top = self.tier.speed * (if self.boost > 0 then RoosterRace.BOOST else 1)
	self.boost = math.max(0, self.boost - 1)
	self.safe = math.max(0, self.safe - 1)
	if self.v < top then
		self.v = math.min(top, self.v + RoosterRace.ACCEL * TICK)
	else
		self.v = math.max(top, self.v - RoosterRace.ACCEL * TICK)
	end
	if self.falling > 0 then
		-- Along the bottom to the far end of the hole, and out with a scramble.
		local o = self.obstacles[self.nextObstacle - 1]
		self.s += math.max(0, o.s + RoosterRace.HOLE + 1 - self.s) / self.falling
		self.v = self.tier.speed * 0.25
		self.falling -= 1
		if self.falling == 0 then
			self.safe = RoosterRace.SAFE_TICKS
			table.insert(self.events, { kind = "out", obstacle = o })
		end
	else
		self.s += self.v * TICK
	end

	-- The rooster: quick off the line, then steady.
	if not self.roosterDone then
		self.rooster += self.tier.speed * self.tier.rooster * (if self.tick < 30 and not self.rolling then 0.5 + self.tick / 60 else 1) * TICK
		if self.rooster >= RoosterRace.DISTANCE then
			self.roosterDone = self.tick
		end
	end

	-- The boards give way in the lane they are in, or nearly in.
	for i = self.nextObstacle, #self.obstacles do
		local o = self.obstacles[i]
		if o.s > self.s + math.max(RoosterRace.HOLE_NEAR, self.tier.speed * RoosterRace.HOLE_SEEN) then
			break
		elseif o.kind == "hole" and not o.open then
			o.open, o.lane = true, self.lane
			table.insert(self.events, { kind = "crack", obstacle = o })
		end
	end
	while true do
		local o = self.obstacles[self.nextObstacle]
		if not o or o.s > self.s then
			break
		end
		self.nextObstacle += 1
		meet(self, o)
		if o.kind == "hole" and self.falling == 0 then
			self.hole = o
		end
	end
	-- Beside the hole they can still step into it.
	local hole = self.hole
	if hole then
		if self.s > hole.s + RoosterRace.HOLE then
			self.hole = nil
		elseif self.jump == 0 and math.abs(self.lanePos - hole.lane) < reach(hole) then
			fall(self, hole)
		end
	end

	if self.s >= RoosterRace.DISTANCE then
		self.done = true
		self.won = self.roosterDone == nil
		earn(self, RoosterRace.FINISH_SHARE + (if self.won then RoosterRace.WIN_SHARE else 0))
	elseif self.tick >= RoosterRace.MAX_TICKS then
		self.done = true
	end
end

function RoosterRace.result(self: Sim): Config.Result
	return {
		won = self.won,
		share = self.base, -- the stars are for how well it was run
		ticks = self.tick,
		detail = { hits = self.hits, corn = self.corn, cornTotal = self.cornTotal, perfects = self.perfects, closes = self.closes, cleared = self.cleared, rows = self.rows },
	}
end

-- What the result card says: a title and a line under it.
function RoosterRace.describe(result: Config.Result): (string, string)
	local d = result.detail :: any
	local tumbles = if d.hits == 0 then "No tumbles" elseif d.hits == 1 then "1 tumble" else d.hits .. " tumbles"
	return if result.won then "You beat the rooster!" else "The rooster wins this one",
		string.format("%s, %d of %d corn, %d last-moment %s, %d close %s", tumbles, d.corn, d.cornTotal, d.perfects, if d.perfects == 1 then "jump" else "jumps", d.closes, if d.closes == 1 then "call" else "calls")
end

return RoosterRace
