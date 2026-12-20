-- Toast notifications: stack at the top centre, slide in, auto-dismiss.
--   Notifications.init()
--   Notifications.show(message, kind)   kind = "info" | "success" | "error"
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)

local Notifications = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local container: Frame? = nil
local counter = 0
local recent: { [string]: number } = {}
local MAX_TOASTS = 5

local KINDS = {
	info = { accent = Theme.Colors.skyDark, soft = Theme.Colors.sky, icon = "i", duration = 3.5 },
	success = { accent = Theme.Colors.leafDark, soft = Theme.Colors.leaf, icon = "+", duration = 3.2 },
	error = { accent = Theme.Colors.coralDark, soft = Theme.Colors.coral, icon = "!", duration = 4.5 },
}

function Notifications.init()
	if container then
		return
	end
	local _, root = C.screen("FV_Toasts", 50)
	local holder = C.frame({
		Name = "Toasts",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 14),
		Size = UDim2.new(0, 520, 0.6, 0),
		Parent = root,
	})
	Theme.list(holder, Enum.FillDirection.Vertical, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Top)
	container = holder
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
			end
		end
		Theme.tween(body, 0.25, { BackgroundTransparency = 1 })
	end
	task.delay(0.27, function()
		toast:Destroy()
	end)
end

function Notifications.show(message: string, kind: string?)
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

	local style = KINDS[kind or "info"] or KINDS.info
	counter += 1

	-- trim old toasts
	local existing = {}
	for _, child in holder:GetChildren() do
		if child:IsA("Frame") and not child:GetAttribute("Dismissing") then
			table.insert(existing, child)
		end
	end
	table.sort(existing, function(a, b)
		return a.LayoutOrder < b.LayoutOrder
	end)
	for i = 1, #existing - MAX_TOASTS + 1 do
		dismiss(existing[i])
	end

	local toast = C.frame({
		Name = "Toast",
		Size = UDim2.new(1, -40, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = counter,
	})
	local body = C.frame({
		Name = "Body",
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		BackgroundTransparency = 0.04,
		BackgroundColor3 = Colors.panel,
		Position = UDim2.fromOffset(0, -20),
		Parent = toast,
	})
	Theme.corner(body, 16)
	Theme.gradient(body, Colors.panelTop, Theme.tint(style.soft, 0.9))
	Theme.stroke(body, style.soft, 1.5, 0.35)
	Theme.padding(body, 10, 16, 10, 12)
	Theme.list(body, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)

	local badge = C.frame({
		Name = "Badge",
		Size = UDim2.fromOffset(28, 28),
		BackgroundTransparency = 0,
		BackgroundColor3 = style.accent,
		LayoutOrder = 1,
		Parent = body,
	})
	Theme.corner(badge, 999)
	Theme.stroke(badge, Theme.tint(style.soft, 0.5), 2, 0)
	C.label({
		Text = style.icon,
		FontFace = Fonts.numberHeavy,
		TextSize = 18,
		TextColor3 = Colors.white,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.fromScale(1, 1),
		Parent = badge,
	})
	C.label({
		Name = "Message",
		Text = message,
		FontFace = Fonts.bodyBold,
		TextSize = 17,
		TextColor3 = Colors.text,
		Size = UDim2.new(1, -40, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 2,
		Parent = body,
	})
	toast.Parent = holder
	Theme.tween(body, 0.35, { Position = UDim2.fromOffset(0, 0) }, Enum.EasingStyle.Back)

	task.delay(style.duration, function()
		if toast.Parent then
			dismiss(toast)
		end
	end)
end

return Notifications
