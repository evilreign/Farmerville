--!strict
-- The stump pull: the whole game as plain numbers, one fixed step at a time.
-- The client steps it as you play; the server steps the same thing again from
-- what you pressed, so it works out the score itself (docs/TRAINING.md).
--
-- One button. Holding it hauls on the rope and the tension climbs; letting go
-- eases it off. Keep the tension inside the green band to work the stump
-- loose. Above the band the rope frays, and it snaps if it frays right through.
-- Three times a root gives way: the gauge freezes while a ring closes, and a
-- fresh press as it lands is a HEAVE.
--
-- Only + - * / and comparisons, so every machine gets the same answer.

local Config = require(script.Parent.Config)

local StumpPull = {}
StumpPull.__index = StumpPull

local TICK = Config.TICK
StumpPull.HOLD = 2.5 -- how hard a pull drives the tension up (per second squared)
StumpPull.EASE = 2.1 -- and how fast it falls when you let go
StumpPull.DRAG = 2.4 -- steadies the gauge (share of its speed lost per second)
StumpPull.MAX_SPEED = 0.95
StumpPull.FRAY_MARGIN = 0.06 -- this far above the band before the rope frays
StumpPull.FRAY = 0.2 -- wear per second
StumpPull.MEND = 0.03
StumpPull.SLIP = 0.018 -- progress lost per second outside the band
StumpPull.ROOTS = 3
StumpPull.HEAVE_TICKS = 40 -- how long the gauge freezes at a root
StumpPull.HEAVE_AT = 27 -- the ring lands on this step
StumpPull.PERFECT = 2 -- steps either side
StumpPull.GOOD = 5
StumpPull.MAX_TICKS = 45 * 30
StumpPull.START_GRACE = 24 -- steps before anything counts, to find the button

export type Sim = typeof(setmetatable(
	{} :: {
		tier: Config.StumpTier,
		rng: Random,
		tick: number,
		held: boolean,
		tension: number,
		speed: number,
		band: number, -- middle of the green band
		bandFrom: number,
		bandTo: number,
		bandTick: number,
		bandTicks: number,
		inBand: boolean,
		fraying: boolean,
		progress: number,
		wear: number,
		root: number, -- roots pulled so far
		heaveTick: number, -- 0 = not heaving
		heaveQuality: number?, -- 1 perfect, 0.6 good, 0 missed
		heaveScore: number,
		pullTicks: number,
		bandTicksHit: number,
		done: boolean,
		won: boolean,
	},
	StumpPull
))

function StumpPull.new(seed: number, tierIndex: number): Sim
	local self = setmetatable({
		tier = Config.STUMPS[tierIndex],
		rng = Random.new(seed),
		tick = 0,
		held = false,
		tension = 0.15,
		speed = 0,
		band = 0.42,
		bandFrom = 0.42,
		bandTo = 0.42,
		bandTick = 0,
		bandTicks = 45,
		inBand = false,
		fraying = false,
		progress = 0,
		wear = 0,
		root = 0,
		heaveTick = 0,
		heaveQuality = nil :: number?,
		heaveScore = 0,
		pullTicks = 0,
		bandTicksHit = 0,
		done = false,
		won = false,
	}, StumpPull)
	return self :: any
end

local function moveBand(self: Sim)
	self.bandTick += 1
	if self.bandTick > self.bandTicks then
		self.bandFrom = self.bandTo
		local w = self.tier.zone
		self.bandTo = self.rng:NextNumber(w + 0.12, 0.93 - w)
		self.bandTick = 1
		self.bandTicks = math.max(12, math.floor(self.rng:NextNumber(34, 66) / self.tier.drift))
	end
	local t = self.bandTick / self.bandTicks
	self.band = self.bandFrom + (self.bandTo - self.bandFrom) * t * t * (3 - 2 * t)
end

