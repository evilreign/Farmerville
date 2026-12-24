--!strict
-- The "shot on old film stock" layer of the chase cinematic, drawn in the
-- ChaseCinematic ScreenGui under the vignette and the letterbox:
--   * film grain (specks re-thrown at 24 fps) and a faint exposure flicker
--   * the odd vertical film scratch and dust hair
--   * blowing-dust streaks that sweep across the frame (the standoff wind)
--   * heat shimmer: faint wavering bands of light low in the frame
--   * anamorphic lens flares: a long horizontal streak, a hot core and a few
--     ghosts along the line through the centre of the screen (sun glints on
--     big moments), plus a soft flare that sits on the sun while it is in shot
-- Everything is plain Frames + UIGradients (no image assets) and kept subtle.

local Util = require(script.Parent.Util)

local Film = {}

local TUNING = {
	fps = 24, -- grain / flicker / scratch cadence (film frame rate)
	grain = { count = 90, light = Color3.fromRGB(255, 236, 200), dark = Color3.fromRGB(30, 16, 6), maxOpacity = 0.32 },
	flicker = { color = Color3.fromRGB(40, 20, 6), max = 0.045 },
	scratches = { count = 3, chance = 0.22, opacity = 0.3 },
	wind = {
		count = 34,
		color = Color3.fromRGB(226, 186, 128),
		maxOpacity = 0.38,
		speed = { 0.55, 1.2 }, -- screen widths per second
		length = { 0.12, 0.34 }, -- fraction of the screen width
		thickness = { 1, 3.5 }, -- px at 1080p
	},
	haze = { bands = 7, color = Color3.fromRGB(255, 226, 170), opacity = 0.1 },
	flare = {
		streakColor = Color3.fromRGB(255, 196, 120),
		coreColor = Color3.fromRGB(255, 244, 214),
		ghostColors = { Color3.fromRGB(255, 150, 60), Color3.fromRGB(130, 200, 190), Color3.fromRGB(255, 210, 120) },
		ghosts = { { 0.45, 0.08 }, { 0.85, 0.05 }, { 1.35, 0.11 }, { 1.7, 0.035 } }, -- { t along the line, size (fraction of height) }
	},
}

export type Film = {
	setGrain: (amount: number) -> (),
	setWind: (amount: number, direction: number) -> (),
	setHaze: (amount: number) -> (),
	-- One-shot flare at a viewport point (nil = upper third, off-centre).
	flare: (at: Vector2?, strength: number, duration: number) -> (),
	-- Soft flare that follows a viewport point (the sun); nil hides it.
	setSun: (at: Vector2?, strength: number) -> (),
	update: (dt: number) -> (),
	destroy: () -> (),
}

type Speck = { f: Frame }
type Streak = { f: Frame, x: number, y: number, v: number, len: number, th: number, a: number }
type Band = { f: Frame, y: number, phase: number, speed: number }
type FlareSet = {
	root: Frame,
	streak: Frame,
	streak2: Frame,
	core: Frame,
	halo: Frame,
	ghosts: { Frame },
}

local function frame(parent: Instance, name: string, z: number): Frame
	local f = Instance.new("Frame")
	f.Name = name
	f.BorderSizePixel = 0
	f.BackgroundTransparency = 1
	f.ZIndex = z
	f.Parent = parent
	return f
end

local function round(f: Frame)
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(1, 0)
	c.Parent = f
end

local function fade(f: Frame, rotation: number, seq: NumberSequence)
	local g = Instance.new("UIGradient")
	g.Rotation = rotation
	g.Transparency = seq
	g.Parent = f
end

