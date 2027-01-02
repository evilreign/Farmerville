--!strict
-- What counts as one thing in Workspace.World, and which things have to stay where they are.
-- For changing the map in Studio (server/MapEdits.luau) and in the game (server/LiveMap.luau,
-- client/Build/MapMode.luau).
--
--   MapThings.each(world, visit(thing, path))   every thing: what is directly in a folder and has a place
--   MapThings.of(inst) -> thing?, path          the thing that a part belongs to, nil outside of the world
--   MapThings.isNeeded(thing, path) -> boolean  the game goes by where this is, or uses it
--   MapThings.nearest(things, from) -> index?   which of these stands at `from` (give or take a little)

local CollectionService = game:GetService("CollectionService")
local Workspace = game:GetService("Workspace")

local MapThings = {}

MapThings.WORLD = "World" -- WorldBuilder.WORLD_NAME
local SAME_SPOT, SAME_HEIGHT = 0.75, 6 -- studs; the height depends on the terrain

local NEEDED = {
	"Nature/Boundary", "Village/Gates", "Market/Stalls", "Market/NPCs", "Market/ShopSpots", "Market/Paving", "Portal", "TradingPost",
	"Training", "Spawn", "World1/Gate", "World1/Tunnels", "World1/Boundary", "World2/Gate", "World2/Tunnels", "World2/Boundary",
	"World2/Looks", "World2/Paths",
}
local LOOKS_ONLY = { FV_Spin = true, FV_Bob = true, NightLight = true, W1_Fire = true } -- tags that only make a thing move or glow

-- What is inside a model belongs to that model.
function MapThings.each(world: Instance, visit: (Instance, string) -> ())
	local function walk(folder: Instance, path: string)
		for _, child in folder:GetChildren() do
			if child:IsA("PVInstance") then
				visit(child, path)
			elseif child:IsA("Folder") then
				walk(child, if path == "" then child.Name else path .. "/" .. child.Name)
			end
		end
	end
	walk(world, "")
end

function MapThings.of(inst: Instance?): (Instance?, string)
	local world = Workspace:FindFirstChild(MapThings.WORLD)
	local thing: Instance? = nil
	local path: { string } = {}
	local at = inst
	while at and at ~= world do
		if at:IsA("Folder") then
			table.insert(path, 1, at.Name)
		else
			thing = if at:IsA("PVInstance") then at else nil
			table.clear(path) -- a folder inside a model is no folder of the world
		end
		at = at.Parent
	end
	if not world or not at then
		return nil, ""
	end
	return thing, table.concat(path, "/")
end

function MapThings.isNeeded(thing: Instance, path: string): boolean
	for _, start in NEEDED do
		if path == start or string.sub(path, 1, #start + 1) == start .. "/" then
			return true
		end
	end
	local all = thing:GetDescendants()
	table.insert(all, thing)
	for _, d in all do
		if d:IsA("ProximityPrompt") then
			return true
		end
		for _, tag in CollectionService:GetTags(d) do
			if not LOOKS_ONLY[tag] then
				return true
			end
		end
	end
	return false
end

function MapThings.nearest(things: { Instance }, from: Vector3): number?
	local best, nearest = nil :: number?, SAME_SPOT
	for i, thing in things do
		local off = (thing :: any):GetPivot().Position - from
		local flat = Vector3.new(off.X, 0, off.Z).Magnitude
		if flat < nearest and math.abs(off.Y) < SAME_HEIGHT then
			best, nearest = i, flat
		end
	end
	return best
end

return MapThings
