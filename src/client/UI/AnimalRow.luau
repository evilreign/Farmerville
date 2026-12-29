--!strict
-- A row of animals that get bigger from left to right, each with its name and a line under it
-- (the tutorial's note: what training is for, and what makes an animal special).
--   AnimalRow.draw(animals, parent) -> clear   fills `parent`; clear() takes it away
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Animals = require(ReplicatedStorage:WaitForChild("Shared").Animals)

local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)
local Viewport = require(script.Parent.Viewport)

local AnimalRow = {}

AnimalRow.HEIGHT = 158

export type Entry = { species: string, name: string, line: string, variant: string?, finish: string?, share: number? }

local GROUP = "tutorial"
local CELL, GAP = 150, 10
local PICTURE = 104
local SMALLEST = 0.62 -- the first one's share of the picture; the last one fills it

-- A line of text across a cell, smaller where the row is narrow.
function AnimalRow.words(cell: Instance, name: string, text: string, font: Font, size: number, color: Color3, top: number)
	local label = C.label({
		Name = name,
		Text = text,
		FontFace = font,
		TextSize = size,
		TextColor3 = color,
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = UDim2.fromOffset(0, top),
		Size = UDim2.new(1, 0, 0, 26),
		TextScaled = true,
		Parent = cell,
	})
	local largest = Instance.new("UITextSizeConstraint")
	largest.MaxTextSize = size
	largest.Parent = label
end

function AnimalRow.draw(animals: { Entry }, parent: Instance): () -> ()
	local holder = C.frame({ Name = "Animals", Size = UDim2.fromScale(1, 1), Parent = parent })
	Theme.list(holder, Enum.FillDirection.Horizontal, GAP, Enum.HorizontalAlignment.Center)
	Viewport.setGroupActive(GROUP, true)
	for i, animal in animals do
		local cell = C.frame({
			Name = animal.name,
			Size = UDim2.new(1 / #animals, -GAP, 1, 0),
			LayoutOrder = i,
			Parent = holder,
		})
		local limit = Instance.new("UISizeConstraint")
		limit.MaxSize = Vector2.new(CELL, AnimalRow.HEIGHT)
		limit.Parent = cell
		local area = C.frame({ Name = "Picture", Size = UDim2.new(1, 0, 0, PICTURE), Parent = cell })
		Viewport.backdrop(area, Theme.Colors.leaf)
		local share = if animal.share then animal.share elseif #animals > 1 then SMALLEST + (1 - SMALLEST) * (i - 1) / (#animals - 1) else 1
		Viewport.create(area, function()
			local variant = animal.variant or Animals.list(animal.species)[1]
			return if variant then Animals.build(variant, nil, animal.finish) else nil
		end, {
			group = GROUP,
			yaw = 55,
			pitch = 12,
			sway = 25,
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.fromScale(0.5, 1),
			Size = UDim2.fromScale(share, share),
		})
		AnimalRow.words(cell, "Name", animal.name, Theme.Fonts.bodyHeavy, 22, Theme.Colors.woodText, PICTURE + 2)
		AnimalRow.words(cell, "Line", animal.line, Theme.Fonts.bodyBold, 20, Theme.Colors.leafDeep, PICTURE + 27)
	end
	return function()
		Viewport.cancelGroup(GROUP)
		holder:Destroy()
	end
end

return AnimalRow
