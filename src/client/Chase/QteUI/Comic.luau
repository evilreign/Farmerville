--!strict
-- Comic-book / anime drawing kit for the chase QTE UI. Every shape is built
-- from plain Frames (no images): starbursts from overlapping rotated squares,
-- halftone dots from a shared pool, focus lines, hazard stripes from a
-- hard-edged UIGradient, ink text with an offset "print" shadow.
--
-- Rules that keep it cheap and correct:
--   * Outlines of compound shapes are a second, slightly larger copy in ink
--     behind the fill (a UIStroke per square would draw lines inside the burst).
--   * ClipsDescendants is ignored under rotated ancestors, so nothing here
--     relies on clipping inside a rotated frame.
--   * Halftone dots come from one module-level pool; Comic.release(container)
--     hands them back before the container is destroyed.

local Comic = {}

Comic.INK = Color3.fromRGB(16, 14, 22)
Comic.PAPER = Color3.fromRGB(255, 246, 222)
Comic.WHITE = Color3.fromRGB(255, 255, 255)
Comic.YELLOW = Color3.fromRGB(255, 222, 40)
Comic.ORANGE = Color3.fromRGB(255, 128, 24)
Comic.RED = Color3.fromRGB(232, 40, 44)
Comic.BLUE = Color3.fromRGB(40, 132, 255)
Comic.CYAN = Color3.fromRGB(90, 220, 255)
Comic.GREY = Color3.fromRGB(150, 156, 168)

-- Built-in Roblox font families (Enum.Font.Bangers / LuckiestGuy).
Comic.SHOUT = Font.fromEnum(Enum.Font.Bangers) -- tall condensed comic lettering
Comic.CHUNK = Font.fromEnum(Enum.Font.LuckiestGuy) -- fat cartoon caps (keys, numbers)

local MID = Vector2.new(0.5, 0.5)
local CENTER = UDim2.fromScale(0.5, 0.5)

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
Comic.new = new

local function frame(props: { [string]: any }, parent: Instance?): Frame
	if props.BackgroundTransparency == nil then
		props.BackgroundTransparency = 1
	end
	props.BorderSizePixel = 0
	return new("Frame", props, parent)
end
Comic.frame = frame

local function corner(inst: Instance, radius: number?)
	new("UICorner", { CornerRadius = if radius then UDim.new(0, radius) else UDim.new(1, 0) }, inst)
end
Comic.corner = corner

function Comic.stroke(inst: Instance, color: Color3?, thickness: number?, transparency: number?, contextual: boolean?): UIStroke
	return new("UIStroke", {
		Color = color or Comic.INK,
		Thickness = thickness or 4,
		Transparency = transparency or 0,
		LineJoinMode = Enum.LineJoinMode.Miter,
		ApplyStrokeMode = if contextual then Enum.ApplyStrokeMode.Contextual else Enum.ApplyStrokeMode.Border,
	}, inst)
end

-- Hard-edged colour bands (stripes) along a gradient: n bands alternating a/b.
function Comic.stripes(inst: Instance, n: number, a: Color3, b: Color3, rotation: number): UIGradient
	n = math.clamp(math.floor(n), 1, 9)
	local kps = { ColorSequenceKeypoint.new(0, a) }
	for i = 1, n - 1 do
		local t = i / n
		local prev = if i % 2 == 1 then a else b
		local nxt = if i % 2 == 1 then b else a
		table.insert(kps, ColorSequenceKeypoint.new(t - 0.001, prev))
		table.insert(kps, ColorSequenceKeypoint.new(t, nxt))
	end
	table.insert(kps, ColorSequenceKeypoint.new(1, if n % 2 == 1 then a else b))
	return new("UIGradient", { Color = ColorSequence.new(kps), Rotation = rotation }, inst)
end

---------------------------------------------------------------------------
-- Starburst: k squares at irregular angles and sizes, inked by a bigger copy
-- behind. Returns the holder (size x size, centred on its Position) and the
-- fill squares (to recolour).
---------------------------------------------------------------------------
export type StarOpts = { squares: number?, jag: number?, ink: number?, inkColor: Color3?, rng: Random?, seedAngle: number? }
export type Star = { holder: Frame, fills: { Frame }, inks: { Frame }, recolor: (color: Color3) -> () }

