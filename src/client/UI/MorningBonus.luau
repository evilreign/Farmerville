--!strict
-- The morning bonus in the bottom right corner: a sign with an early bird and the seconds
-- left, only there while the bonus lasts (Shared/DayCycle.luau). Pointing at it, or tapping
-- it, says what it does. Those words lie over everything else on the screen.
-- Once each morning MorningShow.luau makes a party of it, as soon as there is room for that.
--   MorningBonus.start(mayShow, mayCelebrate, onCelebrate)
--       mayShow() -> boolean        is that corner free now?
--       mayCelebrate() -> boolean   and the middle of the screen? Without this there is no show
--       onCelebrate(on)             the show starts, and is over
--   MorningBonus.keepAbove(panel, bottom) -> stop
--       for a panel in the same corner: it stands `bottom` over the edge of the screen, and
--       above the sign while that is there. A computer only: on a touch screen they don't meet.
--   MorningBonus.standOn(top)       the buttons while you ride are in that corner too, up to `top`
--       over the edge: the sign goes above them. nil: they are gone
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TeleportService = game:GetService("TeleportService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local DayCycle = require(Shared.DayCycle)
local UIArt = require(Shared.Config.UIArt)

local Signal = require(script.Parent.Parent.Signal)
local Bubble = require(script.Parent.Bubble)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local MorningShow = require(script.Parent.MorningShow)
local Theme = require(script.Parent.Theme)
local Motion = require(script.Parent.Parent.Training.Motion)
local Util = require(script.Parent.Parent.Util)

local MorningBonus = {}

MorningBonus.WORDS = string.format("The early bird gets the worm!\nYour animals make items %dx as fast\nfor the first %d minutes of the morning.", DayCycle.MORNING_PACE, DayCycle.MORNING // 60)

local ICON = 46
local GAP = 8 -- from the sign to what is above it
local ORDER, WORDS_ORDER = 11, 55 -- the words: over the windows, the messages and the minigames
local WORDS_SHOWN = 6 -- seconds, after a tap
local WORTH_IT = 15 -- seconds the bonus must still last for the show
local SEEN = "FV_MorningSeen" -- the last day with a show. It goes along to another world

local shown, changed = false, Signal.new()
local under: number? = nil
local underChanged = Signal.new()

function MorningBonus.standOn(top: number?)
	if top ~= under then
		under = top
		underChanged:Fire()
	end
end

function MorningBonus.keepAbove(panel: GuiObject, bottom: number): () -> ()
	local x = panel.Position.X
	local function place()
		panel.Position = UDim2.new(x, UDim.new(1, -(if shown then math.max(bottom, DockLayout.CORNER_BOTTOM + DockLayout.CORNER_HEIGHT + GAP) else bottom)))
	end
	place()
	local connection = changed:Connect(place)
	return function()
		connection:Disconnect()
	end
end

local started = false

function MorningBonus.start(mayShow: () -> boolean, mayCelebrate: (() -> boolean)?, onCelebrate: ((on: boolean) -> ())?)
	if started then
		return
	end
	started = true
	local gui, root = C.screen("FV_MorningBonus", ORDER)
	local _, wordsRoot = C.screen("FV_MorningWords", WORDS_ORDER)
	local sign = C.make("TextButton", {
		Name = "MorningBonus",
		Text = "",
		AutoButtonColor = false,
		BorderSizePixel = 0,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, DockLayout.CORNER_HEIGHT),
		AnchorPoint = Vector2.new(1, 1),
		Visible = false,
		Parent = root,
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
		AnchorPoint = Vector2.new(1, 1),
		Visible = false,
		Parent = wordsRoot,
	}).frame

	local function arrange()
		local screen = gui.AbsoluteSize / C.currentScale
		if screen.Y <= 1 then
			return -- not laid out yet
		end
		local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
		local at = DockLayout.corner(touch, screen.X, screen.Y, C.currentScale)
		local bottom = if under then math.max(at.bottom, under + GAP) else at.bottom
		sign.Position = UDim2.new(1, -at.right, 1, -bottom)
		words.Position = UDim2.new(1, -at.right, 1, -bottom - DockLayout.CORNER_HEIGHT - GAP)
	end
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(arrange)
	root:GetPropertyChangedSignal("Size"):Connect(arrange) -- C.currentScale changed
	underChanged:Connect(arrange)
	arrange()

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

	local pop = C.make("UIScale", { Parent = sign })
	local stopShow: (() -> ())? = nil
	local function celebrate()
		TeleportService:SetTeleportSetting(SEEN, DayCycle.today())
		if onCelebrate then
			onCelebrate(true)
		end
		stopShow = MorningShow.play(sign, function(landed: boolean)
			stopShow = nil
			if onCelebrate then
				onCelebrate(false)
			end
			if landed and not Motion.isOff() then -- the bird lands in the sign
				pop.Scale = 1.35
				Theme.tween(pop, 0.5, { Scale = 1 }, Enum.EasingStyle.Back)
			end
		end)
	end

	local function refresh()
		local left = DayCycle.morningLeft(DayCycle.now())
		local on = left > 0 and mayShow()
		sign.Visible = on
		time.Text = Util.clock(left)
		if not on then
			pointedAt, tappedFor = false, 0
		end
		if on ~= shown then
			shown = on
			changed:Fire()
		end
		show()
		if stopShow then
			if not on then
				stopShow()
			end
		elseif on and left > WORTH_IT and mayCelebrate and mayCelebrate() and TeleportService:GetTeleportSetting(SEEN) ~= DayCycle.today() then
			celebrate()
		end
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
