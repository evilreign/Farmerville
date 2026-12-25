--!strict
-- Plain stand-ins for the Path Crate's own paths, for as long as assets/Decor/FarmPack_Paths.glb isn't
-- imported: a slab, an edge and a few pieces in the right colours.
local Build = require(script.Parent.Parent.Parent.Util.Build)

local rgb = Color3.fromRGB
local MAT = Enum.Material

-- { slab, pieces, a second colour of piece }
local LOOKS = {
	path_dirt = { rgb(176, 130, 88), rgb(112, 168, 72), rgb(132, 188, 80) },
	path_brick = { rgb(128, 96, 80), rgb(196, 102, 74), rgb(214, 126, 92) },
	path_log = { rgb(130, 88, 60), rgb(232, 194, 138), rgb(208, 162, 106) },
	path_mosaic = { rgb(238, 228, 204), rgb(250, 196, 62), rgb(110, 172, 208) },
	path_brook = { rgb(108, 186, 200), rgb(158, 162, 182), rgb(178, 174, 188) },
	path_cogs = { rgb(74, 60, 68), rgb(240, 186, 74), rgb(226, 162, 52) },
} :: { [string]: { Color3 } }

local items = {}
for id, look in LOOKS do
	items[id] = function(model: Model, size: Vector3, rng: Random)
		Build.part({ Name = "Floor", Size = Vector3.new(size.X, 0.24, size.Z), CFrame = CFrame.new(0, 0.12, 0), Color = look[1], Parent = model })
		for _, side in { -1, 1 } do
			Build.part({ Name = "Edge", Size = Vector3.new(0.6, 0.34, size.Z), CFrame = CFrame.new(side * (size.X / 2 - 0.3), 0.17, 0), Color = look[2], Parent = model })
		end
		for row = -1, 1 do
			for column = -1, 1 do
				Build.cylinder({
					Name = "Piece",
					Height = 0.3,
					Diameter = rng:NextNumber(1.5, 1.9),
					CFrame = CFrame.new(column * 2.2, 0.17, row * 2.5),
					Material = MAT.SmoothPlastic,
					Color = look[2 + (row + column) % 2],
					Parent = model,
				})
			end
		end
	end
end

return { items = items }
