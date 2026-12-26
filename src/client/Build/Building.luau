--!strict
-- Something the player started, such as a bull ride, a chase or a shop, goes before
-- building.
--   Building.stop()   leaves build mode and puts away an animal being placed
--
-- Nothing is lost: an item being moved stays where it stood, and one that wasn't
-- placed yet never left the inventory.
local AnimalPlacer = require(script.Parent.AnimalPlacer)
local BuildMode = require(script.Parent.BuildMode)

local Building = {}

function Building.stop()
	BuildMode.exit()
	AnimalPlacer.stop()
end

return Building