function Comic.star(
	parent: Instance,
	size: number,
	color: Color3,
	z: number,
	opts: StarOpts?
): Star
	local o: StarOpts = opts or {} :: StarOpts
	local k = o.squares or 5
	local jag = o.jag or 0.14
	local ink = o.ink or 7
	local rng = o.rng or Random.new()
	local seed = o.seedAngle or rng:NextNumber(0, 90)
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(size, size), ZIndex = z }, parent)
	local fills: { Frame } = {}
	local inks: { Frame } = {}
	local s0 = size / math.sqrt(2) -- square side whose corners touch the holder's circle
	for i = 1, k do
		local a = seed + (i - 1) * (90 / k) + rng:NextNumber(-4, 4)
		local s = s0 * (1 - jag + rng:NextNumber(0, 2 * jag))
		if ink > 0 then
			local back = frame({
				AnchorPoint = MID,
				Position = CENTER,
				Size = UDim2.fromOffset(s + ink * 2.6, s + ink * 2.6),
				Rotation = a,
				BackgroundColor3 = o.inkColor or Comic.INK,
				BackgroundTransparency = 0,
				ZIndex = z,
			}, holder)
			table.insert(inks, back)
		end
		local f = frame({
			AnchorPoint = MID,
			Position = CENTER,
			Size = UDim2.fromOffset(s, s),
			Rotation = a,
			BackgroundColor3 = color,
			BackgroundTransparency = 0,
			ZIndex = z + 1,
		}, holder)
		table.insert(fills, f)
	end
	local function recolor(c: Color3)
		for _, f in fills do
			f.BackgroundColor3 = c
		end
	end
	return { holder = holder, fills = fills, inks = inks, recolor = recolor }
end

---------------------------------------------------------------------------
-- Halftone dots (pooled). Dots on a grid inside `w x h`; each dot's size is
-- maxDot * field(u, v) with u, v in 0..1 (dots under minDot are skipped).
---------------------------------------------------------------------------
local pool: { Frame } = {}
local POOL_MAX = 320

local function acquireDot(): Frame
	local d = table.remove(pool)
	if d then
		return d
	end
	local f = frame({ AnchorPoint = MID, BackgroundTransparency = 0, Name = "Dot" })
	corner(f)
	return f
end

-- Return every pooled dot under `container` to the pool (call before Destroy).
function Comic.release(container: Instance)
	for _, d in container:GetDescendants() do
		if d:IsA("Frame") and d.Name == "Dot" then
			if #pool < POOL_MAX then
				d.Parent = nil
				table.insert(pool, d)
			end
		end
	end
end

function Comic.halftone(
	parent: Instance,
	w: number,
	h: number,
	pitch: number,
	maxDot: number,
	color: Color3,
	transparency: number,
	z: number,
	field: (u: number, v: number) -> number
): Frame
	local holder = frame({ Size = UDim2.fromOffset(w, h), ZIndex = z, Name = "Halftone" }, parent)
	local cols = math.max(1, math.floor(w / pitch))
	local rows = math.max(1, math.floor(h / (pitch * 0.866)))
	local count = 0
	for r = 0, rows - 1 do
		local shift = if r % 2 == 1 then pitch * 0.5 else 0
		for c = 0, cols - 1 do
			local x = c * pitch + pitch * 0.5 + shift
			local y = r * pitch * 0.866 + pitch * 0.5
			if x < w then
				local s = maxDot * math.clamp(field(x / w, y / h), 0, 1)
				if s >= 2.5 and count < 140 then
					count += 1
					local d = acquireDot()
					d.Position = UDim2.fromOffset(x, y)
					d.Size = UDim2.fromOffset(s, s)
					d.BackgroundColor3 = color
					d.BackgroundTransparency = transparency
					d.Rotation = 0
					d.ZIndex = z
					d.Visible = true
					d.Parent = holder
				end
			end
		end
	end
	return holder
end

---------------------------------------------------------------------------
-- Anime focus lines radiating from the holder's centre. update(intensity,
-- rng) re-rolls lengths / widths (call ~20x a second for the flicker).
---------------------------------------------------------------------------
export type Focus = { holder: Frame, lines: { Frame }, update: (intensity: number, rng: Random) -> () }

function Comic.focusLines(parent: Instance, count: number, inner: number, outer: number, color: Color3, z: number): Focus
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(2, 2), ZIndex = z, Name = "Focus" }, parent)
	local fade = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.35, 0.15),
		NumberSequenceKeypoint.new(1, 0),
	})
	local lines: { Frame } = {}
	for _ = 1, count do
		local l = frame({ AnchorPoint = MID, BackgroundColor3 = color, BackgroundTransparency = 0, ZIndex = z }, holder)
		new("UIGradient", { Transparency = fade }, l)
		table.insert(lines, l)
	end
	local function update(intensity: number, rng: Random)
		local n = #lines
		for i, l in lines do
			local a = (i / n) * math.pi * 2 + rng:NextNumber(-0.09, 0.09)
			local r0 = inner * rng:NextNumber(0.85, 1.25) * (1.25 - 0.25 * intensity)
			local len = math.max(8, outer - r0)
			local mid = r0 + len * 0.5
			l.Position = UDim2.fromOffset(math.cos(a) * mid, math.sin(a) * mid)
			l.Size = UDim2.fromOffset(len, rng:NextNumber(2, 4 + 9 * intensity))
			l.Rotation = math.deg(a)
			l.BackgroundTransparency = 1 - math.clamp(intensity, 0, 1) * rng:NextNumber(0.55, 1)
		end
	end
	update(1, Random.new())
	return { holder = holder, lines = lines, update = update }