function Film.new(gui: ScreenGui, camera: Camera, rng: Random): Film
	local layer = frame(gui, "Film", 2)
	layer.Size = UDim2.fromScale(1, 1)

	-- Grain + flicker ----------------------------------------------------------
	local flick = frame(layer, "Flicker", 8)
	flick.Size = UDim2.fromScale(1, 1)
	flick.BackgroundColor3 = TUNING.flicker.color
	local specks: { Speck } = {}
	for i = 1, TUNING.grain.count do
		local f = frame(layer, "Grain", 7)
		f.AnchorPoint = Vector2.new(0.5, 0.5)
		f.BackgroundColor3 = if i % 3 == 0 then TUNING.grain.light else TUNING.grain.dark
		f.Visible = false
		if i % 4 == 0 then
			round(f)
		end
		specks[i] = { f = f }
	end
	local scratches: { Frame } = {}
	for i = 1, TUNING.scratches.count do
		local f = frame(layer, "Scratch", 7)
		f.AnchorPoint = Vector2.new(0.5, 0)
		f.BackgroundColor3 = if i == 1 then TUNING.grain.dark else TUNING.grain.light
		fade(f, 90, Util.numSeq({ { 0, 1 }, { 0.15, 0 }, { 0.8, 0.2 }, { 1, 1 } }))
		f.Visible = false
		scratches[i] = f
	end

	-- Wind / blowing dust ---------------------------------------------------------
	local W = TUNING.wind
	local streakFade = Util.numSeq({ { 0, 1 }, { 0.35, 0.2 }, { 0.7, 0.35 }, { 1, 1 } })
	local streaks: { Streak } = {}
	for i = 1, W.count do
		local f = frame(layer, "Dust", 3)
		f.AnchorPoint = Vector2.new(0.5, 0.5)
		f.BackgroundColor3 = W.color
		f.Visible = false
		fade(f, 0, streakFade)
		streaks[i] = {
			f = f,
			x = rng:NextNumber(-0.2, 1.2),
			y = rng:NextNumber(0.15, 0.95),
			v = rng:NextNumber(W.speed[1], W.speed[2]),
			len = rng:NextNumber(W.length[1], W.length[2]),
			th = rng:NextNumber(W.thickness[1], W.thickness[2]),
			a = rng:NextNumber(0.35, 1),
		}
	end

	-- Heat shimmer -----------------------------------------------------------------
	local bands: { Band } = {}
	local bandFade = Util.numSeq({ { 0, 1 }, { 0.5, 0 }, { 1, 1 } })
	for i = 1, TUNING.haze.bands do
		local f = frame(layer, "Haze", 2)
		f.AnchorPoint = Vector2.new(0.5, 0.5)
		f.BackgroundColor3 = TUNING.haze.color
		f.Visible = false
		fade(f, 90, bandFade)
		bands[i] = { f = f, y = 0.6 + i * 0.045, phase = rng:NextNumber(0, math.pi * 2), speed = rng:NextNumber(1.6, 3.2) }
	end

	-- Flares ------------------------------------------------------------------------
	local F = TUNING.flare
	local function makeFlare(name: string): FlareSet
		local root = frame(layer, name, 5)
		root.Size = UDim2.fromScale(1, 1)
		root.Visible = false
		local streak = frame(root, "Streak", 5)
		streak.AnchorPoint = Vector2.new(0.5, 0.5)
		streak.BackgroundColor3 = F.streakColor
		fade(streak, 0, Util.numSeq({ { 0, 1 }, { 0.3, 0.75 }, { 0.5, 0 }, { 0.7, 0.75 }, { 1, 1 } }))
		local streak2 = frame(root, "Streak2", 5)
		streak2.AnchorPoint = Vector2.new(0.5, 0.5)
		streak2.BackgroundColor3 = F.coreColor
		fade(streak2, 0, Util.numSeq({ { 0, 1 }, { 0.42, 0.6 }, { 0.5, 0 }, { 0.58, 0.6 }, { 1, 1 } }))
		local halo = frame(root, "Halo", 5)
		halo.AnchorPoint = Vector2.new(0.5, 0.5)
		halo.BackgroundColor3 = F.streakColor
		round(halo)
		local core = frame(root, "Core", 6)
		core.AnchorPoint = Vector2.new(0.5, 0.5)
		core.BackgroundColor3 = F.coreColor
		round(core)
		local ghosts: { Frame } = {}
		for i = 1, #F.ghosts do
			local g = frame(root, "Ghost", 5)
			g.AnchorPoint = Vector2.new(0.5, 0.5)
			g.BackgroundColor3 = F.ghostColors[(i - 1) % #F.ghostColors + 1]
			round(g)
			local s = Instance.new("UIStroke")
			s.Color = g.BackgroundColor3
			s.Thickness = 1.5
			s.Transparency = 0.5
			s.Parent = g
			ghosts[i] = g
		end
		return { root = root, streak = streak, streak2 = streak2, core = core, halo = halo, ghosts = ghosts }
	end
	local burstFlare = makeFlare("Flare")
	local sunFlare = makeFlare("SunFlare")

	local function placeFlare(set: FlareSet, at: Vector2, k: number, w: number, h: number)
		if k <= 0.003 then
			set.root.Visible = false
			return
		end
		set.root.Visible = true
		local px = h / 1080
		set.streak.Position = UDim2.fromOffset(at.X, at.Y)
		set.streak.Size = UDim2.fromOffset(w * (0.7 + 0.9 * k), math.max(2, 7 * px * (0.5 + k)))
		set.streak.BackgroundTransparency = 1 - math.clamp(0.75 * k, 0, 0.9)
		set.streak2.Position = set.streak.Position
		set.streak2.Size = UDim2.fromOffset(w * (0.35 + 0.4 * k), math.max(1, 2.5 * px * (0.5 + k)))
		set.streak2.BackgroundTransparency = 1 - math.clamp(0.9 * k, 0, 0.95)
		local coreS = h * (0.035 + 0.05 * k)
		set.core.Position = set.streak.Position
		set.core.Size = UDim2.fromOffset(coreS, coreS)
		set.core.BackgroundTransparency = 1 - math.clamp(0.7 * k, 0, 0.85)
		local haloS = h * (0.12 + 0.2 * k)
		set.halo.Position = set.streak.Position
		set.halo.Size = UDim2.fromOffset(haloS, haloS)
		set.halo.BackgroundTransparency = 1 - math.clamp(0.16 * k, 0, 0.3)
		-- Ghosts along the line from the source through the screen centre.
		local cx, cy = w * 0.5, h * 0.5
		for i, g in set.ghosts do
			local spec = F.ghosts[i]
			local t = spec[1]
			local x = at.X + (cx - at.X) * t
			local y = at.Y + (cy - at.Y) * t
			local s = h * spec[2]
			g.Position = UDim2.fromOffset(x, y)
			g.Size = UDim2.fromOffset(s, s)
			g.BackgroundTransparency = 1 - math.clamp(0.12 * k, 0, 0.25)
			local st = g:FindFirstChildOfClass("UIStroke")
			if st then
				st.Transparency = 1 - math.clamp(0.35 * k, 0, 0.5)
			end
		end
	end

	-- State ----------------------------------------------------------------------------
	local alive = true
	local grain, grainTarget = 0, 0
	local wind, windTarget, windDir = 0, 0, 1
	local haze, hazeTarget = 0, 0
	local flareAt: Vector2? = nil
	local flareK, flareT, flareLen = 0, 1, 0.5
	local sunAt: Vector2? = nil
	local sunK, sunTarget = 0, 0
	local frameClock = 0
	local hazeClock = 0

	local self = {} :: Film

	function self.setGrain(amount: number)
		grainTarget = Util.clamp01(amount)
	end
	function self.setWind(amount: number, direction: number)
		windTarget = math.clamp(amount, 0, 1.5)
		windDir = if direction < 0 then -1 else 1
	end
	function self.setHaze(amount: number)
		hazeTarget = Util.clamp01(amount)
	end
	function self.flare(at: Vector2?, strength: number, duration: number)
		flareAt = at
		flareK = math.max(flareK * (1 - flareT), strength)
		flareT = 0
		flareLen = math.max(duration, 0.1)
	end
	function self.setSun(at: Vector2?, strength: number)
		if at then
			sunAt = at
		end
		sunTarget = if at then Util.clamp01(strength) else 0
	end

	local function throwGrain(w: number, h: number)
		local px = h / 1080
		local active = math.floor(#specks * grain + 0.5)
		for i, s in specks do
			local f = s.f
			if i > active then
				f.Visible = false
				continue
			end
			local big = rng:NextNumber() < 0.05
			local sz = (if big then rng:NextNumber(3, 6) else rng:NextNumber(1, 2.5)) * math.max(px, 0.6)
			f.Size = UDim2.fromOffset(sz, if big and i % 5 == 0 then sz * rng:NextNumber(3, 7) else sz)
			f.Rotation = rng:NextNumber(0, 180)
			f.Position = UDim2.fromOffset(rng:NextNumber(0, w), rng:NextNumber(0, h))
			f.BackgroundTransparency = 1 - TUNING.grain.maxOpacity * rng:NextNumber(0.3, 1)
			f.Visible = true
		end
		flick.BackgroundTransparency = 1 - TUNING.flicker.max * grain * rng:NextNumber(0, 1)
		flick.Visible = grain > 0.01
		for _, sc in scratches do
			if grain > 0.05 and rng:NextNumber() < TUNING.scratches.chance * grain then
				sc.Visible = true
				sc.Position = UDim2.fromOffset(rng:NextNumber(0.05, 0.95) * w, rng:NextNumber(-0.2, 0.3) * h)
				sc.Size = UDim2.fromOffset(math.max(1, rng:NextNumber(0.8, 1.8) * px), h * rng:NextNumber(0.3, 1.1))
				sc.BackgroundTransparency = 1 - TUNING.scratches.opacity * grain * rng:NextNumber(0.4, 1)
			else
				sc.Visible = false
			end
		end
	end

	function self.update(dt: number)
		if not alive then
			return
		end
		local view = camera.ViewportSize
		local w, h = math.max(view.X, 1), math.max(view.Y, 1)
		local px = h / 1080

		grain = Util.damp(grain, grainTarget, 3, dt)
		wind = Util.damp(wind, windTarget, 2.5, dt)
		haze = Util.damp(haze, hazeTarget, 2, dt)

		-- Film cadence: re-throw the grain 24 times a second.
		frameClock += dt
		if frameClock >= 1 / TUNING.fps then
			frameClock = 0
			if grain > 0.01 then
				throwGrain(w, h)
			else
				for _, s in specks do
					s.f.Visible = false
				end
				for _, sc in scratches do
					sc.Visible = false
				end
				flick.Visible = false
			end
		end

		-- Blowing dust streaks.
		local activeWind = math.floor(#streaks * math.clamp(wind, 0, 1) + 0.5)
		for i, s in streaks do
			local f = s.f
			if i > activeWind or wind < 0.02 then
				f.Visible = false
				continue
			end
			s.x += windDir * s.v * dt * (0.6 + 0.6 * wind)
			if s.x > 1.25 or s.x < -0.25 then
				s.x = if windDir > 0 then rng:NextNumber(-0.3, -0.2) else rng:NextNumber(1.2, 1.3)
				s.y = rng:NextNumber(0.15, 0.95)
				s.len = rng:NextNumber(W.length[1], W.length[2])
				s.a = rng:NextNumber(0.35, 1)
			end
			local wob = math.sin(hazeClock * 2 + i) * 0.006
			f.Position = UDim2.fromOffset(s.x * w, (s.y + wob) * h)
			f.Size = UDim2.fromOffset(s.len * w, math.max(1, s.th * px))
			f.Rotation = windDir * -2
			f.BackgroundTransparency = 1 - math.clamp(W.maxOpacity * s.a * math.min(wind, 1), 0, 0.8)
			f.Visible = true
		end

		-- Heat shimmer bands wobble low in the frame.
		hazeClock += dt
		for i, b in bands do
			local f = b.f
			if haze < 0.02 then
				f.Visible = false
				continue
			end
			local wob = math.sin(hazeClock * b.speed + b.phase)
			f.Position = UDim2.fromOffset(w * (0.5 + 0.02 * wob), h * (b.y + 0.006 * math.sin(hazeClock * b.speed * 1.7 + i)))
			f.Size = UDim2.fromOffset(w * (1.1 + 0.05 * wob), math.max(2, h * (0.012 + 0.008 * (0.5 + 0.5 * wob))))
			f.BackgroundTransparency = 1 - TUNING.haze.opacity * haze * (0.6 + 0.4 * wob)
			f.Visible = true
		end

		-- One-shot flare: quick rise, slow fall.
		if flareT < 1 then
			flareT = math.min(1, flareT + dt / flareLen)
			local env = if flareT < 0.12 then Util.easeOutCubic(flareT / 0.12) else 1 - Util.smoothstep((flareT - 0.12) / 0.88)
			local at = flareAt or Vector2.new(w * 0.68, h * 0.3)
			placeFlare(burstFlare, at, flareK * env, w, h)
		else
			placeFlare(burstFlare, Vector2.zero, 0, w, h)
		end

		-- Sun flare.
		sunK = Util.damp(sunK, sunTarget, 4, dt)
		local sp = sunAt
		if sp then
			placeFlare(sunFlare, sp, sunK * (0.9 + 0.1 * math.sin(hazeClock * 9)), w, h)
		else
			placeFlare(sunFlare, Vector2.zero, 0, w, h)
		end
	end

	function self.destroy()
		alive = false
		layer:Destroy()
	end

	return self
end

return Film
