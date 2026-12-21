--!strict
-- 2D screen layer of the chase cinematic: letterbox bars, radial speed lines,
-- an edge vignette that can pulse a colour, and a full-screen flash.
-- One ScreenGui (DisplayOrder 55, below the QTE UI at 60) that is destroyed
-- with the cinematic. Every value eases toward a target in update(), so
-- events only set targets / fire pulses.

local Util = require(script.Parent.Util)

local Screen = {}

local TUNING = {
	displayOrder = 55,
	letterboxEase = 5, -- 1/s, how fast the bars slide to their target
	lines = {
		count = 64,
		minActive = 0.45, -- fraction of the lines in use at low intensity (all of them at full + bursts)
		innerRadius = 0.26, -- fraction of the screen diagonal where a streak starts
		outerRadius = 0.66,
		length = { 0.08, 0.26 }, -- fraction of the diagonal
		thickness = { 1.5, 6.5 }, -- pixels (scaled by screen height / 1080)
		speed = { 1.6, 3.4 }, -- lifecycles per second at full intensity
		maxOpacity = 0.72,
		ease = 6,
		color = Color3.fromRGB(255, 252, 240),
		-- Manga style: black ink lines on a bright scene, white on a dark one
		-- (setInk 1 = ink). Burst colours tint on top.
		inkColor = Color3.fromRGB(18, 12, 22),
		inkOpacity = 0.85, -- ink reads stronger than white, so it is drawn a little lighter
	},
	vignette = {
		depth = 0.34, -- fraction of the screen the edge gradient covers
		ease = 4,
		color = Color3.fromRGB(10, 8, 6),
	},
}

export type Screen = {
	gui: ScreenGui,
	setLetterbox: (fraction: number) -> (),
	setSpeedLines: (intensity: number) -> (),
	setInk: (amount: number) -> (),
	burstLines: (amount: number, duration: number, color: Color3?) -> (),
	setVignette: (opacity: number) -> (),
	pulseVignette: (color: Color3, opacity: number, duration: number) -> (),
	flash: (color: Color3, opacity: number, duration: number) -> (),
	setFlashNow: (color: Color3, opacity: number) -> (),
	update: (dt: number) -> (),
	destroy: () -> (),
}

type Line = {
	frame: Frame,
	angle: number,
	phase: number,
	speed: number,
	length: number,
	thickness: number,
	alpha: number,
}

local function frame(parent: Instance, name: string, z: number): Frame
	local f = Instance.new("Frame")
	f.Name = name
	f.BorderSizePixel = 0
	f.BackgroundColor3 = Color3.new(0, 0, 0)
	f.BackgroundTransparency = 1
	f.ZIndex = z
	f.Parent = parent
	return f
end

local function gradient(parent: Instance, rotation: number, transparency: NumberSequence): UIGradient
	local g = Instance.new("UIGradient")
	g.Rotation = rotation
	g.Transparency = transparency
	g.Color = ColorSequence.new(Color3.new(1, 1, 1))
	g.Parent = parent
	return g
end

