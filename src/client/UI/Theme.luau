-- Farmerville UI theme (v2): soft, bright and readable, to match the painterly
-- world. Frosted near-white panels with soft cool shadows and rounded corners,
-- leaf green for primary actions, sky blue for secondary, warm coral for
-- warnings / close, gold only for coins. Text is dark slate on light panels;
-- buttons always have solid black words. Every UI module takes its
-- colours, fonts and styling helpers from here.
--
-- Contrast: Theme.contrast(a, b) returns the WCAG contrast ratio and
-- Theme.readableOn(color, background) darkens a colour until it reaches 4.5:1,
-- so coloured text (rarity names, status words) stays readable.
local TweenService = game:GetService("TweenService")

local Theme = {}

Theme.Colors = {
	-- frosted panels (window bodies, HUD)
	panel = Color3.fromRGB(250, 250, 246),
	panelTop = Color3.fromRGB(255, 255, 253),
	panelBottom = Color3.fromRGB(243, 246, 240),
	card = Color3.fromRGB(255, 255, 255),
	cardBottom = Color3.fromRGB(246, 248, 244),
	inset = Color3.fromRGB(237, 241, 234),
	insetDeep = Color3.fromRGB(226, 232, 223),
	line = Color3.fromRGB(216, 222, 213),
	lineStrong = Color3.fromRGB(188, 198, 186),
	-- text (on light surfaces)
	text = Color3.fromRGB(34, 40, 48), -- 14.6:1 on panel
	textDim = Color3.fromRGB(70, 80, 92), -- 7.9:1 on panel
	textFaint = Color3.fromRGB(88, 98, 110), -- 5.9:1 on panel, 5.2:1 on inset
	textOnAccent = Color3.fromRGB(255, 255, 255),
	-- primary: sage / leaf green
	leaf = Color3.fromRGB(98, 170, 92),
	leafDark = Color3.fromRGB(56, 126, 54),
	leafDeep = Color3.fromRGB(38, 96, 40), -- text-safe green on light
	leafSoft = Color3.fromRGB(226, 242, 220),
	-- secondary: sky blue
	sky = Color3.fromRGB(86, 160, 220),
	skyDark = Color3.fromRGB(44, 110, 176),
	skyDeep = Color3.fromRGB(28, 82, 138), -- text-safe blue on light
	skySoft = Color3.fromRGB(224, 238, 250),
	-- warnings / close: warm coral
	coral = Color3.fromRGB(236, 120, 96),
	coralDark = Color3.fromRGB(190, 72, 52),
	coralDeep = Color3.fromRGB(158, 50, 34), -- text-safe red on light
	coralSoft = Color3.fromRGB(253, 230, 224),
	-- coins only
	gold = Color3.fromRGB(242, 192, 72),
	goldBright = Color3.fromRGB(255, 222, 128),
	goldDark = Color3.fromRGB(184, 128, 26),
	goldDeep = Color3.fromRGB(122, 82, 8), -- text-safe gold on light
	goldSoft = Color3.fromRGB(254, 244, 214),
	-- tiny wood accents only
	woodAccent = Color3.fromRGB(176, 128, 86),
	-- words on a wooden sign (Theme.woodSign)
	woodText = Color3.fromRGB(0, 0, 0),
	woodTextDim = Color3.fromRGB(64, 36, 14),
	woodGood = Color3.fromRGB(10, 62, 16),
	woodBad = Color3.fromRGB(108, 12, 4),
	woodEdge = Color3.fromRGB(92, 54, 28),
	woodGroove = Color3.fromRGB(104, 64, 34),
	-- paper notes and cards on wood (Theme.paper); words use the wood text colours
	paperTop = Color3.fromRGB(255, 246, 222),
	paperBottom = Color3.fromRGB(240, 222, 184),
	paperEdge = Color3.fromRGB(176, 136, 88),
	paperInset = Color3.fromRGB(226, 204, 160), -- a box pressed into the paper
	-- misc
	shadow = Color3.fromRGB(34, 48, 62),
	dim = Color3.fromRGB(28, 40, 52),
	white = Color3.fromRGB(255, 255, 255),
	-- legacy names (kept so nothing breaks; all light-theme values now)
	ink = Color3.fromRGB(34, 40, 48),
	inkSoft = Color3.fromRGB(70, 80, 92),
	red = Color3.fromRGB(190, 72, 52),
	green = Color3.fromRGB(56, 126, 54),
	blue = Color3.fromRGB(44, 110, 176),
}

