--!strict
-- The animals living on players' farms: placing them from the bag, wandering,
-- running off, hunger, thirst, eating and drinking, and walks on the leash.
--
--   FarmAnimalService.start()          after ChaseService exists
--   FarmAnimalService.load(player)     after PlotService.claim: puts their animals out
--   FarmAnimalService.release(player)  before PlotService.release: saves where they stand
--   FarmAnimalService.keptBy(player, rec) -> string?   why this animal can't be given away now
--   FarmAnimalService.toBag(player, rec)               takes it off the farm, if it is out
--
-- Requests (docs/NETWORK_API.md):
--   PlaceAnimal { uid, cframe, confirmed?, check? } -> { needsConfirm?, problem? }
--   StoreAnimal { uid }
--   PickUpAnimals { uid } -> { count }   uid: a fence; all the animals that only it keeps in
--   LeashAnimal { uid, on }          on: it walks behind its owner; off: it goes back to its place
--   RideAnimal { uid, on }           on: its owner gets on its back; off: gets off again
--   CollectGood { uid } -> { key, class?, finish? }   what the animal gives, once it has grown it
--
-- An animal is a record in PlayerData (`data.animals`, see AnimalService) with
--   placed = { x, z, yaw, loose?, strayed?, up?, oldFence?, oldFeed? }   plot-local; nil = in the bag; up = on the barn's loft;
--            strayed = the seconds it has been loose
-- and, while it is out, a model in Workspace.FarmAnimals with the attributes
--   AnimalUid, OwnerUserId, OwnerName, AnimalName, Variant, Size, Finish,
--   Water, Food, Grow (updated every SYNC_SECONDS), Penned, WeakFence, OldFeed, Loose, LooseLeft, Leashed,
--   RiddenBy
-- which is all the client's panel reads.
--
-- How they behave:
--   * Animals put on the barn's loft floor live up there: they wander the
--     loft (not the stair opening) and use the troughs on the loft.
--   * They keep off paths (Shared/PathGround.luau). Half of their walks don't go over one. The
--     others cross it quickly and only stop on the far side, and one that finds itself on a path
--     walks off at once. On the way to food, water or a gate they may always cross. Where there is
--     no way off, as in a pen that is all path, they live on it as if it were grass.
--   * Inside a closed fence or the barn: a slow wander. They never cross a
--     fence or go out of a barn door; they walk up to it and turn round. Where a pen is
--     joined to the barn (Shared/FarmPens.luau) they go in and out through its gate, if they fit. At THIRSTY of full or less they walk to a
--     trough in the same pen and drink, unit for unit. Eating is the same, from food
--     troughs with feed for their tier (Shared/Config/Feed.luau).
--   * A fence that is too weak for it (Catalog.fenceFor, FarmPens.strengthAt) doesn't hold
--     it: it walks out through the weak section and heads off the land. Placed there anyway
--     it goes after ESCAPE_AFTER. After joining, or a change to the fences, its owner is
--     told and has ESCAPE_WARNED. The barn holds every animal; one that a pen joined to it
--     can't hold doesn't go out there, and only uses the troughs it can get to. Is it out
--     there already, it goes into the barn if it can, unless it was put there anyway.
--   * One that is both hungry and thirsty picks one, the one it needs most, and
--     sticks to it until it is full or gives up. Only then it looks at the other.
--   * Nobody waits for its turn at a trough. When there is no place left at the rim they stand
--     further back, all round it, and eat or drink there from the ground (furtherBack).
--   * Not fenced in: they roam at normal speed. One that walks off the bought
--     land is loose: ChaseService takes it over, and its owner has to win the
--     chase again. It then goes back in the bag. One that is loose for STRAY_SECONDS
--     is gone for good. The time stands still while it is chased or its owner is not in
--     the game, and starts over when it runs off again (strayOn).
--   * They keep out of each other's way (Shared/AnimalHerd.luau), and stand side
--     by side at a trough. When it is full, the next one waits its turn.
--   * On the leash (LeashService) one animal at a time follows its owner anywhere
--     in the farm world, until they teleport or respawn. `placed` stays its place on the farm all along, and its
--     space there stays taken, so whatever happens it is saved at home.
--   * Riding (RideService) is a walk on the leash with its owner on its back. Whoever gets
--     off has it behind them on the leash, or in a pen on their own farm, back home.
-- The server only decides one leg at a time (Animals.moveTo); nothing here
-- runs per frame.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Animals = require(Shared.Animals)
local AnimalInfo = require(Shared.AnimalInfo)
local PenWalk = require(Shared.PenWalk)
local AnimalNav = require(Shared.AnimalNav)
local AnimalHerd = require(Shared.AnimalHerd)
local BarnGate = require(Shared.BarnGate)
local BarnPen = require(Shared.BarnPen)
local FarmPens = require(Shared.FarmPens)
local PathGround = require(Shared.PathGround)
local PenGroup = require(Shared.PenGroup)
local Catalog = require(Shared.Config.Catalog)
local Feed = require(Shared.Config.Feed)
local Goods = require(Shared.Config.Goods)
local GroundSpill = require(Shared.Models.GroundSpill)
local Progression = require(Shared.Config.Progression)
local Upgrades = require(Shared.Config.Upgrades)
local Water = require(Shared.Config.Water)
local WorldLayout = require(Shared.Config.WorldLayout)
local Worlds = require(Shared.Config.Worlds)

local AdminList = require(script.Parent.AdminList)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local PlotService = require(script.Parent.PlotService)
local AnimalService = require(script.Parent.AnimalService)
local ChaseService = require(script.Parent.ChaseService)
local GoodsService = require(script.Parent.GoodsService)
local WaterService = require(script.Parent.WaterService)
local FeedService = require(script.Parent.FeedService)
local LeadService = require(script.Parent.LeadService)
local LeashService = require(script.Parent.LeashService)
local RideService = require(script.Parent.RideService)
local OfflineFarm = require(script.Parent.OfflineFarm)
local TravelService = require(script.Parent.TravelService)

local FarmAnimalService = {}

FarmAnimalService.THIRSTY = AnimalInfo.NEEDY_AT -- drinks, and eats, at 25% below full
FarmAnimalService.PEN_PACE = 0.7 -- walking speed in a pen, of the normal walk
FarmAnimalService.DRINK_SECONDS = 8 -- to drink or eat from empty to full
FarmAnimalService.DRINK_RETRY = 15 -- seconds before looking for water or food again
FarmAnimalService.SYNC_SECONDS = 5
FarmAnimalService.DRY_NOTICE_EVERY = 300 -- seconds between two messages about animals without water, or without food

-- Making room for each other.
FarmAnimalService.WAIT_SECONDS = 0.6 -- between two looks at whether others are out of the way
FarmAnimalService.WAIT_TRIES = 5
FarmAnimalService.FED_SECONDS = 60 -- after a meal or a drink it doesn't graze for this long: that looks as if it were still eating
FarmAnimalService.BACK_REACH = 30 -- studs from a trough: as far back as they still eat and drink when it is full round it
FarmAnimalService.CLOSE = 8 -- studs from it: one that stands this close then stays where it is
FarmAnimalService.QUEUE_RETRY = 3 -- seconds before one that was still waiting tries again
FarmAnimalService.SQUEEZE = { 1, 0.7, 0.45, 0.2, 0.1 } -- the share of its body that needs room on the way to a trough, see usable()
FarmAnimalService.SQUEEZE_AFTER = 2 -- times it found no way, though there is a place at the trough with room for all of it
FarmAnimalService.PUSH_AFTER = 60 -- seconds of others being in the way, before it goes to a trough right through them
FarmAnimalService.PATIENCE = 4 -- after this many times it gives up its place, in case it can't get there
-- The barn and the pens joined to it: animals spread over them by floor space (visitTo).
FarmAnimalService.VISIT_CHANCE = 0.24 -- of its walks go through a gate, times the share of all that floor on the other side
FarmAnimalService.VISIT_EVEN = 0.1 -- twice as many when the other side has this much less than its share of the animals, half as many when it has this much more
FarmAnimalService.VISIT_MOST = 4 -- at most so many times as many, or as few
FarmAnimalService.VISITORS = 2 -- on their way through the gates of one farm at once, other than to eat or drink
FarmAnimalService.WALK_CHOICES = 3 -- ways it looks at for every walk in a pen, to take the one that ends furthest from the others
-- Paths: see wanderStep.
FarmAnimalService.AVOID_CHANCE = 0.5 -- of its walks don't go over a path; the others cross it
FarmAnimalService.CROSS_PACE = 1.5 -- speed over a path, of the normal walk
FarmAnimalService.CROSS_REACH = 30 -- studs it goes at most to get to the far side, and twice its own length on top
FarmAnimalService.CROSS_RETRY = 20 -- seconds of living on a path that it can't get off, before it tries again
FarmAnimalService.ESCAPE_AFTER = NumberRange.new(30, 75) -- seconds behind a fence that is too weak, for one that was put there anyway
FarmAnimalService.ESCAPE_WARNED = NumberRange.new(120, 180) -- the same after joining, or when the fences were changed
FarmAnimalService.STRAY_SECONDS = 600 -- loose for this long: gone for good
FarmAnimalService.STRAY_WARNING = 60 -- seconds before that, its owner is told once more
FarmAnimalService.ESCAPE_RETRY = 10 -- seconds, when it finds no way through
FarmAnimalService.INSIDE_TRIES = 4 -- to get into the barn from a pen that is too weak
FarmAnimalService.GET_ON_SECONDS = 4 -- the longest wait for an animal to stand still for its rider
FarmAnimalService.SEARCH_SECONDS = 0.003 -- of every frame, at most, for all animals looking for a way

type Animal = {
	player: any,
	rec: any,
	info: any,
	model: Model,
	plot: any, -- PlotService state
	side: number, -- half its width, plus padding
	spine: number, -- how much further its nose and tail reach
	height: number,
	heading: number, -- radians, plot-local
	bound: (number | "barn")?, -- the part of the farm it is on its way to, through a gate
	leaving: boolean, -- it is at a trough, and makes room before it rests
	patience: number, -- times in a row others kept it from a trough
	up: boolean, -- on the barn's loft floor
	penned: boolean?,
	weak: boolean?, -- its fence doesn't hold it
	outAt: number?, -- when it walks out of there
	noOut: number, -- times in a row it found no way out
	putAnyway: boolean, -- behind that fence, after the warning
	noIn: number, -- times it found no way into the barn from there
	inAt: number, -- when it tries that again
	fled: boolean, -- it walked out, and is on its way off the land
	alive: boolean, -- its brain is running
	interrupted: boolean, -- the plot changed: stop and think again
	tier: number, -- the plainest fence that holds it (Catalog.fenceFor)
	feedTier: number, -- the plainest feed it eats (Shared/Config/Feed.luau)
	next: { [string]: number }, -- by need: when it looks for water or food again
	backOut: number, -- how far it backs away from the trough it is at, to turn round
	goal: any, -- the need it is seeing to (Need), until it is full or gives up
	places: { [string]: { [number]: { Stand } } }, -- by trough and share of its body: where it fits (usable)
	waits: { [string]: number }, -- by need: since when others have kept it from every trough
	been: { [string]: boolean }, -- the troughs it has got to since the farm last changed
	reach: { [string]: boolean }, -- by trough: whether it can get there (lookAtTroughs)
	near: { [string]: boolean }, -- by need: it is low on it, and can get to some (seeNear)
	stuck: number, -- times in a row it found no room to walk
	paved: number, -- until then it doesn't mind paths: there was no way off them
	fedAt: number, -- when it last stopped eating or drinking
	noWay: number, -- times in a row it couldn't get to the water or food
	leash: {}?, -- on the leash: a new table for every walk
	ride: {}?, -- its owner is on its back, or about to be: a new table every time. Only while on the leash
	away: boolean, -- from the start of a walk until it is back: its place is rec.placed, not where it is
}

-- What the walls around an animal depend on. An animal in the bag has it too.
type Walker = { player: any, plot: any, up: boolean, height: number, side: number, tier: number }

type Solid = AnimalNav.Outline
type Layout = { fences: { PenWalk.Wall }, solids: { Solid }, loftSolids: { Solid }, barn: Solid?, aloft: { Instance } }
-- The barn as it was last seen, to take the animals in it along when it moves.
type Barn = { at: { x: number, z: number, yaw: number }, tier: Progression.BarnTier }

local TIGHT = 0.15 -- studs it keeps from things on its way to a trough
local FLOOR_TOP = 0.4 -- the barn's ground floor over its pivot (Models/Barn.luau)

local folder: Folder? = nil
local farms: { [any]: { [string]: Animal } } = {}
local layouts: { [any]: Layout } = {}
local barns: { [any]: Barn } = {}
local grounds: { [any]: { of: any, low: PathGround.Ground, loft: PathGround.Ground } } = {}
local pensBefore: { [any]: FarmPens.Farm } = {} -- as they were at the last change
local rng = Random.new()

local function infoOf(rec: any): any
	return AnimalInfo.derive(rec.variant, rec.size)
end

-- The plainest fence that holds it. One that has stood on the farm since before there were
-- better fences than the Starlight one is still held by that (PlayerData), until it is picked up.
local function tierOf(rec: any): number
	local tier = Feed.tierOfSpecies(AnimalInfo.speciesOf(rec.variant))
	return if rec.placed and rec.placed.oldFence then math.min(tier, Catalog.OLD_BEST_FENCE) else tier
end

local function plotOf(player: any): any
	local id = PlotService.getPlotId(player)
	return if id then PlotService.getPlotState(id) else nil
end

-------------------------------------------------------------------------------
-- What is in the way on a plot
-------------------------------------------------------------------------------
local function barnOf(plot: any): Barn?
	local at = plot.data and plot.data.barn
	return if at then { at = at, tier = Progression.BARN_TIERS[plot.data.barnTier] } else nil
end

local function layoutOf(player: any, plot: any): Layout
	local cached = layouts[player]
	if cached then
		return cached
	end
	local solids: { Solid } = {}
	local loftSolids: { Solid } = {}
	local here = barnOf(plot)
	local barn: Solid? = if here then BarnPen.building(here.at, here.tier) else nil
	if barn then
		table.insert(solids, barn)
	end
	-- The well stands outside the barn's walls and moves with it.
	local well = plot.barn and plot.barn:FindFirstChild("WellSpot", true)
	if well then
		local rel = plot.info.cframe:ToObjectSpace(well.CFrame)
		table.insert(solids, { x = rel.X, z = rel.Z, yaw = PlotService.yawOf(rel), sx = 5.4, sz = 4.7 })
	end
	for _, rec in plot.records do
		local item = Catalog.get(rec.id)
		-- Flat things (paths) and things upstairs or on a roof don't block.
		if item and item.category ~= "Fence" and item.size.Y > 0.8 then
			local box = { x = rec.x, z = rec.z, yaw = rec.yaw, sx = item.size.X, sz = item.size.Z }
			if rec.y < 5 then
				table.insert(solids, box)
			elseif here and BarnPen.contains(here.at, here.tier, rec.x, rec.z) then
				table.insert(loftSolids, box) -- on the loft floor
			end
		end
	end
	-- Not looked at on the loft: BarnPen.upperEdges knows its walls and roof, so of the barn
	-- only the railings count.
	local aloft: { Instance } = { plot.items }
	for _, part in if plot.barn then plot.barn:GetChildren() else {} do
		if part.Name ~= "Railing" then
			table.insert(aloft, part)
		end
	end
	local layout: Layout = { fences = PlotService.fencesOf(player) :: any, solids = solids, loftSolids = loftSolids, barn = barn, aloft = aloft }
	layouts[player] = layout
	return layout
end

-- Does something reach into the room itself? The barn's own walls, windows and gates
-- don't: BarnPen's edges stand for them, and they are most of what is around.
local function inRoom(here: Barn, o: Solid): boolean
	local lowX, highX, lowZ, highZ = math.huge, -math.huge, math.huge, -math.huge
	for _, w in PenWalk.rectangle(o.x, o.z, o.yaw, o.sx, o.sz) do
		local p = BarnPen.toBuilding(here.at, here.tier, w.a.X, w.a.Y)
		lowX, highX = math.min(lowX, p.X), math.max(highX, p.X)
		lowZ, highZ = math.min(lowZ, p.Y), math.max(highZ, p.Y)
	end
	local halfX, halfZ = here.tier.width / 2 - 1.1, here.tier.depth / 2 - 1.1
	return lowX < halfX and highX > -halfX and lowZ < halfZ and highZ > -halfZ
end

-- World height of the barn's loft floor (Models/Barn.luau: its top is the
-- ground storey's height above the barn's pivot).
local function loftY(plot: any): number?
	local here = barnOf(plot)
	if not here or not plot.barn then
		return nil
	end
	return plot.barn:GetPivot().Position.Y + here.tier.groundHeight
