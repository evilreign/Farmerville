--!strict
-- The shape of the Farmerville starting world. Every builder reads its numbers
-- from here so the market, plots, paths and nature never overlap.
--
-- Coordinates: the farmers market centre is (0, 0, 0). Plot land and paths sit
-- at Y = 0 (the meadow may roll gently elsewhere). +X is east, +Z is south.
--
-- Layout: a small farmers market in the middle, ringed by a market lane.
-- Seven farm plots sit in one loose ring around the market, each turned to face
-- it, with at least ~80 studs of countryside between neighbouring claims. The land
-- between the farms stays low and open, so that every farm can see the others:
-- trees and tall houses stand behind them (inFarmView, GAP_SPOTS). Winding dirt paths
-- (PathNetwork.luau, made by tools/farm_paths.py) lead from each plot's front gate to the
-- market. There is no water anywhere on the map: open meadow fills the
-- countryside between the market and the farms.

local PathNetwork = require(script.Parent.PathNetwork)
local TrainingLayout = require(script.Parent.TrainingLayout)

local WorldLayout = {}

WorldLayout.GROUND_Y = 0

-- Plots
WorldLayout.PLOT_MAX_SIZE = 256
local HALF = WorldLayout.PLOT_MAX_SIZE / 2

-- Market (replaces the old pavilion): a cosy brick square inside a paved
-- market lane. Its floor is painted by Terrain.luau, flush at Y = 0.
WorldLayout.MARKET_CENTER = Vector3.new(0, 0, 0)
WorldLayout.MARKET_RADIUS = 64 -- centre line of the market lane ring
WorldLayout.MARKET_LANE_WIDTH = 12
WorldLayout.MARKET_INNER_RADIUS = WorldLayout.MARKET_RADIUS - WorldLayout.MARKET_LANE_WIDTH / 2 -- 58: the market itself lives inside this
WorldLayout.MARKET_OUTER_RADIUS = WorldLayout.MARKET_RADIUS + WorldLayout.MARKET_LANE_WIDTH / 2 -- 70: outside edge of the lane
-- Back-compat names used by older code.
WorldLayout.PAVILION_CENTER = WorldLayout.MARKET_CENTER
WorldLayout.PAVILION_RADIUS = WorldLayout.MARKET_INNER_RADIUS

-- Paths
WorldLayout.PATH_WIDTH = 14 -- winding sandy dirt paths

-- World size: the village reaches about 620 studs from the centre. Beyond it
-- there is only a gentle ring of hills framing the view.
WorldLayout.VILLAGE_RADIUS = 680
WorldLayout.WORLD_HALF = 920
WorldLayout.BOUNDARY_RADIUS = 760 -- invisible wall ring keeps players in the village

-- Spawn: just outside the market lane, south of the market, facing it.
WorldLayout.SPAWN_CFRAME = CFrame.lookAt(Vector3.new(0, 1, WorldLayout.MARKET_OUTER_RADIUS + 13), Vector3.new(0, 1, 0))

-- World portal: on the grass just outside the market lane, to the right of the
-- spawn, midway between two farm paths, facing the market. On the ground, LookVector = front.
do
	local a = math.rad(54)
	local spot = Vector3.new(math.sin(a) * 98, WorldLayout.GROUND_Y, math.cos(a) * 98)
	local frame = CFrame.lookAt(spot, Vector3.new(0, WorldLayout.GROUND_Y, 0))
	WorldLayout.PORTAL_SPOT = spot
	WorldLayout.PORTAL_CFRAME = frame * CFrame.new(-7, 0, 0)
	WorldLayout.PORTAL_ARRIVAL_CFRAME = WorldLayout.PORTAL_CFRAME * CFrame.new(0, 0, -15)
end
WorldLayout.PORTAL_RADIUS = 20 -- circle round PORTAL_SPOT kept clear for it

-- The signs that point at it (server/World/PortalSign.luau): one by the spawn
-- and one across the market. The owner found three too many. One that is taken off this list is taken down.
-- tests/village_props checks that they point at it and are clear of the paths and the course.
WorldLayout.PORTAL_SIGNS = {
	{ name = "Spawn", x = -7.7, z = 73.6 },
	{ name = "Opposite", x = -2, z = -73 },
}
-- The one that points at the chicken run's start: on the grass between the lane and the path west of the
-- trading post, clear of the street lamps (one stands at -30.4, 66.3).
WorldLayout.CHICKEN_RUN_SIGNS = {
	{ name = "Lane", x = -56, z = 56 },
}
-- The one that points at the bucking bulls' arch: across from it, on the grass between the lane and the
-- world portal, beside the view of the portal from the spawn and clear of the street lamp at 45.3, 56.4.
WorldLayout.BULL_SIGNS = {
	{ name = "Lane", x = 55, z = 57 },
}

