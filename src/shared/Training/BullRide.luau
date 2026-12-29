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
-- Every buck you ride in a row makes the bull faster and pays more XP, up to MOST; a
-- mistake puts both back. On Auto the streak goes on into the next ride.
--
-- Where the bucks are on the way of a ride comes from the seed and tier only, never from
-- what is pressed. Only how fast the ride goes along it (`pace`) does. So other players'
-- screens can show the same ride once they know its pace (client/Training/BullLook).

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
BullRide.FASTER = 0.05 -- each buck ridden in a row adds this much speed, and as much XP...
BullRide.MOST = 0.5 -- ...up to this much
BullRide.HOT = 3 -- bucks in a row that make a hot streak, which shows
local EASE = 0.025 -- how much the pace can change in a tick, so that the discs don't lurch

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
	tick: number, -- when it lands, in ticks at normal speed (`pos`)
	gap: number, -- how long after the one before, the same way
	way: number, -- the way the bull bucks: LEFT, RIGHT, UP or DOWN
	press: number, -- the button that holds you on, always the opposite
	step: number,
	quality: number?, -- once judged: 1 perfect, a bit less for good (GOOD), 0 missed
	bonus: number?, -- once judged: the extra XP it earns, 0 to MOST
}
export type Event = { kind: "perfect" | "good" | "early" | "wrong" | "missed" | "step" | "fall" | "win", buck: Buck?, step: number? }

export type Sim = typeof(setmetatable(
	{} :: {
		tier: Tier,
		bucks: { Buck },
		stepEnds: { number }, -- the `pos` at which each step is over; the bull spins then
		tick: number, -- real ones, of Config.TICK
		pos: number, -- how far along the ride is: ticks, had it all been at normal speed
		pace: number, -- how much further each tick takes it: 1 is normal speed
		streak: number, -- bucks ridden in a row, those of the rides before on Auto included
		at: number, -- the next buck to judge
		stepsDone: number,
		slip: number, -- 0 well seated, 1 off
		slipTo: number, -- where you are sliding or climbing to
		held: number, -- bucks ridden
		perfects: number,
		quality: number, -- sum of all judged
		base: number, -- share of the full XP earned, without the streak's extra: 0 to 1
		share: number, -- the same with it: up to 1 + MOST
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
			table.insert(bucks, { tick = tick, gap = gap, way = way, press = OPPOSITE[way], step = step })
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
		pos = 0,
		pace = 1,
		streak = 0,
		at = 1,
		stepsDone = 0,
		slip = 0,
		slipTo = 0,
		held = 0,
		perfects = 0,
		quality = 0,
		base = 0,
		share = 0,
		done = false,
		won = false,
		events = {},
	}, BullRide) :: any
end

-- The next ride with Auto on: back in the saddle, and the bull never stops, or slows down.
function BullRide.carryOn(before: Sim, seed: number, tierIndex: number): Sim
	local sim = BullRide.new(seed, tierIndex, true)
	sim.streak, sim.pace = before.streak, before.pace
	if before.won then
		sim.pos = before.pos - before.stepEnds[BullRide.STEPS] -- the last tick went a little past the end
	end
	return sim
end

-- The extra speed and XP that the streak is worth now, 0 to MOST.
function BullRide.bonus(self: Sim): number
	return math.min(BullRide.MOST, self.streak * BullRide.FASTER)
end

-- Real ticks until a buck lands, at the speed of now.
function BullRide.left(self: Sim, buck: Buck): number
	return math.round((buck.tick - self.pos) / self.pace)
end

-- Ticks before it lands from which a press is for this buck, and not the one before.
function BullRide.lead(self: Sim, buck: Buck): number
	return math.min(self.tier.good + BullRide.EARLY, math.floor(buck.gap / self.pace) - self.tier.good - 1)
end

local function tell(self: Sim, event: Event)
	table.insert(self.events, event)
end

local function judge(self: Sim, buck: Buck, kind: any, quality: number)
	buck.quality = quality
	self.at += 1
	self.quality += quality
	buck.bonus = if quality > 0 then BullRide.bonus(self) else 0
	if quality > 0 then
		self.held += 1
		self.streak += 1
		self.slipTo = math.max(0, self.slipTo - (if quality >= 1 then GAIN_PERFECT else GAIN_GOOD))
		if quality >= 1 then
			self.perfects += 1
		end
	else
		self.streak = 0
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
	local pace = 1 + BullRide.bonus(self)
	self.pace = if math.abs(pace - self.pace) <= EASE then pace else self.pace + math.sign(pace - self.pace) * EASE
	self.pos += self.pace

	local buck = self.bucks[self.at]
	if buck then
		local off = -BullRide.left(self, buck)
		if input and input >= 1 and input <= 4 and off >= -BullRide.lead(self, buck) then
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
			local buck = self.bucks[i]
			local part = STEP_SHARE / BullRide.BUCKS * (buck.quality or 0)
			self.base += part
			self.share += part * (1 + (buck.bonus or 0))
		end
		tell(self, { kind = "fall" })
		return
	end

	if self.pos >= self.stepEnds[self.stepsDone + 1] then
		self.stepsDone += 1
		local sum, bonus = 0, 0
		for i = (self.stepsDone - 1) * BullRide.BUCKS + 1, self.stepsDone * BullRide.BUCKS do
			sum += self.bucks[i].quality or 0
			bonus += self.bucks[i].bonus or 0
		end
		local part = STEP_SHARE * earned(sum / BullRide.BUCKS)
		self.base += part
		self.share += part * (1 + bonus / BullRide.BUCKS)
		tell(self, { kind = "step", step = self.stepsDone })
		if self.stepsDone >= BullRide.STEPS then
			local all = 0
			for _, each in self.bucks do
				all += each.bonus or 0
			end
			local finish = FINISH_SHARE * earned(self.quality / #self.bucks)
			self.base = math.min(1, self.base + finish)
			self.share = math.min(1 + BullRide.MOST, self.share + finish * (1 + all / #self.bucks))
			self.done = true
			self.won = true
			tell(self, { kind = "win" })
		end
	end
end

function BullRide.result(self: Sim): { won: boolean, share: number, ticks: number, detail: { [string]: number } }
	return {
		won = self.won,
		share = self.base, -- the stars are for how well it was ridden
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
