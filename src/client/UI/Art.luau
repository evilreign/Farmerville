-- Puts the Blender pictures of Shared/Config/UIArt.luau on the screen. Every function
-- returns nil or false while a picture has not been uploaded, so the caller can draw
-- the plain look instead.
--   Art.board(frame, scale?)             planks with a beam frame and iron corners. scale: thinner beams for a small board
--   Art.back(frame, picture, scale)      a stretching picture behind what is in the frame
--   Art.icon(parent, picture, props)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)

local Art = {}

local WHITE = Color3.new(1, 1, 1)
local BOARD_SCALE = 0.5 -- of a pixel of the picture on the screen
local PLANKS_HEIGHT = 300 -- four planks
Art.BEAM = 25 -- how much of a board's edge the frame covers

local function image(parent: Instance, picture: UIArt.Picture, name: string): ImageLabel?
	if picture.id == "" then
		return nil
	end
	local label = Instance.new("ImageLabel")
	label.Name = name
	label.BackgroundTransparency = 1
	label.BorderSizePixel = 0
	label.Image = "rbxassetid://" .. picture.id
	label.Size = UDim2.fromScale(1, 1)
	label.ZIndex = 0
	label.Parent = parent
	return label
end

function Art.back(frame: GuiObject, picture: UIArt.Picture, scale: number): ImageLabel?
	local label = image(frame, picture, "Art")
	if label then
		label.ScaleType = Enum.ScaleType.Slice
		label.SliceCenter = picture.slice or Rect.new(0, 0, picture.size.X, picture.size.Y)
		label.SliceScale = scale
		frame.BackgroundTransparency = 1
	end
	return label
end

function Art.board(frame: GuiObject, scale: number?): boolean
	local k = scale or 1
	if UIArt.Kit.Planks.id == "" or UIArt.Kit.Frame.id == "" then
		return false
	end
	local planks = image(frame, UIArt.Kit.Planks, "Planks") :: ImageLabel
	planks.ScaleType = Enum.ScaleType.Tile
	planks.TileSize = UDim2.new(1, 0, 0, PLANKS_HEIGHT * k)
	planks.Position = UDim2.fromOffset(8 * k, 8 * k)
	planks.Size = UDim2.new(1, -16 * k, 1, -16 * k)
	planks.ZIndex = -1
	Art.back(frame, UIArt.Kit.Frame, BOARD_SCALE * k)
	return true
end

function Art.icon(parent: Instance, picture: UIArt.Picture, props: { [string]: any }): ImageLabel?
	local label = image(parent, picture, "Icon")
	if label then
		label.ScaleType = Enum.ScaleType.Fit
		label.ZIndex = 1
		for key, value in props do
			(label :: any)[key] = value
		end
	end
	return label
end

-- The face of a C.button({ art = true }). Returns what repaints it for a button style.
function Art.buttonFace(button: TextButton): ((style: string) -> ())?
	local gold, wood = UIArt.Kit.ButtonGold, UIArt.Kit.ButtonWood
	if gold.id == "" or wood.id == "" then
		return nil
	end
	local face = Art.back(button, gold, 1) :: ImageLabel
	local function fit()
		if button.AbsoluteSize.Y > 0 then
			face.SliceScale = button.AbsoluteSize.Y / gold.size.Y
		end
	end
	fit()
	button:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)

	-- A button's own text is drawn under its children, so the text goes on a label.
	button.TextTransparency = 1
	local text = Instance.new("TextLabel")
	text.Name = "Text"
	text.BackgroundTransparency = 1
	text.Size = UDim2.fromScale(1, 0.94)
	text.FontFace = button.FontFace
	text.TextSize = button.TextSize
	text.TextColor3 = button.TextColor3
	text.TextWrapped = true
	text.Text = button.Text
	text.Parent = button
	button:GetPropertyChangedSignal("Text"):Connect(function()
		text.Text = button.Text
	end)

	return function(style: string)
		local isGold = style == "gold" or style == "danger"
		face.Image = "rbxassetid://" .. (if isGold then gold.id else wood.id)
		face.ImageColor3 = if style == "danger" then Color3.fromRGB(255, 140, 150) elseif style == "disabled" then Color3.fromRGB(176, 176, 176) else WHITE
	end
end

return Art