-- Trading post (docs/ORDERS.md): on the grass outside the lane to the left of
-- the spawn, turned a little towards it. On the ground, LookVector = front.
do
	local a = math.rad(342)
	local spot = Vector3.new(math.sin(a) * 92, WorldLayout.GROUND_Y, math.cos(a) * 92)
	WorldLayout.TRADING_POST_CFRAME = CFrame.lookAt(spot, Vector3.new(0, WorldLayout.GROUND_Y, 0)) * CFrame.Angles(0, math.rad(-20), 0)
end
WorldLayout.TRADING_POST_RADIUS = 14

-- The global leaderboards (server/World/Leaderboards.luau): three in a shallow arc on the grass behind
-- the spawn, so that they face everybody who comes from the market. On the ground, LookVector = front.
WorldLayout.LEADERBOARDS_CFRAME = CFrame.lookAt(Vector3.new(4, WorldLayout.GROUND_Y, 104), Vector3.new(4, WorldLayout.GROUND_Y, 0))
WorldLayout.LEADERBOARDS_HALF = Vector2.new(18, 13) -- to each side, and in front, kept free of plants
local BOARD_GAP, BOARD_TURN = 10.6, math.rad(12) -- from middle to middle, and how far the outer two turn in

-- 1 is on the left for who stands in front of them, which is +X here.
function WorldLayout.leaderboard(i: number): CFrame
	local side = 2 - i
	return WorldLayout.LEADERBOARDS_CFRAME * CFrame.new(side * BOARD_GAP, 0, -math.abs(side) * 1.5) * CFrame.Angles(0, side * BOARD_TURN, 0)
end

-- Circles outside the lane that count as part of the market, so trees, houses
-- and village props keep off them.
export type Annex = { x: number, z: number, radius: number }
WorldLayout.MARKET_ANNEXES = {
	{ x = WorldLayout.PORTAL_SPOT.X, z = WorldLayout.PORTAL_SPOT.Z, radius = WorldLayout.PORTAL_RADIUS },
	{ x = WorldLayout.TRADING_POST_CFRAME.Position.X, z = WorldLayout.TRADING_POST_CFRAME.Position.Z, radius = WorldLayout.TRADING_POST_RADIUS },
	{ x = WorldLayout.LEADERBOARDS_CFRAME.Position.X - 8, z = WorldLayout.LEADERBOARDS_CFRAME.Position.Z - 3, radius = 12 },
	{ x = WorldLayout.LEADERBOARDS_CFRAME.Position.X + 8, z = WorldLayout.LEADERBOARDS_CFRAME.Position.Z - 3, radius = 12 },
	-- The training grounds (TrainingLayout.luau).
	{ x = TrainingLayout.YARD_CFRAME.Position.X, z = TrainingLayout.YARD_CFRAME.Position.Z, radius = TrainingLayout.YARD_RADIUS },
} :: { Annex }
-- The chutes and stands outside the fence round the bulls.
for _, c in TrainingLayout.RING_CIRCLES do
	local p = TrainingLayout.YARD_CFRAME:PointToWorldSpace(Vector3.new(c[1], 0, c[2]))
	table.insert(WorldLayout.MARKET_ANNEXES, { x = p.X, z = p.Z, radius = c[3] })
end
-- The rooster track is a long oval, so it gets circles that hug it (three
-- along the long axis, two over the strip on the market side) instead of one
-- big disc; trees and flowers then scatter right up to it like elsewhere.
for _, c in TrainingLayout.TRACK_CIRCLES do
	local p = TrainingLayout.TRACK_CFRAME:PointToWorldSpace(Vector3.new(c[1], 0, c[2]))
	table.insert(WorldLayout.MARKET_ANNEXES, { x = p.X, z = p.Z, radius = c[3] })
end

export type PlotInfo = {
	id: number,
	center: Vector3, -- centre of the plot's max claim, on the ground
	cframe: CFrame, -- at center; LookVector points out of the plot's front gate (towards the market)
	yaw: number,
	front: Vector3, -- point on the claim edge in the middle of the front side
}

-- Hand-picked organic positions (tests/farm_views: min gap between claims ~80 studs,
-- farthest claim corner ~650 from the centre). After a change run tools/farm_paths.py. turn = degrees of jitter away from facing the market.
local PLOT_SPOTS = {
	{ x = -379, z = -329, turn = 3 },
	{ x = -494, z = 74, turn = -2 },
	{ x = -236, z = 444, turn = 4 },
	{ x = 213, z = 446, turn = -4 },
	{ x = 489, z = 113, turn = 3 },
	{ x = 387, z = -308, turn = -2 },
	{ x = 9, z = -505, turn = 2 },
}

