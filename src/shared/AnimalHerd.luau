--!strict
--!native
-- AnimalHerd: keeps animals from walking through each other, wild and on farms.
--
-- Animals walk in straight legs that are known from the moment they set off
-- (Animals.moveTo), so one that is about to walk can look ahead: where will the
-- others be at every moment of the leg? It only takes a leg on which their
-- bodies, at their real size and turning included, stay apart; if need be a
-- shorter one. That is worked out once per leg. Nothing here runs per frame.
--
-- They try, they don't have to: `patience` is how many times in a row there was
-- no room, and the higher it is, the closer an animal may pass. From
-- AnimalHerd.PUSH on it walks through them to a free place, and from twice that on
-- it goes regardless, so none is ever trapped by the others.
-- One that is being chased, led or walks through a tunnel goes where it has to;
-- the others look out for it.
--
--   local others = AnimalHerd.near(model, reach)      who could be in the way
--   AnimalHerd.limit(model, others, heading, travel, speed, patience) -> how far it can go
--   AnimalHerd.crowded(model, others)                 it stands in somebody, or in the way of a chase
--   AnimalHerd.taken(model, others, p, heading)       somebody stands there, or is about to; and has it claimed
--   AnimalHerd.claimBlocked(model, others)            somebody stands where it is going
--   AnimalHerd.claim(model, p, heading) / unclaim(model)   "I'm going to stand there"
--   AnimalHerd.standing(others)                       outlines to plan a route around
--   AnimalHerd.clearWay(model, points) / wayDone(model)   a chased animal is about to run
--                                                     along these: the others get off that line
--                                                     and stay off it until the chase is over
--   AnimalHerd.freeSpot(model, centre, radius, rng)   AnimalNav.freeSpot, clear of others
--
-- Server only. Everything is on the ground plane in world studs (Vector2 x, z),
-- and headings are radians from +X towards +Z.

local CollectionService = game:GetService("CollectionService")

local AnimalNav = require(script.Parent.AnimalNav)
local PenWalk = require(script.Parent.PenWalk)

local AnimalHerd = {}

AnimalHerd.TAG = "FV_Animal"
-- On farm animals that live on a barn's loft: those below are not in their way.
AnimalHerd.LOFT = "OnLoft"
AnimalHerd.PUSH = 10
local FURTHEST_LEG = 60 -- studs; no leg is longer than this
local SHORTEST = 1 -- studs; not worth cutting a leg down to less
local GIVE = 0.1 -- studs that don't matter
local CHASE_AHEAD = 3 -- seconds a chased animal is expected to run straight on

type Spot = { p: Vector2, heading: number }
type Lane = { line: { PenWalk.Wall }, half: number }
-- What is remembered of an animal. `turn`: how far it had to turn when it set
-- off on the leg that started at `turnAt`. `lanes`: the ways that others are about
-- to run along, as far as they are near it (AnimalHerd.near). `last`: how the others saw it the
-- last time, which stays true until it sets off again or is put somewhere else.
type Known = { half: number, spine: number, rate: number, turn: number, turnAt: number, claim: Spot?, lanes: { Lane }, last: Other?, lastAt: CFrame?, lastStart: any }

-- An animal as the others see it: on a leg, or standing at the end of it.
export type Other = {
	half: number, -- half its width
	spine: number, -- how much further its nose and tail reach
	from: Vector2,
	dir: Vector2,
	heading: number,
	travel: number,
	speed: number,
	started: number, -- seconds from now; negative when it is on its way
	turn: number,
	rate: number,
	claim: Spot?,
	-- the same in plain numbers, for meets()
	fx: number,
	fz: number,
	dx: number,
	dz: number,
}

local known: { [Model]: Known } = {}
local ways: { [Model]: Lane } = {}
local watching = false

local function learn(inst: Instance)
	if inst:IsA("Model") and not known[inst] then
		local body = AnimalNav.body(inst)
		known[inst] = {
			half = body.side - AnimalNav.PADDING,
			spine = body.spine,
			rate = PenWalk.turnRate((inst:GetAttribute("Size") :: number?) or 1),
			turn = 0,
			turnAt = 0,
			claim = nil,
			lanes = {},
		}
	end
