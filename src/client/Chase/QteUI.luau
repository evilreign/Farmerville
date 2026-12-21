--!strict
-- Chase QTE UI: the on-screen half of the wild animal chase (docs/CHASE.md).
-- The Controller drives it; this module only draws and reads input.
--
--   local ui = QteUI.new(playerGui)
--   ui:title(profile, chase, { speed = 10, strength = 10 })  -- intro title card (~2.4 s)
--   ui:prompt(key, window, onResult)  -- one key prompt; onResult(hit, "Perfect"|"Good"|nil, wrongKey)
--   ui:setProgress(hits, hitsNeeded, misses, missesAllowed, gap)  -- chase meter at the top
--   ui:finale(presses, window, onPress, onDone)  -- the Space-mash bar
--   ui:result(success, profile)  -- "CAUGHT!" / "IT GOT AWAY..." (~2.5 s)
--   ui:hint(text?)  -- small caption at the bottom (nil hides)
--   ui.timeScale  -- decorative animations only; timing windows always run in real time
--   ui:destroy()  -- removes everything and unbinds input (idempotent)
--
-- Layout (virtual 1280 x 760 px, scaled to the viewport by a UIScale):
--   * chase meter: top centre (over the top letterbox bar): player badge vs animal
--     badge on a track, hit pips (diamonds) below left, lives (hearts) below right.
--   * key prompt: lower centre, jittered a little per prompt (more on touch, where
--     the prompt is the tap target). A chunky key cap (keyboard), a coloured
--     face button (gamepad) or a big TAP button (touch) inside a radial timer ring
--     that drains clockwise; gold while a hit still counts as Perfect, white after,
--     red in the last 25%. An approach ring shrinks onto the cap.
--   * finale: "SMASH!" header, SPACE cap / A button / TAP button, a draining timer
--     band and a 20-notch bar that heats white -> gold -> orange.
--   * title card and result: big slammed text in the middle.
--
-- Input: ContextActionService at High+100 priority for every prompt key, its
-- gamepad button, Space and ButtonA, always sunk while the UI is alive so the
-- keys don't walk / jump / open menus (F is both a QTE key and a game hotkey).
-- Only key-down events count, so holding a key never repeats.
-- The ScreenGui sits at DisplayOrder 60, above the cinematic letterbox (55).

local ContextActionService = game:GetService("ContextActionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local ChaseShared = Shared:WaitForChild("Chase")
local AnimalStats = require(ChaseShared:WaitForChild("AnimalStats"))
local Config = require(ChaseShared:WaitForChild("Config"))
local Difficulty = require(ChaseShared:WaitForChild("Difficulty"))
local Theme = require(script.Parent.Parent:WaitForChild("UI"):WaitForChild("Theme"))

local Colors = Theme.Colors
local Fonts = Theme.Fonts

local QteUI = {}

export type PlayerStats = { speed: number, strength: number }
export type Ui = {
	timeScale: number,
	title: (self: Ui, profile: AnimalStats.Profile, chase: Difficulty.Chase, playerStats: PlayerStats) -> (),
	prompt: (self: Ui, key: Enum.KeyCode, window: number, onResult: (hit: boolean, quality: string?, wrongKey: boolean) -> ()) -> (),
	setProgress: (self: Ui, hits: number, hitsNeeded: number, misses: number, missesAllowed: number, gap: number) -> (),
	finale: (
		self: Ui,
		presses: number,
		window: number,
		onPress: (count: number) -> (),
		onDone: (success: boolean, count: number, timeUsed: number) -> ()
	) -> (),
	result: (self: Ui, success: boolean, profile: AnimalStats.Profile) -> (),
	hint: (self: Ui, text: string?) -> (),
	destroy: (self: Ui) -> (),
}

type Mode = "keyboard" | "gamepad" | "touch"
type Updater = (dt: number, now: number) -> boolean

---------------------------------------------------------------------------
-- Look
---------------------------------------------------------------------------
local VIRTUAL_W, VIRTUAL_H = 1280, 760
local ACTION = "FV_ChaseQTE"
local PRIORITY = Enum.ContextActionPriority.High.Value + 100

local INK = Color3.fromRGB(20, 24, 32) -- chunky outlines
local MISS_RED = Color3.fromRGB(232, 64, 48)
local HEAT_ORANGE = Color3.fromRGB(255, 124, 36)
local MUTED = Color3.fromRGB(196, 204, 214)

local PAD_STYLE: { [Enum.KeyCode]: { text: string, color: Color3, shoulder: boolean } } = {
	[Enum.KeyCode.ButtonA] = { text = "A", color = Color3.fromRGB(92, 184, 66), shoulder = false },
	[Enum.KeyCode.ButtonB] = { text = "B", color = Color3.fromRGB(226, 70, 58), shoulder = false },
	[Enum.KeyCode.ButtonX] = { text = "X", color = Color3.fromRGB(52, 130, 232), shoulder = false },
	[Enum.KeyCode.ButtonY] = { text = "Y", color = Color3.fromRGB(240, 188, 36), shoulder = false },
	[Enum.KeyCode.ButtonL1] = { text = "LB", color = Color3.fromRGB(74, 84, 100), shoulder = true },
	[Enum.KeyCode.ButtonR1] = { text = "RB", color = Color3.fromRGB(74, 84, 100), shoulder = true },
	[Enum.KeyCode.ButtonL2] = { text = "LT", color = Color3.fromRGB(74, 84, 100), shoulder = true },
	[Enum.KeyCode.ButtonR2] = { text = "RT", color = Color3.fromRGB(74, 84, 100), shoulder = true },
}

local SPECIES_ICON: { [string]: string } = { Horse = "🐎", Cow = "🐄" }
local PLAYER_ICON = "🤠"

local DIFFICULTY_COLOR: { [string]: Color3 } = {
	Easy = Colors.leaf,
	Fair = Colors.sky,
	Hard = Color3.fromRGB(255, 160, 48),
	Brutal = MISS_RED,
}

-- Every prompt key, its gamepad button, and the finale keys.
local POOL_KEYS: { [Enum.KeyCode]: boolean } = {}
local BOUND_KEYS: { Enum.KeyCode } = {}
do
	local function add(k: Enum.KeyCode)
		if not table.find(BOUND_KEYS, k) then
			table.insert(BOUND_KEYS, k)
		end
	end
	for _, pool in Config.KEY_POOLS do
		for _, k in pool do
			POOL_KEYS[k] = true
			add(k)
			local pad = Config.GAMEPAD[k]
			if pad then
				POOL_KEYS[pad] = true
				add(pad)
			end
		end
	end
	add(Config.FINALE_KEY)
	add(Config.FINALE_GAMEPAD)
end

---------------------------------------------------------------------------
-- Small builders
---------------------------------------------------------------------------
local function new(className: string, props: { [string]: any }, parent: Instance?): any
	local inst = Instance.new(className :: any)
	for k, v in props do
		(inst :: any)[k] = v
	end
	if parent then
		inst.Parent = parent
	end
	return inst
end

local function frame(props: { [string]: any }, parent: Instance?): Frame
	if props.BackgroundTransparency == nil then
		props.BackgroundTransparency = 1
	end
	props.BorderSizePixel = 0
	return new("Frame", props, parent)
end

local function label(props: { [string]: any }, parent: Instance?): TextLabel
	props.BackgroundTransparency = 1
	props.BorderSizePixel = 0
	if props.FontFace == nil then
		props.FontFace = Fonts.headingHeavy
	end
	if props.TextColor3 == nil then
		props.TextColor3 = Colors.white
	end
	return new("TextLabel", props, parent)
end

local function round(inst: Instance, radius: number?)
	Theme.corner(inst, radius or 999)
end

local function outline(inst: Instance, color: Color3?, thickness: number?, transparency: number?): UIStroke
	return Theme.stroke(inst, color or INK, thickness or 4, transparency or 0)
end

local function textOutline(inst: Instance, thickness: number?, color: Color3?): UIStroke
	return Theme.textStroke(inst, color or INK, thickness or 4, 0)
end

local function uiScale(parent: Instance, s: number?): UIScale
	return new("UIScale", { Scale = s or 1 }, parent)
end

local function tween(inst: Instance, t: number, props: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	return Theme.tween(inst, t, props, style, dir)
end

local CENTER = UDim2.fromScale(0.5, 0.5)
local MID = Vector2.new(0.5, 0.5)

local function disc(parent: Instance, size: number, color: Color3, transparency: number, z: number): Frame
	local f = frame({
		AnchorPoint = MID,
		Position = CENTER,
		Size = UDim2.fromOffset(size, size),
		BackgroundColor3 = color,
		BackgroundTransparency = transparency,
		ZIndex = z,
	}, parent)
	round(f)
	return f
end

local function goldText(inst: Instance)
	Theme.gradientSeq(inst, { { 0, Colors.goldBright }, { 0.5, Colors.gold }, { 1, Colors.goldDark } }, 90)
end

-- Heat colour of the finale bar: white -> gold -> orange.
local function heat(f: number): Color3
	if f < 0.5 then
		return Colors.white:Lerp(Colors.gold, f * 2)
	end
	return Colors.gold:Lerp(HEAT_ORANGE, (f - 0.5) * 2)
end

-- Radial timer: a disc split into two clipped halves whose hard-edged gradients
-- rotate, so the visible arc runs clockwise from the top. set(p) shows p * 360°.
type Radial = { holder: Frame, set: (p: number, color: Color3) -> () }
local function radial(parent: Instance, size: number, z: number): Radial
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(size, size), ZIndex = z }, parent)
	local hardEdge = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0),
		NumberSequenceKeypoint.new(0.5, 0),
		NumberSequenceKeypoint.new(0.501, 1),
		NumberSequenceKeypoint.new(1, 1),
	})
	local discs: { Frame } = {}
	local grads: { UIGradient } = {}
	for side = 0, 1 do
		local clip = frame({
			Position = UDim2.fromScale(side * 0.5, 0),
			Size = UDim2.fromScale(0.5, 1),
			ClipsDescendants = true,
			ZIndex = z,
		}, holder)
		local d = frame({
			Position = UDim2.fromScale(-side, 0),
			Size = UDim2.fromScale(2, 1),
			BackgroundColor3 = Colors.white,
			BackgroundTransparency = 0,
			ZIndex = z,
		}, clip)
		round(d)
		local g = new("UIGradient", { Transparency = hardEdge }, d)
		discs[side + 1] = d
		grads[side + 1] = g
	end
	local function set(p: number, color: Color3)
		local a = math.clamp(p, 0, 1) * 360
		grads[1].Rotation = math.clamp(a, 180, 360) -- left half: 180..360°
		grads[2].Rotation = math.clamp(a, 0, 180) -- right half: 0..180°
		discs[1].BackgroundColor3 = color
		discs[2].BackgroundColor3 = color
	end
	set(1, Colors.white)
	return { holder = holder, set = set }