local plots: { PlotInfo } = {}
for id, spot in PLOT_SPOTS do
	local center = Vector3.new(spot.x, WorldLayout.GROUND_Y, spot.z)
	-- CFrame.Angles(0, yaw, 0) looks along (-sin yaw, 0, -cos yaw); this yaw faces the market.
	local yaw = math.atan2(spot.x, spot.z) + math.rad(spot.turn)
	local cf = CFrame.new(center) * CFrame.Angles(0, yaw, 0)
	table.insert(plots, {
		id = id,
		center = center,
		cframe = cf,
		yaw = yaw,
		front = (cf * CFrame.new(0, 0, -HALF)).Position,
	})
end
WorldLayout.PLOTS = plots
WorldLayout.PLOT_COUNT = #plots

---------------------------------------------------------------------------
-- What the farms see of each other. Between the market and the backs of the farms
-- nothing tall is placed: no trees, only low bushes and low village things.
---------------------------------------------------------------------------
WorldLayout.VIEW_FROM = 106 -- studs from the middle: nearer than this things are in front of the market anyway
WorldLayout.VIEW_TO = 585 -- further out than this they are behind every line from farm to farm
WorldLayout.VIEW_LOW = 4.5 -- studs: the tallest a bush in there may be

function WorldLayout.inFarmView(x: number, z: number): boolean
	local r = math.sqrt(x * x + z * z)
	return r > WorldLayout.VIEW_FROM and r < WorldLayout.VIEW_TO
end

