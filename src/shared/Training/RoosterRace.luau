--!strict
-- The rooster race: the whole game as plain numbers, one fixed step at a time.
-- The client steps it as you play; the server steps the same thing again from
-- what you pressed, so it works out what you earned itself (docs/TRAINING.md).
--
-- You run two laps by yourself. Left and right change lane, jump clears hurdles
-- and mud. Bales have to be dodged, and so do rollers, which cross from lane to
-- lane. Golden corn is a burst of speed, and so is clearing a hurdle at the last
-- moment. Beat the rooster. (What each of them looks like depends on the tier:
-- Training/RaceThemes.)
--
-- `share` is how much of the round's XP you have earned so far. It grows with
-- every row you get past cleanly, a little less for the first few after a tumble.
--
-- Only + - * / and comparisons, so every machine gets the same answer.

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

-- Shares of a round's XP; they add up to 1.
RoosterRace.ROW_SHARE = 0.6 -- all the rows together
RoosterRace.CORN_SHARE = 0.15
RoosterRace.PERFECT_SHARE = 0.1 -- for a last-moment jump over 6 hurdles in 10
RoosterRace.FINISH_SHARE = 0.05
RoosterRace.WIN_SHARE = 0.1
local STREAK = { 0.4, 0.7, 1 } -- the first clean rows after a tumble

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
	{ speed = 28, rooster = 0.945, gap = 30, bales = 30, hurdles = 34, mixed = 18, corn = 18, rollers = 0, rollSpeed = 0 },
	{ speed = 30.5, rooster = 0.955, gap = 30, bales = 24, hurdles = 26, mixed = 18, corn = 16, rollers = 16, rollSpeed = 0.7 },
	{ speed = 33, rooster = 0.965, gap = 31, bales = 18, hurdles = 26, mixed = 22, corn = 14, rollers = 20, rollSpeed = 0.9 },
	{ speed = 35.5, rooster = 0.975, gap = 32, bales = 24, hurdles = 20, mixed = 28, corn = 12, rollers = 16, rollSpeed = 1.1 },
	{ speed = 38, rooster = 0.985, gap = 33, bales = 14, hurdles = 24, mixed = 22, corn = 14, rollers = 26, rollSpeed = 1.3 },
} :: { Tier }

export type ObstacleKind = "hurdle" | "bale" | "mud" | "corn" | "roller"
-- row: which row it belongs to; 0 = a loose corn between rows.
-- phase: where in its crossing a roller starts.
export type Obstacle = { s: number, lane: number, kind: ObstacleKind, index: number, row: number, phase: number }
export type Event = { kind: string, obstacle: Obstacle? }

