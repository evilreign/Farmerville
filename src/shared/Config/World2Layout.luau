--!strict
-- The shape of World 2, Agartha: a cave under the earth. A round hub and then one long
-- valley of nine zones, as in World 1 (World1Layout.luau), but with rock overhead. The
-- mine is zones 1 to 3, Crystal Deep 4 to 6 and The Core 7 to 9. It is part of the same
-- place, ORIGIN.X studs east of the farm world.
--
-- Local coordinates: studs from ORIGIN, floor at Y = 0. The hub is at (0, 0), and the
-- valley runs north (-Z) from the first barrier (BARRIER_Z). The floor is level all the
-- way, for the chases.
--
--   World2Layout.toWorld(x, y, z), toLocal(position), contains(position), zoneAt(position)
--   World2Layout.floorDistance(x, z)       -> studs to the edge of the floor (negative = on it)
--   World2Layout.zoneDistance(x, z, zone)  -> the same, for one zone only
--   World2Layout.groundHeight(x, z)        -> floor, and the walls beside it
--   World2Layout.ceilingHeight(x, z)       -> where the rock overhead begins
--   World2Layout.trailX(z), inTunnelLane(x, z, r)

local World2Layout = {}

World2Layout.ORIGIN = Vector3.new(10000, 0, 0)

World2Layout.HUB_RADIUS = 46
World2Layout.HUB_PAVED_RADIUS = 19
World2Layout.HUB_CEILING = 56

World2Layout.BARRIER_Z = -46
World2Layout.BARRIER_WIDTH = 44
World2Layout.BARRIER_HEIGHT = 20

export type Theme = "mine" | "deep" | "core"
export type Zone = {
	id: number, -- 1 to 9 in this world
	global: number, -- counted on from World 1's nine
	name: string,
	theme: Theme,
	top: number, -- local z of its barrier
	bottom: number, -- and of the next one
	ceiling: number, -- height in the middle of the zone
}
local LENGTH = 400
World2Layout.ZONES = {} :: { Zone }
for i, spec in
	{
		{ "Mine Entrance", "mine", 58 },
		{ "Gem Tunnels", "mine", 64 },
		{ "The Breakthrough", "mine", 84 },
		{ "Glowcap Forest", "deep", 96 },
		{ "Crystal Caverns", "deep", 96 },
		{ "Frozen Vault", "deep", 88 },
		{ "Bone Canyon", "core", 104 },
		{ "Lava Fields", "core", 110 },
		{ "Golden City of Agartha", "core", 130 },
	} :: { { any } }
do
	local top = World2Layout.BARRIER_Z - (i - 1) * LENGTH
	table.insert(World2Layout.ZONES, { id = i, global = 9 + i, name = spec[1], theme = spec[2], top = top, bottom = top - LENGTH, ceiling = spec[3] })