end

local function watch()
	if watching then
		return
	end
	watching = true
	CollectionService:GetInstanceAddedSignal(AnimalHerd.TAG):Connect(learn)
	CollectionService:GetInstanceRemovedSignal(AnimalHerd.TAG):Connect(function(inst)
		known[inst :: Model] = nil
		ways[inst :: Model] = nil
	end)
	for _, inst in CollectionService:GetTagged(AnimalHerd.TAG) do
		learn(inst)
	end
end

local function about(model: Model): Known
	watch()
	learn(model)
	return known[model]
end

local function flat(v: Vector3): Vector2
	return Vector2.new(v.X, v.Z)
end

local function unit(heading: number): Vector2
	return Vector2.new(math.cos(heading), math.sin(heading))
end

local function headingOf(cf: CFrame): number
	return math.atan2(cf.LookVector.Z, cf.LookVector.X)
end

local function angle(a: number): number
	return (a + math.pi) % (2 * math.pi) - math.pi
end

-- Animals.moveTo: it sets off, and swings round from `facing` to `heading`.
function AnimalHerd.setOff(model: Model, facing: number, heading: number, start: number)
	local k = known[model]
	if k then
		k.turn, k.turnAt = angle(facing - heading), start
	end
end

local function look(model: Model, k: Known, pivot: CFrame, start: any, now: number): Other
	local from = model:GetAttribute("MoveFrom")
	local to = model:GetAttribute("MoveTo")
	local speed = model:GetAttribute("MoveSpeed")
	if type(start) == "number" and typeof(from) == "Vector3" and typeof(to) == "Vector3" and type(speed) == "number" then
		local d = flat(to) - flat(from)
		local travel = d.Magnitude
		if travel > 1e-3 then
			local dir = d / travel
			if model:GetAttribute("ChasedBy") then
				travel += speed * CHASE_AHEAD -- its legs are only a moment long
			end
			return {
				fx = from.X,
				fz = from.Z,
				dx = dir.X,
				dz = dir.Y,
				half = k.half,
				spine = k.spine,
				from = flat(from),
				dir = dir,
				heading = math.atan2(dir.Y, dir.X),
				travel = travel,
				speed = math.max(speed, 0.01),
				started = start - now,
				turn = if k.turnAt == start then k.turn else 0,
				rate = k.rate,
				claim = k.claim,
			}
		end
	end
	local heading = headingOf(pivot)
	local dir = unit(heading)
	return {
		fx = pivot.Position.X,
		fz = pivot.Position.Z,
		dx = dir.X,
		dz = dir.Y,
		half = k.half,
		spine = k.spine,
		from = flat(pivot.Position),
		dir = dir,
		heading = heading,
		travel = 0,
		speed = 1,
		started = 0,
		turn = 0,
		rate = k.rate,
		claim = k.claim,
	}
end

-- Asked for every animal in a herd by every other one, so it only looks when something has changed.
local function seen(model: Model, k: Known, pivot: CFrame, now: number): Other
	local start = model:GetAttribute("MoveStart")
	local o = k.last
	if o and k.lastStart == start and k.lastAt == pivot then
		o.started = if o.travel > 0 then (start :: any) - now else 0
		o.claim = k.claim
		return o
	end
	local new = look(model, k, pivot, start, now)
	-- One that is chased starts a new leg all the time, and how far it counts depends on the chase.
	k.last = if model:GetAttribute("ChasedBy") then nil else new
	k.lastAt, k.lastStart = pivot, start
	return new
end

