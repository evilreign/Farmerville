-- Farmerville UI theme (v2): soft, bright and readable, to match the painterly
-- world. Frosted near-white panels with soft cool shadows and rounded corners,
-- leaf green for primary actions, sky blue for secondary, warm coral for
-- warnings / close, gold only for coins. Text is dark slate on light panels;
-- white text only sits on saturated accent buttons. Every UI module takes its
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

-- Button styles: top colour, bottom colour, stroke, text colour, optional text
-- outline. Accent buttons keep white text at >= 4.5:1 in their middle band.
Theme.ButtonStyles = {
	primary = {
		top = Color3.fromRGB(70, 144, 66),
		bottom = Color3.fromRGB(46, 112, 44),
		stroke = Color3.fromRGB(40, 98, 40),
		text = Color3.fromRGB(255, 255, 255),
		textStroke = Color3.fromRGB(28, 72, 28),
	},
	secondary = {
		top = Color3.fromRGB(62, 132, 196),
		bottom = Color3.fromRGB(38, 98, 162),
		stroke = Color3.fromRGB(32, 86, 146),
		text = Color3.fromRGB(255, 255, 255),
		textStroke = Color3.fromRGB(20, 60, 104),
	},
	danger = {
		top = Color3.fromRGB(212, 94, 74),
		bottom = Color3.fromRGB(178, 62, 46),
		stroke = Color3.fromRGB(160, 54, 38),
		text = Color3.fromRGB(255, 255, 255),
		textStroke = Color3.fromRGB(120, 36, 24),
	},
	gold = {
		top = Color3.fromRGB(255, 226, 132),
		bottom = Color3.fromRGB(240, 186, 66),
		stroke = Color3.fromRGB(200, 146, 40),
		text = Color3.fromRGB(34, 40, 48),
	},
	neutral = {
		top = Color3.fromRGB(255, 255, 255),
		bottom = Color3.fromRGB(236, 240, 233),
		stroke = Color3.fromRGB(204, 212, 202),
		text = Color3.fromRGB(34, 40, 48),
	},
	disabled = {
		top = Color3.fromRGB(232, 235, 230),
		bottom = Color3.fromRGB(218, 222, 216),
		stroke = Color3.fromRGB(204, 208, 202),
		text = Color3.fromRGB(92, 100, 108),
	},
}
-- aliases used across the UI
Theme.ButtonStyles.success = Theme.ButtonStyles.primary
Theme.ButtonStyles.blue = Theme.ButtonStyles.secondary
Theme.ButtonStyles.wood = Theme.ButtonStyles.neutral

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
