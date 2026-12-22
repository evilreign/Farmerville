--!strict
-- The rooster race: the whole game as plain numbers, one fixed step at a time,
-- like StumpPull (the server replays it from what you pressed).
--
-- You run two laps by yourself. Left and right change lane, jump clears
-- hurdles and mud. Hay bales have to be dodged. Golden corn is a burst of
-- speed, and so is clearing a hurdle at the last moment. Beat the rooster.

local Config = require(script.Parent.Config)
local Layout = require(script.Parent.Parent.Config.TrainingLayout)

local RoosterRace = {}
RoosterRace.__index = RoosterRace

local TICK = Config.TICK
RoosterRace.LAPS = 2
RoosterRace.DISTANCE = Layout.TRACK_LENGTH * RoosterRace.LAPS
RoosterRace.ACCEL = 17 -- studs per second squared
RoosterRace.LANE_SPEED = 5.2 -- lanes per second
RoosterRace.JUMP_TICKS = 19
RoosterRace.JUMP_CLEAR_FROM = 2 -- in the air enough to clear things from this step of the jump...
RoosterRace.JUMP_CLEAR_TO = 17 -- ...to this one
RoosterRace.PERFECT_TICKS = 6 -- jumped at most this many steps before the hurdle
RoosterRace.BOOST_TICKS = 32
RoosterRace.BOOST = 1.32
RoosterRace.PERFECT_BOOST_TICKS = 15
RoosterRace.SAFE_TICKS = 24 -- after a tumble nothing can trip you for this long
RoosterRace.MAX_TICKS = 55 * 30
RoosterRace.FIRST_ROW = 46
RoosterRace.LAST_ROW = 22 -- nothing this close to the finish

RoosterRace.LEFT = 1
RoosterRace.RIGHT = 2
RoosterRace.JUMP = 3

export type ObstacleKind = "hurdle" | "bale" | "mud" | "corn"
export type Obstacle = { s: number, lane: number, kind: ObstacleKind, index: number }
export type Event = { kind: string, obstacle: Obstacle? }

export type Sim = typeof(setmetatable(
	{} :: {
		tier: Config.RaceTier,
		tick: number,
		s: number,
		v: number,
		lane: number, -- where you are heading, 1 to 3 from the inside
		lanePos: number, -- where you are
		jump: number, -- steps into a jump, 0 = on the ground
		boost: number,
		safe: number,
		rooster: number,
		roosterDone: number?, -- the step it crossed the line
		obstacles: { Obstacle },
		nextObstacle: number,
		cornTotal: number,
		corn: number,
		hits: number,
		perfects: number,
		hurdles: number,
		events: { Event }, -- what happened this step (for effects)
		done: boolean,
		won: boolean,
	},
	RoosterRace
))

