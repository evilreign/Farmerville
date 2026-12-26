-- Modal window manager. One window is open at a time.
--   Window.open({ title, subtitle, accent, width, height, build = function(win) end, onClose })
--   Window.open({ name, bare = true, ... })   no header or margins: win.content is
--     the whole panel, and build adds its own title and close button. clear = true as well
--     leaves out the white panel behind it, for a board with its own shape
--   Window.open({ stall = { awning, figure }, ... })   a shop: drawn as a market stall
--     (Stall.luau), with the subtitle as the shopkeeper's words and your coins beside it
--     win.content  (Frame)   the area to fill
--     win.maid     (Maid)    cleaned when the window closes
--     win.group    (string)  viewport group: previews in this window spin while it is open
--     win.short    (boolean) a stall on a screen too low for it, such as a phone
--     win.close()
--   Window.close(), Window.current
--   Window.closeWhenFar(win, position)   for a stall's window: closes it when the player walks off
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Viewport = require(script.Parent.Viewport)
local Stall = require(script.Parent.Stall)
local Maid = require(script.Parent.Parent.Maid)
local Context = require(script.Parent.Parent.Context)

local Window = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

Window.current = nil :: any

local screenRoot: Frame? = nil -- windows (respects the top bar)
local dim: TextButton? = nil -- full-screen dim layer behind them
local serial = 0
local WINDOW_HEIGHT = 0.92 -- of the screen, at most

function Window.init()
	if screenRoot then
		return
	end
	-- The dim layer covers the whole screen; windows live in a second
	-- ScreenGui that keeps clear of the Roblox top bar on every device.
	local _, dimRoot = C.screen("FV_WindowDim", 20, true)
	local _, root = C.screen("FV_Windows", 21)
	screenRoot = root
	local d = C.make("TextButton", {
		Name = "Dim",
		Text = "",
		AutoButtonColor = false,
		BackgroundColor3 = Colors.dim,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Size = UDim2.fromScale(1, 1),
		Visible = false,
		ZIndex = 0,
		Parent = dimRoot,
	})
	-- tapping outside the window closes it
	d.Activated:Connect(function()
		Window.close()
	end)
	dim = d
end

