--!strict
-- The shape of World 1: a small hub and, through the Zone 1 barrier, a long
-- valley of nine zones, three of meadow, three of jungle and then three of
-- savannah, where the wild animals live. The valley narrows to a gate with a barrier in front of every zone. It is part of the same place as
-- the farm world, ORIGIN.X studs to the east of it, so going there is only a
-- teleport. Every builder and service reads its numbers from here.
--
-- Local coordinates: studs from ORIGIN, ground at Y = 0. The hub is a round
-- clearing at (0, 0). The first barrier stands on its north side (BARRIER_Z)
-- and the valley runs on to the north (-Z) from there.
--
--   World1Layout.toWorld(x, y, z)       -> world position of a local point
--   World1Layout.toLocal(position)      -> local position of a world point
--   World1Layout.contains(position)     -> true anywhere in World 1
--   World1Layout.zoneAt(position)       -> 0 hub, 1 to 9 a zone, nil outside World 1
--   World1Layout.floorDistance(x, z)    -> local: studs to the edge of the
--                                          walkable floor (negative = on it)
--   World1Layout.zoneDistance(x, z, zone) -> the same, for one zone only
--   World1Layout.ZONES                  -> name, near end (top) and far end (bottom)
--   World1Layout.TUNNELS                -> where the animals come out

local World1Layout = {}

World1Layout.ORIGIN = Vector3.new(5000, 0, 0)

-- The hub: a clearing 92 studs across (the market with its lane is 140), with
-- a paved round in the middle.
World1Layout.HUB_RADIUS = 46
World1Layout.HUB_PAVED_RADIUS = 19

-- The barrier between the hub and Zone 1. The others are the same size.
World1Layout.BARRIER_Z = -46
World1Layout.BARRIER_WIDTH = 44
World1Layout.BARRIER_HEIGHT = 20

