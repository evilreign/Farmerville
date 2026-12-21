--!strict
-- Chase QTE UI: the on-screen half of the wild animal chase (docs/CHASE.md),
-- drawn as a comic-book / anime fighting-game overlay. The Controller drives
-- it; this module only draws and reads input.
--
--   local ui = QteUI.new(playerGui)
--   ui:title(profile, chase, { speed = 10, strength = 10 })  -- VERSUS splash (~2.4 s)
--   ui:prompt(key, window, onResult)  -- one key prompt; onResult(hit, "Perfect"|"Good"|nil, wrongKey)
--   ui:setProgress(hits, hitsNeeded, misses, missesAllowed, gap)  -- chase meter (comic strip panel)
--   ui:finale(presses, window, onPress, onDone)  -- "MASH SPACE!"
--   ui:result(success, profile)  -- "CAUGHT!" splash page / "IT GOT AWAY..." (~2.5 s)
--   ui:hint(text?)  -- caption box at the bottom (nil hides)
--   ui.timeScale  -- decorative animations only; timing windows always run in real time
--   ui:destroy()  -- removes everything and unbinds input (idempotent)
--
-- Look (virtual 1280 x 760 px, scaled to the viewport by a UIScale; shapes
-- come from ./Comic, no images):
--   * title: the screen splits on a 14° diagonal: YOU (blue, left) vs the
--     animal (red, right), speed lines and halftone dots on each half, a
--     slammed "VS" on a starburst with anime focus lines, the difficulty
--     rubber-stamped below. Slides in, holds, slides out diagonally.
--   * key prompt: a key cap on an inked starburst inside the radial timer ring
--     (gold while a hit still counts as Perfect, white after, red in the last
--     25%), tilted a little, arriving with a zoom smear. Hit: "PERFECT!!" /
--     "NICE!" speech burst with a halftone shadow and an ink splash. Miss:
--     "MISS!" in a jagged red burst with crack lines.
--   * chase meter: a paper comic panel with a thick ink frame and a caption
--     box; player / animal chips on a track, hazard-striped danger zone, hit
--     pips and lives.
--   * finale: shaking "MASH SPACE!" lettering, a key on a spinning burst,
--     a segmented bar that flashes, "x5!" combo pops, and a rage vignette
--     (red edges + flickering spikes + focus lines) that grows with presses.
--   * result: CAUGHT! splash page (rays, burst, halftone, "GOTCHA!",
--     "TO BE CONTINUED") or a grey "IT GOT AWAY..." with a sweat drop.
--
-- Input: ContextActionService at High+100 priority for every prompt key, its
-- gamepad button, Space and ButtonA, always sunk while the UI is alive so the
-- keys don't walk / jump / open menus (F is both a QTE key and a game hotkey).
-- Only key-down events count, so holding a key never repeats.
-- The ScreenGui sits at DisplayOrder 60, above the cinematic letterbox (55).

local ContextActionService = game:GetService("ContextActionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local ChaseShared = Shared:WaitForChild("Chase")
local AnimalStats = require(ChaseShared:WaitForChild("AnimalStats"))
local Config = require(ChaseShared:WaitForChild("Config"))
local Difficulty = require(ChaseShared:WaitForChild("Difficulty"))
local Comic = require(script:WaitForChild("Comic"))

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

local INK = Comic.INK
local PAPER = Comic.PAPER
local WHITE = Comic.WHITE
local YELLOW = Comic.YELLOW
local ORANGE = Comic.ORANGE
local RED = Comic.RED
local BLUE = Comic.BLUE
local GOLD = Color3.fromRGB(255, 196, 28)
local GREEN = Color3.fromRGB(96, 214, 72)
local GREY = Comic.GREY
local PIP_OFF = Color3.fromRGB(214, 202, 178)
local SHOUT = Comic.SHOUT
local CHUNK = Comic.CHUNK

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
	Easy = Color3.fromRGB(46, 160, 60),
	Fair = Color3.fromRGB(30, 110, 210),
	Hard = Color3.fromRGB(236, 110, 10),
	Brutal = Color3.fromRGB(210, 24, 32),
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
local new = Comic.new
local frame = Comic.frame
local corner = Comic.corner
local stroke = Comic.stroke

local function label(props: { [string]: any }, parent: Instance?): TextLabel
	props.BackgroundTransparency = 1
	props.BorderSizePixel = 0
	if props.FontFace == nil then
		props.FontFace = SHOUT
	end
	if props.TextColor3 == nil then
		props.TextColor3 = WHITE
	end
	return new("TextLabel", props, parent)
end

local function textInk(inst: Instance, thickness: number?, color: Color3?): UIStroke
	return stroke(inst, color or INK, thickness or 4, 0, true)
end

local function uiScale(parent: Instance, s: number?): UIScale
	return new("UIScale", { Scale = s or 1 }, parent)
end

local function tween(inst: Instance, t: number, props: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	local tw = TweenService:Create(inst, TweenInfo.new(t, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), props)
	tw:Play()
	return tw
end

local function grad(inst: Instance, a: Color3, b: Color3, rotation: number?): UIGradient
	return new("UIGradient", { Color = ColorSequence.new(a, b), Rotation = rotation or 90 }, inst)
end

-- Cel shading: a hard step from `top` to `bottom` at 58%.
local function cel(top: Color3, bottom: Color3): ColorSequence
	return ColorSequence.new({
		ColorSequenceKeypoint.new(0, top),
		ColorSequenceKeypoint.new(0.58, top),
		ColorSequenceKeypoint.new(0.581, bottom),
		ColorSequenceKeypoint.new(1, bottom),
	})
end

local function shade(c: Color3, amount: number): Color3
	if amount >= 0 then
		return c:Lerp(WHITE, amount)
	end
	return c:Lerp(Color3.new(0, 0, 0), -amount)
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
	corner(f)
	return f
end

-- A comic caption box: flat fill, ink frame, lettering inside; sizes to its text.
local function caption(parent: Instance, text: string, textSize: number, fill: Color3, textColor: Color3, z: number, rotation: number?): Frame
	local box = frame({
		AnchorPoint = MID,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, textSize + 14),
		BackgroundColor3 = fill,
		BackgroundTransparency = 0,
		Rotation = rotation or 0,
		ZIndex = z,
	}, parent)
	stroke(box, INK, 4)
	new("UIPadding", { PaddingLeft = UDim.new(0, 14), PaddingRight = UDim.new(0, 14) }, box)
	label({
		Name = "Text",
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		Text = text,
		TextSize = textSize,
		TextColor3 = textColor,
		ZIndex = z + 1,
	}, box)
	return box
end

-- Finale bar heat: white -> gold -> orange -> red.
local function heat(f: number): Color3
	if f < 0.5 then
		return WHITE:Lerp(GOLD, f * 2)
	end
	return GOLD:Lerp(RED, (f - 0.5) * 2)
end

-- Radial timer: a disc split into two clipped halves whose hard-edged gradients
-- rotate, so the visible arc runs clockwise from the top. set(p) shows p * 360°.
-- (Clipping is ignored under a rotated ancestor, so nothing above a radial
-- may be rotated while it is visible.)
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
			BackgroundColor3 = WHITE,
			BackgroundTransparency = 0,
			ZIndex = z,
		}, clip)
		corner(d)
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
	set(1, WHITE)
	return { holder = holder, set = set }
end

