--!strict
-- Chase QTE UI: the on-screen half of the wild animal chase (docs/CHASE.md),
-- drawn as a western / action-movie overlay. The Controller drives it; this
-- module only draws and reads input.
--
--   local ui = QteUI.new(playerGui)
--   ui:odds({ variant = "Horse_Bay", size = 2.3, finish = "Gold" }?)  -- how lucky this find is, over the close-ups (nil hides)
--   ui:title(profile, chase, { speed = 10, strength = 10 })  -- WANTED poster at the side (~1.6 s)
--   ui:prompt(key, window, onResult)  -- one key prompt; onResult(hit, "Perfect"|"Good"|nil, wrongKey)
--   ui:setProgress(hits, hitsNeeded, misses, missesAllowed, gap)  -- no-op (there is no chase meter)
--   ui:finale(presses, window, onPress, onDone)  -- "HOLD ON!" + Space presses before the fuse burns out
--   ui:result(success, profile, size?)  -- "SUCCESS! You have wrangled a ..." sign with its size / "IT GOT AWAY..." (~2.5 s)
--   ui:hint(text?)  -- small wooden plaque at the bottom (nil hides)
--   ui:mashSoon()   -- the plaque warns that mashing starts in a moment (for this input)
--   ui:tugStart({ timeLimit, onHeave, onBrace? })  -- rope tug-of-war gauge + input (Space heaves, A/D brace)
--   ui:tugUpdate(x, tension, timeLeft)  -- every frame: knot 0 (reeled in) .. 1 (escapes), strain 0..1
--   ui:tugBrace(dir, window, onResult)  -- "IT'S BOLTING LEFT!" prompt; onResult(hit) (one at a time)
--   ui:tugEnd(success)  -- unbinds, "REELED IN!" / "SLIPPED!", removes the gauge
--   ui.timeScale  -- decorative animations; also scales the tug brace window (prompt/finale run in real time)
--   ui:destroy()  -- removes everything and unbinds input (idempotent)
--
-- Look (virtual 1280 x 760 px, scaled to the viewport by a UIScale; shapes
-- come from ./Western, no images):
--   * title: a WANTED poster on weathered parchment slides in on the left and
--     is nailed up: the animal's name and tagline, its Speed and Strength
--     against yours, a reward line and the difficulty in a red ink stamp.
--     It leaves after about 1.3 s so the standoff behind stays clear.
--   * key prompt: the key letter engraved on a brass disc, inside the radial
--     timer ring (bright brass while a hit still counts as Perfect, cream
--     after, flashing red in the last 25%) on a dark leather sheriff star.
--     It spins in like a revolver cylinder. Hit: "PERFECT" / "GOOD" with a
--     lens glint; miss: the badge dulls to iron and drops away.
--   * finale: "HOLD ON!", the Space key on a brass plate, a burning fuse for
--     the time left and a leather strap with 20 brass studs that light up.
--   * result: a hanging wooden sign over a dusty sunburst, or a crooked one
--     for "IT GOT AWAY...".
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
local OddsSign = require(script:WaitForChild("OddsSign"))
local Western = require(script:WaitForChild("Western"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local Goods = require(Shared:WaitForChild("Config"):WaitForChild("Goods"))
local Orders = require(Shared:WaitForChild("Config"):WaitForChild("Orders"))

local QteUI = {}

export type PlayerStats = { speed: number, strength: number }
export type TugDir = "left" | "right"
export type TugOpts = { timeLimit: number, onHeave: () -> (), onBrace: ((dir: TugDir) -> ())? }
export type Ui = {
	timeScale: number,
	odds: (self: Ui, find: OddsSign.Find?) -> (),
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
	result: (self: Ui, success: boolean, profile: AnimalStats.Profile, size: number?) -> (),
	hint: (self: Ui, text: string?) -> (),
	mashSoon: (self: Ui) -> (),
	tugStart: (self: Ui, opts: TugOpts) -> (),
	tugUpdate: (self: Ui, x: number, tension: number, timeLeft: number) -> (),
	tugBrace: (self: Ui, dir: TugDir, window: number, onResult: (hit: boolean) -> ()) -> (),
	tugEnd: (self: Ui, success: boolean) -> (),
	leave: (self: Ui, onLeave: (() -> ())?) -> (),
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

local INK = Western.INK
local CREAM = Western.CREAM
local BRASS = Western.BRASS
local BRASS_LIGHT = Western.BRASS_LIGHT
local BRASS_DARK = Western.BRASS_DARK
local LEATHER = Western.LEATHER
local LEATHER_DARK = Western.LEATHER_DARK
local RED = Western.RED
local SUN = Western.SUN
local GREEN = Western.GREEN
local IRON = Western.IRON
local DUST = Color3.fromRGB(210, 174, 120)
local BLACK = Color3.new(0, 0, 0)

local DISPLAY = Western.DISPLAY
local SERIF = Western.SERIF
local CONDENSED = Western.CONDENSED
local TYPE = Western.TYPE
local SCRIPT = Western.SCRIPT

local PAD_STYLE: { [Enum.KeyCode]: { text: string, color: Color3, shoulder: boolean } } = {
	[Enum.KeyCode.ButtonA] = { text = "A", color = Color3.fromRGB(96, 150, 62), shoulder = false },
	[Enum.KeyCode.ButtonB] = { text = "B", color = Color3.fromRGB(178, 58, 40), shoulder = false },
	[Enum.KeyCode.ButtonX] = { text = "X", color = Color3.fromRGB(58, 104, 168), shoulder = false },
	[Enum.KeyCode.ButtonY] = { text = "Y", color = Color3.fromRGB(210, 160, 44), shoulder = false },
	[Enum.KeyCode.ButtonL1] = { text = "LB", color = Color3.fromRGB(120, 112, 102), shoulder = true },
	[Enum.KeyCode.ButtonR1] = { text = "RB", color = Color3.fromRGB(120, 112, 102), shoulder = true },
	[Enum.KeyCode.ButtonL2] = { text = "LT", color = Color3.fromRGB(120, 112, 102), shoulder = true },
	[Enum.KeyCode.ButtonR2] = { text = "RT", color = Color3.fromRGB(120, 112, 102), shoulder = true },
}

-- Ink colour of the difficulty stamp.
local DIFFICULTY_COLOR: { [string]: Color3 } = {
	Easy = Color3.fromRGB(64, 112, 40),
	Fair = Color3.fromRGB(44, 74, 120),
	Hard = Color3.fromRGB(190, 92, 20),
	Brutal = Color3.fromRGB(160, 22, 16),
}

local TITLE_HOLD = 1.3 -- seconds the WANTED poster stays up before it leaves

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
local new = Western.new
local frame = Western.frame
local corner = Western.corner
local stroke = Western.stroke
local label = Western.label

local function uiScale(parent: Instance, s: number?): UIScale
	return new("UIScale", { Scale = s or 1 }, parent)
end

-- Text at `max` size, shrinking only when it wouldn't fit its box (longer
-- words on some inputs, or a bigger size than the box was laid out for).
local function fitText(l: TextLabel, max: number): UITextSizeConstraint
	l.TextScaled = true
	return new("UITextSizeConstraint", { MaxTextSize = max, MinTextSize = 8 }, l)
end

local function tween(inst: Instance, t: number, props: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	local tw = TweenService:Create(inst, TweenInfo.new(t, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), props)
	tw:Play()
	return tw
end

local function shade(c: Color3, amount: number): Color3
	if amount >= 0 then
		return c:Lerp(Color3.new(1, 1, 1), amount)
	end
	return c:Lerp(BLACK, -amount)
end

local CENTER = Western.CENTER
local MID = Western.MID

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

-- Big lettering with a dark outline (contextual stroke) and an optional
-- vertical gradient fill.
type TitleOpts = { font: Font?, color: Color3?, fill: ColorSequence?, outline: Color3?, outlineSize: number? }
local function title(parent: Instance, text: string, textSize: number, w: number, h: number, z: number, opts: TitleOpts?): (TextLabel, UIScale)
	local o: TitleOpts = opts or {}
	local fill = o.fill
	local l = label({
		AnchorPoint = MID,
		Position = CENTER,
		Size = UDim2.fromOffset(w, h),
		Text = text,
		TextSize = textSize,
		FontFace = o.font or DISPLAY,
		TextColor3 = if fill then Color3.new(1, 1, 1) else (o.color or CREAM),
		ZIndex = z,
	}, parent)
	stroke(l, o.outline or INK, o.outlineSize or 4, 0, true)
	if fill then
		Western.gradient(l, fill, 90)
	end
	return l, uiScale(l)
end

-- Finale fuse / stud heat: cream -> brass -> sun orange.
local function heat(f: number): Color3
	if f < 0.5 then
		return BRASS_LIGHT:Lerp(BRASS, f * 2)
	end
	return BRASS:Lerp(SUN, (f - 0.5) * 2)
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
			BackgroundColor3 = CREAM,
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
	set(1, CREAM)
	return { holder = holder, set = set }
end

-- A key on a brass plate: engraved dark lettering, a darker base below for
-- depth, rivets; gamepad buttons keep their colour under a brass rim; touch
-- shows TAP. Round when w == h.
type Cap = { holder: Frame, face: Frame, label: TextLabel, grad: UIGradient, scale: UIScale, press: () -> () }
-- override: custom lettering (and an optional face colour) instead of the key's own.
type CapOverride = { text: string, color: Color3? }
local function makeCap(parent: Instance, key: Enum.KeyCode, mode: Mode, w: number, h: number, z: number, override: CapOverride?): Cap
	local text: string
	local isRound = w == h
	local fill: ColorSequence = Western.brassColors()
	local textColor = INK
	local radius = math.floor(math.min(w, h) * 0.2)

	if mode == "touch" then
		text = "TAP"
		isRound = true
	elseif mode == "gamepad" then
		local pad = if key == Config.FINALE_KEY then Config.FINALE_GAMEPAD else (Config.GAMEPAD[key] or key)
		local style = PAD_STYLE[pad]
		text = if style then style.text else pad.Name
		local base = if style then style.color else IRON
		isRound = not (style and style.shoulder)
		fill = Western.brassColors(shade(base, 0.35), base, shade(base, -0.45))
		textColor = CREAM
		if not isRound then
			radius = math.floor(h * 0.3)
		end
	else
		text = if key == Enum.KeyCode.Space then "SPACE" else key.Name
	end
	if override then
		text = override.text
		isRound = w == h
		local oc = override.color
		if oc then
			fill = Western.brassColors(shade(oc, 0.35), oc, shade(oc, -0.45))
			textColor = CREAM
		else
			fill = Western.brassColors()
			textColor = INK
		end
	end

	local depth = math.max(6, math.floor(h * 0.08))
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(w, h + depth), ZIndex = z }, parent)
	local scale = uiScale(holder)

	local base = frame({
		Position = UDim2.fromOffset(0, depth),
		Size = UDim2.fromOffset(w, h),
		BackgroundColor3 = BRASS_DARK:Lerp(BLACK, 0.45),
		BackgroundTransparency = 0,
		ZIndex = z,
	}, holder)
	corner(base, if isRound then nil else radius)

	local face = frame({
		Size = UDim2.fromOffset(w, h),
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 0,
		ZIndex = z + 1,
	}, holder)
	corner(face, if isRound then nil else radius)
	local g = Western.gradient(face, fill, 45)
	stroke(face, BRASS_DARK:Lerp(BLACK, 0.4), 3)
	-- inner bevel ring
	local bevel = frame({
		AnchorPoint = MID,
		Position = CENTER,
		Size = UDim2.new(1, -12, 1, -12),
		ZIndex = z + 2,
	}, face)
	corner(bevel, if isRound then nil else math.max(2, radius - 5))
	stroke(bevel, BRASS_DARK, 1.5, 0.35)
	-- rivets
	if isRound then
		for i = 0, 5 do
			local a = math.rad(i * 60 + 30)
			Western.rivet(face, UDim2.new(0.5, math.sin(a) * w * 0.4, 0.5, -math.cos(a) * h * 0.4), math.max(4, w * 0.055), z + 2)
		end
	else
		for _, c in { { 0, 0 }, { 1, 0 }, { 0, 1 }, { 1, 1 } } do
			Western.rivet(face, UDim2.new(c[1], if c[1] == 0 then 12 else -12, c[2], if c[2] == 0 then 12 else -12), 7, z + 2)
		end
	end

	local textSize = math.floor(math.min(h * 0.6, (w - 24) / (#text * 0.72)))
	local font = if #text > 2 then CONDENSED else DISPLAY
	-- light copy below = engraved
	label({
		Position = UDim2.fromOffset(1, 2),
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextSize = textSize,
		TextColor3 = BRASS_LIGHT,
		TextTransparency = if textColor == CREAM then 1 else 0.3,
		FontFace = font,
		ZIndex = z + 3,
	}, face)
	local lbl = label({
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextSize = textSize,
		TextColor3 = textColor,
		FontFace = font,
		ZIndex = z + 4,
	}, face)
	if textColor == CREAM then
		stroke(lbl, INK, 2, 0.2, true)
	end

	local function press()
		face.Position = UDim2.fromOffset(0, depth * 0.85)
		tween(face, 0.14, { Position = UDim2.fromOffset(0, 0) }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		scale.Scale = 0.9
		tween(scale, 0.18, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	end

	return { holder = holder, face = face, label = lbl, grad = g, scale = scale, press = press }
end

local function article(word: string): string
	return if string.find(string.lower(string.sub(word, 1, 1)), "[aeiou]") then "an" else "a"
end

local function fmtStat(v: number): string
	return if v < 10 and math.abs(v - math.round(v)) > 0.05 then string.format("%.1f", v) else tostring(math.round(v))
end

local function commas(n: number): string
	local s = tostring(math.floor(n))
	local out = s
	while true do
		local k
		out, k = string.gsub(out, "^(%d+)(%d%d%d)", "%1,%2")
		if k == 0 then
			break
		end
	end
	return out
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
	-- Edge effects go here: right to the edges of the glass on a phone, notch
	-- included. The buttons and words in `gui` keep clear of the notch.
	local edgeGui: ScreenGui = new("ScreenGui", {
		Name = "FV_ChaseEdges",
		ResetOnSpawn = false,
		IgnoreGuiInset = true,
		ScreenInsets = Enum.ScreenInsets.None,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		DisplayOrder = 59,
	})
	local promptLayer = frame({ Name = "Prompts", Size = UDim2.fromScale(1, 1), ZIndex = 10 }, root)
	local fxLayer = frame({ Name = "Fx", Size = UDim2.fromScale(1, 1), ZIndex = 80 }, root)

	local cameraConn: RBXScriptConnection? = nil
	-- The root's size in virtual px: 1280 x 760 when it fits, wider or
	-- taller when the screen's shape differs, narrow (780 wide) on a phone
	-- held upright, where the scale stops at 0.5 to keep text readable.
	local virtualW, virtualH = VIRTUAL_W, VIRTUAL_H
	local function updateScale()
		local cam = Workspace.CurrentCamera
		local vp = if cam then cam.ViewportSize else Vector2.new(VIRTUAL_W, VIRTUAL_H)
		if vp.X <= 1 or vp.Y <= 1 then
			return
		end
		local s = math.clamp(math.min(vp.X / VIRTUAL_W, vp.Y / VIRTUAL_H), 0.5, 1.4)
		rootScale.Scale = s
		root.Size = UDim2.fromScale(1 / s, 1 / s)
		virtualW, virtualH = vp.X / s, vp.Y / s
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
	edgeGui.Parent = playerGui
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

	-- Soft puffs of dust that billow out from `pos` (root coordinates) and fade.
	local function dustPuff(pos: UDim2, count: number, spread: number, color: Color3?, layer: Instance?)
		local c = color or DUST
		for _ = 1, count do
			local a = rng:NextNumber(-math.pi, 0) -- mostly upward / sideways
			local d = spread * rng:NextNumber(0.35, 1)
			local sz = rng:NextNumber(26, 60)
			local p = frame({
				AnchorPoint = MID,
				Position = pos,
				Size = UDim2.fromOffset(sz * 0.5, sz * 0.5),
				BackgroundColor3 = c:Lerp(Western.BURN, rng:NextNumber(0, 0.25)),
				BackgroundTransparency = 0.45,
				ZIndex = 81,
			}, layer or fxLayer)
			corner(p)
			local t = rng:NextNumber(0.55, 0.9)
			tween(p, t, {
				Position = pos + UDim2.fromOffset(math.cos(a) * d, math.sin(a) * d * 0.55),
				Size = UDim2.fromOffset(sz * 1.6, sz * 1.3),
				BackgroundTransparency = 1,
			}, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			kill(p, t + 0.05)
		end
	end

	-- Anamorphic lens glint: a long horizontal streak, a short vertical one and
	-- a hot core, popping in and fading out.
	local function glint(pos: UDim2, size: number, color: Color3?, layer: Instance?)
		local c = color or BRASS_LIGHT
		local holder = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(2, 2), ZIndex = 88 }, layer or fxLayer)
		local fadeEnds = Western.fades({ { 0, 1 }, { 0.4, 0.5 }, { 0.5, 0 }, { 0.6, 0.5 }, { 1, 1 } })
		local h = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(size * 3, 4), BackgroundColor3 = c, BackgroundTransparency = 0, ZIndex = 88 }, holder)
		new("UIGradient", { Transparency = fadeEnds }, h)
		local v = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(3, size * 0.8), BackgroundColor3 = c, BackgroundTransparency = 0, ZIndex = 88 }, holder)
		new("UIGradient", { Transparency = fadeEnds, Rotation = 90 }, v)
		local core = disc(holder, size * 0.22, CREAM, 0.1, 89)
		local s = uiScale(holder, 0.2)
		tween(s, 0.08, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		after(0.1, function()
			tween(s, 0.32, { Scale = 0.6 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			tween(h, 0.32, { BackgroundTransparency = 1 })
			tween(v, 0.32, { BackgroundTransparency = 1 })
			tween(core, 0.32, { BackgroundTransparency = 1 })
		end)
		kill(holder, 0.45)
	end

	-- A thin ring that widens and fades (a brass ripple, not an ink ring).
	local function ripple(pos: UDim2, from: number, to: number, color: Color3, thick: number, t: number)
		local r = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(from, from), ZIndex = 81 }, fxLayer)
		corner(r)
		local s = stroke(r, color, thick, 0.2)
		tween(r, t, { Size = UDim2.fromOffset(to, to) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		tween(s, t, { Transparency = 1, Thickness = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		kill(r, t + 0.05)
	end

	-- Callout above a prompt: condensed caps with a rule under it.
	local function callout(kind: string, pos: UDim2, sub: string?)
		local perfect, miss = kind == "perfect", kind == "miss"
		local text = if perfect then "PERFECT" elseif miss then "MISSED" else "GOOD"
		local holder = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(420, 110), ZIndex = 84 }, fxLayer)
		local sc = uiScale(holder, 1.35)
		local fill = if perfect
			then Western.colors({ { 0, BRASS_LIGHT }, { 0.55, BRASS }, { 1, BRASS_DARK } })
			elseif miss then Western.colors({ { 0, Color3.fromRGB(230, 120, 96) }, { 1, RED } })
			else Western.colors({ { 0, CREAM }, { 1, Color3.fromRGB(214, 196, 160) } })
		local word = title(holder, text, if perfect then 66 else 58, 420, 72, 86, { font = CONDENSED, fill = fill, outlineSize = 4 })
		word.Position = UDim2.new(0.5, 0, 0, 36)
		local rule = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 76),
			Size = UDim2.fromOffset(0, 3),
			BackgroundColor3 = if miss then RED elseif perfect then BRASS else CREAM,
			BackgroundTransparency = 0,
			ZIndex = 85,
		}, holder)
		stroke(rule, INK, 1.5)
		tween(rule, 0.18, { Size = UDim2.fromOffset(if perfect then 220 else 160, 3) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		if sub then
			local s = label({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0, 96),
				Size = UDim2.fromOffset(400, 26),
				Text = sub,
				TextSize = 24,
				FontFace = TYPE,
				TextColor3 = CREAM,
				ZIndex = 86,
			}, holder)
			stroke(s, INK, 3, 0, true)
		end
		tween(sc, 0.12, { Scale = 1 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		if perfect then
			after(0.04, function()
				glint(pos + UDim2.fromOffset(110, 8), 90)
			end)
		end
		if miss then
			shake(holder, pos, 8, 0.25)
			after(0.5, function()
				tween(holder, 0.3, { Position = pos + UDim2.fromOffset(0, 40) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				tween(word, 0.3, { TextTransparency = 1 })
				tween(rule, 0.3, { BackgroundTransparency = 1 })
			end)
			kill(holder, 0.85)
		else
			tween(holder, 0.7, { Position = pos + UDim2.fromOffset(0, -34) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
			after(0.42, function()
				tween(word, 0.25, { TextTransparency = 1 })
				tween(rule, 0.25, { BackgroundTransparency = 1 })
				local st = word:FindFirstChildOfClass("UIStroke")
				if st then
					tween(st, 0.25, { Transparency = 1 })
				end
			end)
			kill(holder, 0.72)
		end
	end

	---------------------------------------------------------------- hint
	local hintBoard = Western.plank(root, 480, 46, 90, rng)
	local hintBox = hintBoard.holder
	hintBox.Name = "Hint"
	hintBox.AnchorPoint = Vector2.new(0.5, 1)
	-- Above HOLD TO LEAVE (46 tall at 10 from the bottom), which covered its
	-- middle: "CLOSE I[button] READY!" (Studio check, 27 Dec).
	hintBox.Position = UDim2.new(0.5, 0, 1, -66)
	hintBox.Visible = false
	local hintText = label({
		Size = UDim2.fromScale(1, 1),
		Text = " ",
		TextSize = 24,
		FontFace = TYPE,
		TextColor3 = CREAM,
		ZIndex = 96,
	}, hintBoard.board)
	stroke(hintText, INK, 2, 0.2, true)
	fitText(hintText, 24)
	local hintScale = uiScale(hintBox)

	local function hint(_self: Ui, text: string?)
		if destroyed then
			return
		end
		if text and text ~= "" then
			hintText.Text = string.upper(text)
			hintBox.Size = UDim2.fromOffset(math.clamp(#text * 15 + 80, 240, math.min(900, virtualW - 20)), 46)
			hintBox.Visible = true
			hintScale.Scale = 0.7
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

	-- A beat before the tug: what to press, for this input, so the mashing
	-- doesn't come as a surprise. One plaque, gone when the tug starts.
	local function mashSoon(self: Ui)
		local text = if mode == "touch" then "Get ready: tap the screen fast!"
			elseif mode == "gamepad" then "Get ready to mash A!"
			else "Get ready to mash SPACE!"
		hint(self, text)
		task.delay(0.25, function()
			if hintBox.Visible and hintText.Text == string.upper(text) then
				tween(hintScale, 0.12, { Scale = 1.12 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
				task.delay(0.12, function()
					tween(hintScale, 0.18, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				end)
			end
		end)
	end

	---------------------------------------------------------------- odds: how lucky this find is
	local oddsSign: OddsSign.Sign? = nil

	local function odds(_self: Ui, find: OddsSign.Find?)
		if destroyed then
			return
		end
		local old = oddsSign
		oddsSign = nil
		if old then
			tween(old.holder, 0.2, { Position = UDim2.new(0.5, 0, 0, -20) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			kill(old.holder, 0.22)
		end
		if not find then
			return
		end
		local sign = OddsSign.new(root, find, rng)
		oddsSign = sign
		-- It drops in from above once the bar is there.
		sign.holder.Position = UDim2.new(0.5, 0, 0, -20)
		local fitted = virtualH
		after(0.2, function()
			if oddsSign ~= sign then
				return
			end
			OddsSign.fit(sign, virtualH)
			fitted = virtualH
			local home = sign.holder.Position
			sign.holder.Position = UDim2.new(0.5, 0, 0, -20)
			tween(sign.holder, 0.4, { Position = home }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			every(function()
				if oddsSign ~= sign then
					return false
				end
				if virtualH ~= fitted then -- the phone was turned
					fitted = virtualH
					OddsSign.fit(sign, virtualH)
				end
				return true
			end)
		end)
	end

	---------------------------------------------------------------- title: WANTED poster
	local titleGroup: Frame? = nil

	local function showTitle(_self: Ui, profile: AnimalStats.Profile, chase: Difficulty.Chase, playerStats: PlayerStats)
		if destroyed then
			return
		end
		local oldTitle = titleGroup
		if oldTitle then
			oldTitle:Destroy()
		end
		local PW, PH = 360, 486
		local home = UDim2.new(0, 56 + PW / 2, 0.5, 4)
		local g = frame({ Name = "Wanted", AnchorPoint = MID, Position = home + UDim2.fromOffset(-PW - 160, -30), Size = UDim2.fromOffset(PW, PH), Rotation = -14, ZIndex = 30 }, root)
		titleGroup = g
		local poster = Western.parchment(g, PW, PH, 30, rng)
		poster.holder.Position = CENTER
		local sheet = poster.sheet
		local Z = 36

		local function text(t: string, y: number, h: number, size: number, font: Font, color: Color3?, align: Enum.TextXAlignment?, x: number?, w: number?): TextLabel
			return label({
				AnchorPoint = Vector2.new(if align == Enum.TextXAlignment.Left then 0 elseif align == Enum.TextXAlignment.Right then 1 else 0.5, 0),
				Position = UDim2.new(if align == nil then 0.5 else 0, x or 0, 0, y),
				Size = UDim2.fromOffset(w or PW - 36, h),
				Text = t,
				TextSize = size,
				FontFace = font,
				TextColor3 = color or INK,
				TextXAlignment = align or Enum.TextXAlignment.Center,
				TextScaled = false,
				TextWrapped = false,
				ZIndex = Z,
			}, sheet)
		end

		local wanted = text("WANTED", 14, 70, 70, DISPLAY)
		wanted.TextTransparency = 0.05
		Western.rule(sheet, 92, PW - 60, Z)
		text("FOR WRANGLING, ALIVE", 102, 20, 17, TYPE)
		local name = string.upper(profile.cinematic.displayName)
		local nm = text(name, 124, 46, 40, DISPLAY, Western.RED_INK)
		nm.TextScaled = true
		new("UITextSizeConstraint", { MaxTextSize = 40, MinTextSize = 18 }, nm)
		local tag = profile.cinematic.tagline
		if tag ~= "" then
			text("\"" .. tag .. "\"", 172, 28, 24, SCRIPT, Western.BURN)
		end
		Western.rule(sheet, 212, PW - 60, Z)

		-- stats table: stat | YOU | IT | verdict
		local colYou, colIt = 168, 228
		local function head(t: string, x: number)
			label({
				AnchorPoint = Vector2.new(0.5, 0),
				Position = UDim2.fromOffset(x, 224),
				Size = UDim2.fromOffset(60, 20),
				Text = t,
				TextSize = 17,
				FontFace = CONDENSED,
				TextColor3 = Western.BURN,
				ZIndex = Z,
			}, sheet)
		end
		head("YOU", colYou)
		head("IT", colIt)
		local function verdict(you: number, it: number, better: string, worse: string): (string, Color3)
			local ratio = you / math.max(it, 0.1)
			if ratio >= 1.05 then
				return better, Color3.fromRGB(56, 104, 34)
			elseif ratio <= 1 / 1.05 then
				return worse, Western.RED_INK
			end
			return "EVEN", Western.BURN
		end
		local function row(y: number, stat: string, you: number, it: number, better: string, worse: string)
			text(stat, y, 32, 26, CONDENSED, INK, Enum.TextXAlignment.Left, 24, 120)
			for _, c in { { colYou, you }, { colIt, it } } do
				label({
					AnchorPoint = Vector2.new(0.5, 0),
					Position = UDim2.fromOffset(c[1], y),
					Size = UDim2.fromOffset(60, 32),
					Text = fmtStat(c[2]),
					TextSize = 28,
					FontFace = SERIF,
					TextColor3 = INK,
					ZIndex = Z,
				}, sheet)
			end
			local word, color = verdict(you, it, better, worse)
			local v = text(word, y + 5, 24, 17, TYPE, color, Enum.TextXAlignment.Left, 262, 92)
			v.Visible = false
			after(0.35 + y * 0.0008, function()
				v.Visible = true
				local s = uiScale(v, 1.6)
				tween(s, 0.14, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			end)
			frame({
				Position = UDim2.fromOffset(22, y + 34),
				Size = UDim2.fromOffset(PW - 44, 1),
				BackgroundColor3 = Western.BURN,
				BackgroundTransparency = 0.6,
				ZIndex = Z,
			}, sheet)
		end
		row(250, "SPEED", playerStats.speed, profile.speed, "FASTER", "SLOWER")
		row(292, "STRENGTH", playerStats.strength, profile.strength, "STRONGER", "WEAKER")
		Western.rule(sheet, 346, PW - 60, Z)

		-- reward: what the trader pays for one ordinary item from this animal
		local good = Goods.forSpecies(profile.species)
		text(if good then "REWARD, PER ITEM" else "REWARD", 358, 20, 18, TYPE)
		text(if good then "$" .. commas(Orders.price(good.id)) else "IT'S YOURS", 378, 50, 46, DISPLAY)

		-- difficulty: red ink rubber stamp, slammed on
		local diffColor = DIFFICULTY_COLOR[chase.label] or Western.RED_INK
		local stamp = frame({
			AnchorPoint = MID,
			Position = UDim2.new(1, -78, 1, -48),
			Size = UDim2.fromOffset(150, 70),
			Rotation = -11,
			Visible = false,
			ZIndex = Z + 2,
		}, sheet)
		local worn = Western.fades({ { 0, 0.1 }, { 0.2, 0 }, { 0.33, 0.4 }, { 0.47, 0.05 }, { 0.66, 0 }, { 0.76, 0.35 }, { 0.9, 0 }, { 1, 0.2 } })
		local outer = stroke(stamp, diffColor, 4)
		new("UIGradient", { Transparency = worn, Rotation = 30 }, outer)
		local inner = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.new(1, -10, 1, -10), ZIndex = Z + 2 }, stamp)
		local innerStroke = stroke(inner, diffColor, 1.5)
		new("UIGradient", { Transparency = worn, Rotation = -60 }, innerStroke)
		local kick = label({
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, 7),
			Size = UDim2.new(1, 0, 0, 14),
			Text = "DIFFICULTY",
			TextSize = 14,
			FontFace = TYPE,
			TextColor3 = diffColor,
			ZIndex = Z + 3,
		}, stamp)
		new("UIGradient", { Transparency = worn }, kick)
		local word = label({
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -3),
			Size = UDim2.new(1, -12, 0, 40),
			Text = string.upper(chase.label),
			TextSize = 38,
			FontFace = CONDENSED,
			TextColor3 = diffColor,
			ZIndex = Z + 3,
		}, stamp)
		new("UIGradient", { Transparency = worn, Rotation = 10 }, word)
		local stampScale = uiScale(stamp, 2.4)

		-- a nail at the top
		local nail = Western.rivet(g, UDim2.new(0.5, 0, 0, 14), 16, Z + 4, IRON)
		nail.Visible = false

		-- in: slide from the left, settle with a slight tilt, get nailed up
		tween(g, 0.32, { Position = home, Rotation = -2.5 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		after(0.3, function()
			nail.Visible = true
			local ns = uiScale(nail, 2)
			tween(ns, 0.1, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			shake(g, home, 5, 0.18, 1.2)
			dustPuff(home + UDim2.fromOffset(0, -PH / 2 + 14), 5, 60)
		end)
		after(0.52, function()
			stamp.Visible = true
			tween(stampScale, 0.09, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			after(0.09, function()
				shake(g, home, 4, 0.16)
			end)
		end)

		-- out: torn down to the left after the hold
		after(TITLE_HOLD, function()
			tween(g, 0.3, { Position = home + UDim2.fromOffset(-PW - 220, 60), Rotation = -16 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end)
		after(TITLE_HOLD + 0.35, function()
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
		local spreadX, spreadY = if m == "touch" then 230 else 110, if m == "touch" then 60 else 30
		local basePos = UDim2.new(0.5, rng:NextNumber(-spreadX, spreadX), 0.64, rng:NextNumber(-spreadY, spreadY))
		local size = 320
		local tilt = rng:NextNumber(-5, 5)
		local fromSide = if promptCount % 2 == 0 then 1 else -1

		local group: CanvasGroup = new("CanvasGroup", {
			Name = "Prompt",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(size, size),
			BackgroundTransparency = 1,
			GroupTransparency = 0.6,
			ZIndex = 10,
		}, promptLayer)
		local gScale = uiScale(group, 1.3)
		tween(gScale, 0.15, { Scale = 1 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		tween(group, 0.12, { GroupTransparency = 0 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)

		-- dark leather sheriff star (brass-rimmed) behind the timer ring; it
		-- spins in like a revolver cylinder
		local star = Western.sheriffStar(group, 292, LEATHER, 1, BRASS_DARK)
		star.holder.Rotation = fromSide * -60
		tween(star.holder, 0.22, { Rotation = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		disc(group, 192, LEATHER_DARK, 0, 3) -- dark backdrop keeps the ring readable
		local ring = radial(group, 178, 4)
		local inner = disc(group, 150, LEATHER_DARK, 0, 5)
		stroke(inner, BRASS_DARK, 2)
		-- brass diamond where Perfect ends
		local perfectAngle = math.rad((1 - Config.PERFECT_FRACTION) * 360)
		local tick = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, math.sin(perfectAngle) * 82, 0.5, -math.cos(perfectAngle) * 82),
			Size = UDim2.fromOffset(14, 14),
			Rotation = 45,
			BackgroundColor3 = BRASS_LIGHT,
			BackgroundTransparency = 0,
			ZIndex = 6,
		}, group)
		stroke(tick, INK, 2)
		-- approach ring
		local approach = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(size - 10, size - 10), ZIndex = 7 }, group)
		corner(approach)
		local approachStroke = stroke(approach, CREAM, 4, 0.2)

		local capSize = if m == "touch" then 128 else 116
		local cap = makeCap(group, key, m, capSize, capSize, 8)
		cap.holder.Position = UDim2.new(0.5, 0, 0.5, -3)
		-- the tilt lives on the cap, not the group: the ring's half-disc clipping
		-- would break under a rotated ancestor
		cap.holder.Rotation = tilt + fromSide * 40
		tween(cap.holder, 0.22, { Rotation = tilt }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		dustPuff(basePos + UDim2.fromOffset(0, 120), 4, 90, nil, promptLayer)

		local t0 = os.clock()
		local done = false

		local function finishVisual(hit: boolean, quality: string?, wrong: boolean, cancelled: boolean)
			approach.Visible = false
			if cancelled then
				tween(group, 0.12, { GroupTransparency = 1 })
				kill(group, 0.15)
				return
			end
			local textPos = basePos + UDim2.fromOffset(0, -180)
			if hit then
				local perfect = quality == "Perfect"
				local accent = if perfect then BRASS_LIGHT else GREEN
				cap.grad.Color = if perfect then Western.brassColors(Color3.fromRGB(255, 246, 210), BRASS_LIGHT, BRASS) else Western.brassColors(shade(GREEN, 0.4), GREEN, shade(GREEN, -0.4))
				ring.set(1, accent)
				star.recolor(if perfect then BRASS else LEATHER)
				cap.press()
				tween(gScale, 0.3, { Scale = 1.25 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
				after(0.08, function()
					tween(group, 0.22, { GroupTransparency = 1 })
				end)
				ripple(basePos, 180, if perfect then 420 else 300, if perfect then BRASS_LIGHT else CREAM, if perfect then 5 else 3, 0.35)
				dustPuff(basePos + UDim2.fromOffset(0, 90), if perfect then 8 else 5, 170)
				if perfect then
					glint(basePos + UDim2.fromOffset(-38, -40), 120)
				end
				callout(if perfect then "perfect" else "good", textPos)
				kill(group, 0.4)
			else
				cap.grad.Color = Western.brassColors(Color3.fromRGB(150, 140, 128), IRON, Color3.fromRGB(36, 32, 30))
				cap.label.TextColor3 = Color3.fromRGB(200, 70, 50)
				ring.holder.Visible = false
				star.recolor(Color3.fromRGB(60, 50, 44))
				inner.BackgroundColor3 = Color3.fromRGB(60, 14, 8)
				-- a crack across the plate
				for _, c in { { -0.1, -0.06, 58, 34 }, { 0.12, 0.1, 46, -50 } } do
					frame({
						AnchorPoint = MID,
						Position = UDim2.fromScale(0.5 + c[1], 0.5 + c[2]),
						Size = UDim2.fromOffset(c[3], 3),
						Rotation = c[4],
						BackgroundColor3 = INK,
						BackgroundTransparency = 0.1,
						ZIndex = 20,
					}, cap.face)
				end
				shake(group, basePos, 12, 0.28)
				after(0.3, function()
					tween(group, 0.35, { Position = basePos + UDim2.fromOffset(0, 60), GroupTransparency = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
					tween(gScale, 0.35, { Scale = 0.85 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				end)
				dustPuff(basePos + UDim2.fromOffset(0, 110), 6, 150, Color3.fromRGB(150, 120, 90))
				callout("miss", textPos, if wrong then "wrong key" else "too slow")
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
				color = BRASS_LIGHT
			elseif p > 0.25 then
				color = CREAM
			else
				color = CREAM:Lerp(RED, 0.6 + 0.4 * math.sin(now * 40))
			end
			ring.set(p, color)
			local s = 158 + (size - 10 - 158) * p
			approach.Size = UDim2.fromOffset(s, s)
			approachStroke.Color = color
			approachStroke.Transparency = 0.2 + 0.5 * (1 - p)
			if p < 0.25 then
				cap.scale.Scale = 1 + 0.05 * math.abs(math.sin(now * 22))
				inner.BackgroundColor3 = LEATHER_DARK:Lerp(RED, 0.45 * (1 - p / 0.25))
			end
			return true
		end)
	end

	---------------------------------------------------------------- chase meter (removed)
	-- The chase has no on-screen meter any more (the owner asked for the bar at
	-- the top to go); the camera and the effects show how close you are.
	local function setProgress(_self: Ui, _hits: number, _hitsNeeded: number, _misses: number, _missesAllowed: number, _gap: number) end

	---------------------------------------------------------------- finale: HOLD ON!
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
		local W, H = 900, 470

		-- heat vignette: dark, sun-scorched edges that close in as you press
		local heatLayer = frame({ Name = "Heat", Size = UDim2.fromScale(1, 1), ZIndex = 35 }, edgeGui)
		local edgeFade = Western.fades({ { 0, 0 }, { 0.5, 0.6 }, { 1, 1 } })
		local edges: { { f: Frame, horiz: boolean } } = {}
		for _, spec in {
			{ Vector2.new(0, 0), UDim2.fromScale(0, 0), 90, true },
			{ Vector2.new(0, 1), UDim2.fromScale(0, 1), 270, true },
			{ Vector2.new(0, 0), UDim2.fromScale(0, 0), 0, false },
			{ Vector2.new(1, 0), UDim2.fromScale(1, 0), 180, false },
		} do
			local e = frame({
				AnchorPoint = spec[1] :: Vector2,
				Position = spec[2] :: UDim2,
				Size = if spec[4] then UDim2.new(1, 0, 0, 0) else UDim2.new(0, 0, 1, 0),
				BackgroundColor3 = Color3.new(1, 1, 1),
				BackgroundTransparency = 0,
				ZIndex = 35,
			}, heatLayer)
			new("UIGradient", {
				Transparency = edgeFade,
				Rotation = spec[3] :: number,
				Color = Western.colors({ { 0, LEATHER_DARK }, { 0.55, Color3.fromRGB(150, 70, 20) }, { 1, SUN } }),
			}, e)
			table.insert(edges, { f = e, horiz = spec[4] :: boolean })
		end

		local g: CanvasGroup = new("CanvasGroup", {
			Name = "Finale",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(W, H),
			BackgroundTransparency = 1,
			ZIndex = 40,
		}, root)
		local gScale = uiScale(g, 0.6)
		tween(gScale, 0.26, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)

		-- the shout
		local shoutText = "HOLD ON!"
		local headerHome = UDim2.new(0.5, 0, 0, 62)
		local headerHolder = frame({ AnchorPoint = MID, Position = headerHome, Size = UDim2.fromOffset(860, 110), ZIndex = 50 }, g)
		local header, headerScale = title(headerHolder, shoutText, 100, 860, 110, 50, {
			fill = Western.colors({ { 0, CREAM }, { 0.5, BRASS_LIGHT }, { 1, BRASS } }),
			outlineSize = 5,
		})
		local headerGrad = header:FindFirstChildOfClass("UIGradient") :: UIGradient
		local subText = if m == "touch" then "TAP AS FAST AS YOU CAN" elseif m == "gamepad" then "PRESS A AS FAST AS YOU CAN" else "PRESS SPACE AS FAST AS YOU CAN"
		local sub = label({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 124),
			Size = UDim2.fromOffset(700, 26),
			Text = subText,
			TextSize = 24,
			FontFace = TYPE,
			TextColor3 = CREAM,
			ZIndex = 50,
		}, g)
		stroke(sub, INK, 3, 0, true)

		-- key on slowly turning sun rays
		local capY = 228
		local rayHolder = frame({ AnchorPoint = MID, Position = UDim2.new(0.5, 0, 0, capY), Size = UDim2.fromOffset(2, 2), ZIndex = 42 }, g)
		local rays = Western.rays(rayHolder, 14, 420, 30, SUN, 0.55, 42)
		local raysScale = uiScale(rayHolder)
		local cap = if m == "keyboard"
			then makeCap(g, Config.FINALE_KEY, m, 290, 86, 46)
			elseif m == "gamepad" then makeCap(g, Config.FINALE_KEY, m, 112, 112, 46)
			else makeCap(g, Config.FINALE_KEY, m, 150, 150, 46)
		cap.holder.Position = UDim2.new(0.5, 0, 0, capY)

		-- timer: a burning fuse
		local barW, barH, barY = 720, 50, 420
		local fuseY = 350
		local timeLabel = label({
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.new(0.5, -barW / 2, 0, 318),
			Size = UDim2.fromOffset(160, 34),
			Text = string.format("%.1fs", window),
			TextSize = 32,
			FontFace = CONDENSED,
			TextColor3 = CREAM,
			TextXAlignment = Enum.TextXAlignment.Left,
			ZIndex = 52,
		}, g)
		stroke(timeLabel, INK, 3, 0, true)
		local countLabel = label({
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(0.5, barW / 2, 0, 314),
			Size = UDim2.fromOffset(220, 46),
			Text = "0/" .. presses,
			TextSize = 42,
			FontFace = CONDENSED,
			TextColor3 = CREAM,
			TextXAlignment = Enum.TextXAlignment.Right,
			ZIndex = 52,
		}, g)
		stroke(countLabel, INK, 4, 0, true)
		local countScale = uiScale(countLabel)

		local fuseTrack = frame({
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.new(0.5, -barW / 2, 0, fuseY),
			Size = UDim2.fromOffset(barW, 4),
			BackgroundColor3 = Color3.fromRGB(40, 26, 14),
			BackgroundTransparency = 0.35,
			ZIndex = 51,
		}, g)
		corner(fuseTrack)
		local fuse = frame({
			Size = UDim2.new(1, 0, 0, 10),
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.fromScale(0, 0.5),
			BackgroundColor3 = Color3.new(1, 1, 1),
			BackgroundTransparency = 0,
			ZIndex = 52,
		}, fuseTrack)
		corner(fuse)
		stroke(fuse, INK, 2)
		-- twisted cord: hard stripes
		do
			local kps: { ColorSequenceKeypoint } = {}
			local n = 9 -- ColorSequence takes at most 20 keypoints
			for i = 0, n - 1 do
				local c = if i % 2 == 0 then Western.ROPE else Western.ROPE:Lerp(Western.BURN, 0.45)
				table.insert(kps, ColorSequenceKeypoint.new(i / n, c))
				table.insert(kps, ColorSequenceKeypoint.new(math.min(1, (i + 1) / n - 0.001), c))
			end
			kps[#kps] = ColorSequenceKeypoint.new(1, kps[#kps].Value)
			new("UIGradient", { Color = ColorSequence.new(kps), Rotation = 0 }, fuse)
		end
		-- the spark at the burning end
		local spark = frame({ AnchorPoint = MID, Position = UDim2.fromScale(1, 0.5), Size = UDim2.fromOffset(2, 2), ZIndex = 54 }, fuseTrack)
		local sparkGlow = disc(spark, 46, SUN, 0.55, 54)
		local sparkCore = disc(spark, 16, CREAM, 0, 55)
		local sparkBits: { Frame } = {}
		for i = 1, 6 do
			local b = frame({
				AnchorPoint = Vector2.new(0, 0.5),
				Position = CENTER,
				Size = UDim2.fromOffset(16, 2),
				Rotation = i * 60,
				BackgroundColor3 = BRASS_LIGHT,
				BackgroundTransparency = 0,
				ZIndex = 55,
			}, spark)
			table.insert(sparkBits, b)
		end

		-- presses: a leather strap with brass studs
		local strap = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, barY),
			Size = UDim2.fromOffset(barW, barH),
			BackgroundColor3 = Color3.new(1, 1, 1),
			BackgroundTransparency = 0,
			ZIndex = 52,
		}, g)
		corner(strap, 10)
		Western.gradient(strap, Western.colors({ { 0, shade(LEATHER, 0.15) }, { 0.5, LEATHER }, { 1, LEATHER_DARK } }), 90)
		local strapStroke = stroke(strap, LEATHER_DARK:Lerp(BLACK, 0.4), 3)
		local strapScale = uiScale(strap)
		-- stitching
		for _, y in { 5, barH - 6 } do
			local st = frame({
				Position = UDim2.fromOffset(12, y),
				Size = UDim2.new(1, -24, 0, 1),
				BackgroundColor3 = Western.ROPE,
				BackgroundTransparency = 0.35,
				ZIndex = 53,
			}, strap)
			local kps: { NumberSequenceKeypoint } = {}
			local n = 9
			for i = 0, n - 1 do
				local t0 = i / n
				table.insert(kps, NumberSequenceKeypoint.new(t0, 0))
				table.insert(kps, NumberSequenceKeypoint.new(t0 + 0.5 / n, 1))
			end
			table.insert(kps, NumberSequenceKeypoint.new(1, 1))
			-- keypoints must be strictly sorted with first 0 / last 1
			new("UIGradient", { Transparency = NumberSequence.new(kps) }, st)
		end
		local pad, gap = 10, 4
		local segW = (barW - pad * 2 - gap * (presses - 1)) / presses
		local studSize = math.min(segW, barH - 16)
		local studs: { Frame } = {}
		for i = 1, presses do
			local stud = frame({
				AnchorPoint = MID,
				Position = UDim2.fromOffset(pad + (i - 1) * (segW + gap) + segW / 2, barH / 2),
				Size = UDim2.fromOffset(studSize, studSize),
				BackgroundColor3 = Color3.fromRGB(60, 40, 26),
				BackgroundTransparency = 0,
				ZIndex = 54,
			}, strap)
			corner(stud)
			stroke(stud, LEATHER_DARK, 1.5)
			uiScale(stud)
			table.insert(studs, stud)
		end
		-- glint sweep along the strap every 5 presses
		local sweep = frame({ Size = UDim2.fromScale(1, 1), BackgroundColor3 = CREAM, BackgroundTransparency = 0, ZIndex = 56 }, strap)
		corner(sweep, 10)
		local sweepGrad: UIGradient = new("UIGradient", {
			Rotation = 20,
			Offset = Vector2.new(-1.2, 0),
			Transparency = Western.fades({ { 0, 1 }, { 0.42, 1 }, { 0.5, 0.35 }, { 0.58, 1 }, { 1, 1 } }),
		}, sweep)

		local t0 = os.clock()
		local count = 0
		local done = false
		local kick = 0

		local function studPos(i: number): UDim2
			local x = -W / 2 + (W - barW) / 2 + pad + (i - 1) * (segW + gap) + segW / 2
			return basePos + UDim2.fromOffset(x, -H / 2 + barY)
		end

		local function killHeat(t: number)
			for _, e in edges do
				tween(e.f, t, { BackgroundTransparency = 1 })
			end
			kill(heatLayer, t + 0.05)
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
			headerHolder.Position = headerHome
			spark.Visible = false
			if success then
				for i, stud in studs do
					after(0.015 * i, function()
						stud.BackgroundColor3 = BRASS_LIGHT
						tween(stud, 0.25, { BackgroundColor3 = BRASS })
					end)
				end
				header.Text = "GOT 'EM!"
				headerScale.Scale = 1.4
				tween(headerScale, 0.25, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				sweepGrad.Offset = Vector2.new(-1.2, 0)
				tween(sweepGrad, 0.4, { Offset = Vector2.new(1.2, 0) }, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut)
				local mid = basePos + UDim2.fromOffset(0, -H / 2 + barY)
				glint(mid + UDim2.fromOffset(barW * 0.3, 0), 160)
				dustPuff(mid, 12, 380)
				killHeat(0.35)
				after(0.55, function()
					tween(g, 0.25, { GroupTransparency = 1 })
					tween(gScale, 0.25, { Scale = 1.08 })
				end)
				kill(g, 0.85)
			else
				for _, stud in studs do
					tween(stud, 0.2, { BackgroundColor3 = IRON })
				end
				if notify then
					header.Text = "TOO SLOW!"
				end
				headerGrad.Color = Western.colors({ { 0, Color3.fromRGB(220, 206, 186) }, { 1, Color3.fromRGB(150, 138, 124) } })
				shake(g, basePos, 12, 0.35)
				killHeat(0.25)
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
			local stud = studs[count]
			if stud then
				stud.BackgroundColor3 = CREAM
				tween(stud, 0.18, { BackgroundColor3 = c })
				local s = stud:FindFirstChildOfClass("UIScale")
				if s then
					s.Scale = 1.5
					tween(s, 0.2, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				end
				if count % 2 == 0 then
					dustPuff(studPos(count) + UDim2.fromOffset(0, -18), 1, 40)
				end
			end
			cap.press()
			raysScale.Scale = 1.15
			tween(raysScale, 0.16, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			countLabel.Text = count .. "/" .. presses
			countLabel.TextColor3 = c
			countScale.Scale = 1.3
			tween(countScale, 0.15, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			if count % 5 == 0 and count < presses then
				sweepGrad.Offset = Vector2.new(-1.2, 0)
				tween(sweepGrad, 0.35, { Offset = Vector2.new(1.2, 0) }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
				glint(studPos(count), 70)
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
				fuse.Size = UDim2.new(0, 0, 0, 10)
				timeLabel.Text = "0.0s"
				finish(false, true)
				return false
			end
			local frac = remaining / window
			fuse.Size = UDim2.new(frac, 0, 0, 10)
			spark.Position = UDim2.fromScale(frac, 0.5)
			timeLabel.Text = string.format("%.1fs", remaining)
			-- the spark sputters; red and frantic in the last quarter
			local low = frac <= 0.25
			local flick = 0.5 + 0.5 * math.sin(now * (if low then 55 else 30))
			sparkGlow.Size = UDim2.fromOffset(36 + 20 * flick, 36 + 20 * flick)
			sparkGlow.BackgroundColor3 = if low then RED:Lerp(SUN, flick) else SUN
			sparkCore.BackgroundTransparency = 0.1 * flick
			for i, b in sparkBits do
				b.Rotation = i * 60 + rng:NextNumber(-25, 25)
				b.Size = UDim2.fromOffset(rng:NextNumber(8, if low then 30 else 20), 2)
			end
			if low then
				local on = math.floor(now * 10) % 2 == 0
				timeLabel.TextColor3 = if on then Color3.fromRGB(255, 96, 64) else CREAM
				strapStroke.Color = if on then RED else LEATHER_DARK:Lerp(BLACK, 0.4)
			end
			kick = kick * math.exp(-dt * 12)
			local f = count / presses
			local ts = decoScale()

			-- the shout trembles harder as the strap fills
			local mag = 1 + 6 * f + 6 * kick
			headerHolder.Position = headerHome + UDim2.fromOffset(rng:NextNumber(-mag, mag), rng:NextNumber(-mag, mag))
			headerScale.Scale = 1 + 0.02 * math.sin(decoT * 10) + 0.12 * kick
			strapScale.Scale = 1 + 0.04 * kick
			rays.Rotation += dt * ts * (10 + 60 * f)

			-- heat: edges thicken and glow
			local heatK = math.clamp(0.15 + 0.85 * f + 0.2 * kick, 0, 1.2)
			for _, e in edges do
				local th = (50 + 190 * heatK) * rootScale.Scale -- edgeGui has no scale of its own
				e.f.Size = if e.horiz then UDim2.new(1, 0, 0, th) else UDim2.new(0, th, 1, 0)
				e.f.BackgroundTransparency = 1 - math.clamp(0.25 + 0.5 * heatK, 0, 0.8)
			end
			return true
		end)
	end

	---------------------------------------------------------------- tug-of-war on the lasso rope
	-- The chase is a tug-of-war: mash Space (A / RT, or the HAUL button) to
	-- haul the rope in; when the animal bolts to one side, press that side's
	-- key (A / D, arrows, D-pad, a stick flick, or the side buttons) to brace.
	-- The gauge sits in the lower middle: a braided rope from the player's
	-- badge (left, "HAUL IN") to the animal's (right, "LOOSE!") with a brass
	-- knot at x (0 = reeled in, 1 = it escapes) and a pocket watch for the time.
	type ActiveBrace = { dir: TugDir, press: (dir: TugDir) -> (), cancel: (notify: boolean) -> () }
	type ActiveTug = {
		heave: () -> (),
		brace: (dir: TugDir) -> (),
		update: (x: number, tension: number, timeLeft: number) -> (),
		jolt: (good: boolean) -> (),
		finish: (success: boolean, flourish: boolean) -> (),
	}
	local activeTug: ActiveTug? = nil
	local activeBrace: ActiveBrace? = nil
	local tugBound = false
	local tugLayer = frame({ Name = "Tug", Size = UDim2.fromScale(1, 1), ZIndex = 25 }, root)

	local TUG_ACTION = ACTION .. "_Tug"
	local HEAVE_KEYS = { Enum.KeyCode.Space, Enum.KeyCode.ButtonA, Enum.KeyCode.ButtonR2 }
	local LEFT_KEYS = { Enum.KeyCode.A, Enum.KeyCode.Left, Enum.KeyCode.DPadLeft }
	local RIGHT_KEYS = { Enum.KeyCode.D, Enum.KeyCode.Right, Enum.KeyCode.DPadRight }
	local TUG_KEYS: { Enum.KeyCode } = { Enum.KeyCode.Thumbstick1 }
	for _, list in { HEAVE_KEYS, LEFT_KEYS, RIGHT_KEYS } do
		for _, k in list do
			table.insert(TUG_KEYS, k)
		end
	end

	local GAUGE_W, GAUGE_H = 840, 196
	local GAUGE_POS = UDim2.new(0.5, 0, 1, -64)
	local ROPE_X0, ROPE_LEN, ROPE_Y = 100, 640, 140
	local ROPE_SEGS = 32
	local ZONE = 0.08
	local ROPE_LIGHT = Western.ROPE:Lerp(CREAM, 0.45)
	local ROPE_DARK = Western.ROPE:Lerp(Western.BURN, 0.55)
	local WARM = Color3.fromRGB(255, 150, 96)
	local HOT = Color3.fromRGB(255, 92, 60)

	-- The tug's layout on narrow screens (a phone held upright, or a small
	-- one): the gauge shrinks to the root's width, the LEFT / RIGHT buttons
	-- and the bolt prompt stay above it, and "TAP!" goes above the gauge's
	-- middle when there's no room beside it. On PC and wide phones (where
	-- everything already fit) nothing moves. Only the look changes: the
	-- tug's pace, and the tap areas' size, stay the same.
	-- Alex, 27 Dec: "make the bar and the text bigger". Up to 1.3x where
	-- the bolt prompt still fits above it at 0.9 or more; never below 1x
	-- (or the width) on short screens, which keep the size they had.
	local TUG_BIG = 1.3
	local function gaugeFit(): number
		local byWidth = (virtualW - 20) / GAUGE_W
		local byHeight = (virtualH - 64 - 10 - 40 - 450 * 0.9) / GAUGE_H
		return math.min(byWidth, math.max(1, math.min(TUG_BIG, byHeight)))
	end
	-- Root y (from the top) of the gauge's top edge.
	local function gaugeTop(): number
		return virtualH - 64 - GAUGE_H * gaugeFit()
	end

	-- A point inside the gauge, in root coordinates.
	local function gaugePt(lx: number, ly: number): UDim2
		local k = gaugeFit()
		return GAUGE_POS + UDim2.fromOffset((lx - GAUGE_W / 2) * k, (ly - GAUGE_H) * k)
	end

	-- Big condensed shout ("BRACED!", "YANKED!", "REELED IN!", "SLIPPED!").
	local function shout(text: string, pos: UDim2, good: boolean, textSize: number, hold: number)
		local holder = frame({ AnchorPoint = MID, Position = pos, Size = UDim2.fromOffset(620, 120), ZIndex = 84 }, fxLayer)
		local sc = uiScale(holder, 1.6)
		local fill = if good
			then Western.colors({ { 0, Color3.fromRGB(255, 246, 210) }, { 0.45, BRASS_LIGHT }, { 1, BRASS } })
			else Western.colors({ { 0, Color3.fromRGB(246, 140, 106) }, { 1, RED } })
		local word = title(holder, text, textSize, 620, 110, 86, { font = CONDENSED, fill = fill, outlineSize = 5 })
		tween(sc, 0.14, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		if good then
			after(0.05, function()
				glint(pos + UDim2.fromOffset(textSize * 1.4, -textSize * 0.15), textSize * 1.5)
			end)
			tween(holder, hold + 0.3, { Position = pos + UDim2.fromOffset(0, -28) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		else
			shake(holder, pos, 16, 0.4, 5)
			after(hold, function()
				tween(holder, 0.3, { Position = pos + UDim2.fromOffset(0, 40) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end)
		end
		after(hold, function()
			tween(word, 0.28, { TextTransparency = 1 })
			local st = word:FindFirstChildOfClass("UIStroke")
			if st then
				tween(st, 0.28, { Transparency = 1 })
			end
		end)
		kill(holder, hold + 0.35)
	end

	local function tugHintText(m: Mode): (string, string)
		if m == "touch" then
			return "TAP THE SCREEN FAST TO HAUL IT IN!", "TAP LEFT / RIGHT TO BRACE WHEN IT BOLTS"
		elseif m == "gamepad" then
			return "MASH A TO HAUL IT IN!", "D-PAD OR STICK TO BRACE WHEN IT BOLTS"
		end
		return "MASH SPACE TO HAUL IT IN!", "A / D TO BRACE WHEN IT BOLTS"
	end

	local function tugStart(_self: Ui, opts: TugOpts)
		if destroyed then
			return
		end
		local old = activeTug
		if old then
			old.finish(false, false)
		end
		local timeLimit = math.max(opts.timeLimit, 0.1)
		local onHeave = opts.onHeave
		local onBrace = opts.onBrace

		local targetX, knotX = 0.5, 0.5
		local tension, tensionS = 0, 0
		local timeLeft = timeLimit
		local nudge, squeeze, pop = 0, 0, 0
		local bonusT = 1 -- seconds since the clock was last wound back (a braced lunge)
		local heaves = 0
		local done = false
		local stickLatch = 0
		local hintMode: Mode? = nil
		local hintFaded = false

		---------------------------------------------------------- gauge
		local gauge: CanvasGroup = new("CanvasGroup", {
			Name = "TugGauge",
			AnchorPoint = Vector2.new(0.5, 1),
			Position = GAUGE_POS + UDim2.fromOffset(0, 70),
			Size = UDim2.fromOffset(GAUGE_W, GAUGE_H),
			BackgroundTransparency = 1,
			GroupTransparency = 1,
			ZIndex = 10,
		}, tugLayer)
		tween(gauge, 0.3, { Position = GAUGE_POS, GroupTransparency = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		local gaugeScale = uiScale(gauge, gaugeFit())
		-- The gauge's text and stopwatch grow on top of the gauge's own scale,
		-- so text ends up about 1.35x what it was wherever the gauge itself
		-- can't grow that much (phones held upright, short screens).
		local gaugeTexts: { { any } } = {}
		local watchGrow: UIScale? = nil

		-- hint lines (fade after a few seconds)
		local hintMain = label({
			AnchorPoint = MID,
			Position = UDim2.fromOffset(GAUGE_W / 2, 26),
			Size = UDim2.fromOffset(600, 48),
			Text = " ",
			TextSize = 32,
			FontFace = CONDENSED,
			TextColor3 = BRASS_LIGHT,
			ZIndex = 60,
		}, gauge)
		local hintMainStroke = stroke(hintMain, INK, 4, 0, true)
		table.insert(gaugeTexts, { fitText(hintMain, 32), 32 })
		local hintSub = label({
			AnchorPoint = MID,
			Position = UDim2.fromOffset(GAUGE_W / 2, 64),
			Size = UDim2.fromOffset(600, 32),
			Text = " ",
			TextSize = 20,
			FontFace = TYPE,
			TextColor3 = CREAM,
			ZIndex = 60,
		}, gauge)
		local hintSubStroke = stroke(hintSub, INK, 3, 0, true)
		table.insert(gaugeTexts, { fitText(hintSub, 20), 20 })
		local hintScale = uiScale(hintMain, 0.6)
		tween(hintScale, 0.25, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		after(3.6, function()
			hintFaded = true
			for _, l in { hintMain, hintSub } do
				tween(l, 0.6, { TextTransparency = 1 })
			end
			for _, st in { hintMainStroke, hintSubStroke } do
				tween(st, 0.6, { Transparency = 1 })
			end
		end)

		-- wooden backboard behind the rope
		local back = Western.plank(gauge, GAUGE_W - 8, 104, 1, rng)
		back.holder.Position = UDim2.fromOffset(GAUGE_W / 2, ROPE_Y)

		-- leather track with the HAUL IN (green) and LOOSE! (red) ends
		local track = frame({
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.fromOffset(ROPE_X0, ROPE_Y),
			Size = UDim2.fromOffset(ROPE_LEN, 44),
			BackgroundColor3 = Color3.new(1, 1, 1),
			BackgroundTransparency = 0,
			ZIndex = 10,
		}, gauge)
		corner(track, 12)
		Western.gradient(track, Western.colors({ { 0, shade(LEATHER, 0.1) }, { 0.5, LEATHER_DARK }, { 1, LEATHER_DARK:Lerp(BLACK, 0.3) } }), 90)
		local trackStrokeBase = LEATHER_DARK:Lerp(BLACK, 0.4)
		local trackStroke = stroke(track, trackStrokeBase, 3)
		local greenZone = frame({ Size = UDim2.fromScale(ZONE, 1), BackgroundColor3 = GREEN, BackgroundTransparency = 0.2, ZIndex = 11 }, track)
		corner(greenZone, 12)
		local redZone = frame({
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.fromScale(1, 0),
			Size = UDim2.fromScale(ZONE, 1),
			BackgroundColor3 = RED,
			BackgroundTransparency = 0.15,
			ZIndex = 11,
		}, track)
		corner(redZone, 12)
		for i = 1, 9 do
			frame({
				AnchorPoint = Vector2.new(0.5, 0),
				Position = UDim2.new(i / 10, 0, 0, 8),
				Size = UDim2.new(0, 2, 1, -16),
				BackgroundColor3 = Western.ROPE,
				BackgroundTransparency = 0.7,
				ZIndex = 11,
			}, track)
		end

		local function zoneLabel(text: string, color: Color3, left: boolean): (TextLabel, UIScale)
			local l = label({
				AnchorPoint = Vector2.new(if left then 0 else 1, 0.5),
				Position = UDim2.fromOffset(if left then ROPE_X0 - 6 else ROPE_X0 + ROPE_LEN + 6, 98),
				Size = UDim2.fromOffset(200, 40),
				Text = text,
				TextSize = 26,
				FontFace = CONDENSED,
				TextColor3 = color,
				TextXAlignment = if left then Enum.TextXAlignment.Left else Enum.TextXAlignment.Right,
				ZIndex = 40,
			}, gauge)
			stroke(l, INK, 3, 0, true)
			table.insert(gaugeTexts, { fitText(l, 26), 26 })
			return l, uiScale(l)
		end
		zoneLabel("HAUL IN", Color3.fromRGB(176, 214, 104), true)
		local _, looseScale = zoneLabel("LOOSE!", Color3.fromRGB(255, 110, 80), false)

		-- player badge (left): brass disc with a cowboy hat and YOU
		local you = frame({ AnchorPoint = MID, Position = UDim2.fromOffset(50, ROPE_Y), Size = UDim2.fromOffset(84, 84), ZIndex = 20 }, gauge)
		Western.brassDisc(you, 84, 20)
		disc(you, 68, LEATHER, 0, 21)
		local hatCrown = frame({
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 0.5, 2),
			Size = UDim2.fromOffset(30, 22),
			BackgroundColor3 = Western.WOOD_LIGHT,
			BackgroundTransparency = 0,
			ZIndex = 22,
		}, you)
		corner(hatCrown, 8)
		stroke(hatCrown, INK, 2)
		frame({
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 0.5, 0),
			Size = UDim2.fromOffset(30, 5),
			BackgroundColor3 = RED,
			BackgroundTransparency = 0,
			ZIndex = 23,
		}, you)
		local brim = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0.5, 3),
			Size = UDim2.fromOffset(56, 9),
			BackgroundColor3 = Western.WOOD_LIGHT,
			BackgroundTransparency = 0,
			ZIndex = 24,
		}, you)
		corner(brim)
		stroke(brim, INK, 2)
		local youText = label({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0.5, 20),
			Size = UDim2.fromOffset(90, 27),
			Text = "YOU",
			TextSize = 18,
			FontFace = CONDENSED,
			TextColor3 = CREAM,
			ZIndex = 25,
		}, you)
		stroke(youText, INK, 2, 0, true)
		table.insert(gaugeTexts, { fitText(youText, 18), 18 })

		-- animal badge (right): a red disc with a steer's head
		local it = frame({ AnchorPoint = MID, Position = UDim2.fromOffset(ROPE_X0 + ROPE_LEN + 50, ROPE_Y), Size = UDim2.fromOffset(84, 84), ZIndex = 20 }, gauge)
		Western.brassDisc(it, 84, 20)
		local itFace = disc(it, 68, RED:Lerp(LEATHER_DARK, 0.3), 0, 21)
		for _, side in { -1, 1 } do
			local horn = frame({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, side * 17, 0.5, -14),
				Size = UDim2.fromOffset(26, 8),
				Rotation = side * 28,
				BackgroundColor3 = CREAM,
				BackgroundTransparency = 0,
				ZIndex = 22,
			}, it)
			corner(horn)
			stroke(horn, INK, 1.5)
		end
		local head = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0.5, -4),
			Size = UDim2.fromOffset(22, 26),
			BackgroundColor3 = LEATHER,
			BackgroundTransparency = 0,
			ZIndex = 23,
		}, it)
		corner(head, 9)
		stroke(head, INK, 1.5)
		local itText = label({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0.5, 20),
			Size = UDim2.fromOffset(90, 27),
			Text = "IT",
			TextSize = 18,
			FontFace = CONDENSED,
			TextColor3 = CREAM,
			ZIndex = 25,
		}, it)
		stroke(itText, INK, 2, 0, true)
		table.insert(gaugeTexts, { fitText(itText, 18), 18 })

		-- pocket watch (top right) for the time left
		-- (in a holder whose scale makes it bigger on narrow screens)
		local watchHolder = frame({ AnchorPoint = MID, Position = UDim2.fromOffset(GAUGE_W - 52, 54), Size = UDim2.fromOffset(72, 72), ZIndex = 30 }, gauge)
		watchGrow = uiScale(watchHolder, 1)
		local watch = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(72, 72), ZIndex = 30 }, watchHolder)
		local watchScale = uiScale(watch)
		local bow = frame({ AnchorPoint = MID, Position = UDim2.new(0.5, 0, 0, -6), Size = UDim2.fromOffset(20, 18), ZIndex = 30 }, watch)
		corner(bow)
		stroke(bow, BRASS_DARK, 4)
		local crownKnob = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, 1),
			Size = UDim2.fromOffset(14, 10),
			BackgroundColor3 = BRASS,
			BackgroundTransparency = 0,
			ZIndex = 31,
		}, watch)
		stroke(crownKnob, INK, 1.5)
		Western.brassDisc(watch, 72, 32)
		disc(watch, 60, LEATHER_DARK, 0, 33)
		local watchRing = radial(watch, 56, 34)
		local watchFace = disc(watch, 42, Western.PAPER_LIGHT, 0, 35)
		stroke(watchFace, BRASS_DARK, 1.5)
		local watchText = label({
			Size = UDim2.fromScale(1, 1),
			Text = tostring(math.ceil(timeLimit)),
			TextSize = 22,
			FontFace = CONDENSED,
			TextColor3 = INK,
			ZIndex = 36,
		}, watchFace)

		-- "+0.75s" floats up beside the watch when a braced lunge winds it back
		local bonusText = label({
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.fromOffset(GAUGE_W - 104, 54),
			Size = UDim2.fromOffset(110, 36),
			Text = "",
			TextSize = 24,
			FontFace = CONDENSED,
			TextColor3 = GREEN,
			TextXAlignment = Enum.TextXAlignment.Right,
			TextTransparency = 1,
			ZIndex = 37,
		}, gauge)
		local bonusStroke = stroke(bonusText, INK, 2, 1, false)
		table.insert(gaugeTexts, { fitText(bonusText, 24), 24 })

		-- the braided rope (beads of two-strand twist) and the brass knot
		local ropeHolder = frame({ Size = UDim2.fromScale(1, 1), ZIndex = 14 }, gauge)
		local segW = ROPE_LEN / ROPE_SEGS + 6
		local strands = Western.colors({ { 0, ROPE_LIGHT }, { 0.46, Western.ROPE }, { 0.54, ROPE_DARK }, { 1, ROPE_DARK:Lerp(BLACK, 0.2) } })
		local segs: { Frame } = {}
		for i = 1, ROPE_SEGS do
			local seg = frame({
				AnchorPoint = MID,
				Position = UDim2.fromOffset(ROPE_X0 + (i - 0.5) / ROPE_SEGS * ROPE_LEN, ROPE_Y),
				Size = UDim2.fromOffset(segW, 14),
				BackgroundColor3 = Color3.new(1, 1, 1),
				BackgroundTransparency = 0,
				ZIndex = 14,
			}, ropeHolder)
			corner(seg)
			Western.gradient(seg, strands, 62)
			stroke(seg, INK, 1.5, 0.15)
			table.insert(segs, seg)
		end
		local knot = frame({ AnchorPoint = MID, Position = UDim2.fromOffset(ROPE_X0 + knotX * ROPE_LEN, ROPE_Y), Size = UDim2.fromOffset(2, 2), ZIndex = 18 }, ropeHolder)
		local knotScale = uiScale(knot)
		local knotRing = disc(knot, 56, Western.ROPE, 0, 18)
		stroke(knotRing, INK, 2)
		Western.gradient(knotRing, strands, 30)
		local knotDisc = Western.brassDisc(knot, 42, 19)
		knotDisc.Position = CENTER
		for _, rot in { 40, -40 } do
			local bar = frame({
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromOffset(34, 8),
				Rotation = rot,
				BackgroundColor3 = BRASS_DARK,
				BackgroundTransparency = 0,
				ZIndex = 20,
			}, knot)
			corner(bar)
		end
		Western.rivet(knot, CENTER, 12, 21)

		---------------------------------------------------------- touch
		-- Phones haul with a tap anywhere on the screen (Alex, 27 Dec: "just
		-- tap the screen, get rid of the haul button"). A full-screen button
		-- at the bottom of the tug layer takes the taps, every finger on its
		-- own; LEFT / RIGHT, the brace target and LEAVE sit above it and keep
		-- their taps. Walking, jumping and the camera are already off for the
		-- whole chase (Controller), so nothing else hears the taps either.
		-- A whole screen and two thumbs tap faster than one key, so at most TOUCH_RATE
		-- taps a second count, as many as the very fastest press a key. It is an average:
		-- up to TOUCH_BURST taps may come right after each other. Two thumbs never tap evenly, and
		-- when each tap had to be 0.08 s after the last, a fast player lost a good part of them.
		local TOUCH_RATE = 10.5
		local TOUCH_BURST = 2
		local touchHolder: Frame? = nil
		local tapCatcher: TextButton? = nil
		local tapScale: UIScale? = nil
		local tapsLeft, lastTap = TOUCH_BURST, os.clock()
		local sideCaps: { [string]: Cap } = {}
		local heave: () -> ()
		local braceIn: (dir: TugDir) -> ()

		local function buildTouch()
			if touchHolder or done then
				return
			end
			local holder = frame({ Name = "TugTouch", Size = UDim2.fromScale(1, 1), ZIndex = 70 }, tugLayer)
			touchHolder = holder
			local function button(text: string, w: number, anchor: Vector2, pos: UDim2, color: Color3?, onPress: () -> ()): Cap
				local cap = makeCap(holder, Enum.KeyCode.Space, "touch", w, w, 70, { text = text, color = color })
				cap.holder.AnchorPoint = anchor
				cap.holder.Position = pos
				local btn: TextButton = new("TextButton", {
					Size = UDim2.fromScale(1, 1),
					BackgroundTransparency = 1,
					Text = "",
					AutoButtonColor = false,
					ZIndex = 80,
				}, cap.holder)
				btn.InputBegan:Connect(function(input: InputObject)
					local t = input.UserInputType
					if t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1 then
						onPress()
					end
				end)
				return cap
			end
			local catcher: TextButton = new("TextButton", {
				Name = "TapToHaul",
				Size = UDim2.fromScale(1, 1),
				BackgroundTransparency = 1,
				Text = "",
				AutoButtonColor = false,
				Selectable = false,
				ZIndex = 1,
			}, tugLayer)
			tapCatcher = catcher
			catcher.InputBegan:Connect(function(input: InputObject)
				local t = input.UserInputType
				if t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1 then
					local now = os.clock()
					tapsLeft = math.min(TOUCH_BURST, tapsLeft + (now - lastTap) * TOUCH_RATE)
					lastTap = now
					if tapsLeft >= 1 then
						tapsLeft -= 1
						heave()
					end
				end
			end)
			-- "TAP!" where the button was, popping with each haul
			local tap = label({
				AnchorPoint = Vector2.new(1, 1),
				Position = UDim2.new(1, -40, 1, -60),
				Size = UDim2.fromOffset(250, 104),
				Text = "TAP!",
				TextSize = 86,
				FontFace = CONDENSED,
				TextColor3 = BRASS_LIGHT,
				ZIndex = 75,
			}, holder)
			stroke(tap, INK, 5, 0, true)
			fitText(tap, 86)
			tapScale = uiScale(tap)
			sideCaps.left = button("LEFT", 132, Vector2.new(0, 1), UDim2.new(0, 30, 1, -270), IRON, function()
				braceIn("left")
			end)
			sideCaps.right = button("RIGHT", 132, Vector2.new(1, 1), UDim2.new(1, -30, 1, -270), IRON, function()
				braceIn("right")
			end)
		end

		-- Follow the screen (it can turn mid-tug): gauge size, the side
		-- buttons just above the gauge, "TAP!" beside it or above its middle.
		local function layoutFit()
			local k = gaugeFit()
			gaugeScale.Scale = k
			local mul = math.clamp(1.35 / k, 1, 1.5)
			for _, t in gaugeTexts do
				t[1].MaxTextSize = t[2] * mul
			end
			local ws = watchGrow
			if ws then
				ws.Scale = math.min(mul, 1.3)
			end
			local top = gaugeTop()
			local sideY = top - 10 - virtualH -- bottom edge, as an offset from the bottom
			local l, r = sideCaps.left, sideCaps.right
			if l then
				l.holder.Position = UDim2.new(0, 30, 1, sideY)
			end
			if r then
				r.holder.Position = UDim2.new(1, -30, 1, sideY)
			end
			local ts = tapScale
			local tap = ts and ts.Parent :: TextLabel?
			if tap then
				-- the bolt prompt says what to tap while it's up
				tap.Visible = activeBrace == nil
				if (virtualW - GAUGE_W * k) / 2 >= 290 then
					tap.AnchorPoint = Vector2.new(1, 1)
					tap.Position = UDim2.new(1, -40, 1, -60)
				else
					tap.AnchorPoint = Vector2.new(0.5, 1)
					tap.Position = UDim2.new(0.5, 0, 1, top - 4 - virtualH)
				end
			end
		end
		if mode == "touch" then
			buildTouch()
		end

		---------------------------------------------------------- actions
		heave = function()
			if done or destroyed then
				return
			end
			heaves += 1
			nudge = -12
			squeeze = 1
			pop = 1
			local ts = tapScale
			if ts then
				ts.Scale = 1.25
				tween(ts, 0.18, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			end
			local kx = ROPE_X0 + math.clamp(knotX, 0, 1) * ROPE_LEN + nudge
			dustPuff(UDim2.fromOffset(kx + 14, ROPE_Y + 8), if heaves % 3 == 0 then 2 else 1, 46, nil, gauge)
			safeCall(onHeave)
		end

		braceIn = function(dir: TugDir)
			if done or destroyed then
				return
			end
			local cap = sideCaps[dir]
			if cap then
				cap.press()
			end
			if onBrace then
				safeCall(onBrace, dir)
			end
			local b = activeBrace
			if b then
				b.press(dir)
			end
		end

		local function onTugAction(_name: string, state: Enum.UserInputState, input: InputObject): Enum.ContextActionResult
			if destroyed or done then
				return Enum.ContextActionResult.Pass
			end
			local k = input.KeyCode
			if k == Enum.KeyCode.Thumbstick1 then
				local px = input.Position.X
				if state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
					stickLatch = 0
				elseif stickLatch == 0 then
					if px <= -0.6 then
						stickLatch = -1
						braceIn("left")
					elseif px >= 0.6 then
						stickLatch = 1
						braceIn("right")
					end
				elseif math.abs(px) < 0.3 then
					stickLatch = 0
				end
				return Enum.ContextActionResult.Sink
			end
			if state == Enum.UserInputState.Begin then
				if table.find(HEAVE_KEYS, k) then
					heave()
				elseif table.find(LEFT_KEYS, k) then
					braceIn("left")
				elseif table.find(RIGHT_KEYS, k) then
					braceIn("right")
				end
			end
			return Enum.ContextActionResult.Sink
		end
		if tugBound then
			ContextActionService:UnbindAction(TUG_ACTION)
		end
		ContextActionService:BindActionAtPriority(TUG_ACTION, onTugAction, false, PRIORITY + 1, table.unpack(TUG_KEYS))
		tugBound = true

		---------------------------------------------------------- frame update
		every(function(dt, now)
			if destroyed or not gauge.Parent then
				return false
			end
			if not done and mode == "touch" and not touchHolder then
				buildTouch()
			end
			layoutFit()
			if not hintFaded and hintMode ~= mode then
				hintMode = mode
				local main, sub = tugHintText(mode)
				hintMain.Text = main
				hintSub.Text = sub
			end

			knotX += (targetX - knotX) * (1 - math.exp(-dt * 10))
			tensionS += (tension - tensionS) * (1 - math.exp(-dt * 8))
			nudge *= math.exp(-dt * 14)
			squeeze *= math.exp(-dt * 12)
			pop *= math.exp(-dt * 10)
			local tn = math.clamp(tensionS, 0, 1)

			-- strain: the rope shakes, thickens and warms up
			local mag = 3.5 * tn ^ 1.5
			ropeHolder.Position = UDim2.fromOffset(rng:NextNumber(-mag, mag) * 0.5, rng:NextNumber(-mag, mag))
			local thick = (14 + 6 * tn) * (1 - 0.35 * squeeze)
			local tint = Color3.new(1, 1, 1):Lerp(WARM, tn * 0.85)
			if tn > 0.8 then
				tint = tint:Lerp(HOT, (tn - 0.8) * 5 * (0.5 + 0.5 * math.sin(now * 30)))
			end
			local waveAmp = 0.5 + 3 * tn
			local waveSpeed = 16 + 22 * tn
			local function wave(u: number): number
				return math.sin(u * ROPE_SEGS * 1.3 + decoT * waveSpeed) * waveAmp * math.sin(math.pi * math.clamp(u, 0, 1))
			end
			for i, seg in segs do
				local u = (i - 0.5) / ROPE_SEGS
				seg.Position = UDim2.fromOffset(ROPE_X0 + u * ROPE_LEN, ROPE_Y + wave(u))
				seg.Size = UDim2.fromOffset(segW, thick)
				seg.BackgroundColor3 = tint
			end
			trackStroke.Color = if tn > 0.7 then trackStrokeBase:Lerp(RED, (tn - 0.7) / 0.3 * (0.5 + 0.5 * math.sin(now * 24))) else trackStrokeBase

			-- the knot
			local u = math.clamp(knotX, -0.02, 1.08)
			knot.Position = UDim2.fromOffset(ROPE_X0 + u * ROPE_LEN + nudge, ROPE_Y + wave(u))
			knotScale.Scale = 1 + 0.22 * pop + 0.05 * tn * math.sin(now * 40)

			-- danger near the loose end; the green end lights up when close
			if knotX > 0.75 then
				local d = math.clamp((knotX - 0.75) / 0.25, 0, 1)
				local f = 0.5 + 0.5 * math.sin(now * (10 + 14 * d))
				looseScale.Scale = 1 + 0.18 * d * f
				redZone.BackgroundTransparency = 0.15 - 0.15 * f * d
				itFace.BackgroundColor3 = RED:Lerp(LEATHER_DARK, 0.3):Lerp(SUN, 0.4 * d * f)
			else
				looseScale.Scale = 1
				redZone.BackgroundTransparency = 0.15
				itFace.BackgroundColor3 = RED:Lerp(LEATHER_DARK, 0.3)
			end
			greenZone.BackgroundTransparency = if knotX < 0.2 then 0.2 - 0.2 * (0.5 + 0.5 * math.sin(now * 14)) else 0.2

			-- the pocket watch
			local frac = math.clamp(timeLeft / timeLimit, 0, 1)
			if frac > 0.25 then
				watchRing.set(frac, BRASS_LIGHT)
				watchText.TextColor3 = INK
				watchScale.Scale = 1
			else
				local f = 0.5 + 0.5 * math.sin(now * 30)
				watchRing.set(frac, CREAM:Lerp(RED, 0.5 + 0.5 * f))
				watchText.TextColor3 = INK:Lerp(RED, f)
				watchScale.Scale = 1 + 0.06 * f
			end
			-- the clock wound back: a green flash on the face and "+Xs" rising
			bonusT += dt
			if bonusT < 0.9 then
				local f = bonusT / 0.9
				local a = if f < 0.15 then f / 0.15 else 1 - (f - 0.15) / 0.85
				bonusText.TextTransparency = 1 - a
				bonusStroke.Transparency = 1 - a
				bonusText.Position = UDim2.fromOffset(GAUGE_W - 92, 54 - 18 * f)
				watchText.TextColor3 = watchText.TextColor3:Lerp(GREEN, a)
				watchScale.Scale = math.max(watchScale.Scale, 1 + 0.12 * a)
			else
				bonusText.TextTransparency = 1
				bonusStroke.Transparency = 1
			end
			local tl = math.max(0, timeLeft)
			watchText.Text = if tl >= 10 then tostring(math.ceil(tl)) else string.format("%.1f", tl)
			return true
		end)

		---------------------------------------------------------- the tug object
		local this: ActiveTug
		this = {
			heave = heave,
			brace = braceIn,
			update = function(x: number, t: number, left: number)
				if done then
					return
				end
				targetX = math.clamp(x, 0, 1)
				tension = math.clamp(t, 0, 1)
				-- More time than a frame ago: a braced lunge wound the clock back.
				local gained = left - timeLeft
				if gained > 0.1 then
					bonusText.Text = string.format("+%gs", math.floor(gained * 4 + 0.5) / 4)
					bonusT = 0
				end
				timeLeft = left
			end,
			jolt = function(good: boolean)
				if done or destroyed then
					return
				end
				local kx = ROPE_X0 + math.clamp(knotX, 0, 1) * ROPE_LEN
				if good then
					nudge = -16
					pop = 1.4
					glint(gaugePt(kx, ROPE_Y), 90)
				else
					nudge = 26
					pop = 1
					shake(gauge, GAUGE_POS, 12, 0.35)
					dustPuff(UDim2.fromOffset(kx, ROPE_Y + 6), 3, 70, Color3.fromRGB(170, 130, 96), gauge)
				end
			end,
			finish = function(success: boolean, flourish: boolean)
				if done then
					return
				end
				done = true
				if activeTug == this then
					activeTug = nil
					if tugBound then
						ContextActionService:UnbindAction(TUG_ACTION)
						tugBound = false
					end
				end
				local b = activeBrace
				if b then
					b.cancel(false)
				end
				local th = touchHolder
				if th then
					th:Destroy()
					touchHolder = nil
				end
				local tc = tapCatcher
				if tc then
					tc:Destroy()
					tapCatcher = nil
				end
				if destroyed then
					return
				end
				if not flourish then
					tween(gauge, 0.2, { GroupTransparency = 1 })
					kill(gauge, 0.25)
					return
				end
				hintMain.Visible = false
				hintSub.Visible = false
				local shoutPos = gaugePt(GAUGE_W / 2, 30)
				if success then
					targetX = 0
					tension = 0
					greenZone.BackgroundColor3 = Color3.fromRGB(176, 214, 104)
					shout("REELED IN!", shoutPos, true, 84, 0.9)
					after(0.15, function()
						dustPuff(gaugePt(ROPE_X0 + 20, ROPE_Y + 10), 8, 160)
						glint(gaugePt(50, ROPE_Y - 10), 140)
						ripple(gaugePt(50, ROPE_Y), 80, 220, BRASS_LIGHT, 4, 0.4)
					end)
				else
					targetX = 1.08
					tension = 0
					for _, seg in segs do
						tween(seg, 0.25, { BackgroundColor3 = Color3.fromRGB(150, 140, 128) })
					end
					shout("SLIPPED!", shoutPos, false, 84, 0.9)
					shake(gauge, GAUGE_POS, 14, 0.45)
					dustPuff(gaugePt(ROPE_X0 + ROPE_LEN, ROPE_Y + 10), 8, 160, Color3.fromRGB(170, 140, 104))
				end
				after(0.85, function()
					tween(gauge, 0.35, { GroupTransparency = 1, Position = GAUGE_POS + UDim2.fromOffset(0, 50) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				end)
				kill(gauge, 1.25)
			end,
		}
		activeTug = this
	end

	local function tugUpdate(_self: Ui, x: number, tension: number, timeLeft: number)
		local t = activeTug
		if t and not destroyed then
			t.update(x, tension, timeLeft)
		end
	end

	local function tugEnd(_self: Ui, success: boolean)
		local t = activeTug
		if t and not destroyed then
			t.finish(success, true)
		end
	end

	---------------------------------------------------------------- brace prompt
	-- A thumb has to travel to LEFT or RIGHT, and a screen answers later than a key.
	local TOUCH_GRACE = 0.08
	local function tugBrace(_self: Ui, dir: TugDir, window: number, onResult: (hit: boolean) -> ())
		if destroyed then
			return
		end
		local tg = activeTug
		if not tg then
			safeCall(onResult, false)
			return
		end
		local old = activeBrace
		if old then
			old.cancel(true) -- replaced: counts as a miss
		end
		local m: Mode = mode
		if m == "touch" then
			window += TOUCH_GRACE
		end
		window = math.max(window, 0.05)
		local left = dir == "left"
		local sign = if left then -1 else 1
		local W, H = 560, 450
		-- Fit it between the screen's edges and above the gauge (and the
		-- side buttons' tops on short screens): shrink if it must, move in
		-- toward the middle, and up from 38% of the height.
		local roomH = gaugeTop() - 10
		local fit = math.min(1.1, (virtualW - 16) / W, (roomH - 40) / H) -- 40: clear of Roblox's top bar
		local offX = math.min(350, virtualW / 2 - W * fit / 2 - 8)
		local cy = math.min(0.38 * virtualH, roomH - H * fit / 2)
		if m == "touch" and cy + H * fit / 2 > roomH - 132 then
			-- level with the LEFT / RIGHT buttons (short screens): stay
			-- between them, so the arrow and the hint aren't behind one
			offX = math.max(0, math.min(offX, virtualW / 2 - 170 - W * fit / 2))
		end
		local basePos = UDim2.new(0.5, sign * offX, 0, cy)
		local coreLocal = UDim2.fromOffset(W / 2 - sign * 60, 250)
		local corePos = basePos + UDim2.fromOffset((-sign * 60) * fit, (250 - H / 2) * fit)

		-- a red flash along that edge of the screen
		local edge = frame({
			AnchorPoint = Vector2.new(if left then 0 else 1, 0),
			Position = UDim2.fromScale(if left then 0 else 1, 0),
			Size = UDim2.new(0, 260, 1, 0),
			BackgroundColor3 = RED,
			BackgroundTransparency = 0,
			ZIndex = 5,
		}, tugLayer)
		new("UIGradient", { Transparency = Western.fades({ { 0, 0.3 }, { 1, 1 } }), Rotation = if left then 0 else 180 }, edge)

		local group: CanvasGroup = new("CanvasGroup", {
			Name = "Brace",
			AnchorPoint = MID,
			Position = basePos + UDim2.fromOffset(sign * 120, 0),
			Size = UDim2.fromOffset(W, H),
			BackgroundTransparency = 1,
			GroupTransparency = 0.6,
			ZIndex = 30,
		}, tugLayer)
		local gScale = uiScale(group, 1.25 * fit)
		tween(gScale, 0.16, { Scale = fit }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		tween(group, 0.16, { GroupTransparency = 0, Position = basePos }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)

		-- the shout
		local head, headScale = title(group, if left then "IT'S BOLTING LEFT!" else "IT'S BOLTING RIGHT!", 74, W - 10, 90, 50, {
			font = CONDENSED,
			fill = Western.colors({ { 0, CREAM }, { 0.5, SUN }, { 1, RED } }),
			outlineSize = 5,
		})
		head.Position = UDim2.fromOffset(W / 2, 44)
		fitText(head, 74)

		-- the key on a dark leather sheriff star inside the countdown ring
		local core = frame({ AnchorPoint = MID, Position = coreLocal, Size = UDim2.fromOffset(320, 320), ZIndex = 1 }, group)
		local star = Western.sheriffStar(core, 292, LEATHER, 1, BRASS_DARK)
		star.holder.Rotation = sign * 60
		tween(star.holder, 0.22, { Rotation = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		disc(core, 192, LEATHER_DARK, 0, 3)
		local ring = radial(core, 178, 4)
		local inner = disc(core, 150, LEATHER_DARK, 0, 5)
		stroke(inner, BRASS_DARK, 2)
		local approach = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(310, 310), ZIndex = 7 }, core)
		corner(approach)
		local approachStroke = stroke(approach, CREAM, 4, 0.2)
		local key = if left then Enum.KeyCode.A else Enum.KeyCode.D
		local override: CapOverride? = if m == "gamepad"
			then { text = if left then "LEFT" else "RIGHT", color = IRON }
			elseif m == "touch" then { text = "TAP" }
			else nil
		local cap = makeCap(core, key, m, 120, 120, 8, override)
		cap.holder.Position = UDim2.new(0.5, 0, 0.5, -3)

		-- a big arrow on the outer side, pointing where it's bolting
		local arrowHome = UDim2.fromOffset(W / 2 + sign * 175, 250)
		local arrow = frame({ AnchorPoint = MID, Position = arrowHome, Size = UDim2.fromOffset(2, 2), ZIndex = 40 }, group)
		local arrowFill = Western.colors({ { 0, BRASS_LIGHT }, { 0.5, SUN }, { 1, Color3.fromRGB(214, 96, 30) } })
		local function arrowBar(pos: UDim2, len: number, rot: number, z: number)
			local b = frame({
				AnchorPoint = MID,
				Position = pos,
				Size = UDim2.fromOffset(len, 30),
				Rotation = rot,
				BackgroundColor3 = Color3.new(1, 1, 1),
				BackgroundTransparency = 0,
				ZIndex = z,
			}, arrow)
			corner(b, 8)
			Western.gradient(b, arrowFill, 90)
			stroke(b, INK, 3)
		end
		arrowBar(UDim2.fromOffset(-sign * 8, 0), 104, 0, 40)
		local tipX = sign * 58
		arrowBar(UDim2.fromOffset(tipX - sign * 22, -22), 74, sign * 45, 41)
		arrowBar(UDim2.fromOffset(tipX - sign * 22, 22), 74, -sign * 45, 41)

		-- how to brace
		local how = if m == "touch"
			then if left then "TAP LEFT TO BRACE" else "TAP RIGHT TO BRACE"
			elseif m == "gamepad" then if left then "D-PAD / STICK LEFT TO BRACE" else "D-PAD / STICK RIGHT TO BRACE"
			else if left then "PRESS A TO BRACE" else "PRESS D TO BRACE"
		local howLabel = label({
			AnchorPoint = MID,
			Position = UDim2.fromOffset(W / 2, H - 25),
			Size = UDim2.fromOffset(W - 10, 42),
			Text = how,
			TextSize = 36,
			FontFace = TYPE,
			TextColor3 = CREAM,
			ZIndex = 50,
		}, group)
		stroke(howLabel, INK, 3, 0, true)
		fitText(howLabel, 36)
		dustPuff(corePos + UDim2.fromOffset(0, 120), 4, 90, nil, tugLayer)

		local elapsed = 0
		local done = false
		local this: ActiveBrace

		local function resolve(hit: boolean, notify: boolean, quiet: boolean)
			if done then
				return
			end
			done = true
			if activeBrace == this then
				activeBrace = nil
			end
			if notify then
				safeCall(onResult, hit)
			end
			if destroyed then
				return
			end
			approach.Visible = false
			tween(edge, 0.2, { BackgroundTransparency = 1 })
			kill(edge, 0.25)
			if quiet then
				tween(group, 0.12, { GroupTransparency = 1 })
				kill(group, 0.15)
				return
			end
			local textPos = corePos + UDim2.fromOffset(0, -190 * fit)
			local t = activeTug
			if hit then
				cap.grad.Color = Western.brassColors(Color3.fromRGB(255, 246, 210), BRASS_LIGHT, BRASS)
				ring.set(1, BRASS_LIGHT)
				star.recolor(BRASS)
				cap.press()
				tween(gScale, 0.3, { Scale = 1.2 * fit }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
				after(0.1, function()
					tween(group, 0.22, { GroupTransparency = 1 })
				end)
				ripple(corePos, 180, 420, BRASS_LIGHT, 5, 0.35)
				glint(corePos + UDim2.fromOffset(-38, -40), 130)
				dustPuff(corePos + UDim2.fromOffset(0, 90), 6, 170)
				shout("BRACED!", textPos, true, 70, 0.5)
				if t then
					t.jolt(true)
				end
				kill(group, 0.4)
			else
				cap.grad.Color = Western.brassColors(Color3.fromRGB(150, 140, 128), IRON, Color3.fromRGB(36, 32, 30))
				cap.label.TextColor3 = Color3.fromRGB(200, 70, 50)
				ring.holder.Visible = false
				star.recolor(Color3.fromRGB(60, 50, 44))
				inner.BackgroundColor3 = Color3.fromRGB(60, 14, 8)
				-- Gone in the same frame, so "YANKED!" is never drawn over
				-- "IT'S BOLTING ...!" (the shout carries the hit instead).
				group.GroupTransparency = 1
				dustPuff(corePos + UDim2.fromOffset(0, 110), 6, 150, Color3.fromRGB(150, 120, 90))
				shout("YANKED!", textPos, false, 70, 0.5)
				if t then
					t.jolt(false)
				end
				kill(group, 0.7)
			end
		end

		this = {
			dir = dir,
			press = function(d: TugDir)
				resolve(d == dir, true, false)
			end,
			cancel = function(notify: boolean)
				resolve(false, notify, true)
			end,
		}
		activeBrace = this

		if m == "touch" then
			local btn: TextButton = new("TextButton", {
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromOffset(220, 220),
				BackgroundTransparency = 1,
				Text = "",
				AutoButtonColor = false,
				ZIndex = 60,
			}, core)
			btn.InputBegan:Connect(function(input: InputObject)
				local t = input.UserInputType
				if t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1 then
					local tug = activeTug
					if tug then
						tug.brace(dir)
					else
						this.press(dir)
					end
				end
			end)
		end

		every(function(dt, now)
			if done or destroyed then
				return false
			end
			-- the window runs in real time scaled by timeScale (never frozen)
			elapsed += dt * math.max(decoScale(), 0.05)
			local p = 1 - elapsed / window
			if p <= 0 then
				resolve(false, true, false)
				return false
			end
			local color = if p > 0.25 then CREAM else CREAM:Lerp(RED, 0.6 + 0.4 * math.sin(now * 40))
			ring.set(p, color)
			local s = 158 + (310 - 158) * p
			approach.Size = UDim2.fromOffset(s, s)
			approachStroke.Color = color
			approachStroke.Transparency = 0.2 + 0.5 * (1 - p)
			if p < 0.25 then
				cap.scale.Scale = 1 + 0.05 * math.abs(math.sin(now * 22))
				inner.BackgroundColor3 = LEATHER_DARK:Lerp(RED, 0.45 * (1 - p / 0.25))
			end
			-- the arrow lunges outward, the shout throbs, the edge pulses
			local bob = math.abs(math.sin(decoT * 9))
			arrow.Position = arrowHome + UDim2.fromOffset(sign * 14 * bob, 0)
			headScale.Scale = 1 + 0.04 * bob
			edge.BackgroundTransparency = 0.15 + 0.35 * (0.5 + 0.5 * math.sin(now * 16))
			return true
		end)
	end

	---------------------------------------------------------------- result
	local function result(_self: Ui, success: boolean, profile: AnimalStats.Profile, size: number?)
		if destroyed then
			return
		end
		-- The chase can end with a prompt or the presses still open (the animal
		-- ran off the end of its path): drop them silently so no more input counts.
		local openPrompt, openFinale = activePrompt, activeFinale
		if openPrompt then
			openPrompt.cancel(false)
		end
		if openFinale then
			openFinale.cancel()
		end
		-- a tug still running (tugEnd not called first) ends quietly
		local openTug = activeTug
		if openTug then
			openTug.finish(success, false)
		end
		local basePos = UDim2.fromScale(0.5, 0.46)
		local g: CanvasGroup = new("CanvasGroup", {
			Name = "Result",
			AnchorPoint = MID,
			Position = basePos,
			Size = UDim2.fromOffset(1200, 680),
			BackgroundTransparency = 1,
			ZIndex = 60,
		}, root)

		-- dusty sunburst behind the sign
		local burstHolder = frame({ AnchorPoint = MID, Position = UDim2.new(0.5, 0, 0.5, -10), Size = UDim2.fromOffset(2, 2), ZIndex = 61 }, g)
		local rays = Western.rays(burstHolder, 16, 1050, if success then 80 else 50, if success then SUN else Color3.fromRGB(150, 120, 90), if success then 0.5 else 0.75, 61)
		local glow = disc(burstHolder, 560, if success then BRASS_LIGHT else Color3.fromRGB(140, 110, 80), 0, 61)
		new("UIGradient", {
			Transparency = Western.fades({ { 0, 1 }, { 0.3, 0.75 }, { 0.5, if success then 0.45 else 0.75 }, { 0.7, 0.75 }, { 1, 1 } }),
		}, glow)
		local burstScale = uiScale(burstHolder, 0.3)
		tween(burstScale, 0.6, { Scale = 1 }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		every(function()
			if not rays.Parent then
				return false
			end
			rays.Rotation = decoT * (if success then 8 else 3)
			return true
		end)

		-- the hanging sign: two ropes up out of frame, a plank board
		local SW, SH = if success then 760 else 700, if success then 300 else 250
		local signHome = UDim2.new(0.5, 0, 0.5, -20)
		local sign = frame({ AnchorPoint = MID, Position = signHome + UDim2.fromOffset(0, -560), Size = UDim2.fromOffset(SW, SH), Rotation = if success then 6 else -10, ZIndex = 64 }, g)
		for _, x in { 0.18, 0.82 } do
			local rope = frame({
				AnchorPoint = Vector2.new(0.5, 1),
				Position = UDim2.new(x, 0, 0, 14),
				Size = UDim2.fromOffset(5, 420),
				BackgroundColor3 = Western.ROPE,
				BackgroundTransparency = 0,
				ZIndex = 64,
			}, sign)
			stroke(rope, Western.BURN, 1)
		end
		local plank = Western.plank(sign, SW, SH, 65, rng, if success then nil else Color3.fromRGB(104, 84, 66))
		plank.holder.Position = CENTER
		local board = plank.board
		local Z = 70

		local function settle(rot: number)
			tween(sign, 0.42, { Position = signHome }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			-- damped swing on its ropes
			local t0 = os.clock()
			every(function(_dt, now)
				if not sign.Parent then
					return false
				end
				local t = now - t0
				if t > 2.4 then
					sign.Rotation = rot
					return false
				end
				sign.Rotation = rot + (if success then 6 else -8) * math.exp(-t * 2.4) * math.cos(t * 7)
				return true
			end)
		end

		if success then
			settle(0)
			local word, wordScale = title(board, "SUCCESS!", 118, SW - 40, 130, Z, {
				fill = Western.colors({ { 0, Color3.fromRGB(255, 246, 210) }, { 0.45, BRASS_LIGHT }, { 1, BRASS } }),
				outlineSize = 5,
			})
			word.Position = UDim2.new(0.5, 0, 0, 92)
			wordScale.Scale = 1
			-- shine sweep on the lettering
			local shine = label({
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromScale(1, 1),
				Text = "SUCCESS!",
				TextSize = 118,
				FontFace = DISPLAY,
				TextColor3 = Color3.new(1, 1, 1),
				ZIndex = Z + 1,
			}, word)
			local shineGrad: UIGradient = new("UIGradient", {
				Rotation = 25,
				Offset = Vector2.new(-1, 0),
				Transparency = Western.fades({ { 0, 1 }, { 0.42, 1 }, { 0.5, 0.1 }, { 0.58, 1 }, { 1, 1 } }),
			}, shine)
			for _, at in { 0.55, 1.5 } do
				after(at, function()
					shineGrad.Offset = Vector2.new(-1, 0)
					tween(shineGrad, 0.55, { Offset = Vector2.new(1, 0) }, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut)
				end)
			end
			Western.rule(board, 166, SW - 180, Z, Western.BRASS_LIGHT)

			-- "You have wrangled a Wild Horse!" (or "a Big Wild Horse!")
			local caught = AnimalInfo.withClass(profile.cinematic.displayName, size or 1)
			local line = label({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0, 212),
				Size = UDim2.fromOffset(SW - 70, 44),
				Text = "You have wrangled " .. article(caught) .. " " .. caught .. "!",
				TextSize = 36,
				FontFace = SERIF,
				TextColor3 = CREAM,
				TextScaled = true,
				ZIndex = Z,
			}, board)
			new("UITextSizeConstraint", { MaxTextSize = 36, MinTextSize = 16 }, line)
			stroke(line, INK, 3, 0, true)
			line.Visible = false
			after(0.5, function()
				line.Visible = true
				local s = uiScale(line, 0.7)
				tween(s, 0.2, { Scale = 1 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
			end)

			-- size on a brass plate nailed under the sign
			local plate = frame({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 1, 4),
				Size = UDim2.fromOffset(250, 62),
				BackgroundColor3 = Color3.new(1, 1, 1),
				BackgroundTransparency = 0,
				Visible = false,
				ZIndex = Z + 2,
			}, board)
			corner(plate, 8)
			Western.gradient(plate, Western.brassColors(), 60)
			stroke(plate, BRASS_DARK:Lerp(BLACK, 0.4), 3)
			for _, x in { 14, 236 } do
				Western.rivet(plate, UDim2.fromOffset(x, 31), 8, Z + 3)
			end
			local sizeText = Western.engraved(plate, "SIZE  " .. AnimalInfo.sizeText(size or 1), 36, 220, 54, Z + 3, CONDENSED)
			sizeText.holder.Position = CENTER
			local ps = uiScale(plate, 1.8)
			after(0.75, function()
				plate.Visible = true
				tween(ps, 0.12, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				after(0.12, function()
					glint(basePos + UDim2.fromOffset(100, SH / 2 - 20), 120)
				end)
			end)

			after(0.38, function()
				local under = basePos + UDim2.fromOffset(0, SH / 2 + 10)
				dustPuff(under, 14, 520)
				glint(basePos + UDim2.fromOffset(-SW / 2 + 90, -SH / 2 + 60), 200)
			end)
		else
			settle(-4)
			local word = title(board, "IT GOT AWAY...", 76, SW - 40, 100, Z, {
				fill = Western.colors({ { 0, Color3.fromRGB(236, 224, 204) }, { 1, Color3.fromRGB(176, 160, 140) } }),
				outlineSize = 4,
			})
			word.Position = UDim2.new(0.5, 0, 0, 84)
			Western.rule(board, 146, SW - 200, Z, Color3.fromRGB(200, 184, 160))
			local escaped = label({
				AnchorPoint = MID,
				Position = UDim2.new(0.5, 0, 0, 190),
				Size = UDim2.fromOffset(SW - 80, 40),
				Text = "The " .. profile.cinematic.displayName .. " escaped into the dust.",
				TextSize = 30,
				FontFace = TYPE,
				TextColor3 = CREAM,
				TextScaled = true,
				ZIndex = Z,
			}, board)
			new("UITextSizeConstraint", { MaxTextSize = 30, MinTextSize = 14 }, escaped)
			stroke(escaped, INK, 3, 0, true)
			escaped.Visible = false
			after(0.45, function()
				escaped.Visible = true
			end)
			-- dust drifting across in front of the sign
			after(0.3, function()
				for i = 1, 3 do
					after(i * 0.25, function()
						dustPuff(basePos + UDim2.fromOffset(-420 + i * 120, SH / 2 - 10), 4, 260, Color3.fromRGB(170, 140, 104))
					end)
				end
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
		activeTug = nil
		activeBrace = nil
		ContextActionService:UnbindAction(ACTION)
		ContextActionService:UnbindAction("FV_ChaseLeave")
		if tugBound then
			ContextActionService:UnbindAction(TUG_ACTION)
			tugBound = false
		end
		for _, c in connections do
			c:Disconnect()
		end
		table.clear(connections)
		if cameraConn then
			cameraConn:Disconnect()
			cameraConn = nil
		end
		table.clear(updaters)
		edgeGui:Destroy()
		gui:Destroy()
	end

	---------------------------------------------------------------- leave
	-- The red button at the bottom of the screen: hold it (or Backspace, or
	-- the gamepad's View button) to give up the chase. A hold, not a tap, so a
	-- thumb that brushes it on a phone doesn't throw the chase away. It sits
	-- under the tug gauge, clear of HAUL (bottom right) and LEFT / RIGHT.
	local LEAVE_ACTION = "FV_ChaseLeave"
	local LEAVE_HOLD = 0.6 -- seconds to hold
	local LEAVE_KEYS = { Enum.KeyCode.Backspace, Enum.KeyCode.ButtonSelect }
	local onLeave: (() -> ())? = nil
	local leaveHeld: { [any]: boolean } = {} -- what is holding it: an InputObject or a key
	local leaveProgress = 0
	local leaveMode: Mode? = nil
	local leaveBound = false

	local leaveLayer = frame({ Name = "Leave", Size = UDim2.fromScale(1, 1), ZIndex = 95 }, root)
	local leaveBtn: TextButton = new("TextButton", {
		Name = "LeaveButton",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -10),
		Size = UDim2.fromOffset(236, 46),
		BackgroundColor3 = RED,
		BorderSizePixel = 0,
		AutoButtonColor = false,
		Text = "",
		ClipsDescendants = true,
		Visible = false,
		ZIndex = 96,
	}, leaveLayer)
	corner(leaveBtn, 10)
	stroke(leaveBtn, INK, 2.5)
	local leaveScale = uiScale(leaveBtn)
	-- a lighter band on top, like the light catching a painted board
	local leaveShine = frame({
		Size = UDim2.new(1, 0, 0.45, 0),
		BackgroundColor3 = shade(RED, 0.18),
		BackgroundTransparency = 0,
		ZIndex = 97,
	}, leaveBtn)
	corner(leaveShine, 10)
	-- the hold fills in dark from the left
	local leaveFill = frame({
		Size = UDim2.fromScale(0, 1),
		BackgroundColor3 = shade(RED, -0.45),
		BackgroundTransparency = 0,
		ZIndex = 98,
	}, leaveBtn)
	local leaveText = label({
		Size = UDim2.fromScale(1, 1),
		Text = "HOLD TO LEAVE",
		TextSize = 22,
		FontFace = CONDENSED,
		TextColor3 = CREAM,
		ZIndex = 99,
	}, leaveBtn)
	stroke(leaveText, INK, 1.5, 0, false)
	-- The Blender button (assets/UI/ButtonRed.png) once it's uploaded; until
	-- then the red board drawn above.
	do
		local okArt, Art = pcall(require, script.Parent.Parent.UI.Art)
		local okCfg, UIArt = pcall(require, ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("UIArt"))
		local pic = okCfg and UIArt.Kit.ButtonRed
		if okArt and pic and pic.id ~= "" and Art.back(leaveBtn, pic, 46 / pic.size.Y) then
			leaveBtn.BackgroundTransparency = 1
			leaveShine.Visible = false
			local edge = leaveBtn:FindFirstChildOfClass("UIStroke")
			if edge then
				edge.Enabled = false
			end
			leaveFill.BackgroundTransparency = 0.45
			leaveFill.Position = UDim2.fromOffset(4, 4)
			leaveFill.ZIndex = 98
		end
	end

	local function leaveRelease(what: any)
		leaveHeld[what] = nil
	end
	leaveBtn.InputBegan:Connect(function(input: InputObject)
		local t = input.UserInputType
		if onLeave and (t == Enum.UserInputType.Touch or t == Enum.UserInputType.MouseButton1) then
			leaveHeld[input] = true
		end
	end)
	leaveBtn.InputEnded:Connect(function(input: InputObject)
		leaveRelease(input)
	end)
	table.insert(
		connections,
		UserInputService.InputEnded:Connect(function(input: InputObject)
			-- a finger or the mouse let go anywhere (it may have slid off)
			leaveRelease(input)
		end)
	)
	local function onLeaveAction(_: string, state: Enum.UserInputState, input: InputObject): Enum.ContextActionResult
		if not onLeave then
			return Enum.ContextActionResult.Pass
		end
		if state == Enum.UserInputState.Begin then
			leaveHeld[input.KeyCode] = true
		elseif state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
			leaveHeld[input.KeyCode] = nil
		end
		return Enum.ContextActionResult.Sink
	end

	every(function(dt: number, _now: number)
		if not onLeave then
			return true
		end
		if mode ~= leaveMode then
			leaveMode = mode
			leaveText.Text = if mode == "gamepad" then "HOLD VIEW TO LEAVE"
				elseif mode == "keyboard" then "HOLD TO LEAVE  [BKSP]"
				else "HOLD TO LEAVE"
		end
		local holding = next(leaveHeld) ~= nil
		if holding then
			leaveProgress = math.min(1, leaveProgress + dt / LEAVE_HOLD)
		else
			leaveProgress = math.max(0, leaveProgress - dt * 3)
		end
		leaveFill.Size = UDim2.fromScale(leaveProgress, 1)
		leaveScale.Scale = if holding then 0.95 else 1
		if leaveProgress >= 1 then
			local fn = onLeave
			onLeave = nil
			leaveBtn.Visible = false
			table.clear(leaveHeld)
			task.spawn(fn)
		end
		return true
	end)

	local function leave(_self: Ui, fn: (() -> ())?)
		if destroyed then
			return
		end
		onLeave = fn
		leaveProgress = 0
		table.clear(leaveHeld)
		leaveBtn.Visible = fn ~= nil
		if fn and not leaveBound then
			leaveBound = true
			ContextActionService:BindActionAtPriority(LEAVE_ACTION, onLeaveAction, false, PRIORITY + 2, table.unpack(LEAVE_KEYS))
		elseif not fn and leaveBound then
			leaveBound = false
			ContextActionService:UnbindAction(LEAVE_ACTION)
		end
	end

	local ui: Ui = {
		timeScale = 1,
		odds = odds,
		title = showTitle,
		prompt = prompt,
		setProgress = setProgress,
		finale = finale,
		result = result,
		hint = hint,
		mashSoon = mashSoon,
		tugStart = tugStart,
		tugUpdate = tugUpdate,
		tugBrace = tugBrace,
		tugEnd = tugEnd,
		leave = leave,
		destroy = destroy,
	}
	uiRef = ui
	return ui
end

return QteUI