function Screen.new(parentGui: Instance?, camera: Camera, rng: Random): Screen
	local gui = Instance.new("ScreenGui")
	gui.Name = "ChaseCinematic"
	gui.IgnoreGuiInset = true
	gui.ResetOnSpawn = false
	gui.DisplayOrder = TUNING.displayOrder
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling

	-- Speed lines (bottom), vignette, flash, letterbox (top).
	local linesRoot = frame(gui, "SpeedLines", 1)
	linesRoot.Size = UDim2.fromScale(1, 1)

	local vig = TUNING.vignette
	local edge = Util.numSeq({ { 0, 0 }, { 0.55, 0.62 }, { 1, 1 } })
	local edges: { Frame } = {}
	local function makeEdge(name: string, size: UDim2, pos: UDim2, anchor: Vector2, rot: number)
		local f = frame(gui, name, 2)
		f.Size = size
		f.Position = pos
		f.AnchorPoint = anchor
		gradient(f, rot, edge)
		table.insert(edges, f)
	end
	makeEdge("VigTop", UDim2.fromScale(1, vig.depth), UDim2.fromScale(0, 0), Vector2.new(0, 0), 90)
	makeEdge("VigBottom", UDim2.fromScale(1, vig.depth), UDim2.fromScale(0, 1), Vector2.new(0, 1), 270)
	makeEdge("VigLeft", UDim2.fromScale(vig.depth * 0.75, 1), UDim2.fromScale(0, 0), Vector2.new(0, 0), 0)
	makeEdge("VigRight", UDim2.fromScale(vig.depth * 0.75, 1), UDim2.fromScale(1, 0), Vector2.new(1, 0), 180)

	local flashFrame = frame(gui, "Flash", 3)
	flashFrame.Size = UDim2.fromScale(1, 1)

	local barTop = frame(gui, "BarTop", 4)
	barTop.BackgroundTransparency = 0
	barTop.Size = UDim2.new(1, 0, 0, 0)
	barTop.Position = UDim2.new(0, 0, 0, -2)
	local barBottom = frame(gui, "BarBottom", 4)
	barBottom.BackgroundTransparency = 0
	barBottom.AnchorPoint = Vector2.new(0, 1)
	barBottom.Size = UDim2.new(1, 0, 0, 0)
	barBottom.Position = UDim2.new(0, 0, 1, 2)

	local streak = Util.numSeq({ { 0, 1 }, { 0.55, 0.15 }, { 0.85, 0 }, { 1, 0.7 } })
	local L = TUNING.lines
	local lines: { Line } = {}
	local function respawn(line: Line, initial: boolean)
		line.angle = rng:NextNumber(0, math.pi * 2)
		line.phase = if initial then rng:NextNumber() else 0
		line.speed = rng:NextNumber(L.speed[1], L.speed[2])
		line.length = rng:NextNumber(L.length[1], L.length[2])
		line.thickness = rng:NextNumber(L.thickness[1], L.thickness[2])
		line.alpha = rng:NextNumber(0.45, 1)
	end
	for i = 1, L.count do
		local f = frame(linesRoot, "Line", 1)
		f.AnchorPoint = Vector2.new(0.5, 0.5)
		f.BackgroundColor3 = L.color
		f.Visible = false
		gradient(f, 0, streak)
		local line: Line = { frame = f, angle = 0, phase = 0, speed = 1, length = 0.1, thickness = 2, alpha = 1 }
		respawn(line, true)
		lines[i] = line
	end

	gui.Parent = parentGui

	-- State ------------------------------------------------------------------
	local letterboxTarget, letterbox = 0, 0
	local speedTarget, speed = 0, 0
	local burst, burstDecay = 0, 1
	local lineColor = L.color
	local ink, inkTarget = 0, 0
	local vigTarget, vigBase = 0, 0
	local pulseColor, pulse, pulseDecay = vig.color, 0, 1
	local flashColor, flashAlpha, flashDecay = Color3.new(1, 1, 1), 0, 1
	local alive = true

	local self = {} :: Screen
	self.gui = gui

	function self.setLetterbox(fraction: number)
		letterboxTarget = fraction
	end
	function self.setSpeedLines(intensity: number)
		speedTarget = Util.clamp01(intensity)
	end
	function self.setInk(amount: number)
		inkTarget = Util.clamp01(amount)
	end
	function self.burstLines(amount: number, duration: number, color: Color3?)
		if amount >= burst then
			burst = amount
			burstDecay = amount / math.max(duration, 0.05)
			lineColor = color or L.color
		end
	end
	function self.setVignette(opacity: number)
		vigTarget = opacity
	end
	function self.pulseVignette(color: Color3, opacity: number, duration: number)
		pulseColor = color
		pulse = math.max(pulse, opacity)
		pulseDecay = pulse / math.max(duration, 0.05)
	end
	function self.flash(color: Color3, opacity: number, duration: number)
		if opacity >= flashAlpha then
			flashColor = color
		end
		flashAlpha = math.max(flashAlpha, opacity)
		flashDecay = flashAlpha / math.max(duration, 0.03)
	end
	function self.setFlashNow(color: Color3, opacity: number)
		flashColor = color
		flashAlpha = opacity
		flashDecay = 0
	end

	function self.update(dt: number)
		if not alive then
			return
		end
		local view = camera.ViewportSize
		local w, h = math.max(view.X, 1), math.max(view.Y, 1)
		local diag = math.sqrt(w * w + h * h)
		local px = h / 1080

		-- Letterbox
		letterbox = Util.damp(letterbox, letterboxTarget, TUNING.letterboxEase, dt)
		local barH = math.floor(letterbox * h + 0.5)
		barTop.Size = UDim2.new(1, 0, 0, barH + 2)
		barBottom.Size = UDim2.new(1, 0, 0, barH + 2)
		barTop.Visible = barH > 0
		barBottom.Visible = barH > 0

		-- Vignette (+ coloured pulse on top)
		vigBase = Util.damp(vigBase, vigTarget, vig.ease, dt)
		pulse = math.max(0, pulse - pulseDecay * dt)
		local vigAlpha = math.clamp(vigBase + pulse, 0, 0.95)
		local vigColor = vig.color:Lerp(pulseColor, if vigAlpha > 0 then math.clamp(pulse / vigAlpha, 0, 1) else 0)
		for _, f in edges do
			f.BackgroundTransparency = 1 - vigAlpha
			f.BackgroundColor3 = vigColor
			f.Visible = vigAlpha > 0.005
		end

		-- Flash
		if flashDecay > 0 then
			flashAlpha = math.max(0, flashAlpha - flashDecay * dt)
		end
		flashFrame.BackgroundColor3 = flashColor
		flashFrame.BackgroundTransparency = 1 - flashAlpha
		flashFrame.Visible = flashAlpha > 0.003

		-- Speed lines
		speed = Util.damp(speed, speedTarget, L.ease, dt)
		burst = math.max(0, burst - burstDecay * dt)
		local intensity = math.clamp(speed + burst, 0, 1.4)
		ink = Util.damp(ink, inkTarget, 8, dt)
		local base = L.color:Lerp(L.inkColor, ink)
		-- Bursts tint white ink toward their colour; black ink keeps its weight.
		local color = base:Lerp(lineColor, math.clamp(burst * 1.5, 0, 1) * (1 - 0.6 * ink))
		local opacity = L.maxOpacity * Util.lerp(1, L.inkOpacity, ink)
		local visible = intensity > 0.02
		local active = math.floor(#lines * math.clamp(L.minActive + (1 - L.minActive) * intensity, 0, 1) + 0.5)
		local cx, cy = w * 0.5, h * 0.5
		for i, line in lines do
			local f = line.frame
			if not visible or i > active then
				f.Visible = false
				continue
			end
			line.phase += dt * line.speed * (0.5 + intensity)
			if line.phase >= 1 then
				respawn(line, false)
			end
			local p = line.phase
			local r = Util.lerp(L.innerRadius, L.outerRadius, p) * diag
			local len = line.length * diag * (0.45 + 0.75 * intensity)
			local x, y = math.cos(line.angle), math.sin(line.angle)
			f.Position = UDim2.fromOffset(cx + x * r, cy + y * r)
			f.Size = UDim2.fromOffset(len, math.max(1, line.thickness * px * (0.6 + 0.6 * intensity)))
			f.Rotation = math.deg(line.angle)
			f.BackgroundColor3 = color
			local fade = math.sin(math.pi * p)
			f.BackgroundTransparency = 1 - math.clamp(opacity * intensity * line.alpha * fade, 0, 0.9)
			f.Visible = true
		end
	end

	function self.destroy()
		if not alive then
			return
		end
		alive = false
		gui:Destroy()
	end

	return self
end

return Screen