-- The animals that could get in the way of `model` within `reach` studs of it.
function AnimalHerd.near(model: Model, reach: number): { Other }
	local me = about(model)
	local here = model:GetPivot().Position
	local loft = model:GetAttribute(AnimalHerd.LOFT) == true
	local now = workspace:GetServerTimeNow()
	table.clear(me.lanes)
	for other, way in ways do
		if other == model then
			continue
		end
		local line: { PenWalk.Wall } = {}
		for _, w in way.line do
			if PenWalk.wallDistance({ w }, flat(here)) < reach + me.half + me.spine + way.half then
				table.insert(line, w)
			end
		end
		if #line > 0 then
			table.insert(me.lanes, { line = line, half = way.half })
		end
	end
	local out: { Other } = {}
	for other, k in known do
		if other == model or not other.Parent then
			continue
		end
		-- The server has a walking animal at the start of its leg.
		local pivot = other:GetPivot()
		local room = reach + me.half + me.spine + k.half + k.spine + 2
		local dx, dz = pivot.Position.X - here.X, pivot.Position.Z - here.Z
		local far = room + FURTHEST_LEG
		if dx * dx + dz * dz > far * far or (other:GetAttribute(AnimalHerd.LOFT) == true) ~= loft then
			continue
		end
		local o = seen(other, k, pivot, now)
		local fx, fz = o.fx - here.X, o.fz - here.Z
		local along = math.clamp(-fx * o.dx - fz * o.dz, 0, o.travel)
		fx += o.dx * along
		fz += o.dz * along
		if fx * fx + fz * fz <= room * room then
			table.insert(out, o)
		end
	end
	return out
end

-- Where it is `t` seconds from now, and which way it faces.
local function at(o: Other, t: number): (Vector2, number)
	local gone = math.max(t - o.started, 0)
	local turned = if o.turn == 0 then 0 else o.turn * math.exp(-o.rate * gone)
	return o.from + o.dir * math.min(gone * o.speed, o.travel), o.heading + turned
end

-- Studs between two spines; 0 when they cross.
local function between(p: Vector2, h: number, spine: number, q: Vector2, i: number, other: number): number
	local ax, az, bx, bz = math.cos(h) * spine, math.sin(h) * spine, math.cos(i) * other, math.sin(i) * other
	return PenWalk.between(p.X + ax, p.Y + az, p.X - ax, p.Y - az, q.X - bx, q.Y - bz, q.X + bx, q.Y + bz)
end

-- The same for two animals on their way, `t` seconds from now. Second: between their middles.
local function gapAt(me: Other, o: Other, t: number): (number, number)
	local gone = math.max(t - me.started, 0)
	local far = math.min(gone * me.speed, me.travel)
	local px, pz, ax, az = me.fx + me.dx * far, me.fz + me.dz * far, me.dx, me.dz
	if me.turn ~= 0 then
		local h = me.heading + me.turn * math.exp(-me.rate * gone)
		ax, az = math.cos(h), math.sin(h)
	end
	ax *= me.spine
	az *= me.spine
	gone = math.max(t - o.started, 0)
	far = math.min(gone * o.speed, o.travel)
	local qx, qz, bx, bz = o.fx + o.dx * far, o.fz + o.dz * far, o.dx, o.dz
	if o.turn ~= 0 then
		local h = o.heading + o.turn * math.exp(-o.rate * gone)
		bx, bz = math.cos(h), math.sin(h)
	end
	bx *= o.spine
	bz *= o.spine
	return PenWalk.between(px + ax, pz + az, px - ax, pz - az, qx - bx, qz - bz, qx + bx, qz + bz), math.sqrt((px - qx) ^ 2 + (pz - qz) ^ 2)
end

-- How far apart the spines of two animals should stay.
local function room(a: number, b: number, patience: number): number
	if patience <= 0 then
		-- Some air between them, and more of it between big ones.
		return a + b + math.max(AnimalNav.PADDING, math.min(a, b) * 0.25)
	end
	return if patience <= AnimalHerd.PUSH / 2 then a + b else (a + b) * 0.5
end

