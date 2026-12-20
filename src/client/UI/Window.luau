-- Modal window manager. One window is open at a time.
--   Window.open({ title, subtitle, accent, width, height, build = function(win) end, onClose })
--     win.content  (Frame)   the area to fill
--     win.maid     (Maid)    cleaned when the window closes
--     win.group    (string)  viewport group: previews in this window spin while it is open
--     win.close()
--   Window.close(), Window.current
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Viewport = require(script.Parent.Viewport)
local Maid = require(script.Parent.Parent.Maid)

local Window = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

Window.current = nil :: any

local screenRoot: Frame? = nil
local dim: TextButton? = nil
local serial = 0

function Window.init()
	if screenRoot then
		return
	end
	local _, root = C.screen("FV_Windows", 20, true)
	screenRoot = root
	local d = C.make("TextButton", {
		Name = "Dim",
		Text = "",
		AutoButtonColor = false,
		BackgroundColor3 = Color3.fromRGB(10, 7, 5),
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Size = UDim2.fromScale(1, 1),
		Visible = false,
		ZIndex = 0,
		Parent = root,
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
	local accent: Color3 = def.accent or Colors.gold
	local width = def.width or 1000
	local height = def.height or 640

	local holder, body = C.panel({
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 0.5, 18),
		Size = UDim2.new(0.94, 0, 0.92, 0),
		ZIndex = 5,
		shadowStrength = 1.6,
		shadowOffset = 10,
	})
	local constraint = Instance.new("UISizeConstraint")
	constraint.MaxSize = Vector2.new(width, height)
	constraint.MinSize = Vector2.new(math.min(560, width), math.min(360, height))
	constraint.Parent = holder
	local scale = Instance.new("UIScale")
	scale.Scale = 0.9
	scale.Parent = holder

	-- Header: a carved plank with the shop's accent colour band and brass rivets
	local header = C.frame({
		Name = "Header",
		Size = UDim2.new(1, 0, 0, 74),
		BackgroundTransparency = 0,
		BackgroundColor3 = Color3.new(1, 1, 1),
		ZIndex = 2,
		Parent = body,
	})
	Theme.corner(header, Theme.Radius.large)
	Theme.gradientSeq(header, {
		{ 0, Theme.shade(accent, 0.12) },
		{ 0.55, accent },
		{ 1, Theme.shade(accent, -0.35) },
	}, 90)
	-- square off the header's bottom corners
	local headerFill = C.frame({
		Name = "Fill",
		Size = UDim2.new(1, 0, 0, 16),
		Position = UDim2.new(0, 0, 1, -16),
		BackgroundTransparency = 0,
		BackgroundColor3 = Theme.shade(accent, -0.35),
		ZIndex = 2,
		Parent = header,
	})
	headerFill.BorderSizePixel = 0
	-- dark wood strip under the header with a brass line
	local trim = C.frame({
		Name = "Trim",
		Size = UDim2.new(1, 0, 0, 5),
		Position = UDim2.new(0, 0, 1, 0),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.gold,
		ZIndex = 3,
		Parent = header,
	})
	Theme.gradient(trim, Colors.goldBright, Colors.goldDark)
	-- rivets
	for i, x in { 14, -14 } do
		local rivet = C.frame({
			Name = "Rivet" .. i,
			Size = UDim2.fromOffset(8, 8),
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.new(if x > 0 then 0 else 1, x, 0, 14),
			BackgroundTransparency = 0,
			BackgroundColor3 = Colors.goldBright,
			ZIndex = 3,
			Parent = header,
		})
		Theme.corner(rivet, 999)
		Theme.stroke(rivet, Colors.goldDark, 1, 0)
	end

	local titleBlock = C.frame({
		Name = "TitleBlock",
		Position = UDim2.fromOffset(28, 8),
		Size = UDim2.new(1, -110, 1, -12),
		ZIndex = 3,
		Parent = header,
	})
	Theme.list(titleBlock, Enum.FillDirection.Vertical, 0, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local title = C.label({
		Name = "Title",
		Text = def.title or "",
		FontFace = Fonts.headingHeavy,
		TextSize = 30,
		TextColor3 = Colors.white,
		TextStrokeColor3 = Color3.fromRGB(30, 18, 10),
		TextStrokeTransparency = 0.55,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, 0, 0, 36),
		LayoutOrder = 1,
		ZIndex = 3,
		Parent = titleBlock,
	})
	local subtitle = C.label({
		Name = "Subtitle",
		Text = def.subtitle or "",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Color3.fromRGB(255, 244, 224),
		TextTransparency = 0.1,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, 0, 0, 20),
		LayoutOrder = 2,
		Visible = def.subtitle ~= nil,
		ZIndex = 3,
		Parent = titleBlock,
	})

	local content = C.frame({
		Name = "Content",
		Position = UDim2.fromOffset(18, 92),
		Size = UDim2.new(1, -36, 1, -108),
		ZIndex = 2,
		Parent = body,
	})

	local win = {
		id = serial,
		group = "window" .. serial,
		holder = holder,
		body = body,
		content = content,
		scale = scale,
		title = title,
		subtitle = subtitle,
		maid = Maid.new(),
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

	local close = C.closeButton(header, win.close)
	close.AnchorPoint = Vector2.new(1, 0.5)
	close.Position = UDim2.new(1, -18, 0.5, 0)
	close.ZIndex = 4

	holder.Parent = screenRoot
	Window.current = win
	Viewport.setGroupActive(win.group, true)

	if dim then
		dim.Visible = true
		Theme.tween(dim, 0.2, { BackgroundTransparency = 0.45 })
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
