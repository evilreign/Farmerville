--!strict
-- A row of things to choose one of, each with its picture, what it does, and a button with its
-- price (the tutorial's note: which upgrade to buy first).
--   PickRow.draw(choices, onPick, parent) -> clear   fills `parent`; clear() takes it away
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Gear = require(ReplicatedStorage:WaitForChild("Shared").Models.Gear)

local AnimalRow = require(script.Parent.AnimalRow)
local C = require(script.Parent.Components)
local Faces = require(script.Parent.Parent.Training.Faces)
local Theme = require(script.Parent.Theme)
local Util = require(script.Parent.Parent.Util)
local Viewport = require(script.Parent.Viewport)

local PickRow = {}

local BUTTON = 52
PickRow.HEIGHT = AnimalRow.HEIGHT + 6 + BUTTON

-- id: a line of Config/Upgrades.luau that has a picture here; tier: the one to buy
export type Choice = { id: string, tier: number, name: string, line: string, price: number }

local GROUP = "tutorialPick"
local CELL, GAP = 170, 10
local PICTURE = 104
local FACES: { [string]: any } = { race = "speed", bull = "strength" } -- the rest is worn (Models/Gear.luau)

local function picture(choice: Choice, parent: Instance)
	-- Narrower where the row is.
	local props = { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0), Size = UDim2.new(1, -6, 0, PICTURE) }
	local kind = FACES[choice.id]
	local area: Frame
	if kind then
		area = Faces.portrait(parent, kind, choice.tier, props)
	else
		area = C.frame({ Name = "Gear", AnchorPoint = props.AnchorPoint, Position = props.Position, Size = props.Size, Parent = parent })
		Viewport.backdrop(area, Theme.Colors.leaf)
		local flat = choice.id == "lasso" -- from the side its loop can't be seen
		Viewport.create(area, function()
			return Gear.build(choice.id, choice.tier)
		end, { group = GROUP, yaw = if flat then 180 else 205, pitch = if flat then 12 else 24, sway = 30 })
	end
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(PICTURE, PICTURE)
	limit.Parent = area
end

function PickRow.draw(choices: { Choice }, onPick: (id: string) -> (), parent: Instance): () -> ()
	local holder = C.frame({ Name = "Choices", Size = UDim2.fromScale(1, 1), Parent = parent })
	Theme.list(holder, Enum.FillDirection.Horizontal, GAP, Enum.HorizontalAlignment.Center)
	Viewport.setGroupActive(GROUP, true)
	for i, choice in choices do
		local function pick()
			onPick(choice.id)
		end
		-- All of it can be pressed: children tap the picture.
		local cell = C.make("TextButton", {
			Name = "Pick_" .. choice.id,
			Text = "",
			AutoButtonColor = false,
			BackgroundTransparency = 1,
			Selectable = false,
			Size = UDim2.new(1 / #choices, -GAP, 1, 0),
			LayoutOrder = i,
			Parent = holder,
		})
		cell.Activated:Connect(pick)
		local limit = Instance.new("UISizeConstraint")
		limit.MaxSize = Vector2.new(CELL, PickRow.HEIGHT)
		limit.Parent = cell
		picture(choice, cell)
		AnimalRow.words(cell, "Name", choice.name, Theme.Fonts.bodyHeavy, 22, Theme.Colors.woodText, PICTURE + 2)
		AnimalRow.words(cell, "Line", choice.line, Theme.Fonts.bodyBold, 20, Theme.Colors.leafDeep, PICTURE + 27)
		local button = C.button({
			Name = "Pick",
			text = Util.compact(choice.price) .. " coins",
			style = "gold",
			textSize = 20,
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.fromScale(0.5, 1),
			Size = UDim2.new(1, 0, 0, BUTTON),
			Parent = cell,
			onClick = pick,
		})
		-- On a gamepad a button has to be the chosen one before A presses it.
		if i == 1 and string.find(UserInputService:GetLastInputType().Name, "^Gamepad") and GuiService.SelectedObject == nil then
			GuiService.SelectedObject = button
		end
	end
	return function()
		Viewport.cancelGroup(GROUP)
		holder:Destroy()
	end
end

return PickRow
