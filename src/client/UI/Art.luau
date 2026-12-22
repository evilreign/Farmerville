-- Pictures for the UI, made in Blender by assets/blender/ui.py.
--   Art.image(parent, "UI_BagInterior", props?) -> ImageLabel, or nil if it isn't imported
--
-- Roblox needs an uploaded id for every picture, and the mesh import already
-- uploads textures. So each picture is imported as the texture of a flat panel
-- (ReplicatedStorage.Assets.UI) and read back from it here. Callers draw
-- something plainer when they get nil.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Assets = require(Shared.Util.Assets)

local Art = {}

-- UI_BagInterior, 1024 x 656: the leather rim is 48 pixels wide and keeps its shape.
Art.BAG_SLICE = Rect.new(48, 48, 976, 608)
-- UI_InventoryIcons: a row of square icons in this order.
Art.ICON_SIZE = 256
Art.ICONS = { animals = 0, fences = 1, food_water = 2, decor = 3 }

function Art.image(parent: Instance, name: string, props: { [string]: any }?): ImageLabel?
	local panel = Assets.get("UI", name)
	if not panel then
		return nil
	end
	local mesh = if panel:IsA("MeshPart") then panel else panel:FindFirstChildWhichIsA("MeshPart", true)
	if not mesh then
		return nil
	end
	local label = Instance.new("ImageLabel")
	label.Name = name
	label.BackgroundTransparency = 1
	label.BorderSizePixel = 0
	label.Size = UDim2.fromScale(1, 1)
	-- The importer puts the picture in one of these two places.
	local surface = mesh:FindFirstChildOfClass("SurfaceAppearance")
	if surface then
		label.ImageContent = surface.ColorMapContent
	else
		label.ImageContent = mesh.TextureContent
	end
	for key, value in props or {} do
		(label :: any)[key] = value
	end
	label.Parent = parent
	return label
end

return Art
