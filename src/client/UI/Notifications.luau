-- Toast notifications: stack at the top centre, slide in, auto-dismiss.
-- Each one is a Bubble, so it is as wide as its message.
--   Notifications.init()
--   Notifications.show(message, kind)   kind = "info" | "success" | "error"
--   Notifications.item(name, count, build)   you got something: its picture, "+1" and its name.
--     build() returns its Model. More of the same while it is up add to its number.
--   Notifications.person(userId, message)   about another player, with the picture of their avatar
--   Notifications.setTop(top?)   starts them lower while something else is up there; nil: back
--   Notifications.pin(message, kind) -> { setText, remove }   one that stays, above the others
--   Notifications.place(frame)   puts a frame of your own there; its LayoutOrder says where
local LoadingScreen = require(game:GetService("ReplicatedStorage").Shared.LoadingScreen)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Bubble = require(script.Parent.Bubble)
local Viewport = require(script.Parent.Viewport)
local Util = require(script.Parent.Parent.Util)

local Notifications = {}

local container: Frame? = nil
local counter = 0
local recent: { [string]: number } = {}
local MAX_TOASTS = 5
local PICTURE = 60 -- pixels
local FACE = 48
local TOP = 14
local top = TOP

-- The items that are up now, by name.
type ItemToast = { toast: Frame, count: number, setText: (string) -> (), latest: number }
local items: { [string]: ItemToast } = {}

-- Seconds each kind stays up.
local KINDS = { info = 3.5, success = 3.2, error = 4.5 }
local PERSON = 6

function Notifications.init()
	if container then
		return
	end
	local _, root = C.screen("FV_Toasts", 50)
	local holder = C.frame({
		Name = "Toasts",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, top),
		Size = UDim2.new(0, 520, 0.6, 0),
		Parent = root,
	})
	Theme.list(holder, Enum.FillDirection.Vertical, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Top)
	container = holder
end

function Notifications.setTop(to: number?)
	top = to or TOP
	if container then
		container.Position = UDim2.new(0.5, 0, 0, top)
	end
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
			elseif d:IsA("ViewportFrame") then
				Theme.tween(d, 0.25, { ImageTransparency = 1 })
			elseif d:IsA("ImageLabel") and d.Name == "Face" then
				Theme.tween(d, 0.25, { ImageTransparency = 1, BackgroundTransparency = 1 })
			end
		end
		Theme.tween(body, 0.25, { BackgroundTransparency = 1 })
	end
	task.delay(0.27, function()
		toast:Destroy()
	end)
end

-- Puts a new bubble under the others. `look`: what Bubble.create takes.
local function post(look: { [string]: any }): (Frame, Bubble.Bubble)
	Notifications.init()
	local holder = container :: Frame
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
	look.Name, look.Position, look.Parent = "Body", UDim2.fromOffset(0, -20), toast
	local bubble = Bubble.create(look)
	toast.Parent = holder
	Theme.tween(bubble.frame, 0.35, { Position = UDim2.fromOffset(0, 0) }, Enum.EasingStyle.Back)
	return toast, bubble
end

function Notifications.show(message: string, kind: string?)
	if LoadingScreen.isShown() then
		-- Behind the loading screen nobody would see it.
		LoadingScreen.whenClear(function()
			Notifications.show(message, kind)
		end)
		return
	end
	message = tostring(message)
	-- swallow exact duplicates fired within a second (e.g. client + server both reporting)
	local now = os.clock()
	if recent[message] and now - recent[message] < 1 then
		return
	end
	recent[message] = now

	local toast = post({ text = message, kind = if KINDS[kind or ""] then kind else "info", icon = true })
	task.delay(KINDS[kind or "info"] or KINDS.info, function()
		if toast.Parent then
			dismiss(toast)
		end
	end)
end

function Notifications.person(userId: number, message: string)
	if LoadingScreen.isShown() then
		LoadingScreen.whenClear(function()
			Notifications.person(userId, message)
		end)
		return
	end
	local toast, bubble = post({ text = message, kind = "info" })
	local face = C.make("ImageLabel", {
		Name = "Face",
		Image = string.format("rbxthumb://type=AvatarHeadShot&id=%d&w=150&h=150", userId),
		BackgroundColor3 = Theme.Colors.paperInset,
		BorderSizePixel = 0,
		Size = UDim2.fromOffset(FACE, FACE),
		LayoutOrder = 1, -- before the text
		Parent = bubble.frame,
	})
	Theme.corner(face, 999)
	task.delay(PERSON, function()
		if toast.Parent then
			dismiss(toast)
		end
	end)
end

local function itemText(name: string, count: number): string
	return string.format("+%s %s", Util.commas(count), name)
end

function Notifications.item(name: string, count: number, build: () -> Model?)
	if LoadingScreen.isShown() then
		LoadingScreen.whenClear(function()
			Notifications.item(name, count, build)
		end)
		return
	end
	local up = items[name]
	if up and up.toast.Parent and not up.toast:GetAttribute("Dismissing") then
		up.count += count
		up.setText(itemText(name, up.count))
	else
		local toast, bubble = post({ text = itemText(name, count), kind = "success", textSize = 20 })
		-- It stands still, so it is drawn once and costs next to nothing.
		Viewport.create(bubble.frame, build, { Name = "Picture", Size = UDim2.fromOffset(PICTURE, PICTURE), LayoutOrder = 1, spin = false, yaw = 24, pitch = 16 })
		up = { toast = toast, count = count, setText = bubble.setText, latest = 0 }
		items[name] = up
	end
	local mine: ItemToast = up
	mine.latest += 1
	local latest = mine.latest
	task.delay(KINDS.success, function()
		if mine.latest ~= latest then
			return -- more came in, so it stays up longer
		end
		if items[name] == mine then
			items[name] = nil
		end
		if mine.toast.Parent then
			dismiss(mine.toast)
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
