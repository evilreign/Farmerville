--!strict
-- Which Roblox place each world is in. Farmerville and every world from World 1 on have a place of
-- their own in the same experience, so a server and a phone only have one world to deal with.
-- All of them are published from the same Studio file: a server looks at its own place id and
-- takes the other worlds out when it starts (server/WorldBuilder.keepOwnWorlds). docs/PLACES.md
--
--   Places.IDS[worldId]        the place of a world. One without an id is still in the farm's place,
--                              the way all of them used to be, so nothing changes until it has one
--   Places.holds(worldId)      is this world in the place that runs now?
--   Places.idOf(worldId)       where else to find it, nil when it is right here
--   Places.here()              the only world in this place, nil when there are more
--
-- In Studio every world is in the one place, to look at and play without teleports. The Workspace
-- attribute TestWorld (0, 1, 2) makes a Studio place act as the place of that world.
--
-- A NEW WORLD: create its place, publish this file to it, and only then add its id here.
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Places = {}

Places.TEST = "TestWorld"

Places.IDS = {
	[0] = 80522668374362, -- the start place: the market and the farms
	[1] = 132274143478832,
	[2] = 73211376513007,
} :: { [number]: number }

local own: number? = nil -- the world this place belongs to
local known = false

-- Nil in a place that isn't in the list, and in Studio: everything is there.
local function ownWorld(): number?
	if not known then
		known = true
		if RunService:IsStudio() then
			local test = Workspace:GetAttribute(Places.TEST)
			own = if type(test) == "number" then test else nil
		else
			for worldId, placeId in Places.IDS do
				if placeId == game.PlaceId then
					own = worldId
				end
			end
		end
	end
	return own
end

function Places.holds(worldId: number): boolean
	local mine = ownWorld()
	return mine == nil or mine == worldId or (mine == 0 and Places.IDS[worldId] == nil)
end

function Places.idOf(worldId: number): number?
	return if Places.holds(worldId) then nil else Places.IDS[worldId]
end

function Places.here(): number?
	local mine = ownWorld()
	return if mine and mine > 0 then mine else nil
end

return Places