-- The zones, one after another. `top` is the local z of a zone's barrier and
-- `bottom` its far end, where the next zone's barrier stands. To add a zone,
-- add a line here (and its tickets in Worlds.luau, its scenery in World1.luau).
export type Zone = { id: number, name: string, theme: "meadow" | "jungle" | "savannah", top: number, bottom: number }
World1Layout.ZONES = {
	{ id = 1, name = "Clover Meadow", theme = "meadow", top = -46, bottom = -406 },
	{ id = 2, name = "Willow Brook", theme = "meadow", top = -406, bottom = -806 },
	{ id = 3, name = "Mossy Ruins", theme = "meadow", top = -806, bottom = -1206 },
	{ id = 4, name = "Palm Thicket", theme = "jungle", top = -1206, bottom = -1606 },
	{ id = 5, name = "Lost Lagoon", theme = "jungle", top = -1606, bottom = -2006 },
	{ id = 6, name = "Sunken Temple", theme = "jungle", top = -2006, bottom = -2406 },
	{ id = 7, name = "Golden Plains", theme = "savannah", top = -2406, bottom = -2806 },
	{ id = 8, name = "Baobab Springs", theme = "savannah", top = -2806, bottom = -3206 },
	{ id = 9, name = "Red Rock Ridge", theme = "savannah", top = -3206, bottom = -3606 },
} :: { Zone }
World1Layout.VALLEY_END_Z = World1Layout.ZONES[#World1Layout.ZONES].bottom
World1Layout.VALLEY_HALF_WIDTH = 80
local MOUTH_LENGTH = 85 -- the valley widens from a barrier to full width over this
local NECK_LENGTH = 70 -- and narrows again over this towards the next one

-- Hills: how far beyond the floor the terrain goes.
World1Layout.EDGE_WIDTH = 96

function World1Layout.toWorld(x: number, y: number, z: number): Vector3
	return World1Layout.ORIGIN + Vector3.new(x, y, z)
end

function World1Layout.toLocal(position: Vector3): Vector3
	return position - World1Layout.ORIGIN
end

local function place(x: number, z: number, towardX: number, towardZ: number): CFrame
	return CFrame.lookAt(World1Layout.toWorld(x, 0, z), World1Layout.toWorld(towardX, 0, towardZ))
end

-- Where players land, facing the barrier, and the return portal behind them. Ground level; LookVector is the front.
World1Layout.ARRIVAL_CFRAME = place(0, 14, 0, -46)
World1Layout.PORTAL_CFRAME = place(0, 30, 0, 0)
World1Layout.PORTAL_CLEAR_RADIUS = 12

-- A ticket seller in front of every zone's gate, on the right-hand side of the way in
-- and facing whoever comes up to it. Ground level; LookVector is the front.
export type Seller = { zone: number, x: number, z: number, cframe: CFrame }
World1Layout.SELLER_CLEAR_RADIUS = 7
World1Layout.SELLERS = {} :: { Seller }
for _, zone in World1Layout.ZONES do
	-- The hub is round, so there is more room beside the first gate.
	local x, z = 19, zone.top + 16
	if zone.id == 1 then
		x, z = 23.5, zone.top + 13.5
	end
	table.insert(World1Layout.SELLERS, { zone = zone.id, x = x, z = z, cframe = place(x, z, 0, z + 14) })
end

-- The abandoned mine, the way down into World 2, in the end wall beside the great lion. Its
-- dark begins at (x, z) and it faces the valley (+Z). World1.luau builds it.
World1Layout.MINE = {
	x = 42,
	z = World1Layout.VALLEY_END_Z - 5,
	dig = World1Layout.toWorld(42, 3, World1Layout.VALLEY_END_Z + 21), -- where the prompts are
	door = World1Layout.toWorld(42, 4, World1Layout.VALLEY_END_Z + 5),
}
-- In front of its doorway, facing the valley: where players come out who go back up from World 2.
World1Layout.ENTRY_ARRIVAL_CFRAME = place(42, World1Layout.VALLEY_END_Z + 11, 42, World1Layout.VALLEY_END_Z + 60)

local function smoothstep(e0: number, e1: number, x: number): number
	local t = math.clamp((x - e0) / (e1 - e0), 0, 1)
	return t * t * (3 - 2 * t)
end

-- Half the valley's width at local z. `side` (-1 west, 1 east) gives each edge
-- its own gentle wobble, always inwards.
function World1Layout.halfWidth(z: number, side: number): number
	local open = 0
	for i, zone in World1Layout.ZONES do
		if z <= zone.top and (z > zone.bottom or i == #World1Layout.ZONES) then
			open = smoothstep(0, MOUTH_LENGTH, zone.top - z)
			if i < #World1Layout.ZONES then
				open *= smoothstep(0, NECK_LENGTH, z - zone.bottom)
			end
		end
	end
	local wobble = (math.noise(z / 55, side * 9.7, 3.1) + 0.5) * 9 * open * open
	local base = World1Layout.BARRIER_WIDTH / 2
	return base + (World1Layout.VALLEY_HALF_WIDTH - base) * open - math.clamp(wobble, 0, 9)
end

function World1Layout.floorDistance(x: number, z: number): number
	local best = math.sqrt(x * x + z * z) - World1Layout.HUB_RADIUS
	if z <= World1Layout.BARRIER_Z then
		local across = math.abs(x) - World1Layout.halfWidth(math.max(z, World1Layout.VALLEY_END_Z), if x < 0 then -1 else 1)
		local beyond = World1Layout.VALLEY_END_Z - z
		local d: number
		if across > 0 and beyond > 0 then
			d = math.sqrt(across * across + beyond * beyond)
		else
			d = math.max(across, beyond)
		end
		best = math.min(best, d)
	end
	return best
end

-- Studs to the edge of one zone's floor (negative = inside it). Its barriers
-- count as edges: a chase stays in the zone it began in.
function World1Layout.zoneDistance(x: number, z: number, zoneId: number): number
	local zone = World1Layout.ZONES[zoneId]
	if not zone then
		return World1Layout.floorDistance(x, z)
	end
	return math.max(World1Layout.floorDistance(x, z), z - zone.top, zone.bottom - z)
end

function World1Layout.contains(position: Vector3): boolean
	local p = World1Layout.toLocal(position)
	local reach = World1Layout.EDGE_WIDTH + 20
	return math.abs(p.X) < World1Layout.VALLEY_HALF_WIDTH + reach
		and p.Z < World1Layout.HUB_RADIUS + reach
		and p.Z > World1Layout.VALLEY_END_Z - reach
end

function World1Layout.zoneAt(position: Vector3): number?
	if not World1Layout.contains(position) then
		return nil
	end
	local z = World1Layout.toLocal(position).Z
	for i = #World1Layout.ZONES, 1, -1 do
		if z < World1Layout.ZONES[i].top then
			return i
		end
	end
	return 0
end

-- Middle of the dirt trail at local z. It winds a little, and runs straight
-- through the gates.
function World1Layout.trailX(z: number): number
	local calm = 1
	for _, zone in World1Layout.ZONES do
		calm = math.min(calm, smoothstep(15, 130, math.abs(z - zone.top)))
	end
	return if z > World1Layout.BARRIER_Z then 0 else math.sin((World1Layout.BARRIER_Z - z) / 95) * 20 * calm
end

-------------------------------------------------------------------------------
-- The animal tunnels, on both walls of the valley.
-------------------------------------------------------------------------------
export type Tunnel = {
	id: number,
	zone: number,
	kind: "A" | "B" | "C" | "D" | "E" | "F", -- which look it has: A and B meadow, C and D jungle, E and F savannah
	x: number, -- local position of the tunnel's middle, on the ground
	z: number,
	inward: Vector3, -- unit vector from the tunnel into the valley
	hidden: Vector3, -- world point inside the dark, out of sight
	void: Vector3, -- world point where the black begins
	front: Vector3, -- world point in the meadow, clear of the rocks
}

World1Layout.TUNNEL_HALF_WIDTH = 27 -- wall length taken up by one tunnel's rocks, each way
World1Layout.TUNNEL_CLEAR_LENGTH = 44 -- open ground kept in front of a tunnel
World1Layout.TUNNEL_CLEAR_HALF_WIDTH = 12
local TUNNEL_SETBACK = 6 -- the tunnel's middle is this far outside the floor
-- { zone, side, studs in from the zone's barrier, look }
local TUNNEL_SPOTS: { { any } } = {
	{ 1, -1, 122, "A" },
	{ 1, 1, 160, "B" },
	{ 1, -1, 222, "B" },
	{ 1, 1, 258, "A" },
	{ 2, 1, 120, "B" },
	{ 2, -1, 152, "A" },
	{ 2, 1, 218, "A" },
	{ 2, -1, 262, "B" },
	{ 2, 1, 300, "B" },
	{ 3, -1, 118, "B" },
	{ 3, 1, 166, "B" },
	{ 3, -1, 206, "A" },
	{ 3, 1, 254, "A" },
	{ 3, -1, 298, "B" },
	{ 4, 1, 126, "D" },
	{ 4, -1, 160, "C" },
	{ 4, 1, 226, "C" },
	{ 4, -1, 270, "D" },
	{ 4, 1, 322, "D" },
	{ 5, -1, 120, "D" },
	{ 5, 1, 154, "C" },
	{ 5, -1, 218, "D" },
	{ 5, 1, 264, "D" },
	{ 5, -1, 316, "C" },
	{ 6, 1, 118, "C" },
	{ 6, -1, 147, "C" }, -- the temple stands between these two on the west side
	{ 6, 1, 214, "D" },
	{ 6, -1, 275, "C" },
	{ 6, 1, 302, "C" },
	{ 7, -1, 122, "E" },
	{ 7, 1, 156, "F" },
	{ 7, -1, 214, "F" },
	{ 7, 1, 262, "E" },
	{ 7, -1, 312, "E" },
	{ 8, 1, 120, "F" },
	{ 8, -1, 158, "E" },
	{ 8, 1, 216, "E" },
	{ 8, -1, 262, "F" },
	{ 8, 1, 314, "F" },
	{ 9, -1, 118, "F" },
	{ 9, 1, 160, "E" },
	{ 9, -1, 212, "E" },
	{ 9, 1, 258, "F" },
	{ 9, -1, 304, "E" },
}

local tunnels: { Tunnel } = {}
for id, spot in TUNNEL_SPOTS do
	local zone, side = spot[1], spot[2]
	local z = World1Layout.ZONES[zone].top - spot[3]
	local x = side * (World1Layout.halfWidth(z, side) + TUNNEL_SETBACK)
	local inward = Vector3.new(-side, 0, 0)
	local middle = World1Layout.toWorld(x, 0, z)
	table.insert(tunnels, {
		id = id,
		zone = zone,
		kind = spot[4],
		x = x,
		z = z,
		inward = inward,
		hidden = middle - inward * 7,
		void = middle + inward * 3.4,
		front = middle + inward * 34,
	})
end
World1Layout.TUNNELS = tunnels

-- True if (x, z) with a footprint radius r is in the open ground in front of a tunnel.
function World1Layout.inTunnelLane(x: number, z: number, r: number?): boolean
	local rr = r or 0
	for _, t in tunnels do
		local ahead = (x - t.x) * t.inward.X
		if ahead > -rr and ahead < World1Layout.TUNNEL_CLEAR_LENGTH + rr and math.abs(z - t.z) < World1Layout.TUNNEL_CLEAR_HALF_WIDTH + rr then
			return true
		end
	end
	return false
end

-- Terrain height at a local point: flat on the floor, then hills, with a flat
-- slot behind each tunnel mouth so the animals walk on level ground inside.
function World1Layout.groundHeight(x: number, z: number): number
	local d = World1Layout.floorDistance(x, z)
	if d <= 5 then
		return 0
	end
	local crest = 36 + math.noise(x / 60 + 3.3, z / 60, 7.7) * 22
	local h = crest * smoothstep(5, 54, d) * (1 - 0.4 * smoothstep(62, World1Layout.EDGE_WIDTH, d))
	for _, t in tunnels do
		local behind = -(x - t.x) * t.inward.X -- into the hill
		local away = math.max(math.abs(z - t.z) - 11, behind - 11, 0)
		if away < 9 then
			h *= smoothstep(0, 9, away)
		end
	end
	return math.max(h, 0)
end

return World1Layout
