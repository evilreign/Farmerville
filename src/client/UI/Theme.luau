-- Farmerville UI theme: warm dark-wood panels, parchment cards, brass/gold trim.
-- Every UI module takes colours, fonts and the little styling helpers from here
-- so the whole interface reads as one hand-crafted set.
local TweenService = game:GetService("TweenService")

local Theme = {}

Theme.Colors = {
	-- wood (window bodies, HUD)
	woodDeep = Color3.fromRGB(30, 22, 17),
	woodDark = Color3.fromRGB(44, 33, 25),
	wood = Color3.fromRGB(64, 48, 35),
	woodLight = Color3.fromRGB(92, 68, 48),
	woodHighlight = Color3.fromRGB(122, 90, 62),
	-- parchment (cards, inset areas)
	parchment = Color3.fromRGB(246, 236, 214),
	parchmentMid = Color3.fromRGB(234, 219, 190),
	parchmentDark = Color3.fromRGB(214, 194, 158),
	ink = Color3.fromRGB(62, 43, 30),
	inkSoft = Color3.fromRGB(110, 86, 64),
	-- text on wood
	text = Color3.fromRGB(250, 241, 224),
	textDim = Color3.fromRGB(206, 188, 160),
	textFaint = Color3.fromRGB(150, 130, 106),
	-- brass / gold trim
	gold = Color3.fromRGB(222, 178, 88),
	goldBright = Color3.fromRGB(252, 218, 128),
	goldDark = Color3.fromRGB(148, 106, 46),
	brassStroke = Color3.fromRGB(176, 132, 64),
	-- states
	green = Color3.fromRGB(110, 170, 76),
	greenDark = Color3.fromRGB(62, 112, 46),
	red = Color3.fromRGB(204, 78, 62),
	redDark = Color3.fromRGB(130, 40, 32),
	blue = Color3.fromRGB(86, 146, 206),
	blueDark = Color3.fromRGB(42, 82, 128),
	shadow = Color3.fromRGB(12, 8, 6),
	white = Color3.fromRGB(255, 252, 244),
}

local function family(name: string): string
	return "rbxasset://fonts/families/" .. name .. ".json"
end

Theme.Fonts = {
	heading = Font.new(family("Merriweather"), Enum.FontWeight.Bold),
	headingHeavy = Font.new(family("Merriweather"), Enum.FontWeight.Heavy),
	body = Font.new(family("BuilderSans"), Enum.FontWeight.Medium),
	bodyBold = Font.new(family("BuilderSans"), Enum.FontWeight.Bold),
	bodyHeavy = Font.new(family("BuilderSans"), Enum.FontWeight.ExtraBold),
	number = Font.new(family("Montserrat"), Enum.FontWeight.Bold),
	numberHeavy = Font.new(family("Montserrat"), Enum.FontWeight.ExtraBold),
}

Theme.Radius = {
	small = 8,
	medium = 12,
	large = 14,
	pill = 999,
}

-- Button styles: top colour, bottom colour, stroke, text colour.
Theme.ButtonStyles = {
	primary = {
		top = Color3.fromRGB(250, 206, 104),
		bottom = Color3.fromRGB(206, 146, 52),
		stroke = Color3.fromRGB(122, 80, 28),
		text = Color3.fromRGB(64, 38, 14),
	},
	success = {
		top = Color3.fromRGB(140, 200, 96),
		bottom = Color3.fromRGB(78, 140, 56),
		stroke = Color3.fromRGB(40, 82, 30),
		text = Color3.fromRGB(250, 252, 240),
	},
	danger = {
		top = Color3.fromRGB(226, 104, 84),
		bottom = Color3.fromRGB(168, 56, 42),
		stroke = Color3.fromRGB(96, 30, 22),
		text = Color3.fromRGB(255, 244, 236),
	},
	wood = {
		top = Color3.fromRGB(118, 86, 58),
		bottom = Color3.fromRGB(74, 54, 38),
		stroke = Color3.fromRGB(160, 120, 70),
		text = Color3.fromRGB(250, 238, 216),
	},
	blue = {
		top = Color3.fromRGB(110, 170, 226),
		bottom = Color3.fromRGB(56, 108, 170),
		stroke = Color3.fromRGB(30, 60, 100),
		text = Color3.fromRGB(246, 250, 255),
	},
	disabled = {
		top = Color3.fromRGB(150, 140, 126),
		bottom = Color3.fromRGB(110, 102, 92),
		stroke = Color3.fromRGB(80, 72, 64),
		text = Color3.fromRGB(226, 218, 206),
	},
}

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
	s.Color = color or Theme.Colors.brassStroke
	s.Thickness = thickness or 1.5
	s.Transparency = transparency or 0
	s.LineJoinMode = Enum.LineJoinMode.Round
	s.ApplyStrokeMode = if onBorder == false then Enum.ApplyStrokeMode.Contextual else Enum.ApplyStrokeMode.Border
	s.Parent = parent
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

