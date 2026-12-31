--!strict
-- How the race's surprises look: a stampede of bulls, a tornado, and a bridge whose boards snap
-- behind the runner. The first two are obstacles (Shared/Training/RoosterRace says where they are
-- and whom they hit); the boards are only for show.
--
--   RaceSurprises.herd(tier, parent, few)   place(at, o, tick, clear, sunk) every frame
--   RaceSurprises.tornado(parent, few, calm, onStrike)   place(foot, clock, gone, clear, offset) every frame
--                          onStrike(bolt): when one strikes, for its thunder. few: on a phone or for onlookers. calm: less motion, so nothing lights up
--   RaceSurprises.sign(kind, cframe, parent) the sign beside the track, its front the way the cframe looks
--   RaceSurprises.boards(parent, lying, from, to, onSnap)   update(s, clock) every frame
--
-- The bulls are the game's own (Animals, "Cow_Bull") and play their own running clip. They leap
-- over the fence on each side of the track. The rest is W1Pack_RaceSurprises
-- (assets/blender/race_surprises.py); plain shapes stand in for the tornado until it is imported.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared.Animals)
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Layout = require(Shared.Config.TrainingLayout)
local Models = require(Shared.Training.Models)
local RoosterRace = require(Shared.Training.RoosterRace)

local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)

local RaceSurprises = {}

-- Where `s` studs along and `offset` studs to the left of the middle is, on top of the track.
export type Place = (s: number, offset: number) -> CFrame
export type Herd = { model: Model, place: (at: Place, o: RoosterRace.Obstacle, tick: number, clear: number, sunk: number) -> () }
export type Tornado = { model: Model, place: (foot: CFrame, clock: number, gone: number, clear: number, offset: number) -> () }

local SMOKE = "rbxasset://textures/particles/smoke_main.dds"
local DUST = Color3.fromRGB(196, 172, 140)
local CLOUD = Color3.fromRGB(150, 156, 168)

local function smooth(t: number): number
	t = math.clamp(t, 0, 1)
	return t * t * (3 - 2 * t)
end

local function smoke(parent: Instance, color: Color3, size: number, rate: number, life: number, see: number): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Texture = SMOKE
	e.Color = ColorSequence.new(color)
	e.Size = NumberSequence.new(size * 0.55, size)
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.2, see), NumberSequenceKeypoint.new(1, 1) })
	e.Lifetime = NumberRange.new(life * 0.7, life)
	e.Rate = rate
	e.RotSpeed = NumberRange.new(-60, 60)
	e.Rotation = NumberRange.new(0, 360)
	e.Parent = parent
	return e
end

--------------------------------------------------------------------------------
-- The stampede
--------------------------------------------------------------------------------
RaceSurprises.BULL_SIZE = 0.8 -- 6 studs long: as long as RoosterRace.reach says
local ROW = 5 -- studs from one row of bulls to the next, further on
local EACH = 3 -- bulls in a row. At most two of them are in sight
local SHOWN, FADE = 20, 3.5 -- studs from the middle where one comes out of the dust, and how long that takes
local LEAP, LEAP_HIGH = 6, 4.8 -- studs before the fence and after it, and how high: the tallest fence is 3.7
local HOOVES = 1.8 -- studs from the middle of a bull to its front and its hind legs
local LEAP_RATE = 0.4 -- of the running clip while in the air, so that the legs stay stretched

-- How high the hooves are at `offset` studs from the middle of the track.
function RaceSurprises.leap(offset: number): number
	local t = (math.abs(offset) - Layout.RAIL_OFFSET) / LEAP
	return math.max(0, LEAP_HIGH * (1 - t * t))
end

type Bull = { model: Model, parts: { BasePart }, dust: ParticleEmitter?, row: number, slot: number, rate: number, clear: number }

