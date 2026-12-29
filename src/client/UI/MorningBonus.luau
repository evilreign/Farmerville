--!strict
-- The morning bonus in the corner of the screen, beside the coins: a sign with an early bird
-- and the seconds left, only there while the bonus lasts (Shared/DayCycle.luau). Pointing at
-- it, or tapping it, says what it does.
--   MorningBonus.mount(row, layoutOrder, root)   row: where the sign goes; root: where the words go
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local DayCycle = require(Shared.DayCycle)
local UIArt = require(Shared.Config.UIArt)

local Bubble = require(script.Parent.Bubble)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local Theme = require(script.Parent.Theme)
local Util = require(script.Parent.Parent.Util)

local MorningBonus = {}

MorningBonus.WORDS = string.format("The early bird gets the worm!\nYour animals make items %dx as fast\nfor the first minute of the morning.", DayCycle.MORNING_PACE)

local HEIGHT, ICON = 56, 46
local WORDS_SHOWN = 6 -- seconds, after a tap

function MorningBonus.mount(row: Instance, layoutOrder: number, root: Instance)
	local sign = C.make("TextButton", {
		Name = "MorningBonus",
		Text = "",
		AutoButtonColor = false,
		BorderSizePixel = 0,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, HEIGHT),
		LayoutOrder = layoutOrder,
		Visible = false,
		Parent = row,
	})
	Theme.woodSign(sign, 999)
	Theme.padding(sign, 0, 16, 0, 5)
	Theme.list(sign, Enum.FillDirection.Horizontal, 7, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local holder = C.frame({ Name = "Picture", Size = UDim2.fromOffset(ICON, ICON), LayoutOrder = 1, Parent = sign })
	C.icon(holder, UIArt.Icons.EarlyBird, "🐦", ICON / 2, ICON)
	local time = C.label({
		Name = "Time",
		Text = "",
		FontFace = Theme.Fonts.numberHeavy,
		TextSize = 20,
		TextColor3 = Theme.Colors.woodText,
		TextWrapped = false,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		LayoutOrder = 2,
		Parent = sign,
	})
	local words = Bubble.create({
		Name = "MorningWords",
		text = MorningBonus.WORDS,
		maxWidth = 330,
		Position = UDim2.fromOffset(DockLayout.LEFT, DockLayout.COINS_BOTTOM + DockLayout.COINS_GAP),
		ZIndex = 20,
		Visible = false,
		Parent = root,
	}).frame

	local pointedAt, tappedFor = false, 0
	local function show()
		words.Visible = sign.Visible and (pointedAt or tappedFor > 0)
	end
	-- A finger sends MouseEnter too, but not always MouseLeave.
	local function byTouch(): boolean
		return UserInputService:GetLastInputType() == Enum.UserInputType.Touch
	end
	sign.MouseEnter:Connect(function()
		pointedAt = not byTouch()
		show()
	end)
	sign.MouseLeave:Connect(function()
		pointedAt = false
		show()
	end)
	sign.Activated:Connect(function()
		if byTouch() then
			tappedFor = if tappedFor > 0 then 0 else WORDS_SHOWN
			show()
		end
	end)

	local function refresh()
		local left = DayCycle.morningLeft(DayCycle.now())
		sign.Visible = left > 0
		time.Text = Util.clock(left)
		if left <= 0 then
			pointedAt, tappedFor = false, 0
		end
		show()
	end
	local since = 0
	RunService.Heartbeat:Connect(function(dt: number)
		since += dt
		if since >= 0.25 then
			tappedFor = math.max(0, tappedFor - since)
			since = 0
			refresh()
		end
	end)
	refresh()
end

return MorningBonus
