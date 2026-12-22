--!strict
-- Comic-book / anime screen layer of the chase cinematic (one ScreenGui at
-- DisplayOrder 56: above the letterbox (55), below the QTE UI (60)).
--   inkLines   radial manga speed lines converging on a screen point
--              (impact frames: thick black or white ink; dash: zoom lines)
--   slash      a sword-slash streak across the screen (dash)
--   comic      freeze-frame comic panel: tilted gutters slam in, halftone dots,
--              a caption box (+ optional sub caption), then the panel flies apart
--   aberration fake chromatic aberration: red / cyan edge-tinted, offset frames
-- Every GuiObject is created once in new() and reused (about 330 in total).
-- All timing here is real time: these are screen graphics and should read at
-- the same pace whatever the chase time scale.

local Util = require(script.Parent.Util)

local Panel = {}

local INK = Color3.fromRGB(14, 10, 18)
local PAPER = Color3.fromRGB(255, 251, 238)

local TUNING = {
	displayOrder = 56,
	font = Enum.Font.Bangers,
	ink = {
		count = 48,
		inner = { 0.07, 0.2 }, -- fraction of the screen diagonal left clear around the focus
		thickness = { 3, 16 }, -- px at 1080p
		taper = 0.45, -- fraction of a line's length that fades in from its inner end
	},
	zoom = {
		thickness = { 1.5, 5 },
		inner = { 0.16, 0.34 },
		rush = 0.75, -- how far the inner radius rushes in over the burst (fraction of start)
	},
	slash = {
		grow = 0.07, -- seconds to cut across
		life = 0.38,
		height = 22, -- px at 1080p, start thickness
	},
	panel = {
		tilt = 3.5, -- degrees
		slamTime = 0.09,
		slamScale = 1.35,
		holdTime = 0.55,
		flyTime = 0.28,
		gutter = 0.055, -- fraction of the screen height (white paper strip)
		line = 7, -- px at 1080p (black ink line on the inner edge of the gutter)
		diagonalX = 0.8, -- where the diagonal gutter cuts the screen
		captionColor = Color3.fromRGB(255, 224, 84),
		subColor = PAPER,
	},
	halftone = {
		cols = 22,
		rows = 12,
		minDot = 0.06, -- dot diameter as a fraction of the cell, at the centre
		maxDot = 0.95, -- at the corners
		transparency = 0.72,
	},
	aberration = {
		offset = 14, -- px at 1080p
		transparency = 0.5,
	},
}

export type Panel = {
	gui: ScreenGui,
	-- Radial ink lines converging on `focus` (viewport px; nil = screen centre).
	-- style "impact": thick lines that pop in for `holdFrames` rendered frames, then fade over `fade` s.
	-- style "zoom": thinner lines rushing toward the focus over `fade` s.
	inkLines: (style: string, color: Color3, focus: (() -> Vector2?)?, holdFrames: number, fade: number, amount: number?) -> (),
	slash: (color: Color3?) -> (),
	comic: (caption: string?, sub: string?, scale: number?) -> (),
	aberration: (frames: number, strength: number?) -> (),
	update: (dt: number) -> (),
	destroy: () -> (),
}

type InkLine = { frame: Frame, angle: number, inner: number, thickness: number, alpha: number }

local function frame(parent: Instance, name: string, z: number, color: Color3?): Frame
	local f = Instance.new("Frame")
	f.Name = name
	f.BorderSizePixel = 0
	f.BackgroundColor3 = color or INK
	f.BackgroundTransparency = 1
	f.ZIndex = z
	f.Parent = parent
	return f
end

local function corner(parent: Instance, scale: number)
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(scale, 0)
	c.Parent = parent
end

local function stroke(parent: Instance, thickness: number, color: Color3, border: boolean): UIStroke
	local s = Instance.new("UIStroke")
	s.Thickness = thickness
	s.Color = color
	s.LineJoinMode = Enum.LineJoinMode.Miter
	s.ApplyStrokeMode = if border then Enum.ApplyStrokeMode.Border else Enum.ApplyStrokeMode.Contextual
	s.Parent = parent
	return s
