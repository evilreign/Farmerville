--!strict
-- A whole path as one thing to move ("Move all" on a path tile in build mode): every tile that
-- hangs together with it, of any kind. Pure logic on plot-local records { uid, id, x, y, z, yaw },
-- used by the server (PlotService, MovePath) and by the preview (client Build/PenMove).
--
--   PathGroup.members(records, uid) -> { [uid] = record }   the tiles that go along, itself too
--   PathGroup.problem(members, motion, barn, tier, half) -> string?
--       why they can't lie there (half: half the size of the land). motion: PenGroup.motion
--   PathGroup.height(rec, x, z, barn, tier) -> y   the ground of that tile once it lies at x, z
--
-- Only tiles go: what stands on them stays, as when one tile is moved. Tiles touch when they lie
-- side by side or overlap on the same floor. The barn's floor is higher than the grass, so the
-- tiles outside can't slide in there, but the ones that reach in come out.

local BarnPen = require(script.Parent.BarnPen)
local BarnWalls = require(script.Parent.BarnWalls)
local PathLayers = require(script.Parent.PathLayers)
local PenGroup = require(script.Parent.PenGroup)
local Progression = require(script.Parent.Config.Progression)

local PathGroup = {}

local FAR = 23 -- studs between the middles of two tiles that can't touch

type Barn = { x: number, z: number, yaw: number }
type Record = PenGroup.Record

function PathGroup.members(records: { [any]: Record }, uid: string): { [string]: Record }
	local members: { [string]: Record } = {}
	local start: Record? = nil
	local rest: { Record } = {}
	for _, rec in records do
		if rec.uid == uid then
			start = rec
		elseif PathLayers.isPath(rec.id) then
			table.insert(rest, rec)
		end
	end
	if not start or not PathLayers.isPath(start.id) then
		return members
	end
	members[uid] = start
	local todo = { start }
	while #todo > 0 do
		local tile = table.remove(todo) :: Record
		for i = #rest, 1, -1 do
			local other = rest[i]
			if
				math.abs(other.x - tile.x) < FAR
				and math.abs(other.z - tile.z) < FAR
				and math.round(other.y * 10) == math.round(tile.y * 10)
				and PathLayers.touches(tile, other)
			then
				members[other.uid] = other
				table.insert(todo, other)
				rest[i] = rest[#rest]
				rest[#rest] = nil
			end
		end
	end
	return members
end

local function isUpstairs(rec: Record, barn: Barn?, tier: Progression.BarnTier): boolean
	return barn ~= nil and rec.y >= tier.groundHeight - 1
end

function PathGroup.problem(members: { [string]: Record }, motion: PenGroup.Motion, barn: Barn?, tier: Progression.BarnTier, half: number): string?
	for _, rec in members do
		local x, z = PenGroup.moved(motion, rec.x, rec.z)
		if not PenGroup.onLand({ uid = rec.uid, id = rec.id, x = x, y = rec.y, z = z, yaw = rec.yaw + motion.turn }, half) then
			return PenGroup.OUTSIDE
		end
		if barn then
			if isUpstairs(rec, barn, tier) then
				if not BarnPen.upperContains(barn, tier, x, z) then
					return BarnWalls.MESSAGE
				end
			elseif BarnPen.contains(barn, tier, x, z) and not BarnPen.contains(barn, tier, rec.x, rec.z) then
				return BarnWalls.MESSAGE
			end
		end
	end
	return nil
end

function PathGroup.height(rec: Record, x: number, z: number, barn: Barn?, tier: Progression.BarnTier): number
	if isUpstairs(rec, barn, tier) or (barn and BarnPen.contains(barn, tier, x, z)) then
		return rec.y
	end
	return 0
end

return PathGroup