local function family(name: string): string
	return "rbxasset://fonts/families/" .. name .. ".json"
end

Theme.Fonts = {
	heading = Font.new(family("Montserrat"), Enum.FontWeight.Bold),
	headingHeavy = Font.new(family("Montserrat"), Enum.FontWeight.ExtraBold),
	body = Font.new(family("BuilderSans"), Enum.FontWeight.Medium),
	bodyBold = Font.new(family("BuilderSans"), Enum.FontWeight.Bold),
	bodyHeavy = Font.new(family("BuilderSans"), Enum.FontWeight.ExtraBold),
	number = Font.new(family("Montserrat"), Enum.FontWeight.Bold),
	numberHeavy = Font.new(family("Montserrat"), Enum.FontWeight.ExtraBold),
}

Theme.Fonts.western = Font.new(family("Merriweather"), Enum.FontWeight.Bold) -- wooden signs

-- Minimum text sizes at UIScale 1.
Theme.TextSize = {
	label = 14, -- small labels, pills, captions
	body = 16, -- body text
	bodyLarge = 18,
	title = 22,
	heading = 28,
}

Theme.Radius = {
	small = 10,
	medium = 14,
	large = 18,
	pill = 999,
}

-- Button styles: top colour, bottom colour, stroke. The words on a button are
-- always solid black with no outline, so every fill has to be light enough
-- for black (at least 5.5:1). Never put light text on a button: its gradient
-- tints the letters too, which turns white words the colour of the button.
Theme.ButtonText = Color3.new(0, 0, 0)
Theme.ButtonStyles = {
	primary = {
		top = Color3.fromRGB(150, 218, 128),
		bottom = Color3.fromRGB(112, 188, 94),
		stroke = Color3.fromRGB(62, 128, 56),
	},
	secondary = {
		top = Color3.fromRGB(150, 208, 250),
		bottom = Color3.fromRGB(106, 174, 230),
		stroke = Color3.fromRGB(44, 106, 166),
	},
	danger = {
		top = Color3.fromRGB(250, 128, 110),
		bottom = Color3.fromRGB(232, 98, 82),
		stroke = Color3.fromRGB(170, 60, 44),
	},
	gold = {
		top = Color3.fromRGB(255, 226, 132),
		bottom = Color3.fromRGB(240, 186, 66),
		stroke = Color3.fromRGB(200, 146, 40),
	},
	neutral = {
		top = Color3.fromRGB(255, 255, 255),
		bottom = Color3.fromRGB(236, 240, 233),
		stroke = Color3.fromRGB(204, 212, 202),
	},
	disabled = {
		top = Color3.fromRGB(206, 210, 204),
		bottom = Color3.fromRGB(188, 193, 186),
		stroke = Color3.fromRGB(166, 172, 164),
	},
}
---------------------------------------------------------------------------
-- Wooden signs: the look of the side buttons and of every coin, level and
-- text bubble on the screen. The planks are drawn with the gradient alone (no
-- images, no extra frames), so they fit a bubble of any size and rounding.
--   C.button({ style = "wood" })   also "woodOn" (painted green), "woodOff" (painted red)
--       planks = true adds the groove between two planks. It runs across the middle,
--       so not on a button with words there.
--   Theme.woodSign(frame, radius, style?)  a wooden background for any frame
---------------------------------------------------------------------------
-- Top to bottom: a lit top edge, grain lines, and a groove between planks at
-- each height in `grooves`.
local function planks(top: Color3, bottom: Color3, grooves: { number }): ColorSequence
	local dark = Color3.new(0, 0, 0)
	local function at(t: number): Color3
		return top:Lerp(bottom, t)
	end
	local points = { ColorSequenceKeypoint.new(0, top:Lerp(Color3.new(1, 1, 1), 0.35)), ColorSequenceKeypoint.new(0.06, top) }
	local lines = { { 0.24, 0.08 }, { 0.76, 0.08 } }
	for _, t in grooves do
		table.insert(lines, { t, 0.32 })
	end
	table.sort(lines, function(a, b)
		return a[1] < b[1]
	end)
	for _, line in lines do
		local t, depth = line[1], line[2]
		table.insert(points, ColorSequenceKeypoint.new(t - 0.015, at(t)))
		table.insert(points, ColorSequenceKeypoint.new(t, at(t):Lerp(dark, depth)))
		table.insert(points, ColorSequenceKeypoint.new(t + 0.02, at(t)))
	end
	table.insert(points, ColorSequenceKeypoint.new(1, bottom))
	return ColorSequence.new(points)