end

---------------------------------------------------------------------------
-- Ink lettering: the label plus an offset ink copy behind it (print shadow).
-- Both live in a holder you can move / scale / shake as one.
---------------------------------------------------------------------------
export type InkOpts = { font: Font?, color: Color3?, stroke: number?, shadow: Vector2?, rotation: number?, shadowColor: Color3?, maxSize: number? }
export type Ink = { holder: Frame, label: TextLabel, shadow: TextLabel, stroke: UIStroke, scale: UIScale }

function Comic.ink(
	parent: Instance,
	text: string,
	textSize: number,
	w: number,
	h: number,
	z: number,
	opts: InkOpts?
): Ink
	local o: InkOpts = opts or {} :: InkOpts
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(w, h), Rotation = o.rotation or 0, ZIndex = z }, parent)
	local scale = new("UIScale", { Scale = 1 }, holder)
	local sh = o.shadow or Vector2.new(6, 7)
	local props = {
		AnchorPoint = MID,
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Text = text,
		TextSize = textSize,
		FontFace = o.font or Comic.SHOUT,
	}
	if o.maxSize then
		props.TextScaled = true
		props.TextWrapped = true
	end
	local shadow: TextLabel = new("TextLabel", props, holder)
	shadow.Position = UDim2.new(0.5, sh.X, 0.5, sh.Y)
	shadow.TextColor3 = o.shadowColor or Comic.INK
	shadow.ZIndex = z
	new("UIStroke", {
		Color = o.shadowColor or Comic.INK,
		Thickness = o.stroke or 5,
		LineJoinMode = Enum.LineJoinMode.Miter,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual,
	}, shadow)
	local lbl: TextLabel = new("TextLabel", props, holder)
	lbl.Position = CENTER
	lbl.TextColor3 = o.color or Comic.WHITE
	lbl.ZIndex = z + 1
	if o.maxSize then
		new("UITextSizeConstraint", { MaxTextSize = o.maxSize, MinTextSize = 14 }, shadow)
		new("UITextSizeConstraint", { MaxTextSize = o.maxSize, MinTextSize = 14 }, lbl)
	end
	local st: UIStroke = new("UIStroke", {
		Color = Comic.INK,
		Thickness = o.stroke or 5,
		LineJoinMode = Enum.LineJoinMode.Miter,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual,
	}, lbl)
	return { holder = holder, label = lbl, shadow = shadow, stroke = st, scale = scale }
end

---------------------------------------------------------------------------
-- A teardrop (sweat drop): a disc with a rotated square on top for the tip.
---------------------------------------------------------------------------
function Comic.drop(parent: Instance, size: number, color: Color3, z: number): Frame
	local holder = frame({ AnchorPoint = MID, Size = UDim2.fromOffset(size, size * 1.4), ZIndex = z, Name = "Drop" }, parent)
	for pass = 1, 2 do
		local grow = if pass == 1 then 7 else 0
		local c = if pass == 1 then Comic.INK else color
		local zz = z + pass - 1
		local tip = frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0, size * 0.66),
			Size = UDim2.fromOffset(size * 0.6 + grow, size * 0.6 + grow),
			Rotation = 45,
			BackgroundColor3 = c,
			BackgroundTransparency = 0,
			ZIndex = zz,
		}, holder)
		tip.Name = "Tip"
		local ball = frame({
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, grow * 0.5),
			Size = UDim2.fromOffset(size + grow, size + grow),
			BackgroundColor3 = c,
			BackgroundTransparency = 0,
			ZIndex = zz,
		}, holder)
		corner(ball)
	end
	local shine = frame({
		AnchorPoint = MID,
		Position = UDim2.new(0.36, 0, 0.66, 0),
		Size = UDim2.fromOffset(size * 0.2, size * 0.3),
		BackgroundColor3 = Comic.WHITE,
		BackgroundTransparency = 0.1,
		Rotation = 20,
		ZIndex = z + 2,
	}, holder)
	corner(shine)
	return holder
end

return Comic