-- One step with the button down or up.
function StumpPull.step(self: Sim, held: boolean)
	if self.done then
		return
	end
	local pressed = held and not self.held
	self.held = held
	self.tick += 1

	if self.heaveTick > 0 then
		if pressed and self.heaveQuality == nil then
			local off = math.abs(self.heaveTick - StumpPull.HEAVE_AT)
			self.heaveQuality = if off <= StumpPull.PERFECT then 1 elseif off <= StumpPull.GOOD then 0.6 else 0
		end
		self.heaveTick += 1
		if self.heaveTick > StumpPull.HEAVE_TICKS then
			local q = self.heaveQuality or 0
			self.heaveScore += q
			self.heaveTick = 0
			self.heaveQuality = nil
			self.root += 1
			self.speed = 0
			if self.root >= StumpPull.ROOTS then
				self.progress = 1
				self.done = true
				self.won = true
				return
			end
			if q >= 1 then
				self.progress += 0.05
				self.wear = math.max(0, self.wear - 0.15)
			elseif q <= 0 then
				self.progress -= 0.05
			end
		end
		return
	end

	self.speed += (if held then StumpPull.HOLD else -StumpPull.EASE) * TICK - self.speed * StumpPull.DRAG * TICK
	self.speed = math.clamp(self.speed, -StumpPull.MAX_SPEED, StumpPull.MAX_SPEED)
	self.tension += self.speed * TICK
	if self.tension <= 0 then
		self.tension, self.speed = 0, math.max(self.speed, 0)
	elseif self.tension >= 1 then
		self.tension, self.speed = 1, math.min(self.speed, 0)
	end
	moveBand(self)

	local off = self.tension - self.band
	local w = self.tier.zone
	self.inBand = off <= w and off >= -w
	self.fraying = off > w + StumpPull.FRAY_MARGIN
	if self.tick <= StumpPull.START_GRACE then
		self.fraying = false
		return
	end
	self.pullTicks += 1
	if self.inBand then
		self.bandTicksHit += 1
		self.progress += TICK / self.tier.pull
		self.wear = math.max(0, self.wear - StumpPull.MEND * TICK)
	else
		-- It can't slip back past the last root you broke.
		self.progress = math.max(self.root / StumpPull.ROOTS - 0.05, self.progress - StumpPull.SLIP * TICK, 0)
		if self.fraying then
			self.wear += StumpPull.FRAY * TICK
		end
	end
	if self.wear >= 1 then
		self.wear = 1
		self.done = true
	elseif self.progress >= (self.root + 1) / StumpPull.ROOTS then
		self.progress = (self.root + 1) / StumpPull.ROOTS
		self.heaveTick = 1
	elseif self.tick >= StumpPull.MAX_TICKS then
		self.done = true
	end
end

function StumpPull.result(self: Sim): Config.Result
	local steady = self.bandTicksHit / math.max(self.pullTicks, 1)
	local heave = self.heaveScore / StumpPull.ROOTS
	return {
		won = self.won,
		score = math.clamp(0.55 * math.min(steady / 0.92, 1) + 0.35 * heave + 0.1 * (1 - self.wear), 0, 1),
		progress = math.clamp(self.progress, 0, 1),
		ticks = self.tick,
		detail = { steady = steady, heave = heave, wear = self.wear },
	}
end

-- Plays a round from its input: the steps at which the button changed, in
-- order (up at first). Returns nil if the input makes no sense or the round
-- isn't over when it ends.
StumpPull.MAX_INPUTS = 1400
function StumpPull.replay(seed: number, tierIndex: number, inputs: { any }): Config.Result?
	local count = #inputs
	if count > StumpPull.MAX_INPUTS then
		return nil
	end
	local last = 0
	for i = 1, count do
		local t = inputs[i]
		if type(t) ~= "number" or t % 1 ~= 0 or t <= last then
			return nil
		end
		last = t
	end
	local sim = StumpPull.new(seed, tierIndex)
	local held, at = false, 1
	while not sim.done do
		local t = sim.tick + 1
		if inputs[at] == t then
			held = not held
			at += 1
		end
		sim:step(held)
	end
	return if at > count then sim:result() else nil
end

return StumpPull
