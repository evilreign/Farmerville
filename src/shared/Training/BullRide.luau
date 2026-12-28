--!strict
-- The mechanical bull: the whole ride as plain numbers, one fixed step at a time
-- (docs/TRAINING.md). The client steps it as you ride; the server steps the same
-- thing from what you pressed.
--
-- Five steps of four bucks. You press the opposite way to each buck as it lands: it
-- bucks left, you press right. A disc falls into the loop of the button to press, and is there just as
-- the buck lands. Get it right and you pull yourself back up; get it wrong, or miss it,
-- and you slide further off the side. All the way off and the ride is over.
--
-- The bucks come from the seed and tier only, never from what is pressed, so that
-- other players' screens can show the same ride (client/Training/BullLook).

local BullRide = {}
BullRide.__index = BullRide

local TICK = 1 / 30

-- As seen on the rider's own screen, where the bull faces you: rearing is up, and
-- kicking its back end so that its nose dips is down.
BullRide.LEFT = 1
BullRide.RIGHT = 2
BullRide.UP = 3
BullRide.DOWN = 4
local OPPOSITE = { BullRide.RIGHT, BullRide.LEFT, BullRide.DOWN, BullRide.UP }

BullRide.STEPS = 5
BullRide.BUCKS = 4 -- in each step
BullRide.START = 36 -- ticks before the first gap; none when Auto carries on
BullRide.REST = 48 -- after each step, while the bull spins round
BullRide.EARLY = 8 -- a press this many ticks before it would count is too soon, and misses the buck; before that it does nothing
BullRide.FALL = 1.65 -- how long a disc falls, in gaps between bucks: about two are in sight
BullRide.PERFECT = 2 -- ticks either side
BullRide.SLIDE = 0.55 -- how fast you slide or climb, in whole slips a second

local GAIN_PERFECT, GAIN_GOOD = 0.22, 0.13 -- how much a well-ridden buck puts you back up
-- Of the full XP: five steps, and finishing. A step that a fall cuts short pays for its bucks so far.
-- A good press is worth nearly as much as a perfect one, and a fall costs little but the time to come:
-- the chicken run forgives as much, and both should level a player about equally fast (docs/TRAINING.md).
local STEP_SHARE, FINISH_SHARE = 0.18, 0.1
local GOOD = 0.9
-- What part of a step's or the finish's XP is earned, from how well its bucks went, 0 to 1. Missing
-- some still pays a fair part. Missing them all pays nothing, or sitting there on Auto would.
local function earned(quality: number): number
	return if quality > 0 then 0.25 + 0.75 * quality else 0
end

type Tier = { gap: number, good: number, slip: number }
-- gap: ticks between bucks. good: ticks either side that count. slip: how far a mistake throws you.
BullRide.TIERS = {
	{ gap = 42, good = 7, slip = 0.26 },
	{ gap = 42, good = 7, slip = 0.265 },
	{ gap = 41, good = 7, slip = 0.27 },
	{ gap = 40, good = 7, slip = 0.275 },
	{ gap = 39, good = 7, slip = 0.28 },
	{ gap = 38, good = 7, slip = 0.285 },
	{ gap = 37, good = 6, slip = 0.29 },
	{ gap = 37, good = 6, slip = 0.295 },
	{ gap = 36, good = 6, slip = 0.3 },
	{ gap = 35, good = 6, slip = 0.305 },
	{ gap = 34, good = 6, slip = 0.31 },
	{ gap = 33, good = 6, slip = 0.315 },
	{ gap = 32, good = 5, slip = 0.32 },
	{ gap = 32, good = 5, slip = 0.325 },
	{ gap = 31, good = 5, slip = 0.33 },
	{ gap = 30, good = 5, slip = 0.335 },
	{ gap = 29, good = 5, slip = 0.34 },
	{ gap = 28, good = 5, slip = 0.345 },
	-- World 2's are all as hard as the last of World 1, and as long: harder would leave no time to read the way.
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
	{ gap = 28, good = 5, slip = 0.345 },
} :: { Tier }

export type Buck = {
	tick: number, -- when it lands
	lead: number, -- ticks before that from which a press is for this buck
	way: number, -- the way the bull bucks: LEFT, RIGHT, UP or DOWN
	press: number, -- the button that holds you on, always the opposite
	step: number,
	quality: number?, -- once judged: 1 perfect, a bit less for good (GOOD), 0 missed
}
export type Event = { kind: "perfect" | "good" | "early" | "wrong" | "missed" | "step" | "fall" | "win", buck: Buck?, step: number? }

export type Sim = typeof(setmetatable(
	{} :: {
		tier: Tier,
		bucks: { Buck },
		stepEnds: { number }, -- the tick each step is over; the bull spins then
		tick: number,
		at: number, -- the next buck to judge
		stepsDone: number,
		slip: number, -- 0 well seated, 1 off
		slipTo: number, -- where you are sliding or climbing to
		held: number, -- bucks ridden
		perfects: number,
		quality: number, -- sum of all judged
		share: number,
		done: boolean,
		won: boolean,
		events: { Event }, -- what happened on this step
	},
	BullRide
))