-- Soft drop shadow: layered dark frames behind `target` (siblings with lower
-- ZIndex). They follow the target's size and position because they are
-- placed inside the same holder; call this on a holder's child.
function Theme.shadow(holder: Instance, radius: number?, strength: number?, offsetY: number?)
	local r = radius or Theme.Radius.medium
	local k = strength or 1
	local oy = offsetY or 6
	local layers = {
		{ grow = 14, transparency = 1 - 0.10 * k },
		{ grow = 8, transparency = 1 - 0.14 * k },
		{ grow = 3, transparency = 1 - 0.22 * k },
	}
	local frames = {}
	for i, layer in layers do
		local f = Instance.new("Frame")
		f.Name = "Shadow" .. i
		f.AnchorPoint = Vector2.new(0.5, 0.5)
		f.Position = UDim2.new(0.5, 0, 0.5, oy)
		f.Size = UDim2.new(1, layer.grow, 1, layer.grow)
		f.BackgroundColor3 = Theme.Colors.shadow
		f.BackgroundTransparency = layer.transparency
		f.BorderSizePixel = 0
		f.ZIndex = 0
		Theme.corner(f, r + layer.grow / 2)
		f.Parent = holder
		table.insert(frames, f)
	end
	return frames
end

-- Fine dark-wood panel styling (gradient, brass stroke, inner highlight line).
function Theme.woodPanel(frame: GuiObject, radius: number?)
	frame.BackgroundColor3 = Color3.new(1, 1, 1)
	frame.BackgroundTransparency = 0
	frame.BorderSizePixel = 0
	Theme.corner(frame, radius or Theme.Radius.large)
	Theme.gradientSeq(frame, {
		{ 0, Theme.Colors.woodLight },
		{ 0.08, Theme.Colors.wood },
		{ 1, Theme.Colors.woodDark },
	}, 90)
	Theme.stroke(frame, Theme.Colors.brassStroke, 2, 0.15)
end

-- Parchment card styling.
function Theme.parchmentPanel(frame: GuiObject, radius: number?)
	frame.BackgroundColor3 = Color3.new(1, 1, 1)
	frame.BackgroundTransparency = 0
	frame.BorderSizePixel = 0
	Theme.corner(frame, radius or Theme.Radius.medium)
	Theme.gradientSeq(frame, {
		{ 0, Theme.Colors.parchment },
		{ 0.6, Theme.Colors.parchmentMid },
		{ 1, Theme.Colors.parchmentDark },
	}, 90)
end

function Theme.tween(inst: Instance, time: number, props: { [string]: any }, style: Enum.EasingStyle?, direction: Enum.EasingDirection?): Tween
	local tween = TweenService:Create(inst, TweenInfo.new(time, style or Enum.EasingStyle.Quad, direction or Enum.EasingDirection.Out), props)
	tween:Play()
	return tween
end

-- Lightens (amount > 0) or darkens (amount < 0) a colour.
function Theme.shade(color: Color3, amount: number): Color3
	if amount >= 0 then
		return color:Lerp(Color3.new(1, 1, 1), amount)
	end
	return color:Lerp(Color3.new(0, 0, 0), -amount)
end

return Theme
