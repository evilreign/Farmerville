--!strict
-- Western drawing kit for the chase QTE UI: weathered parchment, wooden
-- planks, brass plates and rivets, leather, a sheriff star, sun rays and
-- engraved lettering, all built from plain Frames, UIGradients and UIStrokes
-- (no image assets).
--
-- Fonts are built-in Roblox families (Enum.Font.Merriweather, Oswald,
-- SpecialElite, Fondamento):
--   DISPLAY    heavy slab-ish serif for WANTED / SUCCESS! / key letters
--   CONDENSED  bold condensed caps (action-movie titles, numbers, labels)
--   TYPE       worn typewriter (poster small print, captions)
--   SCRIPT     old-world hand lettering (taglines)

local Western = {}

Western.INK = Color3.fromRGB(34, 20, 10)
Western.PAPER = Color3.fromRGB(236, 214, 170)
Western.PAPER_LIGHT = Color3.fromRGB(248, 232, 196)
Western.PAPER_DARK = Color3.fromRGB(194, 154, 98)
Western.BURN = Color3.fromRGB(84, 44, 16)
Western.WOOD = Color3.fromRGB(118, 74, 40)
Western.WOOD_DARK = Color3.fromRGB(64, 38, 18)
Western.WOOD_LIGHT = Color3.fromRGB(154, 102, 58)
Western.BRASS = Color3.fromRGB(212, 162, 70)
Western.BRASS_LIGHT = Color3.fromRGB(255, 228, 150)
Western.BRASS_DARK = Color3.fromRGB(118, 78, 26)
Western.LEATHER = Color3.fromRGB(98, 54, 26)
Western.LEATHER_DARK = Color3.fromRGB(46, 24, 10)
Western.CREAM = Color3.fromRGB(255, 242, 214)
Western.RED = Color3.fromRGB(176, 40, 24)
Western.RED_INK = Color3.fromRGB(150, 28, 18)
Western.SUN = Color3.fromRGB(255, 168, 58)
Western.GREEN = Color3.fromRGB(122, 156, 66)
Western.IRON = Color3.fromRGB(74, 68, 62)
Western.ROPE = Color3.fromRGB(196, 160, 102)

local function family(f: Enum.Font): string
	return Font.fromEnum(f).Family
end
Western.DISPLAY = Font.new(family(Enum.Font.Merriweather), Enum.FontWeight.Heavy)
Western.SERIF = Font.new(family(Enum.Font.Merriweather), Enum.FontWeight.Bold)
Western.CONDENSED = Font.new(family(Enum.Font.Oswald), Enum.FontWeight.Bold)
Western.TYPE = Font.fromEnum(Enum.Font.SpecialElite)
Western.SCRIPT = Font.fromEnum(Enum.Font.Fondamento)

local MID = Vector2.new(0.5, 0.5)
local CENTER = UDim2.fromScale(0.5, 0.5)
Western.MID = MID
Western.CENTER = CENTER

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
Western.new = new

local function frame(props: { [string]: any }, parent: Instance?): Frame
	if props.BackgroundTransparency == nil then
		props.BackgroundTransparency = 1
	end
	props.BorderSizePixel = 0
	return new("Frame", props, parent)
end
Western.frame = frame

local function corner(inst: Instance, radius: number?)
	new("UICorner", { CornerRadius = if radius then UDim.new(0, radius) else UDim.new(1, 0) }, inst)
end
Western.corner = corner

local function stroke(inst: Instance, color: Color3?, thickness: number?, transparency: number?, contextual: boolean?): UIStroke
	return new("UIStroke", {
		Color = color or Western.INK,
		Thickness = thickness or 3,
		Transparency = transparency or 0,
		LineJoinMode = Enum.LineJoinMode.Round,
		ApplyStrokeMode = if contextual then Enum.ApplyStrokeMode.Contextual else Enum.ApplyStrokeMode.Border,
	}, inst)
end
Western.stroke = stroke

function Western.label(props: { [string]: any }, parent: Instance?): TextLabel
	props.BackgroundTransparency = 1
	props.BorderSizePixel = 0
	if props.FontFace == nil then
		props.FontFace = Western.DISPLAY
	end
	if props.TextColor3 == nil then
		props.TextColor3 = Western.INK
	end
	return new("TextLabel", props, parent)
end

-- Colour sequence from { { t, color } } points.
function Western.colors(points: { { any } }): ColorSequence
	local kps = {}
	for _, p in points do
		table.insert(kps, ColorSequenceKeypoint.new(p[1] :: number, p[2] :: Color3))
	end
	return ColorSequence.new(kps)
end

function Western.fades(points: { { number } }): NumberSequence
	local kps = {}
	for _, p in points do
		table.insert(kps, NumberSequenceKeypoint.new(p[1], p[2]))
	end
	return NumberSequence.new(kps)