-- Rows of obstacles. Every row leaves a way through: a free lane or something
-- to jump.
function RoosterRace.course(seed: number, tierIndex: number): { Obstacle }
	local tier = Config.ROOSTERS[tierIndex]
	local rng = Random.new(seed)
	local out: { Obstacle } = {}
	local function add(s: number, lane: number, kind: ObstacleKind)
		table.insert(out, { s = s, lane = lane, kind = kind, index = #out + 1 })
	end
	local s = RoosterRace.FIRST_ROW
	local row = 0
	while s < RoosterRace.DISTANCE - RoosterRace.LAST_ROW do
		row += 1
		-- The first rows teach one thing each: dodge, jump, corn.
		local roll = if row == 1 then 0.1 elseif row == 2 then 0.5 elseif row == 3 then 0.95 else rng:NextNumber()
		local free = rng:NextInteger(1, 3)
		if roll < 0.36 then -- hay in every lane but one
			for lane = 1, 3 do
				if lane ~= free then
					add(s, lane, "bale")
				end
			end
		elseif roll < 0.62 then -- a hurdle right across
			for lane = 1, 3 do
				add(s, lane, "hurdle")
			end
		elseif roll < 0.82 then -- one of each
			local other = free % 3 + 1
			add(s, free, "hurdle")
			add(s, other, "bale")
			add(s, 6 - free - other, "mud")
		else
			add(s, free, "corn")
			add(s, free % 3 + 1, "mud")
		end
		if roll < 0.82 and rng:NextNumber() < 0.3 then
			add(s + tier.gap * 0.5, rng:NextInteger(1, 3), "corn")
		end
		s += tier.gap * rng:NextNumber(0.9, 1.25)
	end
	return out
end

function RoosterRace.new(seed: number, tierIndex: number): Sim
	local obstacles = RoosterRace.course(seed, tierIndex)
	local corn, hurdles = 0, 0
	local lastRow = 0
	for _, o in obstacles do
		if o.kind == "corn" then
			corn += 1
		elseif o.kind == "hurdle" and o.s ~= lastRow then
			hurdles += 1
			lastRow = o.s
		end
	end
	local tier = Config.ROOSTERS[tierIndex]
	return setmetatable({
		tier = tier,
		tick = 0,
		s = 0,
		v = tier.speed * 0.4,
		lane = 2,
		lanePos = 2,
		jump = 0,
		boost = 0,
		safe = 0,
		rooster = 0,
		roosterDone = nil :: number?,
		obstacles = obstacles,
		nextObstacle = 1,
		cornTotal = corn,
		corn = 0,
		hits = 0,
		perfects = 0,
		hurdles = hurdles,
		events = {},
		done = false,
		won = false,
	}, RoosterRace) :: any
end

local function meet(self: Sim, o: Obstacle)
	if math.abs(self.lanePos - o.lane) >= 0.5 then
		return
	end
	local flying = self.jump >= RoosterRace.JUMP_CLEAR_FROM and self.jump <= RoosterRace.JUMP_CLEAR_TO
	if o.kind == "corn" then
		self.corn += 1
		self.boost = math.max(self.boost, RoosterRace.BOOST_TICKS)
		table.insert(self.events, { kind = "corn", obstacle = o })
	elseif o.kind ~= "bale" and flying then
		if o.kind == "hurdle" and self.jump <= RoosterRace.PERFECT_TICKS then
			self.perfects += 1
			self.boost = math.max(self.boost, RoosterRace.PERFECT_BOOST_TICKS)
			table.insert(self.events, { kind = "perfect", obstacle = o })
		else
			table.insert(self.events, { kind = "clear", obstacle = o })
		end
	elseif self.safe <= 0 then
		self.hits += 1
		self.boost = 0
		self.safe = RoosterRace.SAFE_TICKS
		self.v *= if o.kind == "bale" then 0.25 elseif o.kind == "hurdle" then 0.45 else 0.55
		table.insert(self.events, { kind = o.kind, obstacle = o })
	end
end

-- One step, with the action pressed on it (or nil).
function RoosterRace.step(self: Sim, action: number?)
	if self.done then
		return
	end
	table.clear(self.events)
	self.tick += 1
	if action == RoosterRace.LEFT then
		self.lane = math.max(1, self.lane - 1)
	elseif action == RoosterRace.RIGHT then
		self.lane = math.min(3, self.lane + 1)
	elseif action == RoosterRace.JUMP and self.jump == 0 then
		self.jump = 1
		table.insert(self.events, { kind = "jump" })
	end
	if self.jump > 0 then
		self.jump += 1
		if self.jump > RoosterRace.JUMP_TICKS then
			self.jump = 0
			table.insert(self.events, { kind = "land" })
		end
	end
	local gap = self.lane - self.lanePos
	local move = RoosterRace.LANE_SPEED * TICK
	self.lanePos += math.clamp(gap, -move, move)

	local top = self.tier.speed * (if self.boost > 0 then RoosterRace.BOOST else 1)
	self.boost = math.max(0, self.boost - 1)
	self.safe = math.max(0, self.safe - 1)
	if self.v < top then
		self.v = math.min(top, self.v + RoosterRace.ACCEL * TICK)
	else
		self.v = math.max(top, self.v - RoosterRace.ACCEL * TICK)
	end
	self.s += self.v * TICK

	-- The rooster: quick off the line, then steady.
	if not self.roosterDone then
		self.rooster += self.tier.speed * self.tier.rooster * (if self.tick < 30 then 0.5 + self.tick / 60 else 1) * TICK
		if self.rooster >= RoosterRace.DISTANCE then
			self.roosterDone = self.tick
		end
	end

	while true do
		local o = self.obstacles[self.nextObstacle]
		if not o or o.s > self.s then
			break
		end
		self.nextObstacle += 1
		meet(self, o)
	end

	if self.s >= RoosterRace.DISTANCE then
		self.done = true
		self.won = self.roosterDone == nil
	elseif self.tick >= RoosterRace.MAX_TICKS then
		self.done = true
	end
end

function RoosterRace.result(self: Sim): Config.Result
	local clean = math.max(0, 1 - self.hits / 6)
	local corn = math.min(1, self.corn / math.max(self.cornTotal * 0.7, 1))
	local jumps = math.min(1, self.perfects / math.max(self.hurdles * 0.6, 1))
	return {
		won = self.won,
		score = math.clamp((if self.won then 0.3 else 0) + 0.35 * clean + 0.2 * corn + 0.15 * jumps, 0, 1),
		progress = math.clamp(self.s / RoosterRace.DISTANCE, 0, 1),
		ticks = self.tick,
		detail = { hits = self.hits, corn = self.corn, cornTotal = self.cornTotal, perfects = self.perfects },
	}
end

-- Plays a round from its input: { step, action, step, action, ... }.
RoosterRace.MAX_INPUTS = 3400
function RoosterRace.replay(seed: number, tierIndex: number, inputs: { any }): Config.Result?
	local count = #inputs
	if count > RoosterRace.MAX_INPUTS or count % 2 ~= 0 then
		return nil
	end
	local last = 0
	for i = 1, count, 2 do
		local t, action = inputs[i], inputs[i + 1]
		if type(t) ~= "number" or t % 1 ~= 0 or t <= last or (action ~= 1 and action ~= 2 and action ~= 3) then
			return nil
		end
		last = t
	end
	local sim = RoosterRace.new(seed, tierIndex)
	local at = 1
	while not sim.done do
		local action: number? = nil
		if inputs[at] == sim.tick + 1 then
			action = inputs[at + 1]
			at += 2
		end
		sim:step(action)
	end
	return if at > count then sim:result() else nil
end

return RoosterRace