-- A comic key cap: flat cel-shaded face, thick ink outline, a hard ink drop
-- block for depth (keyboard), coloured face button (gamepad) or TAP (touch).
type Cap = { holder: Frame, face: Frame, label: TextLabel, grad: UIGradient, scale: UIScale, press: () -> () }
local function makeCap(parent: Instance, key: Enum.KeyCode, mode: Mode, w: number, h: number, z: number): Cap
	local text: string
	local isRound = false
	local top: Color3, bottom: Color3
	local textColor = INK
	local textStrokeColor: Color3? = nil
	local radius = math.floor(math.min(w, h) * 0.18)

	if mode == "touch" then
		text = "TAP"
		isRound = true
		top, bottom = Color3.fromRGB(140, 226, 104), Color3.fromRGB(70, 172, 52)
		textColor = WHITE
		textStrokeColor = INK
	elseif mode == "gamepad" then
		local pad = if key == Config.FINALE_KEY then Config.FINALE_GAMEPAD else (Config.GAMEPAD[key] or key)
		local style = PAD_STYLE[pad]
		text = if style then style.text else pad.Name
		local base = if style then style.color else Color3.fromRGB(74, 84, 100)
		isRound = not (style and style.shoulder)
		top, bottom = shade(base, 0.25), base
		textColor = WHITE
		textStrokeColor = INK
		if not isRound then
			radius = math.floor(h * 0.3)
		end
	else
		text = if key == Enum.KeyCode.Space then "SPACE" else key.Name
		top, bottom = WHITE, Color3.fromRGB(232, 226, 210)
	end

	local depth = math.max(7, math.floor(h * 0.11))
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(w, h + depth), ZIndex = z }, parent)
	local scale = uiScale(holder)

	-- hard ink drop block
	local base = frame({
		Position = UDim2.fromOffset(depth * 0.5, depth),
		Size = UDim2.fromOffset(w, h),
		BackgroundColor3 = INK,
		BackgroundTransparency = 0,
		ZIndex = z,
	}, holder)
	corner(base, if isRound then nil else radius)

	local face = frame({
		Size = UDim2.fromOffset(w, h),
		BackgroundColor3 = WHITE,
		BackgroundTransparency = 0,
		ZIndex = z + 1,
	}, holder)
	corner(face, if isRound then nil else radius)
	local g: UIGradient = new("UIGradient", { Color = cel(top, bottom), Rotation = 90 }, face)
	stroke(face, INK, 5)

	-- comic glint: two white slashes in the top-left
	for i, sz in { { 0.3, 8 }, { 0.12, 5 } } do
		local slash = frame({
			AnchorPoint = MID,
			Position = UDim2.fromScale(0.2 + i * 0.07, 0.24 - i * 0.02),
			Size = UDim2.new(sz[1], 0, 0, sz[2]),
			Rotation = -45,
			BackgroundColor3 = WHITE,
			BackgroundTransparency = if mode == "keyboard" then 1 else 0.15,
			ZIndex = z + 2,
		}, face)
		corner(slash)
	end

	local textSize = math.floor(math.min(h * 0.56, (w - 20) / (#text * 0.68)))
	local lbl = label({
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextSize = textSize,
		TextColor3 = textColor,
		FontFace = CHUNK,
		ZIndex = z + 3,
	}, face)
	if textStrokeColor then
		textInk(lbl, 3.5, textStrokeColor)
	end

	local function press()
		face.Position = UDim2.fromOffset(depth * 0.4, depth * 0.85)
		tween(face, 0.14, { Position = UDim2.fromOffset(0, 0) }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		scale.Scale = 0.86
		tween(scale, 0.18, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	end

	return { holder = holder, face = face, label = lbl, grad = g, scale = scale, press = press }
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

	local function decoScale(): number
		return if uiRef then uiRef.timeScale else 1
	end

	local function after(t: number, fn: () -> ())
		task.delay(t, function()
			if not destroyed then
				fn()
			end
		end)
	end

	local function kill(inst: Instance, t: number)
		task.delay(t, function()
			Comic.release(inst)
			inst:Destroy()
		end)
	end

	local function safeCall(fn: any, ...: any)
		task.spawn(fn, ...)
	end

	---------------------------------------------------------------- effects
	local function shake(obj: GuiObject, base: UDim2, mag: number, dur: number, spin: number?)
		local t0 = os.clock()
		local baseRot = obj.Rotation
		every(function(_dt, now)
			if not obj.Parent then
				return false
			end
			local k = (now - t0) / dur
			if k >= 1 then
				obj.Position = base
				obj.Rotation = baseRot
				return false
			end
			local m = mag * (1 - k) ^ 2
			obj.Position = base + UDim2.fromOffset(rng:NextNumber(-m, m), rng:NextNumber(-m, m))
			if spin then
				obj.Rotation = baseRot + rng:NextNumber(-spin, spin) * (1 - k)
			end
			return true
		end)
	end

	-- Ink-tipped streaks flying out from `pos` (root coordinates).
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
			stroke(s, INK, 2)
			tween(s, 0.4, {
				Position = pos + UDim2.fromOffset(math.cos(a) * d, math.sin(a) * d),
				Size = UDim2.fromOffset(math.max(4, len * 0.2), 2),
			}, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			kill(s, 0.42)
		end
	end

	-- An expanding ink ring.
	local function shockRing(pos: UDim2, from: number, to: number, color: Color3, thick: number, t: number)
		local r = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(from, from), ZIndex = 81 }, fxLayer)
		corner(r)
		local s = stroke(r, color, thick, 0)
		tween(r, t, { Size = UDim2.fromOffset(to, to) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		tween(s, t, { Transparency = 1, Thickness = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		kill(r, t + 0.05)
	end

	-- Ink splash: a splat star and blobs of colour (ink-rimmed) and pure ink
	-- that fly out, then shrink away.
	local function inkSplash(pos: UDim2, color: Color3, count: number, spread: number)
		local splat = Comic.star(fxLayer, 120, color, 81, { squares = 4, jag = 0.3, ink = 4, rng = rng })
		splat.holder.Position = pos
		local ss = uiScale(splat.holder, 0.3)
		tween(ss, 0.12, { Scale = 1.3 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		after(0.12, function()
			tween(ss, 0.2, { Scale = 0 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end)
		kill(splat.holder, 0.34)
		for i = 1, count do
			local a = rng:NextNumber(0, math.pi * 2)
			local d = spread * rng:NextNumber(0.45, 1)
			local sz = rng:NextInteger(10, 30)
			local isInk = i % 3 == 0
			local b = frame({
				AnchorPoint = MID,
				Position = pos,
				Size = UDim2.fromOffset(sz, sz),
				BackgroundColor3 = if isInk then INK else color,
				BackgroundTransparency = 0,
				ZIndex = 83,
			}, fxLayer)
			corner(b)
			if not isInk then
				stroke(b, INK, 3)
			end
			local to = pos + UDim2.fromOffset(math.cos(a) * d, math.sin(a) * d)
			tween(b, 0.22, { Position = to }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			after(0.24 + rng:NextNumber(0, 0.12), function()
				tween(b, 0.22, { Size = UDim2.fromOffset(0, 0), Position = to + UDim2.fromOffset(0, 18) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end)
			kill(b, 0.62)
		end
	end

	-- Confetti that pops out and falls.
	local CONFETTI = { GOLD, YELLOW, WHITE, GREEN, BLUE, RED, ORANGE }
	local function confetti(pos: UDim2, count: number, spread: number)
		for _ = 1, count do
			local c = CONFETTI[rng:NextInteger(1, #CONFETTI)]
			local sz = rng:NextInteger(9, 17)
			local p = frame({
				AnchorPoint = MID,
				Position = pos,
				Size = UDim2.fromOffset(sz, math.floor(sz * 0.6)),
				Rotation = rng:NextNumber(0, 360),
				BackgroundColor3 = c,
				BackgroundTransparency = 0,
				ZIndex = 83,
			}, fxLayer)
			stroke(p, INK, 1.5)
			local a = rng:NextNumber(-math.pi, 0)
			local d = rng:NextNumber(0.35, 1) * spread
			local mid = pos + UDim2.fromOffset(math.cos(a) * d, math.sin(a) * d * 0.7)
			tween(p, 0.5, { Position = mid, Rotation = p.Rotation + rng:NextNumber(-200, 200) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			local fall = rng:NextNumber(1.1, 1.6)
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

	-- Comic speech burst callout: halftone shadow, inked starburst, lettering.
	-- kind: "perfect" | "good" | "miss"
	local function speechBurst(kind: string, pos: UDim2, sub: string?)
		local perfect, miss = kind == "perfect", kind == "miss"
		local size = if perfect then 270 elseif miss then 240 else 220
		local tilt = (if rng:NextNumber() < 0.5 then -1 else 1) * rng:NextNumber(5, 12)
		local holder = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(size, size), Rotation = tilt, ZIndex = 84 }, fxLayer)
		local sc = uiScale(holder, 0.2)

		-- halftone shadow, offset down-right, shaped like the burst
		local ht = Comic.halftone(holder, size, size, 15, 10, INK, 0.15, 84, function(u, v)
			local d = math.sqrt((u - 0.5) ^ 2 + (v - 0.5) ^ 2) * 2
			return if d < 0.95 then 1 - d * 0.35 else 0
		end)
		ht.Position = UDim2.fromOffset(16, 16)

		local fill = if perfect then YELLOW elseif miss then RED else WHITE
		Comic.star(holder, size, fill, 85, {
			squares = if miss then 7 else 5,
			jag = if miss then 0.26 else 0.14,
			ink = 6,
			rng = rng,
		})
		if perfect then
			Comic.star(holder, size * 0.72, ORANGE, 87, { squares = 4, jag = 0.18, ink = 0, rng = rng })
		end

		local text = if perfect then "PERFECT!!" elseif miss then "MISS!" else "NICE!"
		local ts = if perfect then 64 elseif miss then 76 else 66
		local word = Comic.ink(holder, text, ts, size + 60, ts + 10, 90, {
			color = WHITE,
			stroke = 6,
			shadow = Vector2.new(5, 6),
			shadowColor = if perfect then RED elseif miss then INK else BLUE,
		})
		if perfect then
			grad(word.label, WHITE, YELLOW)
		elseif miss then
			grad(word.label, WHITE, Color3.fromRGB(255, 210, 200))
		else
			grad(word.label, WHITE, Color3.fromRGB(190, 230, 255))
			word.label.TextColor3 = WHITE
		end

		if miss then
			-- crack lines: zig-zag ink strokes out from the middle
			for i = 1, 4 do
				local a = (i / 4) * math.pi * 2 + rng:NextNumber(-0.4, 0.4)
				local px, py = size * 0.5, size * 0.5
				for seg = 1, 3 do
					local len = size * rng:NextNumber(0.1, 0.16)
					local aa = a + rng:NextNumber(-0.6, 0.6)
					local nx, ny = px + math.cos(aa) * len, py + math.sin(aa) * len
					frame({
						AnchorPoint = MID,
						Position = UDim2.fromOffset((px + nx) / 2, (py + ny) / 2),
						Size = UDim2.fromOffset(len + 3, 5 - seg),
						Rotation = math.deg(aa),
						BackgroundColor3 = INK,
						BackgroundTransparency = 0,
						ZIndex = 89,
					}, holder)
					px, py = nx, ny
				end
			end
			if sub then
				local cap = caption(holder, sub, 24, PAPER, INK, 92, -tilt * 0.6)
				cap.Position = UDim2.new(0.5, 0, 1, -18)
			end
		end

		tween(sc, 0.11, { Scale = 1.2 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		after(0.11, function()
			tween(sc, 0.1, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		end)
		if miss then
			shake(holder, pos, 12, 0.32, 6)
			after(0.42, function()
				tween(holder, 0.32, { Position = pos + UDim2.fromOffset(0, 70), Rotation = tilt + 18 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				tween(sc, 0.32, { Scale = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
			end)
			kill(holder, 0.8)
		else
			tween(holder, 0.7, { Position = pos + UDim2.fromOffset(0, -40), Rotation = tilt * 0.6 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			after(0.5, function()
				tween(sc, 0.18, { Scale = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
			end)
			kill(holder, 0.72)
		end
	end

	---------------------------------------------------------------- hint
	local hintBox = caption(root, " ", 26, PAPER, INK, 90, -1)
	hintBox.Name = "Hint"
	hintBox.AnchorPoint = Vector2.new(0.5, 1)
	hintBox.Position = UDim2.new(0.5, 0, 1, -18)
	hintBox.Visible = false
	local hintText = hintBox:FindFirstChild("Text") :: TextLabel
	local hintScale = uiScale(hintBox)

	local function hint(_self: Ui, text: string?)
		if destroyed then
			return
		end
		if text and text ~= "" then
			hintText.Text = string.upper(text)
			hintBox.Visible = true
			hintScale.Scale = 0.6
			tween(hintScale, 0.2, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		else
			tween(hintScale, 0.15, { Scale = 0 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			after(0.16, function()
				if hintScale.Scale < 0.05 then
					hintBox.Visible = false
				end
			end)
		end
	end

	---------------------------------------------------------------- title: VERSUS
	local titleGroup: Frame? = nil

	local function title(_self: Ui, profile: AnimalStats.Profile, chase: Difficulty.Chase, playerStats: PlayerStats)
		if destroyed then
			return
		end
		currentProfile = profile
		local oldTitle = titleGroup
		if oldTitle then
			Comic.release(oldTitle)
			oldTitle:Destroy()
		end
		local g = frame({ Name = "Versus", Size = UDim2.fromScale(1, 1), ZIndex = 30 }, root)
		titleGroup = g

		local TILT = 14
		local th = math.rad(TILT)
		local dir = Vector2.new(math.cos(th), math.sin(th)) -- across the seam
		local PW, PH = 2000, 2600
		local hub = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(2, 2), ZIndex = 30 }, g)

		-- the two halves (rotated, hub space); content stays upright on top
		type Half = { panel: Frame, home: UDim2, out: UDim2, lines: { { f: Frame, x: number, v: number } } }
		local halves: { Half } = {}
		local function half(side: number, dark: Color3, bright: Color3, dots: Color3): Half
			local c = dir * (PW / 2) * side
			local home = UDim2.fromOffset(c.X, c.Y)
			local start = UDim2.fromOffset(c.X + side * 1500, c.Y + side * 380)
			local out = UDim2.fromOffset(c.X + side * 1700, c.Y - side * 260)
			local p = frame({
				AnchorPoint = MID,
				Position = start,
				Size = UDim2.fromOffset(PW, PH),
				Rotation = TILT,
				BackgroundColor3 = WHITE,
				BackgroundTransparency = 0,
				ZIndex = 31,
			}, hub)
			-- outer edge dark -> seam bright
			if side < 0 then
				grad(p, dark, bright, 0)
			else
				grad(p, bright, dark, 0)
			end
			-- halftone near the seam, growing towards it
			local hw, hh = 300, 760
			Comic.halftone(p, hw, hh, 38, 26, dots, 0.55, 32, function(u, _v)
				local k = if side < 0 then u else 1 - u
				return k * k
			end).Position = UDim2.fromOffset(if side < 0 then PW - hw else 0, PH / 2 - hh / 2)
			-- speed lines streaming out from the seam
			local lines = {}
			local fadeEnds = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 1),
				NumberSequenceKeypoint.new(0.3, 0),
				NumberSequenceKeypoint.new(0.7, 0),
				NumberSequenceKeypoint.new(1, 1),
			})
			for _ = 1, 10 do
				local l = frame({
					AnchorPoint = MID,
					Size = UDim2.fromOffset(rng:NextNumber(180, 520), rng:NextNumber(3, 8)),
					BackgroundColor3 = WHITE,
					BackgroundTransparency = rng:NextNumber(0.25, 0.6),
					ZIndex = 33,
				}, p)
				new("UIGradient", { Transparency = fadeEnds }, l)
				local y = PH / 2 + rng:NextNumber(-480, 480)
				local x = rng:NextNumber(60, 1300)
				l.Position = UDim2.fromOffset(if side < 0 then PW - x else x, y)
				table.insert(lines, { f = l, x = x, v = rng:NextNumber(1800, 3200) })
			end
			tween(p, 0.3, { Position = home }, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)
			local h: Half = { panel = p, home = home, out = out, lines = lines }
			table.insert(halves, h)
			return h
		end
		half(-1, Color3.fromRGB(10, 30, 110), Color3.fromRGB(40, 150, 255), Color3.fromRGB(170, 230, 255))
		half(1, Color3.fromRGB(110, 8, 20), Color3.fromRGB(255, 90, 40), Color3.fromRGB(255, 220, 90))

		every(function(dt)
			if not g.Parent then
				return false
			end
			local step = dt * decoScale()
			for i, h in halves do
				local side = if i == 1 then -1 else 1
				for _, ln in h.lines do
					ln.x += ln.v * step
					if ln.x > 1350 then
						ln.x = 40
					end
					local y = ln.f.Position.Y.Offset
					ln.f.Position = UDim2.fromOffset(if side < 0 then PW - ln.x else ln.x, y)
				end
			end
			return true
		end)

		-- ink seam with a white core (appears with the VS slam)
		local seam = frame({
			AnchorPoint = MID,
			Size = UDim2.fromOffset(16, PH),
			Rotation = TILT,
			BackgroundColor3 = INK,
			BackgroundTransparency = 0,
			Visible = false,
			ZIndex = 34,
		}, hub)
		frame({
			AnchorPoint = MID,
			Position = CENTER,
			Size = UDim2.new(0, 5, 1, 0),
			BackgroundColor3 = WHITE,
			BackgroundTransparency = 0,
			ZIndex = 35,
		}, seam)

		-- side content (upright)
		local function statRow(parent: Instance, y: number, name: string, value: number, top: number, color: Color3, right: boolean, compare: string?, compareColor: Color3?): Frame
			local row = frame({ Position = UDim2.fromOffset(0, y), Size = UDim2.new(1, 0, 0, 76), ZIndex = 41 }, parent)
			local nm = label({
				AnchorPoint = Vector2.new(if right then 1 else 0, 0),
				Position = UDim2.fromScale(if right then 1 else 0, 0),
				Size = UDim2.fromOffset(200, 32),
				Text = name,
				TextSize = 32,
				TextXAlignment = if right then Enum.TextXAlignment.Right else Enum.TextXAlignment.Left,
				ZIndex = 42,
			}, row)
			textInk(nm, 4)
			local barW = 300
			local bar = frame({
				AnchorPoint = Vector2.new(if right then 1 else 0, 0),
				Position = UDim2.new(if right then 1 else 0, if right then -4 else 4, 0, 38),
				Size = UDim2.fromOffset(barW, 28),
				BackgroundColor3 = INK,
				BackgroundTransparency = 0,
				ZIndex = 42,
			}, row)
			stroke(bar, INK, 4)
			local fill = frame({
				AnchorPoint = Vector2.new(if right then 1 else 0, 0),
				Position = UDim2.fromScale(if right then 1 else 0, 0),
				Size = UDim2.fromScale(0, 1),
				BackgroundColor3 = WHITE,
				BackgroundTransparency = 0,
				ZIndex = 43,
			}, bar)
			new("UIGradient", { Color = cel(shade(color, 0.35), color), Rotation = 90 }, fill)
			local f = math.clamp(value / top, 0.05, 1)
			after(0.55, function()
				tween(fill, 0.5, { Size = UDim2.fromScale(f, 1) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			end)
			-- number chip
			local chip = frame({
				AnchorPoint = MID,
				Position = UDim2.new(if right then 1 else 0, if right then -barW - 40 else barW + 40, 0, 52),
				Size = UDim2.fromOffset(62, 48),
				Rotation = if right then -6 else 6,
				BackgroundColor3 = WHITE,
				BackgroundTransparency = 0,
				ZIndex = 44,
			}, row)
			stroke(chip, INK, 4)
			label({
				Size = UDim2.fromScale(1, 1),
				Text = tostring(math.floor(value + 0.5)),
				TextSize = 30,
				FontFace = CHUNK,
				TextColor3 = INK,
				ZIndex = 45,
			}, chip)
			if compare and compareColor then
				local tag = caption(row, compare, 22, compareColor, WHITE, 46, -7)
				tag.Position = UDim2.new(0, 248, 0, 12)
				textInk(tag:FindFirstChild("Text") :: TextLabel, 3)
				tag.Visible = false
				local s = uiScale(tag, 2.2)
				after(1.05 + y * 0.002, function()
					tag.Visible = true
					tween(s, 0.16, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				end)
			end
			return row
		end

		local function compareWord(you: number, it: number, better: string, worse: string): (string, Color3)
			local ratio = you / math.max(it, 0.1)
			if ratio >= 1.05 then
				return better, Color3.fromRGB(40, 160, 50)
			elseif ratio <= 1 / 1.05 then
				return worse, RED
			end
			return "EVEN!", Color3.fromRGB(90, 96, 110)
		end

		local CW, CH = 480, 430
		local leftHome = UDim2.fromScale(0.22, 0.5)
		local rightHome = UDim2.fromScale(0.78, 0.5)
		local left = frame({ AnchorPoint = MID, Position = leftHome + UDim2.fromOffset(-900, -220), Size = UDim2.fromOffset(CW, CH), ZIndex = 40 }, g)
		local right = frame({ AnchorPoint = MID, Position = rightHome + UDim2.fromOffset(900, 220), Size = UDim2.fromOffset(CW, CH), ZIndex = 40 }, g)
		after(0.06, function()
			tween(left, 0.32, { Position = leftHome }, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)
			tween(right, 0.32, { Position = rightHome }, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)
		end)

		-- player side
		local capL = caption(left, "CHALLENGER", 26, YELLOW, INK, 46, -4)
		capL.AnchorPoint = Vector2.new(0, 0)
		capL.Position = UDim2.fromOffset(0, 0)
		local chipL = disc(left, 108, Color3.fromRGB(90, 190, 255), 0, 42)
		chipL.Position = UDim2.fromOffset(58, 112)
		stroke(chipL, INK, 5)
		label({ Size = UDim2.fromScale(1, 1), Text = PLAYER_ICON, TextSize = 62, FontFace = Font.fromEnum(Enum.Font.BuilderSans), ZIndex = 43 }, chipL)
		local you = Comic.ink(left, "YOU", 150, 300, 150, 44, { stroke = 7, shadow = Vector2.new(8, 9), rotation = -5, shadowColor = Color3.fromRGB(8, 20, 70) })
		you.holder.AnchorPoint = Vector2.new(0, 0.5)
		you.holder.Position = UDim2.fromOffset(126, 112)
		grad(you.label, WHITE, Color3.fromRGB(150, 220, 255))
		local sw, sc = compareWord(playerStats.speed, profile.speed, "FASTER!", "SLOWER!")
		local tw, tc = compareWord(playerStats.strength, profile.strength, "STRONGER!", "WEAKER!")
		local topSpeed = math.max(playerStats.speed, profile.speed, 0.1) * 1.12
		local topStrength = math.max(playerStats.strength, profile.strength, 0.1) * 1.12
		statRow(left, 210, "SPEED", playerStats.speed, topSpeed, Color3.fromRGB(70, 200, 255), false, sw, sc)
		statRow(left, 300, "STRENGTH", playerStats.strength, topStrength, Color3.fromRGB(70, 200, 255), false, tw, tc)

		-- animal side
		local capR = caption(right, "WILD ENCOUNTER!", 26, RED, WHITE, 46, 4)
		capR.AnchorPoint = Vector2.new(1, 0)
		capR.Position = UDim2.new(1, 0, 0, 0)
		textInk(capR:FindFirstChild("Text") :: TextLabel, 3)
		local chipR = disc(right, 108, Color3.fromRGB(255, 150, 90), 0, 42)
		chipR.Position = UDim2.new(1, -58, 0, 112)
		stroke(chipR, INK, 5)
		label({
			Size = UDim2.fromScale(1, 1),
			Text = SPECIES_ICON[profile.species] or "🐾",
			TextSize = 62,
			FontFace = Font.fromEnum(Enum.Font.BuilderSans),
			ZIndex = 43,
		}, chipR)
		local nm = Comic.ink(right, string.upper(profile.cinematic.displayName), 92, 340, 140, 44, {
			stroke = 6,
			shadow = Vector2.new(7, 8),
			rotation = 4,
			shadowColor = Color3.fromRGB(80, 6, 12),
			maxSize = 92,
		})
		nm.holder.AnchorPoint = Vector2.new(1, 0.5)
		nm.holder.Position = UDim2.new(1, -122, 0, 112)
		nm.label.TextXAlignment = Enum.TextXAlignment.Right
		nm.shadow.TextXAlignment = Enum.TextXAlignment.Right
		grad(nm.label, WHITE, Color3.fromRGB(255, 220, 120))
		if profile.cinematic.tagline ~= "" then
			local tag = caption(right, "\"" .. profile.cinematic.tagline .. "\"", 24, PAPER, INK, 46, 2)
			tag.AnchorPoint = Vector2.new(1, 0.5)
			tag.Position = UDim2.new(1, -10, 0, 196)
		end
		statRow(right, 232, "SPEED", profile.speed, topSpeed, Color3.fromRGB(255, 120, 60), true)
		statRow(right, 322, "STRENGTH", profile.strength, topStrength, Color3.fromRGB(255, 120, 60), true)

		-- VS: starbursts, focus lines, slammed lettering
		local vs = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(2, 2), ZIndex = 50 }, hub)
		local focus = Comic.focusLines(vs, 40, 190, 1500, WHITE, 50)
		focus.holder.Visible = false
		local starOut = Comic.star(vs, 310, WHITE, 52, { squares = 6, jag = 0.2, ink = 9, rng = rng })
		local starIn = Comic.star(vs, 240, RED, 54, { squares = 5, jag = 0.18, ink = 0, rng = rng })
		local starScale = uiScale(starOut.holder, 0)
		local starInScale = uiScale(starIn.holder, 0)
		local vsText = Comic.ink(vs, "VS", 160, 280, 170, 60, { stroke = 9, shadow = Vector2.new(9, 11), rotation = -8 })
		vsText.holder.Position = UDim2.fromOffset(0, -6)
		Comic.new("UIGradient", {
			Color = ColorSequence.new({
				ColorSequenceKeypoint.new(0, WHITE),
				ColorSequenceKeypoint.new(0.45, YELLOW),
				ColorSequenceKeypoint.new(1, ORANGE),
			}),
			Rotation = 90,
		}, vsText.label)
		vsText.holder.Visible = false
		vsText.scale.Scale = 3.6
		local vsScale = uiScale(vs)

		local spin = 0
		local focusUntil = 0
		local lastFocus = 0
		every(function(dt, now)
			if not vs.Parent then
				return false
			end
			spin += dt * decoScale()
			starOut.holder.Rotation = spin * 14
			starIn.holder.Rotation = -spin * 22
			if focus.holder.Visible and now - lastFocus > 0.05 then
				lastFocus = now
				local k = math.clamp((focusUntil - now) / 0.7, 0, 1)
				focus.update(k, rng)
				if k <= 0 then
					focus.holder.Visible = false
				end
			end
			return true
		end)

		after(0.3, function()
			vsText.holder.Visible = true
			tween(vsText.scale, 0.13, { Scale = 0.9 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end)
		after(0.43, function()
			-- impact
			tween(vsText.scale, 0.14, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			tween(starScale, 0.2, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			tween(starInScale, 0.24, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			seam.Visible = true
			focus.holder.Visible = true
			focusUntil = os.clock() + 0.7
			local flash = frame({ Size = UDim2.fromScale(1, 1), BackgroundColor3 = WHITE, BackgroundTransparency = 0.1, ZIndex = 70 }, g)
			tween(flash, 0.22, { BackgroundTransparency = 1 })
			kill(flash, 0.25)
			shake(hub, CENTER, 16, 0.3)
			shake(left, leftHome, 10, 0.25)
			shake(right, rightHome, 10, 0.25)
			shockRing(CENTER, 240, 900, WHITE, 12, 0.45)
			burst(CENTER, YELLOW, 14, 560, 70, 9)
		end)

		-- difficulty: rubber stamp
		local diffColor = DIFFICULTY_COLOR[chase.label] or ORANGE
		local stamp = frame({
			AnchorPoint = MID,
			Position = UDim2.fromOffset(0, 200),
			Size = UDim2.fromOffset(236, 100),
			Rotation = -12,
			BackgroundColor3 = PAPER,
			BackgroundTransparency = 0.05,
			Visible = false,
			ZIndex = 62,
		}, vs)
		local worn = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.1),
			NumberSequenceKeypoint.new(0.17, 0),
			NumberSequenceKeypoint.new(0.31, 0.35),
			NumberSequenceKeypoint.new(0.44, 0.05),
			NumberSequenceKeypoint.new(0.62, 0),
			NumberSequenceKeypoint.new(0.73, 0.3),
			NumberSequenceKeypoint.new(0.86, 0),
			NumberSequenceKeypoint.new(1, 0.15),
		})
		local outer = stroke(stamp, diffColor, 7)
		new("UIGradient", { Transparency = worn, Rotation = 30 }, outer)
		local innerBox = frame({
			AnchorPoint = MID,
			Position = CENTER,
			Size = UDim2.new(1, -18, 1, -18),
			ZIndex = 63,
		}, stamp)
		local innerStroke = stroke(innerBox, diffColor, 2.5)
		new("UIGradient", { Transparency = worn, Rotation = -60 }, innerStroke)
		local stampKick = label({
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, 10),
			Size = UDim2.new(1, 0, 0, 20),
			Text = "DIFFICULTY",
			TextSize = 20,
			TextColor3 = diffColor,
			ZIndex = 64,
		}, stamp)
		new("UIGradient", { Transparency = worn, Rotation = 0 }, stampKick)
		local stampWord = label({
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -4),
			Size = UDim2.new(1, -16, 0, 62),
			Text = string.upper(chase.label) .. "!",
			TextSize = 62,
			TextColor3 = diffColor,
			ZIndex = 64,
		}, stamp)
		new("UIGradient", { Transparency = worn, Rotation = 10 }, stampWord)
		local stampScale = uiScale(stamp, 3)
		after(0.92, function()
			stamp.Visible = true
			tween(stampScale, 0.1, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			after(0.1, function()
				shake(vs, CENTER, 9, 0.22)
				burst(UDim2.new(0.5, 0, 0.5, 200), diffColor, 8, 160, 26, 5)
				-- ink spatter around the stamp
				for _ = 1, 6 do
					local d = frame({
						AnchorPoint = MID,
						Position = UDim2.new(0.5, rng:NextNumber(-150, 150), 0.5, rng:NextNumber(-70, 70)),
						Size = UDim2.fromOffset(rng:NextInteger(5, 12), rng:NextInteger(5, 12)),
						BackgroundColor3 = diffColor,
						BackgroundTransparency = 0.1,
						ZIndex = 61,
					}, stamp)
					corner(d)
				end
			end)
		end)

		-- out: halves fly apart diagonally, VS punches out
		after(1.95, function()
			for _, h in halves do
				tween(h.panel, 0.38, { Position = h.out }, Enum.EasingStyle.Quart, Enum.EasingDirection.In)
			end
			seam.Visible = false
			tween(left, 0.34, { Position = leftHome + UDim2.fromOffset(-1000, -260) }, Enum.EasingStyle.Quart, Enum.EasingDirection.In)
			tween(right, 0.34, { Position = rightHome + UDim2.fromOffset(1000, 260) }, Enum.EasingStyle.Quart, Enum.EasingDirection.In)
			tween(vsScale, 0.12, { Scale = 1.18 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
			after(0.12, function()
				tween(vsScale, 0.22, { Scale = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
			end)
		end)
		after(2.4, function()
			Comic.release(g)
			g:Destroy()
			if titleGroup == g then
				titleGroup = nil
			end
		end)
	end

	---------------------------------------------------------------- key prompt
	type ActivePrompt = { press: (key: Enum.KeyCode) -> (), cancel: (notify: boolean) -> () }
	local activePrompt: ActivePrompt? = nil
	local promptCount = 0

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
		promptCount += 1
		local spreadX, spreadY = if m == "touch" then 230 else 110, if m == "touch" then 70 else 34
		local basePos = UDim2.new(0.5, rng:NextNumber(-spreadX, spreadX), 0.66, rng:NextNumber(-spreadY, spreadY))
		local size = 320
		local tilt = rng:NextNumber(-7, 7)

		-- arrival: zoom smear in from the side
		local fromSide = if promptCount % 2 == 0 then 1 else -1
		local startPos = basePos + UDim2.fromOffset(fromSide * 220, -40)
		local group: CanvasGroup = new("CanvasGroup", {
			Name = "Prompt",
			AnchorPoint = MID,
			Position = startPos,
			Size = UDim2.fromOffset(size, size),
			BackgroundTransparency = 1,
			GroupTransparency = 0.5,
			ZIndex = 10,
		}, promptLayer)
		local gScale = uiScale(group, 1.9)
		tween(gScale, 0.16, { Scale = 1 }, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)
		tween(group, 0.16, { Position = basePos, GroupTransparency = 0 }, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)
		for i = 1, 5 do
			local yo = (i - 3) * 26 + rng:NextNumber(-6, 6)
			local streak = frame({
				AnchorPoint = Vector2.new(if fromSide > 0 then 0 else 1, 0.5),
				Position = basePos + UDim2.fromOffset(fromSide * 60, yo),
				Size = UDim2.fromOffset(rng:NextNumber(160, 280), if i == 3 then 9 else 5),
				BackgroundColor3 = if i % 2 == 0 then INK else WHITE,
				BackgroundTransparency = 0.1,
				ZIndex = 9,
			}, promptLayer)
			tween(streak, 0.22, {
				Size = UDim2.fromOffset(0, 2),
				Position = basePos + UDim2.fromOffset(fromSide * 140, yo),
				BackgroundTransparency = 1,
			}, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
			kill(streak, 0.24)
		end
		after(0.12, function()
			shockRing(basePos, 200, 340, WHITE, 5, 0.22)
		end)

		-- inked starburst behind the ring
		local starColor = if m == "touch" then Color3.fromRGB(255, 236, 120) else YELLOW
		local starA = Comic.star(group, 296, starColor, 1, { squares = 5, jag = 0.12, ink = 6, rng = rng })
		local starB = Comic.star(group, 236, ORANGE, 2, { squares = 4, jag = 0.12, ink = 0, rng = rng })
		disc(group, 192, INK, 0, 3) -- solid ink backdrop keeps the ring readable
		local ring = radial(group, 176, 4)
		local inner = disc(group, 148, INK, 0, 5)
		-- gold tick where Perfect ends
		local perfectAngle = math.rad((1 - Config.PERFECT_FRACTION) * 360)
		local tick = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, math.sin(perfectAngle) * 81, 0.5, -math.cos(perfectAngle) * 81),
			Size = UDim2.fromOffset(16, 16),
			Rotation = 45,
			BackgroundColor3 = YELLOW,
			BackgroundTransparency = 0,
			ZIndex = 6,
		}, group)
		stroke(tick, INK, 3)
		-- approach ring
		local approach = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(size - 10, size - 10), ZIndex = 7 }, group)
		corner(approach)
		local approachStroke = stroke(approach, WHITE, 6, 0.15)

		local capSize = if m == "touch" then 124 else 108
		local cap = makeCap(group, key, m, capSize, capSize, 8)
		cap.holder.Position = UDim2.new(0.5, 0, 0.5, -4)
		-- the tilt lives on the cap, not the group: the ring's half-disc clipping
		-- would break under a rotated ancestor
		cap.holder.Rotation = tilt + fromSide * 24
		tween(cap.holder, 0.2, { Rotation = tilt }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)

		local t0 = os.clock()
		local done = false

		local function finishVisual(hit: boolean, quality: string?, wrong: boolean, cancelled: boolean)
			approach.Visible = false
			if cancelled then
				tween(group, 0.12, { GroupTransparency = 1 })
				kill(group, 0.15)
				return
			end
			local textPos = basePos + UDim2.fromOffset(0, -175)
			if hit then
				local perfect = quality == "Perfect"
				local accent = if perfect then GOLD else GREEN
				cap.grad.Color = cel(shade(accent, 0.45), accent)
				cap.label.TextColor3 = INK
				ring.set(1, accent)
				starA.recolor(WHITE)
				starB.recolor(accent)
				cap.press()
				tween(gScale, 0.28, { Scale = 1.5 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
				after(0.06, function()
					tween(group, 0.22, { GroupTransparency = 1 })
				end)
				inkSplash(basePos, accent, if perfect then 12 else 8, if perfect then 210 else 160)
				burst(basePos, if perfect then YELLOW else WHITE, if perfect then 14 else 9, if perfect then 250 else 180, if perfect then 50 else 34, 7)
				shockRing(basePos, 160, if perfect then 460 else 320, if perfect then YELLOW else WHITE, 9, 0.38)
				speechBurst(if perfect then "perfect" else "good", textPos)
				kill(group, 0.4)
			else
				cap.grad.Color = cel(Color3.fromRGB(255, 130, 110), RED)
				cap.label.TextColor3 = WHITE
				ring.holder.Visible = false
				starA.recolor(Color3.fromRGB(120, 120, 130))
				starB.recolor(Color3.fromRGB(70, 70, 80))
				inner.BackgroundColor3 = Color3.fromRGB(80, 10, 10)
				-- cracks across the cap
				for _, c in { { -0.12, -0.05, 64, 38 }, { 0.14, 0.12, 50, -52 }, { 0.02, 0.24, 34, 12 } } do
					frame({
						AnchorPoint = MID,
						Position = UDim2.fromScale(0.5 + c[1], 0.5 + c[2]),
						Size = UDim2.fromOffset(c[3], 5),
						Rotation = c[4],
						BackgroundColor3 = INK,
						BackgroundTransparency = 0,
						ZIndex = 20,
					}, cap.face)
				end
				shake(group, basePos, 16, 0.32, 8)
				after(0.32, function()
					tween(group, 0.35, { Position = basePos + UDim2.fromOffset(0, 50), GroupTransparency = 1, Rotation = tilt + 20 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
					tween(gScale, 0.35, { Scale = 0.75 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				end)
				shockRing(basePos, 170, 260, RED, 7, 0.3)
				speechBurst("miss", textPos, if wrong then "WRONG KEY!" else "TOO SLOW!")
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
				Size = UDim2.fromOffset(200, 200),
				BackgroundTransparency = 1,
				Text = "",
				AutoButtonColor = false,
				ZIndex = 30,
			}, group)
			btn.InputBegan:Connect(function(input: InputObject)
				local t = input.UserInputType
				if t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1 then
					press(key)
				end
			end)
		end

		every(function(dt, now)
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
				color = GOLD
			elseif p > 0.25 then
				color = WHITE
			else
				color = WHITE:Lerp(RED, 0.6 + 0.4 * math.sin(now * 40))
			end
			ring.set(p, color)
			local s = 156 + (size - 10 - 156) * p
			approach.Size = UDim2.fromOffset(s, s)
			approachStroke.Color = color
			approachStroke.Transparency = 0.15 + 0.5 * (1 - p)
			local spin = dt * decoScale()
			starA.holder.Rotation += spin * 30
			starB.holder.Rotation -= spin * 45
			if p < 0.25 then
				cap.scale.Scale = 1 + 0.06 * math.abs(math.sin(now * 22))
				inner.BackgroundColor3 = INK:Lerp(RED, 0.4 * (1 - p / 0.25))
				starA.recolor(starColor:Lerp(RED, 0.5 + 0.5 * math.sin(now * 30)))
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
		danger: Frame,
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
	local METER_HOME = UDim2.new(0.5, 0, 0, 16)

	local function chip(parent: Instance, size: number, color: Color3, icon: string, z: number, rot: number): Frame
		local b = frame({
			AnchorPoint = MID,
			Size = UDim2.fromOffset(size, size),
			Rotation = rot,
			BackgroundColor3 = color,
			BackgroundTransparency = 0,
			ZIndex = z,
		}, parent)
		corner(b, 10)
		new("UIGradient", { Color = cel(shade(color, 0.3), color), Rotation = 90 }, b)
		stroke(b, INK, 4)
		label({
			Size = UDim2.fromScale(1, 1),
			Text = icon,
			TextSize = math.floor(size * 0.6),
			FontFace = Font.fromEnum(Enum.Font.BuilderSans),
			ZIndex = z + 1,
		}, b)
		return b
	end

	local function buildMeter(hitsNeeded: number, missesAllowed: number): Meter
		local old = meter
		if old then
			Comic.release(old.holder)
			old.holder:Destroy()
		end
		local W, H = 700, 116
		local holder = frame({
			Name = "ChaseMeter",
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, -150),
			Size = UDim2.fromOffset(W, H),
			ZIndex = 20,
		}, root)
		tween(holder, 0.35, { Position = METER_HOME }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)

		-- the panel: hard ink drop shadow, paper, thick ink frame, halftone corner
		frame({ Position = UDim2.fromOffset(8, 8), Size = UDim2.fromScale(1, 1), BackgroundColor3 = INK, BackgroundTransparency = 0, ZIndex = 20 }, holder)
		local panel = frame({ Size = UDim2.fromScale(1, 1), BackgroundColor3 = PAPER, BackgroundTransparency = 0, ZIndex = 21 }, holder)
		stroke(panel, INK, 5)
		Comic.halftone(panel, 200, H, 16, 9, Color3.fromRGB(255, 170, 90), 0.2, 21, function(u, v)
			return math.clamp((u * 0.8 + v * 0.6) - 0.5, 0, 1) * 1.4
		end).Position = UDim2.fromOffset(W - 200, 0)
		local tag = caption(holder, "THE CHASE!", 22, YELLOW, INK, 30, -4)
		tag.AnchorPoint = Vector2.new(0, 0.5)
		tag.Position = UDim2.fromOffset(-14, 0)

		local track = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 50),
			Size = UDim2.fromOffset(580, 22),
			BackgroundColor3 = Color3.fromRGB(60, 54, 70),
			BackgroundTransparency = 0,
			ZIndex = 22,
		}, holder)
		stroke(track, INK, 4)
		local danger = frame({
			Size = UDim2.new(0.18, 0, 1, 0),
			BackgroundColor3 = WHITE,
			BackgroundTransparency = 0,
			ZIndex = 23,
		}, track)
		Comic.stripes(danger, 9, YELLOW, INK, 35)
		local rope = frame({
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.fromScale(0, 0.5),
			Size = UDim2.new(1, 0, 0, 10),
			BackgroundColor3 = WHITE,
			BackgroundTransparency = 0,
			ZIndex = 24,
		}, track)
		stroke(rope, INK, 2)
		grad(rope, ORANGE, YELLOW, 0)

		local species = if currentProfile then currentProfile.species else ""
		local animal = chip(track, 56, Color3.fromRGB(255, 130, 80), SPECIES_ICON[species] or "🐾", 27, 6)
		animal.Position = UDim2.fromScale(1, 0.5)
		local player = chip(track, 48, Color3.fromRGB(80, 180, 255), PLAYER_ICON, 25, -6)
		player.Position = UDim2.fromScale(0, 0.5)

		-- hit pips (left) and lives (right)
		local pipRow = frame({ Position = UDim2.fromOffset(52, 76), Size = UDim2.fromOffset(330, 30), ZIndex = 22 }, holder)
		new("UIListLayout", {
			FillDirection = Enum.FillDirection.Horizontal,
			Padding = UDim.new(0, 9),
			HorizontalAlignment = Enum.HorizontalAlignment.Left,
			VerticalAlignment = Enum.VerticalAlignment.Center,
			SortOrder = Enum.SortOrder.LayoutOrder,
		}, pipRow)
		local pips: { Frame } = {}
		for i = 1, hitsNeeded do
			local slot = frame({ Size = UDim2.fromOffset(20, 30), LayoutOrder = i, ZIndex = 22 }, pipRow)
			local pip = frame({
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromOffset(16, 16),
				Rotation = 45,
				BackgroundColor3 = PIP_OFF,
				BackgroundTransparency = 0,
				ZIndex = 23,
			}, slot)
			stroke(pip, INK, 3)
			uiScale(pip)
			table.insert(pips, pip)
		end
		local lifeRow = frame({
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.new(1, -52, 0, 76),
			Size = UDim2.fromOffset(260, 30),
			ZIndex = 22,
		}, holder)
		new("UIListLayout", {
			FillDirection = Enum.FillDirection.Horizontal,
			Padding = UDim.new(0, 8),
			HorizontalAlignment = Enum.HorizontalAlignment.Right,
			VerticalAlignment = Enum.VerticalAlignment.Center,
			SortOrder = Enum.SortOrder.LayoutOrder,
		}, lifeRow)
		local lives: { Frame } = {}
		for i = 1, missesAllowed + 1 do
			local life = frame({
				Size = UDim2.fromOffset(32, 28),
				BackgroundColor3 = RED,
				BackgroundTransparency = 0,
				LayoutOrder = i,
				ZIndex = 23,
			}, lifeRow)
			corner(life, 6)
			new("UIGradient", { Color = cel(Color3.fromRGB(255, 110, 100), RED), Rotation = 90 }, life)
			stroke(life, INK, 3)
			uiScale(life)
			local heart = label({ Size = UDim2.fromScale(1, 1), Text = "♥", TextSize = 20, FontFace = Font.fromEnum(Enum.Font.BuilderSans), ZIndex = 24 }, life)
			textInk(heart, 2)
			table.insert(lives, life)
		end

		local mtr: Meter = {
			holder = holder,
			track = track,
			player = player,
			animal = animal,
			rope = rope,
			danger = danger,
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
			local bobP = math.abs(math.sin(decoT * 13)) * -5
			local bobA = math.abs(math.sin(decoT * 11 + 1.3)) * -5
			player.Position = UDim2.new(x, 0, 0.5, bobP)
			player.Rotation = -6 + 6 * math.sin(decoT * 13)
			animal.Position = UDim2.new(1, 0, 0.5, bobA)
			animal.Rotation = 6 + 6 * math.sin(decoT * 11 + 1.3)
			rope.Position = UDim2.fromScale(x, 0.5)
			rope.Size = UDim2.new(1 - x, 0, 0, 10)
			if mtr.shownGap > 0.82 then
				local k = 0.5 + 0.5 * math.sin(now * 16)
				rope.BackgroundColor3 = WHITE:Lerp(RED, k)
				danger.BackgroundTransparency = 0.35 * k
			else
				rope.BackgroundColor3 = WHITE
				danger.BackgroundTransparency = 0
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
				pip.BackgroundColor3 = YELLOW
				local s = pip:FindFirstChildOfClass("UIScale")
				if s then
					s.Scale = 2.2
					tween(s, 0.3, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				end
			elseif not lit and wasLit then
				pip.BackgroundColor3 = PIP_OFF
			end
		end
		local total = #mtr.lives
		for i, life in mtr.lives do
			local lost = i > total - misses
			local wasLost = i > total - mtr.misses
			if lost and not wasLost then
				-- crack: flash white, pop, then go grey with a split
				life.BackgroundColor3 = WHITE
				local gr = life:FindFirstChildOfClass("UIGradient")
				if gr then
					gr.Enabled = false
				end
				local s = life:FindFirstChildOfClass("UIScale")
				if s then
					s.Scale = 1.7
					tween(s, 0.25, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				end
				after(0.08, function()
					tween(life, 0.25, { BackgroundColor3 = Color3.fromRGB(96, 96, 108), Rotation = -14 })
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
						ZIndex = 26,
					}, life)
					crack.Name = "Crack"
				end)
				shake(mtr.holder, METER_HOME, 10, 0.3, 2)
			end
		end
		mtr.hits = hits
		mtr.misses = misses
	end

	---------------------------------------------------------------- finale: MASH!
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
		local basePos = UDim2.fromScale(0.5, 0.6)
		local W, H = 900, 480

		-- rage vignette (full screen, under the finale group)
		local rage = frame({ Name = "Rage", Size = UDim2.fromScale(1, 1), ZIndex = 35 }, root)
		local edgeFade = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(1, 1) })
		local edges: { { f: Frame, horiz: boolean } } = {}
		for i, spec in {
			{ Vector2.new(0, 0), UDim2.fromScale(0, 0), 90, true },
			{ Vector2.new(0, 1), UDim2.fromScale(0, 1), 270, true },
			{ Vector2.new(0, 0), UDim2.fromScale(0, 0), 0, false },
			{ Vector2.new(1, 0), UDim2.fromScale(1, 0), 180, false },
		} do
			local e = frame({
				AnchorPoint = spec[1] :: Vector2,
				Position = spec[2] :: UDim2,
				Size = if spec[4] then UDim2.new(1, 0, 0, 0) else UDim2.new(0, 0, 1, 0),
				BackgroundColor3 = if i % 2 == 0 then RED else ORANGE,
				BackgroundTransparency = 0,
				ZIndex = 35,
			}, rage)
			new("UIGradient", { Transparency = edgeFade, Rotation = spec[3] :: number }, e)
			table.insert(edges, { f = e, horiz = spec[4] :: boolean })
		end
		-- flickering inked spikes along the edges
		local spikes: { { f: Frame, u: number, side: number } } = {}
		for i = 1, 28 do
			local side = (i - 1) % 4 -- 0 top, 1 bottom, 2 left, 3 right
			local sp = frame({
				AnchorPoint = MID,
				Size = UDim2.fromOffset(0, 0),
				Rotation = 45,
				BackgroundColor3 = if i % 3 == 0 then YELLOW else RED,
				BackgroundTransparency = 0,
				ZIndex = 36,
			}, rage)
			stroke(sp, INK, 3)
			table.insert(spikes, { f = sp, u = rng:NextNumber(0.03, 0.97), side = side })
		end
		local rageFocus = Comic.focusLines(rage, 44, 420, 1500, WHITE, 36)
		rageFocus.holder.Position = basePos

		local g: CanvasGroup = new("CanvasGroup", {
			Name = "Finale",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(W, H),
			BackgroundTransparency = 1,
			ZIndex = 40,
		}, root)
		local gScale = uiScale(g, 0.4)
		tween(gScale, 0.28, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)

		-- the shout
		local shoutText = if m == "touch" then "TAP TAP TAP!" elseif m == "gamepad" then "MASH  A !" else "MASH SPACE!"
		local headerHome = UDim2.new(0.5, 0, 0, 66)
		local header = Comic.ink(g, shoutText, 118, 860, 130, 50, {
			stroke = 8,
			shadow = Vector2.new(9, 11),
			shadowColor = Color3.fromRGB(120, 0, 10),
			rotation = -4,
		})
		header.holder.Position = headerHome
		local headerGrad: UIGradient = new("UIGradient", {
			Color = ColorSequence.new({
				ColorSequenceKeypoint.new(0, WHITE),
				ColorSequenceKeypoint.new(0.4, YELLOW),
				ColorSequenceKeypoint.new(1, ORANGE),
			}),
			Rotation = 90,
		}, header.label)

		-- key on a spinning burst
		local capY = 222
		local capBurst = frame({ AnchorPoint = MID, Position = UDim2.new(0.5, 0, 0, capY), Size = UDim2.fromOffset(2, 2), ZIndex = 42 }, g)
		local burstA = Comic.star(capBurst, if m == "keyboard" then 260 else 230, WHITE, 42, { squares = 6, jag = 0.16, ink = 7, rng = rng })
		local burstB = Comic.star(capBurst, if m == "keyboard" then 196 else 176, ORANGE, 43, { squares = 5, jag = 0.16, ink = 0, rng = rng })
		local burstScale = uiScale(capBurst)
		local cap = if m == "keyboard"
			then makeCap(g, Config.FINALE_KEY, m, 280, 84, 46)
			elseif m == "gamepad" then makeCap(g, Config.FINALE_KEY, m, 108, 108, 46)
			else makeCap(g, Config.FINALE_KEY, m, 150, 150, 46)
		cap.holder.Position = UDim2.new(0.5, 0, 0, capY)

		-- timer band, labels, bar
		local barW, barH, barY = 720, 52, 410
		local timeLabel = label({
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.new(0.5, -barW / 2, 0, 334),
			Size = UDim2.fromOffset(160, 34),
			Text = string.format("%.1fs", window),
			TextSize = 32,
			FontFace = CHUNK,
			TextXAlignment = Enum.TextXAlignment.Left,
			ZIndex = 52,
		}, g)
		textInk(timeLabel, 4)
		local countLabel = label({
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(0.5, barW / 2, 0, 330),
			Size = UDim2.fromOffset(220, 48),
			Text = "0/" .. presses,
			TextSize = 42,
			FontFace = CHUNK,
			TextXAlignment = Enum.TextXAlignment.Right,
			ZIndex = 52,
		}, g)
		textInk(countLabel, 5)
		local countScale = uiScale(countLabel)

		local band = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 364),
			Size = UDim2.fromOffset(barW, 14),
			BackgroundColor3 = Color3.fromRGB(60, 54, 70),
			BackgroundTransparency = 0,
			ZIndex = 52,
		}, g)
		stroke(band, INK, 3)
		local bandFill = frame({
			Size = UDim2.fromScale(1, 1),
			BackgroundColor3 = WHITE,
			BackgroundTransparency = 0,
			ZIndex = 53,
		}, band)
		local bandGrad = grad(bandFill, Color3.fromRGB(150, 230, 255), WHITE, 0)

		-- hard ink shadow block + paper bar with an ink frame
		frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 8, 0, barY + 8),
			Size = UDim2.fromOffset(barW, barH),
			BackgroundColor3 = INK,
			BackgroundTransparency = 0,
			ZIndex = 51,
		}, g)
		local bar = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, barY),
			Size = UDim2.fromOffset(barW, barH),
			BackgroundColor3 = Color3.fromRGB(40, 36, 50),
			BackgroundTransparency = 0,
			ZIndex = 52,
		}, g)
		local barStroke = stroke(bar, INK, 5)
		local barScale = uiScale(bar)
		local pad, gap = 7, 4
		local segW = (barW - pad * 2 - gap * (presses - 1)) / presses
		local segs: { Frame } = {}
		for i = 1, presses do
			local seg = frame({
				Position = UDim2.fromOffset(pad + (i - 1) * (segW + gap), pad),
				Size = UDim2.fromOffset(segW, barH - pad * 2),
				BackgroundColor3 = Color3.fromRGB(86, 80, 100),
				BackgroundTransparency = 0,
				ZIndex = 53,
			}, bar)
			uiScale(seg)
			table.insert(segs, seg)
		end

		local t0 = os.clock()
		local count = 0
		local done = false
		local kick = 0
		local lastFlicker = 0

		local function segPos(i: number): UDim2
			local x = -W / 2 + (W - barW) / 2 + pad + (i - 1) * (segW + gap) + segW / 2
			return basePos + UDim2.fromOffset(x, -H / 2 + barY)
		end

		local function combo(n: number)
			-- alternate either side of the key, clear of the shout and the bar
			local sideX = if (n // 5) % 2 == 1 then -290 else 290
			local pos = basePos + UDim2.fromOffset(sideX + rng:NextNumber(-20, 20), -H / 2 + capY + rng:NextNumber(-20, 10))
			local holder = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(130, 130), Rotation = rng:NextNumber(-14, 14), ZIndex = 86 }, fxLayer)
			Comic.star(holder, 130, YELLOW, 86, { squares = 5, jag = 0.2, ink = 5, rng = rng })
			local bangs = string.rep("!", math.clamp(n // 5, 1, 4))
			local w = Comic.ink(holder, "x" .. n .. bangs, 40, 160, 50, 90, { font = CHUNK, stroke = 4, shadow = Vector2.new(3, 4), color = RED })
			w.label.TextColor3 = WHITE
			grad(w.label, WHITE, Color3.fromRGB(255, 200, 190))
			local s = uiScale(holder, 0.2)
			tween(s, 0.1, { Scale = 1.3 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			after(0.1, function()
				tween(s, 0.1, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			end)
			tween(holder, 0.6, { Position = pos + UDim2.fromOffset(0, -40) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			after(0.45, function()
				tween(s, 0.16, { Scale = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
			end)
			kill(holder, 0.64)
			-- flash every lit segment
			for i = 1, math.min(n, #segs) do
				segs[i].BackgroundColor3 = WHITE
			end
		end

		local function killRage(t: number)
			for _, e in edges do
				tween(e.f, t, { BackgroundTransparency = 1 })
			end
			for _, sp in spikes do
				tween(sp.f, t, { Size = UDim2.fromOffset(0, 0) })
			end
			rageFocus.holder.Visible = false
			kill(rage, t + 0.05)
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
			header.holder.Position = headerHome
			if success then
				for i, seg in segs do
					seg.BackgroundColor3 = WHITE
					after(0.02 * i, function()
						tween(seg, 0.25, { BackgroundColor3 = YELLOW })
					end)
				end
				header.label.Text = "GOT IT!!"
				header.shadow.Text = "GOT IT!!"
				header.scale.Scale = 1.5
				tween(header.scale, 0.25, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				local mid = basePos + UDim2.fromOffset(0, -H / 2 + barY)
				shockRing(mid, 200, 1000, YELLOW, 12, 0.5)
				burst(mid, YELLOW, 18, 480, 72, 9)
				inkSplash(basePos + UDim2.fromOffset(0, -H / 2 + capY), YELLOW, 14, 260)
				killRage(0.35)
				after(0.55, function()
					tween(g, 0.25, { GroupTransparency = 1 })
					tween(gScale, 0.25, { Scale = 1.15 })
				end)
				kill(g, 0.85)
			else
				for _, seg in segs do
					tween(seg, 0.2, { BackgroundColor3 = Color3.fromRGB(96, 96, 108) })
				end
				if notify then
					header.label.Text = "TOO SLOW!"
					header.shadow.Text = "TOO SLOW!"
				end
				headerGrad.Color = ColorSequence.new(Color3.fromRGB(220, 224, 232), GREY)
				burstA.recolor(Color3.fromRGB(150, 150, 160))
				burstB.recolor(Color3.fromRGB(96, 96, 108))
				shake(g, basePos, 16, 0.4, 4)
				killRage(0.25)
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
				seg.BackgroundColor3 = WHITE
				tween(seg, 0.18, { BackgroundColor3 = c })
				local s = seg:FindFirstChildOfClass("UIScale")
				if s then
					s.Scale = 1.6
					tween(s, 0.2, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				end
				burst(segPos(count), c, 5, 70 + 60 * f, 16 + 12 * f, 4)
			end
			cap.press()
			burstScale.Scale = 1.25
			tween(burstScale, 0.16, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			countLabel.Text = count .. "/" .. presses
			countLabel.TextColor3 = c
			countScale.Scale = 1.4
			tween(countScale, 0.15, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			if count % 5 == 0 and count < presses then
				combo(count)
			end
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
				Size = UDim2.fromOffset(260, 240),
				BackgroundTransparency = 1,
				Text = "",
				AutoButtonColor = false,
				ZIndex = 60,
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
				local c = if on then RED else WHITE
				bandGrad.Enabled = false
				bandFill.BackgroundColor3 = c
				timeLabel.TextColor3 = c
				barStroke.Color = if on then RED else INK
			end
			kick = kick * math.exp(-dt * 12)
			local f = count / presses
			local ts = decoScale()

			-- the shout shakes harder as the bar fills
			local mag = 2 + 10 * f + 9 * kick
			header.holder.Position = headerHome + UDim2.fromOffset(rng:NextNumber(-mag, mag), rng:NextNumber(-mag, mag))
			header.holder.Rotation = -4 + rng:NextNumber(-1, 1) * (1 + 4 * f)
			header.scale.Scale = 1 + 0.03 * math.sin(decoT * 12) + 0.18 * kick
			barScale.Scale = 1 + 0.05 * kick
			burstA.holder.Rotation += dt * ts * (40 + 260 * f)
			burstB.holder.Rotation -= dt * ts * (60 + 320 * f)

			-- rage: edges thicken, spikes flicker, focus lines fade in
			local rageK = math.clamp(0.15 + 0.85 * f + 0.25 * kick, 0, 1.2)
			for _, e in edges do
				local th = 40 + 200 * rageK
				e.f.Size = if e.horiz then UDim2.new(1, 0, 0, th) else UDim2.new(0, th, 1, 0)
				e.f.BackgroundTransparency = 1 - math.clamp(0.2 + 0.6 * rageK, 0, 0.85)
			end
			if now - lastFlicker > 0.045 then
				lastFlicker = now
				local abs = root.AbsoluteSize / math.max(rootScale.Scale, 0.01)
				for _, sp in spikes do
					local s = rng:NextNumber(0.3, 1) * (20 + 80 * rageK)
					local u = sp.u + rng:NextNumber(-0.01, 0.01)
					local pos
					if sp.side == 0 then
						pos = UDim2.fromOffset(u * abs.X, 0)
					elseif sp.side == 1 then
						pos = UDim2.fromOffset(u * abs.X, abs.Y)
					elseif sp.side == 2 then
						pos = UDim2.fromOffset(0, u * abs.Y)
					else
						pos = UDim2.fromOffset(abs.X, u * abs.Y)
					end
					sp.f.Position = pos
					sp.f.Size = if f > 0.05 then UDim2.fromOffset(s, s) else UDim2.fromOffset(0, 0)
				end
				rageFocus.update(math.clamp(f * 0.8 + 0.3 * kick, 0, 0.9) * 0.6, rng)
			end
			return true
		end)
	end

	---------------------------------------------------------------- result
	local function result(_self: Ui, success: boolean, profile: AnimalStats.Profile)
		if destroyed then
			return
		end
		-- The chase can end with a prompt or the mash still open (the animal ran
		-- off the end of its path): drop them silently so no more input counts.
		local openPrompt, openFinale = activePrompt, activeFinale
		if openPrompt then
			openPrompt.cancel(false)
		end
		if openFinale then
			openFinale.cancel()
		end
		local basePos = UDim2.fromScale(0.5, 0.44)
		local g: CanvasGroup = new("CanvasGroup", {
			Name = "Result",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(1200, 640),
			BackgroundTransparency = 1,
			ZIndex = 60,
		}, root)
		local name = string.upper(profile.cinematic.displayName)

		if success then
			-- rays
			local rays = frame({ AnchorPoint = MID, Position = UDim2.new(0.5, 0, 0.5, -10), Size = UDim2.fromOffset(10, 10), ZIndex = 61 }, g)
			local raysScale = uiScale(rays, 0.2)
			local fade = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 1),
				NumberSequenceKeypoint.new(0.2, 1),
				NumberSequenceKeypoint.new(0.5, 0.25),
				NumberSequenceKeypoint.new(0.8, 1),
				NumberSequenceKeypoint.new(1, 1),
			})
			for i = 1, 9 do
				local ray = frame({
					AnchorPoint = MID,
					Position = CENTER,
					Size = UDim2.fromOffset(1300, if i % 2 == 0 then 70 else 36),
					Rotation = i * 20,
					BackgroundColor3 = if i % 2 == 0 then YELLOW else WHITE,
					BackgroundTransparency = 0.2,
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

			-- halftone ring + starbursts
			Comic.halftone(g, 760, 480, 26, 16, RED, 0.25, 62, function(u, v)
				local d = math.sqrt(((u - 0.5) * 1.6) ^ 2 + ((v - 0.5) * 1.6) ^ 2)
				return if d > 0.45 and d < 0.8 then 1 - math.abs(d - 0.62) * 5 else 0
			end).Position = UDim2.fromOffset(220, 70)
			local star = frame({ AnchorPoint = MID, Position = UDim2.new(0.5, 0, 0.5, -20), Size = UDim2.fromOffset(2, 2), ZIndex = 63 }, g)
			local starScale = uiScale(star, 0)
			local s1 = Comic.star(star, 560, YELLOW, 63, { squares = 7, jag = 0.2, ink = 9, rng = rng })
			local s2 = Comic.star(star, 440, ORANGE, 65, { squares = 5, jag = 0.16, ink = 0, rng = rng })
			tween(starScale, 0.3, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			every(function(dt)
				if not star.Parent then
					return false
				end
				s1.holder.Rotation += dt * decoScale() * 8
				s2.holder.Rotation -= dt * decoScale() * 12
				return true
			end)

			local word = Comic.ink(g, "CAUGHT!", 172, 900, 180, 70, {
				stroke = 9,
				shadow = Vector2.new(11, 13),
				shadowColor = Color3.fromRGB(150, 0, 16),
				rotation = -6,
			})
			word.holder.Position = UDim2.new(0.5, 0, 0.5, -24)
			new("UIGradient", {
				Color = ColorSequence.new({
					ColorSequenceKeypoint.new(0, WHITE),
					ColorSequenceKeypoint.new(0.5, Color3.fromRGB(255, 250, 200)),
					ColorSequenceKeypoint.new(1, YELLOW),
				}),
				Rotation = 90,
			}, word.label)
			word.scale.Scale = 3.4
			tween(word.scale, 0.3, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)

			-- shine sweep on the lettering
			local shine = label({
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromScale(1, 1),
				Text = "CAUGHT!",
				TextSize = 172,
				TextColor3 = WHITE,
				ZIndex = 73,
			}, word.holder)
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
			for _, at in { 0.35, 1.35 } do
				after(at, function()
					shineGrad.Offset = Vector2.new(-1, 0)
					tween(shineGrad, 0.55, { Offset = Vector2.new(1, 0) }, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut)
				end)
			end

			after(0.26, function()
				shake(g, basePos, 16, 0.32)
				local mid = basePos + UDim2.fromOffset(0, -30)
				shockRing(mid, 200, 1200, YELLOW, 14, 0.6)
				burst(mid, WHITE, 16, 580, 84, 8)
				inkSplash(mid, YELLOW, 14, 380)
				confetti(mid, 46, 470)
			end)

			-- "GOTCHA!" speech burst
			local gotcha = frame({ AnchorPoint = MID, Position = UDim2.new(0.5, 360, 0.5, -190), Size = UDim2.fromOffset(220, 220), Rotation = 12, Visible = false, ZIndex = 76 }, g)
			Comic.star(gotcha, 220, WHITE, 76, { squares = 6, jag = 0.2, ink = 6, rng = rng })
			local gw = Comic.ink(gotcha, "GOTCHA!", 56, 260, 64, 80, { stroke = 5, shadow = Vector2.new(4, 5), color = RED })
			gw.label.TextColor3 = RED
			local gs = uiScale(gotcha, 0.2)
			after(0.55, function()
				gotcha.Visible = true
				tween(gs, 0.16, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			end)

			-- caption box with the name
			local cap = caption(g, "★ " .. name .. " CAUGHT! ★", 34, PAPER, INK, 78, -2)
			cap.Position = UDim2.new(0.5, 0, 0.5, 128)
			cap.Visible = false
			local cs = uiScale(cap, 0.3)
			after(0.5, function()
				cap.Visible = true
				tween(cs, 0.22, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			end)

			-- "TO BE CONTINUED" arrow sliding in from the right
			local arrow = frame({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, 500, 1, -60), Size = UDim2.fromOffset(330, 54), ZIndex = 78 }, g)
			local box = frame({ Size = UDim2.new(1, -40, 1, 0), BackgroundColor3 = Color3.fromRGB(120, 96, 40), BackgroundTransparency = 0, ZIndex = 78 }, arrow)
			stroke(box, INK, 4)
			local tip = frame({
				AnchorPoint = MID,
				Position = UDim2.new(1, -40, 0.5, 0),
				Size = UDim2.fromOffset(38, 38),
				Rotation = 45,
				BackgroundColor3 = Color3.fromRGB(120, 96, 40),
				BackgroundTransparency = 0,
				ZIndex = 77,
			}, arrow)
			stroke(tip, INK, 4)
			local at = label({ Size = UDim2.new(1, -40, 1, 0), Text = "TO BE CONTINUED", TextSize = 30, TextColor3 = Color3.fromRGB(255, 236, 180), ZIndex = 79 }, arrow)
			textInk(at, 3)
			after(1.0, function()
				tween(arrow, 0.3, { Position = UDim2.new(1, -40, 1, -60) }, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)
			end)
		else
			-- deflated: grey lettering that droops, gloom lines, a sweat drop
			local word = Comic.ink(g, "IT GOT AWAY...", 112, 1000, 130, 70, {
				stroke = 6,
				shadow = Vector2.new(6, 7),
				shadowColor = Color3.fromRGB(40, 40, 52),
				rotation = 2,
			})
			word.holder.Position = UDim2.new(0.5, 0, 0.5, -110)
			grad(word.label, WHITE, Color3.fromRGB(150, 156, 170))
			word.scale.Scale = 1.15
			tween(word.holder, 0.7, { Position = UDim2.new(0.5, 0, 0.5, -20), Rotation = 5 }, Enum.EasingStyle.Bounce, Enum.EasingDirection.Out)
			tween(word.scale, 0.7, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
			after(1.5, function()
				tween(word.holder, 0.8, { Position = UDim2.new(0.5, 0, 0.5, 30), Rotation = 8 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end)

			local gloomFade = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0.2), NumberSequenceKeypoint.new(1, 1) })
			for i = 1, 6 do
				local l = frame({
					AnchorPoint = MID,
					Position = UDim2.new(0.5, -250 + i * 72, 0.5, -170),
					Size = UDim2.fromOffset(4, 0),
					BackgroundColor3 = Color3.fromRGB(60, 64, 80),
					BackgroundTransparency = 0.2,
					ZIndex = 66,
				}, g)
				new("UIGradient", { Transparency = gloomFade, Rotation = 90 }, l)
				after(0.3 + i * 0.05, function()
					tween(l, 0.5, { Size = UDim2.fromOffset(4, 130) }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
				end)
			end

			local drop = Comic.drop(g, 40, Color3.fromRGB(150, 210, 255), 80)
			drop.Position = UDim2.new(0.5, 440, 0.5, -110)
			drop.Rotation = 12
			drop.Visible = false
			after(0.6, function()
				drop.Visible = true
				tween(drop, 1.3, { Position = UDim2.new(0.5, 446, 0.5, -40) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end)

			local cap = caption(g, name .. " ESCAPED", 30, Color3.fromRGB(200, 204, 214), Color3.fromRGB(40, 40, 52), 72, -2)
			cap.Position = UDim2.new(0.5, 0, 0.5, 80)
			cap.Visible = false
			after(0.45, function()
				cap.Visible = true
				cap.Position = UDim2.new(0.5, 0, 0.5, 100)
				tween(cap, 0.3, { Position = UDim2.new(0.5, 0, 0.5, 80) }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			end)
		end

		after(if success then 2.1 else 1.9, function()
			tween(g, 0.4, { GroupTransparency = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end)
		after(2.5, function()
			Comic.release(g)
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
		Comic.release(gui)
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