-- The moment `me` gets too close to `o` on its way or standing at the end of
-- it, or nil when that never happens.
local function meets(me: Other, o: Other, patience: number): number?
	local need = room(me.half, o.half, patience)
	local reach = me.spine + o.spine
	local mx, mz, ox, oz = me.dx * me.travel, me.dz * me.travel, o.dx * o.travel, o.dz * o.travel
	-- Their ways don't come near each other at all? Most don't: first the circles round them.
	local wide = (me.travel + o.travel) / 2 + need + reach
	local cx, cz = me.fx + mx / 2 - o.fx - ox / 2, me.fz + mz / 2 - o.fz - oz / 2
	if cx * cx + cz * cz > wide * wide or PenWalk.between(me.fx, me.fz, me.fx + mx, me.fz + mz, o.fx, o.fz, o.fx + ox, o.fz + oz) > need + reach then
		return nil
	end
	local arrive = me.travel / me.speed
	local over = math.max(arrive, o.started + o.travel / o.speed)
	local first = gapAt(me, o, 0)
	local least = need
	if first < need then
		-- Too close already: it may move away, but not closer still.
		least = first - GIVE
		if gapAt(me, o, over) < math.min(need, first + me.travel * 0.4) - GIVE then
			return 0
		end
	end
	-- Steps in time as long as the two can't have met in between.
	local t = 0
	while true do
		local spines, middles = gapAt(me, o, t)
		local gap = middles - reach
		if gap < least + 1 then
			gap = spines
			if gap < least - GIVE / 2 then
				return t
			end
		end
		if t >= over then
			return nil
		end
		local closing = (if t < arrive then me.speed else 0)
			+ (if t < o.started + o.travel / o.speed then o.speed else 0)
			+ math.abs(me.turn) * me.rate * math.exp(-me.rate * t) * me.spine
			+ math.abs(o.turn) * o.rate * math.exp(-o.rate * math.max(t - o.started, 0)) * o.spine
		-- At least a fifth of the narrower one's width at a time.
		local stride = math.max(gap - least, math.min(me.half, o.half) * 0.2, 0.1)
		t = math.min(over, t + stride / math.max(closing, 0.01))
	end
end

-- Would it stand in somebody at `p`, now or when that one gets there?
local function inside(k: Known, others: { Other }, p: Vector2, heading: number): boolean
	local px, pz = p.X, p.Y
	for _, o in others do
		local touch = k.half + o.half - GIVE
		local qx, qz = o.fx + o.dx * o.travel - px, o.fz + o.dz * o.travel - pz
		local reach = touch + k.spine + o.spine
		if qx * qx + qz * qz < reach * reach and between(p, heading, k.spine, o.from + o.dir * o.travel, o.heading, o.spine) < touch then
			return true
		end
	end
	return false
end

function AnimalHerd.clearWay(model: Model, points: { Vector3 })
	local line: { PenWalk.Wall } = {}
	for i = 2, #points do
		table.insert(line, { a = flat(points[i - 1]), b = flat(points[i]) })
	end
	ways[model] = { line = line, half = about(model).half }
end

function AnimalHerd.wayDone(model: Model)
	ways[model] = nil
end

-- How many studs a body is in the way of one that is about to run by. `spine`
-- can be a whole leg, for everything it passes over.
local function inWay(k: Known, p: Vector2, heading: number, spine: number): number
	local most = 0
	for _, lane in k.lanes do
		most = math.max(most, k.half + lane.half + AnimalNav.PADDING - PenWalk.bodyDistance(lane.line, p, heading, spine))
	end
	return most
end

-- May it walk this leg? Not onto or across such a way, only out of one.
local function offWay(k: Known, p: Vector2, facing: number, heading: number, travel: number): boolean
	if #k.lanes == 0 then
		return true
	end
	local dir = unit(heading)
	local now = inWay(k, p, facing, k.spine)
	if now > 0 then
		return inWay(k, p + dir * travel, heading, k.spine) <= now - math.min(now, 1)
	end
	return inWay(k, p + dir * travel / 2, heading, k.spine + travel / 2) <= 0
end