end

function Western.gradient(inst: Instance, color: ColorSequence, rotation: number?): UIGradient
	return new("UIGradient", { Color = color, Rotation = rotation or 90 }, inst)
end

-- Polished brass, lit from the top left.
function Western.brassColors(light: Color3?, mid: Color3?, dark: Color3?): ColorSequence
	return Western.colors({
		{ 0, light or Western.BRASS_LIGHT },
		{ 0.45, mid or Western.BRASS },
		{ 1, dark or Western.BRASS_DARK },
	})
end

-- Wood grain: irregular bands between the dark and light browns.
local function grain(rng: Random, base: Color3, dark: Color3, light: Color3): ColorSequence
	local kps = { ColorSequenceKeypoint.new(0, base:Lerp(dark, 0.4)) }
	local n = 9
	for i = 1, n - 1 do
		local t = i / n + rng:NextNumber(-0.03, 0.03)
		local c = if i % 2 == 0 then base:Lerp(light, rng:NextNumber(0.1, 0.45)) else base:Lerp(dark, rng:NextNumber(0.15, 0.5))
		table.insert(kps, ColorSequenceKeypoint.new(t, c))
	end
	table.insert(kps, ColorSequenceKeypoint.new(1, base:Lerp(dark, 0.5)))
	return ColorSequence.new(kps)
end

---------------------------------------------------------------------------
-- Weathered parchment: darkened, burnt edges, stains, a fold and a ragged
-- silhouette. Content goes on `sheet` at ZIndex z + 4 and up.
---------------------------------------------------------------------------
export type Sheet = { holder: Frame, sheet: Frame }
function Western.parchment(parent: Instance, w: number, h: number, z: number, rng: Random, tint: Color3?): Sheet
	local holder = frame({ AnchorPoint = MID, Size = UDim2.fromOffset(w, h), ZIndex = z }, parent)
	local base = tint or Western.PAPER
	-- ragged, scorched nibbles poking out behind the sheet
	for side = 0, 3 do
		local n = if side < 2 then 11 else 14
		for i = 1, n do
			local u = (i - 0.5) / n + rng:NextNumber(-0.03, 0.03)
			local s = rng:NextNumber(8, 18)
			local pos = if side == 0
				then UDim2.new(u, 0, 0, rng:NextNumber(-3, 4))
				elseif side == 1 then UDim2.new(u, 0, 1, rng:NextNumber(-4, 3))
				elseif side == 2 then UDim2.new(0, rng:NextNumber(-3, 4), u, 0)
				else UDim2.new(1, rng:NextNumber(-4, 3), u, 0)
			frame({
				AnchorPoint = MID,
				Position = pos,
				Size = UDim2.fromOffset(s, s * rng:NextNumber(0.6, 1.2)),
				Rotation = rng:NextNumber(0, 90),
				BackgroundColor3 = if rng:NextNumber() < 0.6 then Western.BURN else base:Lerp(Western.BURN, 0.45),
				BackgroundTransparency = 0,
				ZIndex = z,
			}, holder)
		end
	end
	local sheet = frame({
		Name = "Sheet",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 0,
		ZIndex = z + 1,
	}, holder)
	Western.gradient(
		sheet,
		Western.colors({
			{ 0, base:Lerp(Western.PAPER_DARK, 0.55) },
			{ 0.3, base:Lerp(Western.PAPER_LIGHT, 0.4) },
			{ 0.62, base },
			{ 1, base:Lerp(Western.PAPER_DARK, 0.7) },
		}),
		35 + rng:NextNumber(-10, 10)
	)
	stroke(sheet, Western.BURN, 2, 0.25)
	-- scorched edges
	local edgeFade = Western.fades({ { 0, 0.15 }, { 0.35, 0.7 }, { 1, 1 } })
	for side = 0, 3 do
		local horiz = side < 2
		local depth = if horiz then 0.16 else 0.13
		local e = frame({
			AnchorPoint = Vector2.new(if side == 3 then 1 else 0, if side == 1 then 1 else 0),
			Position = UDim2.fromScale(if side == 3 then 1 else 0, if side == 1 then 1 else 0),
			Size = if horiz then UDim2.fromScale(1, depth) else UDim2.fromScale(depth, 1),
			BackgroundColor3 = Western.BURN,
			BackgroundTransparency = 0,
			ZIndex = z + 2,
		}, sheet)
		new("UIGradient", { Transparency = edgeFade, Rotation = ({ 90, 270, 0, 180 })[side + 1] }, e)
	end
	-- stains and a fold
	for _ = 1, 3 do
		local s = rng:NextNumber(0.18, 0.4) * math.min(w, h)
		local st = frame({
			AnchorPoint = MID,
			Position = UDim2.fromScale(rng:NextNumber(0.15, 0.85), rng:NextNumber(0.15, 0.85)),
			Size = UDim2.fromOffset(s, s * rng:NextNumber(0.7, 1.1)),
			BackgroundColor3 = Western.PAPER_DARK,
			BackgroundTransparency = rng:NextNumber(0.78, 0.88),
			ZIndex = z + 2,
		}, sheet)
		corner(st)
	end
	frame({
		Position = UDim2.fromScale(0, 0.36),
		Size = UDim2.new(1, 0, 0, 2),
		BackgroundColor3 = Western.PAPER_DARK,
		BackgroundTransparency = 0.7,
		ZIndex = z + 2,
	}, sheet)
	return { holder = holder, sheet = sheet }
