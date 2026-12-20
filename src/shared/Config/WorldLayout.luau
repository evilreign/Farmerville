--!strict
-- The shape of the Farmerville starting world. Every builder reads its numbers
-- from here so the village, plots, paths and nature never overlap.
--
-- Coordinates: the plaza centre is (0, 0, 0). The meadow surface is at Y = 0.
-- +X is east, -Z is north (Roblox's default camera faces -Z).
--
-- The village is a 4 x 4 grid of cells. The middle 2 x 2 cells are the central
-- plaza with the pavilion; the 12 cells around it are the farm plots. Paths run
-- along every grid line, so every plot has a path on all four sides.

local WorldLayout = {}

WorldLayout.GROUND_Y = 0

-- Grid
WorldLayout.CELL_SIZE = 320 -- studs per grid cell
WorldLayout.GRID_COUNT = 4 -- 4 x 4 cells
WorldLayout.VILLAGE_HALF = WorldLayout.CELL_SIZE * WorldLayout.GRID_COUNT / 2 -- 640

-- Paths
WorldLayout.PATH_WIDTH = 26 -- the cobbled walking surface
WorldLayout.VERGE_WIDTH = 19 -- grass/hedge/lamp strip each side of a path, before a plot claim starts ((320 - 256 - 26) / 2)
-- A plot's maximum claim is the cell minus path and verges on both sides.
WorldLayout.PLOT_MAX_SIZE = 256

-- Central plaza: the square inside the inner ring path.
WorldLayout.PLAZA_HALF = WorldLayout.CELL_SIZE - WorldLayout.PATH_WIDTH / 2 -- 307
WorldLayout.PAVILION_RADIUS = 70 -- outer radius of the octagonal pavilion roof
WorldLayout.PAVILION_CENTER = Vector3.new(0, 0, 0)

-- Meadow and forest around the village
WorldLayout.WORLD_HALF = 1200 -- terrain extends from -1200 to +1200 on X and Z
WorldLayout.FOREST_INNER = 760 -- trees thicken into forest beyond this distance from centre (square distance)
WorldLayout.BOUNDARY_HALF = 1150 -- invisible walls keep players inside

-- Spawn: on the plaza, south of the pavilion, facing it.
WorldLayout.SPAWN_CFRAME = CFrame.lookAt(Vector3.new(0, 1, 150), Vector3.new(0, 1, 0))

export type PlotInfo = {
	id: number,
	center: Vector3, -- centre of the plot's max claim, on the ground
	cframe: CFrame, -- at center, LookVector points out of the plot's front (towards the plaza side path)
	gridX: number,
	gridZ: number,
}

local plots: { PlotInfo } = {}

-- Cell centre coordinate for index 0..3 -> -480, -160, 160, 480
local function cellCenter(index: number): number
	return (index - WorldLayout.GRID_COUNT / 2 + 0.5) * WorldLayout.CELL_SIZE
end
WorldLayout.cellCenter = cellCenter

do
	local id = 0
	-- Ordered row by row, north to south, west to east, skipping the plaza.
	for gz = 0, WorldLayout.GRID_COUNT - 1 do
		for gx = 0, WorldLayout.GRID_COUNT - 1 do
			local isPlaza = (gx == 1 or gx == 2) and (gz == 1 or gz == 2)
			if not isPlaza then
				id += 1
				local center = Vector3.new(cellCenter(gx), WorldLayout.GROUND_Y, cellCenter(gz))
				-- Front faces towards the plaza: pick the dominant axis towards the centre.
				local toCenter = -center
				local facing: Vector3
				if math.abs(toCenter.X) > math.abs(toCenter.Z) then
					facing = Vector3.new(math.sign(toCenter.X), 0, 0)
				elseif math.abs(toCenter.Z) > math.abs(toCenter.X) then
					facing = Vector3.new(0, 0, math.sign(toCenter.Z))
				else
					-- Corner plots: face north/south towards the plaza row.
					facing = Vector3.new(0, 0, math.sign(toCenter.Z))
				end
				table.insert(plots, {
					id = id,
					center = center,
					cframe = CFrame.lookAt(center, center + facing),
					gridX = gx,
					gridZ = gz,
				})
			end
		end
	end
end

WorldLayout.PLOTS = plots
WorldLayout.PLOT_COUNT = #plots -- 12

-- Path centre lines. Each entry is a straight segment from a to b on the ground.
-- Paths run on every grid line from -640 to 640, except through the plaza
-- interior, where the plaza paving takes over.
export type PathSegment = { a: Vector3, b: Vector3, width: number }
local paths: { PathSegment } = {}
do
	local H = WorldLayout.VILLAGE_HALF
	local C = WorldLayout.CELL_SIZE
	local W = WorldLayout.PATH_WIDTH
	for i = 0, WorldLayout.GRID_COUNT do
		local line = -H + i * C -- -640, -320, 0, 320, 640
		if line == 0 then
			-- The middle line is split by the plaza.
			table.insert(paths, { a = Vector3.new(0, 0, -H), b = Vector3.new(0, 0, -C), width = W })
			table.insert(paths, { a = Vector3.new(0, 0, C), b = Vector3.new(0, 0, H), width = W })
			table.insert(paths, { a = Vector3.new(-H, 0, 0), b = Vector3.new(-C, 0, 0), width = W })
			table.insert(paths, { a = Vector3.new(C, 0, 0), b = Vector3.new(H, 0, 0), width = W })
		else
			table.insert(paths, { a = Vector3.new(line, 0, -H), b = Vector3.new(line, 0, H), width = W })
			table.insert(paths, { a = Vector3.new(-H, 0, line), b = Vector3.new(H, 0, line), width = W })
		end
	end
	-- Country lanes leading out of the village into the meadow (north, south, east, west).
	table.insert(paths, { a = Vector3.new(0, 0, -H), b = Vector3.new(0, 0, -H - 260), width = 18 })
	table.insert(paths, { a = Vector3.new(0, 0, H), b = Vector3.new(0, 0, H + 260), width = 18 })
	table.insert(paths, { a = Vector3.new(-H, 0, 0), b = Vector3.new(-H - 260, 0, 0), width = 18 })
	table.insert(paths, { a = Vector3.new(H, 0, 0), b = Vector3.new(H + 260, 0, 0), width = 18 })
end
WorldLayout.PATHS = paths

-- Returns true if a world XZ point is on a path, the plaza, or inside any plot's max claim.
-- Nature scatter uses this to keep trees and bushes off the village.
function WorldLayout.isReserved(x: number, z: number, margin: number?): boolean
	local m = margin or 0
	-- Whole village square (plots, plaza, paths) is reserved.
	local H = WorldLayout.VILLAGE_HALF + WorldLayout.PATH_WIDTH / 2 + m
	if math.abs(x) <= H and math.abs(z) <= H then
		return true
	end
	-- Country lanes
	for _, seg in paths do
		local a, b = seg.a, seg.b
		local abx, abz = b.X - a.X, b.Z - a.Z
		local len2 = abx * abx + abz * abz
		local t = math.clamp(((x - a.X) * abx + (z - a.Z) * abz) / len2, 0, 1)
		local px, pz = a.X + abx * t, a.Z + abz * t
		local dx, dz = x - px, z - pz
		if dx * dx + dz * dz <= (seg.width / 2 + m) ^ 2 then
			return true
		end
	end
	return false
end

return WorldLayout