-- How far `model` can go from where it stands, up to `travel` studs, without
-- getting in anybody's way. 0 when it can't.
function AnimalHerd.limit(model: Model, others: { Other }, heading: number, travel: number, speed: number, patience: number?): number
	local calm = patience or 0
	local k = about(model)
	if (#others == 0 and #k.lanes == 0) or calm >= AnimalHerd.PUSH * 2 then
		return travel
	end
	local pivot = model:GetPivot()
	if calm >= AnimalHerd.PUSH then
		-- Past them, but not to stop in the middle of one.
		return if inside(k, others, flat(pivot.Position) + unit(heading) * travel, heading) then 0 else travel
	end
	local dir = unit(heading)
	local me: Other = {
		fx = pivot.Position.X,
		fz = pivot.Position.Z,
		dx = dir.X,
		dz = dir.Y,
		half = k.half,
		spine = k.spine,
		from = flat(pivot.Position),
		dir = dir,
		heading = heading,
		travel = travel,
		speed = math.max(speed, 0.01),
		started = 0,
		turn = angle(headingOf(pivot) - heading),
		rate = k.rate,
		claim = nil,
	}
	-- Stopping short of one may be in the way of another, so look again.
	for _ = 1, 3 do
		local free = true
		for _, o in others do
			local t = meets(me, o, calm)
			if t then
				free = false
				me.travel = math.min(me.travel, t * me.speed) - 0.4
				if me.travel < SHORTEST then
					return 0
				end
			end
		end
		if free then
			return if offWay(k, me.from, headingOf(pivot), heading, me.travel) then me.travel else 0
		end
	end
	return 0
end

function AnimalHerd.crowded(model: Model, others: { Other }): boolean
	local k = about(model)
	local pivot = model:GetPivot()
	if inWay(k, flat(pivot.Position), headingOf(pivot), k.spine) > 0 then
		return true
	end
	local px, pz = pivot.Position.X, pivot.Position.Z
	for _, o in others do
		local far = math.min(math.max(-o.started, 0) * o.speed, o.travel)
		local qx, qz = o.fx + o.dx * far - px, o.fz + o.dz * far - pz
		local touch = k.half + o.half - GIVE
		local reach = touch + k.spine + o.spine
		if qx * qx + qz * qz >= reach * reach then
			continue
		end
		local q, i = at(o, 0)
		if between(flat(pivot.Position), headingOf(pivot), k.spine, q, i, o.spine) < touch then
			return true
		end
	end
	return false
end

-- Would `model`, standing at `p`, be right up against one that stands there, is
-- on its way there or has claimed it? Second: true when somebody has claimed it.
function AnimalHerd.taken(model: Model, others: { Other }, p: Vector2, heading: number): (boolean, boolean)
	local k = about(model)
	local taken = false
	for _, o in others do
		local touch = k.half + o.half + AnimalNav.PADDING / 2 + GIVE
		local claim = o.claim
		local reach = touch + k.spine + o.spine
		if claim and (claim.p - p).Magnitude < reach and between(p, heading, k.spine, claim.p, claim.heading, o.spine) < touch then
			return true, true
		end
		local stop = o.from + o.dir * o.travel
		taken = taken or ((stop - p).Magnitude < reach and between(p, heading, k.spine, stop, o.heading, o.spine) < touch)
	end
	return taken, false
end

-- Does somebody stand in the place that `model` has claimed?
function AnimalHerd.claimBlocked(model: Model, others: { Other }): boolean
	local k = about(model)
	local claim = k.claim
	return claim ~= nil and inside(k, others, claim.p, claim.heading)
end

function AnimalHerd.claim(model: Model, p: Vector2, heading: number)
	about(model).claim = { p = p, heading = heading }
end

function AnimalHerd.unclaim(model: Model)
	local k = known[model]
	if k then
		k.claim = nil
	end
end

-- The ones that stand still, or will `within` seconds from now, where they stop.
-- Their yaw is as in CFrame.Angles(0, yaw, 0).
function AnimalHerd.standing(others: { Other }, within: number?): { AnimalNav.Outline }
	local out: { AnimalNav.Outline } = {}
	for _, o in others do
		if o.started + o.travel / o.speed <= (within or 0.5) then
			local p = o.from + o.dir * o.travel
			table.insert(out, { x = p.X, z = p.Y, yaw = -o.heading, sx = (o.half + o.spine) * 2, sz = o.half * 2 })
		end
	end
	return out
end

-- A free spot for `model` with no other animal on it. In a crowd it may have to
-- share: they walk apart.
function AnimalHerd.freeSpot(model: Model, centre: Vector2, radius: number, rng: Random): Vector2?
	local body = AnimalNav.body(model)
	local others = AnimalHerd.near(model, radius + (centre - flat(model:GetPivot().Position)).Magnitude)
	local heading = headingOf(model:GetPivot())
	return AnimalNav.freeSpot(centre, radius, body, rng, function(p)
		return (AnimalHerd.taken(model, others, p, heading))
	end) or AnimalNav.freeSpot(centre, radius, body, rng)
end

return AnimalHerd
