-- Modal window manager. One window is open at a time.
--   Window.open({ title, subtitle, icon, emoji, signWidth, width, height, build = function(win) end, onClose })
--     a wooden board with the title on a sign (Components.board, which explains icon to signWidth)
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
--     keepOpen = true: a tap beside the window doesn't close it
--     foot = units: keeps this much free under the window (the inventory, for the numbered bar)
--   Window.close(), Window.current
--   Window.room()                       the largest a window can be on this screen, for a menu with
--                                       its own layout for phones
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

Window.current = nil :: any

local screenRoot: Frame? = nil -- windows (respects the top bar)
local dim: TextButton? = nil -- full-screen dim layer behind them
local serial = 0
local SUBTITLE_EDGE = 84 -- keeps it clear of the close button
local WINDOW_WIDTH, WINDOW_HEIGHT = 0.94, 0.92 -- of the screen, at most
local NARROW = 800 -- a window with less room than this is narrow: a phone held upright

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
		if Window.current and Window.current.keepOpen then
			return
		end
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
	Theme.tween(holder, 0.16, { Position = UDim2.new(0.5, 0, 0.5, 18 - win.lift) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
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

function Window.room(): Vector2
	Window.init()
	local pixels = (screenRoot :: Frame).AbsoluteSize
	if pixels.Y < 1 then
		pixels = workspace.CurrentCamera.ViewportSize -- not laid out yet
	end
	return Vector2.new(pixels.X * WINDOW_WIDTH, pixels.Y * WINDOW_HEIGHT) / C.currentScale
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
		old.closed = true
		Viewport.cancelGroup(old.group)
		old.maid:clean()
		old.holder:Destroy()
		if old.onClose then
			task.spawn(old.onClose)
		end
	end
	serial += 1
	local width = def.width or 1000
	local height = def.height or 640

	local room = Window.room()
	-- Up from the middle, as far as it takes to keep the foot free.
	local foot = def.foot or 0
	local lift = math.clamp(foot - (room.Y / WINDOW_HEIGHT - math.min(height, room.Y - foot)) / 2, 0, foot / 2)

	local holder, body = C.panel({
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 0.5, 18 - lift),
		Size = UDim2.new(WINDOW_WIDTH, 0, WINDOW_HEIGHT, -foot),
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

	local header: Frame? = nil -- of a stall; a board has its own close button
	local title: TextLabel? = nil
	local subtitle: TextLabel? = nil
	local maid = Maid.new()
	local group = "window" .. serial
	local contentTop, margin = 0, 0
	local contentBottom = 16
	-- Leaves out the white panel, for what has its own shape.
	local function plain()
		body.BackgroundTransparency = 1
		(body:FindFirstChildOfClass("UIStroke") :: UIStroke).Enabled = false
	end
	local short = def.stall ~= nil and room.Y < height - 60
	local win = {
		id = serial,
		name = def.name or def.title,
		group = group,
		short = short,
		narrow = room.X < NARROW,
		holder = holder,
		body = body,
		scale = scale,
		lift = lift,
		maid = maid,
		onClose = def.onClose,
		keepOpen = def.keepOpen == true,
		closed = false,
	} :: any
	local myId = serial
	win.close = function()
		if Window.current and Window.current.id == myId then
			Window.close()
		end
	end

	if def.stall then
		local board = C.frame({ Name = "Board", Size = UDim2.fromScale(1, 1), Parent = body })
		title, subtitle, contentTop = Stall.dress(board, def, group, maid, width, short)
		header = board
		margin = 22
	elseif def.bare then
		if def.clear then
			plain()
		end
	else
		-- A wooden board, with the title on its sign and the subtitle under that.
		plain()
		local board
		board, subtitle = C.board(body, { title = def.title or "", icon = def.icon, emoji = def.emoji, signWidth = def.signWidth, onClose = win.close })
		title = board:FindFirstChild("Text", true) :: TextLabel
		local line = subtitle :: TextLabel
		line.Text = def.subtitle or ""
		line.Size = UDim2.new(1, -SUBTITLE_EDGE * 2, 0, 24)
		line.TextScaled = true
		local limit = Instance.new("UITextSizeConstraint")
		limit.MaxTextSize = line.TextSize
		limit.Parent = line
		contentTop, margin, contentBottom = 88, C.BOARD_EDGE, 34
	end

	local content = C.frame({
		Name = "Content",
		Position = UDim2.fromOffset(margin, contentTop),
		Size = UDim2.new(1, -margin * 2, 1, -contentTop - (if def.bare then 0 else contentBottom)),
		ZIndex = 2,
		Parent = body,
	})

	win.content, win.title, win.subtitle = content, title, subtitle

	if header then
		local close = C.closeButton(header, win.close, true)
		close.AnchorPoint = Vector2.new(1, 0.5)
		close.Position = UDim2.new(1, -14, 0, 28)
		close.ZIndex = 5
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
	Theme.tween(holder, 0.22, { Position = UDim2.new(0.5, 0, 0.5, -lift) })

	if def.build then
		local ok, err = pcall(def.build, win)
		if not ok then
			warn("[Window] build error:", err)
		end
	end
	return win
end

return Window