function Window.close()
	local win = Window.current
	if not win then
		return
	end
	Window.current = nil
	win.closed = true
	Viewport.cancelGroup(win.group)
	local holder = win.holder :: Frame
	local scale = win.scale :: UIScale
	Theme.tween(scale, 0.16, { Scale = 0.9 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	Theme.tween(holder, 0.16, { Position = UDim2.new(0.5, 0, 0.5, 18) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	if dim then
		Theme.tween(dim, 0.18, { BackgroundTransparency = 1 })
		local thisDim = dim
		task.delay(0.18, function()
			if not Window.current then
				thisDim.Visible = false
			end
		end)
	end
	task.delay(0.17, function()
		win.maid:clean()
		holder:Destroy()
	end)
	if win.onClose then
		task.spawn(win.onClose)
	end
end

local WALK_AWAY = 40 -- studs
function Window.closeWhenFar(win: any, position: Vector3)
	win.maid:give(RunService.Heartbeat:Connect(function()
		local character = Context.player and Context.player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if root and (root.Position - position).Magnitude > WALK_AWAY then
			win.close()
		end
	end))
end

-- How tall a window can be on this screen.
local function roomFor(): number
	local root = screenRoot :: Frame
	local pixels = root.AbsoluteSize.Y
	if pixels < 1 then
		pixels = workspace.CurrentCamera.ViewportSize.Y -- not laid out yet
	end
	return pixels / C.currentScale * WINDOW_HEIGHT
end

function Window.isOpen(): boolean
	return Window.current ~= nil
end

function Window.open(def: { [string]: any })
	Window.init()
	if Window.current then
		-- swap instantly instead of animating both
		local old = Window.current
		Window.current = nil
		Viewport.cancelGroup(old.group)
		old.maid:clean()
		old.holder:Destroy()
		if old.onClose then
			task.spawn(old.onClose)
		end
	end
	serial += 1
	local accent: Color3 = def.accent or Colors.leaf
	local width = def.width or 1000
	local height = def.height or 640

	local holder, body = C.panel({
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 0.5, 18),
		Size = UDim2.fromScale(0.94, WINDOW_HEIGHT),
		ZIndex = 5,
		shadowStrength = 1.6,
		shadowOffset = 10,
	})
	local constraint = Instance.new("UISizeConstraint")
	constraint.MaxSize = Vector2.new(width, height)
	-- small enough for phones in landscape (the root is already UI-scaled)
	constraint.MinSize = Vector2.new(math.min(480, width), math.min(300, height))
	constraint.Parent = holder
	local scale = Instance.new("UIScale")
	scale.Scale = 0.9
	scale.Parent = holder

	local header: Frame? = nil
	local title: TextLabel? = nil
	local subtitle: TextLabel? = nil
	local maid = Maid.new()
	local group = "window" .. serial
	local contentTop, margin = 92, 18
	local short = def.stall ~= nil and roomFor() < height - 60
	if def.stall then
		local board = C.frame({ Name = "Board", Size = UDim2.fromScale(1, 1), Parent = body })
		title, subtitle, contentTop = Stall.dress(board, def, group, maid, width, short)
		header = board
		margin = 22
	elseif def.bare then
		contentTop, margin = 0, 0
		if def.clear then
			body.BackgroundTransparency = 1
			(body:FindFirstChildOfClass("UIStroke") :: UIStroke).Enabled = false
		end
	else
		-- Header: a soft wash of the shop's accent colour over the frosted panel,
		-- an accent badge, dark slate title text and a hairline underneath.
		header = C.frame({
			Name = "Header",
			Size = UDim2.new(1, 0, 0, 74),
			BackgroundTransparency = 0,
			BackgroundColor3 = Color3.new(1, 1, 1),
			ZIndex = 2,
			Parent = body,
		})
		Theme.corner(header, Theme.Radius.large)
		local wash = Theme.tint(accent, 0.8)
		Theme.gradientSeq(header, {
			{ 0, wash },
			{ 0.6, Theme.tint(accent, 0.9) },
			{ 1, Colors.panel },
		}, 0)
		-- square off the header's bottom corners
		local headerFill = C.frame({
			Name = "Fill",
			Size = UDim2.new(1, 0, 0, 18),
			Position = UDim2.new(0, 0, 1, -18),
			BackgroundTransparency = 0,
			BackgroundColor3 = Color3.new(1, 1, 1),
			ZIndex = 2,
			Parent = header,
		})
		Theme.gradientSeq(headerFill, {
			{ 0, wash },
			{ 0.6, Theme.tint(accent, 0.9) },
			{ 1, Colors.panel },
		}, 0)
		local hairline = C.frame({
			Name = "Hairline",
			Size = UDim2.new(1, 0, 0, 2),
			Position = UDim2.new(0, 0, 1, 0),
			BackgroundTransparency = 0.35,
			BackgroundColor3 = accent,
			ZIndex = 3,
			Parent = header,
		})
		local hairFade = Instance.new("UIGradient")
		hairFade.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0),
			NumberSequenceKeypoint.new(0.7, 0.4),
			NumberSequenceKeypoint.new(1, 1),
		})
		hairFade.Parent = hairline
		-- accent badge
		local badge = C.frame({
			Name = "Badge",
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.new(0, 20, 0.5, 0),
			Size = UDim2.fromOffset(10, 40),
			BackgroundTransparency = 0,
			BackgroundColor3 = accent,
			ZIndex = 3,
			Parent = header,
		})
		Theme.corner(badge, 999)
		Theme.gradient(badge, Theme.shade(accent, 0.2), Theme.shade(accent, -0.15))

		local titleBlock = C.frame({
			Name = "TitleBlock",
			Position = UDim2.fromOffset(42, 8),
			Size = UDim2.new(1, -110, 1, -12),
			ZIndex = 3,
			Parent = header,
		})
		Theme.list(titleBlock, Enum.FillDirection.Vertical, 0, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
		title = C.label({
			Name = "Title",
			Text = def.title or "",
			FontFace = Fonts.headingHeavy,
			TextSize = 26,
			TextColor3 = Colors.text,
			TextWrapped = false,
			TextTruncate = Enum.TextTruncate.AtEnd,
			Size = UDim2.new(1, 0, 0, 32),
			LayoutOrder = 1,
			ZIndex = 3,
			Parent = titleBlock,
		})
		subtitle = C.label({
			Name = "Subtitle",
			Text = def.subtitle or "",
			FontFace = Fonts.bodyBold,
			TextSize = 16,
			TextColor3 = Colors.textDim,
			TextWrapped = false,
			TextTruncate = Enum.TextTruncate.AtEnd,
			Size = UDim2.new(1, 0, 0, 20),
			LayoutOrder = 2,
			Visible = def.subtitle ~= nil,
			ZIndex = 3,
			Parent = titleBlock,
		})
	end

	local content = C.frame({
		Name = "Content",
		Position = UDim2.fromOffset(margin, contentTop),
		Size = UDim2.new(1, -margin * 2, 1, -contentTop - (if def.bare then 0 else 16)),
		ZIndex = 2,
		Parent = body,
	})

	local win = {
		id = serial,
		name = def.name or def.title,
		group = group,
		short = short,
		holder = holder,
		body = body,
		content = content,
		scale = scale,
		title = title,
		subtitle = subtitle,
		maid = maid,
		onClose = def.onClose,
		closed = false,
		close = nil :: any,
	}
	local myId = serial
	win.close = function()
		if Window.current and Window.current.id == myId then
			Window.close()
		end
	end

	if header then
		local close = C.closeButton(header, win.close, def.stall ~= nil)
		close.AnchorPoint = Vector2.new(1, 0.5)
		close.Position = if def.stall then UDim2.new(1, -14, 0, 28) else UDim2.new(1, -18, 0.5, 0)
		close.ZIndex = if def.stall then 5 else 4
	end

	C.freeMouse(holder)
	holder.Parent = screenRoot
	Window.current = win
	Viewport.setGroupActive(win.group, true)

	if dim then
		dim.Visible = true
		Theme.tween(dim, 0.2, { BackgroundTransparency = 0.62 })
	end
	Theme.tween(scale, 0.28, { Scale = 1 }, Enum.EasingStyle.Back)
	Theme.tween(holder, 0.22, { Position = UDim2.fromScale(0.5, 0.5) })

	if def.build then
		local ok, err = pcall(def.build, win)
		if not ok then
			warn("[Window] build error:", err)
		end
	end
	return win
end

return Window