end

-- Everything in the way of an animal on the loft: the loft's edge, what the
-- player put up there, and posts and railings at the loft's height.
local function loftWalls(a: Walker, p: Vector2, radius: number): { PenWalk.Wall }
	local layout = layoutOf(a.player, a.plot)
	local here = barnOf(a.plot) :: Barn
	local walls = BarnPen.upperEdges(here.at, here.tier, a.height)
	for _, w in AnimalNav.walls(layout.loftSolids, p) do
		table.insert(walls, w)
	end
	local frame = a.plot.info.cframe
	local plotYaw = PlotService.yawOf(frame)
	local centre = frame:PointToWorldSpace(Vector3.new(p.X, 0, p.Y))
	local nearby: { Solid } = {}
	for _, o in AnimalNav.around(centre.X, centre.Z, radius, a.height, layout.aloft, loftY(a.plot)) do
		local rel = frame:PointToObjectSpace(Vector3.new(o.x, 0, o.z))
		local box = { x = rel.X, z = rel.Z, yaw = o.yaw - plotYaw, sx = o.sx, sz = o.sz }
		if inRoom(here, box) then
			table.insert(nearby, box)
		end
	end
	for _, w in AnimalNav.walls(nearby, p) do
		table.insert(walls, w)
	end
	return walls
end

-- The gates between the barn and the pens joined to it that this animal goes through: it
-- has to fit, and the pen's fence has to hold it. With `weak`, the ones it fits through
-- whose pens can't hold it: only ever a way in.
local function doorsFor(a: Walker, weak: boolean?): { FarmPens.OpenDoor }
	local out: { FarmPens.OpenDoor } = {}
	local pens = PlotService.pensOf(a.player)
	if pens and not a.up then
		for _, door in pens.doors do
			if ((pens.strength[door.region] or 0) < a.tier) == (weak == true) and a.height < door.height - 0.3 and a.side - AnimalNav.PADDING + TIGHT < door.half - BarnPen.JAMB - 0.1 then
				table.insert(out, door)
			end
		end
	end
	return out
end

-- In the barn or a pen joined to it, for one that can walk between them: both sides of
-- the barn's walls with the gates in them, the fences, and what stands on either side.
local function joinedWalls(a: Walker, doors: { FarmPens.OpenDoor }, p: Vector2, radius: number): { PenWalk.Wall }
	local layout = layoutOf(a.player, a.plot)
	local here = barnOf(a.plot) :: Barn
	local open: { [string]: boolean } = {}
	for _, door in doors do
		open[door.name] = true
	end
	local walls = BarnPen.shell(here.at, here.tier, open)
	local pens = PlotService.pensOf(a.player) :: FarmPens.Farm
	for _, list in { pens.fences, BarnPen.leaves(here.at, here.tier, pens.open) } do
		for _, w in list do
			table.insert(walls, w)
		end
	end
	local solids: { Solid } = {}
	local function inBuilding(o: Solid): boolean
		local b = layout.barn :: Solid
		return PenWalk.inRectangle(Vector2.new(o.x, o.z), b.x, b.z, b.yaw, b.sx, b.sz)
	end
	for _, o in layout.solids do
		if o ~= layout.barn and (not inBuilding(o) or inRoom(here, o)) then
			table.insert(solids, o)
		end
	end
	-- The barn's gates stand open on the players' side only: here they never moved.
	local ignore: { Instance } = { a.plot.items }
	for _, child in (if a.plot.barn then a.plot.barn:GetChildren() else {}) do
		if child.Name == BarnGate.MODEL_NAME then
			table.insert(ignore, child)
		end
	end
	local frame = a.plot.info.cframe
	local plotYaw = PlotService.yawOf(frame)
	local centre = frame:PointToWorldSpace(Vector3.new(p.X, 0, p.Y))
	local floor = if a.plot.barn then a.plot.barn:GetPivot().Position.Y + FLOOR_TOP else nil
	for _, indoors in { true, false } do
		for _, o in AnimalNav.around(centre.X, centre.Z, radius, a.height, ignore, if indoors then floor else nil) do
			local rel = frame:PointToObjectSpace(Vector3.new(o.x, 0, o.z))
			local box = { x = rel.X, z = rel.Z, yaw = o.yaw - plotYaw, sx = o.sx, sz = o.sz }
			if inBuilding(box) == indoors and (not indoors or inRoom(here, box)) then
				table.insert(solids, box)
			end
		end
	end
	for _, w in AnimalNav.walls(solids, p) do
		table.insert(walls, w)
	end
	return walls
end

-- Everything an animal at `p` can't walk through, `radius` studs around it. On its way
-- `out`, fences that are too weak for it are no obstacle.
local function wallsFor(a: Walker, p: Vector2, radius: number, out: boolean?): { PenWalk.Wall }
	if a.up and barnOf(a.plot) then
		return loftWalls(a, p, radius)
	end
	local doors = doorsFor(a)
	if #doors > 0 then
		local pen = PlotService.penAt(a.player, p.X, p.Y)
		if pen and pen.key == BarnPen.KEY then
			return joinedWalls(a, doors, p, radius)
		end
	end
	local layout = layoutOf(a.player, a.plot)
	local here = barnOf(a.plot)
	local indoors = here ~= nil and BarnPen.contains(here.at, here.tier, p.X, p.Y)
	local walls: { PenWalk.Wall } = {}
	local function add(solids: { Solid })
		for _, w in AnimalNav.walls(solids, p) do
			table.insert(walls, w)
		end
	end
	if here and indoors then
		for _, w in BarnPen.edges(here.at, here.tier) do
			table.insert(walls, w)
		end
		local inside: { Solid } = {}
		for _, o in layout.solids do
			if o ~= layout.barn and inRoom(here, o) then
				table.insert(inside, o)
			end
		end
		add(inside)
	else
		for _, w in layout.fences do
			if not (out and ((w :: any).tier or math.huge) < a.tier) then
				table.insert(walls, w)
			end
		end
		local pens = PlotService.pensOf(a.player)
		if here and pens then
			for _, w in BarnPen.leaves(here.at, here.tier, pens.open) do
				table.insert(walls, w)
			end
		end
		add(layout.solids)
	end

	-- The rest of the world: stairs and posts for an animal in the barn, trees
	-- and rocks around the farm for one that isn't. The player's own items are in
	-- the layout already.
	local frame = a.plot.info.cframe
	local plotYaw = PlotService.yawOf(frame)
	local centre = frame:PointToWorldSpace(Vector3.new(p.X, 0, p.Y))
	-- In the barn, exactly up to its own height: the loft is right above it.
	local floor = if indoors and a.plot.barn then a.plot.barn:GetPivot().Position.Y + FLOOR_TOP else nil
	local nearby: { Solid } = {}
	for _, o in AnimalNav.around(centre.X, centre.Z, radius, a.height, { a.plot.items }, floor) do
		local rel = frame:PointToObjectSpace(Vector3.new(o.x, 0, o.z))
		local box = { x = rel.X, z = rel.Z, yaw = o.yaw - plotYaw, sx = o.sx, sz = o.sz }
		local barn = layout.barn
		if here and indoors then
			if inRoom(here, box) then
				table.insert(nearby, box)
			end
		elseif not (barn and PenWalk.inRectangle(Vector2.new(rel.X, rel.Z), barn.x, barn.z, barn.yaw, barn.sx, barn.sz)) then
			table.insert(nearby, box)
		end
	end
	add(nearby)
	return walls
end

-- The highest tier of animal that is held where a point is.
local function strengthAt(player: any, p: Vector2): number
	local pens = PlotService.pensOf(player)
	return if pens then FarmPens.strengthAt(pens, p.X, p.Y) else 0
end

local function landHalf(plot: any): number
	return Progression.LAND_TIERS[plot.data.landTier].size / 2
end

local function onLand(plot: any, p: Vector2): boolean
	local half = landHalf(plot)
	return math.abs(p.X) <= half and math.abs(p.Y) <= half
end

-- Whose land a point in the world is on, if anybody's.
function FarmAnimalService.farmAt(at: Vector3): any
	for player in farms do
		local plot = plotOf(player)
		if plot then
			local p = plot.info.cframe:PointToObjectSpace(at)
			if onLand(plot, Vector2.new(p.X, p.Z)) then
				return player
			end
		end
	end
	return nil
end

-------------------------------------------------------------------------------
-- Position and movement
-------------------------------------------------------------------------------
-- A plot-local point on the ground you see, or on the barn's loft floor.
local function groundPoint(plot: any, p: Vector2, up: boolean?): Vector3
	local flat = plot.info.cframe:PointToWorldSpace(Vector3.new(p.X, WorldLayout.GROUND_Y, p.Y))
	local loft = if up then loftY(plot) else nil
	return Vector3.new(flat.X, AnimalNav.ground(flat.X, flat.Z, loft or flat.Y), flat.Z)
end

local function positionOf(a: Animal): (Vector2, number)
	local rel = a.plot.info.cframe:ToObjectSpace(Animals.currentCFrame(a.model))
	return Vector2.new(rel.X, rel.Z), PlotService.yawOf(rel)
end

-- Its place on the farm: where it is, or while it is out on the leash, where it
-- was. Third: whether that is on the barn's loft.
local function homeOf(a: Animal): (Vector2, number, boolean)
	if a.away then
		local placed = a.rec.placed
		return Vector2.new(placed.x, placed.z), placed.yaw, placed.up == true
	end
	local p, yaw = positionOf(a)
	return p, yaw, a.up
end

local function savePosition(a: Animal)
	if a.rec.placed and not a.rec.placed.loose and not a.away then
		local p, yaw = positionOf(a)
		a.rec.placed.x, a.rec.placed.z, a.rec.placed.yaw = p.X, p.Y, yaw
	end
end

local function worldPoint(a: Animal, p: Vector2): Vector3
	return groundPoint(a.plot, p, a.up)
end

-- Plot-local headings and points in the world, for AnimalHerd.
local function worldHeading(a: Animal, heading: number): number
	local d = a.plot.info.cframe:VectorToWorldSpace(Vector3.new(math.cos(heading), 0, math.sin(heading)))
	return math.atan2(d.Z, d.X)
end

local function worldFlat(a: Animal, p: Vector2): Vector2
	local w = a.plot.info.cframe:PointToWorldSpace(Vector3.new(p.X, 0, p.Y))
	return Vector2.new(w.X, w.Z)
end

local function direction(heading: number): Vector2
	return Vector2.new(math.cos(heading), math.sin(heading))
end

-- Waits, but not past a change to the plot. False when interrupted.
local function rest(a: Animal, seconds: number): boolean
	local untilT = os.clock() + seconds
	while a.alive and not a.interrupted do
		local left = untilT - os.clock()
		if left <= 0 then
			return true
		end
		task.wait(math.min(left, 0.25))
	end
	return false
end

-- Walks one straight leg, or `backwards`. False when it was stopped on the way.
local function walk(a: Animal, target: Vector2, gait: "Walk" | "Run", speed: number, backwards: boolean?): boolean
	local from = positionOf(a)
	local d = target - from
	if d.Magnitude < 0.05 then
		return true
	end
	a.heading = math.atan2(d.Y, d.X)
	local seconds = Animals.moveTo(a.model, worldPoint(a, target), gait, speed, backwards)
	if rest(a, seconds + 0.05) then
		return true
	end
	if a.model.Parent then
		Animals.halt(a.model)
	end
	return false
end

local function paceOf(a: Animal, gait: string, penned: boolean): number
	local v = Animals.pace(a.model:GetAttribute("Species") :: string, gait, a.rec.size)
	return if penned then v * FarmAnimalService.PEN_PACE else v
end

local function tightSide(a: Animal): number
	return a.side - AnimalNav.PADDING + TIGHT
end

-- The paths on the floor it is on, or nil when none is about that close.
local function pathsNear(a: Animal, p: Vector2, radius: number): PathGround.Ground?
	local paved = PlotService.pathsOf(a.player)
	if not paved then
		return nil
	end
	local known = grounds[a.player]
	if not known or known.of ~= paved then
		known = { of = paved, low = PathGround.new(paved.low), loft = PathGround.new(paved.loft) }
		grounds[a.player] = known
	end
	local ground = if a.up then known.loft else known.low
	return if PathGround.near(ground, p, radius) then ground else nil
end

local function crossPace(a: Animal): number
	return paceOf(a, "Walk", false) * FarmAnimalService.CROSS_PACE
end

-- Turns on the spot (it only turns while it walks, so it creeps a little). A
-- big animal takes longer to come round.
local function swing(a: Animal, heading: number): boolean
	local seconds = 0.9 * PenWalk.TURN_RATE / Animals.turnRate(a.rec.size)
	return walk(a, (positionOf(a)) + direction(heading) * 0.2, "Walk", 0.2 / seconds)
end

-- Have others kept it from what it is after for so long that it goes right through them?
-- In a small pen two big ones are always in each other's way.
local function pushes(a: Animal): boolean
	local since = if a.goal then a.waits[a.goal.stat] else nil
	return since ~= nil and os.clock() - since > FarmAnimalService.PUSH_AFTER
end

-- Waits until no other animal is on its way to `target`. False when that takes
-- too long. The longer they keep it from a trough, the less it minds them: it squeezes
-- past, and in the end walks right through (better than starving in a full barn). At the
-- `last` corner, its place at the trough, nobody may be standing in the way however long
-- it waits.
local function letPass(a: Animal, target: Vector2, speed: number, last: boolean): boolean
	local d = target - positionOf(a)
	local heading = worldHeading(a, math.atan2(d.Y, d.X))
	if pushes(a) then
		return true
	end
	for try = 1, FarmAnimalService.WAIT_TRIES do
		-- Troughs are close quarters: no more room than their bodies take.
		local ease = if try == 1 and a.patience == 0 then 1 elseif last then AnimalHerd.PUSH else AnimalHerd.PUSH * 2
		local others = AnimalHerd.near(a.model, d.Magnitude)
		local free = not (last and AnimalHerd.claimBlocked(a.model, others))
		if free and AnimalHerd.limit(a.model, others, heading, d.Magnitude, speed, ease) >= d.Magnitude - 0.01 then
			return true
		end
		if try == 1 then
			Animals.setState(a.model, "Idle")
		end
		if not rest(a, FarmAnimalService.WAIT_SECONDS) then
			return false
		end
	end
	a.patience += 1
	return false
end