-- Where the tall houses stand: behind the open land between each two neighbouring farms,
-- one spot a gap, in order round the market. Trees keep off them.
export type GapSpot = { x: number, z: number, radius: number }
WorldLayout.GAP_SPOTS = {} :: { GapSpot }
do
	local round = table.clone(plots)
	table.sort(round, function(a, b)
		return math.atan2(a.center.X, a.center.Z) < math.atan2(b.center.X, b.center.Z)
	end)
	for i, plot in round do
		local way = (plot.center.Unit + round[i % #round + 1].center.Unit).Unit
		table.insert(WorldLayout.GAP_SPOTS, { x = way.X * 612, z = way.Z * 612, radius = 32 })
	end
end

-- True if something of radius r at (x, z) would stand on one of those spots.
function WorldLayout.onGapSpot(x: number, z: number, r: number): boolean
	for _, spot in WorldLayout.GAP_SPOTS do
		local dx, dz, reach = x - spot.x, z - spot.z, r + spot.radius
		if dx * dx + dz * dz < reach * reach then
			return true
		end
	end
	return false
end

-- Where the camera is when a player has just spawned: behind them.
WorldLayout.SPAWN_CAMERA = (WorldLayout.SPAWN_CFRAME * CFrame.new(0, 0, 12)).Position

-- True if it would stand between the spawn and the arrow to the chicken run or the one to the bulls.
function WorldLayout.hidesArrow(x: number, z: number, r: number): boolean
	local function between(from: Vector3, signs: { { name: string, x: number, z: number } }, r: number): boolean
		for _, sign in signs do
			local dx, dz = sign.x - from.X, sign.z - from.Z
			local t = math.clamp(((x - from.X) * dx + (z - from.Z) * dz) / (dx * dx + dz * dz), 0, 1)
			local mx, mz = x - from.X - dx * t, z - from.Z - dz * t
			if mx * mx + mz * mz < r * r then
				return true
			end
		end
		return false
	end
	return between(WorldLayout.SPAWN_CFRAME.Position, WorldLayout.CHICKEN_RUN_SIGNS, r)
		or between(WorldLayout.SPAWN_CAMERA, WorldLayout.BULL_SIGNS, r - 1.5) -- so that the lamp at 45.3, 56.4 stays where it is
end

---------------------------------------------------------------------------
-- Paths (Vector2 polylines in XZ). PATHS[i] = { plot = id, points = {...}, width }
-- Each starts ~26 studs outside a plot's front gate and ends on the centre
-- line of the market lane ring.
--
-- The generated polylines (PathNetwork.luau) end on the ring of radius
-- PATH_NETWORK_END_RADIUS (the lane of the older, larger market). Each is
-- continued here with a short smooth curve (a quadratic Bezier that leaves
-- along the path's own heading and arrives heading straight for the centre)
-- in to the lane at MARKET_RADIUS, so the paths are unchanged out in the
-- countryside and meet the smaller market neatly.
---------------------------------------------------------------------------
WorldLayout.PATH_NETWORK_END_RADIUS = 96
export type Path = { plot: number, points: { Vector2 }, width: number }

local function continueToLane(points: { Vector2 }): { Vector2 }
	local out = table.clone(points)
	local n = #out
	local e = out[n]
	if n < 2 or e.Magnitude <= WorldLayout.MARKET_RADIUS + 1 then
		return out
	end
	-- Heading of the last few studs of the path.
	local back = out[1]
	for i = n - 1, 1, -1 do
		if (e - out[i]).Magnitude >= 4 then
			back = out[i]
			break
		end
	end
	local heading = (e - back).Unit
	local gap = e.Magnitude - WorldLayout.MARKET_RADIUS
	local ctrl = e + heading * gap * 0.5
	local finish = ctrl.Unit * WorldLayout.MARKET_RADIUS
	local steps = math.max(4, math.ceil(gap / 3))
	for i = 1, steps do
		local t = i / steps
		local u = 1 - t
		table.insert(out, e * (u * u) + ctrl * (2 * u * t) + finish * (t * t))
	end
	return out
end

local paths: { Path } = {}
for _, p in PathNetwork.PATHS do
	table.insert(paths, { plot = p.plot, points = continueToLane(p.points), width = WorldLayout.PATH_WIDTH })
end
WorldLayout.PATHS = paths

-- The market lane ring as a closed polyline (for builders that want to treat it like a path).
do
	local ring = {}
	for i = 0, 48 do
		local a = i / 48 * math.pi * 2
		table.insert(ring, Vector2.new(math.sin(a) * WorldLayout.MARKET_RADIUS, math.cos(a) * WorldLayout.MARKET_RADIUS))
	end
	WorldLayout.MARKET_RING = ring
end

---------------------------------------------------------------------------
-- Fast distance queries (segment spatial hash).
---------------------------------------------------------------------------
type Seg = { ax: number, az: number, bx: number, bz: number, width: number }
local CELL = 64

local function buildIndex(polylines: { { points: { Vector2 }, width: number } })
	local grid: { [number]: { Seg } } = {}
	local function key(ix: number, iz: number): number
		return (ix + 1000) * 4096 + (iz + 1000)
	end
	for _, line in polylines do
		local pts = line.points
		for i = 1, #pts - 1 do
			local a, b = pts[i], pts[i + 1]
			local seg: Seg = { ax = a.X, az = a.Y, bx = b.X, bz = b.Y, width = line.width }
			local pad = 8
			local x0 = math.floor((math.min(a.X, b.X) - pad) / CELL)
			local x1 = math.floor((math.max(a.X, b.X) + pad) / CELL)
			local z0 = math.floor((math.min(a.Y, b.Y) - pad) / CELL)
			local z1 = math.floor((math.max(a.Y, b.Y) + pad) / CELL)
			for ix = x0, x1 do
				for iz = z0, z1 do
					local k = key(ix, iz)
					local bucket = grid[k]
					if not bucket then
						bucket = {}
						grid[k] = bucket
					end
					table.insert(bucket, seg)
				end
			end
		end
	end
	-- Distance from (x, z) to the nearest segment centre line and that segment's
	-- width; searches up to maxRange studs away (math.huge if none found).
	return function(x: number, z: number, maxRange: number?): (number, number)
		local range = maxRange or 256
		local best, bestWidth = math.huge, 0
		local cx, cz = math.floor(x / CELL), math.floor(z / CELL)
		local r = math.ceil(range / CELL)
		for ix = cx - r, cx + r do
			for iz = cz - r, cz + r do
				local bucket = grid[key(ix, iz)]
				if bucket then
					for _, s in bucket do
						local abx, abz = s.bx - s.ax, s.bz - s.az
						local len2 = abx * abx + abz * abz
						local t = if len2 > 0 then math.clamp(((x - s.ax) * abx + (z - s.az) * abz) / len2, 0, 1) else 0
						local dx, dz = x - (s.ax + abx * t), z - (s.az + abz * t)
						local d = math.sqrt(dx * dx + dz * dz)
						if d < best then
							best, bestWidth = d, s.width
						end
					end
				end
			end
		end
		return best, bestWidth
	end
end

local pathLines = {}
for _, p in paths do
	table.insert(pathLines, { points = p.points, width = p.width })
end
table.insert(pathLines, { points = WorldLayout.MARKET_RING, width = WorldLayout.MARKET_LANE_WIDTH })
-- The race track is dirt too, so the terrain paints it like a path.
table.insert(pathLines, { points = TrainingLayout.TRACK_POINTS, width = TrainingLayout.TRACK_WIDTH })
local pathQuery = buildIndex(pathLines)

-- Distance from (x, z) to the nearest path EDGE (negative = on the path). Huge if far away.
function WorldLayout.distanceToPath(x: number, z: number, maxRange: number?): number
	local d, w = pathQuery(x, z, maxRange)
	return d - w / 2
end

-- Signed distance to the nearest plot claim (negative = inside a claim), and that plot's id.
function WorldLayout.distanceToPlot(x: number, z: number): (number, number)
	local best, bestId = math.huge, 0
	for _, plot in plots do
		local lp = plot.cframe:PointToObjectSpace(Vector3.new(x, 0, z))
		local ax, az = math.abs(lp.X), math.abs(lp.Z)
		local d: number
		if ax < HALF and az < HALF then
			d = -math.min(HALF - ax, HALF - az)
		else
			local qx, qz = math.max(ax - HALF, 0), math.max(az - HALF, 0)
			d = math.sqrt(qx * qx + qz * qz)
		end
		if d < best then
			best, bestId = d, plot.id
		end
	end
	return best, bestId
end

-- Distance from the market's outer edge (outside of the market lane) or from the
-- nearest circle in MARKET_ANNEXES (portal, trading post, training grounds),
-- whichever is nearer. Negative = inside. Everything that keeps clear of the
-- market keeps clear of those too.
function WorldLayout.distanceToMarket(x: number, z: number): number
	local nearest = math.sqrt(x * x + z * z) - WorldLayout.MARKET_OUTER_RADIUS
	for _, annex in WorldLayout.MARKET_ANNEXES do
		local dx, dz = x - annex.x, z - annex.z
		nearest = math.min(nearest, math.sqrt(dx * dx + dz * dz) - annex.radius)
	end
	return nearest
end

---------------------------------------------------------------------------
-- Keep-out zones for decoration (trees, bushes, flowers, grass tufts, rocks,
-- props). Plots: the full 256 x 256 claim (all the land a farm can expand
-- into) plus PLOT_KEEP_OUT studs, and the front approach (a corridor from the
-- gate out along the plot's LookVector). Market: the whole market and its
-- lane plus MARKET_KEEP_OUT studs. Builders may still put their own village
-- furniture (gates, mailboxes, lamps) in the margins.
---------------------------------------------------------------------------
WorldLayout.PLOT_KEEP_OUT = 10
WorldLayout.PLOT_APPROACH_LENGTH = 44 -- studs in front of the claim edge
WorldLayout.PLOT_APPROACH_HALF_WIDTH = 15
WorldLayout.MARKET_KEEP_OUT = 12

-- True if (x, z) (with a footprint radius r) is on a plot claim, its margin,
-- or its front approach.
function WorldLayout.inPlotKeepOut(x: number, z: number, r: number?): boolean
	local rr = r or 0
	local d = WorldLayout.distanceToPlot(x, z)
	if d < WorldLayout.PLOT_KEEP_OUT + rr then
		return true
	end
	for _, plot in plots do
		local lp = plot.cframe:PointToObjectSpace(Vector3.new(x, 0, z))
		-- In front of the plot: local -Z beyond the claim edge.
		if lp.Z < -HALF + 1 and lp.Z > -HALF - WorldLayout.PLOT_APPROACH_LENGTH - rr and math.abs(lp.X) < WorldLayout.PLOT_APPROACH_HALF_WIDTH + rr then
			return true
		end
	end
	return false
end

-- True if (x, z) (radius r) is inside the market, its lane or the margin round it.
function WorldLayout.inMarketKeepOut(x: number, z: number, r: number?): boolean
	return WorldLayout.distanceToMarket(x, z) < WorldLayout.MARKET_KEEP_OUT + (r or 0)
end

-- True if decoration may not go at (x, z): plot or market keep-out.
function WorldLayout.inKeepOut(x: number, z: number, r: number?): boolean
	return WorldLayout.inMarketKeepOut(x, z, r) or WorldLayout.inPlotKeepOut(x, z, r)
end

-- True if (x, z) is inside a plot claim, the market or on a path, expanded by
-- margin. Scatter code uses this.
function WorldLayout.isReserved(x: number, z: number, margin: number?): boolean
	local m = margin or 0
	if WorldLayout.distanceToMarket(x, z) < m then
		return true
	end
	if WorldLayout.distanceToPath(x, z, m + 40) < m then
		return true
	end
	local dp = WorldLayout.distanceToPlot(x, z)
	return dp < m
end

return WorldLayout
