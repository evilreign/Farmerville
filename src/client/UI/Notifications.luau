-- Toast notifications: stack at the top centre, slide in, auto-dismiss.
-- Each one is a Bubble, so it is as wide as its message.
--   Notifications.init()
--   Notifications.show(message, kind)   kind = "info" | "success" | "error"
--   Notifications.setTop(top?)   starts them lower while something else is up there; nil: back
--   Notifications.setBase(top?)  the same for the buttons at the top of the screen, which are nearly always there (the HUD)
--   Notifications.pin(message, kind) -> { setText, remove }   one that stays, above the others
--   Notifications.place(frame)   puts a frame of your own there; its LayoutOrder says where
local LoadingScreen = require(game:GetService("ReplicatedStorage").Shared.LoadingScreen)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Bubble = require(script.Parent.Bubble)

local Notifications = {}

local container: Frame? = nil
local counter = 0
local recent: { [string]: number } = {}
local MAX_TOASTS = 5
local TOP = 14
local base = TOP
local lower: number? = nil -- setTop

-- Seconds each kind stays up.
local KINDS = { info = 3.5, success = 3.2, error = 4.5 }

function Notifications.init()
	if container then
		return
	end
	local _, root = C.screen("FV_Toasts", 50)
	local holder = C.frame({
		Name = "Toasts",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, lower or base),
		Size = UDim2.new(0, 520, 0.6, 0),
		Parent = root,
	})
	Theme.list(holder, Enum.FillDirection.Vertical, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Top)
	container = holder
end

local function stand()
	if container then
		container.Position = UDim2.new(0.5, 0, 0, lower or base)
	end
end

function Notifications.setTop(to: number?)
	lower = to
	stand()
end

function Notifications.setBase(to: number?)
	base = to or TOP
	stand()
end

local function dismiss(toast: Frame)
	if toast:GetAttribute("Dismissing") then
		return
	end
	toast:SetAttribute("Dismissing", true)
	local body = toast:FindFirstChild("Body") :: Frame?
	if body then
		Theme.tween(body, 0.25, { Position = UDim2.fromOffset(0, -16) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		for _, d in body:GetDescendants() do
			if d:IsA("TextLabel") then
				Theme.tween(d, 0.25, { TextTransparency = 1 })
			elseif d:IsA("UIStroke") then
				Theme.tween(d, 0.25, { Transparency = 1 })
			end
		end
		Theme.tween(body, 0.25, { BackgroundTransparency = 1 })
	end
	task.delay(0.27, function()
		toast:Destroy()
	end)
end

function Notifications.show(message: string, kind: string?)
	if LoadingScreen.isShown() then
		-- Behind the loading screen nobody would see it.
		LoadingScreen.whenClear(function()
			Notifications.show(message, kind)
		end)
		return
	end
	if not container then
		Notifications.init()
	end
	local holder = container :: Frame
	message = tostring(message)
	-- swallow exact duplicates fired within a second (e.g. client + server both reporting)
	local now = os.clock()
	if recent[message] and now - recent[message] < 1 then
		return
	end
	recent[message] = now

	counter += 1

	-- trim old toasts
	local existing = {}
	for _, child in holder:GetChildren() do
		if child:IsA("Frame") and child.Name == "Toast" and not child:GetAttribute("Dismissing") then
			table.insert(existing, child)
		end
	end
	table.sort(existing, function(a, b)
		return a.LayoutOrder < b.LayoutOrder
	end)
	for i = 1, #existing - MAX_TOASTS + 1 do
		dismiss(existing[i])
	end

	-- The list places the toast; the bubble slides within it.
	local toast = C.frame({
		Name = "Toast",
		Size = UDim2.new(),
		AutomaticSize = Enum.AutomaticSize.XY,
		LayoutOrder = counter,
	})
	local body = Bubble.create({
		Name = "Body",
		text = message,
		kind = if KINDS[kind or ""] then kind else "info",
		icon = true,
		Position = UDim2.fromOffset(0, -20),
		Parent = toast,
	}).frame
	toast.Parent = holder
	Theme.tween(body, 0.35, { Position = UDim2.fromOffset(0, 0) }, Enum.EasingStyle.Back)

	task.delay(KINDS[kind or "info"] or KINDS.info, function()
		if toast.Parent then
			dismiss(toast)
		end
	end)
end

function Notifications.pin(message: string, kind: string): { setText: (string) -> (), remove: () -> () }
	Notifications.init()
	local bubble = Bubble.create({ Name = "Pinned", text = message, kind = kind, icon = true, LayoutOrder = -1, Parent = container })
	return {
		setText = bubble.setText,
		remove = function()
			bubble.frame:Destroy()
		end,
	}
end

function Notifications.place(frame: Frame)
	Notifications.init()
	frame.Parent = container
end

return Notifications