end
World2Layout.VALLEY_END_Z = World2Layout.ZONES[#World2Layout.ZONES].bottom
World2Layout.VALLEY_HALF_WIDTH = 80
local MOUTH_LENGTH = 85 -- the valley widens from a barrier to full width over this
local NECK_LENGTH = 70 -- and narrows again over this towards the next one
local GATE_CEILING = 44
local WALL_CEILING = 26 -- where the ceiling comes down to the edge of the floor

World2Layout.EDGE_WIDTH = 40 -- how far beyond the floor the rock goes
World2Layout.ROOF_THICKNESS = 12

-- The rocket stands under a shaft in Zone 9's roof (World2/Rocket). The roof is level round it,
-- so that as much of the shaft's stone shows on one side as on the other.
World2Layout.SHAFT = { x = -50, z = World2Layout.ZONES[9].top - 352, height = 96, level = 25, reach = 45 }

function World2Layout.toWorld(x: number, y: number, z: number): Vector3
	return World2Layout.ORIGIN + Vector3.new(x, y, z)
end

function World2Layout.toLocal(position: Vector3): Vector3
	return position - World2Layout.ORIGIN
end

local function place(x: number, z: number, towardX: number, towardZ: number): CFrame
	return CFrame.lookAt(World2Layout.toWorld(x, 0, z), World2Layout.toWorld(towardX, 0, towardZ))
end

-- Ground level; LookVector is the front.
World2Layout.ARRIVAL_CFRAME = place(0, 24, 0, -46)
-- Beside the way from the tunnel to the first gate, square to it. It is dead until the player links it.
World2Layout.PORTAL_CFRAME = place(19, 18, 0, 18)
World2Layout.PORTAL_CLEAR_RADIUS = 12

-- The tunnel the player dug from World 1's abandoned mine, in the back wall of the hub
-- (W2_MineEntryMouth): local z of its mouth, of the black at its end, and of how far in a
-- player gets. Whoever comes by the mine starts inside it and walks out.
World2Layout.ENTRY = { mouth = 40, dark = 76, last = 59, halfWidth = 6, clearRadius = 18 }
World2Layout.ENTRY_ARRIVAL_CFRAME = place(0, 53, 0, -46)
World2Layout.ENTRY_BACK = World2Layout.toWorld(0, 4, 57) -- where the prompt is that takes them back up
local ENTRY_ROOM, ENTRY_END = 10, 80 -- the level slot in the rock that the tunnel lies in

export type Seller = { zone: number, x: number, z: number, cframe: CFrame }
World2Layout.SELLER_CLEAR_RADIUS = 7
World2Layout.SELLERS = {} :: { Seller }
for _, zone in World2Layout.ZONES do
	local x, z = 19, zone.top + 16
	if zone.id == 1 then
		x, z = 23.5, zone.top + 13.5
	end
	table.insert(World2Layout.SELLERS, { zone = zone.id, x = x, z = z, cframe = place(x, z, 0, z + 14) })
end

local function smoothstep(e0: number, e1: number, x: number): number
	local t = math.clamp((x - e0) / (e1 - e0), 0, 1)
	return t * t * (3 - 2 * t)
end

function World2Layout.zoneOfZ(z: number): Zone
	local i = math.clamp(math.ceil((World2Layout.BARRIER_Z - z) / LENGTH), 1, #World2Layout.ZONES)
	return World2Layout.ZONES[i]
end

-- 0 at a gate, 1 where the valley is at its widest.
local function openness(z: number): number
	if z > World2Layout.BARRIER_Z then
		return 0
	end
	local zone = World2Layout.zoneOfZ(z)
	local open = smoothstep(0, MOUTH_LENGTH, zone.top - z)
	if zone.id < #World2Layout.ZONES then
		open *= smoothstep(0, NECK_LENGTH, z - zone.bottom)
	end
	return open
end

-- Half the valley's width at local z. `side` (-1 west, 1 east) gives each edge its own
-- gentle wobble, always inwards.
function World2Layout.halfWidth(z: number, side: number): number
	local open = openness(z)
	local wobble = (math.noise(z / 55, side * 9.7, 6.3) + 0.5) * 9 * open * open
	local base = World2Layout.BARRIER_WIDTH / 2
	return base + (World2Layout.VALLEY_HALF_WIDTH - base) * open - math.clamp(wobble, 0, 9)
end

local function valleyDistance(x: number, z: number): number
	local across = math.abs(x) - World2Layout.halfWidth(math.max(z, World2Layout.VALLEY_END_Z), if x < 0 then -1 else 1)
	local beyond = World2Layout.VALLEY_END_Z - z
	if across > 0 and beyond > 0 then
		return math.sqrt(across * across + beyond * beyond)
	end
	return math.max(across, beyond)
end

function World2Layout.floorDistance(x: number, z: number): number
	local best = math.sqrt(x * x + z * z) - World2Layout.HUB_RADIUS
	if z <= World2Layout.BARRIER_Z then
		best = math.min(best, valleyDistance(x, z))
	end
	return best
end

function World2Layout.zoneDistance(x: number, z: number, zoneId: number): number
	local zone = World2Layout.ZONES[zoneId]
	if not zone then
		return World2Layout.floorDistance(x, z)
	end
	return math.max(World2Layout.floorDistance(x, z), z - zone.top, zone.bottom - z)
end

function World2Layout.contains(position: Vector3): boolean
	local p = World2Layout.toLocal(position)
	local reach = World2Layout.EDGE_WIDTH + 20
	return math.abs(p.X) < World2Layout.VALLEY_HALF_WIDTH + reach
		and p.Z < World2Layout.HUB_RADIUS + reach
		and p.Z > World2Layout.VALLEY_END_Z - reach
end

-- 0 in the hub, 1 to 9 in a zone, nil outside World 2.
function World2Layout.zoneAt(position: Vector3): number?
	if not World2Layout.contains(position) then
		return nil
	end
	local z = World2Layout.toLocal(position).Z
	return if z >= World2Layout.BARRIER_Z then 0 else World2Layout.zoneOfZ(z).id
end

-- Middle of the trail at local z. It winds a little, and runs straight through the gates.
function World2Layout.trailX(z: number): number
	if z > World2Layout.BARRIER_Z then
		return 0
	end
	local calm = 1
	for _, zone in World2Layout.ZONES do
		calm = math.min(calm, smoothstep(15, 130, math.abs(z - zone.top)))
	end
	return -math.sin((World2Layout.BARRIER_Z - z) / 95) * 20 * calm
end

-------------------------------------------------------------------------------
-- The animal tunnels, on both walls of the valley.
-------------------------------------------------------------------------------
export type Tunnel = {
	id: number,
	zone: number,
	kind: "A" | "B", -- which of its area's two looks it has
	x: number, -- local position of the tunnel's middle, on the ground
	z: number,
	inward: Vector3, -- unit vector from the tunnel into the valley
	hidden: Vector3, -- world point inside the dark, out of sight
	void: Vector3, -- world point where the black begins
	front: Vector3, -- world point in the open, clear of the rocks
}

World2Layout.TUNNEL_HALF_WIDTH = 27
World2Layout.TUNNEL_CLEAR_LENGTH = 44
World2Layout.TUNNEL_CLEAR_HALF_WIDTH = 12
local TUNNEL_SETBACK = 6
-- { side, studs in from the zone's barrier, look }: odd zones as they stand, even ones mirrored.
local TUNNEL_SPOTS: { { any } } = {
	{ -1, 120, "A" },
	{ 1, 158, "B" },
	{ -1, 214, "B" },
	{ 1, 260, "A" },
	{ -1, 310, "A" },
}

World2Layout.TUNNELS = {} :: { Tunnel }
for _, zone in World2Layout.ZONES do
	for _, spot in TUNNEL_SPOTS do
		local side = if zone.id % 2 == 1 then spot[1] else -spot[1]
		local z = zone.top - spot[2]
		local x = side * (World2Layout.halfWidth(z, side) + TUNNEL_SETBACK)
		local inward = Vector3.new(-side, 0, 0)
		local middle = World2Layout.toWorld(x, 0, z)
		table.insert(World2Layout.TUNNELS, {
			id = #World2Layout.TUNNELS + 1,
			zone = zone.id,
			kind = spot[3],
			x = x,
			z = z,
			inward = inward,
			hidden = middle - inward * 7,
			void = middle + inward * 3.4,
			front = middle + inward * 34,
		})
	end
end

-- True if (x, z) with a footprint radius r is in the open ground in front of a tunnel.
function World2Layout.inTunnelLane(x: number, z: number, r: number?): boolean
	local rr = r or 0
	for _, t in World2Layout.TUNNELS do
		local ahead = (x - t.x) * t.inward.X
		if ahead > -rr and ahead < World2Layout.TUNNEL_CLEAR_LENGTH + rr and math.abs(z - t.z) < World2Layout.TUNNEL_CLEAR_HALF_WIDTH + rr then
			return true
		end
	end
	return false
end

-------------------------------------------------------------------------------
-- The rock
-------------------------------------------------------------------------------
-- The Breakthrough's old wall. The roof comes down onto it, so the only way on is the hole in it, and
-- the lost world behind stays out of sight until the player is through.
World2Layout.BREAKTHROUGH = { zone = 3, along = 62 } -- studs in from the zone's gate
local breakZ = World2Layout.ZONES[World2Layout.BREAKTHROUGH.zone].top - World2Layout.BREAKTHROUGH.along
local function wallRoof(x: number, z: number): number
	local away = math.max(math.abs(z - breakZ) - 3, 0)
	-- A little lower than the tops of W2_BreakBreachArch, WallA (west) and the half fallen WallB.
	local across = math.abs(x)
	local top = 42 - 0.0035 * across * across
	if x < 0 then
		top += (33 - top) * smoothstep(36, 43, across)
	else
		top += (21 + 8 * smoothstep(50, 62, x) - top) * smoothstep(36, 43, x)
	end
	return top + away * away * 0.22 + away * 0.5
end

function World2Layout.ceilingHeight(x: number, z: number): number
	local hub = World2Layout.HUB_RADIUS - math.sqrt(x * x + z * z)
	local inside, half, middle = hub, World2Layout.HUB_RADIUS, World2Layout.HUB_CEILING
	if z <= World2Layout.BARRIER_Z then
		local valley = -valleyDistance(x, z)
		if valley > hub then
			local open = openness(z)
			inside = valley
			half = World2Layout.halfWidth(z, if x < 0 then -1 else 1)
			middle = GATE_CEILING + (World2Layout.zoneOfZ(z).ceiling - GATE_CEILING) * open
		end
	end
	local t = math.clamp(1 - inside / half, 0, 1) -- 0 in the middle, 1 at the wall
	local rough = math.noise(x / 26, z / 26, 5.1) * 5 + math.noise(x / 11, z / 11, 9.4) * 2
	local height = WALL_CEILING + (middle - WALL_CEILING) * math.sqrt(1 - t * t) + rough * math.clamp(inside / 12, 0, 1)
	local shaft = World2Layout.SHAFT
	local dx, dz = x - shaft.x, z - shaft.z
	if math.abs(dx) < shaft.reach and math.abs(dz) < shaft.reach then
		local level = 1 - smoothstep(shaft.level, shaft.reach, math.sqrt(dx * dx + dz * dz))
		height += (shaft.height + rough * 0.15 - height) * level
	end
	return math.min(height, wallRoof(x, z))
end

-- True in the slot in the rock behind the hub, where the way in from World 1 lies.
function World2Layout.inEntry(x: number, z: number): boolean
	return math.abs(x) <= ENTRY_ROOM and z > 0 and z <= ENTRY_END
end

-- Level on the floor, then a wall up into the ceiling, with a level slot behind each tunnel
-- mouth so that the animals walk on flat ground inside, and one for the way in from World 1.
function World2Layout.groundHeight(x: number, z: number): number
	local d = World2Layout.floorDistance(x, z)
	if d <= 5 then
		return 0
	end
	local h = (34 + math.noise(x / 24 + 3.3, z / 24, 7.7) * 8) * smoothstep(5, 22, d)
	for _, t in World2Layout.TUNNELS do
		if math.abs(z - t.z) < 20 then
			local behind = -(x - t.x) * t.inward.X -- into the rock
			local away = math.max(math.abs(z - t.z) - 11, behind - 11, 0)
			if away < 9 and math.abs(x - t.x) < 40 then
				h *= smoothstep(0, 9, away)
			end
		end
	end
	if z > 0 then
		h *= smoothstep(0, 9, math.max(math.abs(x) - ENTRY_ROOM, z - ENTRY_END))
	end
	return h
end

return World2Layout