function RaceSurprises.herd(tierIndex: number, parent: Instance?, few: boolean): Herd
	local tier = RoosterRace.TIERS[tierIndex]
	local home = Instance.new("Model")
	home.Name = "Stampede"
	local speed = RoosterRace.herdSpeed(tier) * Layout.LANE_WIDTH
	local natural = Animals.speed("Cow", "Flee", RaceSurprises.BULL_SIZE)
	local bulls: { Bull } = {}
	local rows = if few then 1 else 2
	-- One a frame: a herd is up long before anybody gets there.
	local function another()
		local row, slot = math.floor(#bulls / EACH), #bulls % EACH
		local real = Animals.build("Cow_Bull", RaceSurprises.BULL_SIZE)
		local model = real or Models.spawn("Roller", CFrame.identity, nil, nil)
		local bull: Bull = { model = model, parts = {}, dust = nil, row = row, slot = slot, rate = 0, clear = 0 }
		for _, d in model:GetDescendants() do
			if d:IsA("BasePart") then
				d.CanCollide, d.CanTouch, d.CanQuery = false, false, false
				table.insert(bull.parts, d)
			end
		end
		local body = model.PrimaryPart or bull.parts[1]
		if body then
			local feet = Instance.new("Attachment")
			feet.Parent = body
			feet.WorldCFrame = model:GetPivot() * CFrame.new(0, 0.4, 1)
			local dust = smoke(feet, DUST, 4, if few then 7 else 12, 0.8, 0.45)
			dust.Speed = NumberRange.new(1, 3)
			dust.SpreadAngle = Vector2.new(60, 60)
			bull.dust = dust
		end
		model.Parent = home
		if real then
			model:AddTag(Animals.TAG)
			AnimalAnimator.setOverride(model, function()
				return "Flee", bull.rate
			end)
			model.Destroying:Once(function()
				AnimalAnimator.setOverride(model, nil)
			end)
		end
		table.insert(bulls, bull)
	end
	home.Parent = parent
	local before = 0
	local turn = EACH * RoosterRace.HERD
	return {
		model = home,
		-- clear: 1 can't be seen, 0 all there. sunk: how far the ground beside the track is below it.
		place = function(at, o, tick, clear, sunk)
			local running = tick ~= before
			before = tick
			if #bulls < rows * EACH then
				another()
			end
			for _, bull in bulls do
				-- The rows further on are as much later as the runner is there, so that a way
				-- through the first is one through them all.
				local late = bull.row * ROW / tier.speed
				local lane = o.phase + o.way * (tick * RoosterRace.TICK - late) * RoosterRace.herdSpeed(tier)
				lane = 2 + (lane + bull.slot * RoosterRace.HERD - 2 + turn / 2) % turn - turn / 2 -- each goes round when it is out of sight
				local offset = Layout.laneOffset(lane)
				local ahead, back = RaceSurprises.leap(offset + o.way * HOOVES), RaceSurprises.leap(offset - o.way * HOOVES)
				local high = (ahead + back) / 2
				local down = sunk * smooth((math.abs(offset) - 7) / 6)
				local cf = at(o.s + bull.row * ROW, offset) * CFrame.new(0, high - down, 0) * CFrame.Angles(0, o.way * math.pi / 2, 0) * CFrame.Angles(math.atan2(ahead - back, 2 * HOOVES), 0, 0)
				bull.model:PivotTo(cf)
				bull.rate = if not running then 0 else speed / natural * (if high > 1 then LEAP_RATE else 1)
				local hidden = math.max(clear, smooth((math.abs(offset) - SHOWN + FADE) / FADE))
				if hidden ~= bull.clear then
					bull.clear = hidden
					for _, part in bull.parts do
						part.LocalTransparencyModifier = hidden
					end
				end
				if bull.dust then
					bull.dust.Enabled = running and high < 0.6 and hidden < 0.8
				end
			end
		end,
	}
end

--------------------------------------------------------------------------------
-- The tornado
--------------------------------------------------------------------------------
-- Radians a second. Against the way its streaks wind up, so that they climb.
local SPIN: { [string]: number } = { Funnel = -7, Dust = -5, Cloud = -0.9, Debris = -3.4, Gust = -9 }
local HIGH = 23 -- studs from its foot to the cloud
local LIFT = 24 -- studs it goes up when it has let go of the ground
local LEAN = 0.05
-- Lightning, one bolt at a time: down to the grass beside the track, round the funnel, and to the
-- grass again. Each shows once and dies away, so nothing flickers.
local BOLTS = { "BoltA", "Crawl", "BoltB" }
local BOLT_EVERY, BOLT_STAYS, BOLT_FADES = 1.4, 0.08, 0.24 -- seconds
local BOLT_COLOR = Color3.fromRGB(150, 205, 255)
local BOLT_OUT = 14.5 -- studs from the middle of the track to where it strikes, beyond the fence
local BOLT_MIDDLE = { BoltA = -2.8, BoltB = -2.31 } :: { [string]: number } -- from where it strikes to the middle of its box
local CRAWL_AT = CFrame.new(1.29, 4.78, -1.98) -- the foot of the middle of its box, from the tornado's

-- Once you are past it, it lets go of its lanes, swerves out over the fence and tears along beside
-- you, a little ahead so that you see it, before it goes up. Only for show: it can't hit you there.
local RIDE = 100 -- studs it keeps up with you
local LETS_GO = 30 -- studs more until it is up and away
local OUT, OUT_IN = 15, 16 -- studs from the middle of the track, and studs until it is there
local STEPS_AHEAD, AHEAD = 5, 10 -- studs at once, so that it doesn't hide who it has got, and more later
RaceSurprises.RIDE_ENDS = RIDE + LETS_GO

-- `past`: studs you are past it (less than 0 before). `lane`: the first of its two. `across`: how far
-- to the left of the middle it would be. Gives how many studs on from its place it is, how far to
-- the left, how far out it has swerved (0 to 1) and how far it is up and away (0 to 1).
function RaceSurprises.ride(past: number, lane: number, across: number): (number, number, number, number)
	if past <= 0 then
		return 0, across, 0, 0
	end
	local function smooth(t: number): number
		t = math.clamp(t, 0, 1)
		return t * t * (3 - 2 * t)
	end
	local out = smooth(past / OUT_IN)
	local side = if lane == 1 then -1 else 1
	return past + STEPS_AHEAD * smooth(past / 3) + AHEAD * smooth(past / 45), across + (side * OUT - across) * out, out, math.clamp((past - RIDE) / LETS_GO, 0, 1)
end

-- How bright the lightning is at a time, 0 to 1, and which bolt it is, counted from the first.
function RaceSurprises.lightning(clock: number): (number, number)
	local since = clock % BOLT_EVERY
	return math.clamp(1 - (since - BOLT_STAYS) / BOLT_FADES, 0, 1), math.floor(clock / BOLT_EVERY)
end

function RaceSurprises.tornado(parent: Instance?, few: boolean, calm: boolean, onStrike: ((bolt: string) -> ())?): Tornado
	local template = Assets.get("World1", "W1_Race_Surprise_Tornado")
	local model: Model
	if template then
		model = Assets.spawn(template, CFrame.identity, nil, nil)
	else
		model = Instance.new("Model")
		for i = 0, 7 do
			local wide = 2 + 0.16 * i * i
			Build.cylinder({ Name = "Funnel", Height = 3, Diameter = wide * 1.6, CFrame = CFrame.new(0.2 * (i % 2), 1.5 + i * 2.9, 0), Color = DUST:Lerp(CLOUD, i / 7), Parent = model })
		end
	end
	model.Name = "Tornado"
	type Piece = { part: BasePart, rest: CFrame, spin: number }
	local pieces: { Piece } = {}
	local function add(part: BasePart)
		part.Anchored = true
		part.CanCollide, part.CanTouch, part.CanQuery = false, false, false
		part.CastShadow = part.Name == "Funnel"
		if part.Name == "Gust" then
			part.Transparency = 0.5
		end
		table.insert(pieces, { part = part, rest = part.CFrame, spin = SPIN[part.Name] or 0 })
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			add(d)
		end
	end
	-- Soft dust round the foot and the neck, and mist round the cloud.
	local clouds: { ParticleEmitter } = {}
	for _, c in {
		{ size = Vector3.new(4, 0.6, 4), y = 0.7, color = DUST, big = 3.6, rate = 26, life = 0.9, see = 0.35, up = 1.5 },
		{ size = Vector3.new(15, 0.4, 15), y = 0.4, color = DUST, big = 1, rate = 30, life = 0.8, see = 0.3, up = 8, inward = true },
		{ size = Vector3.new(3, 15, 3), y = 9, color = DUST:Lerp(CLOUD, 0.5), big = 4, rate = 9, life = 1.2, see = 0.75, up = 6 },
		{ size = Vector3.new(19, 1.5, 19), y = HIGH + 0.6, color = CLOUD, big = 8, rate = 14, life = 2.2, see = 0.4, up = 0.5 },
	} do
		local part = Build.part({ Name = "Smoke", Size = c.size, CFrame = CFrame.new(0, c.y, 0), Transparency = 1, Parent = model })
		add(part)
		local e = smoke(part, c.color, c.big, c.rate * (if few then 0.5 else 1), c.life, c.see)
		e.Speed = NumberRange.new(c.up * 0.5, c.up)
		e.LockedToPart = true
		if (c :: any).inward then -- what lies about is pulled in from all round
			e.Shape = Enum.ParticleEmitterShape.Cylinder
			e.ShapeInOut = Enum.ParticleEmitterShapeInOut.Inward
			e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface
		end
		table.insert(clouds, e)
	end
	-- The lightning, and what it lights up: the cloud from inside, never the whole screen.
	type Bolt = { model: Model, parts: { BasePart } }
	local bolts: { Bolt? } = {}
	for i, name in BOLTS do
		local shape = Assets.get("World1", "W1_Race_Surprise_" .. name)
		if shape then
			local it = Assets.spawn(shape, CFrame.identity, nil, model)
			it.PrimaryPart = nil
			it.WorldPivot = CFrame.identity
			local parts: { BasePart } = {}
			for _, d in it:GetDescendants() do
				if d:IsA("BasePart") then
					d.CanCollide, d.CanTouch, d.CanQuery, d.CastShadow = false, false, false, false
					local skin = d:FindFirstChildOfClass("SurfaceAppearance")
					if skin then
						skin:Destroy()
					end
					if d:IsA("MeshPart") then
						d.TextureID = ""
					end
					d.Material = Enum.Material.Neon
					d.Color = BOLT_COLOR
					d.LocalTransparencyModifier = 1
					table.insert(parts, d)
				end
			end
			bolts[i] = { model = it, parts = parts }
		end
	end
	local light: PointLight? = nil
	if not few and not calm then
		local l = Instance.new("PointLight")
		l.Color = BOLT_COLOR
		l.Range = 40
		l.Brightness = 0
		l.Shadows = false
		l.Parent = clouds[#clouds].Parent
		light = l
	end
	local struck, bright = -1, 0
	local function strike(foot: CFrame, clock: number, offset: number, seen: boolean)
		local v, count = RaceSurprises.lightning(clock)
		local i = count % #BOLTS + 1
		local bolt = bolts[i]
		if count ~= struck then
			struck = count
			for _, other in bolts do -- the last one is gone, whatever it showed
				for _, part in (other :: Bolt).parts do
					part.LocalTransparencyModifier = 1
				end
			end
			bright = 0
			if seen and onStrike then
				onStrike(BOLTS[i])
			end
			local middle = BOLT_MIDDLE[BOLTS[i]]
			if bolt and middle then
				-- On the side the tornado is nearer to, with its top leaning in under the cloud.
				local side = if offset >= 1 then 1 else -1
				local where = foot * CFrame.new(offset - side * BOLT_OUT, 0, if count % 2 == 0 then 3 else -3) * CFrame.Angles(0, if side > 0 then math.pi else 0, 0)
				bolt.model:PivotTo(where * CFrame.new(middle, 0, 0))
			end
		end
		if not seen then
			v = 0
		end
		if bolt and BOLTS[i] == "Crawl" and v > 0 then
			bolt.model:PivotTo(foot * CFrame.Angles(0, SPIN.Funnel * clock, 0) * CRAWL_AT)
		end
		if v ~= bright then
			bright = v
			if bolt then
				for _, part in bolt.parts do
					part.LocalTransparencyModifier = 1 - v
				end
			end
			if light then
				light.Brightness = 4 * v
			end
		end
	end
	model.PrimaryPart = nil
	model.Parent = parent
	local shown = 0
	return {
		model = model,
		-- gone: 0 on the ground, 1 up and away.
		-- offset: how far to the left of the middle of the track the foot is.
		place = function(foot, clock, gone, clear, offset)
			strike(foot, clock, offset, gone <= 0 and clear < 0.5)
			local up = foot * CFrame.new(0, LIFT * gone * gone, 0) * CFrame.Angles(LEAN * math.sin(clock * 1.7), 0, LEAN * math.cos(clock * 1.3))
			for _, piece in pieces do
				piece.part.CFrame = up * CFrame.Angles(0, piece.spin * clock, 0) * piece.rest
			end
			local hidden = math.max(clear, gone)
			if hidden ~= shown then
				shown = hidden
				for _, piece in pieces do
					piece.part.LocalTransparencyModifier = hidden
				end
				for _, e in clouds do
					e.Enabled = hidden < 0.3
				end
			end
		end,
	}
end

--------------------------------------------------------------------------------
-- The signs
--------------------------------------------------------------------------------
local SIGN: { [string]: string } = { bull = "SignStampede", tornado = "SignTornado" }

function RaceSurprises.sign(kind: string, cframe: CFrame, parent: Instance?): Model?
	local template = Assets.get("World1", "W1_Race_Surprise_" .. SIGN[kind])
	if not template then
		return nil
	end
	local model = Assets.spawn(template, cframe * CFrame.Angles(0, math.pi, 0), nil, parent)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide, d.CanTouch, d.CanQuery = false, false, false
		end
	end
	return model
end

--------------------------------------------------------------------------------
-- The boards
--------------------------------------------------------------------------------
local BOARD_EVERY = 6.5 -- studs
local HEELS = 5 -- studs behind the runner that they snap
local FLY = 0.9 -- seconds until the halves have dropped out of sight
local KEEP = 45 -- studs behind the runner that the holes stay
-- How far the middle of each half's box is from the crack.
local HALVES = { { piece = "PlankA", x = -3.18 }, { piece = "PlankB", x = 3.35 } }

type Half = { model: Model, side: number, x: number }
type Broken = { s: number, at: CFrame, since: number, hole: Part, halves: { Half }, splinters: Model? }

local function still(model: Model): Model
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide, d.CanTouch, d.CanQuery, d.CastShadow = false, false, false, false
		end
	end
	model.PrimaryPart = nil
	return model
end

-- `lying` gives the place on top of the boards, tipped the way they are.
function RaceSurprises.boards(parent: Instance?, lying: (s: number) -> CFrame, from: number, to: number, onSnap: (() -> ())?): { update: (s: number, clock: number) -> (), clear: () -> () }
	local broken: { Broken } = {}
	local next_ = from
	local function drop(b: Broken)
		for _, half in b.halves do
			half.model:Destroy()
		end
		table.clear(b.halves)
		if b.splinters then
			b.splinters:Destroy()
			b.splinters = nil
		end
	end
	local function snap(s: number, clock: number)
		local at = lying(s)
		local hole = Build.part({ Name = "Hole", Size = Vector3.new(14.6, 0.06, 1.5), CFrame = at * CFrame.new(0, 0.05, 0), Color = Color3.fromRGB(38, 26, 22), Material = Enum.Material.SmoothPlastic, Parent = parent })
		hole.CanCollide, hole.CanTouch, hole.CanQuery, hole.CastShadow = false, false, false, false
		local b: Broken = { s = s, at = at, since = clock, hole = hole, halves = {}, splinters = nil }
		for i, half in HALVES do
			local template = Assets.get("World1", "W1_Race_Surprise_" .. half.piece)
			if template then
				local model = still(Assets.spawn(template, at * CFrame.new(half.x, 0, 0), nil, parent))
				model.WorldPivot = at * CFrame.new(half.x, 0, 0)
				table.insert(b.halves, { model = model, side = if i == 1 then -1 else 1, x = half.x })
			end
		end
		local chips = Assets.get("World1", "W1_Race_Surprise_Splinters")
		if chips then
			b.splinters = still(Assets.spawn(chips, at, nil, parent))
			;(b.splinters :: Model).WorldPivot = at
		end
		table.insert(broken, b)
	end
	return {
		update = function(s, clock)
			while next_ <= to and next_ <= s - HEELS do
				snap(next_, clock)
				if onSnap then
					onSnap()
				end
				next_ += BOARD_EVERY
			end
			for i = #broken, 1, -1 do
				local b = broken[i]
				if b.s < s - KEEP then
					drop(b)
					b.hole:Destroy()
					table.remove(broken, i)
					continue
				end
				local t = (clock - b.since) / FLY
				if t >= 1 then
					drop(b)
					continue
				end
				-- The broken ends jump up, and then the halves fall through.
				local high = 9 * t - 14 * t * t
				for _, half in b.halves do
					half.model:PivotTo(b.at * CFrame.new(half.x, high, 0) * CFrame.Angles(t * 1.5, 0, -half.side * 1.3 * t))
				end
				if b.splinters then
					b.splinters:PivotTo(b.at * CFrame.new(0, 14 * t - 17 * t * t, 2 * t) * CFrame.Angles(t * 5, t * 3, 0))
				end
			end
		end,
		clear = function()
			for _, b in broken do
				drop(b)
				b.hole:Destroy()
			end
			table.clear(broken)
			next_ = math.huge
		end,
	}
end

-- The hole that opens ahead of the runner in one lane, with water at the bottom of it.
-- `lying`: as for boards(), but in the lane, and for something `long` studs long. It is
-- RoosterRace.HOLE long, from `from` on.
local WIDE = 4.7
local ROWS = 3 -- of boards that fly up
local WET = Color3.fromRGB(52, 118, 150)
function RaceSurprises.hole(parent: Instance?, lying: (s: number, long: number) -> CFrame, from: number, clock: number): { update: (clock: number) -> (), clear: () -> () }
	local all: { Instance } = {}
	local halves: { { model: Model, at: CFrame, side: number, x: number } } = {}
	local long = RoosterRace.HOLE / ROWS
	local small = WIDE / 14.6 -- the boards are as wide as the whole bridge
	local template_ = Assets.get("World1", "W1_Race_Surprise_Hole")
	if template_ then
		table.insert(all, still(Assets.spawn(template_, lying(from + RoosterRace.HOLE / 2, RoosterRace.HOLE), nil, parent)))
	end
	for i = 1, ROWS do
		local at = lying(from + (i - 0.5) * long, long)
		-- Without the model, only two sheets.
		for _, sheet in if template_ then {} else { { "Hole", 0, 0.05, Color3.fromRGB(38, 26, 22) }, { "Water", 0.7, 0.07, WET } } :: { any } do
			local inset = sheet[2]
			-- The water stops short of both ends, but runs on from one length to the next.
			local first, last = if i == 1 then inset else 0, if i == ROWS then inset else 0
			local part = Build.part({ Name = sheet[1], Size = Vector3.new(WIDE - inset * 1.4, 0.06, long - first - last), CFrame = at * CFrame.new(0, sheet[3], (last - first) / 2), Color = sheet[4], Material = Enum.Material.SmoothPlastic, Parent = parent })
			part.CanCollide, part.CanTouch, part.CanQuery, part.CastShadow = false, false, false, false
			table.insert(all, part)
		end
		for k, half in HALVES do
			local template = Assets.get("World1", "W1_Race_Surprise_" .. half.piece)
			if template then
				local model = still(Assets.spawn(template, at, nil, parent))
				model:ScaleTo(model:GetScale() * small)
				model.WorldPivot = at
				table.insert(halves, { model = model, at = at, side = if k == 1 then -1 else 1, x = half.x * small })
				table.insert(all, model)
			end
		end
	end
	local gone = false
	return {
		update = function(now)
			local t = (now - clock) / FLY
			if gone then
				return
			elseif t >= 1 then
				gone = true
				for _, half in halves do
					half.model:Destroy()
				end
				return
			end
			-- Up and out to the sides, clear of the hole.
			for i, half in halves do
				half.model:PivotTo(half.at * CFrame.new(half.x + half.side * 5 * t, 12 * t - 16 * t * t, 0) * CFrame.Angles(t * (4 + i), 0, -half.side * 4 * t))
			end
		end,
		clear = function()
			for _, it in all do
				it:Destroy()
			end
		end,
	}
end

return RaceSurprises