-- Walks from corner to corner. It turns on the spot where it can't swing round while
-- it sets off.
local function follow(a: Animal, route: { Vector2 }, walls: { PenWalk.Wall }, pace: number): boolean
	for i, corner in route do
		local speed = pace
		local from = positionOf(a)
		local way = corner - from
		local paths = if os.clock() >= a.paved then pathsNear(a, from, way.Magnitude + a.spine) else nil
		if paths and way.Magnitude > 0.3 then
			-- Does any of it go over a path?
			local body = { side = tightSide(a), spine = way.Magnitude / 2 + a.spine }
			if PathGround.on(paths, from + way / 2, math.atan2(way.Y, way.X), body) then
				speed = math.max(pace, crossPace(a))
			end
		end
		if not letPass(a, corner, speed, i == #route) then
			return false
		end
		local here, yaw = positionOf(a)
		local d = corner - here
		if d.Magnitude < 0.3 then
			continue
		end
		local heading = math.atan2(d.Y, d.X)
		if not PenWalk.turnClear(walls, here, -yaw - math.pi / 2, heading, d.Magnitude, speed, a.spine, tightSide(a), Animals.turnRate(a.rec.size)) then
			-- That takes a moment: somebody else may set off meanwhile.
			if not swing(a, heading) or not letPass(a, corner, speed, i == #route) then
				return false
			end
		end
		if not walk(a, corner, "Walk", speed) then
			return false
		end
	end
	a.patience = 0
	AnimalHerd.unclaim(a.model) -- it stands there now, so the next one may claim it
	return true
end

-- Looking for a way takes a while, so every search is spread over frames and all of
-- them together get SEARCH_SECONDS of each. More than that and the whole server stalls,
-- which players see as animals that stop dead and then slide to where they should be.
local sliceStart = 0
local function breathe()
	while os.clock() - sliceStart >= FarmAnimalService.SEARCH_SECONDS do
		task.wait()
		if os.clock() - sliceStart > FarmAnimalService.SEARCH_SECONDS + 0.006 then
			sliceStart = os.clock() -- the first one in a new frame
		end
	end
end

-- Walking through one of the barn's gates: from where it lines up to where its whole
-- body is on the other side.
local function crossing(a: Animal, door: FarmPens.OpenDoor, outwards: boolean): (Vector2, Vector2, number)
	local reach = a.spine + tightSide(a) + 0.2
	local outer, inner = door.centre + door.out * reach, door.centre - door.out * (reach + 1)
	local dir = if outwards then door.out else -door.out
	return if outwards then inner else outer, if outwards then outer else inner, math.atan2(dir.Y, dir.X)
end

-- PenWalk.plan, but by way of the barn's gates to goals on the other side of its walls.
local function planTo(a: Animal, walls: { PenWalk.Wall }, p: Vector2, goals: { PenWalk.Goal }, options: PenWalk.PlanOptions): ({ Vector2 }?, number?, number)
	local pens = PlotService.pensOf(a.player)
	local doors = doorsFor(a)
	if #goals == 0 or not pens or #doors == 0 then
		return PenWalk.plan(walls, p, goals, options)
	end
	local to = goals[1].p
	local from, target = FarmPens.regionAt(pens, p.X, p.Y), FarmPens.regionAt(pens, to.X, to.Y)
	if from == target then
		return PenWalk.plan(walls, p, goals, options)
	end
	-- Every way there: in by one gate, out by another, or just one of the two.
	type Step = { door: FarmPens.OpenDoor, outwards: boolean }
	local ways: { { Step } } = { {} }
	for _, half in { { from, false }, { target, true } } do
		if half[1] ~= "barn" then
			local longer = {}
			for _, way in ways do
				for _, door in doors do
					if door.region == half[1] then
						local new = table.clone(way)
						table.insert(new, { door = door, outwards = half[2] :: boolean })
						table.insert(longer, new)
					end
				end
			end
			ways = longer
		end
	end
	local function length(way: { Step }): number
		local at, total = p, 0
		for _, step in way do
			total += (step.door.centre - at).Magnitude
			at = step.door.centre
		end
		return total + (to - at).Magnitude
	end
	table.sort(ways, function(q, r)
		return length(q) < length(r)
	end)
	for _, way in ways do
		local route: { Vector2 }? = {}
		local at, leg = p, table.clone(options)
		for _, step in way do
			local lineUp, beyond, heading = crossing(a, step.door, step.outwards)
			local corners = PenWalk.plan(walls, at, { { p = lineUp, heading = heading } }, leg)
			if not corners then
				route = nil
				break
			end
			for _, corner in corners do
				table.insert(route :: { Vector2 }, corner)
			end
			table.insert(route :: { Vector2 }, beyond)
			at, leg.facing = beyond, heading
		end
		if route then
			local corners, index, back = PenWalk.plan(walls, at, goals, leg)
			if corners then
				for _, corner in corners do
					table.insert(route, corner)
				end
				return route, index, back
			end
		end
	end
	return nil, nil, 0
end

-- How far around an animal the gates it can take are.
local function doorReach(a: Animal, p: Vector2): number
	local reach = 0
	for _, door in doorsFor(a) do
		reach = math.max(reach, (door.centre - p).Magnitude + (a.side + a.spine) * 2)
	end
	return reach
end

-- Is it time to go and be on the other side of one of the barn's gates? The more floor
-- there is over there, and the fewer animals for it, the sooner. Nil when it stays.
local function visitTo(a: Animal, p: Vector2): (number | "barn")?
	local pens = PlotService.pensOf(a.player)
	local doors = doorsFor(a)
	if not pens or #doors == 0 then
		return nil
	end
	local region = FarmPens.regionAt(pens, p.X, p.Y)
	-- Every part it can walk to, by way of the barn.
	local parts: { number | "barn" } = { "barn" }
	local floor = FarmPens.areaOf(pens, "barn")
	for _, door in doors do
		if not table.find(parts, door.region) then
			table.insert(parts, door.region)
			floor += FarmPens.areaOf(pens, door.region)
		end
	end
	if not table.find(parts, region) then
		return nil
	end
	-- The others, by the space they take up. One in a gate counts for where it is going.
	local load: { [any]: number }, all, visitors = {}, 0, 0
	for _, o in farms[a.player] or {} do
		if o == a or o.up or o.away then
			continue
		end
		local at: any = o.bound
		if at then
			visitors += 1
		else
			local q = positionOf(o)
			at = FarmPens.regionAt(pens, q.X, q.Y)
		end
		if table.find(parts, at) then
			load[at] = (load[at] or 0) + o.info.space
			all += o.info.space
		end
	end
	if visitors >= FarmAnimalService.VISITORS then
		return nil
	end
	local roll = rng:NextNumber()
	for _, part in parts do
		if part ~= region and (region == "barn" or part == "barn") then
			local share = FarmPens.areaOf(pens, part) / floor
			local missing = if all > 0 then share - (load[part] or 0) / all else 0
			local most = FarmAnimalService.VISIT_MOST
			roll -= FarmAnimalService.VISIT_CHANCE * share * math.clamp(2 ^ (missing / FarmAnimalService.VISIT_EVEN), 1 / most, most)
			if roll < 0 then
				return part
			end
		end
	end
	return nil
end

-- Out of the barn into `to`, a pen beside it, or in again. False when it can't now.
local function visit(a: Animal, p: Vector2, to: number | "barn"): boolean
	local pens = PlotService.pensOf(a.player)
	local doors = doorsFor(a)
	if not pens or #doors == 0 then
		return false
	end
	local region = FarmPens.regionAt(pens, p.X, p.Y)
	local choice: { FarmPens.OpenDoor } = {}
	for _, door in doors do
		if door.region == (if region == "barn" then to else region) then
			table.insert(choice, door)
		end
	end
	if #choice == 0 then
		return false
	end
	local lineUp, beyond, heading = crossing(a, choice[rng:NextInteger(1, #choice)], region == "barn")
	local walls = wallsFor(a, p, doorReach(a, p))
	local _, yaw = positionOf(a)
	breathe()
	local route = PenWalk.plan(walls, p, { { p = lineUp, heading = heading } }, {
		facing = -yaw - math.pi / 2,
		spine = a.spine,
		side = tightSide(a),
		maxNodes = 1500,
		pause = function(): boolean
			breathe()
			return a.alive and not a.interrupted
		end,
	})
	if not route then
		return false
	end
	table.insert(route, beyond)
	local patience = a.patience
	local through = follow(a, route, walls, paceOf(a, "Walk", true))
	a.patience = patience -- it wasn't after anything
	a.leaving = true -- not in the way of the next one
	return through
end

-- Out of a pen whose fence can't hold it, straight through a section that is too weak.
-- False when there is no way now.
local function breakOut(a: Animal, p: Vector2): boolean
	local pens = PlotService.pensOf(a.player)
	local ways = if pens then FarmPens.waysOut(pens, p.X, p.Y, a.tier) else {}
	local reach = a.spine + tightSide(a) + 0.2
	local far = 0
	local tries: { { lineUp: Vector2, beyond: Vector2, heading: number, far: number } } = {}
	for _, way in ways do
		local mid = (way.a + way.b) / 2
		local d = (mid - p).Magnitude
		far = math.max(far, d)
		table.insert(tries, {
			lineUp = mid - way.out * reach,
			beyond = mid + way.out * (reach + 0.5),
			heading = math.atan2(way.out.Y, way.out.X),
			far = d * rng:NextNumber(0.8, 1.2),
		})
	end
	table.sort(tries, function(q, r)
		return q.far < r.far
	end)
	local radius = far + (reach + a.side) * 2
	local walls, open = wallsFor(a, p, radius), wallsFor(a, p, radius, true)
	local speed = paceOf(a, "Walk", true)
	local need = tightSide(a)
	local function clear(from: Vector2, to: Vector2): boolean
		local d = to - from
		return PenWalk.bodyDistance(open, (from + to) / 2, math.atan2(d.Y, d.X), d.Magnitude / 2 + a.spine, need) >= need
	end
	local function through(to: Vector2): boolean
		return letPass(a, to, speed, false) and walk(a, to, "Walk", speed)
	end
	for i = 1, math.min(#tries, 6) do
		local try = tries[i]
		if not clear(try.lineUp, try.beyond) then
			continue
		end
		local _, yaw = positionOf(a)
		breathe()
		local route = PenWalk.plan(walls, p, { { p = try.lineUp, heading = try.heading } }, {
			facing = -yaw - math.pi / 2,
			spine = a.spine,
			side = need,
			maxNodes = 1500,
			pause = function(): boolean
				breathe()
				return a.alive and not a.interrupted
			end,
		})
		if not a.alive or a.interrupted then
			return false
		end
		if route then
			return follow(a, route, walls, speed) and through(try.beyond)
		end
	end
	-- No room to line up, in a small pen: straight on from where it stands.
	for _, try in tries do
		local d = try.beyond - p
		if clear(p, try.beyond) then
			return swing(a, math.atan2(d.Y, d.X)) and through(try.beyond)
		end
	end
	-- Something is always in the way: it squeezes past, or it would never get out.
	if a.noOut >= 3 and tries[1] then
		local d = tries[1].beyond - p
		return swing(a, math.atan2(d.Y, d.X)) and walk(a, tries[1].beyond, "Walk", speed)
	end
	return false
end

-- From a pen at the barn that is too weak for it into the barn. False when there is no
-- way now.
local function goInside(a: Animal, p: Vector2): boolean
	local pens = PlotService.pensOf(a.player)
	local region = if pens then FarmPens.regionAt(pens, p.X, p.Y) else 0
	local doors: { FarmPens.OpenDoor } = {}
	local radius = 0
	for _, door in doorsFor(a, true) do
		if door.region == region then
			table.insert(doors, door)
			radius = math.max(radius, (door.centre - p).Magnitude + (a.side + a.spine) * 2)
		end
	end
	table.sort(doors, function(q, r)
		return (q.centre - p).Magnitude < (r.centre - p).Magnitude
	end)
	for _, door in doors do
		local lineUp, beyond, heading = crossing(a, door, false)
		local walls = joinedWalls(a, doors, p, radius)
		local _, yaw = positionOf(a)
		breathe()
		local route = PenWalk.plan(walls, p, { { p = lineUp, heading = heading } }, {
			facing = -yaw - math.pi / 2,
			spine = a.spine,
			side = tightSide(a),
			maxNodes = 1500,
			pause = function(): boolean
				breathe()
				return a.alive and not a.interrupted
			end,
		})
		if not a.alive or a.interrupted then
			return false
		end
		if route then
			table.insert(route, beyond)
			local through = follow(a, route, walls, paceOf(a, "Walk", true))
			a.leaving = true -- not in the way of the next one
			return through
		end
	end
	return false
end

-- One that stands in a gate of the barn whose pen can't hold it (that changed while it
-- was on its way through) steps back in. False when it doesn't stand like that.
local function stepBack(a: Animal, p: Vector2): boolean
	local here = barnOf(a.plot)
	local doors = doorsFor(a, true)
	if not here or #doors == 0 or not BarnPen.covers(here.at, here.tier, p.X, p.Y) then
		return false
	end
	local open: { [string]: boolean } = {}
	for _, door in doorsFor(a) do
		open[door.name] = true
	end
	local _, yaw = positionOf(a)
	if PenWalk.bodyDistance(BarnPen.shell(here.at, here.tier, open), p, -yaw - math.pi / 2, a.spine) > 0.05 then
		return false
	end
	for _, door in doors do
		local rel = p - door.centre
		if math.abs(rel:Dot(door.along)) < door.half and -rel:Dot(door.out) < a.spine + a.side + 1 then
			local _, beyond = crossing(a, door, false)
			return walk(a, beyond, "Walk", paceOf(a, "Walk", true))
		end
	end
	return false
end

-- Can it get from one part of the farm to the other, as far as its gates go?
local function sameSide(a: Animal, p: Vector2, q: Vector2): boolean
	local pens = PlotService.pensOf(a.player)
	if not pens or #pens.doors == 0 or a.up then
		return true
	end
	local from, to = FarmPens.regionAt(pens, p.X, p.Y), FarmPens.regionAt(pens, q.X, q.Y)
	local reached: { [any]: boolean } = { barn = true }
	for _, door in doorsFor(a) do
		reached[door.region] = true
	end
	return from == to or (reached[from] == true and reached[to] == true)
end

-- Does it stand in or right at an open gate?
local function atGate(a: Animal, p: Vector2): boolean
	for _, door in doorsFor(a) do
		if (door.centre - p).Magnitude < door.half + a.spine then
			return true
		end
	end
	return false
end

-- Where the others around it stand or are going, on its own side of the barn's walls.
local function othersEnds(a: Animal, others: { AnimalHerd.Other }, p: Vector2): { Vector2 }
	local here = barnOf(a.plot)
	local indoors = here ~= nil and BarnPen.covers(here.at, here.tier, p.X, p.Y)
	local ends: { Vector2 } = {}
	for _, o in others do
		local w = o.from + o.dir * o.travel
		local rel = a.plot.info.cframe:PointToObjectSpace(Vector3.new(w.X, 0, w.Y))
		if (here ~= nil and BarnPen.covers(here.at, here.tier, rel.X, rel.Z)) == indoors then
			table.insert(ends, Vector2.new(rel.X, rel.Z))
		end
	end
	return ends
end

-- How far a spot is from the nearest of them, or twice as far as from a wall.
local function roomAt(walls: { PenWalk.Wall }, ends: { Vector2 }, spot: Vector2): number
	local room = PenWalk.wallDistance(walls, spot) * 2
	for _, q in ends do
		room = math.min(room, (q - spot).Magnitude)
	end
	return room
end

-- One bit of everyday life: graze, stand, or walk a little way.
local function wanderStep(a: Animal, p: Vector2, penned: boolean)
	local longest = if penned then 18 else 40
	local body: PathGround.Body = { side = tightSide(a), spine = a.spine }
	local far = math.max(longest, FarmAnimalService.CROSS_REACH + a.spine * 2)
	local paths = if a.fled or os.clock() < a.paved then nil else pathsNear(a, p, far + a.spine)
	local onPath = false
	if paths then
		longest = far
		local _, faces = positionOf(a)
		onPath = PathGround.on(paths, p, -faces - math.pi / 2, body)
	end
	local others = AnimalHerd.near(a.model, longest)
	local roll = rng:NextNumber()
	local crowded = AnimalHerd.crowded(a.model, others)
	local fed = os.clock() - a.fedAt < FarmAnimalService.FED_SECONDS
	-- One that stands in another gets out of there soon, whatever it takes.
	local ease = if crowded then a.stuck * 4 else a.stuck
	if a.leaving or crowded or onPath or (penned and atGate(a, p)) then
		roll = 0.5 -- walk on
	end
	if roll < (if penned then 0.25 else 0.12) then
		Animals.setState(a.model, if fed then "Idle" else "Graze")
		rest(a, rng:NextNumber(4, if penned then 10 else 6))
		return
	elseif roll < (if penned then 0.45 else 0.3) then
		Animals.setState(a.model, "Idle")
		rest(a, rng:NextNumber(3, 6))
		return
	end

	local to = if penned and not crowded and not onPath then visitTo(a, p) else nil
	if to then
		a.bound = to
		local through = visit(a, p, to)
		a.bound = nil
		if through or a.interrupted or not a.alive then
			return
		end
	end
	p = positionOf(a)

	local reach = a.side + a.spine * 2
	local walls = wallsFor(a, p, longest + reach)
	local gait: "Walk" | "Run" = if not penned and roll > 0.9 then "Run" else "Walk"
	local speed = paceOf(a, gait, penned)
	-- One that just came through a gate or left a trough goes further, to make room there.
	local want = if penned then rng:NextNumber(if a.leaving then 12 else 6, 18) else rng:NextNumber(14, 40)
	local _, yaw = positionOf(a)
	-- How it takes the paths on this walk: "avoid", "cross", or "ignore" when there is no other way.
	local manner = if not paths then "ignore" elseif rng:NextNumber() < FarmAnimalService.AVOID_CHANCE then "avoid" else "cross"
	local kept = false -- did a path rule out any of the ways it looked at?
	local short = false -- does this way end where a path begins?
	local options: PenWalk.LegOptions
	options = {
		facing = -yaw - math.pi / 2,
		side = a.side,
		spine = a.spine,
		speed = speed,
		turnRate = Animals.turnRate(a.rec.size),
		pick = function(try): (number, number)
			local ahead = a.heading
			if a.fled then
				-- The nearest edge of the land.
				ahead = if math.abs(p.X) > math.abs(p.Y) then (if p.X > 0 then 0 else math.pi) else math.pi / 2 * (if p.Y > 0 then 1 else -1)
			end
			local h = ahead + rng:NextNumber(-1, 1) * (if try <= 3 then 0.9 else math.pi)
			short = false
			options.speed = speed
			if not paths or manner == "ignore" then
				return h, want
			end
			local studs, cut, crosses = PathGround.leg(paths, p, h, want, longest, body, manner == "cross")
			short = cut
			if crosses then
				options.speed = math.max(speed, crossPace(a))
			end
			return h, math.max(studs or 0, 1.5) -- limit() turns down what is too short
		end,
		least = 1.5,
		margin = AnimalNav.PADDING,
		stuck = a.stuck,
		limit = function(h, t)
			if paths and manner ~= "ignore" then
				-- Something else may be in the way before the far side.
				local studs = PathGround.leg(paths, p, h, t, t, body, manner == "cross")
				if not studs or studs < 1.5 then
					kept = true
					return 0
				end
				t = studs
			end
			local free = AnimalHerd.limit(a.model, others, worldHeading(a, h), t, options.speed, ease)
			if paths and manner ~= "ignore" and free >= 1.5 and free < t - 0.01 then
				local studs = PathGround.leg(paths, p, h, free, free, body, manner == "cross") or 0
				kept = kept or studs < 1.5
				-- A shorter walk is in others' way at another place.
				return if studs < 1.5 then 0 elseif studs < free - 0.01 then AnimalHerd.limit(a.model, others, worldHeading(a, h), studs, options.speed, ease) else free
			end
			return free
		end,
	}
	local heading, travel, blocked = PenWalk.leg(walls, p, options)
	if not heading and kept and manner == "avoid" then
		manner = "cross"
		heading, travel, blocked = PenWalk.leg(walls, p, options)
	end
	if not heading and kept then
		-- No way off, or nothing but paths around it.
		manner = "ignore"
		a.paved = os.clock() + FarmAnimalService.CROSS_RETRY
		heading, travel, blocked = PenWalk.leg(walls, p, options)
	end
	local pace, atPath = options.speed, short
	if penned and heading and not crowded then
		-- They spread out: of a few ways to go, the one that ends furthest from the others
		-- and not right at a fence.
		local ends = othersEnds(a, others, p)
		local most = roomAt(walls, ends, p + direction(heading) * travel)
		for _ = 2, FarmAnimalService.WALK_CHOICES do
			local h, t, b = PenWalk.leg(walls, p, options)
			local room = if h then roomAt(walls, ends, p + direction(h) * t) else 0
			if h and room > most then
				heading, travel, blocked, most = h, t, b, room
				pace, atPath = options.speed, short
			end
		end
	end
	a.stuck = if heading then 0 else a.stuck + 1
	if not heading then
		-- No room to walk. One that stands in another looks again soon; the rest take
		-- their time, or a full barn does nothing but change its mind.
		if fed or a.model:GetAttribute("AnimalState") ~= "Graze" then
			Animals.setState(a.model, if crowded or fed then "Idle" else "Graze")
		end
		rest(a, if crowded then rng:NextNumber(1, 2) else rng:NextNumber(5, 9))
		return
	end
	a.leaving = false

	local target = p + direction(heading) * travel
	if walk(a, target, gait, pace) and (blocked or atPath) then
		-- Up against a fence, or at a path it doesn't cross: look at it for a moment, then turn round.
		a.heading = heading + math.pi + rng:NextNumber(-0.7, 0.7)
		rest(a, rng:NextNumber(0.4, 1.4))
	end
end

-------------------------------------------------------------------------------
-- Drinking and eating
-------------------------------------------------------------------------------
-- Where an animal can stand to use a trough, its nose just short of the rim. Along
-- each side there are as many as it has room for: straight on, or at an angle where
-- there is no way to stand like that.
type Stand = { spot: Vector2, heading: number, nudge: number, straight: boolean }
local SLANTS = { 0, 25, -25, 45, -45, 65, -65 } -- degrees
-- `side` and `spine` are the body that it stands there with (bodyAt).
local function standsAt(trough: any, side: number, spine: number): { Stand }
	local centre = Vector2.new(trough.x, trough.z)
	local c, s = math.cos(trough.yaw), math.sin(trough.yaw)
	local axisX, axisZ = Vector2.new(c, -s), Vector2.new(s, c)
	local out: { Stand } = {}
	local function line(along: Vector2, length: number, across: Vector2, depth: number)
		-- Its head stays within the ends; one wider than the trough takes the middle.
		local spare = math.max(length / 2 - side, 0)
		local each = math.min(math.floor(spare / (side * 0.75)), 4)
		for at = -1, 1, 2 do
			for i = -each, each do
				local nose = centre + along * (if each > 0 then spare * i / each else 0) + across * at * (depth / 2 + side + 0.05)
				for _, slant in SLANTS do
					local turned = math.rad(slant)
					local dir = across * -at * math.cos(turned) + along * math.sin(turned)
					table.insert(out, {
						spot = nose - dir * spine,
						heading = math.atan2(dir.Y, dir.X),
						straight = slant == 0,
						-- From there on until its nose is over the rim.
						nudge = (AnimalNav.PADDING + 0.3) / math.cos(turned),
					})
				end
			end
		end
	end
	line(axisX, trough.sizeX, axisZ, trough.sizeZ)
	line(axisZ, trough.sizeZ, axisX, trough.sizeX)
	return out
end

local function othersAround(a: Animal, p: Vector2, trough: any): { AnimalHerd.Other }
	if pushes(a) then
		return {}
	end
	return AnimalHerd.near(a.model, (Vector2.new(trough.x, trough.z) - p).Magnitude + trough.sizeX + trough.sizeZ + a.side + a.spine)
end

-- What is in the way between an animal and a trough, and round it.
local function wallsTo(a: Animal, p: Vector2, trough: any): { PenWalk.Wall }
	local reach = (Vector2.new(trough.x, trough.z) - p).Magnitude + trough.sizeX / 2 + (a.side + a.spine) * 2 + 10
	return wallsFor(a, p, math.max(reach, doorReach(a, p)))
end

-- How much of an animal has to fit when it squeezes: half its length without the ends, and
-- half its width.
local function bodyAt(a: Animal, share: number): (number, number)
	return a.spine * share, tightSide(a) * share
end

-- The places at a trough where it fits, in its own pen. Remembered until something
-- on the farm changes.
-- A big animal often has too little room: a pen may be as small as its Sq Ft say, and a
-- Huge bull is longer than that. So with a `share` below 1 only that much of its body, round
-- its middle, has to fit. Its nose is at the trough if that is possible, or else beyond it.
-- The rest of it sticks through things, but it never goes hungry next to its food.
local function usable(a: Animal, p: Vector2, pen: any, trough: any, share: number): { Stand }
	local known = a.places[trough.uid]
	if not known then
		known = {}
		a.places[trough.uid] = known
	end
	if known[share] then
		return known[share]
	end
	local fences = layoutOf(a.player, a.plot).fences
	local here = barnOf(a.plot)
	local barnWalls = if here and not a.up then BarnPen.shell(here.at, here.tier, {}) else {}
	local walls = wallsTo(a, p, trough)
	local out: { Stand } = {}
	local spine, need = bodyAt(a, share)
	local function fitting(list: { Stand }, reach: number)
		for _, stand in list do
			local there = PlotService.penAt(a.player, stand.spot.X, stand.spot.Y)
			if
				there
				and there.key == pen.key
				and PenWalk.firstHit(fences, stand.spot, direction(stand.heading)) > reach
				and PenWalk.firstHit(barnWalls, stand.spot, direction(stand.heading)) > reach
				and PenWalk.bodyDistance(walls, stand.spot, stand.heading, spine, need) >= need
			then
				table.insert(out, stand)
			end
		end
	end
	fitting(standsAt(trough, a.side, a.spine), a.spine + a.side)
	if share < 1 and #out == 0 then
		fitting(standsAt(trough, need, spine), spine + need)
	end
	known[share] = out
	return out
end

-- What stands between a point and a trough: nothing, when it is in the same room or pen.
local function openTo(a: Animal, q: Vector2, trough: any): boolean
	local to = Vector2.new(trough.x, trough.z) - q
	local far = to.Magnitude
	if far < 1e-3 then
		return true
	end
	local here = barnOf(a.plot)
	local barnWalls = if here and not a.up then BarnPen.shell(here.at, here.tier, {}) else {}
	return PenWalk.firstHit(layoutOf(a.player, a.plot).fences, q, to / far) >= far and PenWalk.firstHit(barnWalls, q, to / far) >= far
end

-- The places all round a trough behind those at its rim, the nearest to it first: for a
-- herd that is too big for the trough. Remembered like the ones at the rim (as share 0).
local RING_PLACES = 16
local function furtherBack(a: Animal, p: Vector2, pen: any, trough: any): { Stand }
	local places = a.places
	local known = places[trough.uid]
	if not known then
		known = {}
		places[trough.uid] = known
	end
	if known[0] then
		return known[0]
	end
	local centre = Vector2.new(trough.x, trough.z)
	local c, s = math.cos(trough.yaw), math.sin(trough.yaw)
	local walls = wallsTo(a, p, trough)
	local side = tightSide(a)
	local out: { Stand } = {}
	local step = math.max(3, side * 1.5)
	for ring = 1, math.floor(FarmAnimalService.BACK_REACH / step) do
		breathe()
		for k = 0, RING_PLACES - 1 do
			-- Every other ring looks through the gaps of the one before.
			local angle = (k + ring % 2 / 2) / RING_PLACES * 2 * math.pi
			local ux, uz = math.cos(angle), math.sin(angle)
			local rim = math.min(trough.sizeX / 2 / math.max(math.abs(ux), 1e-6), trough.sizeZ / 2 / math.max(math.abs(uz), 1e-6))
			local away = Vector2.new(c * ux + s * uz, -s * ux + c * uz)
			local spot = centre + away * (rim + ring * step + a.side + a.spine)
			local heading = math.atan2(-away.Y, -away.X)
			local there = PlotService.penAt(a.player, spot.X, spot.Y)
			if there and there.key == pen.key and PenWalk.bodyDistance(walls, spot, heading, a.spine, side) >= side and openTo(a, spot, trough) then
				table.insert(out, { spot = spot, heading = heading, nudge = 0, straight = true })
			end
		end
	end
	known[0] = out
	return out
end

local QUICK_NODES = 600 -- a short search for a way round the other animals

-- One of these places at a trough that it can reach and nobody has, and the way there. Without
-- a way, the third result says whether it is only the others that are in it. `most`: looks
-- no further than that many free ones.
local function wayToStand(a: Animal, p: Vector2, trough: any, share: number, stands: { Stand }, most: number): ({ Vector2 }?, Stand?, boolean)
	local centre = Vector2.new(trough.x, trough.z)
	local reach = a.side + a.spine
	local _, yaw = positionOf(a)
	local walls = wallsTo(a, p, trough)
	local others = othersAround(a, p, trough)
	local spine, side = bodyAt(a, share)
	local options = {
		facing = -yaw - math.pi / 2,
		spine = spine,
		side = side,
		maxNodes = nil :: number?,
		pause = function(): boolean
			breathe()
			return a.alive and not a.interrupted
		end,
	}

	local free: { [boolean]: { Stand } } = { [true] = {}, [false] = {} } -- straight on, or not
	local kept = false -- others have a place it could use
	for i, stand in stands do
		if i % 16 == 0 then
			breathe()
		end
		if AnimalHerd.taken(a.model, others, worldFlat(a, stand.spot), worldHeading(a, stand.heading)) then
			kept = true
		else
			table.insert(free[stand.straight], stand)
			most -= 1
			if most <= 0 then
				break
			end
		end
	end

	-- Round the ones that stand still if there is a way, or else past where they are
	-- now: they will have moved on (letPass).
	local around = table.clone(walls)
	local frame = a.plot.info.cframe
	local plotYaw = PlotService.yawOf(frame)
	local standing: { Solid } = {}
	for _, o in AnimalHerd.standing(others) do
		local rel = frame:PointToObjectSpace(Vector3.new(o.x, 0, o.z))
		-- Only those along the way: every wall makes looking for one slower.
		local q = Vector2.new(rel.X, rel.Z)
		if PenWalk.wallDistance({ { a = p, b = centre } }, q) < reach * 2 + o.sx / 2 + math.max(trough.sizeX, trough.sizeZ) / 2 then
			table.insert(standing, { x = q.X, z = q.Y, yaw = o.yaw - plotYaw, sx = o.sx, sz = o.sz })
		end
	end
	for _, w in AnimalNav.walls(standing, p) do
		table.insert(around, w)
	end
	for _, inTheWay in (if #standing > 0 then { around, walls } else { walls }) do
		options.maxNodes = if inTheWay == around then QUICK_NODES else nil
		for _, straight in { true, false } do
			local goals: { PenWalk.Goal } = {}
			for _, stand in free[straight] do
				table.insert(goals, { p = stand.spot, heading = stand.heading })
			end
			breathe()
			local route, index, back = planTo(a, inTheWay, p, goals, options)
			if not a.alive or a.interrupted then
				return nil, nil, true
			end
			if route and index then
				local stand = free[straight][index]
				if AnimalHerd.taken(a.model, othersAround(a, p, trough), worldFlat(a, stand.spot), worldHeading(a, stand.heading)) then
					return nil, stand, true -- somebody else took it while this one was looking
				end
				AnimalHerd.claim(a.model, worldFlat(a, stand.spot), worldHeading(a, stand.heading))
				a.leaving = true
				a.backOut = back
				return route, stand, false
			end
		end
	end
	return nil, nil, kept
end

-- The same, but looks again when another one was just quicker.
local function wayToTrough(a: Animal, p: Vector2, trough: any, share: number, stands: { Stand }, most: number): ({ Vector2 }?, Stand?, boolean)
	for _ = 1, 4 do
		local route, stand, kept = wayToStand(a, p, trough, share, stands, most)
		if route or not stand or not a.alive or a.interrupted then
			return route, stand, kept
		end
	end
	return nil, nil, true
end

-- The two things an animal walks to a trough for.
type Need = {
	stat: "water" | "food", -- in its record
	attribute: string, -- on its model
	max: string, -- in its AnimalInfo
	word: string,
	near: string, -- on its model: true while it is low on it, and can get to some
	troughs: (Animal) -> { any },
	holds: (Animal, any) -> number, -- what of use to this animal is in a trough
	take: (Animal, string, number) -> number,
}

local WATER: Need = {
	stat = "water",
	attribute = "Water",
	max = "maxWater",
	word = "water",
	near = "WaterNear",
	troughs = function(a)
		return WaterService.troughs(a.player)
	end,
	holds = function(_a, trough)
		return trough.water
	end,
	take = function(a, uid, amount)
		return WaterService.drink(a.player, uid, amount)
	end,
}

local FOOD: Need = {
	stat = "food",
	attribute = "Food",
	max = "maxFood",
	word = "food",
	near = "FoodNear",
	troughs = function(a)
		return FeedService.troughs(a.player)
	end,
	holds = function(a, trough)
		return Feed.edible(trough.feed, a.feedTier)
	end,
	take = function(a, uid, amount)
		return FeedService.eat(a.player, uid, a.feedTier, amount)
	end,
}

local function wants(a: Animal, need: Need): boolean
	return a.rec[need.stat] <= a.info[need.max] * FarmAnimalService.THIRSTY
end

-- Backs away from a trough, to where it has the room to turn round.
local function backOff(a: Animal, heading: number, distance: number)
	local target = (positionOf(a)) - direction(heading) * distance
	for _ = 1, FarmAnimalService.WAIT_TRIES do
		if not (AnimalHerd.taken(a.model, AnimalHerd.near(a.model, distance), worldFlat(a, target), worldHeading(a, heading))) then
			break
		end
		if not rest(a, FarmAnimalService.WAIT_SECONDS) then
			return
		end
	end
	walk(a, target, "Walk", paceOf(a, "Walk", true) * 0.6, true)
end

-- The troughs in the pen an animal is in that have what it needs, nearest first. Not the
-- ones on the other side of a barn gate that it doesn't go through. `all`: need.troughs(a),
-- for a caller that has it already.
local function troughsFor(a: Animal, p: Vector2, pen: any, need: Need, all: { any }?): { any }
	local troughs: { any } = {}
	for _, t in all or need.troughs(a) do
		-- In the barn, only troughs on the same floor.
		local sameFloor = pen.key ~= BarnPen.KEY or ((t.y or 0) >= 5) == a.up
		if t.penKey == pen.key and sameFloor and need.holds(a, t) > 0 and sameSide(a, p, Vector2.new(t.x, t.z)) then
			table.insert(troughs, t)
		end
	end
	table.sort(troughs, function(q, r)
		return (Vector2.new(q.x, q.z) - p).Magnitude < (Vector2.new(r.x, r.z) - p).Magnitude
	end)
	return troughs
end

local LOST_AFTER = 4 -- times in a row it found no way to a trough

-- For each need it is low on: is there some that it can get to? Then it only has to walk
-- there, and its owner needn't do anything (client/NeedBubbles.luau, OfflineFarm.report).
-- `all` keeps the player's troughs, so that a big farm goes through them only once.
local function seeNear(a: Animal, all: { [Need]: { any } })
	for _, need in { WATER, FOOD } do
		local near = false
		if a.alive and not a.away and AnimalInfo.isLow(a.rec[need.stat], a.info[need.max]) then
			local p = positionOf(a)
			local pen = PlotService.penAt(a.player, p.X, p.Y)
			if pen then
				all[need] = all[need] or need.troughs(a)
				for _, t in troughsFor(a, p, pen, need, all[need]) do
					near = near or a.been[t.uid] == true or (a.reach[t.uid] == true and a.noWay < LOST_AFTER)
				end
			end
		end
		a.near[need.stat] = near
		a.model:SetAttribute(need.near, if near then true else nil)
	end
end

-- Eats or drinks where it stands until it is full, or there is nothing left for it.
-- `ground`: not over the rim, but from what lies on the ground in front of it.
local function takeFrom(a: Animal, trough: any, need: Need, ground: boolean)
	local spill = if ground then GroundSpill.show(a.model, if need == FOOD then "food" else "water", trough.feed) else nil
	Animals.setState(a.model, "Graze") -- head down
	local rec, full = a.rec, a.info[need.max]
	while rec[need.stat] < full - 1e-3 and rest(a, 0.5) do
		local sip = math.min(full * 0.5 / FarmAnimalService.DRINK_SECONDS, full - rec[need.stat])
		local taken = need.take(a, trough.uid, sip)
		if taken <= 0 then
			break
		end
		rec[need.stat] = math.min(full, rec[need.stat] + taken)
		a.model:SetAttribute(need.attribute, rec[need.stat])
		PlayerData.markDirty(a.player)
		if taken < sip - 1e-6 then
			break -- that was the last of it
		end
	end
	GroundSpill.hide(spill)
	-- Its head comes up with the last bite, also when it can't walk off yet.
	a.fedAt = os.clock()
	if a.alive then
		Animals.setState(a.model, "Idle")
	end
end

-- Is it close enough to one of these, within `studs`, to eat or drink from where it stands?
local function inReach(a: Animal, troughs: { any }, studs: number): any
	local p = positionOf(a)
	for _, t in troughs do
		if (Vector2.new(t.x, t.z) - p).Magnitude <= studs + a.side + a.spine + t.sizeX / 2 and openTo(a, p, t) then
			return t
		end
	end
	return nil
end

-- Turns to it, if there is room for that.
local function faceTrough(a: Animal, trough: any)
	local p, yaw = positionOf(a)
	local d = Vector2.new(trough.x, trough.z) - p
	local heading = math.atan2(d.Y, d.X)
	local off = math.abs((-yaw - math.pi / 2 - heading + math.pi) % (2 * math.pi) - math.pi)
	local walls = wallsTo(a, p, trough)
	local others = AnimalHerd.near(a.model, a.side + a.spine)
	if
		off > 0.3
		and PenWalk.turnClear(walls, p, -yaw - math.pi / 2, heading, 0.2, 1, a.spine, tightSide(a), Animals.turnRate(a.rec.size))
		and not AnimalHerd.taken(a.model, others, worldFlat(a, p), worldHeading(a, heading))
	then
		swing(a, heading)
	end
end

-- Goes to the nearest trough in the same pen that has what it needs, and drinks
-- or eats until full. "wait" when others were in the way and it should try again
-- soon, "none" when there is nothing for it or no way to it.
local FEW = 6 -- free places further back that it looks for a way to
local function visitTrough(a: Animal, p: Vector2, pen: any, need: Need): "done" | "wait" | "none"
	local troughs = troughsFor(a, p, pen, need)
	if #troughs == 0 then
		return "none"
	end
	-- With its whole body to any of them first. It squeezes only when there is no place for
	-- that, or when it has found no way there a few times.
	local tries: { { trough: any, share: number } } = {}
	local whole = false
	for _, share in FarmAnimalService.SQUEEZE do
		for _, trough in troughs do
			if #usable(a, p, pen, trough, share) > 0 then
				whole = whole or share == 1
				table.insert(tries, { trough = trough, share = share })
			end
		end
	end
	local waiting = false
	local trough: any, route: { Vector2 }?, stand: Stand? = nil, nil, nil
	for _, try in tries do
		if try.share < 1 and (waiting or (whole and a.noWay < FarmAnimalService.SQUEEZE_AFTER)) then
			break
		end
		local kept
		trough = try.trough
		route, stand, kept = wayToTrough(a, p, trough, try.share, usable(a, p, pen, trough, try.share), math.huge)
		if not a.alive or a.interrupted then
			return "wait"
		end
		waiting = waiting or kept
		if route then
			break
		end
	end
	if not route and waiting then
		-- The others have every place at the rim: behind them.
		local close = if AnimalHerd.crowded(a.model, AnimalHerd.near(a.model, a.side + a.spine)) then nil else inReach(a, troughs, FarmAnimalService.CLOSE)
		for _, t in if close then {} else troughs do
			trough = t
			route, stand = wayToTrough(a, p, t, 1, furtherBack(a, p, pen, t), FEW)
			if not a.alive or a.interrupted then
				return "wait"
			end
			if route then
				break
			end
		end
	end
	if route and stand then
		a.noWay = 0
		local speed = paceOf(a, "Walk", true)
		-- There, turned to the trough, and one slow step until its nose is over the rim.
		local arrived = follow(a, route, wallsTo(a, p, trough), speed)
		if arrived then
			local _, yaw = positionOf(a)
			local off = (-yaw - math.pi / 2 - stand.heading + math.pi) % (2 * math.pi) - math.pi
			arrived = math.abs(off) <= 0.1 or swing(a, stand.heading)
		end
		-- Too short to reach over the rim (a duck, a chicken, a frog...): it stays
		-- where it stands and eats spilled feed, or drinks from a puddle, on the
		-- ground at the trough's foot, so its Graze aims at something.
		local ground = stand.nudge == 0 or (trough.sizeY ~= nil and GroundSpill.short(a.model, trough.sizeY))
		local nudge = if ground then 0 else stand.nudge
		if arrived and nudge > 0 then
			arrived = walk(a, (positionOf(a)) + direction(stand.heading) * nudge, "Walk", math.min(speed, 1))
		end
		if not a.alive or a.interrupted then
			return "wait"
		end
		if arrived then
			a.been[trough.uid] = true
			takeFrom(a, trough, need, ground)
			if a.alive and not a.interrupted and nudge + a.backOut > 0 then
				backOff(a, stand.heading, nudge + a.backOut)
			end
			return "done"
		end
		waiting = true
	end
	if waiting then
		-- No room anywhere, or too much of a crowd on the way: from where it stands.
		local near = inReach(a, troughs, FarmAnimalService.BACK_REACH)
		a.patience = 0
		if not near then
			return "wait" -- too far: it walks about a little and tries again from there
		end
		AnimalHerd.unclaim(a.model)
		faceTrough(a, near)
		takeFrom(a, near, need, true)
		a.leaving = true
		return "done"
	end
	-- It may only have stood awkwardly. Once it keeps failing, look at the troughs again.
	a.noWay += 1
	if a.noWay == LOST_AFTER then
		FarmAnimalService.checkTroughs(a.player)
	end
	return "none"
end

-------------------------------------------------------------------------------
-- Troughs that animals can't get to
-------------------------------------------------------------------------------
-- A while after anything changes on a farm, one animal of every kind and size in a pen
-- looks for a way to each trough there. A trough that none of them can get to, or that
-- one has no other instead of, gets the tag Water.BLOCKED_TAG and CantReach, the
-- names of those animals (client/TroughSigns.luau). So does one outside any fence.
-- An animal may only be standing awkwardly, so it looks again after a while, and only
-- a trough that is still out of reach then gets a message too.
local CHECK_AFTER = 1.5 -- seconds without another change
local CHECK_AGAIN = 30 -- seconds, as long as there is one out of reach
local checks: { [any]: number } = setmetatable({}, { __mode = "k" }) :: any
local joined: { [any]: boolean } = setmetatable({}, { __mode = "k" }) :: any -- not told yet who is hungry
local fails: { [any]: { [string]: number } } = setmetatable({}, { __mode = "k" }) :: any -- by trough, in a row

-- Can it get there from where it is, if no other animal were in the way? Nil when
-- something changed meanwhile.
local function canReach(a: Animal, pen: any, trough: any): boolean?
	if a.been[trough.uid] then
		return true
	end
	local p, yaw = positionOf(a)
	local current = a.places
	for _, share in FarmAnimalService.SQUEEZE do
		local goals: { PenWalk.Goal } = {}
		for _, stand in usable(a, p, pen, trough, share) do
			table.insert(goals, { p = stand.spot, heading = stand.heading })
		end
		local spine, side = bodyAt(a, share)
		breathe()
		local route = planTo(a, wallsTo(a, p, trough), p, goals, {
			facing = -yaw - math.pi / 2,
			spine = spine,
			side = side,
			pause = function(): boolean
				breathe()
				return a.alive and a.places == current
			end,
		})
		if not a.alive or a.places ~= current then
			return nil
		end
		if route then
			return true
		end
	end
	return false
end

-- One that a pen at the barn is too weak for stays on its side of the barn's gates: true
-- in the barn, false outside. The troughs on the other side are not for it. Nil for the rest.
local function keptOn(a: Animal, p: Vector2): boolean?
	local pens = PlotService.pensOf(a.player)
	for _, door in if pens and not a.up then pens.doors else {} do
		if pens and (pens.strength[door.region] or 0) < a.tier then
			return FarmPens.regionAt(pens, p.X, p.Y) == "barn"
		end
	end
	return nil
end

local function lookAtTroughs(player: any, stale: () -> boolean)
	local plot, farm = plotOf(player), farms[player]
	if not plot or not farm then
		return
	end
	local blocked: { [string]: string } = {} -- by trough, whom for
	local all: { any } = {}
	local reach: { [Animal]: { [string]: boolean } } = {}
	for _, need in { WATER, FOOD } do
		local troughs = need.troughs({ player = player } :: any)
		for _, t in troughs do
			table.insert(all, t)
			if not t.penKey then
				blocked[t.uid] = ""
			end
		end
		-- By pen and floor: who lives there, and who gets where.
		local seen: { [string]: { a: Animal, pen: any, names: { string }, herd: { Animal } } } = {}
		for _, a in farm do
			if a.alive and not a.away then
				local p = positionOf(a)
				local pen = PlotService.penAt(player, p.X, p.Y)
				if pen then
					-- About the same size will do; the biggest of them has to get there.
					local kind = string.format("%s:%s:%s:%s:%d", pen.key, tostring(a.up), tostring(keptOn(a, p)), a.rec.variant, math.floor(a.rec.size * 3))
					local same = seen[kind]
					if same then
						table.insert(same.names, a.rec.name)
						table.insert(same.herd, a)
						if a.rec.size > same.a.rec.size then
							same.a = a
						end
					else
						seen[kind] = { a = a, pen = pen, names = { a.rec.name }, herd = { a } }
					end
				end
			end
		end
		local reached: { [string]: boolean } = {}
		local failed: { [string]: { { names: { string }, stranded: boolean } } } = {}
		for _, kind in seen do
			local missed: { string } = {}
			local any = false
			for _, t in troughs do
				local sameFloor = kind.pen.key ~= BarnPen.KEY or ((t.y or 0) >= 5) == kind.a.up
				local kept = keptOn(kind.a, (positionOf(kind.a)))
				if t.penKey == kind.pen.key and sameFloor and (kept == nil or kept == (FarmPens.regionAt(PlotService.pensOf(player) :: FarmPens.Farm, t.x, t.z) == "barn")) then
					local ok = canReach(kind.a, kind.pen, t)
					if stale() then
						return
					end
					for _, one in kind.herd do
						reach[one] = reach[one] or {}
						reach[one][t.uid] = ok == true
					end
					if ok then
						reached[t.uid], any = true, true
					elseif ok == false then
						table.insert(missed, t.uid)
					end
				end
			end
			for _, uid in missed do
				failed[uid] = failed[uid] or {}
				table.insert(failed[uid], { names = kind.names, stranded = not any })
			end
		end
		for uid, list in failed do
			local names: { string } = {}
			for _, one in list do
				if one.stranded or not reached[uid] then
					for _, name in one.names do
						table.insert(names, name)
					end
				end
			end
			if #names > 0 then
				table.sort(names)
				local more = #names - 3
				blocked[uid] = table.concat(names, ", ", 1, math.min(#names, 3)) .. (if more > 0 then " and " .. more .. " more" else "")
			end
		end
	end

	for a, troughs in reach do
		a.reach = troughs
	end
	if joined[player] then
		joined[player] = nil
		local home: { Animal } = {}
		local cache = {}
		for _, a in farm do
			if a.alive and not a.away then
				seeNear(a, cache)
				table.insert(home, a)
			end
		end
		local needy = OfflineFarm.report(home)
		if needy then
			Net.notify(player, needy, "error") -- the client keeps it until the loading screen is gone
		end
	end

	local before, now = fails[player] or {}, {}
	fails[player] = now
	for _, t in all do
		local model = plot.models[t.uid]
		if not model then
			continue
		end
		local names = blocked[t.uid]
		model:SetAttribute("CantReach", names)
		if names then
			model:AddTag(Water.BLOCKED_TAG)
		else
			model:RemoveTag(Water.BLOCKED_TAG)
		end
		if not names or names == "" then
			continue
		end
		now[t.uid] = (before[t.uid] or 0) + 1
		if now[t.uid] == 2 then
			Net.notify(player, names .. " can't reach the " .. Catalog.get(plot.records[t.uid].id).name .. ". Give it more room around it.", "error")
		end
	end
	if next(now) then
		FarmAnimalService.checkTroughs(player, CHECK_AGAIN)
	end
end

function FarmAnimalService.checkTroughs(player: any, after: number?)
	local mine = (checks[player] or 0) + 1
	checks[player] = mine
	task.delay(after or CHECK_AFTER, function()
		local function stale(): boolean
			return checks[player] ~= mine or farms[player] == nil
		end
		if not stale() then
			lookAtTroughs(player, stale)
		end
	end)
end

-- The one thing an animal sees to now. It keeps to what it has started on: going
-- back and forth between water and food, it would get neither.
local function goalOf(a: Animal): Need?
	local goal: Need? = a.goal
	if goal and a.rec[goal.stat] < a.info[goal.max] - 1e-3 then
		return goal
	end
	a.goal = nil
	local least = math.huge
	for _, need in { WATER, FOOD } do
		local share = a.rec[need.stat] / a.info[need.max]
		if wants(a, need) and os.clock() >= a.next[need.stat] and share < least then
			a.goal, least = need, share
		end
	end
	return a.goal
end

local function seeTo(a: Animal, p: Vector2, pen: any, need: Need)
	local result = visitTrough(a, p, pen, need)
	if a.interrupted then
		return -- the farm changed: the same thing again, from here
	end
	if result == "wait" then
		a.waits[need.stat] = a.waits[need.stat] or os.clock()
	elseif result == "done" then
		a.waits[need.stat] = nil
	end
	if result == "wait" and a.patience <= FarmAnimalService.PATIENCE then
		a.next[need.stat] = os.clock() + FarmAnimalService.QUEUE_RETRY
		return
	end
	-- Full, or it gives up for now: time for the other one.
	a.goal = nil
	a.next[need.stat] = if wants(a, need) then os.clock() + FarmAnimalService.DRINK_RETRY else 0
end

-- Somebody just filled a trough: the hungry, or thirsty, animals that can use it go there
-- together, not each at the moment it happens to look again.
local function filled(player: any, uid: string, need: Need)
	for _, a in farms[player] or {} do
		if not a.alive or a.away or a.leash or a.goal or not wants(a, need) then
			continue
		end
		local p = positionOf(a)
		local pen = PlotService.penAt(player, p.X, p.Y)
		for _, t in if pen then troughsFor(a, p, pen, need) else {} do
			if t.uid == uid then
				a.next[need.stat] = 0
				a.interrupted = true -- it drops what it is doing
				break
			end
		end
	end
end

-------------------------------------------------------------------------------
-- One animal's life
-------------------------------------------------------------------------------
local function setPenned(a: Animal, penned: boolean)
	if a.penned == penned then
		return
	end
	if a.penned and not penned then
		Net.notify(a.player, a.rec.name .. " isn't fenced in any more and can run away!", "error")
	end
	a.penned = penned
	a.model:SetAttribute("Penned", penned)
end

-- `putAnyway`: its owner just put it there after the warning.
local function setWeak(a: Animal, weak: boolean, putAnyway: boolean?)
	if a.weak ~= weak then
		a.weak = weak
		a.model:SetAttribute("WeakFence", if weak then true else nil)
	end
	a.putAnyway = weak and (a.putAnyway or putAnyway == true)
	if not weak then
		a.outAt = nil
		a.noOut = 0
		a.noIn = 0
	elseif not a.outAt then
		local wait = if putAnyway then FarmAnimalService.ESCAPE_AFTER else FarmAnimalService.ESCAPE_WARNED
		a.outAt = os.clock() + rng:NextNumber(wait.Min, wait.Max)
	end
end

-- Its time has come to walk out of a fence that is too weak. False when it can't yet.
local function escape(a: Animal, p: Vector2): boolean
	if not breakOut(a, p) then
		a.noOut += 1
		a.outAt = os.clock() + FarmAnimalService.ESCAPE_RETRY
		return false
	end
	local q = positionOf(a)
	if PlotService.penAt(a.player, q.X, q.Y) then
		a.outAt = os.clock() + FarmAnimalService.ESCAPE_RETRY -- in the pen next door, on to the next fence
	else
		a.penned = false
		a.fled = true
		a.model:SetAttribute("Penned", false)
		Net.notify(
			a.player,
			string.format("%s walked out through its fence! It needs a %s. Put it away before it leaves your land.", a.rec.name, Catalog.fenceNeed(AnimalInfo.speciesOf(a.rec.variant))),
			"error"
		)
	end
	return true
end

-- The seconds left to catch a loose animal, for its owner's panel.
local function showLeft(a: Animal)
	a.model:SetAttribute("LooseLeft", math.ceil(math.max(0, FarmAnimalService.STRAY_SECONDS - (a.rec.placed.strayed or 0))))
end

-- Off the land: from here on it is ChaseService's, until its owner catches it or it is
-- gone for good (strayOn).
local function runOff(a: Animal, p: Vector2)
	a.alive = false
	a.rec.placed.loose = true
	a.rec.placed.strayed = 0
	showLeft(a)
	setWeak(a, false)
	a.model:SetAttribute("Loose", true)
	a.model:SetAttribute("Penned", false)
	Animals.halt(a.model)
	local out = if p.Magnitude > 0.1 then p.Unit else Vector2.new(0, -1)
	ChaseService.setLoose(a.model, worldPoint(a, p + out * 20), 18)
	PlayerData.markDirty(a.player)
	Net.notify(a.player, string.format("%s ran off your farm! Catch it within %d minutes, or it's gone for good.", a.rec.name, FarmAnimalService.STRAY_SECONDS / 60), "error")
end

-- Will it go into the barn from the pen it is in, instead of walking out?
local function headsInside(a: Animal, p: Vector2): boolean
	local pens = PlotService.pensOf(a.player)
	if a.up or a.putAnyway or a.noIn >= FarmAnimalService.INSIDE_TRIES or not pens then
		return false
	end
	local region = FarmPens.regionAt(pens, p.X, p.Y)
	for _, door in doorsFor(a, true) do
		if door.region == region then
			return true
		end
	end
	return false
end

local warnWeak: (any, FarmPens.Farm?) -> () -- below
local comeHome: (Animal) -> () -- below, with what it needs to know whether a spot is free
local makeAnew: (Animal) -> () -- below

-- Has its owner got off in one of the pens on their own farm?
local function backInPen(a: Animal): boolean
	local p = positionOf(a)
	return onLand(a.plot, p) and PlotService.penAt(a.player, p.X, p.Y) ~= nil
end

-- Out with its owner, behind them or under them, until they let it off or leave the farm
-- world.
local function walkOnLeash(a: Animal)
	local leash = a.leash
	a.outAt = nil
	a.fled = false
	a.patience = 0
	a.leaving = false
	a.goal = nil
	a.places = {}
	a.up = false
	a.model:SetAttribute(AnimalHerd.LOFT, false)
	local function going(): boolean
		return a.alive and a.leash == leash and a.model.Parent ~= nil and TravelService.worldOf(a.player) == Worlds.HOME
	end
	while leash and going() do
		local ride = a.ride
		if not ride then
			LeashService.follow(a.player, a.model, function()
				return a.ride == nil and going()
			end)
			continue
		end
		local ending = RideService.ride(a.player, a.model, function()
			return a.ride == ride and going()
		end)
		if a.ride == ride then
			a.ride = nil
		end
		if ending == "fell" or (a.ride == nil and going() and backInPen(a)) then
			break
		end
	end
	if not a.alive or not a.model.Parent or a.leash ~= leash then
		return -- gone, let off, or already on the next walk: live() looks again
	end
	a.leash = nil
	a.model:SetAttribute("Leashed", nil)
end

local function live(a: Animal)
	rest(a, rng:NextNumber(0.5, 2))
	while a.alive and a.model.Parent do
		if a.interrupted or a.patience == 0 or a.patience > FarmAnimalService.PATIENCE then
			-- One that others keep from a trough keeps the place it was after.
			a.patience = 0
			AnimalHerd.unclaim(a.model)
		end
		a.interrupted = false
		if a.leash then
			walkOnLeash(a)
			continue
		elseif a.away then
			comeHome(a)
		end
		local p = positionOf(a)
		local here = barnOf(a.plot)
		if a.up and not (here and BarnPen.contains(here.at, here.tier, p.X, p.Y)) then
			-- The barn went away under it: it is on the ground now.
			a.up = false
			a.model:SetAttribute(AnimalHerd.LOFT, false)
			a.rec.placed.up = nil
		end
		if not onLand(a.plot, p) then
			runOff(a, p)
			return
		end
		local pen = PlotService.penAt(a.player, p.X, p.Y)
		setPenned(a, pen ~= nil)
		a.fled = a.fled and pen == nil
		setWeak(a, pen ~= nil and not a.up and strengthAt(a.player, p) < a.tier)
		local need = if pen then goalOf(a) else nil
		if stepBack(a, p) then
			a.goal = nil
		elseif a.weak and os.clock() >= a.inAt and headsInside(a, p) then
			if not goInside(a, p) and not a.interrupted then
				a.noIn += 1
				a.inAt = os.clock() + FarmAnimalService.DRINK_RETRY
				if a.noIn == FarmAnimalService.INSIDE_TRIES then
					warnWeak(a.player)
				end
			end
		elseif a.outAt and os.clock() >= a.outAt and escape(a, p) then
			a.goal = nil
		elseif pen and need and os.clock() >= a.next[need.stat] then
			seeTo(a, p, pen, need)
		elseif need and a.patience % 2 == 1 and not AnimalHerd.crowded(a.model, AnimalHerd.near(a.model, a.side + a.spine)) then
			-- Waiting for its turn: it stands there, and every other time makes room.
			if a.model:GetAttribute("AnimalState") ~= "Idle" then
				Animals.setState(a.model, "Idle")
			end
			rest(a, 1)
		else
			wanderStep(a, p, pen ~= nil)
		end
		task.wait()
	end
	makeAnew(a)
end

local function syncStats(a: Animal)
	local m, rec = a.model, a.rec
	m:SetAttribute("AnimalName", rec.name)
	m:SetAttribute("Water", rec.water)
	m:SetAttribute("Food", rec.food)
	m:SetAttribute("Grow", rec.grow)
end

-- Puts a record's animal into the world. Nil when its model isn't imported.
local function putOut(player: any, plot: any, rec: any): Animal?
	local placed = rec.placed
	local upright = plot.info.cframe * CFrame.Angles(0, placed.yaw, 0)
	local at = upright - upright.Position + groundPoint(plot, Vector2.new(placed.x, placed.z), placed.up)
	local model = Animals.spawn(rec.variant, at, folder, rec.size, rec.finish)
	if not model then
		return nil
	end
	model.Name = rec.variant
	local body = AnimalNav.body(model)
	local a: Animal = {
		player = player,
		rec = rec,
		info = infoOf(rec),
		model = model,
		plot = plot,
		side = body.side,
		spine = body.spine,
		height = body.height,
		heading = -placed.yaw - math.pi / 2,
		up = placed.up == true,
		penned = nil,
		weak = nil,
		outAt = nil,
		noOut = 0,
		putAnyway = false,
		noIn = 0,
		inAt = 0,
		fled = false,
		alive = true,
		interrupted = false,
		tier = tierOf(rec),
		feedTier = Feed.feedTierOfSpecies(AnimalInfo.speciesOf(rec.variant), placed.oldFeed),
		next = { water = 0, food = 0 },
		backOut = 0,
		goal = nil,
		places = {},
		waits = {},
		been = {},
		reach = {},
		near = {},
		stuck = 0,
		paved = 0,
		fedAt = -math.huge,
		noWay = 0,
		bound = nil,
		leaving = false,
		patience = 0,
		leash = nil,
		ride = nil,
		away = false,
	}
	model:SetAttribute(AnimalHerd.LOFT, a.up)
	model:SetAttribute("Variant", rec.variant)
	model:SetAttribute("OldFeed", placed.oldFeed) -- it still eats Mythic (Feed.feedTierOfSpecies)
	model:SetAttribute("AnimalUid", rec.uid)
	model:SetAttribute("OwnerUserId", player.UserId)
	model:SetAttribute("OwnerName", tostring(player.Name))
	syncStats(a)
	farms[player][rec.uid] = a
	return a
end

-- Takes an animal's model out of the world; its record stays.
local function takeIn(a: Animal)
	a.alive = false
	if RideService.isOn(a.player, a.model) then
		RideService.getOff(a.player, true)
	end
	local farm = farms[a.player]
	if farm and farm[a.rec.uid] == a then
		farm[a.rec.uid] = nil
	end
	if a.model.Parent then
		if a.rec.placed and a.rec.placed.loose then
			ChaseService.remove(a.model)
		else
			a.model:Destroy()
		end
	end
end

-- Something deleted the model of an animal that is still out, such as Roblox at the bottom of
-- the world. Its record is fine, so it stands in its place on the farm again.
function makeAnew(a: Animal)
	local farm = farms[a.player]
	if not a.alive or not farm or farm[a.rec.uid] ~= a then
		return -- it was taken in
	end
	takeIn(a)
	local new = putOut(a.player, a.plot, a.rec)
	if not new then
		warn("[FarmAnimalService] no model for", a.rec.variant)
		return
	end
	Net.notify(a.player, a.rec.name .. " is back in its place on your farm.", "info")
	task.spawn(live, new)
	PlayerData.markDirty(a.player)
	FarmAnimalService.checkTroughs(a.player)
end

-------------------------------------------------------------------------------
-- Requests
-------------------------------------------------------------------------------
-- The size of a bag animal's body, measured once.
local bodies: { [string]: AnimalNav.Body } = {}
local function bodyOf(rec: any): AnimalNav.Body?
	local key = string.format("%s:%s:%s", rec.variant, tostring(rec.size), rec.finish or "")
	if not bodies[key] then
		local model = Animals.build(rec.variant, rec.size, rec.finish)
		if not model then
			return nil
		end
		bodies[key] = AnimalNav.body(model)
		model:Destroy()
	end
	return bodies[key]
end

-- The space the animals in a pen take up, in the barn on one of its floors.
-- `but` leaves one animal out.
local function spaceUsed(player: any, key: string, up: boolean?, but: any?): number
	local used = 0
	for _, a in farms[player] or {} do
		if not a.alive or a.rec == but then
			continue
		end
		local p, _, loft = homeOf(a)
		if up == nil or loft == up then
			local pen = PlotService.penAt(player, p.X, p.Y)
			if pen and pen.key == key then
				used += a.info.space
			end
		end
	end
	return used
end

-- What the sign on a fence shows: the pen's space and how much of it is used. An admin
-- with their perks on may look at anyone's.
local function getEnclosure(player: any, payload: any): any
	local uid = Net.check.string(payload.uid)
	if not uid then
		return Net.fail("Bad request.")
	end
	local result, owner, key = PlotService.getEnclosure(uid)
	if not result then
		return Net.fail("That isn't a fence.")
	end
	if not owner or (owner ~= player and not AdminList.isAdmin(player)) then
		return Net.fail("You can only measure pens on your own farm.")
	end
	result.used = if key then spaceUsed(owner, key) else 0
	return result
end

-- The same for the player's own barn. Each floor has its own space, until a pen is
-- joined to it (yardUnits above 0): then all of it is one.
local function getBarn(player: any, _payload: any): any
	local plot = plotOf(player)
	local here = plot and farms[player] and barnOf(plot)
	if not here then
		return Net.fail("You don't have a farm right now.")
	end
	return {
		ok = true,
		noStateChange = true,
		tier = here.tier.tier,
		floorUnits = Progression.areaToUnits(BarnPen.floorArea(here.tier)),
		yardUnits = Progression.areaToUnits((PlotService.pensOf(player) :: FarmPens.Farm).yard),
		groundUsed = spaceUsed(player, BarnPen.KEY, false),
		loftUsed = spaceUsed(player, BarnPen.KEY, true),
	}
end

-- Why an animal can't stand at a plot-local spot: the whole sentence, and a few
-- words for the placing bar. Nil when it can.
type Refusal = { error: string, short: string }
local function refusalAt(player: any, plot: any, rec: any, p: Vector2, yaw: number, up: boolean, pen: any): Refusal?
	local function no(message: string, short: string): Refusal
		return { error = message, short = short }
	end
	if not onLand(plot, p) then
		return no("Animals can only live on land you've bought.", "Outside your land")
	end
	local layout = layoutOf(player, plot)
	local indoors = pen ~= nil and pen.inside
	local here = barnOf(plot)
	if up and here and not BarnPen.upperContains(here.at, here.tier, p.X, p.Y) then
		return no("Pick a spot further in on the loft floor, away from the stairs.", "Too close to the stairs")
	end
	for _, s in (if up then layout.loftSolids else layout.solids) do
		if not (indoors and s == layout.barn) and PenWalk.inRectangle(p, s.x, s.z, s.yaw, s.sx, s.sz) then
			return no("Something is in the way there.", "Something is in the way")
		end
	end
	if not up and PenWalk.wallDistance(layout.fences, p) < 1 then
		return no("That's right on the fence. Pick a spot inside it.", "Too close to the fence")
	end
	if pen then
		local need = infoOf(rec).space
		if pen.yard > 0 then
			local free = math.max(0, Progression.areaToUnits(pen.area) - spaceUsed(player, pen.key, nil, rec))
			if need > free + 0.05 then
				return no(
					string.format("%s needs %.4g Sq Ft, and your barn and the pen joined to it have %.4g Sq Ft left.", rec.name, need, free),
					string.format("Not enough room: %.4g Sq Ft left", free)
				)
			end
		elseif indoors and here then
			-- Every floor has its own space. In a farm saved before that, a floor
			-- can hold more: those animals stay, and it takes no more until there
			-- is room again.
			local each = Progression.areaToUnits(BarnPen.floorArea(here.tier))
			local free = math.max(0, each - spaceUsed(player, pen.key, up, rec))
			if need > free + 0.05 then
				local otherFits = need <= each - spaceUsed(player, pen.key, not up) + 0.05
				local hint = if not otherFits then "" elseif up then " Try the ground floor." else " Try the loft."
				return no(
					string.format("%s needs %.4g Sq Ft, and the barn's %s has %.4g Sq Ft left.%s", rec.name, need, if up then "loft" else "ground floor", free, hint),
					string.format("%s: only %.4g Sq Ft left.%s", if up then "Loft" else "Ground floor", free, hint)
				)
			end
		else
			local free = math.max(0, Progression.areaToUnits(pen.area) - spaceUsed(player, pen.key))
			if need > free + 0.05 then
				return no(
					string.format("%s needs %.4g Sq Ft, and this pen has %.4g Sq Ft left.", rec.name, need, free),
					string.format("Not enough room: %.4g Sq Ft left", free)
				)
			end
		end
	end
	local body = bodyOf(rec)
	if not body then
		return no("This animal's model hasn't been imported yet (docs/ANIMALS.md).", "This animal isn't ready yet")
	end
	if indoors and here and (if up then not BarnPen.fitsUpper(here.tier, body.height, body.side * 2) else body.height >= here.tier.groundHeight - 1) then
		-- Not with its head through the ceiling or the roof.
		return no(
			rec.name .. " is too tall for " .. (if up then "this loft. Try the ground floor." else "this barn."),
			if up then "Too tall for the loft" else "Too tall for this barn"
		)
	end
	local heading = -yaw - math.pi / 2
	local function fits(walls: { PenWalk.Wall }): boolean
		return PenWalk.bodyDistance(walls, p, heading, body.spine) >= body.side - AnimalNav.PADDING
	end
	if not indoors then
		-- Out here only as much of a bigger one has to be clear as an ordinary one of its kind
		-- takes up, round its middle. All of it would hardly ever be: a pen of the space it needs
		-- is smaller than a giant is long, so it reached a trough, or the barn over the fence. The rest
		-- of it sticks through things, as it does through fences and at a trough (usable).
		local size = math.max(tonumber(rec.size) or 1, 1)
		local side = (body.side - AnimalNav.PADDING) / size
		local clear = PenWalk.bodyDistance(AnimalNav.walls(layout.solids, p), p, heading, body.spine / size) >= side
		return if clear then nil else no("Something is in the way there.", "Something is in the way")
	end
	if here and not fits(if up then BarnPen.upperEdges(here.at, here.tier, body.height) else BarnPen.edges(here.at, here.tier)) then
		if up and fits(BarnPen.upperEdges(here.at, here.tier)) then
			return no("The roof is too low for " .. rec.name .. " there. Move it to the middle of the loft.", "Too low: move to the middle")
		end
		return no(rec.name .. " is too close to the wall. Move it further in, or turn it.", "Too close to the wall: move in or turn")
	end
	local reach = body.side + body.spine
	local clear = fits(wallsFor({ player = player, plot = plot, up = up, height = body.height, side = body.side, tier = tierOf(rec) }, p, reach + 2))
	if clear then
		-- Not under the stairs either.
		local world = plot.info.cframe:PointToWorldSpace(Vector3.new(p.X, 0, p.Y))
		for _, o in AnimalNav.around(world.X, world.Z, reach, body.height, if up then layout.aloft else { plot.items }, if up then loftY(plot) else nil) do
			clear = clear and not PenWalk.inRectangle(Vector2.new(world.X, world.Z), o.x, o.z, o.yaw, o.sx, o.sz)
		end
	end
	return if clear then nil else no(rec.name .. " doesn't fit there. Try a more open spot.", "Something is in the way")
end

-- Back from a walk. In its own pen it stays where it was let off; from anywhere
-- else it goes back to its place, and from a pen at the barn that is too weak for it too.
function comeHome(a: Animal)
	local plot, placed = a.plot, a.rec.placed
	local home = homeOf(a)
	local p, yaw = positionOf(a)
	local pen, homePen = PlotService.penAt(a.player, p.X, p.Y), PlotService.penAt(a.player, home.X, home.Y)
	local same = (pen and pen.key) == (homePen and homePen.key) and not (pen and pen.inside) and not placed.up
		and (strengthAt(a.player, p) >= a.tier or strengthAt(a.player, home) < a.tier)
	if not (same and refusalAt(a.player, plot, a.rec, p, yaw, false, nil) == nil) then
		a.up = placed.up == true
		Animals.halt(a.model)
		local upright = plot.info.cframe * CFrame.Angles(0, placed.yaw, 0)
		a.model:PivotTo(upright - upright.Position + groundPoint(plot, home, a.up))
		yaw = placed.yaw
		Net.notify(a.player, a.rec.name .. " is back in its place on your farm.", "info")
	end
	a.heading = -yaw - math.pi / 2
	a.model:SetAttribute(AnimalHerd.LOFT, a.up)
	a.away = false
	savePosition(a)
	PlayerData.markDirty(a.player)
	FarmAnimalService.checkTroughs(a.player)
end

-- With `check` it only answers whether the spot is fine, for the placing bar.
local function place(player: any, payload: any): any
	local plot = plotOf(player)
	if not plot or not farms[player] then
		return Net.fail("You don't have a farm right now.")
	end
	local uid = Net.check.string(payload.uid)
	local cf = Net.check.cframe(payload.cframe)
	local rec = uid and AnimalService.find(player, uid)
	if not rec or not cf then
		return Net.fail("That animal isn't in your inventory.")
	end
	if rec.placed then
		return Net.fail(rec.name .. " is already out.")
	end
	local rel = plot.info.cframe:ToObjectSpace(cf)
	local p, yaw = Vector2.new(rel.X, rel.Z), PlotService.yawOf(rel)
	local pen = PlotService.penAt(player, p.X, p.Y)
	-- Up on the loft? The spot it was put down on is near the loft floor.
	local loft = loftY(plot)
	local up = loft ~= nil and cf.Position.Y > loft - 2
	local refusal = refusalAt(player, plot, rec, p, yaw, up, pen)
	if payload.check == true then
		return { ok = true, noStateChange = true, problem = if refusal then refusal.short else nil }
	end
	if refusal then
		return Net.fail(refusal.error)
	end
	local strength = strengthAt(player, p)
	local weak = pen ~= nil and not up and strength < tierOf(rec)
	if (not pen or weak) and payload.confirmed ~= true then
		-- `weak`: the fence that is there and can't hold it.
		return { ok = true, noStateChange = true, needsConfirm = true, weak = if weak then Catalog.fenceOfTier(strength).name else nil }
	end
	rec.placed = { x = p.X, z = p.Y, yaw = yaw, up = if up then true else nil }
	local a = putOut(player, plot, rec)
	if not a then
		rec.placed = nil
		return Net.fail("This animal's model hasn't been imported yet (docs/ANIMALS.md).")
	end
	setPenned(a, pen ~= nil)
	setWeak(a, weak, true)
	task.spawn(live, a)
	FarmAnimalService.checkTroughs(player)
	return { ok = true }
end

local function store(player: any, payload: any): any
	local uid = Net.check.string(payload.uid)
	local farm = farms[player]
	local a = uid and farm and farm[uid]
	if not a then
		return Net.fail("That animal isn't on your farm.")
	end
	if a.rec.placed.loose then
		return Net.fail(a.rec.name .. " is on the loose. You'll have to catch it first.")
	end
	FarmAnimalService.toBag(player, a.rec)
	return { ok = true }
end

-- "Pick up all": the animals that keep a fence from being stored go in the bag, also one of
-- them that is on the leash.
local function pickUpAnimals(player: any, payload: any): any
	local uid = Net.check.string(payload.uid)
	local held = uid and PlotService.heldBy(player, uid)
	if not held then
		return Net.fail("That isn't a fence on your farm.")
	end
	for _, one in held do
		FarmAnimalService.toBag(player, one.rec)
	end
	return { ok = true, count = #held }
end

-- For trades and for selling. Anything else that has hold of an animal on a farm belongs in here too.
function FarmAnimalService.keptBy(player: any, rec: any): string?
	if not rec.placed then
		return nil
	end
	local a = farms[player] and farms[player][rec.uid]
	if rec.placed.loose then
		return rec.name .. " is on the loose. You'll have to catch it first."
	elseif a and a.leash then
		return rec.name .. " is on a walk with you. Send it home first."
	end
	return nil
end

function FarmAnimalService.toBag(player: any, rec: any)
	local a = farms[player] and farms[player][rec.uid]
	if a then
		takeIn(a)
	end
	rec.placed = nil
	FarmAnimalService.checkTroughs(player)
end

local function setLeash(a: Animal, on: boolean)
	if on then
		savePosition(a) -- this is its place until it is back
		-- On the land, even for one that was just about to run off.
		local edge, placed = landHalf(a.plot) - 4, a.rec.placed
		placed.x, placed.z = math.clamp(placed.x, -edge, edge), math.clamp(placed.z, -edge, edge)
		a.away = true
		a.leash = {}
	else
		a.leash = nil
		a.ride = nil
		if RideService.isOn(a.player, a.model) then
			RideService.getOff(a.player, true)
		end
	end
	a.model:SetAttribute("Leashed", if on then true else nil)
	a.interrupted = true -- live() takes it from here
end

-- The animal a request is about, if it can be taken out. Otherwise why not.
local function forWalk(player: any, payload: any): (Animal?, string)
	local uid = Net.check.string(payload.uid)
	local farm = farms[player]
	local a = uid and farm and farm[uid]
	if not a then
		return nil, "That animal isn't on your farm."
	elseif a.rec.placed.loose then
		return nil, a.rec.name .. " is on the loose. You'll have to catch it first."
	end
	return a, ""
end

-- One animal at a time: the one that was on the leash goes home.
local function takeOut(a: Animal)
	for _, other in farms[a.player] do
		if other ~= a and other.leash then
			setLeash(other, false)
		end
	end
	if not a.leash then
		setLeash(a, true)
	end
end

local function leash(player: any, payload: any): any
	local a, why = forWalk(player, payload)
	if not a then
		return Net.fail(why)
	end
	if payload.on ~= true then
		if a.leash then
			setLeash(a, false)
		end
	elseif TravelService.worldOf(player) ~= Worlds.HOME then
		return Net.fail("You can only walk your animals around Farmerville.")
	else
		takeOut(a)
	end
	return { ok = true, noStateChange = true }
end

-- Getting on waits for the animal to stop what it is doing, so that nothing of that moves
-- it once it is under its rider.
local function rideAnimal(player: any, payload: any): any
	local a, why = forWalk(player, payload)
	if not a then
		return Net.fail(why)
	end
	if payload.on ~= true then
		a.ride = nil
		if RideService.isOn(player, a.model) then
			RideService.getOff(player, true)
		end
		return { ok = true, noStateChange = true }
	end
	if a.ride then
		return { ok = true, noStateChange = true }
	end
	if TravelService.worldOf(player) ~= Worlds.HOME then
		return Net.fail("You can only ride your animals around Farmerville.")
	elseif a.up then
		return Net.fail(a.rec.name .. " is up on the loft. Take it down on the leash first.")
	end
	local refusal = RideService.refusal(player, a.model)
	if refusal then
		return Net.fail(refusal)
	end
	local ride = {}
	takeOut(a)
	a.ride = ride
	local giveUp = os.clock() + FarmAnimalService.GET_ON_SECONDS
	while a.ride == ride and not RideService.isOn(player, a.model) do
		if os.clock() >= giveUp then
			a.ride = nil
			break
		end
		task.wait()
	end
	if a.ride ~= ride then
		return Net.fail(RideService.refusal(player, a.model) or "You couldn't get on. Try again.")
	end
	return { ok = true, noStateChange = true }
end

-- Takes what the animal has grown, and it starts growing the next one.
local function collect(player: any, payload: any): any
	local uid = Net.check.string(payload.uid)
	local farm = farms[player]
	local a = uid and farm and farm[uid]
	if not a then
		return Net.fail("That animal isn't on your farm.")
	end
	local rec = a.rec
	if rec.placed.loose then
		return Net.fail(rec.name .. " is on the loose. You'll have to catch it first.")
	end
	if not a.info.product then
		return Net.fail(rec.name .. " has nothing to give.")
	end
	if rec.grow < a.info.growSeconds then
		return Net.fail(rec.name .. " isn't ready yet.")
	end
	local class = AnimalInfo.sizeClass(rec.size)
	local key = Goods.roll(AnimalInfo.speciesOf(rec.variant), if class then class.id else nil, rng:NextNumber(), rec.finish, rng:NextNumber())
	if not key or not GoodsService.add(player, key, 1) then
		return Net.fail(rec.name .. " has nothing to give.")
	end
	rec.grow = 0
	a.model:SetAttribute("Grow", 0)
	-- With a class or a finish, the client shows its prize wheel, which stops on `key`.
	return { ok = true, key = key, class = if class then class.id else nil, finish = rec.finish }
end

-- For the admin panel: every animal on this farm can be collected from now.
function FarmAnimalService.readyAll(player: any): number
	local count = 0
	for _, a in farms[player] or {} do
		if a.alive and a.info.product then
			a.rec.grow = a.info.growSeconds
			a.model:SetAttribute("Grow", a.rec.grow)
			count += 1
		end
	end
	return count
end

-- ChaseService asks this first on every catch.
local function caught(player: any, model: Model): boolean
	local uid = model:GetAttribute("AnimalUid")
	if type(uid) ~= "string" then
		return false -- a wild one
	end
	local farm = farms[player]
	local a = farm and farm[uid]
	if a and a.model == model then
		farm[uid] = nil
		a.alive = false
		a.rec.placed = nil
		model:SetAttribute("AnimalUid", nil) -- ChaseService fades the model out
		PlayerData.markDirty(player)
		Net.pushState(player)
		Net.notify(player, "You got " .. a.rec.name .. " back! It's in your inventory.", "success")
	end
	return true
end

-------------------------------------------------------------------------------
-- Hunger, thirst and growing
-------------------------------------------------------------------------------
-- How much of its usual food and water an animal gets through: 1, or less with
-- a better pasture.
local function appetiteOf(player: any): number
	local data = PlayerData.get(player)
	local tier = if data then data.upgrades.pasture else 1
	return 1 - Upgrades.BY_ID.pasture.tiers[tier].value / 100
end

-- Once a second for every animal at home on its farm.
function FarmAnimalService.advance(rec: any, info: any, seconds: number, appetite: number?)
	local perHour = (appetite or 1) / 3600
	local eating = AnimalInfo.eatingSeconds(info, rec.grow, AnimalInfo.growthPace(rec.water, rec.food), seconds)
	rec.water = math.max(0, rec.water - info.waterPerHour * seconds * perHour)
	rec.food = math.max(0, rec.food - info.foodPerHour * eating * perHour)
	rec.grow = math.min(info.growSeconds, rec.grow + seconds * AnimalInfo.growthPace(rec.water, rec.food))
end

-- Lets the time since the farm was last saved pass for these animals, before they start
-- to move. They use the same troughs as always: in their pen, on their floor and side.
local function catchUp(player: any, plot: any, home: { Animal })
	local data = PlayerData.get(player)
	local since = data.awaySince
	data.awaySince = nil
	local seconds = if since then os.time() - since else 0
	if seconds <= 0 or #home == 0 then
		return
	end
	local appetite = appetiteOf(player)
	local residents: { OfflineFarm.Resident } = {}
	for _, a in home do
		local p = positionOf(a)
		local pen = PlotService.penAt(player, p.X, p.Y)
		local water: { OfflineFarm.Take }, food: { OfflineFarm.Take } = {}, {}
		for _, trough in if pen then troughsFor(a, p, pen, WATER) else {} do
			local rec = plot.records[trough.uid]
			table.insert(water, function(amount: number): number
				local taken = math.min(amount, rec.water or 0)
				rec.water = (rec.water or 0) - taken
				return taken
			end)
		end
		for _, trough in if pen then troughsFor(a, p, pen, FOOD) else {} do
			local rec = plot.records[trough.uid]
			table.insert(food, function(amount: number): number
				local eaten = if rec.feed then Feed.take(rec.feed, a.feedTier, amount) else 0
				if rec.feed and not next(rec.feed) then
					rec.feed = nil
				end
				return eaten
			end)
		end
		table.insert(residents, { rec = a.rec, info = a.info, appetite = appetite, water = water, food = food })
	end
	OfflineFarm.run(residents, seconds)
	for _, a in home do
		syncStats(a)
	end
	WaterService.refresh(player)
	FeedService.refresh(player)
	PlayerData.markDirty(player)
end

-- Says that an animal has just run out of water or food, but not for each one of a
-- thirsty barn.
local toldAt: { [Need]: { [any]: number } } = {
	[WATER] = setmetatable({}, { __mode = "k" }) :: any,
	[FOOD] = setmetatable({}, { __mode = "k" }) :: any,
}
local function tellOut(player: any, a: Animal, need: Need)
	local told = toldAt[need]
	if a.info.product and os.clock() - (told[player] or -math.huge) >= FarmAnimalService.DRY_NOTICE_EVERY then
		told[player] = os.clock()
		local fix = if need == WATER
			then "Fill a trough in its pen!"
			else "Pour " .. Feed.BAGS[a.feedTier].rarity .. " feed" .. (if a.feedTier < #Feed.BAGS then " or better" else "") .. " into a food trough in its pen!"
		Net.notify(player, a.rec.name .. " is out of " .. need.word .. ", so its items grow at half speed. " .. fix, "info")
	end
end

-- `dt` more seconds of being loose. After STRAY_SECONDS it is gone for good, but never out
-- of a chase.
local function strayOn(player: any, a: Animal, dt: number)
	if a.model:GetAttribute("ChasedBy") then
		return
	end
	local rec = a.rec
	local before = rec.placed.strayed or 0
	local now = before + dt
	rec.placed.strayed = now
	showLeft(a)
	local warnAt = FarmAnimalService.STRAY_SECONDS - FarmAnimalService.STRAY_WARNING
	if now >= FarmAnimalService.STRAY_SECONDS then
		takeIn(a)
		AnimalService.remove(player, rec.uid)
		Net.pushState(player)
		Net.notify(player, rec.name .. " was on the loose for too long, and is gone for good.", "error")
	elseif before < warnAt and now >= warnAt then
		Net.notify(player, rec.name .. " is still on the loose! Catch it within a minute, or it's gone for good.", "error")
	end
end

-- After joining: the ones that are still loose from last time.
local function tellLoose(player: any)
	local names: { string } = {}
	local least = math.huge
	for _, a in farms[player] or {} do
		local placed = a.rec.placed
		if placed and placed.loose then
			table.insert(names, a.rec.name)
			least = math.min(least, FarmAnimalService.STRAY_SECONDS - (placed.strayed or 0))
		end
	end
	if #names > 0 then
		local minutes = math.max(1, math.floor(least / 60))
		local within = if minutes == 1 then "a minute" else minutes .. " minutes"
		if #names == 1 then
			Net.notify(player, string.format("%s is on the loose near your farm! Catch it within %s, or it's gone for good.", names[1], within), "error")
		else
			Net.notify(player, string.format("%d of your animals are on the loose near your farm! Catch them, or they're gone for good, the first in %s.", #names, within), "error")
		end
	end
end

local function clockLoop()
	local last, sinceSync = os.clock(), 0
	while true do
		task.wait(1)
		local now = os.clock()
		local dt = now - last
		last = now
		sinceSync += dt
		local sync = sinceSync >= FarmAnimalService.SYNC_SECONDS
		if sync then
			sinceSync = 0
		end
		for player, farm in farms do
			local appetite = appetiteOf(player)
			local troughs = {}
			for _, a in table.clone(farm) do
				if a.rec.placed and a.rec.placed.loose then
					strayOn(player, a, dt)
					if farm[a.rec.uid] ~= a then
						continue -- gone
					end
				end
				if a.alive then
					local growing = a.rec.grow < a.info.growSeconds
					local had = { [WATER] = a.rec.water > 0, [FOOD] = a.rec.food > 0 }
					FarmAnimalService.advance(a.rec, a.info, dt, appetite)
					for need, before in had do
						if before and a.rec[need.stat] <= 0 then
							a.model:SetAttribute(need.attribute, 0)
							tellOut(player, a, need)
						end
					end
					if growing and a.rec.grow >= a.info.growSeconds then
						a.model:SetAttribute("Grow", a.rec.grow) -- ready: say so at once
					end
				end
				seeNear(a, troughs)
				if sync then
					a.model:SetAttribute("Appetite", appetite)
					syncStats(a)
					if a.alive then
						savePosition(a)
					end
					PlayerData.markDirty(player)
				end
			end
		end
	end
end

-------------------------------------------------------------------------------
-- Lifecycle
-------------------------------------------------------------------------------
-- The barn grows: every animal goes to where its pen or its place in the barn went (see
-- PlotService.barnGrowers and BarnGrowth). One out on the leash only gets its new place.
local function barnGrows(player: any): () -> ()
	for _, a in farms[player] or {} do
		if a.alive then
			savePosition(a)
		end
	end
	return function()
		local plot, farm = plotOf(player), farms[player]
		if not plot or not farm then
			return
		end
		barns[player] = barnOf(plot)
		pensBefore[player] = PlotService.pensOf(player) :: any
		for _, a in farm do
			local placed = a.rec.placed
			if a.alive and not a.away and placed and not placed.loose then
				Animals.halt(a.model)
				local upright = plot.info.cframe * CFrame.Angles(0, placed.yaw, 0)
				a.model:PivotTo(upright - upright.Position + groundPoint(plot, Vector2.new(placed.x, placed.z), a.up))
				a.heading = -placed.yaw - math.pi / 2
				a.interrupted = true
			end
		end
	end
end

-- The barn was moved: the animals in it keep their place in it.
local function barnMoved(player: any)
	local plot, farm, old = plotOf(player), farms[player], barns[player]
	local new = if plot then barnOf(plot) else nil
	if not plot or not farm or not new then
		return
	end
	barns[player] = new
	if not old or (old.tier == new.tier and old.at.x == new.at.x and old.at.z == new.at.z and old.at.yaw == new.at.yaw) then
		return
	end
	for _, a in farm do
		local p, yaw, up = homeOf(a)
		if a.alive and BarnPen.contains(old.at, old.tier, p.X, p.Y) then
			local q = BarnPen.fromBuilding(new.at, new.tier, BarnPen.toBuilding(old.at, old.tier, p.X, p.Y))
			local turned = yaw + new.at.yaw - old.at.yaw
			if up and not BarnPen.upperContains(new.at, new.tier, q.X, q.Y) then
				local r = BarnPen.upperRect(new.at, new.tier)
				q = Vector2.new(r.x, r.z)
			end
			if a.away then
				-- Only its place moves: it is out on the leash.
				a.rec.placed.x, a.rec.placed.z, a.rec.placed.yaw = q.X, q.Y, turned
				continue
			end
			Animals.halt(a.model)
			local upright = plot.info.cframe * CFrame.Angles(0, turned, 0)
			a.model:PivotTo(upright - upright.Position + groundPoint(plot, q, a.up))
			a.heading = -turned - math.pi / 2
			savePosition(a)
		end
	end
end

-- A whole pen was moved ("Move all"): the animals that live in it keep their place in it.
-- One out on the leash finds its place there when it comes back.
local function penMoved(player: any, group: PenGroup.Group, motion: PenGroup.Motion)
	for _, a in farms[player] or {} do
		local p, yaw, up = homeOf(a)
		if not a.alive or up or not PenGroup.holds(group, p.X, p.Y) then
			continue
		end
		local x, z = PenGroup.moved(motion, p.X, p.Y)
		local turned = yaw + motion.turn
		a.rec.placed.x, a.rec.placed.z, a.rec.placed.yaw = x, z, turned
		a.interrupted = true
		if not a.away then
			Animals.halt(a.model)
			local upright = a.plot.info.cframe * CFrame.Angles(0, turned, 0)
			a.model:PivotTo(upright - upright.Position + groundPoint(a.plot, Vector2.new(x, z), false))
			a.heading = -turned - math.pi / 2
		end
	end
end

-- Fences are about to be stored: the animals that they may have to hold. One that is out on
-- the leash counts where it lives.
local function residents(player: any): { FarmPens.Resident }
	local all = {}
	for _, a in farms[player] or {} do
		if a.alive and not a.rec.placed.loose then
			local p, _, up = homeOf(a)
			if not up then
				table.insert(all, { x = p.X, z = p.Y, tier = a.tier, rec = a.rec })
			end
		end
	end
	return all
end

-- A place on the barn's ground floor for an animal, as near as can be. Nil when it
-- doesn't fit in, or there is no space left.
type Newcomer = { player: any, plot: any, rec: any, side: number, spine: number }
local function spotInBarn(a: Newcomer, here: Barn, p: Vector2, yaw: number): (Vector2?, number)
	local room = BarnPen.edges(here.at, here.tier)
	local middle = BarnPen.centre(here.at, here.tier)
	for try = 0, 60 do
		local q = p + (middle - p) * (try / 60) + Vector2.new(rng:NextNumber(-1, 1), rng:NextNumber(-1, 1)) * try / 3
		local turned = if try == 0 then yaw else rng:NextNumber(-math.pi, math.pi)
		if BarnPen.contains(here.at, here.tier, q.X, q.Y) and PenWalk.bodyDistance(room, q, -turned - math.pi / 2, a.spine) >= a.side - AnimalNav.PADDING then
			local refusal = refusalAt(a.player, a.plot, a.rec, q, turned, false, PlotService.penAt(a.player, q.X, q.Y))
			if not refusal then
				return q, turned
			end
		end
	end
	return nil, yaw
end

-- For LeadService: an animal that was on the lasso when its owner left World 1 goes to
-- the barn's ground floor, which holds every kind. False when it doesn't fit there: it
-- stays in the bag.
local ROOMY_TRIES = 6
local function bringIn(player: any, rec: any): boolean
	local plot, farm = plotOf(player), farms[player]
	local here = if plot then barnOf(plot) else nil
	local body = bodyOf(rec)
	if not plot or not farm or not here or not body or rec.placed then
		return false
	end
	local newcomer = { player = player, plot = plot, rec = rec, side = body.side, spine = body.spine }
	local middle = BarnPen.centre(here.at, here.tier)
	local spot: Vector2?, facing, room = nil, 0, -math.huge
	for _ = 1, ROOMY_TRIES do
		local from = middle + Vector2.new(rng:NextNumber(-14, 14), rng:NextNumber(-14, 14))
		local q, turned = spotInBarn(newcomer, here, from, rng:NextNumber(-math.pi, math.pi))
		if not q then
			break
		end
		-- The one furthest from the others in there.
		local nearest = math.huge
		for _, a in farm do
			local p, _, up = homeOf(a)
			if a.alive and not up then
				nearest = math.min(nearest, (p - q).Magnitude - a.side - a.spine)
			end
		end
		if nearest > room then
			spot, facing, room = q, turned, nearest
		end
	end
	if not spot then
		return false
	end
	rec.placed = { x = spot.X, z = spot.Y, yaw = facing }
	local a = putOut(player, plot, rec)
	if not a then
		rec.placed = nil
		return false
	end
	setPenned(a, true)
	task.spawn(live, a)
	PlayerData.markDirty(player)
	FarmAnimalService.checkTroughs(player)
	return true
end

-- After a change on the farm: a pen that was joined to the barn may be open now, or its
-- gate shut. Animals that stand out there without a fence, or in the gate, go into the
-- barn. Those that there is no space for stay where they are, like in any pen that is opened.
local function backToBarn(player: any)
	local plot, farm, old = plotOf(player), farms[player], pensBefore[player]
	local new = PlotService.pensOf(player)
	pensBefore[player] = new :: any
	local here = if plot then barnOf(plot) else nil
	if not plot or not farm or not old or not here or old.yard == 0 then
		return
	end
	local brought = 0
	for _, a in farm do
		local p, yaw, up = homeOf(a)
		if not a.alive or up then
			continue
		end
		local inside = BarnPen.covers(here.at, here.tier, p.X, p.Y)
		local lost = false
		if inside then
			local walls = BarnPen.shell(here.at, here.tier, (new :: FarmPens.Farm).open)
			lost = not BarnPen.contains(here.at, here.tier, p.X, p.Y) or PenWalk.bodyDistance(walls, p, -yaw - math.pi / 2, a.spine) < 0.05
		else
			local before, after = FarmPens.at(old, p.X, p.Y), PlotService.penAt(player, p.X, p.Y)
			lost = before ~= nil
				and before.yard > 0
				and (after == nil or (FarmPens.strengthAt(old, p.X, p.Y) >= a.tier and strengthAt(player, p) < a.tier))
		end
		if not lost then
			continue
		end
		local q, turned = spotInBarn(a, here, p, yaw)
		if not q then
			continue
		end
		brought += if inside then 0 else 1
		a.rec.placed.x, a.rec.placed.z, a.rec.placed.yaw = q.X, q.Y, turned
		if not a.away then
			Animals.halt(a.model)
			local upright = plot.info.cframe * CFrame.Angles(0, turned, 0)
			a.model:PivotTo(upright - upright.Position + groundPoint(plot, q, false))
			a.heading = -turned - math.pi / 2
		end
	end
	if brought > 0 then
		Net.notify(player, "The pen at your barn doesn't hold them now, so " .. (if brought == 1 then "the animal in it" else brought .. " animals") .. " went back into the barn.", "info")
	end
end

-- Tells the owner which animals will walk out. With `old`, the pens before a change to
-- the fences, only about those that were fine until then. Not about those that go into
-- the barn instead.
function warnWeak(player: any, old: FarmPens.Farm?)
	local names: { string } = {}
	local species = ""
	for _, a in farms[player] or {} do
		local p, _, up = homeOf(a)
		if a.alive and not up and strengthAt(player, p) < a.tier and PlotService.penAt(player, p.X, p.Y) and not headsInside(a, p) then
			local before = if old then FarmPens.strengthAt(old, p.X, p.Y) else 0
			if before >= a.tier or before == 0 then
				table.insert(names, a.rec.name)
				species = AnimalInfo.speciesOf(a.rec.variant)
			end
		end
	end
	if #names == 1 then
		Net.notify(player, string.format("%s's fence is too weak, and it will walk out soon! Put it away, or build a %s.", names[1], Catalog.fenceNeed(species)), "error")
	elseif #names > 1 then
		Net.notify(player, #names .. " animals are behind fences that are too weak, and will walk out soon! Put them away or build stronger fences. Click one to see which it needs.", "error")
	end
end

function FarmAnimalService.load(player: any)
	local plot = plotOf(player)
	local data = PlayerData.get(player)
	if not plot or not data or farms[player] then
		return
	end
	farms[player] = {}
	barns[player] = barnOf(plot)
	pensBefore[player] = PlotService.pensOf(player) :: any
	local home: { Animal } = {}
	for _, rec in data.animals do
		if rec.placed then
			local loose = rec.placed.loose
			if loose then
				-- Still out there: it waits in the meadow in front of the farm.
				rec.placed.x = rng:NextNumber(-40, 40)
				rec.placed.z = -WorldLayout.PLOT_MAX_SIZE / 2 - 14
			end
			local a = putOut(player, plot, rec)
			if not a then
				warn("[FarmAnimalService] no model for", rec.variant)
			elseif loose then
				a.alive = false
				a.model:SetAttribute("Loose", true)
				a.model:SetAttribute("Penned", false)
				showLeft(a)
				local at = a.model:GetPivot()
				local spot = AnimalHerd.freeSpot(a.model, Vector2.new(at.X, at.Z), 20, rng)
				if spot then
					at = at.Rotation + Vector3.new(spot.X, AnimalNav.ground(spot.X, spot.Y, at.Y), spot.Y)
					a.model:PivotTo(at)
				end
				ChaseService.setLoose(a.model, at.Position, 14)
			else
				table.insert(home, a)
			end
		end
	end
	catchUp(player, plot, home)
	joined[player] = true
	for _, a in home do
		task.spawn(live, a)
	end
	FarmAnimalService.checkTroughs(player)
	-- Twice: once they can see their farm, and again before the first one goes.
	local farm = farms[player]
	task.delay(8, function()
		if farms[player] == farm then
			tellLoose(player)
		end
	end)
	for _, after in { 8, 75 } do
		task.delay(after, function()
			if farms[player] == farm then
				warnWeak(player)
			end
		end)
	end
end

function FarmAnimalService.release(player: any)
	local farm = farms[player]
	if farm then
		for _, a in table.clone(farm) do
			savePosition(a)
			takeIn(a)
		end
	end
	farms[player] = nil
	layouts[player] = nil
	barns[player] = nil
	grounds[player] = nil
	pensBefore[player] = nil :: any
end

function FarmAnimalService.start()
	local f = Workspace:FindFirstChild("FarmAnimals")
	if not f then
		f = Instance.new("Folder")
		;(f :: Instance).Name = "FarmAnimals"
		;(f :: Instance).Parent = Workspace
	end
	folder = f :: Folder

	table.insert(PlotService.penMovers, penMoved)
	table.insert(PlotService.penResidents, residents)
	table.insert(PlotService.barnGrowers, barnGrows)
	PlotService.LayoutChanged.Event:Connect(function(player)
		layouts[player] = nil
		local old = pensBefore[player]
		barnMoved(player)
		backToBarn(player)
		warnWeak(player, old)
		FarmAnimalService.checkTroughs(player)
		for _, a in farms[player] or {} do
			a.interrupted = true
			a.noIn, a.inAt = 0, 0
			a.next = { water = 0, food = 0 }
			a.places = {}
			a.been = {}
			a.noWay = 0
			a.paved = 0
		end
	end)
	PlayerData.onClosing(function()
		for _, farm in farms do
			for _, a in farm do
				savePosition(a)
			end
		end
	end)
	table.insert(ChaseService.catchHandlers, caught)
	LeadService.setHome(bringIn)
	-- One out on the leash goes home when its owner teleports or respawns (not when they ride it
	-- to My Farm or the Market: RideService.travel), also from under
	-- them: they are about to be put somewhere else.
	local function endWalk(player: any)
		RideService.getOff(player, false)
		RideService.hopOff(player, false)
		for _, a in farms[player] or {} do
			if a.leash then
				setLeash(a, false)
			end
		end
	end
	TravelService.onTeleport(endWalk)
	local function watch(player: Player)
		player.CharacterRemoving:Connect(function()
			endWalk(player)
		end)
	end
	for _, player in Players:GetPlayers() do
		watch(player)
	end
	Players.PlayerAdded:Connect(watch)
	table.insert(FeedService.fillHandlers, function(player, uid)
		filled(player, uid, FOOD)
	end)
	table.insert(WaterService.fillHandlers, function(player, uid)
		filled(player, uid, WATER)
	end)
	Net.register("PlaceAnimal", place)
	Net.register("StoreAnimal", store)
	Net.register("PickUpAnimals", pickUpAnimals)
	Net.register("LeashAnimal", leash)
	Net.register("RideAnimal", rideAnimal)
	Net.register("CollectGood", collect)
	Net.register("GetEnclosure", getEnclosure)
	Net.register("GetBarn", getBarn)
	task.spawn(clockLoop)
end

return FarmAnimalService