end

local WOOD_TOP, WOOD_BOTTOM = Color3.fromRGB(230, 186, 128), Color3.fromRGB(200, 150, 96)

local function woodStyle(top: Color3, bottom: Color3, stroke: Color3)
	return { top = top, bottom = bottom, stroke = stroke, thickness = 2.5, planks = planks(top, bottom, { 0.52 }), sign = planks(top, bottom, {}) }
end
Theme.ButtonStyles.wood = woodStyle(WOOD_TOP, WOOD_BOTTOM, Theme.Colors.woodEdge)
Theme.ButtonStyles.woodOn = woodStyle(Color3.fromRGB(158, 214, 122), Color3.fromRGB(118, 182, 88), Color3.fromRGB(52, 92, 36))
Theme.ButtonStyles.woodOff = woodStyle(Color3.fromRGB(246, 140, 116), Color3.fromRGB(226, 106, 84), Color3.fromRGB(122, 40, 26))

-- aliases used across the UI
Theme.ButtonStyles.success = Theme.ButtonStyles.primary
Theme.ButtonStyles.blue = Theme.ButtonStyles.secondary

---------------------------------------------------------------------------
-- Colour maths
---------------------------------------------------------------------------
local function channel(c: number): number
	if c <= 0.03928 then
		return c / 12.92
	end
	return ((c + 0.055) / 1.055) ^ 2.4
end

function Theme.luminance(c: Color3): number
	return 0.2126 * channel(c.R) + 0.7152 * channel(c.G) + 0.0722 * channel(c.B)
end

-- WCAG contrast ratio between two colours (1 .. 21).
function Theme.contrast(a: Color3, b: Color3): number
	local la, lb = Theme.luminance(a), Theme.luminance(b)
	if la < lb then
		la, lb = lb, la
	end
	return (la + 0.05) / (lb + 0.05)
end

-- Darkens `color` until it reaches `ratio` (default 4.5) against `background`.
function Theme.readableOn(color: Color3, background: Color3?, ratio: number?): Color3
	local bg = background or Theme.Colors.panel
	local target = ratio or 4.5
	local c = color
	for _ = 1, 40 do
		if Theme.contrast(c, bg) >= target then
			return c
		end
		c = c:Lerp(Color3.new(0, 0, 0), 0.06)
	end
	return c
end

-- Lightens (amount > 0) or darkens (amount < 0) a colour.
function Theme.shade(color: Color3, amount: number): Color3
	if amount >= 0 then
		return color:Lerp(Color3.new(1, 1, 1), amount)
	end
	return color:Lerp(Color3.new(0, 0, 0), -amount)
end

-- A soft, light tint of a colour (for pill / badge backgrounds).
function Theme.tint(color: Color3, amount: number?): Color3
	return color:Lerp(Color3.new(1, 1, 1), amount or 0.78)
end

function Theme.hex(c: Color3): string
	return string.format("#%02X%02X%02X", math.floor(c.R * 255 + 0.5), math.floor(c.G * 255 + 0.5), math.floor(c.B * 255 + 0.5))
end

---------------------------------------------------------------------------
-- Styling helpers
---------------------------------------------------------------------------
function Theme.corner(parent: Instance, radius: number?): UICorner
	local c = Instance.new("UICorner")
	if radius and radius >= 999 then
		c.CornerRadius = UDim.new(1, 0)
	else
		c.CornerRadius = UDim.new(0, radius or Theme.Radius.medium)
	end
	c.Parent = parent
	return c
end

function Theme.stroke(parent: Instance, color: Color3?, thickness: number?, transparency: number?, onBorder: boolean?): UIStroke
	local s = Instance.new("UIStroke")
	s.Color = color or Theme.Colors.line
	s.Thickness = thickness or 1.5
	s.Transparency = transparency or 0
	s.LineJoinMode = Enum.LineJoinMode.Round
	s.ApplyStrokeMode = if onBorder == false then Enum.ApplyStrokeMode.Contextual else Enum.ApplyStrokeMode.Border
	s.Parent = parent
	return s
