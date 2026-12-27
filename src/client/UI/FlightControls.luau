-- On-screen flight buttons for touch devices: hold Up / Down, toggle Fast,
-- and Land. Shown only while flying on a touch screen; they sit along the
-- bottom edge, left of the jump button and clear of the thumbstick.
--   FlightControls.init()
--   FlightControls.setVisible(flying)
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Flight = require(script.Parent.Parent.Flight)

local FlightControls = {}

local frame: Frame? = nil
local fastApi: any = nil

local function isTouch(): boolean
	local ok, touch = pcall(function()
		return UserInputService.TouchEnabled
	end)
	return ok and touch == true
end

local function holdButton(parent: Instance, text: string, order: number, dir: number)
	local btn = C.button({
		Name = "Hold" .. order,
		text = text,
		style = "wood",
		Size = UDim2.fromOffset(72, 64),
		textSize = 24,
		radius = 18,
		LayoutOrder = order,
		Parent = parent,
	})
	local holding = 0
	btn.InputBegan:Connect(function(input)
		local t = input.UserInputType
		if t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1 then
			holding += 1
			Flight.setVertical(dir)
		end
	end)
	btn.InputEnded:Connect(function(input)
		local t = input.UserInputType
		if t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1 then
			holding = math.max(0, holding - 1)
			if holding == 0 then
				Flight.setVertical(0)
			end
		end
	end)
	return btn
end

function FlightControls.init()
	if frame then
		return
	end
	local _, root = C.screen("FV_FlightControls", 12)
	local row = C.frame({
		Name = "FlightControls",
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.new(1, -200, 1, -28),
		Size = UDim2.fromOffset(4 * 72 + 3 * 10, 64),
		Visible = false,
		Parent = root,
	})
	Theme.list(row, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Right, Enum.VerticalAlignment.Center)
	holdButton(row, "▲", 1, 1)
	holdButton(row, "▼", 2, -1)
	local _, fApi = C.button({
		Name = "Fast",
		text = "Fast",
		style = "wood",
		Size = UDim2.fromOffset(72, 64),
		font = Theme.Fonts.western,
		textSize = 17,
		radius = 18,
		LayoutOrder = 3,
		Parent = row,
		onClick = function()
			Flight.toggleFast()
		end,
	})
	fastApi = fApi
	C.button({
		Name = "Land",
		text = "Land",
		style = "woodOff",
		Size = UDim2.fromOffset(72, 64),
		font = Theme.Fonts.western,
		textSize = 17,
		radius = 18,
		LayoutOrder = 4,
		Parent = row,
		onClick = function()
			Flight.setEnabled(false)
		end,
	})
	frame = row
	Flight.Changed:Connect(function(_, fast)
		if fastApi then
			fastApi.setStyle(if fast then "woodOn" else "wood")
		end
	end)
end

function FlightControls.setVisible(flying: boolean)
	if frame then
		frame.Visible = flying and isTouch()
	end
	if not flying then
		Flight.setVertical(0)
	end
end

return FlightControls