-- straightOn: from the ride before, so there is no lead-in.
function BullRide.new(seed: number, tierIndex: number, straightOn: boolean?): Sim
	local rng = Random.new(seed)
	local tier = BullRide.TIERS[tierIndex]
	local bucks: { Buck } = {}
	local stepEnds: { number } = {}
	local tick = if straightOn then 0 else BullRide.START
	local last, repeats = 0, 0
	for step = 1, BullRide.STEPS do
		for _ = 1, BullRide.BUCKS do
			local gap = math.floor(tier.gap * rng:NextNumber(0.88, 1.12))
			tick += gap
			local way = rng:NextInteger(1, 4)
			if way == last then
				repeats += 1
				if repeats >= 2 then -- never three the same
					way = way % 4 + 1
					repeats = 0
				end
			else
				repeats = 0
			end
			last = way
			table.insert(bucks, { tick = tick, lead = math.min(tier.good + BullRide.EARLY, gap - tier.good - 1), way = way, press = OPPOSITE[way], step = step })
		end
		tick += tier.good + 5
		table.insert(stepEnds, tick)
		tick += BullRide.REST
	end
	return setmetatable({
		tier = tier,
		bucks = bucks,
		stepEnds = stepEnds,
		tick = 0,
		at = 1,
		stepsDone = 0,
		slip = 0,
		slipTo = 0,
		held = 0,
		perfects = 0,
		quality = 0,
		share = 0,
		done = false,
		won = false,
		events = {},
	}, BullRide) :: any
end

-- The next ride with Auto on: back in the saddle, and the bull never stops.
function BullRide.carryOn(_before: Sim, seed: number, tierIndex: number): Sim
	return BullRide.new(seed, tierIndex, true)
end

local function tell(self: Sim, event: Event)
	table.insert(self.events, event)
end

local function judge(self: Sim, buck: Buck, kind: any, quality: number)
	buck.quality = quality
	self.at += 1
	self.quality += quality
	if quality > 0 then
		self.held += 1
		self.slipTo = math.max(0, self.slipTo - (if quality >= 1 then GAIN_PERFECT else GAIN_GOOD))
		if quality >= 1 then
			self.perfects += 1
		end
	else
		self.slipTo = math.min(1, self.slipTo + self.tier.slip)
	end
	tell(self, { kind = kind, buck = buck })
end

-- One step; input is the way pressed on it, if any.
function BullRide.step(self: Sim, input: number?)
	table.clear(self.events)
	if self.done then
		return
	end
	self.tick += 1

	local buck = self.bucks[self.at]
	if buck then
		local off = self.tick - buck.tick
		if input and input >= 1 and input <= 4 and off >= -buck.lead then
			if off < -self.tier.good then
				judge(self, buck, "early", 0)
			elseif input ~= buck.press then
				judge(self, buck, "wrong", 0)
			elseif math.abs(off) <= BullRide.PERFECT then
				judge(self, buck, "perfect", 1)
			else
				judge(self, buck, "good", GOOD)
			end
		elseif off > self.tier.good then
			judge(self, buck, "missed", 0)
		end
	end

	local by = BullRide.SLIDE * TICK
	self.slip += math.clamp(self.slipTo - self.slip, -by, by)
	if self.slip >= 0.999 then
		self.slip = 1
		self.done = true
		for i = self.stepsDone * BullRide.BUCKS + 1, self.at - 1 do
			self.share += STEP_SHARE / BullRide.BUCKS * (self.bucks[i].quality or 0)
		end
		tell(self, { kind = "fall" })
		return
	end

	if self.tick >= self.stepEnds[self.stepsDone + 1] then
		self.stepsDone += 1
		local sum = 0
		for i = (self.stepsDone - 1) * BullRide.BUCKS + 1, self.stepsDone * BullRide.BUCKS do
			sum += self.bucks[i].quality or 0
		end
		self.share += STEP_SHARE * earned(sum / BullRide.BUCKS)
		tell(self, { kind = "step", step = self.stepsDone })
		if self.stepsDone >= BullRide.STEPS then
			self.share = math.min(1, self.share + FINISH_SHARE * earned(self.quality / #self.bucks))
			self.done = true
			self.won = true
			tell(self, { kind = "win" })
		end
	end
end

function BullRide.result(self: Sim): { won: boolean, share: number, ticks: number, detail: { [string]: number } }
	return {
		won = self.won,
		share = self.share,
		ticks = self.tick,
		detail = { held = self.held, bucks = #self.bucks, perfects = self.perfects, steps = self.stepsDone },
	}
end

function BullRide.describe(result: { won: boolean, detail: { [string]: number } }): (string, string)
	local d = result.detail
	local title = if result.won then (if d.held >= d.bucks then "Not one slip. Yee-haw!" else "You rode it out!")
		elseif d.steps >= 3 then "So close! Bucked off"
		else "Bucked off"
	return title, string.format("Held on through %d of %d bucks, %d of them perfect", d.held, d.bucks, d.perfects)
end

return BullRide
