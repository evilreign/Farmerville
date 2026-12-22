--!strict
-- Comic-book layer in the world for the chase cinematic:
--   ink outlines   one Highlight on the character and one on the animal for the
--                  whole cinematic (near-black outline, no fill). The fill is
--                  used for 1-2 frame white pulses on impacts, the anime
--                  impact-frame silhouettes and the "Spider-Verse" focus tint.
--   onomatopoeia   pooled BillboardGuis (AlwaysOnTop) with chunky outlined
--                  words, an optional starburst behind, pop / fly / fade.
--   afterimages    pooled neon copies of the character's parts left behind on
--                  dashes and during the dive.
-- Everything is parented to the Effects folder (workspace.ChaseFX, which the
-- camera raycasts ignore) and removed in destroy().

local Types = require(script.Parent.Parent.Types)
local Util = require(script.Parent.Util)

local Comic = {}

local INK = Color3.fromRGB(14, 10, 18)

local TUNING = {
	outline = {
		color = Color3.fromRGB(18, 12, 22),
		transparency = 0, -- 0 = solid ink
	},
	pulseColor = Color3.fromRGB(255, 255, 255),
	pulseFill = 0.1, -- fill transparency of the white impact pulse
	focus = {
		playerTint = Color3.fromRGB(255, 196, 92), -- warm rim of colour on the hero
		animalTint = Color3.fromRGB(255, 240, 214),
		fill = 0.72, -- fill transparency at full focus (lower = stronger tint)
		attack = 0.08, -- seconds in
		release = 0.3, -- seconds out
	},
	words = {
		pool = 8,
		font = Enum.Font.Bangers,
		basePx = { 420, 170 }, -- billboard size at 1080p for size 1
		stroke = 6, -- px at 1080p
		shadow = 7, -- drop shadow offset px at 1080p
		life = 0.95, -- seconds (real time)
		popTime = 0.13,
		flyStuds = 2.4, -- upward drift over the life (camera-relative studs)
	},
	ghosts = {
		sets = 5, -- max afterimages alive at once
		maxParts = 40, -- per afterimage
		life = 0.38, -- seconds (scaled by the chase time scale)
		startTransparency = 0.35,
		minInterval = 0.04, -- throttle (real seconds)
		colors = { Color3.fromRGB(255, 206, 84), Color3.fromRGB(96, 232, 255) },
		material = Enum.Material.Neon,
	},
}

-- Word styles: fill gradient (top, bottom), burst colour (nil = no burst),
-- size multiplier, tilt range, motion ("up", "fall", "shake").
export type WordStyle = {
	top: Color3,
	bottom: Color3,
	burst: Color3?,
	size: number,
	tilt: number,
	motion: string,
	stroke: Color3?,
}

local STYLES: { [string]: WordStyle } = {
	whoosh = { top = Color3.fromRGB(255, 255, 255), bottom = Color3.fromRGB(150, 226, 255), size = 1.0, tilt = 10, motion = "up" },
	zoom = { top = Color3.fromRGB(255, 250, 170), bottom = Color3.fromRGB(255, 150, 40), size = 1.0, tilt = 14, motion = "up" },
	impact = { top = Color3.fromRGB(255, 244, 120), bottom = Color3.fromRGB(255, 96, 40), burst = Color3.fromRGB(255, 255, 255), size = 1.15, tilt = 12, motion = "shake" },
	grab = { top = Color3.fromRGB(255, 255, 255), bottom = Color3.fromRGB(255, 210, 70), burst = Color3.fromRGB(255, 70, 70), size = 1.3, tilt = 8, motion = "shake" },
	press = { top = Color3.fromRGB(255, 255, 200), bottom = Color3.fromRGB(255, 170, 40), burst = Color3.fromRGB(255, 255, 255), size = 0.72, tilt = 22, motion = "shake" },
	animal = { top = Color3.fromRGB(255, 255, 255), bottom = Color3.fromRGB(255, 190, 200), size = 0.85, tilt = 12, motion = "up" },
	notice = { top = Color3.fromRGB(255, 250, 120), bottom = Color3.fromRGB(255, 120, 40), size = 0.6, tilt = 6, motion = "shake" },
	success = { top = Color3.fromRGB(255, 255, 200), bottom = Color3.fromRGB(255, 176, 40), burst = Color3.fromRGB(110, 220, 255), size = 1.45, tilt = 9, motion = "up" },
	cheer = { top = Color3.fromRGB(255, 255, 255), bottom = Color3.fromRGB(255, 140, 190), size = 0.9, tilt = 14, motion = "up" },
	miss = { top = Color3.fromRGB(230, 236, 255), bottom = Color3.fromRGB(150, 160, 190), size = 0.6, tilt = 16, motion = "fall" },
	sad = { top = Color3.fromRGB(200, 210, 230), bottom = Color3.fromRGB(120, 130, 160), size = 0.8, tilt = 8, motion = "fall", stroke = Color3.fromRGB(40, 44, 60) },
}

