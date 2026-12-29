--!strict
-- 2D screen layer of the chase cinematic: the widescreen letterbox (2.39:1,
-- and the narrow "eyes" strip of the spaghetti-western close-up), a warm
-- edge vignette that can pulse a colour, and a full-screen flash.
-- One ScreenGui ("ChaseCinematic", DisplayOrder 55, below the QTE UI at 60)
-- that is destroyed with the cinematic. Film.luau adds its own layers to the
-- same ScreenGui.

local Util = require(script.Parent.Util)

local Screen = {}

local TUNING = {
	displayOrder = 55,
	barEase = 6, -- 1/s for slow drifts of the bar height (resizes)
	barColor = Color3.fromRGB(4, 3, 2),
	vignette = {
		depth = 0.36, -- fraction of the screen the edge gradient covers
		ease = 4,
		color = Color3.fromRGB(26, 12, 4), -- burnt umber, not pure black
	},
}

export type Screen = {
	gui: ScreenGui,
	-- Height of each black bar as a fraction of the screen. A change bigger
	-- than a hair starts an eased move lasting `seconds` (default 0.6).
	setBars: (fraction: number, seconds: number?) -> (),
	barFraction: () -> number,
	setVignette: (opacity: number) -> (),
	pulseVignette: (color: Color3, opacity: number, duration: number) -> (),
	flash: (color: Color3, opacity: number, duration: number) -> (),
	update: (dt: number) -> (),
	destroy: () -> (),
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

function Screen.new(parentGui: Instance?, camera: Camera): Screen
	local gui = Instance.new("ScreenGui")
	gui.Name = "ChaseCinematic"
	gui.IgnoreGuiInset = true
	-- IgnoreGuiInset alone still stops at a phone's notch, which left the vignette
	-- and the bars short of the edges. None is also what camera.ViewportSize measures.
	gui.ScreenInsets = Enum.ScreenInsets.None
	gui.ResetOnSpawn = false
	gui.DisplayOrder = TUNING.displayOrder
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling

	-- Z order: film layers (Film.luau) use 2..8, vignette 10, flash 11, bars 20.
	local vig = TUNING.vignette
	local edge = Util.numSeq({ { 0, 0 }, { 0.5, 0.6 }, { 1, 1 } })
	local edges: { Frame } = {}
	local function makeEdge(name: string, size: UDim2, pos: UDim2, anchor: Vector2, rot: number)
		local f = frame(gui, name, 10)
		f.Size = size
		f.Position = pos
		f.AnchorPoint = anchor
		gradient(f, rot, edge)
		table.insert(edges, f)
	end
	makeEdge("VigTop", UDim2.fromScale(1, vig.depth), UDim2.fromScale(0, 0), Vector2.new(0, 0), 90)
	makeEdge("VigBottom", UDim2.fromScale(1, vig.depth), UDim2.fromScale(0, 1), Vector2.new(0, 1), 270)
	makeEdge("VigLeft", UDim2.fromScale(vig.depth * 0.8, 1), UDim2.fromScale(0, 0), Vector2.new(0, 0), 0)
	makeEdge("VigRight", UDim2.fromScale(vig.depth * 0.8, 1), UDim2.fromScale(1, 0), Vector2.new(1, 0), 180)

	local flashFrame = frame(gui, "Flash", 11)
	flashFrame.Size = UDim2.fromScale(1, 1)

	local barTop = frame(gui, "BarTop", 20)
	barTop.BackgroundTransparency = 0
	barTop.BackgroundColor3 = TUNING.barColor
	barTop.Size = UDim2.new(1, 0, 0, 0)
	barTop.Position = UDim2.new(0, 0, 0, -2)
	local barBottom = frame(gui, "BarBottom", 20)
	barBottom.BackgroundTransparency = 0
	barBottom.BackgroundColor3 = TUNING.barColor
	barBottom.AnchorPoint = Vector2.new(0, 1)
	barBottom.Size = UDim2.new(1, 0, 0, 0)
	barBottom.Position = UDim2.new(0, 0, 1, 2)
	-- A hairline of warm light on the inner edge of each bar (anamorphic feel).
	for _, b in { barTop, barBottom } do
		local line = frame(b, "Edge", 21)
		line.AnchorPoint = Vector2.new(0, if b == barTop then 1 else 0)
		line.Position = UDim2.fromScale(0, if b == barTop then 1 else 0)
		line.Size = UDim2.new(1, 0, 0, 1)
		line.BackgroundColor3 = Color3.fromRGB(120, 70, 30)
		line.BackgroundTransparency = 0.75
	end

	gui.Parent = parentGui

	-- State ------------------------------------------------------------------
	local bar, barFrom, barTo = 0, 0, 0
	local barT, barLen = 1, 0.6
	local vigTarget, vigBase = 0, 0
	local pulseColor, pulse, pulseDecay = vig.color, 0, 1
	local flashColor, flashAlpha, flashDecay = Color3.new(1, 1, 1), 0, 1
	local alive = true

	local self = {} :: Screen
	self.gui = gui

	function self.setBars(fraction: number, seconds: number?)
		fraction = math.clamp(fraction, 0, 0.49)
		if math.abs(fraction - barTo) < 0.004 then
			barTo = fraction -- tiny drift (window resize): let update() follow it
			return
		end
		barFrom = bar
		barTo = fraction
		barT = 0
		barLen = math.max(seconds or 0.6, 0.01)
	end
	function self.barFraction(): number
		return bar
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

	function self.update(dt: number)
		if not alive then
			return
		end
		local h = math.max(camera.ViewportSize.Y, 1)

		-- Letterbox: a timed ease for real moves, a damp for tiny drifts.
		if barT < 1 then
			barT = math.min(1, barT + dt / barLen)
			bar = Util.lerp(barFrom, barTo, Util.smootherstep(barT))
		else
			bar = Util.damp(bar, barTo, TUNING.barEase, dt)
		end
		local barH = math.floor(bar * h + 0.5)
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
		flashAlpha = math.max(0, flashAlpha - flashDecay * dt)
		flashFrame.BackgroundColor3 = flashColor
		flashFrame.BackgroundTransparency = 1 - flashAlpha
		flashFrame.Visible = flashAlpha > 0.003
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
