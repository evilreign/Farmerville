--!strict
-- Something the player started, such as a bull ride, a chase or a shop, goes before
-- building.
--   Building.stop()   leaves build mode, puts away an animal being placed, and ends moving the map
--
-- Nothing is lost: an item being moved stays where it stood, and one that wasn't
-- placed yet never left the inventory.
local AnimalPlacer = require(script.Parent.AnimalPlacer)
local BuildMode = require(script.Parent.BuildMode)
local MapMode = require(script.Parent.MapMode)

local Building = {}

function Building.stop()
	BuildMode.exit()
	AnimalPlacer.stop()
	MapMode.stop()
end

return Building