end

function Panel.new(parentGui: Instance?, camera: Camera, rng: Random): Panel
	local gui = Instance.new("ScreenGui")
	gui.Name = "ChaseComic"
	gui.IgnoreGuiInset = true
	gui.ResetOnSpawn = false
	gui.DisplayOrder = TUNING.displayOrder
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling

	-- Halftone (z 1) ---------------------------------------------------------
	local H = TUNING.halftone
	local halftone = frame(gui, "Halftone", 1)
	halftone.Size = UDim2.fromScale(1, 1)
	halftone.Visible = false
	type Dot = { frame: Frame, d: number }
	local dots: { Dot } = {}
	for r = 1, H.rows do
		for c = 1, H.cols do
			local f = frame(halftone, "Dot", 1)
			f.AnchorPoint = Vector2.new(0.5, 0.5)
			f.BackgroundTransparency = 0
			corner(f, 0.5)
			-- Stagger every other row like a print screen.
			local x = (c - 0.5 + (if r % 2 == 0 then 0.5 else 0)) / H.cols
			local y = (r - 0.5) / H.rows
			f.Position = UDim2.fromScale(x, y)
			local dx, dy = (x - 0.5) * 2, (y - 0.5) * 2
			local d = Util.clamp01(math.sqrt(dx * dx + dy * dy) / math.sqrt(2))
			table.insert(dots, { frame = f, d = d })
		end
	end

	-- Ink lines (z 2) ----------------------------------------------------------
	local inkRoot = frame(gui, "InkLines", 2)
	inkRoot.Size = UDim2.fromScale(1, 1)
	local I = TUNING.ink
	local inkLines: { InkLine } = {}
	for i = 1, I.count do
		local f = frame(inkRoot, "Ink", 2)
		f.AnchorPoint = Vector2.new(0.5, 0.5)
		f.Visible = false
		local g = Instance.new("UIGradient")
		g.Transparency = Util.numSeq({ { 0, 1 }, { I.taper, 0 }, { 1, 0 } })
		g.Parent = f
		inkLines[i] = { frame = f, angle = 0, inner = 0.1, thickness = 4, alpha = 1 }
	end

	-- Slashes (z 3) --------------------------------------------------------------
	type Slash = { holder: Frame, blade: Frame, core: Frame, t: number, active: boolean, color: Color3 }
	local slashes: { Slash } = {}
	for i = 1, 2 do
		local holder = frame(gui, "Slash", 3)
		holder.AnchorPoint = Vector2.new(0.5, 0.5)
		holder.Visible = false
		local blade = frame(holder, "Blade", 3, PAPER)
		blade.AnchorPoint = Vector2.new(0, 0.5)
		blade.Position = UDim2.fromScale(0, 0.5)
		corner(blade, 1)
		stroke(blade, 3, INK, true)
		local core = frame(blade, "Core", 4, PAPER)
		core.AnchorPoint = Vector2.new(0.5, 0.5)
		core.Position = UDim2.fromScale(0.5, 0.5)
		core.Size = UDim2.fromScale(0.96, 0.4)
		core.BackgroundTransparency = 0
		corner(core, 1)
		slashes[i] = { holder = holder, blade = blade, core = core, t = 0, active = false, color = PAPER }
	end

	-- Comic panel (z 5..8) ---------------------------------------------------------
	local P = TUNING.panel
	local tilt = frame(gui, "PanelTilt", 5)
	tilt.AnchorPoint = Vector2.new(0.5, 0.5)
	tilt.Position = UDim2.fromScale(0.5, 0.5)
	tilt.Size = UDim2.fromScale(1.06, 1.06)
	tilt.Visible = false
	local tiltScale = Instance.new("UIScale")
	tiltScale.Parent = tilt

	type Piece = { frame: Frame, line: Frame, home: UDim2, out: Vector2, spin: number }
	local pieces: { Piece } = {}
	-- A white gutter strip with a black ink line on its inner edge.
	local function piece(name: string, size: UDim2, pos: UDim2, anchor: Vector2, lineSide: string, out: Vector2, rot: number?): Piece
		local f = frame(tilt, name, 6, PAPER)
		f.BackgroundTransparency = 0
		f.Size = size
		f.Position = pos
		f.AnchorPoint = anchor
		f.Rotation = rot or 0
		local line = frame(f, "Ink", 7)
		line.BackgroundTransparency = 0
		if lineSide == "bottom" then
			line.AnchorPoint = Vector2.new(0, 1)
			line.Position = UDim2.fromScale(0, 1)
		elseif lineSide == "top" then
			line.Position = UDim2.fromScale(0, 0)
		elseif lineSide == "right" then
			line.AnchorPoint = Vector2.new(1, 0)
			line.Position = UDim2.fromScale(1, 0)
		elseif lineSide == "left" then
			line.Position = UDim2.fromScale(0, 0)
		end
		local p: Piece = { frame = f, line = line, home = pos, out = out, spin = rng:NextNumber(-25, 25) }
		table.insert(pieces, p)
		return p
	end
	local gy = P.gutter + 0.03 -- the tilt frame is oversized; keep some gutter on screen
	local top = piece("Top", UDim2.fromScale(1.1, gy), UDim2.fromScale(0.5, 0), Vector2.new(0.5, 0), "bottom", Vector2.new(0, -1))
	local bottom = piece("Bottom", UDim2.fromScale(1.1, gy), UDim2.fromScale(0.5, 1), Vector2.new(0.5, 1), "top", Vector2.new(0, 1))
	local left = piece("Left", UDim2.fromScale(gy * 0.6, 1.1), UDim2.fromScale(0, 0.5), Vector2.new(0, 0.5), "right", Vector2.new(-1, 0))
	local right = piece("Right", UDim2.fromScale(gy * 0.6, 1.1), UDim2.fromScale(1, 0.5), Vector2.new(1, 0.5), "left", Vector2.new(1, 0))
	-- Diagonal gutter: makes the screen read as a page with two panels.
	local diagPiece = frame(tilt, "Diagonal", 6, PAPER)
	diagPiece.BackgroundTransparency = 0
	diagPiece.AnchorPoint = Vector2.new(0.5, 0.5)
	diagPiece.Rotation = 14
	diagPiece.Size = UDim2.fromScale(0.022, 1.4)
	local diagHome = UDim2.fromScale(P.diagonalX, 0.5)
	diagPiece.Position = diagHome
	local diagL = frame(diagPiece, "InkL", 7)
	diagL.BackgroundTransparency = 0
	local diagR = frame(diagPiece, "InkR", 7)
	diagR.BackgroundTransparency = 0
	diagR.AnchorPoint = Vector2.new(1, 0)
	diagR.Position = UDim2.fromScale(1, 0)
	table.insert(pieces, { frame = diagPiece, line = diagL, home = diagHome, out = Vector2.new(1.3, -0.2), spin = 30 })

	local function captionBox(name: string, color: Color3, anchor: Vector2, pos: UDim2, size: UDim2, rot: number): (Frame, TextLabel)
		-- Holder moves / rotates; the hard drop shadow and the box are siblings
		-- so the shadow can sit behind the box.
		local holder = frame(tilt, name, 8)
		holder.AnchorPoint = anchor
		holder.Position = pos
		holder.Size = size
		holder.Rotation = rot
		local shadow = frame(holder, "Shadow", 8)
		shadow.BackgroundTransparency = 0
		shadow.Size = UDim2.fromScale(1, 1)
		shadow.Position = UDim2.new(0, 8, 0, 8)
		local box = frame(holder, "Box", 9, color)
		box.BackgroundTransparency = 0
		box.Size = UDim2.fromScale(1, 1)
		stroke(box, 4, INK, true)
		local label = Instance.new("TextLabel")
		label.Name = "Text"
		label.BackgroundTransparency = 1
		label.Size = UDim2.fromScale(0.92, 0.8)
		label.AnchorPoint = Vector2.new(0.5, 0.5)
		label.Position = UDim2.fromScale(0.5, 0.52)
		label.Font = TUNING.font
		label.TextScaled = true
		label.TextColor3 = INK
		label.Text = ""
		label.ZIndex = 10
		label.Parent = box
		return holder, label
	end
	local capHome = UDim2.fromScale(0.07, 0.15)
	local caption, captionText = captionBox("Caption", P.captionColor, Vector2.new(0, 0), capHome, UDim2.fromScale(0.44, 0.095), -2.5)
	local subHome = UDim2.fromScale(0.74, 0.83)
	local sub, subText = captionBox("Sub", P.subColor, Vector2.new(1, 1), subHome, UDim2.fromScale(0.34, 0.06), 1.5)

	-- Chromatic aberration (z 10) ------------------------------------------------------
	local function caFrame(name: string, color: Color3, seq: NumberSequence): Frame
		local f = frame(gui, name, 10, color)
		f.Size = UDim2.fromScale(1, 1)
		f.Visible = false
		local g = Instance.new("UIGradient")
		g.Transparency = seq
		g.Parent = f
		return f
	end
	local caRed = caFrame("AberrationRed", Color3.fromRGB(255, 40, 60), Util.numSeq({ { 0, 0 }, { 0.3, 0.85 }, { 0.6, 1 }, { 1, 1 } }))
	local caCyan = caFrame("AberrationCyan", Color3.fromRGB(40, 230, 255), Util.numSeq({ { 0, 1 }, { 0.4, 1 }, { 0.7, 0.85 }, { 1, 0 } }))

	gui.Parent = parentGui

	-- State ----------------------------------------------------------------------------
	local alive = true
	local inkStyle = "impact"
	local inkColor = INK
	local inkFocus: (() -> Vector2?)? = nil
	local inkHold, inkFade, inkT, inkAmount = 0, 0.2, 1, 1
	local inkActive = false
	local panelT, panelActive, panelScale = 0, false, 1
	local hasCaption, hasSub = false, false
	local caFrames, caStrength = 0, 1
	local lastView = Vector2.zero

	local self = {} :: Panel
	self.gui = gui

	function self.inkLines(style: string, color: Color3, focus: (() -> Vector2?)?, holdFrames: number, fade: number, amount: number?)
		inkStyle = style
		inkColor = color
		inkFocus = focus
		inkHold = math.max(0, math.floor(holdFrames))
		inkFade = math.max(fade, 0.03)
		inkT = 0
		inkAmount = math.clamp(amount or 1, 0.1, 1)
		inkActive = true
		local isZoom = style == "zoom"
		local inner = if isZoom then TUNING.zoom.inner else I.inner
		local th = if isZoom then TUNING.zoom.thickness else I.thickness
		for _, line in inkLines do
			line.angle = rng:NextNumber(0, math.pi * 2)
			line.inner = rng:NextNumber(inner[1], inner[2])
			-- A few very fat strokes among thin ones read as hand-inked.
			local r = rng:NextNumber()
			line.thickness = Util.lerp(th[1], th[2], r * r)
			line.alpha = rng:NextNumber(0.55, 1)
		end
	end

	function self.slash(color: Color3?)
		for i, s in slashes do
			s.active = true
			s.t = -(i - 1) * 0.035 -- the second, thinner cut trails a beat behind
			s.color = color or PAPER
			local view = camera.ViewportSize
			local w, h = math.max(view.X, 1), math.max(view.Y, 1)
			local ang = rng:NextNumber(-24, -10) * (if rng:NextNumber() < 0.5 then 1 else -1)
			s.holder.Rotation = ang + (i - 1) * rng:NextNumber(-4, 4)
			s.holder.Position = UDim2.fromOffset(w * 0.5 + rng:NextNumber(-0.08, 0.08) * w, h * (0.5 + (i - 1.5) * 0.1))
			s.holder.Size = UDim2.fromOffset(math.sqrt(w * w + h * h) * 1.15, 60)
		end
	end

	function self.comic(captionStr: string?, subStr: string?, scale: number?)
		panelActive = true
		panelT = 0
		panelScale = scale or 1
		hasCaption = captionStr ~= nil and captionStr ~= ""
		hasSub = subStr ~= nil and subStr ~= ""
		captionText.Text = captionStr or ""
		subText.Text = subStr or ""
		tilt.Rotation = (if rng:NextNumber() < 0.5 then -1 else 1) * TUNING.panel.tilt * rng:NextNumber(0.7, 1)
		for _, p in pieces do
			p.spin = rng:NextNumber(-30, 30)
		end
		tilt.Visible = true
	end

	function self.aberration(frames: number, strength: number?)
		caFrames = math.max(caFrames, math.floor(frames))
		caStrength = strength or 1
	end

	local function layoutStatic(w: number, h: number)
		local px = h / 1080
		local lw = math.max(2, math.floor(P.line * px + 0.5))
		top.line.Size = UDim2.new(1, 0, 0, lw)
		bottom.line.Size = UDim2.new(1, 0, 0, lw)
		left.line.Size = UDim2.new(0, lw, 1, 0)
		right.line.Size = UDim2.new(0, lw, 1, 0)
		diagL.Size = UDim2.new(0, lw, 1, 0)
		diagR.Size = UDim2.new(0, lw, 1, 0)
		-- Round dots: size in pixels, from the cell size.
		local cell = math.min(w / H.cols, h / H.rows)
		for _, d in dots do
			local k = Util.lerp(H.minDot, H.maxDot, d.d * d.d)
			local s = math.max(1, cell * k)
			d.frame.Size = UDim2.fromOffset(s, s)
		end
	end

	function self.update(dt: number)
		if not alive then
			return
		end
		local view = camera.ViewportSize
		local w, h = math.max(view.X, 1), math.max(view.Y, 1)
		if view ~= lastView then
			lastView = view
			layoutStatic(w, h)
		end
		local diag = math.sqrt(w * w + h * h)
		local px = h / 1080

		-- Ink lines ----------------------------------------------------------------
		if inkActive then
			local alpha: number
			local isZoom = inkStyle == "zoom"
			if inkHold > 0 then
				inkHold -= 1
				alpha = 1
			else
				inkT += dt
				local a = inkT / inkFade
				alpha = if isZoom then math.sin(math.pi * Util.clamp01(a)) ^ 0.5 else 1 - Util.smoothstep(a)
				if a >= 1 then
					inkActive = false
					alpha = 0
				end
			end
			local focus = if inkFocus then inkFocus() else nil
			local cx, cy = w * 0.5, h * 0.5
			if focus then
				cx = math.clamp(focus.X, w * 0.15, w * 0.85)
				cy = math.clamp(focus.Y, h * 0.15, h * 0.85)
			end
			local rush = if isZoom then 1 - TUNING.zoom.rush * Util.easeOutCubic(inkT / inkFade) else 1
			local n = math.floor(#inkLines * inkAmount + 0.5)
			for i, line in inkLines do
				local f = line.frame
				if alpha <= 0.01 or i > n then
					f.Visible = false
					continue
				end
				local r0 = line.inner * diag * rush
				local r1 = diag * 1.05
				local len = r1 - r0
				local mid = (r0 + r1) * 0.5
				local x, y = math.cos(line.angle), math.sin(line.angle)
				f.Position = UDim2.fromOffset(cx + x * mid, cy + y * mid)
				f.Size = UDim2.fromOffset(len, math.max(1, line.thickness * px))
				f.Rotation = math.deg(line.angle)
				f.BackgroundColor3 = inkColor
				f.BackgroundTransparency = 1 - math.clamp(alpha * line.alpha, 0, 1)
				f.Visible = true
			end
		end

		-- Slashes ----------------------------------------------------------------------
		local S = TUNING.slash
		for i, s in slashes do
			if not s.active then
				continue
			end
			s.t += dt
			if s.t < 0 then
				s.holder.Visible = false
				continue
			end
			local grow = Util.easeOutExpo(s.t / S.grow)
			local life = Util.clamp01(s.t / S.life)
			local thick = S.height * px * (if i == 1 then 1 else 0.5) * (1 - Util.smoothstep(life))
			-- Once fully across, the cut retracts from the start side.
			local tail = Util.smoothstep((s.t - S.grow) / (S.life - S.grow))
			s.blade.Position = UDim2.fromScale(tail * 0.9, 0.5)
			s.blade.Size = UDim2.new(math.max(grow - tail * 0.9, 0), 0, 0, math.max(1, thick))
			s.blade.BackgroundColor3 = s.color
			s.blade.BackgroundTransparency = 0
			s.core.BackgroundColor3 = Color3.new(1, 1, 1)
			s.holder.Visible = true
			if life >= 1 then
				s.active = false
				s.holder.Visible = false
			end
		end

		-- Comic panel --------------------------------------------------------------------
		if panelActive then
			panelT += dt
			local t = panelT
			local slamEnd = P.slamTime
			local holdEnd = slamEnd + P.holdTime * panelScale
			local flyEnd = holdEnd + P.flyTime
			-- Slam: oversized and snapping down with a little overshoot.
			local slam = Util.clamp01(t / slamEnd)
			local s = Util.lerp(P.slamScale, 1, Util.easeOutExpo(slam))
			if t > slamEnd and t < slamEnd + 0.12 then
				s = 1 - 0.025 * math.sin(math.pi * (t - slamEnd) / 0.12)
			end
			tiltScale.Scale = s
			local fly = Util.clamp01((t - holdEnd) / P.flyTime)
			local flyE = fly * fly
			for _, p in pieces do
				p.frame.Position = p.home + UDim2.fromScale(p.out.X * flyE * 0.6, p.out.Y * flyE * 0.6)
				p.frame.Rotation = (if p.frame == diagPiece then 14 else 0) + p.spin * flyE
			end
			-- Captions slide in from the sides and drop away.
			local inK = Util.easeOutExpo(Util.clamp01((t - 0.03) / 0.16))
			caption.Visible = hasCaption
			sub.Visible = hasSub
			caption.Position = capHome + UDim2.fromScale(-0.5 * (1 - inK), 0.4 * flyE)
			caption.Rotation = -2.5 - 12 * flyE
			local subIn = Util.easeOutExpo(Util.clamp01((t - 0.12) / 0.16))
			sub.Position = subHome + UDim2.fromScale(0.5 * (1 - subIn), 0.4 * flyE)
			sub.Rotation = 1.5 + 10 * flyE
			-- Halftone fades in with the slam and out as the panel breaks.
			local ht = Util.smoothstep(slam) * (1 - Util.smoothstep(fly))
			halftone.Visible = ht > 0.01
			local dotT = 1 - (1 - H.transparency) * ht
			for _, d in dots do
				d.frame.BackgroundTransparency = dotT
			end
			if t >= flyEnd then
				panelActive = false
				tilt.Visible = false
				halftone.Visible = false
			end
		end

		-- Chromatic aberration ----------------------------------------------------------------
		if caFrames > 0 then
			caFrames -= 1
			local o = TUNING.aberration.offset * px * caStrength
			local tr = 1 - (1 - TUNING.aberration.transparency) * math.clamp(caStrength, 0, 1.5)
			caRed.Position = UDim2.fromOffset(-o, o * 0.3)
			caCyan.Position = UDim2.fromOffset(o, -o * 0.3)
			caRed.BackgroundTransparency = tr
			caCyan.BackgroundTransparency = tr
			caRed.Visible = true
			caCyan.Visible = true
		elseif caRed.Visible then
			caRed.Visible = false
			caCyan.Visible = false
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

Panel.INK = INK
Panel.PAPER = PAPER

return Panel