end

-- A soft outline around text (for text over the 3D world or viewports).
function Theme.textStroke(label: Instance, color: Color3?, thickness: number?, transparency: number?): UIStroke
	local s = Instance.new("UIStroke")
	s.Name = "TextOutline"
	s.Color = color or Theme.Colors.text
	s.Thickness = thickness or 1.5
	s.Transparency = transparency or 0.2
	s.LineJoinMode = Enum.LineJoinMode.Round
	s.ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual
	s.Parent = label
	return s
end

-- Vertical gradient (top colour -> bottom colour) unless a rotation is given.
function Theme.gradient(parent: Instance, top: Color3, bottom: Color3, rotation: number?): UIGradient
	local g = Instance.new("UIGradient")
	g.Color = ColorSequence.new(top, bottom)
	g.Rotation = rotation or 90
	g.Parent = parent
	return g
end

function Theme.gradientSeq(parent: Instance, keypoints: { { number | Color3 } }, rotation: number?): UIGradient
	local kps = {}
	for _, kp in keypoints do
		table.insert(kps, ColorSequenceKeypoint.new(kp[1] :: number, kp[2] :: Color3))
	end
	local g = Instance.new("UIGradient")
	g.Color = ColorSequence.new(kps)
	g.Rotation = rotation or 90
	g.Parent = parent
	return g
end

function Theme.padding(parent: Instance, top: number, right: number?, bottom: number?, left: number?): UIPadding
	local p = Instance.new("UIPadding")
	p.PaddingTop = UDim.new(0, top)
	p.PaddingRight = UDim.new(0, right or top)
	p.PaddingBottom = UDim.new(0, bottom or top)
	p.PaddingLeft = UDim.new(0, left or right or top)
	p.Parent = parent
	return p
end

function Theme.list(parent: Instance, direction: Enum.FillDirection?, gap: number?, hAlign: Enum.HorizontalAlignment?, vAlign: Enum.VerticalAlignment?): UIListLayout
	local l = Instance.new("UIListLayout")
	l.FillDirection = direction or Enum.FillDirection.Vertical
	l.Padding = UDim.new(0, gap or 8)
	l.HorizontalAlignment = hAlign or Enum.HorizontalAlignment.Left
	l.VerticalAlignment = vAlign or Enum.VerticalAlignment.Top
	l.SortOrder = Enum.SortOrder.LayoutOrder
	l.Parent = parent
	return l
end

-- Soft drop shadow: layered cool-grey frames behind the body (siblings with
-- lower ZIndex inside the same holder), so they follow its size.
function Theme.shadow(holder: Instance, radius: number?, strength: number?, offsetY: number?)
	local r = radius or Theme.Radius.medium
	local k = strength or 1
	local oy = offsetY or 6
	local layers = {
		{ grow = 22, transparency = 1 - 0.045 * k },
		{ grow = 14, transparency = 1 - 0.06 * k },
		{ grow = 7, transparency = 1 - 0.08 * k },
		{ grow = 2, transparency = 1 - 0.10 * k },
	}
	local frames = {}
	for i, layer in layers do
		local f = Instance.new("Frame")
		f.Name = "Shadow" .. i
		f.AnchorPoint = Vector2.new(0.5, 0.5)
		f.Position = UDim2.new(0.5, 0, 0.5, oy)
		f.Size = UDim2.new(1, layer.grow, 1, layer.grow)
		f.BackgroundColor3 = Theme.Colors.shadow
		f.BackgroundTransparency = math.clamp(layer.transparency, 0, 1)
		f.BorderSizePixel = 0
		f.ZIndex = 0
		Theme.corner(f, r + layer.grow / 2)
		f.Parent = holder
		table.insert(frames, f)
	end
	return frames
end