export type Sim = typeof(setmetatable(
	{} :: {
		tier: Tier,
		salt: number,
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
		rows: number,
		hurdles: number,
		cornTotal: number,
		rowHit: boolean, -- tripped in the row you are passing
		streak: number,
		share: number,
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

-- Rows of obstacles. Every row leaves a way through: a free lane or something
-- to jump.
function RoosterRace.course(seed: number, tierIndex: number): { Obstacle }
	local tier = RoosterRace.TIERS[tierIndex]
	local rng = Random.new(seed)
	local out: { Obstacle } = {}
	local s = RoosterRace.FIRST_ROW
	local row = 0
	local function add(at: number, lane: number, kind: ObstacleKind, inRow: number, phase: number?)
		table.insert(out, { s = at, lane = lane, kind = kind, index = #out + 1, row = inRow, phase = phase or 0 })
	end
	local bales = tier.bales
	local hurdles = bales + tier.hurdles
	local mixed = hurdles + tier.mixed
	local corn = mixed + tier.corn
	local total = corn + tier.rollers
	while s < RoosterRace.DISTANCE - RoosterRace.LAST_ROW do
		row += 1
		-- The first rows teach one thing each: dodge, jump, corn.
		local roll = rng:NextNumber() * total
		roll = if row == 1 then 0 elseif row == 2 then bales elseif row == 3 then mixed else roll
		local free = rng:NextInteger(1, 3)
		if roll < bales then -- blocked in every lane but one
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
			add(s, 2, "roller", row, rng:NextNumber(0, 4))
		end
		if roll < mixed and rng:NextNumber() < 0.3 then
			add(s + tier.gap * 0.5, rng:NextInteger(1, 3), "corn", 0)
		end
		s += tier.gap * rng:NextNumber(0.9, 1.25)
	end
	return out
end

-- Which lane an obstacle is in at a step (fractions while a roller crosses).
function RoosterRace.laneOf(o: Obstacle, tier: Tier, tick: number): number
	if o.kind ~= "roller" then
		return o.lane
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
		salt = seed % 7,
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
		rows = rows,
		hurdles = hurdles,
		cornTotal = corn,
		rowHit = false,
		streak = #STREAK,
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

local function meet(self: Sim, o: Obstacle)
	local near = math.abs(self.lanePos - RoosterRace.laneOf(o, self.tier, self.tick)) < (if o.kind == "roller" then 0.6 else 0.5)
	if near then
		local flying = self.jump >= RoosterRace.JUMP_CLEAR_FROM and self.jump <= RoosterRace.JUMP_CLEAR_TO
		if o.kind == "corn" then
			self.corn += 1
			self.share += RoosterRace.CORN_SHARE / self.cornTotal
			self.boost = math.max(self.boost, RoosterRace.BOOST_TICKS)
			table.insert(self.events, { kind = "corn", obstacle = o })
		elseif (o.kind == "hurdle" or o.kind == "mud") and flying then
			if o.kind == "hurdle" and self.jump <= RoosterRace.PERFECT_TICKS then
				self.perfects += 1
				local enough = math.max(self.hurdles * 0.6, 1)
				self.share += RoosterRace.PERFECT_SHARE * math.max(0, math.min(1, enough - self.perfects + 1)) / enough
				self.boost = math.max(self.boost, RoosterRace.PERFECT_BOOST_TICKS)
				table.insert(self.events, { kind = "perfect", obstacle = o })
			else
				table.insert(self.events, { kind = "clear", obstacle = o })
			end
		elseif self.safe <= 0 then
			self.hits += 1
			self.rowHit = true
			self.boost = 0
			self.safe = RoosterRace.SAFE_TICKS
			self.v *= if o.kind == "bale" or o.kind == "roller" then 0.25 elseif o.kind == "hurdle" then 0.45 else 0.55
			table.insert(self.events, { kind = o.kind, obstacle = o })
		end
	end
	-- The last one in its row: did you get past cleanly?
	local after = self.obstacles[o.index + 1]
	if o.row > 0 and not (after and after.row == o.row) then
		if self.rowHit then
			self.streak = 0
		else
			self.cleared += 1
			self.streak = math.min(self.streak + 1, #STREAK)
			self.share += RoosterRace.ROW_SHARE / self.rows * STREAK[self.streak]
		end
		self.rowHit = false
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
		self.share = math.min(1, self.share + RoosterRace.FINISH_SHARE + (if self.won then RoosterRace.WIN_SHARE else 0))
	elseif self.tick >= RoosterRace.MAX_TICKS then
		self.done = true
	end
end

function RoosterRace.result(self: Sim): Config.Result
	return {
		won = self.won,
		share = self.share,
		ticks = self.tick,
		detail = { hits = self.hits, corn = self.corn, cornTotal = self.cornTotal, perfects = self.perfects, cleared = self.cleared, rows = self.rows },
	}
end

-- What the result card says: a title and a line under it.
function RoosterRace.describe(result: Config.Result): (string, string)
	local d = result.detail :: any
	local tumbles = if d.hits == 0 then "No tumbles" elseif d.hits == 1 then "1 tumble" else d.hits .. " tumbles"
	return if result.won then "You beat the rooster!" else "The rooster wins this one",
		string.format("%s, %d of %d corn, %d last-moment %s", tumbles, d.corn, d.cornTotal, d.perfects, if d.perfects == 1 then "jump" else "jumps")
end

-------------------------------------------------------------------------------
-- Auto play: what to press now, or nil. A steady runner, not a perfect one: it
-- never times a last-moment jump and doesn't see two rows in seven coming.
-------------------------------------------------------------------------------
RoosterRace.AUTO_LOOK = 0.75 -- seconds ahead
RoosterRace.AUTO_JUMP = 0.3

function RoosterRace.auto(self: Sim): number?
	local first = self.obstacles[self.nextObstacle]
	if not first then
		return nil
	end
	local away = (first.s - self.s) / math.max(self.v, 8)
	if away > RoosterRace.AUTO_LOOK or (first.index * 5 + self.salt) % 7 < 2 then
		return nil
	end
	local there: { [number]: Obstacle } = {}
	local roller: number? = nil
	for i = self.nextObstacle, #self.obstacles do
		local o = self.obstacles[i]
		if o.s ~= first.s then
			break
		elseif o.kind == "roller" then
			roller = RoosterRace.laneOf(o, self.tier, self.tick + away / TICK)
		else
			there[o.lane] = o
		end
	end
	local best, bestScore = self.lane, -math.huge
	for lane = 1, 3 do
		local o = there[lane]
		local score = -0.3 * math.abs(lane - self.lane)
		if roller then
			score += math.min(math.abs(roller - lane), 1.2) * 5
		elseif o then
			score += if o.kind == "corn" then 3 elseif o.kind == "hurdle" then 0.2 elseif o.kind == "mud" then 0 else -9
		else
			score += 1
		end
		if score > bestScore then
			best, bestScore = lane, score
		end
	end
	if best ~= self.lane then
		return if best < self.lane then RoosterRace.LEFT else RoosterRace.RIGHT
	end
	local o = there[best]
	if o and (o.kind == "hurdle" or o.kind == "mud") and self.jump == 0 and away <= RoosterRace.AUTO_JUMP then
		return RoosterRace.JUMP
	end
	return nil
end

return RoosterRace