end

---------------------------------------------------------------------------
-- A wooden sign board: planks with grain, seams, a dark rim and iron nails.
-- Content goes on `board` at ZIndex z + 4 and up.
---------------------------------------------------------------------------
export type Board = { holder: Frame, board: Frame }
function Western.plank(parent: Instance, w: number, h: number, z: number, rng: Random, tint: Color3?): Board
	local holder = frame({ AnchorPoint = MID, Size = UDim2.fromOffset(w, h), ZIndex = z }, parent)
	local base = tint or Western.WOOD
	local shadow = frame({
		Position = UDim2.fromOffset(6, 8),
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 0.55,
		ZIndex = z,
	}, holder)
	corner(shadow, 8)
	local board = frame({
		Name = "Board",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 0,
		ZIndex = z + 1,
	}, holder)
	corner(board, 8)
	Western.gradient(board, grain(rng, base, Western.WOOD_DARK, Western.WOOD_LIGHT), 90)
	stroke(board, Western.WOOD_DARK:Lerp(Color3.new(0, 0, 0), 0.3), 4)
	-- sun-faded top, dark bottom
	local shade = frame({ Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0, ZIndex = z + 2 }, board)
	corner(shade, 8)
	new("UIGradient", { Rotation = 90, Transparency = Western.fades({ { 0, 1 }, { 0.6, 0.9 }, { 1, 0.55 } }) }, shade)
	local planks = math.max(1, math.floor(h / 64))
	for i = 1, planks - 1 do
		frame({
			Position = UDim2.new(0, 4, i / planks, -1),
			Size = UDim2.new(1, -8, 0, 3),
			BackgroundColor3 = Western.WOOD_DARK:Lerp(Color3.new(0, 0, 0), 0.4),
			BackgroundTransparency = 0.2,
			ZIndex = z + 2,
		}, board)
	end
	-- nails at the ends of each plank
	for i = 1, planks do
		local y = (i - 0.5) / planks
		for _, x in { 0, 1 } do
			local nail = frame({
				AnchorPoint = MID,
				Position = UDim2.new(x, if x == 0 then 16 else -16, y, 0),
				Size = UDim2.fromOffset(10, 10),
				BackgroundColor3 = Color3.new(1, 1, 1),
				BackgroundTransparency = 0,
				ZIndex = z + 3,
			}, board)
			corner(nail)
			Western.gradient(nail, Western.colors({ { 0, Color3.fromRGB(170, 160, 150) }, { 1, Western.IRON } }), 45)
			stroke(nail, Western.WOOD_DARK, 1.5, 0.2)
		end
	end
	return { holder = holder, board = board }
end

-- A round brass plate with a dark rim.
function Western.brassDisc(parent: Instance, size: number, z: number): (Frame, UIGradient)
	local d = frame({
		AnchorPoint = MID,
		Position = CENTER,
		Size = UDim2.fromOffset(size, size),
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 0,
		ZIndex = z,
	}, parent)
	corner(d)
	local g = Western.gradient(d, Western.brassColors(), 45)
	stroke(d, Western.BRASS_DARK:Lerp(Color3.new(0, 0, 0), 0.35), 3)
	return d, g
end

-- Small domed rivet.
function Western.rivet(parent: Instance, pos: UDim2, size: number, z: number, color: Color3?): Frame
	local r = frame({
		AnchorPoint = MID,
		Position = pos,
		Size = UDim2.fromOffset(size, size),
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 0,
		ZIndex = z,
	}, parent)
	corner(r)
	local c = color or Western.BRASS
	Western.gradient(r, Western.colors({ { 0, c:Lerp(Color3.new(1, 1, 1), 0.5) }, { 1, c:Lerp(Color3.new(0, 0, 0), 0.45) } }), 45)
	return r
end

