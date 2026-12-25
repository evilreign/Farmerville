-- Stand-in bags of feed built from parts, used until the meshes in assets/Feed are
-- imported (docs/ASSETS.md). Like those they stand upright with the label at +Z, and
-- have the parts Bag, Top (the sewn strip that is torn off) and Feed (seen once it is).

local Shared = script.Parent.Parent.Parent
local Build = require(Shared.Util.Build)
local Feed = require(Shared.Config.Feed)
local Rarity = require(Shared.Config.Rarity)

local PAPER = Color3.fromRGB(214, 190, 150)

local items = {}

for _, bag in Feed.BAGS do
	items[bag.id] = function(model: Model)
		local accent = Rarity.get(bag.rarity).color
		local function box(name: string, size: Vector3, at: Vector3, color: Color3)
			Build.part({ Name = name, Size = size, CFrame = CFrame.new(at), Material = Enum.Material.Fabric, Color = color, Parent = model })
		end
		box("Bag", Vector3.new(1.6, 2.2, 0.8), Vector3.new(0, 1.1, 0), PAPER)
		box("Label", Vector3.new(1.1, 1.1, 0.06), Vector3.new(0, 1.15, 0.42), accent)
		box("Feed", Vector3.new(1.45, 0.1, 0.65), Vector3.new(0, 2.2, 0), bag.colors[1])
		box("Top", Vector3.new(1.7, 0.3, 0.3), Vector3.new(0, 2.35, 0), accent)
	end
end

return { items = items }