-- Frosted light panel: near-white, slightly see-through, a faint top-down
-- sheen and a soft hairline edge.
function Theme.frostedPanel(frame: GuiObject, radius: number?)
	frame.BackgroundColor3 = Theme.Colors.panel
	frame.BackgroundTransparency = 0.06
	frame.BorderSizePixel = 0
	Theme.corner(frame, radius or Theme.Radius.large)
	Theme.gradientSeq(frame, {
		{ 0, Theme.Colors.panelTop },
		{ 0.5, Theme.Colors.panel },
		{ 1, Theme.Colors.panelBottom },
	}, 90)
	Theme.stroke(frame, Theme.Colors.white, 1.5, 0.15)
end

-- A wooden sign, matching the "wood" buttons. Put Colors.woodText (or
-- woodTextDim, woodGood, woodBad) on it. `style` is "wood" (the default),
-- "woodOn" or "woodOff"; Theme.paintSign changes it later.
function Theme.paintSign(frame: GuiObject, style: string)
	local look = Theme.ButtonStyles[style]
	local gradient = frame:FindFirstChildOfClass("UIGradient")
	local stroke = frame:FindFirstChildOfClass("UIStroke")
	if gradient and stroke then
		gradient.Color = look.sign
		stroke.Color = look.stroke
	end
end

function Theme.woodSign(frame: GuiObject, radius: number?, style: string?)
	frame.BackgroundColor3 = Theme.Colors.white
	frame.BackgroundTransparency = 0
	frame.BorderSizePixel = 0
	Theme.corner(frame, radius or Theme.Radius.medium)
	local g = Instance.new("UIGradient")
	g.Rotation = 90
	g.Parent = frame
	Theme.stroke(frame, Theme.Colors.woodEdge, 2.5, 0)
	Theme.paintSign(frame, style or "wood")
end

-- A wall of planks with a nail in each corner, for a whole window. The grooves are
-- single frames, since a gradient can't be darker between them.
function Theme.woodWall(board: GuiObject, radius: number?)
	Theme.woodSign(board, radius)
	local function piece(name: string, position: UDim2, size: UDim2, color: Color3): Frame
		local f = Instance.new("Frame")
		f.Name = name
		f.Position = position
		f.Size = size
		f.BackgroundColor3 = color
		f.BorderSizePixel = 0
		f.Parent = board
		return f
	end
	for i = 1, 5 do
		piece("Groove", UDim2.fromScale(0, i / 6), UDim2.new(1, 0, 0, 3), Theme.Colors.woodGroove).BackgroundTransparency = 0.45
	end
	for _, at in { UDim2.fromOffset(16, 16), UDim2.new(1, -16, 0, 16), UDim2.new(0, 16, 1, -16), UDim2.new(1, -16, 1, -16) } do
		local nail = piece("Nail", at, UDim2.fromOffset(9, 9), Theme.Colors.woodEdge)
		nail.AnchorPoint = Vector2.new(0.5, 0.5)
		nail.ZIndex = 2
		Theme.corner(nail, 999)
	end
end

-- A paper note or card, for on top of wood.
function Theme.paper(frame: GuiObject, radius: number?, top: Color3?, bottom: Color3?)
	frame.BackgroundColor3 = Theme.Colors.white
	frame.BackgroundTransparency = 0
	frame.BorderSizePixel = 0
	Theme.corner(frame, radius or 6)
	Theme.gradient(frame, top or Theme.Colors.paperTop, bottom or Theme.Colors.paperBottom)
	Theme.stroke(frame, Theme.Colors.paperEdge, 1.5, 0)
end

-- Solid white card (shop items, inventory slots), sits on a frosted panel.
function Theme.cardPanel(frame: GuiObject, radius: number?)
	frame.BackgroundColor3 = Theme.Colors.card
	frame.BackgroundTransparency = 0
	frame.BorderSizePixel = 0
	Theme.corner(frame, radius or Theme.Radius.medium)
	Theme.gradient(frame, Theme.Colors.card, Theme.Colors.cardBottom)
end

-- Legacy names.
Theme.woodPanel = Theme.frostedPanel
Theme.parchmentPanel = Theme.cardPanel

function Theme.tween(inst: Instance, time: number, props: { [string]: any }, style: Enum.EasingStyle?, direction: Enum.EasingDirection?): Tween
	local tween = TweenService:Create(inst, TweenInfo.new(time, style or Enum.EasingStyle.Quad, direction or Enum.EasingDirection.Out), props)
	tween:Play()
	return tween
end

return Theme
