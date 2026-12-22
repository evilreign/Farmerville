-- Stand-in troughs built from parts, used until the meshes in assets/Water are
-- imported (docs/ASSETS.md). They share the meshes' size and basin, so the
-- water surface fits both.

local Shared = script.Parent.Parent.Parent
local Build = require(Shared.Util.Build)
local Water = require(Shared.Config.Water)

local items = {}

for _, trough in Water.TROUGHS do
	items[trough.id] = function(model: Model, size: Vector3, _rng: Random)
		local basin = trough.basin
		local inner = basin.full
		local wallX, wallZ = (size.X - inner.X) / 2, (size.Z - inner.Y) / 2
		local function box(name: string, s: Vector3, pos: Vector3)
			Build.part({ Name = name, Size = s, CFrame = CFrame.new(pos), Material = trough.material, Color = trough.color, Parent = model })
		end
		box("Base", Vector3.new(size.X, basin.floorY, size.Z), Vector3.new(0, basin.floorY / 2, 0))
		local h = size.Y - basin.floorY
		local y = basin.floorY + h / 2
		for _, s in { -1, 1 } do
			box("Side", Vector3.new(size.X, h, wallZ), Vector3.new(0, y, s * (size.Z - wallZ) / 2))
			box("End", Vector3.new(wallX, h, inner.Y), Vector3.new(s * (size.X - wallX) / 2, y, 0))
		end
	end
end

return { items = items }