export type Comic = {
	pulse: (frames: number) -> (),
	focus: (duration: number, strength: number) -> (),
	silhouette: (mode: string?) -> (), -- "dark" subjects (on a white world), "light", or nil to clear
	word: (text: string, styleName: string, at: () -> Vector3, follow: boolean, sizeMul: number?) -> (),
	ghosts: (count: number, interval: number) -> (),
	setTrail: (on: boolean, interval: number?) -> (),
	update: (dt: number) -> (),
	destroy: () -> (),
}

type WordSlot = {
	part: Part,
	gui: BillboardGui,
	root: Frame,
	shadow: TextLabel,
	label: TextLabel,
	stroke: UIStroke,
	grad: UIGradient,
	burst: Frame,
	burstStrokes: { Frame },
	burstFills: { Frame },
	gen: number,
	busy: boolean,
	t: number,
}

type GhostPart = { src: BasePart, ghost: BasePart }
type GhostSet = { parts: { GhostPart }, gen: number, busy: boolean, used: number }

local function newPart(parent: Instance, name: string): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Transparency = 1
	p.Size = Vector3.new(0.2, 0.2, 0.2)
	p.Parent = parent
	return p
end

local function newHighlight(parent: Instance, adornee: Instance): Highlight
	local h = Instance.new("Highlight")
	h.Name = "ChaseInk"
	h.Adornee = adornee
	h.DepthMode = Enum.HighlightDepthMode.Occluded
	h.OutlineColor = TUNING.outline.color
	h.OutlineTransparency = TUNING.outline.transparency
	h.FillColor = Color3.new(1, 1, 1)
	h.FillTransparency = 1
	h.Parent = parent
	return h
end