---------------------------------------------------------------------------
-- Sheriff star: six arms (three bars through the centre, stepped for a taper)
-- with ball tips and a round boss. Returns the holder (size x size, centred).
---------------------------------------------------------------------------
export type Star = { holder: Frame, parts: { Frame }, recolor: (color: Color3) -> () }
function Western.sheriffStar(parent: Instance, size: number, color: Color3, z: number, rim: Color3?): Star
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(size, size), ZIndex = z }, parent)
	local parts: { Frame } = {}
	local function piece(pos: UDim2, w: number, h: number, rot: number, round: boolean)
		local f = frame({
			AnchorPoint = MID,
			Position = pos,
			Size = UDim2.fromOffset(w, h),
			Rotation = rot,
			BackgroundColor3 = color,
			BackgroundTransparency = 0,
			ZIndex = z,
		}, holder)
		if round then
			corner(f)
		end
		if rim then
			stroke(f, rim, 2)
		end
		table.insert(parts, f)
	end
	for i = 0, 2 do
		local rot = 90 + i * 60
		piece(CENTER, size * 0.62, size * 0.26, rot, false)
		piece(CENTER, size * 0.9, size * 0.12, rot, false)
	end
	for i = 0, 5 do
		local a = math.rad(i * 60)
		piece(UDim2.new(0.5, math.sin(a) * size * 0.46, 0.5, -math.cos(a) * size * 0.46), size * 0.13, size * 0.13, 0, true)
	end
	piece(CENTER, size * 0.5, size * 0.5, 0, true)
	local function recolor(c: Color3)
		for _, f in parts do
			f.BackgroundColor3 = c
		end
	end
	return { holder = holder, parts = parts, recolor = recolor }
end

-- Sun rays: `count` bars through the centre that fade toward their ends.
function Western.rays(parent: Instance, count: number, length: number, width: number, color: Color3, transparency: number, z: number): Frame
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(2, 2), ZIndex = z }, parent)
	local fade = Western.fades({ { 0, 1 }, { 0.25, 1 - (1 - transparency) * 0.35 }, { 0.5, transparency }, { 0.75, 1 - (1 - transparency) * 0.35 }, { 1, 1 } })
	for i = 1, count do
		local r = frame({
			AnchorPoint = MID,
			Position = CENTER,
			Size = UDim2.fromOffset(length, if i % 2 == 0 then width else width * 0.55),
			Rotation = (i / count) * 180,
			BackgroundColor3 = color,
			BackgroundTransparency = 0,
			ZIndex = z,
		}, holder)
		new("UIGradient", { Transparency = fade }, r)
	end
	return holder
end

-- A thin double rule with a small diamond in the middle (poster ornament).
function Western.rule(parent: Instance, y: number, w: number, z: number, color: Color3?): Frame
	local c = color or Western.INK
	local holder = frame({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, y), Size = UDim2.fromOffset(w, 10), ZIndex = z }, parent)
	for _, dy in { -2, 2 } do
		frame({
			AnchorPoint = MID,
			Position = UDim2.new(0.5, 0, 0.5, dy),
			Size = UDim2.new(1, 0, 0, if dy < 0 then 2 else 1),
			BackgroundColor3 = c,
			BackgroundTransparency = 0.1,
			ZIndex = z,
		}, holder)
	end
	local diamond = frame({
		AnchorPoint = MID,
		Position = CENTER,
		Size = UDim2.fromOffset(10, 10),
		Rotation = 45,
		BackgroundColor3 = c,
		BackgroundTransparency = 0,
		ZIndex = z + 1,
	}, holder)
	stroke(diamond, Western.PAPER, 2)
	return holder
end

-- Engraved / embossed lettering: a light copy one pixel down-right under the
-- dark text, so it reads as stamped into metal or wood.
export type Engraved = { holder: Frame, label: TextLabel, light: TextLabel }
function Western.engraved(parent: Instance, text: string, textSize: number, w: number, h: number, z: number, font: Font?, color: Color3?, light: Color3?): Engraved
	local holder = frame({ AnchorPoint = MID, Position = CENTER, Size = UDim2.fromOffset(w, h), ZIndex = z }, parent)
	local lightLbl = Western.label({
		AnchorPoint = MID,
		Position = UDim2.new(0.5, 1.5, 0.5, 2),
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextSize = textSize,
		FontFace = font or Western.DISPLAY,
		TextColor3 = light or Western.BRASS_LIGHT,
		TextTransparency = 0.25,
		ZIndex = z,
	}, holder)
	local lbl = Western.label({
		AnchorPoint = MID,
		Position = CENTER,
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextSize = textSize,
		FontFace = font or Western.DISPLAY,
		TextColor3 = color or Western.INK,
		ZIndex = z + 1,
	}, holder)
	return { holder = holder, label = lbl, light = lightLbl }
end

return Western