end

-- A chunky key cap (keyboard), face/shoulder button (gamepad) or TAP button (touch).
type Cap = { holder: Frame, face: Frame, label: TextLabel, grad: UIGradient, scale: UIScale, press: () -> () }
local function makeCap(parent: Instance, key: Enum.KeyCode, mode: Mode, w: number, h: number, z: number): Cap
	local text: string
	local isRound = false
	local top: Color3, bottom: Color3, side: Color3
	local textColor = INK
	local textStrokeColor: Color3? = nil
	local radius = math.floor(math.min(w, h) * 0.2)

	if mode == "touch" then
		text = "TAP"
		isRound = true
		top, bottom, side = Color3.fromRGB(132, 206, 110), Colors.leafDark, Colors.leafDeep
		textColor = Colors.white
		textStrokeColor = Color3.fromRGB(28, 72, 28)
	elseif mode == "gamepad" then
		local pad = if key == Config.FINALE_KEY then Config.FINALE_GAMEPAD else (Config.GAMEPAD[key] or key)
		local style = PAD_STYLE[pad]
		text = if style then style.text else pad.Name
		local base = if style then style.color else Color3.fromRGB(74, 84, 100)
		isRound = not (style and style.shoulder)
		top, bottom, side = Theme.shade(base, 0.28), base, Theme.shade(base, -0.5)
		textColor = Colors.white
		textStrokeColor = INK
		if not isRound then
			radius = math.floor(h * 0.32)
		end
	else
		text = if key == Enum.KeyCode.Space then "SPACE" else key.Name
		top, bottom, side = Colors.white, Color3.fromRGB(214, 222, 212), Color3.fromRGB(66, 76, 90)
	end

	local depth = math.max(6, math.floor(h * 0.1))
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(w, h + depth), ZIndex = z }, parent)
	local scale = uiScale(holder)

	local base = frame({
		Position = UDim2.fromOffset(0, depth),
		Size = UDim2.fromOffset(w, h),
		BackgroundColor3 = side,
		BackgroundTransparency = 0,
		ZIndex = z,
	}, holder)
	round(base, if isRound then 999 else radius)
	outline(base, INK, 4)

	local face = frame({
		Size = UDim2.fromOffset(w, h),
		BackgroundColor3 = Colors.white,
		BackgroundTransparency = 0,
		ZIndex = z + 1,
	}, holder)
	round(face, if isRound then 999 else radius)
	local grad = Theme.gradient(face, top, bottom)
	outline(face, INK, 4)

	-- inner bevel (the dished top of a key) and a soft sheen
	local bevel = frame({
		AnchorPoint = MID,
		Position = CENTER,
		Size = UDim2.new(1, -18, 1, -18),
		ZIndex = z + 1,
	}, face)
	round(bevel, if isRound then 999 else math.max(4, radius - 6))
	outline(bevel, if mode == "keyboard" then Colors.lineStrong else Colors.white, 2, if mode == "keyboard" then 0.2 else 0.55)
	local sheen = frame({
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 7),
		Size = UDim2.new(1, -26, 0.34, 0),
		BackgroundColor3 = Colors.white,
		BackgroundTransparency = if mode == "keyboard" then 0.35 else 0.62,
		ZIndex = z + 1,
	}, face)
	round(sheen, if isRound then 999 else math.max(4, radius - 8))

	local textSize = math.floor(math.min(h * 0.54, (w - 20) / (#text * 0.72)))
	local lbl = label({
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextSize = textSize,
		TextColor3 = textColor,
		ZIndex = z + 3,
	}, face)
	if textStrokeColor then
		textOutline(lbl, 3, textStrokeColor)
	end

	local function press()
		face.Position = UDim2.fromOffset(0, depth * 0.85)
		tween(face, 0.14, { Position = UDim2.fromOffset(0, 0) }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		scale.Scale = 0.88
		tween(scale, 0.18, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	end

	return { holder = holder, face = face, label = lbl, grad = grad, scale = scale, press = press }
end

---------------------------------------------------------------------------
-- QteUI.new
---------------------------------------------------------------------------
function QteUI.new(playerGui: PlayerGui): Ui
	local destroyed = false
	local connections: { RBXScriptConnection } = {}
	local updaters: { Updater } = {}
	local rng = Random.new()
	local uiRef: Ui? = nil
	local decoT = 0 -- decorative clock (advances by dt * timeScale)
	local currentProfile: AnimalStats.Profile? = nil

	---------------------------------------------------------------- screen
	local gui: ScreenGui = new("ScreenGui", {
		Name = "FV_ChaseQTE",
		ResetOnSpawn = false,
		IgnoreGuiInset = true,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		DisplayOrder = 60,
	})
	local root = frame({ Name = "Root", AnchorPoint = MID, Position = CENTER, Size = UDim2.fromScale(1, 1) }, gui)
	local rootScale = uiScale(root)
	local promptLayer = frame({ Name = "Prompts", Size = UDim2.fromScale(1, 1), ZIndex = 10 }, root)
	local fxLayer = frame({ Name = "Fx", Size = UDim2.fromScale(1, 1), ZIndex = 80 }, root)

	local cameraConn: RBXScriptConnection? = nil
	local function updateScale()
		local cam = Workspace.CurrentCamera
		local vp = if cam then cam.ViewportSize else Vector2.new(VIRTUAL_W, VIRTUAL_H)
		if vp.X <= 1 or vp.Y <= 1 then
			return
		end
		local s = math.clamp(math.min(vp.X / VIRTUAL_W, vp.Y / VIRTUAL_H), 0.5, 1.4)
		rootScale.Scale = s
		root.Size = UDim2.fromScale(1 / s, 1 / s)
	end
	local function watchCamera()
		if cameraConn then
			cameraConn:Disconnect()
			cameraConn = nil
		end
		local cam = Workspace.CurrentCamera
		if cam then
			cameraConn = cam:GetPropertyChangedSignal("ViewportSize"):Connect(updateScale)
		end
		updateScale()
	end
	table.insert(connections, Workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watchCamera))
	watchCamera()
	gui.Parent = playerGui

	---------------------------------------------------------------- input mode
	local mode: Mode = "keyboard"
	local function modeFor(t: Enum.UserInputType): Mode?
		if t == Enum.UserInputType.Touch then
			return "touch" :: Mode
		elseif string.sub(t.Name, 1, 7) == "Gamepad" then
			return "gamepad" :: Mode
		elseif t == Enum.UserInputType.Keyboard or string.sub(t.Name, 1, 5) == "Mouse" then
			return "keyboard" :: Mode
		end
		return nil
	end
	do
		local m = modeFor(UserInputService:GetLastInputType())
		if m then
			mode = m
		elseif UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled then
			mode = "touch" :: Mode
		elseif UserInputService.GamepadEnabled and not UserInputService.KeyboardEnabled then
			mode = "gamepad" :: Mode
		end
	end
	table.insert(
		connections,
		UserInputService.LastInputTypeChanged:Connect(function(t: Enum.UserInputType)
			local m = modeFor(t)
			if m then
				mode = m
			end
		end)
	)

	---------------------------------------------------------------- frame loop
	local function every(fn: Updater)
		table.insert(updaters, fn)
	end
	table.insert(
		connections,
		RunService.RenderStepped:Connect(function(dt: number)
			if destroyed then
				return
			end
			local ts = if uiRef then uiRef.timeScale else 1
			decoT += dt * ts
			local now = os.clock()
			for i = #updaters, 1, -1 do
				local fn = updaters[i]
				local ok, keep = pcall(fn, dt, now)
				if not ok then
					warn("[QteUI] " .. tostring(keep))
				end
				if not ok or not keep then
					local at = table.find(updaters, fn)
					if at then
						table.remove(updaters, at)
					end
				end
			end
		end)
	)

	local function after(t: number, fn: () -> ())
		task.delay(t, function()
			if not destroyed then
				fn()
			end
		end)
	end

	local function kill(inst: Instance, t: number)
		task.delay(t, function()
			inst:Destroy()
		end)
	end

	local function safeCall(fn: any, ...: any)
		task.spawn(fn, ...)
	end

	---------------------------------------------------------------- effects
	local function shake(obj: GuiObject, base: UDim2, mag: number, dur: number)
		local t0 = os.clock()
		every(function(_dt, now)
			if not obj.Parent then
				return false
			end
			local k = (now - t0) / dur
			if k >= 1 then
				obj.Position = base
				return false
			end
			local m = mag * (1 - k) ^ 2
			obj.Position = base + UDim2.fromOffset(rng:NextNumber(-m, m), rng:NextNumber(-m, m))
			return true
		end)
	end

	-- Streaks flying out from `pos` (root coordinates).
	local function burst(pos: UDim2, color: Color3, count: number, dist: number, len: number, thick: number?)
		local th = thick or 6
		for i = 1, count do
			local a = (i / count) * math.pi * 2 + rng:NextNumber(-0.25, 0.25)
			local d = dist * rng:NextNumber(0.7, 1.25)
			local s = frame({
				AnchorPoint = MID,
				Position = pos + UDim2.fromOffset(math.cos(a) * d * 0.18, math.sin(a) * d * 0.18),
				Size = UDim2.fromOffset(len, th),
				Rotation = math.deg(a),
				BackgroundColor3 = color,
				BackgroundTransparency = 0,
				ZIndex = 82,
			}, fxLayer)
			round(s)
			tween(s, 0.45, {
				Position = pos + UDim2.fromOffset(math.cos(a) * d, math.sin(a) * d),
				Size = UDim2.fromOffset(math.max(4, len * 0.2), 2),
				BackgroundTransparency = 1,
			}, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			kill(s, 0.5)
		end
	end

	-- An expanding outline ring.
	local function shockRing(pos: UDim2, from: number, to: number, color: Color3, thick: number, t: number)
		local r = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(from, from), ZIndex = 81 }, fxLayer)
		round(r)
		local s = outline(r, color, thick, 0)
		tween(r, t, { Size = UDim2.fromOffset(to, to) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		tween(s, t, { Transparency = 1, Thickness = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		kill(r, t + 0.05)
	end

	-- Little square confetti that pops out and falls.
	local CONFETTI = { Colors.gold, Colors.goldBright, Colors.white, Colors.leaf, Colors.sky, Colors.coral }
	local function confetti(pos: UDim2, count: number, spread: number)
		for _ = 1, count do
			local c = CONFETTI[rng:NextInteger(1, #CONFETTI)]
			local sz = rng:NextInteger(8, 16)
			local p = frame({
				AnchorPoint = MID,
				Position = pos,
				Size = UDim2.fromOffset(sz, math.floor(sz * 0.6)),
				Rotation = rng:NextNumber(0, 360),
				BackgroundColor3 = c,
				BackgroundTransparency = 0,
				ZIndex = 83,
			}, fxLayer)
			Theme.corner(p, 2)
			local a = rng:NextNumber(-math.pi, 0) -- upwards half
			local d = rng:NextNumber(0.35, 1) * spread
			local mid = pos + UDim2.fromOffset(math.cos(a) * d, math.sin(a) * d * 0.7)
			tween(p, 0.5, { Position = mid, Rotation = p.Rotation + rng:NextNumber(-200, 200) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			local fall = rng:NextNumber(1.1, 1.7)
			after(0.5, function()
				tween(p, fall, {
					Position = mid + UDim2.fromOffset(rng:NextNumber(-60, 60), rng:NextNumber(260, 420)),
					Rotation = p.Rotation + rng:NextNumber(-360, 360),
					BackgroundTransparency = 1,
				}, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end)
			kill(p, 0.55 + fall)
		end
	end

	-- "PERFECT!" / "GOOD" / "MISS" callouts.
	local function popText(text: string, kind: string, pos: UDim2, sub: string?)
		local size = if kind == "perfect" then 68 elseif kind == "good" then 54 else 60
		local holder = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(420, 120), ZIndex = 85 }, fxLayer)
		local sc = uiScale(holder, 0.3)
		local lbl = label({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0.5, -12),
			Size = UDim2.fromOffset(420, size + 10),
			Text = text,
			TextSize = size,
			Rotation = rng:NextNumber(-7, 7),
			ZIndex = 86,
		}, holder)
		local st = textOutline(lbl, 5)
		if kind == "perfect" then
			goldText(lbl)
		elseif kind == "good" then
			Theme.gradient(lbl, Color3.fromRGB(214, 250, 196), Colors.leaf)
		else
			Theme.gradient(lbl, Color3.fromRGB(255, 160, 140), MISS_RED)
		end
		local subLbl: TextLabel? = nil
		if sub then
			local sl = label({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0.5, size * 0.5 + 6),
				Size = UDim2.fromOffset(420, 26),
				Text = sub,
				TextSize = 22,
				FontFace = Fonts.heading,
				ZIndex = 86,
			}, holder)
			textOutline(sl, 3)
			subLbl = sl
		end
		tween(sc, 0.16, { Scale = 1.15 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		after(0.16, function()
			tween(sc, 0.12, { Scale = 1 })
		end)
		if kind == "miss" then
			shake(holder, pos, 10, 0.3)
			after(0.32, function()
				tween(holder, 0.5, { Position = pos + UDim2.fromOffset(0, 50) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end)
		else
			tween(holder, 0.8, { Position = pos + UDim2.fromOffset(0, -46) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		end
		after(0.5, function()
			tween(lbl, 0.3, { TextTransparency = 1 })
			tween(st, 0.3, { Transparency = 1 })
			local sl = subLbl
			if sl then
				tween(sl, 0.3, { TextTransparency = 1 })
				local s2 = sl:FindFirstChildOfClass("UIStroke")
				if s2 then
					tween(s2, 0.3, { Transparency = 1 })
				end
			end
		end)
		kill(holder, 0.9)
	end

	---------------------------------------------------------------- hint
	local hintLabel = label({
		Name = "Hint",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -20),
		Size = UDim2.fromOffset(900, 30),
		FontFace = Fonts.bodyBold,
		TextSize = 22,
		Text = "",
		TextTransparency = 1,
		ZIndex = 90,
	}, root)
	local hintStroke = textOutline(hintLabel, 2.5)
	hintStroke.Transparency = 1

	local function hint(_self: Ui, text: string?)
		if destroyed then
			return
		end
		if text and text ~= "" then
			hintLabel.Text = text
			hintLabel.Position = UDim2.new(0.5, 0, 1, -10)
			tween(hintLabel, 0.2, { TextTransparency = 0, Position = UDim2.new(0.5, 0, 1, -20) })
			tween(hintStroke, 0.2, { Transparency = 0.1 })
		else
			tween(hintLabel, 0.2, { TextTransparency = 1 })
			tween(hintStroke, 0.2, { Transparency = 1 })
		end
	end

	---------------------------------------------------------------- title card
	local titleGroup: CanvasGroup? = nil

	local function title(_self: Ui, profile: AnimalStats.Profile, chase: Difficulty.Chase, playerStats: PlayerStats)
		if destroyed then
			return
		end
		currentProfile = profile
		if titleGroup then
			titleGroup:Destroy()
		end
		local basePos = UDim2.fromScale(0.5, 0.42)
		local g: CanvasGroup = new("CanvasGroup", {
			Name = "Title",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(1060, 480),
			BackgroundTransparency = 1,
			ZIndex = 30,
		}, root)
		titleGroup = g
		local edgeFade = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.1, 0),
			NumberSequenceKeypoint.new(0.9, 0),
			NumberSequenceKeypoint.new(1, 1),
		})

		-- banner: dark slanted band with gold rails, slides in from the left
		local banner = frame({
			AnchorPoint = MID,
			Position = UDim2.new(-0.6, 0, 0, 124),
			Size = UDim2.fromOffset(1000, 140),
			BackgroundColor3 = INK,
			BackgroundTransparency = 0.12,
			Rotation = -3,
			ZIndex = 31,
		}, g)
		new("UIGradient", { Transparency = edgeFade }, banner)
		for _, y in { 0, 1 } do
			local rail = frame({
				AnchorPoint = Vector2.new(0.5, y),
				Position = UDim2.new(0.5, 0, y, if y == 0 then -2 else 2),
				Size = UDim2.new(1, 0, 0, 5),
				BackgroundColor3 = Colors.gold,
				BackgroundTransparency = 0,
				ZIndex = 32,
			}, banner)
			new("UIGradient", { Transparency = edgeFade }, rail)
		end
		local kicker = label({
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, 8),
			Size = UDim2.fromOffset(600, 22),
			Text = "WILD ENCOUNTER",
			TextSize = 18,
			FontFace = Fonts.heading,
			TextColor3 = Colors.goldBright,
			ZIndex = 33,
		}, banner)
		tween(banner, 0.3, { Position = UDim2.new(0.5, 0, 0, 124) }, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)

		-- name: slammed in from huge
		local name = label({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 132),
			Size = UDim2.fromOffset(900, 100),
			Text = string.upper(profile.cinematic.displayName),
			TextScaled = true,
			TextTransparency = 1,
			Rotation = -3,
			ZIndex = 34,
		}, g)
		new("UITextSizeConstraint", { MaxTextSize = 92, MinTextSize = 24 }, name)
		Theme.gradientSeq(name, { { 0, Colors.white }, { 0.55, Colors.white }, { 1, Colors.goldBright } }, 90)
		local nameStroke = textOutline(name, 5)
		nameStroke.Transparency = 1
		local nameScale = uiScale(name, 2.6)
		after(0.12, function()
			tween(name, 0.08, { TextTransparency = 0 })
			tween(nameStroke, 0.08, { Transparency = 0 })
			tween(nameScale, 0.22, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		end)
		after(0.3, function()
			-- impact: flash, shake, streaks
			local flash = frame({
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromScale(1, 1),
				BackgroundColor3 = Colors.white,
				BackgroundTransparency = 0.25,
				ZIndex = 33,
			}, banner)
			new("UIGradient", { Transparency = edgeFade }, flash)
			tween(flash, 0.3, { BackgroundTransparency = 1 })
			kill(flash, 0.35)
			shake(g, basePos, 12, 0.28)
			local at = basePos + UDim2.fromOffset(0, -240 + 132)
			burst(at, Colors.white, 12, 520, 60, 5)
			burst(at, Colors.gold, 8, 380, 40, 4)
		end)

		-- tagline
		local tagline = label({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 228),
			Size = UDim2.fromOffset(800, 32),
			Text = profile.cinematic.tagline,
			TextSize = 26,
			FontFace = Fonts.bodyHeavy,
			TextTransparency = 1,
			ZIndex = 34,
		}, g)
		local tagStroke = textOutline(tagline, 2.5)
		tagStroke.Transparency = 1
		after(0.42, function()
			tagline.Position = UDim2.new(0.5, 0, 0, 240)
			tween(tagline, 0.25, { TextTransparency = 0, Position = UDim2.new(0.5, 0, 0, 228) })
			tween(tagStroke, 0.25, { Transparency = 0 })
		end)

		-- difficulty stamp
		local diffColor = DIFFICULTY_COLOR[chase.label] or Colors.gold
		local stamp = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 380, 0, 62),
			Size = UDim2.fromOffset(160, 70),
			BackgroundColor3 = INK,
			BackgroundTransparency = 0.05,
			Rotation = 9,
			Visible = false,
			ZIndex = 40,
		}, g)
		Theme.corner(stamp, 12)
		outline(stamp, diffColor, 4)
		local stampScale = uiScale(stamp, 3)
		label({
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, 5),
			Size = UDim2.new(1, 0, 0, 14),
			Text = "DIFFICULTY",
			TextSize = 13,
			FontFace = Fonts.heading,
			TextColor3 = Theme.shade(diffColor, 0.35),
			ZIndex = 41,
		}, stamp)
		label({
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -6),
			Size = UDim2.new(1, -10, 0, 38),
			Text = string.upper(chase.label),
			TextSize = 36,
			TextColor3 = diffColor,
			ZIndex = 41,
		}, stamp)
		after(0.9, function()
			stamp.Visible = true
			tween(stampScale, 0.2, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			after(0.16, function()
				shake(g, basePos, 7, 0.2)
				burst(basePos + UDim2.fromOffset(380, -240 + 62), diffColor, 8, 140, 26, 4)
			end)
		end)

		-- stats panel: speed and strength, you vs it
		local panel = frame({
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, 286),
			Size = UDim2.fromOffset(620, 150),
			BackgroundColor3 = INK,
			BackgroundTransparency = 0.25,
			Visible = false,
			ZIndex = 34,
		}, g)
		Theme.corner(panel, 16)
		outline(panel, Colors.white, 1.5, 0.7)
		local panelScale = uiScale(panel, 0.85)
		local speciesTag = string.upper(string.sub(profile.species, 1, 6))
		local fills: { { bar: Frame, f: number } } = {}
		local pills: { Frame } = {}
		local function row(y: number, title_: string, you: number, it: number, better: string, worse: string)
			local r = frame({ Position = UDim2.fromOffset(0, y), Size = UDim2.new(1, 0, 0, 62), ZIndex = 35 }, panel)
			label({
				Position = UDim2.fromOffset(20, 0),
				Size = UDim2.fromOffset(130, 62),
				Text = title_,
				TextSize = 20,
				FontFace = Fonts.heading,
				TextXAlignment = Enum.TextXAlignment.Left,
				ZIndex = 36,
			}, r)
			local top = math.max(you, it, 0.1) * 1.12
			for i, entry in { { "YOU", you, Colors.sky }, { speciesTag, it, Colors.coral } } do
				local tag, value, color = entry[1] :: string, entry[2] :: number, entry[3] :: Color3
				local ly = 8 + (i - 1) * 24
				label({
					Position = UDim2.fromOffset(150, ly),
					Size = UDim2.fromOffset(62, 20),
					Text = tag,
					TextSize = 13,
					FontFace = Fonts.heading,
					TextColor3 = Theme.shade(color, 0.3),
					TextXAlignment = Enum.TextXAlignment.Left,
					ZIndex = 36,
				}, r)
				local track = frame({
					Position = UDim2.fromOffset(214, ly + 4),
					Size = UDim2.fromOffset(190, 12),
					BackgroundColor3 = Colors.white,
					BackgroundTransparency = 0.85,
					ZIndex = 36,
				}, r)
				round(track)
				local fill = frame({
					Size = UDim2.fromScale(0, 1),
					BackgroundColor3 = color,
					BackgroundTransparency = 0,
					ZIndex = 37,
				}, track)
				round(fill)
				Theme.gradient(fill, Theme.shade(color, 0.35), color)
				table.insert(fills, { bar = fill, f = math.clamp(value / top, 0.04, 1) })
				label({
					Position = UDim2.fromOffset(410, ly),
					Size = UDim2.fromOffset(40, 20),
					Text = tostring(math.floor(value + 0.5)),
					TextSize = 16,
					FontFace = Fonts.numberHeavy,
					TextXAlignment = Enum.TextXAlignment.Left,
					ZIndex = 36,
				}, r)
			end
			local ratio = you / math.max(it, 0.1)
			local word, color
			if ratio >= 1.05 then
				word, color = better .. " ▲", Colors.leafDark
			elseif ratio <= 1 / 1.05 then
				word, color = worse .. " ▼", Colors.coralDark
			else
				word, color = "EVEN", Colors.skyDark
			end
			local pill = frame({
				AnchorPoint = Vector2.new(1, 0.5),
				Position = UDim2.new(1, -16, 0.5, 0),
				Size = UDim2.fromOffset(136, 36),
				BackgroundColor3 = color,
				BackgroundTransparency = 0,
				Visible = false,
				ZIndex = 36,
			}, r)
			round(pill)
			outline(pill, INK, 2.5)
			uiScale(pill, 1.8)
			label({
				Size = UDim2.fromScale(1, 1),
				Text = word,
				TextSize = 17,
				FontFace = Fonts.heading,
				ZIndex = 37,
			}, pill)
			table.insert(pills, pill)
		end
		row(10, "SPEED", playerStats.speed, profile.speed, "FASTER", "SLOWER")
		row(78, "STRENGTH", playerStats.strength, profile.strength, "STRONGER", "WEAKER")
		local div = frame({
			Position = UDim2.fromOffset(18, 74),
			Size = UDim2.new(1, -36, 0, 1),
			BackgroundColor3 = Colors.white,
			BackgroundTransparency = 0.8,
			ZIndex = 35,
		}, panel)
		div.Name = "Divider"

		after(0.5, function()
			panel.Visible = true
			panel.Position = UDim2.new(0.5, 0, 0, 306)
			tween(panel, 0.28, { Position = UDim2.new(0.5, 0, 0, 286) }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			tween(panelScale, 0.28, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			for i, entry in fills do
				after(0.08 * i, function()
					tween(entry.bar, 0.45, { Size = UDim2.fromScale(entry.f, 1) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
				end)
			end
			for i, pill in pills do
				after(0.35 + 0.12 * i, function()
					pill.Visible = true
					local s = pill:FindFirstChildOfClass("UIScale")
					if s then
						tween(s, 0.2, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
					end
				end)
			end
		end)

		-- out
		after(2.05, function()
			if g.Parent then
				tween(g, 0.35, { GroupTransparency = 1, Position = basePos + UDim2.fromOffset(0, -28) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end
		end)
		after(2.4, function()
			g:Destroy()
			if titleGroup == g then
				titleGroup = nil
			end
		end)
		kicker.Name = "Kicker"
	end

	---------------------------------------------------------------- key prompt
	type ActivePrompt = { press: (key: Enum.KeyCode) -> (), cancel: (notify: boolean) -> () }
	local activePrompt: ActivePrompt? = nil

	local function prompt(_self: Ui, key: Enum.KeyCode, window: number, onResult: (boolean, string?, boolean) -> ())
		if destroyed then
			return
		end
		local old = activePrompt
		if old then
			old.cancel(true)
		end
		local m: Mode = mode
		window = math.max(window, 0.05)
		local spreadX, spreadY = if m == "touch" then 230 else 110, if m == "touch" then 70 else 34
		local basePos = UDim2.new(0.5, rng:NextNumber(-spreadX, spreadX), 0.66, rng:NextNumber(-spreadY, spreadY))
		local size = 270

		local group: CanvasGroup = new("CanvasGroup", {
			Name = "Prompt",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(size, size),
			BackgroundTransparency = 1,
			GroupTransparency = 1,
			ZIndex = 10,
		}, promptLayer)
		local gScale = uiScale(group, 0.25)
		tween(gScale, 0.24, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		tween(group, 0.1, { GroupTransparency = 0 })

		disc(group, 182, INK, 0.5, 1) -- soft backdrop
		local ring = radial(group, 172, 2)
		local inner = disc(group, 146, INK, 0.1, 3)
		-- gold tick where Perfect ends
		local perfectAngle = math.rad((1 - Config.PERFECT_FRACTION) * 360)
		local tick = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, math.sin(perfectAngle) * 79, 0.5, -math.cos(perfectAngle) * 79),
			Size = UDim2.fromOffset(16, 16),
			BackgroundColor3 = Colors.goldBright,
			BackgroundTransparency = 0,
			ZIndex = 4,
		}, group)
		round(tick)
		outline(tick, INK, 2.5)
		-- approach ring
		local approach = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(size - 8, size - 8), ZIndex = 5 }, group)
		round(approach)
		local approachStroke = outline(approach, Colors.white, 5, 0.15)

		local capSize = if m == "touch" then 124 else 108
		local cap = makeCap(group, key, m, capSize, capSize, 6)
		cap.holder.Position = UDim2.new(0.5, 0, 0.5, -4)

		local t0 = os.clock()
		local done = false

		local function finishVisual(hit: boolean, quality: string?, wrong: boolean, cancelled: boolean)
			approach.Visible = false
			if cancelled then
				tween(group, 0.12, { GroupTransparency = 1 })
				kill(group, 0.15)
				return
			end
			local textPos = basePos + UDim2.fromOffset(0, -150)
			if hit then
				local perfect = quality == "Perfect"
				local accent = if perfect then Colors.gold else Colors.leaf
				cap.grad.Color = ColorSequence.new(Theme.shade(accent, 0.45), accent)
				cap.label.TextColor3 = INK
				ring.set(1, accent)
				cap.press()
				tween(gScale, 0.3, { Scale = 1.45 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
				after(0.06, function()
					tween(group, 0.24, { GroupTransparency = 1 })
				end)
				burst(basePos, accent, if perfect then 14 else 9, if perfect then 230 else 170, if perfect then 46 else 32, 7)
				if perfect then
					burst(basePos, Colors.white, 8, 150, 24, 4)
				end
				shockRing(basePos, 150, if perfect then 420 else 300, accent, 8, 0.4)
				popText(if perfect then "PERFECT!" else "GOOD", if perfect then "perfect" else "good", textPos)
				kill(group, 0.4)
			else
				cap.grad.Color = ColorSequence.new(Color3.fromRGB(255, 120, 100), MISS_RED)
				cap.label.TextColor3 = Colors.white
				ring.holder.Visible = false
				inner.BackgroundColor3 = Color3.fromRGB(70, 14, 10)
				-- cracks across the cap
				for _, c in { { -0.12, -0.05, 64, 38 }, { 0.14, 0.12, 50, -52 }, { 0.02, 0.24, 34, 12 } } do
					local crack = frame({
						AnchorPoint = MID,
						Position = UDim2.fromScale(0.5 + c[1], 0.5 + c[2]),
						Size = UDim2.fromOffset(c[3], 4),
						Rotation = c[4],
						BackgroundColor3 = INK,
						BackgroundTransparency = 0,
						ZIndex = 10,
					}, cap.face)
					round(crack)
				end
				shake(group, basePos, 14, 0.32)
				after(0.32, function()
					tween(group, 0.35, { Position = basePos + UDim2.fromOffset(0, 46), GroupTransparency = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
					tween(gScale, 0.35, { Scale = 0.8 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				end)
				shockRing(basePos, 160, 240, MISS_RED, 6, 0.3)
				popText("MISS", "miss", textPos, if wrong then "WRONG KEY" else "TOO SLOW")
				kill(group, 0.75)
			end
		end

		local this: ActivePrompt
		local function resolve(hit: boolean, quality: string?, wrong: boolean, notify: boolean?)
			if done then
				return
			end
			done = true
			if activePrompt == this then
				activePrompt = nil
			end
			if notify ~= false then
				safeCall(onResult, hit, quality, wrong)
			end
			if not destroyed then
				finishVisual(hit, quality, wrong, notify == false)
			end
		end

		local function press(k: Enum.KeyCode)
			if done then
				return
			end
			if k == key or k == Config.GAMEPAD[key] then
				local quality = if os.clock() - t0 <= window * Config.PERFECT_FRACTION then "Perfect" else "Good"
				resolve(true, quality, false)
			elseif POOL_KEYS[k] then
				resolve(false, nil, true)
			end
		end

		this = {
			press = press,
			cancel = function(notify: boolean)
				-- replaced by a newer prompt: a timeout (notify) or silently dropped
				resolve(false, nil, false, notify)
			end,
		}
		activePrompt = this

		if m == "touch" then
			local btn: TextButton = new("TextButton", {
				Name = "Tap",
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromOffset(190, 190),
				BackgroundTransparency = 1,
				Text = "",
				AutoButtonColor = false,
				ZIndex = 20,
			}, group)
			btn.InputBegan:Connect(function(input: InputObject)
				local t = input.UserInputType
				if t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1 then
					press(key)
				end
			end)
		end

		every(function(_dt, now)
			if done or destroyed then
				return false
			end
			local p = 1 - (now - t0) / window
			if p <= 0 then
				resolve(false, nil, false)
				return false
			end
			local color
			if p > 1 - Config.PERFECT_FRACTION then
				color = Colors.gold
			elseif p > 0.25 then
				color = Colors.white
			else
				color = Colors.white:Lerp(MISS_RED, 0.6 + 0.4 * math.sin(now * 40))
			end
			ring.set(p, color)
			local s = 154 + (size - 8 - 154) * p
			approach.Size = UDim2.fromOffset(s, s)
			approachStroke.Color = color
			approachStroke.Transparency = 0.15 + 0.5 * (1 - p)
			if p < 0.25 then
				cap.scale.Scale = 1 + 0.05 * math.abs(math.sin(now * 22))
				inner.BackgroundColor3 = INK:Lerp(MISS_RED, 0.35 * (1 - p / 0.25))
			end
			return true
		end)
	end

	---------------------------------------------------------------- chase meter
	type Meter = {
		holder: Frame,
		track: Frame,
		player: Frame,
		animal: Frame,
		rope: Frame,
		ropeGrad: UIGradient,
		pips: { Frame },
		lives: { Frame },
		hitsNeeded: number,
		missesAllowed: number,
		shownGap: number,
		targetGap: number,
		hits: number,
		misses: number,
	}
	local meter: Meter? = nil

	local function badge(parent: Instance, size: number, color: Color3, icon: string, z: number): Frame
		local b = frame({
			AnchorPoint = MID,
			Size = UDim2.fromOffset(size, size),
			BackgroundColor3 = color,
			BackgroundTransparency = 0,
			ZIndex = z,
		}, parent)
		round(b)
		Theme.gradient(b, Theme.shade(color, 0.3), color)
		outline(b, INK, 3)
		label({
			Size = UDim2.fromScale(1, 1),
			Text = icon,
			TextSize = math.floor(size * 0.58),
			FontFace = Fonts.body,
			ZIndex = z + 1,
		}, b)
		return b
	end

	local function buildMeter(hitsNeeded: number, missesAllowed: number): Meter
		local old = meter
		if old then
			old.holder:Destroy()
		end
		local holder = frame({
			Name = "ChaseMeter",
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, -90),
			Size = UDim2.fromOffset(660, 96),
			ZIndex = 20,
		}, root)
		tween(holder, 0.35, { Position = UDim2.new(0.5, 0, 0, 14) }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)

		local track = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 30),
			Size = UDim2.fromOffset(560, 16),
			BackgroundColor3 = INK,
			BackgroundTransparency = 0.2,
			ZIndex = 21,
		}, holder)
		round(track)
		outline(track, Colors.white, 2, 0.35)
		local danger = frame({
			Size = UDim2.new(0.18, 0, 1, 0),
			BackgroundColor3 = MISS_RED,
			BackgroundTransparency = 0.35,
			ZIndex = 22,
		}, track)
		round(danger)
		new("UIGradient", {
			Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.7, 0.4), NumberSequenceKeypoint.new(1, 1) }),
		}, danger)
		local rope = frame({
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.fromScale(0, 0.5),
			Size = UDim2.new(1, 0, 0, 8),
			BackgroundColor3 = Colors.white,
			BackgroundTransparency = 0,
			ZIndex = 23,
		}, track)
		round(rope)
		local ropeGrad = Theme.gradient(rope, HEAT_ORANGE, Colors.goldBright, 0)

		local species = if currentProfile then currentProfile.species else ""
		local animal = badge(track, 52, Colors.woodAccent, SPECIES_ICON[species] or "🐾", 26)
		animal.Position = UDim2.fromScale(1, 0.5)
		local player = badge(track, 44, Colors.sky, PLAYER_ICON, 24)
		player.Position = UDim2.fromScale(0, 0.5)

		-- hit pips (left) and lives (right)
		local pipRow = frame({ Position = UDim2.fromOffset(52, 58), Size = UDim2.fromOffset(330, 28), ZIndex = 21 }, holder)
		Theme.list(pipRow, Enum.FillDirection.Horizontal, 9, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
		local pips: { Frame } = {}
		for i = 1, hitsNeeded do
			local slot = frame({ Size = UDim2.fromOffset(20, 28), LayoutOrder = i, ZIndex = 21 }, pipRow)
			local pip = frame({
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromOffset(15, 15),
				Rotation = 45,
				BackgroundColor3 = INK,
				BackgroundTransparency = 0.35,
				ZIndex = 22,
			}, slot)
			Theme.corner(pip, 3)
			outline(pip, Colors.white, 2, 0.4)
			uiScale(pip)
			table.insert(pips, pip)
		end
		local lifeRow = frame({
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.new(1, -52, 0, 58),
			Size = UDim2.fromOffset(260, 28),
			ZIndex = 21,
		}, holder)
		Theme.list(lifeRow, Enum.FillDirection.Horizontal, 7, Enum.HorizontalAlignment.Right, Enum.VerticalAlignment.Center)
		local lives: { Frame } = {}
		for i = 1, missesAllowed + 1 do
			local life = frame({
				Size = UDim2.fromOffset(30, 26),
				BackgroundColor3 = Colors.coral,
				BackgroundTransparency = 0,
				LayoutOrder = i,
				ZIndex = 22,
			}, lifeRow)
			Theme.corner(life, 8)
			Theme.gradient(life, Theme.shade(Colors.coral, 0.3), Colors.coralDark)
			outline(life, INK, 2.5)
			uiScale(life)
			label({ Size = UDim2.fromScale(1, 1), Text = "♥", TextSize = 18, FontFace = Fonts.bodyHeavy, ZIndex = 23 }, life)
			table.insert(lives, life)
		end

		local mtr: Meter = {
			holder = holder,
			track = track,
			player = player,
			animal = animal,
			rope = rope,
			ropeGrad = ropeGrad,
			pips = pips,
			lives = lives,
			hitsNeeded = hitsNeeded,
			missesAllowed = missesAllowed,
			shownGap = 0.75,
			targetGap = 0.75,
			hits = 0,
			misses = 0,
		}
		every(function(dt, now)
			if meter ~= mtr or not holder.Parent then
				return false
			end
			mtr.shownGap += (mtr.targetGap - mtr.shownGap) * (1 - math.exp(-dt * 7))
			local x = (1 - mtr.shownGap) * 0.86
			local bobP = math.abs(math.sin(decoT * 13)) * -4
			local bobA = math.abs(math.sin(decoT * 11 + 1.3)) * -4
			player.Position = UDim2.new(x, 0, 0.5, bobP)
			animal.Position = UDim2.new(1, 0, 0.5, bobA)
			rope.Position = UDim2.fromScale(x, 0.5)
			rope.Size = UDim2.new(1 - x, 0, 0, 8)
			if mtr.shownGap > 0.82 then
				local k = 0.5 + 0.5 * math.sin(now * 16)
				rope.BackgroundColor3 = Colors.white:Lerp(MISS_RED, k)
			else
				rope.BackgroundColor3 = Colors.white
			end
			return true
		end)
		meter = mtr
		return mtr
	end

	local function setProgress(_self: Ui, hits: number, hitsNeeded: number, misses: number, missesAllowed: number, gap: number)
		if destroyed then
			return
		end
		local mtr = meter
		if not mtr or mtr.hitsNeeded ~= hitsNeeded or mtr.missesAllowed ~= missesAllowed then
			mtr = buildMeter(hitsNeeded, missesAllowed)
		end
		assert(mtr)
		mtr.targetGap = math.clamp(gap, 0, 1)
		for i, pip in mtr.pips do
			local lit = i <= hits
			local wasLit = i <= mtr.hits
			if lit and not wasLit then
				pip.BackgroundColor3 = Colors.gold
				pip.BackgroundTransparency = 0
				local st = pip:FindFirstChildOfClass("UIStroke")
				if st then
					st.Color = INK
					st.Transparency = 0
				end
				local s = pip:FindFirstChildOfClass("UIScale")
				if s then
					s.Scale = 2
					tween(s, 0.3, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				end
			elseif not lit and wasLit then
				pip.BackgroundColor3 = INK
				pip.BackgroundTransparency = 0.35
			end
		end
		local total = #mtr.lives
		for i, life in mtr.lives do
			local lost = i > total - misses
			local wasLost = i > total - mtr.misses
			if lost and not wasLost then
				-- crack: flash white, pop, then go grey with a split
				life.BackgroundColor3 = Colors.white
				local grad = life:FindFirstChildOfClass("UIGradient")
				if grad then
					grad.Enabled = false
				end
				local s = life:FindFirstChildOfClass("UIScale")
				if s then
					s.Scale = 1.6
					tween(s, 0.25, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				end
				after(0.08, function()
					tween(life, 0.25, { BackgroundColor3 = Color3.fromRGB(70, 76, 88), Rotation = -14 })
					local heart = life:FindFirstChildOfClass("TextLabel")
					if heart then
						tween(heart, 0.25, { TextTransparency = 0.6 })
					end
					local crack = frame({
						AnchorPoint = MID,
						Position = CENTER,
						Size = UDim2.new(0, 4, 1, 4),
						Rotation = 18,
						BackgroundColor3 = INK,
						BackgroundTransparency = 0,
						ZIndex = 25,
					}, life)
					crack.Name = "Crack"
				end)
				shake(mtr.holder, UDim2.new(0.5, 0, 0, 14), 8, 0.3)
			end
		end
		mtr.hits = hits
		mtr.misses = misses
	end

	---------------------------------------------------------------- finale
	type ActiveFinale = { press: (key: Enum.KeyCode) -> (), cancel: () -> () }
	local activeFinale: ActiveFinale? = nil

	local function finale(_self: Ui, presses: number, window: number, onPress: (number) -> (), onDone: (boolean, number, number) -> ())
		if destroyed then
			return
		end
		local old = activeFinale
		if old then
			old.cancel()
		end
		local oldPrompt = activePrompt
		if oldPrompt then
			oldPrompt.cancel(false)
		end
		presses = math.max(1, math.floor(presses))
		window = math.max(0.1, window)
		local m: Mode = mode
		local basePos = UDim2.fromScale(0.5, 0.62)
		local W, H = 780, 410

		local g: CanvasGroup = new("CanvasGroup", {
			Name = "Finale",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(W, H),
			BackgroundTransparency = 1,
			ZIndex = 40,
		}, root)
		local gScale = uiScale(g, 0.4)
		tween(gScale, 0.3, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)

		local header = label({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 44),
			Size = UDim2.fromOffset(640, 84),
			Text = if m == "touch" then "TAP FAST!" else "SMASH!",
			TextSize = if m == "touch" then 64 else 76,
			Rotation = -3,
			ZIndex = 42,
		}, g)
		goldText(header)
		textOutline(header, 5)
		local headerScale = uiScale(header)

		-- key cap / button
		local capY = if m == "touch" then 172 else 166
		local cap = if m == "keyboard"
			then makeCap(g, Config.FINALE_KEY, m, 280, 84, 44)
			elseif m == "gamepad" then makeCap(g, Config.FINALE_KEY, m, 108, 108, 44)
			else makeCap(g, Config.FINALE_KEY, m, 164, 164, 44)
		cap.holder.Position = UDim2.new(0.5, 0, 0, capY)

		-- timer band, labels, bar
		local barW, barH, barY = 680, 48, 330
		local timeLabel = label({
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.new(0.5, -barW / 2, 0, 262),
			Size = UDim2.fromOffset(160, 30),
			Text = string.format("%.1fs", window),
			TextSize = 24,
			FontFace = Fonts.numberHeavy,
			TextXAlignment = Enum.TextXAlignment.Left,
			ZIndex = 42,
		}, g)
		textOutline(timeLabel, 3)
		local countLabel = label({
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(0.5, barW / 2, 0, 258),
			Size = UDim2.fromOffset(200, 42),
			Text = "0/" .. presses,
			TextSize = 36,
			TextXAlignment = Enum.TextXAlignment.Right,
			ZIndex = 42,
		}, g)
		textOutline(countLabel, 4)
		local countScale = uiScale(countLabel)

		local band = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 290),
			Size = UDim2.fromOffset(barW, 10),
			BackgroundColor3 = INK,
			BackgroundTransparency = 0.3,
			ZIndex = 42,
		}, g)
		round(band)
		local bandFill = frame({
			Size = UDim2.fromScale(1, 1),
			BackgroundColor3 = Colors.white,
			BackgroundTransparency = 0,
			ZIndex = 43,
		}, band)
		round(bandFill)
		local bandGrad = Theme.gradient(bandFill, Colors.white, Colors.sky, 0)

		local glow = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, barY),
			Size = UDim2.fromOffset(barW + 30, barH + 30),
			BackgroundColor3 = Colors.gold,
			BackgroundTransparency = 1,
			ZIndex = 41,
		}, g)
		Theme.corner(glow, 26)
		local bar = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, barY),
			Size = UDim2.fromOffset(barW, barH),
			BackgroundColor3 = INK,
			BackgroundTransparency = 0.15,
			ZIndex = 42,
		}, g)
		Theme.corner(bar, 14)
		local barStroke = outline(bar, Colors.white, 3, 0.15)
		local barScale = uiScale(bar)
		local pad, gap = 6, 4
		local segW = (barW - pad * 2 - gap * (presses - 1)) / presses
		local segs: { Frame } = {}
		for i = 1, presses do
			local seg = frame({
				Position = UDim2.fromOffset(pad + (i - 1) * (segW + gap), pad),
				Size = UDim2.fromOffset(segW, barH - pad * 2),
				BackgroundColor3 = Colors.white,
				BackgroundTransparency = 0.84,
				ZIndex = 43,
			}, bar)
			Theme.corner(seg, 6)
			uiScale(seg)
			table.insert(segs, seg)
		end

		local t0 = os.clock()
		local count = 0
		local done = false
		local kick = 0

		local function segPos(i: number): UDim2
			local x = -W / 2 + (W - barW) / 2 + pad + (i - 1) * (segW + gap) + segW / 2
			return basePos + UDim2.fromOffset(x, -H / 2 + barY)
		end

		local this: ActiveFinale
		local function finish(success: boolean, notify: boolean)
			if done then
				return
			end
			done = true
			if activeFinale == this then
				activeFinale = nil
			end
			if notify then
				safeCall(onDone, success, count, os.clock() - t0)
			end
			if destroyed then
				return
			end
			if success then
				for i, seg in segs do
					seg.BackgroundColor3 = Colors.white
					seg.BackgroundTransparency = 0
					after(0.02 * i, function()
						tween(seg, 0.25, { BackgroundColor3 = Colors.goldBright })
					end)
				end
				header.Text = "GOT IT!"
				headerScale.Scale = 1.4
				tween(headerScale, 0.25, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				local mid = basePos + UDim2.fromOffset(0, -H / 2 + barY)
				shockRing(mid, 200, 900, Colors.gold, 10, 0.5)
				burst(mid, Colors.goldBright, 18, 460, 70, 8)
				burst(basePos + UDim2.fromOffset(0, -H / 2 + capY), Colors.white, 10, 260, 40, 5)
				after(0.55, function()
					tween(g, 0.25, { GroupTransparency = 1 })
					tween(gScale, 0.25, { Scale = 1.15 })
				end)
				kill(g, 0.85)
			else
				for _, seg in segs do
					if seg.BackgroundTransparency < 0.5 then
						tween(seg, 0.2, { BackgroundColor3 = Color3.fromRGB(96, 100, 110) })
					end
				end
				header.Text = if notify then "TOO SLOW!" else header.Text
				header.TextColor3 = Colors.white
				local hg = header:FindFirstChildOfClass("UIGradient")
				if hg then
					hg.Color = ColorSequence.new(Color3.fromRGB(255, 170, 150), MISS_RED)
				end
				shake(g, basePos, 16, 0.4)
				after(0.45, function()
					tween(g, 0.35, { GroupTransparency = 1, Position = basePos + UDim2.fromOffset(0, 40) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				end)
				kill(g, 0.85)
			end
		end

		local function press()
			if done then
				return
			end
			count += 1
			kick = 1
			local f = count / presses
			local c = heat(f)
			local seg = segs[count]
			if seg then
				seg.BackgroundColor3 = Colors.white
				seg.BackgroundTransparency = 0
				tween(seg, 0.18, { BackgroundColor3 = c })
				local s = seg:FindFirstChildOfClass("UIScale")
				if s then
					s.Scale = 1.5
					tween(s, 0.2, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				end
				burst(segPos(count), c, 5, 70 + 50 * f, 16 + 10 * f, 4)
			end
			cap.press()
			countLabel.Text = count .. "/" .. presses
			countLabel.TextColor3 = c
			countScale.Scale = 1.3
			tween(countScale, 0.15, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			glow.BackgroundColor3 = c
			safeCall(onPress, count)
			if count >= presses then
				finish(true, true)
			end
		end

		this = {
			press = function(k: Enum.KeyCode)
				if k == Config.FINALE_KEY or k == Config.FINALE_GAMEPAD then
					press()
				end
			end,
			cancel = function()
				finish(false, false)
			end,
		}
		activeFinale = this

		if m == "touch" then
			local btn: TextButton = new("TextButton", {
				Name = "Tap",
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0, capY),
				Size = UDim2.fromOffset(240, 220),
				BackgroundTransparency = 1,
				Text = "",
				AutoButtonColor = false,
				ZIndex = 50,
			}, g)
			btn.InputBegan:Connect(function(input: InputObject)
				local t = input.UserInputType
				if t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1 then
					press()
				end
			end)
		end

		every(function(dt, now)
			if done or destroyed then
				return false
			end
			local remaining = window - (now - t0)
			if remaining <= 0 then
				bandFill.Size = UDim2.fromScale(0, 1)
				timeLabel.Text = "0.0s"
				finish(false, true)
				return false
			end
			local frac = remaining / window
			bandFill.Size = UDim2.fromScale(frac, 1)
			timeLabel.Text = string.format("%.1fs", remaining)
			if frac <= 0.25 then
				local on = math.floor(now * 10) % 2 == 0
				local c = if on then MISS_RED else Colors.white
				bandGrad.Enabled = false
				bandFill.BackgroundColor3 = c
				timeLabel.TextColor3 = c
				barStroke.Color = c
			end
			kick = kick * math.exp(-dt * 12)
			local f = count / presses
			headerScale.Scale = 1 + 0.035 * math.sin(decoT * 11) + 0.16 * kick
			barScale.Scale = 1 + 0.045 * kick
			glow.BackgroundTransparency = 1 - math.clamp(0.12 + 0.45 * f + 0.25 * kick, 0, 0.8) * math.min(1, f * 4)
			return true
		end)
	end

	---------------------------------------------------------------- result
	local function result(_self: Ui, success: boolean, profile: AnimalStats.Profile)
		if destroyed then
			return
		end
		local basePos = UDim2.fromScale(0.5, 0.42)
		local g: CanvasGroup = new("CanvasGroup", {
			Name = "Result",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(1100, 560),
			BackgroundTransparency = 1,
			ZIndex = 60,
		}, root)
		local name = string.upper(profile.cinematic.displayName)

		if success then
			-- rotating rays
			local rays = frame({ AnchorPoint = MID, Position = UDim2.new(0.5, 0, 0.5, -10), Size = UDim2.fromOffset(10, 10), ZIndex = 61 }, g)
			local raysScale = uiScale(rays, 0.2)
			local fade = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 1),
				NumberSequenceKeypoint.new(0.22, 1),
				NumberSequenceKeypoint.new(0.5, 0.45),
				NumberSequenceKeypoint.new(0.78, 1),
				NumberSequenceKeypoint.new(1, 1),
			})
			for i = 1, 8 do
				local ray = frame({
					AnchorPoint = MID,
					Position = CENTER,
					Size = UDim2.fromOffset(1000, if i % 2 == 0 then 46 else 26),
					Rotation = i * 22.5,
					BackgroundColor3 = Colors.goldBright,
					BackgroundTransparency = 0.35,
					ZIndex = 61,
				}, rays)
				new("UIGradient", { Transparency = fade }, ray)
			end
			tween(raysScale, 0.5, { Scale = 1 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			every(function()
				if not rays.Parent then
					return false
				end
				rays.Rotation = decoT * 25
				return true
			end)

			local title_ = label({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0.5, -20),
				Size = UDim2.fromOffset(900, 150),
				Text = "CAUGHT!",
				TextSize = 132,
				Rotation = -4,
				ZIndex = 64,
			}, g)
			goldText(title_)
			textOutline(title_, 7)
			local ts = uiScale(title_, 3.2)
			title_.TextTransparency = 1
			tween(title_, 0.1, { TextTransparency = 0 })
			tween(ts, 0.32, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)

			-- shine sweep: a white copy masked to a moving diagonal band
			local shine = label({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0.5, -20),
				Size = UDim2.fromOffset(900, 150),
				Text = "CAUGHT!",
				TextSize = 132,
				Rotation = -4,
				TextColor3 = Colors.white,
				ZIndex = 65,
			}, g)
			local shineScale = uiScale(shine, 3.2)
			tween(shineScale, 0.32, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			local shineGrad: UIGradient = new("UIGradient", {
				Rotation = 25,
				Offset = Vector2.new(-1, 0),
				Transparency = NumberSequence.new({
					NumberSequenceKeypoint.new(0, 1),
					NumberSequenceKeypoint.new(0.42, 1),
					NumberSequenceKeypoint.new(0.5, 0.05),
					NumberSequenceKeypoint.new(0.58, 1),
					NumberSequenceKeypoint.new(1, 1),
				}),
			}, shine)
			local function sweep(at: number)
				after(at, function()
					shineGrad.Offset = Vector2.new(-1, 0)
					tween(shineGrad, 0.55, { Offset = Vector2.new(1, 0) }, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut)
				end)
			end
			sweep(0.35)
			sweep(1.35)

			after(0.28, function()
				shake(g, basePos, 14, 0.3)
				local mid = basePos + UDim2.fromOffset(0, -30)
				shockRing(mid, 200, 1100, Colors.goldBright, 12, 0.6)
				burst(mid, Colors.white, 16, 560, 80, 7)
				confetti(mid, 46, 460)
			end)

			local pill = frame({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0.5, 92),
				Size = UDim2.fromOffset(420, 50),
				BackgroundColor3 = INK,
				BackgroundTransparency = 0.15,
				Visible = false,
				ZIndex = 63,
			}, g)
			round(pill)
			outline(pill, Colors.gold, 3)
			local pillScale = uiScale(pill, 0.4)
			label({
				Size = UDim2.fromScale(1, 1),
				Text = name,
				TextScaled = true,
				FontFace = Fonts.heading,
				TextColor3 = Colors.goldBright,
				ZIndex = 64,
			}, pill)
			new("UIPadding", { PaddingTop = UDim.new(0, 10), PaddingBottom = UDim.new(0, 10), PaddingLeft = UDim.new(0, 16), PaddingRight = UDim.new(0, 16) }, pill)
			after(0.5, function()
				pill.Visible = true
				tween(pillScale, 0.25, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			end)
		else
			local title_ = label({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0.5, -90),
				Size = UDim2.fromOffset(1000, 100),
				Text = "IT GOT AWAY...",
				TextSize = 80,
				TextColor3 = MUTED,
				TextTransparency = 1,
				ZIndex = 64,
			}, g)
			Theme.gradient(title_, Colors.white, Color3.fromRGB(150, 160, 176))
			local st = textOutline(title_, 5)
			st.Transparency = 1
			tween(title_, 0.2, { TextTransparency = 0 })
			tween(st, 0.2, { Transparency = 0.1 })
			tween(title_, 0.6, { Position = UDim2.new(0.5, 0, 0.5, -20) }, Enum.EasingStyle.Bounce, Enum.EasingDirection.Out)
			local sub = label({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0.5, 52),
				Size = UDim2.fromOffset(800, 30),
				Text = name .. " ESCAPED",
				TextSize = 24,
				FontFace = Fonts.heading,
				TextColor3 = MUTED,
				TextTransparency = 1,
				ZIndex = 64,
			}, g)
			local st2 = textOutline(sub, 3)
			st2.Transparency = 1
			after(0.45, function()
				tween(sub, 0.3, { TextTransparency = 0 })
				tween(st2, 0.3, { Transparency = 0.2 })
			end)
			after(1.6, function()
				tween(title_, 0.7, { Position = UDim2.new(0.5, 0, 0.5, 30) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end)
		end

		after(if success then 2.1 else 1.9, function()
			tween(g, 0.4, { GroupTransparency = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end)
		after(2.5, function()
			g:Destroy()
		end)
	end

	---------------------------------------------------------------- input
	local function onAction(_name: string, state: Enum.UserInputState, input: InputObject): Enum.ContextActionResult
		if destroyed then
			return Enum.ContextActionResult.Pass
		end
		if state == Enum.UserInputState.Begin then
			local k = input.KeyCode
			local p = activePrompt
			local f = activeFinale
			if p then
				p.press(k)
			elseif f then
				f.press(k)
			end
		end
		return Enum.ContextActionResult.Sink
	end
	ContextActionService:BindActionAtPriority(ACTION, onAction, false, PRIORITY, table.unpack(BOUND_KEYS))

	---------------------------------------------------------------- destroy
	local function destroy(_self: Ui)
		if destroyed then
			return
		end
		destroyed = true
		activePrompt = nil
		activeFinale = nil
		ContextActionService:UnbindAction(ACTION)
		for _, c in connections do
			c:Disconnect()
		end
		table.clear(connections)
		if cameraConn then
			cameraConn:Disconnect()
			cameraConn = nil
		end
		table.clear(updaters)
		gui:Destroy()
	end

	local ui: Ui = {
		timeScale = 1,
		title = title,
		prompt = prompt,
		setProgress = setProgress,
		finale = finale,
		result = result,
		hint = hint,
		destroy = destroy,
	}
	uiRef = ui
	return ui
end

return QteUI