function Comic.new(scene: Types.Scene, folder: Instance, tasks: Util.Tasks): Comic
	local camera = scene.camera
	local rng = scene.rng
	local alive = true

	-- Ink outlines -------------------------------------------------------------------
	local hlPlayer = newHighlight(folder, scene.character)
	local hlAnimal = newHighlight(folder, scene.animal)
	local pulseFrames = 0
	local silhouetteMode: string? = nil
	local focusT, focusLen, focusStrength = 0, 0, 0

	local function applyFills()
		local F = TUNING.focus
		local function set(h: Highlight, color: Color3, fill: number, outline: Color3)
			if h.FillColor ~= color then
				h.FillColor = color
			end
			if h.FillTransparency ~= fill then
				h.FillTransparency = fill
			end
			if h.OutlineColor ~= outline then
				h.OutlineColor = outline
			end
		end
		if silhouetteMode == "dark" then
			set(hlPlayer, INK, 0, Color3.new(1, 1, 1))
			set(hlAnimal, INK, 0, Color3.new(1, 1, 1))
		elseif silhouetteMode == "light" then
			set(hlPlayer, Color3.new(1, 1, 1), 0, INK)
			set(hlAnimal, Color3.new(1, 1, 1), 0, INK)
		elseif pulseFrames > 0 then
			set(hlPlayer, TUNING.pulseColor, TUNING.pulseFill, TUNING.outline.color)
			set(hlAnimal, TUNING.pulseColor, TUNING.pulseFill, TUNING.outline.color)
		else
			-- Focus envelope (real time): quick in, hold, ease out.
			local k = 0
			if focusT < focusLen then
				local inK = Util.clamp01(focusT / F.attack)
				local outK = Util.clamp01((focusLen - focusT) / F.release)
				k = Util.smoothstep(math.min(inK, outK)) * focusStrength
			end
			local fill = Util.lerp(1, F.fill, k)
			set(hlPlayer, F.playerTint, fill, TUNING.outline.color)
			set(hlAnimal, F.animalTint, fill, TUNING.outline.color)
		end
	end

	-- Words ------------------------------------------------------------------------------
	local W = TUNING.words
	local slots: { WordSlot } = {}
	local function square(parent: Instance, z: number, rot: number, color: Color3, withStroke: boolean): Frame
		local f = Instance.new("Frame")
		f.BorderSizePixel = 0
		f.AnchorPoint = Vector2.new(0.5, 0.5)
		f.Position = UDim2.fromScale(0.5, 0.5)
		f.Size = UDim2.fromScale(0.62, 0.62)
		f.BackgroundColor3 = color
		f.Rotation = rot
		f.ZIndex = z
		local ar = Instance.new("UIAspectRatioConstraint")
		ar.AspectRatio = 1
		ar.Parent = f
		if withStroke then
			local s = Instance.new("UIStroke")
			s.Color = INK
			s.Thickness = 5
			s.LineJoinMode = Enum.LineJoinMode.Miter
			s.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
			s.Parent = f
		end
		f.Parent = parent
		return f
	end
	for i = 1, W.pool do
		local part = newPart(folder, "Word")
		local gui = Instance.new("BillboardGui")
		gui.Name = "ComicWord"
		gui.Adornee = part
		gui.AlwaysOnTop = true
		gui.LightInfluence = 0
		gui.MaxDistance = 1e4
		gui.ResetOnSpawn = false
		gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
		gui.Enabled = false
		gui.Size = UDim2.fromOffset(W.basePx[1], W.basePx[2])
		gui.Parent = part
		local root = Instance.new("Frame")
		root.Name = "Root"
		root.BackgroundTransparency = 1
		root.AnchorPoint = Vector2.new(0.5, 0.5)
		root.Position = UDim2.fromScale(0.5, 0.5)
		root.Size = UDim2.fromScale(1, 1)
		root.Parent = gui
		-- Starburst: three stroked squares, then three fill-only squares on top
		-- to hide the inner stroke lines, leaving a clean 12-point star outline.
		local burst = Instance.new("Frame")
		burst.Name = "Burst"
		burst.BackgroundTransparency = 1
		burst.AnchorPoint = Vector2.new(0.5, 0.5)
		burst.Position = UDim2.fromScale(0.5, 0.5)
		burst.Size = UDim2.fromScale(1, 1.6)
		burst.ZIndex = 1
		burst.Parent = root
		local burstStrokes, burstFills = {}, {}
		for k, rot in { 0, 30, 60 } do
			burstStrokes[k] = square(burst, 1, rot, Color3.new(1, 1, 1), true)
		end
		for k, rot in { 0, 30, 60 } do
			burstFills[k] = square(burst, 2, rot, Color3.new(1, 1, 1), false)
		end
		local function label(name: string, z: number): TextLabel
			local l = Instance.new("TextLabel")
			l.Name = name
			l.BackgroundTransparency = 1
			l.AnchorPoint = Vector2.new(0.5, 0.5)
			l.Position = UDim2.fromScale(0.5, 0.5)
			l.Size = UDim2.fromScale(1, 1)
			l.Font = W.font
			l.TextScaled = true
			l.Text = ""
			l.ZIndex = z
			l.Parent = root
			return l
		end
		local shadow = label("Shadow", 3)
		shadow.TextColor3 = INK
		local main = label("Text", 4)
		main.TextColor3 = Color3.new(1, 1, 1)
		local st = Instance.new("UIStroke")
		st.Color = INK
		st.Thickness = W.stroke
		st.LineJoinMode = Enum.LineJoinMode.Round
		st.Parent = main
		local shadowStroke = Instance.new("UIStroke")
		shadowStroke.Color = INK
		shadowStroke.Thickness = W.stroke
		shadowStroke.Parent = shadow
		local grad = Instance.new("UIGradient")
		grad.Rotation = 90
		grad.Parent = main
		slots[i] = {
			part = part,
			gui = gui,
			root = root,
			shadow = shadow,
			label = main,
			stroke = st,
			grad = grad,
			burst = burst,
			burstStrokes = burstStrokes,
			burstFills = burstFills,
			gen = 0,
			busy = false,
			t = 0,
		}
	end
	local nextSlot = 1

	-- Afterimages ------------------------------------------------------------------------------
	local G = TUNING.ghosts
	local ghostSets: { GhostSet } = {}
	local ghostsBuilt = false
	local ghostColor = 0
	local pendingGhosts, ghostInterval, ghostTimer = 0, 0.05, 0
	local trailOn, trailInterval = false, 0.07
	local sinceGhost = math.huge

	local function buildGhosts()
		ghostsBuilt = true
		local sources: { BasePart } = {}
		for _, d in scene.character:GetDescendants() do
			if #sources >= G.maxParts then
				break
			end
			if d:IsA("BasePart") and d.Name ~= "HumanoidRootPart" and d.Transparency < 0.95 then
				table.insert(sources, d)
			end
		end
		for s = 1, G.sets do
			local set: GhostSet = { parts = {}, gen = 0, busy = false, used = 0 }
			for _, src in sources do
				local ok, ghost = pcall(function(): BasePart?
					local c: Instance? = nil
					if src.Archivable then
						c = src:Clone()
					end
					local g: BasePart
					if c and c:IsA("BasePart") then
						g = c
						for _, child in g:GetChildren() do
							-- Keep the shape (SpecialMesh) of old-style accessories; drop the rest.
							if child:IsA("SpecialMesh") then
								child.TextureId = ""
							else
								child:Destroy()
							end
						end
					else
						if c then
							c:Destroy()
						end
						local p = Instance.new("Part")
						p.Size = src.Size
						g = p
					end
					g.Name = "Ghost"
					g.Anchored = true
					g.CanCollide = false
					g.CanQuery = false
					g.CanTouch = false
					g.CastShadow = false
					g.Massless = true
					g.Material = G.material
					g.Transparency = 1
					if g:IsA("MeshPart") then
						pcall(function()
							(g :: MeshPart).TextureID = ""
						end)
					end
					return g
				end)
				if ok and ghost then
					table.insert(set.parts, { src = src, ghost = ghost })
				end
			end
			ghostSets[s] = set
		end
	end

	local function spawnGhost()
		if not alive then
			return
		end
		if not ghostsBuilt then
			buildGhosts()
		end
		-- Free set, else the oldest one.
		local pick: GhostSet? = nil
		local oldest: GhostSet? = nil
		for _, set in ghostSets do
			if not set.busy then
				pick = set
				break
			end
			if oldest == nil or set.used < oldest.used then
				oldest = set
			end
		end
		local set = pick or oldest
		if not set or #set.parts == 0 then
			return
		end
		ghostColor += 1
		local color = G.colors[(ghostColor - 1) % #G.colors + 1]
		set.gen += 1
		set.busy = true
		set.used = os.clock()
		local gen = set.gen
		local placed: { BasePart } = {}
		for _, gp in set.parts do
			local src = gp.src
			if src.Parent then
				gp.ghost.CFrame = src.CFrame
				gp.ghost.Color = color
				gp.ghost.Transparency = G.startTransparency
				gp.ghost.Parent = folder
				table.insert(placed, gp.ghost)
			end
		end
		sinceGhost = 0
		Util.addTask(tasks, G.life, true, function(a: number)
			if set.gen ~= gen then
				return
			end
			local tr = Util.lerp(G.startTransparency, 1, Util.easeOutCubic(a))
			for _, g in placed do
				g.Transparency = tr
			end
		end, function()
			if set.gen ~= gen then
				return
			end
			set.busy = false
			for _, g in placed do
				g.Transparency = 1
				g.Parent = nil
			end
		end)
	end

	-- API ------------------------------------------------------------------------------------
	local self = {} :: Comic

	function self.pulse(frames: number)
		pulseFrames = math.max(pulseFrames, math.floor(frames))
		applyFills()
	end

	function self.focus(duration: number, strength: number)
		focusT = 0
		focusLen = math.max(duration, 0.1)
		focusStrength = math.clamp(strength, 0, 1)
	end

	function self.silhouette(mode: string?)
		silhouetteMode = mode
		applyFills()
	end

	function self.word(text: string, styleName: string, at: () -> Vector3, follow: boolean, sizeMul: number?)
		if not alive then
			return
		end
		local style = STYLES[styleName] or STYLES.impact
		local slot = slots[nextSlot]
		nextSlot = nextSlot % #slots + 1
		slot.gen += 1
		local gen = slot.gen
		local okPos, pos = pcall(at)
		local start: Vector3 = if okPos then pos else scene.playerCF.Position
		slot.part.CFrame = CFrame.new(start)
		local view = camera.ViewportSize
		local px = math.max(view.Y, 1) / 1080
		local size = style.size * (sizeMul or 1)
		local w, h = W.basePx[1] * size * px, W.basePx[2] * size * px
		local tilt = rng:NextNumber(-style.tilt, style.tilt)
		slot.label.Text = text
		slot.shadow.Text = text
		slot.label.Rotation = tilt
		slot.shadow.Rotation = tilt
		slot.stroke.Thickness = math.max(2, W.stroke * px * math.sqrt(size))
		slot.stroke.Color = style.stroke or INK
		slot.grad.Color = ColorSequence.new(style.top, style.bottom)
		local so = W.shadow * px * math.sqrt(size)
		slot.shadow.Position = UDim2.new(0.5, so, 0.5, so)
		local burstColor = style.burst
		slot.burst.Visible = burstColor ~= nil
		if burstColor then
			slot.burst.Rotation = rng:NextNumber(0, 30)
			for _, f in slot.burstStrokes do
				f.BackgroundColor3 = burstColor
			end
			for _, f in slot.burstFills do
				f.BackgroundColor3 = burstColor
			end
		end
		slot.gui.StudsOffset = Vector3.zero
		slot.gui.Enabled = true
		slot.busy = true
		local motion = style.motion
		local spin = rng:NextNumber(-1, 1)
		Util.addTask(tasks, W.life, false, function(a: number)
			if slot.gen ~= gen then
				return
			end
			if follow then
				local ok, p = pcall(at)
				if ok then
					slot.part.CFrame = CFrame.new(p)
				end
			end
			local t = a * W.life
			-- Pop: overshoot then settle; grow a little while leaving.
			local pop = Util.clamp01(t / W.popTime)
			local s: number
			if pop < 1 then
				local c1, c3 = 2.4, 3.4
				local x = pop - 1
				s = 1 + c3 * x * x * x + c1 * x * x -- easeOutBack
			else
				s = 1
			end
			local leave = Util.clamp01((a - 0.62) / 0.38)
			s *= 1 + 0.18 * leave
			slot.gui.Size = UDim2.fromOffset(math.max(1, w * s), math.max(1, h * s))
			local fade = Util.smoothstep(leave)
			slot.label.TextTransparency = fade
			slot.shadow.TextTransparency = fade
			slot.stroke.Transparency = fade
			local jitter = 0
			if motion == "shake" and t < 0.35 then
				jitter = (1 - t / 0.35) * 4 * px
			end
			slot.root.Position = UDim2.new(0.5, rng:NextNumber(-jitter, jitter), 0.5, rng:NextNumber(-jitter, jitter))
			if motion == "fall" then
				slot.gui.StudsOffset = Vector3.new(0, -W.flyStuds * 0.6 * Util.smoothstep(a), 0)
				slot.label.Rotation = tilt + 18 * spin * Util.smoothstep(a)
				slot.shadow.Rotation = slot.label.Rotation
			else
				slot.gui.StudsOffset = Vector3.new(0, W.flyStuds * Util.easeOutCubic(a), 0)
			end
			if burstColor then
				slot.burst.Rotation += 0.6 * spin
				local bs = Util.easeOutExpo(Util.clamp01(t / 0.09))
				slot.burst.Size = UDim2.fromScale(bs * (1 + 0.15 * leave), 1.6 * bs * (1 + 0.15 * leave))
				local bt = Util.smoothstep(Util.clamp01((a - 0.45) / 0.4))
				for _, f in slot.burstFills do
					f.BackgroundTransparency = bt
				end
				for _, f in slot.burstStrokes do
					f.BackgroundTransparency = bt
				end
			end
		end, function()
			if slot.gen ~= gen then
				return
			end
			slot.busy = false
			slot.gui.Enabled = false
		end)
	end

	function self.ghosts(count: number, interval: number)
		pendingGhosts = math.min(pendingGhosts + math.max(0, math.floor(count)), G.sets)
		ghostInterval = math.max(interval, G.minInterval)
		if sinceGhost >= G.minInterval then
			pendingGhosts -= 1
			ghostTimer = ghostInterval
			spawnGhost()
		end
	end

	function self.setTrail(on: boolean, interval: number?)
		trailOn = on
		trailInterval = math.max(interval or trailInterval, G.minInterval)
	end

	function self.update(dt: number)
		if not alive then
			return
		end
		if pulseFrames > 0 then
			pulseFrames -= 1
		end
		focusT += dt
		applyFills()

		sinceGhost += dt
		if pendingGhosts > 0 then
			ghostTimer -= dt
			if ghostTimer <= 0 and sinceGhost >= G.minInterval then
				pendingGhosts -= 1
				ghostTimer = ghostInterval
				spawnGhost()
			end
		elseif trailOn and sinceGhost >= trailInterval then
			spawnGhost()
		end
	end

	function self.destroy()
		if not alive then
			return
		end
		alive = false
		for _, set in ghostSets do
			for _, gp in set.parts do
				pcall(function()
					gp.ghost:Destroy()
				end)
			end
		end
		table.clear(ghostSets)
		for _, slot in slots do
			pcall(function()
				slot.part:Destroy()
			end)
		end
		table.clear(slots)
		pcall(function()
			hlPlayer:Destroy()
		end)
		pcall(function()
			hlAnimal:Destroy()
		end)
	end

	return self
end

Comic.STYLES = STYLES

return Comic
