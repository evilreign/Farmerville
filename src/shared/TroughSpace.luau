--!strict
-- No trough, for water or for food, may be put inside another one. Pure logic on plot-local
-- records, used by the server and by build mode, like BarnWalls.
--
--   TroughSpace.blocks(rec, others, except?) -> boolean
--       would the trough `rec` stand in one of `others`? Never for anything but a trough.
--       except: uids that don't count, as they are what moves (set)
--
-- Troughs may stand right against each other, and above each other (in the barn and in its loft).
-- It only looks at new spots: troughs that are in each other already stay until they are moved.

local Catalog = require(script.Parent.Config.Catalog)

local TroughSpace = {}

TroughSpace.MESSAGE = "Another trough is in the way."

local TOUCH = 0.05 -- studs: this little into each other is side by side

export type Record = { uid: string?, id: string, x: number, y: number, z: number, yaw: number }

local function meets(a: Record, b: Record): boolean
	local sa, sb = (Catalog.get(a.id) :: any).size, (Catalog.get(b.id) :: any).size
	if a.y + sa.Y - TOUCH <= b.y or b.y + sb.Y - TOUCH <= a.y then
		return false
	end
	-- Two turned boxes are apart when they are apart along a side of one of them.
	local dx, dz = b.x - a.x, b.z - a.z
	local turn = b.yaw - a.yaw
	local c, s = math.abs(math.cos(turn)), math.abs(math.sin(turn))
	for _, pair in { { a.yaw, sa, sb }, { b.yaw, sb, sa } } do
		local yaw: number, own: Vector3, other: Vector3 = pair[1] :: any, pair[2] :: any, pair[3] :: any
		local cos, sin = math.cos(yaw), math.sin(yaw)
		if
			math.abs(dx * cos - dz * sin) >= (own.X + c * other.X + s * other.Z) / 2 - TOUCH
			or math.abs(dx * sin + dz * cos) >= (own.Z + s * other.X + c * other.Z) / 2 - TOUCH
		then
			return false
		end
	end
	return true
end

function TroughSpace.blocks(rec: Record, others: { [any]: any }, except: { [string]: any }?): boolean
	if not Catalog.isTrough(rec.id) then
		return false
	end
	for _, other in others do
		if Catalog.isTrough(other.id) and not (except and except[other.uid]) and meets(rec, other) then
			return true
		end
	end
	return false
end

return TroughSpace
