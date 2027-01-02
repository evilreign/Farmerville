-- Reusable UI building blocks in the Farmerville style.
local TextService = game:GetService("TextService")

local Art = require(script.Parent.Art)
local Theme = require(script.Parent.Theme)
local Context = require(script.Parent.Parent.Context)
local Util = require(script.Parent.Parent.Util)

local Shared = game:GetService("ReplicatedStorage"):FindFirstChild("Shared") or game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Rarity = require(Shared.Config.Rarity)
local UIArt = require(Shared.Config.UIArt)

local C = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

---------------------------------------------------------------------------
-- Generic creator
---------------------------------------------------------------------------
function C.make(className: string, props: { [string]: any }?, children: { Instance }?): any
	local inst = Instance.new(className :: any)
	local parent = nil
	if props then
		for k, v in props do
			if k == "Parent" then
				parent = v
			else
				(inst :: any)[k] = v
			end
		end
	end
	if children then
		for _, child in children do
			child.Parent = inst
		end
	end
	if parent then
		inst.Parent = parent
	end
	return inst
end

function C.frame(props: { [string]: any }?): Frame
	local p = props or {}
	if p.BackgroundTransparency == nil then
		p.BackgroundTransparency = 1
	end
	if p.BorderSizePixel == nil then
		p.BorderSizePixel = 0
	end
	return C.make("Frame", p)
end

function C.label(props: { [string]: any }): TextLabel
	local p = props
	p.BackgroundTransparency = p.BackgroundTransparency or 1
	p.BorderSizePixel = 0
	p.FontFace = p.FontFace or Fonts.body
	p.TextColor3 = p.TextColor3 or Colors.text
	p.TextSize = p.TextSize or Theme.TextSize.body
	p.TextWrapped = if p.TextWrapped == nil then true else p.TextWrapped
	p.TextXAlignment = p.TextXAlignment or Enum.TextXAlignment.Left
	p.TextYAlignment = p.TextYAlignment or Enum.TextYAlignment.Center
	p.Size = p.Size or UDim2.new(1, 0, 0, (p.TextSize :: number) + 6)
	return C.make("TextLabel", p)
end

---------------------------------------------------------------------------
-- Scaled screens: every ScreenGui gets a root frame whose UIScale keeps the
-- layout at roughly 1280 x 760 "virtual" pixels on any device.
---------------------------------------------------------------------------
local scaledRoots: { { root: Frame, scale: UIScale, destroyed: boolean } } = {}
C.currentScale = 1

local function computeScale(viewport: Vector2): number
	if viewport.X <= 1 or viewport.Y <= 1 then
		return 1
	end
	return math.clamp(math.min(viewport.X / 1280, viewport.Y / 760), 0.55, 1.25)
end

local function applyScale(s: number)
	C.currentScale = s
	for i = #scaledRoots, 1, -1 do
		local entry = scaledRoots[i]
		if entry.root.Parent then
			entry.scale.Scale = s
			entry.root.Size = UDim2.fromScale(1 / s, 1 / s)
		elseif not entry.root:IsDescendantOf(game) and entry.destroyed then
			table.remove(scaledRoots, i)
		end
	end
end

local cameraConn: RBXScriptConnection? = nil
local function watchCamera()
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	if cameraConn then
		cameraConn:Disconnect()
	end
	local function update()
		local ok, size = pcall(function()
			return camera.ViewportSize
		end)
		if ok and typeof(size) == "Vector2" then
			applyScale(computeScale(size))
		end
	end
	cameraConn = camera:GetPropertyChangedSignal("ViewportSize"):Connect(update)
	update()
end

local watching = false
function C.screen(name: string, displayOrder: number, fullScreen: boolean?): (ScreenGui, Frame)
	if not watching then
		watching = true
		watchCamera()
		workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watchCamera)
	end
	local gui = Instance.new("ScreenGui")
	gui.Name = name
	gui.ResetOnSpawn = false
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.DisplayOrder = displayOrder
	if fullScreen then
		gui.IgnoreGuiInset = true
	else
		gui.IgnoreGuiInset = false
		gui.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
	end
	local root = C.frame({
		Name = "Root",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1 / C.currentScale, 1 / C.currentScale),
		Parent = gui,
	})
	local scale = Instance.new("UIScale")
	scale.Scale = C.currentScale
	scale.Parent = root
	local entry = { root = root, scale = scale, destroyed = false }
	table.insert(scaledRoots, entry)
	gui.Destroying:Connect(function()
		entry.destroyed = true
	end)
	gui.Parent = Context.playerGui
	return gui, root
end

-- While `parent` is on screen the mouse is free, also zoomed in to first person
-- (and with Shift Lock on), where Roblox otherwise holds it in the middle and no
-- button can be clicked. Holding the right mouse button still turns the camera.
-- `parent` must not have a layout: this is a see-through dot in its middle.
function C.freeMouse(parent: Instance)
	local dot = Instance.new("TextButton")
	dot.Name = "FreeMouse"
	dot.Text = ""
	dot.AutoButtonColor = false
	dot.Selectable = false
	dot.Active = false
	dot.Modal = true
	dot.BackgroundTransparency = 1
	dot.AnchorPoint = Vector2.new(0.5, 0.5)
	dot.Position = UDim2.fromScale(0.5, 0.5)
	dot.Size = UDim2.fromOffset(1, 1)
	dot.ZIndex = 0
	dot.Parent = parent
end

---------------------------------------------------------------------------
-- Panels
---------------------------------------------------------------------------
local FRAME_SCALE = 0.6 -- of a small board's frame
C.PANEL_EDGE = Art.BEAM * FRAME_SCALE + 13 -- from the edge of a small board to what is on its paper
C.PANEL_SIGN = 18 -- how far its sign sticks out over the top
local SIGN_HEIGHT = 48

-- A small menu for beside the game: a sheet of paper in a wooden frame, with a sign over
-- its top edge and a close button on the corner. The large one, for a window, is C.board.
local function boardBack(holder: Frame, body: Frame, opts: { [string]: any }): TextLabel?
	-- The pictures go straight on the holder. In a frame of their own they would make a
	-- holder with AutomaticSize take all the height there is, not that of the body.
	if not Art.board(holder, FRAME_SCALE) then
		Theme.woodSign(C.frame({ Name = "Back", Size = UDim2.fromScale(1, 1), ZIndex = 0, Parent = holder }), Theme.Radius.medium)
	end
	local beam = Art.BEAM * FRAME_SCALE - 2
	local place = { Name = "Paper", Position = UDim2.fromOffset(beam, beam), Size = UDim2.new(1, -beam * 2, 1, -beam * 2), ZIndex = 0 }
	local paper = Art.back(holder, UIArt.Kit.Paper, 0.3)
	if paper then
		for key, value in place do
			(paper :: any)[key] = value
		end
	else
		Theme.paper(C.frame({ Name = "Paper", Position = place.Position, Size = place.Size, ZIndex = 0, Parent = holder }), 8)
	end
	Theme.padding(body, if opts.sign then SIGN_HEIGHT - C.PANEL_SIGN + 9 else C.PANEL_EDGE, C.PANEL_EDGE, C.PANEL_EDGE, C.PANEL_EDGE)
	if opts.onClose then
		local close = C.closeButton(holder, opts.onClose, true)
		close.Size = UDim2.fromOffset(36, 36)
		close.AnchorPoint = Vector2.new(1, 0)
		close.Position = UDim2.new(1, 6, 0, -10)
		close.ZIndex = 5
	end
	if not opts.sign then
		return nil
	end
	local plate = C.frame({ Name = "Sign", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, -C.PANEL_SIGN), Size = UDim2.new(1, -76, 0, SIGN_HEIGHT), ZIndex = 4, Parent = holder })
	Theme.shadow(plate, 12, 0.8, 4)
	local wood = C.frame({ Name = "Wood", Size = UDim2.fromScale(1, 1), Parent = plate })
	if not Art.back(wood, UIArt.Kit.Sign, SIGN_HEIGHT / UIArt.Kit.Sign.size.Y) then
		Theme.woodSign(wood, 12)
	end
	-- As high as the label, and smaller for a long name. (A UITextSizeConstraint counts in pixels
	-- of the screen, not of the scaled menu: on a phone it would cut the name off.)
	local title = C.label({ Name = "Title", Text = opts.sign, FontFace = Fonts.western, TextScaled = true, TextColor3 = Colors.woodText, TextXAlignment = Enum.TextXAlignment.Center, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 32, 0.5, 0), Size = UDim2.new(1, -64, 0, (opts.signTextSize or 23) + 2), ZIndex = 2, Parent = wood })
	return title
end

-- Returns (holder, body). The holder carries the soft shadow; put content in body.
-- style: "paper", "board", "card" or the plain light panel. A "board" already has its padding,
-- takes sign = "Title" and onClose = fn, and returns the sign's label as well.
function C.panel(opts: { [string]: any }): (Frame, Frame, TextLabel?)
	local holder = C.frame({
		Name = opts.Name or "Panel",
		Size = opts.Size or UDim2.fromOffset(300, 200),
		Position = opts.Position or UDim2.new(),
		AnchorPoint = opts.AnchorPoint or Vector2.zero,
		AutomaticSize = opts.AutomaticSize or Enum.AutomaticSize.None,
		LayoutOrder = opts.LayoutOrder or 0,
		ZIndex = opts.ZIndex or 1,
		Parent = opts.Parent,
	})
	local radius = opts.radius or Theme.Radius.large
	if opts.shadow ~= false then
		Theme.shadow(holder, radius, opts.shadowStrength or 1, opts.shadowOffset or 6)
	end
	local body = C.frame({
		Name = "Body",
		Size = UDim2.fromScale(1, 1),
		AutomaticSize = opts.AutomaticSize or Enum.AutomaticSize.None,
		ZIndex = 1,
		-- Active so clicks on the panel never fall through to the world or the dim layer
		Active = opts.active ~= false,
		Parent = holder,
	})
	local title: TextLabel? = nil
	if opts.style == "board" then
		title = boardBack(holder, body, opts)
	elseif opts.style == "paper" then
		Theme.paper(body, radius)
	elseif opts.style == "parchment" or opts.style == "card" then
		Theme.cardPanel(body, radius)
		Theme.stroke(body, Colors.line, 1.5, 0)
	else
		Theme.frostedPanel(body, radius)
	end
	return holder, body, title
end

-- An inset area (a soft grey-green well), used inside frosted panels.
function C.inset(props: { [string]: any }): Frame
	local radius = props.radius
	props.radius = nil
	local f = C.frame(props)
	f.BackgroundColor3 = Colors.inset
	f.BackgroundTransparency = 0
	Theme.corner(f, radius or Theme.Radius.medium)
	Theme.stroke(f, Colors.line, 1, 0.2)
	return f
end

---------------------------------------------------------------------------
-- Buttons
---------------------------------------------------------------------------
export type ButtonApi = {
	button: TextButton,
	setEnabled: (boolean) -> (),
	setText: (string) -> (),
	setStyle: (string) -> (),
	setBusy: (boolean) -> (),
	enabled: boolean,
}

local NORMAL = Color3.fromRGB(246, 246, 246)
local HOVER = Color3.fromRGB(255, 255, 255)
local PRESSED = Color3.fromRGB(220, 220, 220)

-- opts: text, style, size, position, anchor, textSize, font, onClick, parent, layoutOrder, radius,
-- art (the Blender button pictures, for the styles gold, danger, wood and disabled),
-- planks (a groove across the middle of a wood button, for one without words there)
function C.button(opts: { [string]: any }): (TextButton, ButtonApi)
	local styleName = opts.style or "primary"
	local btn = C.make("TextButton", {
		Name = opts.Name or "Button",
		AutoButtonColor = false,
		BackgroundColor3 = NORMAL,
		BorderSizePixel = 0,
		Size = opts.Size or UDim2.fromOffset(140, 44),
		Position = opts.Position or UDim2.new(),
		AnchorPoint = opts.AnchorPoint or Vector2.zero,
		LayoutOrder = opts.LayoutOrder or 0,
		Text = opts.text or "",
		FontFace = opts.font or Fonts.bodyHeavy,
		TextSize = math.max(opts.textSize or 18, Theme.TextSize.label),
		TextWrapped = true,
		TextColor3 = Theme.ButtonText,
		RichText = opts.richText == true,
		ZIndex = opts.ZIndex or 1,
		Selectable = true,
	})
	Theme.corner(btn, opts.radius or Theme.Radius.small + 2)
	local gradient = Theme.gradient(btn, Color3.new(1, 1, 1), Color3.new(1, 1, 1))
	local stroke = Theme.stroke(btn, Color3.new(0, 0, 0), 1.5, 0.1)
	-- a thin inner shine line on the top edge
	local shine = C.frame({
		Name = "Shine",
		BackgroundTransparency = 0.6,
		BackgroundColor3 = Color3.new(1, 1, 1),
		Size = UDim2.new(1, -14, 0, 2),
		Position = UDim2.fromOffset(7, 2),
		ZIndex = btn.ZIndex,
		Parent = btn,
	})
	Theme.corner(shine, 2)
	local scale = Instance.new("UIScale")
	scale.Parent = btn

	local api = { button = btn, enabled = true } :: any
	local currentStyle = styleName
	local face: ((style: string) -> ())? = nil
	local function paint()
		local shown = if api.enabled then currentStyle else "disabled"
		local s = Theme.ButtonStyles[shown] or Theme.ButtonStyles.primary
		if face then
			face(shown)
		end
		gradient.Color = (if opts.planks then s.planks else s.sign) or ColorSequence.new(s.top, s.bottom)
		stroke.Color = s.stroke
		stroke.Thickness = s.thickness or 1.5
	end
	function api.setEnabled(on: boolean)
		api.enabled = on
		btn.Active = on
		paint()
	end
	function api.setText(text: string)
		btn.Text = text
	end
	function api.setStyle(name: string)
		currentStyle = name
		paint()
	end
	local busyText: string? = nil
	function api.setBusy(busy: boolean)
		if busy then
			busyText = btn.Text
			btn.Text = "..."
			api.setEnabled(false)
		else
			if busyText then
				btn.Text = busyText
				busyText = nil
			end
			api.setEnabled(true)
		end
	end
	if opts.art then
		face = Art.buttonFace(btn)
	end
	if face then
		btn.BackgroundTransparency = 1
		stroke.Enabled = false
		shine.Visible = false
	end
	paint()

	btn.MouseEnter:Connect(function()
		if api.enabled then
			Theme.tween(btn, 0.12, { BackgroundColor3 = HOVER })
			Theme.tween(scale, 0.12, { Scale = 1.03 })
		end
	end)
	btn.MouseLeave:Connect(function()
		Theme.tween(btn, 0.15, { BackgroundColor3 = NORMAL })
		Theme.tween(scale, 0.15, { Scale = 1 })
	end)
	btn.MouseButton1Down:Connect(function()
		if api.enabled then
			btn.BackgroundColor3 = PRESSED
			Theme.tween(scale, 0.06, { Scale = 0.95 })
		end
	end)
	btn.MouseButton1Up:Connect(function()
		Theme.tween(btn, 0.12, { BackgroundColor3 = NORMAL })
		Theme.tween(scale, 0.12, { Scale = 1 }, Enum.EasingStyle.Back)
	end)
	if opts.onClick then
		btn.Activated:Connect(function()
			if api.enabled then
				opts.onClick()
			end
		end)
	end
	btn.Parent = opts.Parent
	return btn, api :: ButtonApi
end

-- A round close (X) button for window corners, with a thick black X drawn on
-- top instead of the letter when `thick` is set.
function C.closeButton(parent: Instance, onClick: () -> (), thick: boolean?): TextButton
	local btn, _ = C.button({
		Name = "Close",
		text = if thick then "" else "X",
		style = "danger",
		Size = UDim2.fromOffset(40, 40),
		textSize = 18,
		radius = 999,
		onClick = onClick,
		Parent = parent,
	})
	if thick then
		for _, angle in { 45, -45 } do
			local bar = C.frame({
				Name = "XBar",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5, 0.5),
				Size = UDim2.fromScale(0.68, 0.17),
				Rotation = angle,
				BackgroundTransparency = 0,
				BackgroundColor3 = Color3.new(0, 0, 0),
				ZIndex = 2,
				Parent = btn,
			})
			Theme.corner(bar, 999)
		end
	end
	return btn
end

---------------------------------------------------------------------------
-- Coins & prices
---------------------------------------------------------------------------
-- A drawn gold coin (no image assets): rim, face, inner ring and a shine.
function C.coin(size: number, props: { [string]: any }?): Frame
	local coin = C.frame({
		Name = "Coin",
		Size = UDim2.fromOffset(size, size),
		BackgroundTransparency = 0,
		BackgroundColor3 = Color3.new(1, 1, 1),
	})
	if props then
		for k, v in props do
			(coin :: any)[k] = v
		end
	end
	Theme.corner(coin, 999)
	Theme.gradient(coin, Color3.fromRGB(255, 226, 120), Color3.fromRGB(196, 132, 36), 120)
	Theme.stroke(coin, Color3.fromRGB(176, 120, 24), math.max(1, size / 14), 0)
	local face = C.frame({
		Name = "Face",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.62, 0.62),
		BackgroundTransparency = 0,
		BackgroundColor3 = Color3.new(1, 1, 1),
		ZIndex = coin.ZIndex,
		Parent = coin,
	})
	Theme.corner(face, 999)
	Theme.gradient(face, Color3.fromRGB(214, 150, 46), Color3.fromRGB(255, 220, 110), 120)
	Theme.stroke(face, Color3.fromRGB(196, 140, 40), math.max(1, size / 20), 0.2)
	local shine = C.frame({
		Name = "Shine",
		Position = UDim2.fromScale(0.2, 0.14),
		Size = UDim2.fromScale(0.26, 0.16),
		BackgroundTransparency = 0.35,
		BackgroundColor3 = Color3.new(1, 1, 1),
		Rotation = -30,
		ZIndex = coin.ZIndex,
		Parent = coin,
	})
	Theme.corner(shine, 999)
	return coin
end

export type PriceApi = { frame: Frame, set: (number, boolean?) -> () }

-- A coin + amount row. set(amount, affordable). opts.compactFrom: from this amount on it
-- reads "50M", for places too narrow for the whole number.
function C.price(amount: number, opts: { [string]: any }?): (Frame, PriceApi)
	local o = opts or {}
	local textSize = o.textSize or 18
	local row = C.frame({
		Name = "Price",
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, textSize + 6),
		LayoutOrder = o.LayoutOrder or 0,
		Position = o.Position or UDim2.new(),
		AnchorPoint = o.AnchorPoint or Vector2.zero,
	})
	Theme.list(row, Enum.FillDirection.Horizontal, 5, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local coin = C.coin(textSize + 2)
	coin.LayoutOrder = 1
	coin.Parent = row
	local color = o.color or Colors.text
	local function written(n: number): string
		return if o.compactFrom and n >= o.compactFrom then Util.compact(n) else Util.commas(n)
	end
	local text = C.label({
		Name = "Amount",
		Text = written(amount),
		FontFace = Fonts.number,
		TextSize = textSize,
		TextColor3 = color,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, textSize + 4),
		TextWrapped = false,
		LayoutOrder = 2,
		Parent = row,
	})
	local api = {
		frame = row,
		set = function(n: number, affordable: boolean?)
			text.Text = written(n)
			text.TextColor3 = if affordable == false then Colors.coralDeep else color
		end,
	}
	row.Parent = o.Parent
	return row, api
end

---------------------------------------------------------------------------
-- Pills, rarity tags, dividers
---------------------------------------------------------------------------
-- opts.tight: a smaller margin around the text, for a badge on a picture.
function C.pill(text: string, bg: Color3, fg: Color3, opts: { [string]: any }?): Frame
	local o = opts or {}
	local textSize = math.max(o.textSize or 14, Theme.TextSize.label)
	local pill = C.frame({
		Name = o.Name or "Pill",
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, textSize + if o.tight then 6 else 10),
		BackgroundTransparency = o.transparency or 0,
		BackgroundColor3 = bg,
		LayoutOrder = o.LayoutOrder or 0,
		Position = o.Position or UDim2.new(),
		AnchorPoint = o.AnchorPoint or Vector2.zero,
		ZIndex = o.ZIndex or 1,
	})
	if o.wood then
		Theme.woodSign(pill, 999)
	else
		Theme.corner(pill, 999)
	end
	local margin = if o.tight then 7 else 10
	Theme.padding(pill, 0, margin, 0, margin)
	if o.stroke and not o.wood then
		Theme.stroke(pill, o.stroke, 1.5, 0)
	end
	C.label({
		Name = "Text",
		Text = text,
		FontFace = if o.wood then Fonts.western else Fonts.bodyHeavy,
		TextSize = textSize,
		TextColor3 = fg,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Center,
		ZIndex = pill.ZIndex,
		Parent = pill,
	})
	pill.Parent = o.Parent
	return pill
end

-- The red number for things that weren't looked at yet, over a corner of a button. Its middle is
-- at opts.Position. Returns set(n); 0 hides it.
function C.countBadge(parent: Instance, opts: { [string]: any }): (number) -> ()
	local badge = C.pill("", Colors.coralDark, Theme.Colors.white, {
		Name = "NewCount",
		textSize = opts.textSize or 16,
		tight = true,
		stroke = Theme.Colors.white,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = opts.Position,
		ZIndex = opts.ZIndex or 5,
		Parent = parent,
	})
	local round = Instance.new("UISizeConstraint")
	round.MinSize = Vector2.new(badge.Size.Y.Offset, 0) -- a circle around one digit
	round.Parent = badge
	Theme.list(badge, Enum.FillDirection.Horizontal, 0, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local text = badge:FindFirstChild("Text") :: TextLabel
	local function set(n: number)
		badge.Visible = n > 0
		text.Text = if n > 99 then "99+" else tostring(n)
	end
	set(0)
	return set
end

-- "New" on the top edge of a card that wasn't looked at yet.
function C.newTag(holder: GuiObject)
	if not holder:FindFirstChild("NewTag") then
		C.pill("New", Colors.coralDark, Theme.Colors.white, {
			Name = "NewTag",
			textSize = 15,
			tight = true,
			stroke = Theme.Colors.white,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.new(0.5, 0, 0, 3),
			ZIndex = 5,
			Parent = holder,
		})
	end
end

-- Gives a pill whose words stay the same the measured width of its text, and passes that
-- width on. Until then, or when measuring fails, it keeps its automatic width.
function C.fitPill(pill: Frame, onWidth: ((number) -> ())?)
	local label = pill:FindFirstChild("Text") :: TextLabel
	local padding = pill:FindFirstChildOfClass("UIPadding") :: UIPadding
	task.spawn(function()
		local params = Instance.new("GetTextBoundsParams")
		params.Text = label.Text
		params.Font = label.FontFace
		params.Size = label.TextSize
		params.Width = 10000
		local ok, bounds = pcall(function()
			return TextService:GetTextBoundsAsync(params)
		end)
		if not ok then
			return
		end
		-- a little spare, because UI scaling rounds letter widths
		local width = math.ceil(bounds.X * 1.01) + 1 + padding.PaddingLeft.Offset + padding.PaddingRight.Offset
		pill.AutomaticSize = Enum.AutomaticSize.None
		pill.Size = UDim2.fromOffset(width, pill.Size.Y.Offset)
		label.AutomaticSize = Enum.AutomaticSize.None
		label.Size = UDim2.fromScale(1, 1)
		if onWidth then
			onWidth(width)
		end
	end)
end

-- Readable rarity badge: a light tint of the rarity colour, a rarity-coloured
-- border and a darkened rarity colour for the text (>= 4.5:1).
function C.rarityColors(rarityName: string?): (Color3, Color3, Color3)
	local info = Rarity.get(rarityName or "Common")
	local bg = Theme.tint(info.color, 0.8)
	local fg = Theme.readableOn(Theme.shade(info.color, -0.35), bg, 4.8)
	local border = Theme.shade(info.color, -0.08)
	return bg, fg, border
end

-- Text colour for a rarity name written directly on a light panel.
function C.rarityTextColor(rarityName: string?, background: Color3?): Color3
	local info = Rarity.get(rarityName or "Common")
	return Theme.readableOn(Theme.shade(info.color, -0.35), background or Colors.panel, 4.8)
end

function C.rarityPill(rarityName: string?, opts: { [string]: any }?): Frame
	local info = Rarity.get(rarityName or "Common")
	local o = opts or {}
	local bg, fg, border = C.rarityColors(info.name)
	o.stroke = border
	return C.pill(string.upper(info.name), bg, fg, o)
end

function C.divider(props: { [string]: any }?): Frame
	local p = props or {}
	p.BackgroundTransparency = p.BackgroundTransparency or 0.2
	p.BackgroundColor3 = p.BackgroundColor3 or Colors.lineStrong
	p.Size = p.Size or UDim2.new(1, 0, 0, 1)
	local f = C.frame(p)
	f.BackgroundTransparency = p.BackgroundTransparency
	local g = Instance.new("UIGradient")
	g.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.2, 0),
		NumberSequenceKeypoint.new(0.8, 0),
		NumberSequenceKeypoint.new(1, 1),
	})
	g.Parent = f
	return f
end

---------------------------------------------------------------------------
-- Scrolling area with a slim soft scrollbar
---------------------------------------------------------------------------
function C.scroll(props: { [string]: any }): ScrollingFrame
	local p = props
	p.BackgroundTransparency = p.BackgroundTransparency or 1
	p.BorderSizePixel = 0
	p.ScrollBarThickness = p.ScrollBarThickness or 8
	p.ScrollBarImageColor3 = p.ScrollBarImageColor3 or Colors.textFaint
	p.ScrollBarImageTransparency = p.ScrollBarImageTransparency or 0.45
	p.CanvasSize = p.CanvasSize or UDim2.new()
	p.AutomaticCanvasSize = p.AutomaticCanvasSize or Enum.AutomaticSize.Y
	p.ScrollingDirection = p.ScrollingDirection or Enum.ScrollingDirection.Y
	p.VerticalScrollBarInset = Enum.ScrollBarInset.ScrollBar
	p.ElasticBehavior = Enum.ElasticBehavior.WhenScrollable
	return C.make("ScrollingFrame", p)
end

---------------------------------------------------------------------------
-- Tabs: a row of pill buttons, or wooden signs with opts.wood. Returns { select(name), buttons }
---------------------------------------------------------------------------
function C.tabs(parent: Instance, names: { string }, onSelect: (string) -> (), opts: { [string]: any }?)
	local o = opts or {}
	local row = C.frame({
		Name = "Tabs",
		Size = o.Size or UDim2.new(1, 0, 0, 40),
		Position = o.Position or UDim2.new(),
		LayoutOrder = o.LayoutOrder or 0,
		Parent = parent,
	})
	Theme.list(row, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local on, off = if o.wood then "woodOn" else "primary", if o.wood then "wood" else "neutral"
	local api = { buttons = {}, selected = nil :: string? }
	for i, name in names do
		local _, b = C.button({
			Name = "Tab_" .. name,
			text = name,
			style = off,
			font = if o.wood then Fonts.western else nil,
			textSize = if o.wood then 17 else 16,
			Size = UDim2.fromOffset(o.width or 150, if o.wood then 40 else 36),
			LayoutOrder = i,
			radius = if o.wood then nil else 999,
			Parent = row,
			onClick = function()
				api.select(name)
			end,
		})
		api.buttons[name] = b
	end
	function api.select(name: string)
		if api.selected == name then
			return
		end
		api.selected = name
		for n, b in api.buttons do
			b.setStyle(if n == name then on else off)
		end
		onSelect(name)
	end
	return api
end

---------------------------------------------------------------------------
-- A western menu: a plank board with a title sign over its top edge. For a window
-- with bare = true. Keep what is on it C.BOARD_EDGE from the sides.
---------------------------------------------------------------------------
C.BOARD_EDGE = 38
local SIGN = Vector2.new(400, 76)

-- The picture of a thing, or its emoji until the picture is uploaded. x is its middle.
function C.icon(parent: Instance, picture: UIArt.Picture, emoji: string, x: number, size: number)
	if not Art.icon(parent, picture, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0, x, 0.5, 0), Size = UDim2.fromOffset(size, size) }) then
		C.label({ Name = "Icon", Text = emoji, TextSize = size * 0.65, TextXAlignment = Enum.TextXAlignment.Center, TextWrapped = false, Position = UDim2.fromOffset(x - size / 2, 0), Size = UDim2.new(0, size, 1, 0), Parent = parent })
	end
end

-- opts: title, onClose, icon (a UIArt picture) with emoji, signWidth
-- Returns the board and the label under the sign, for a line of text.
function C.board(parent: Instance, opts: { [string]: any }): (Frame, TextLabel)
	local board = C.frame({ Name = "Board", Size = UDim2.fromScale(1, 1), Parent = parent })
	if not Art.board(board) then
		Theme.woodWall(board, Theme.Radius.large)
	end
	local close = C.closeButton(board, opts.onClose, true)
	close.AnchorPoint = Vector2.new(1, 0)
	close.Position = UDim2.new(1, -34, 0, 32)
	close.ZIndex = 5

	local width = opts.signWidth or SIGN.X
	local plate = C.frame({ Name = "Sign", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, -24), Size = UDim2.fromOffset(width, SIGN.Y), ZIndex = 4, Parent = board })
	Theme.shadow(plate, 14, 1, 5)
	local wood = C.frame({ Name = "Wood", Size = UDim2.fromScale(1, 1), Parent = plate })
	if not Art.back(wood, UIArt.Kit.Sign, SIGN.Y / UIArt.Kit.Sign.size.Y) then
		Theme.woodSign(wood, 14)
	end
	-- The icon and the title sit in the middle together.
	local row = C.frame({ Name = "Title", Size = UDim2.fromScale(1, 1), Parent = wood })
	Theme.list(row, Enum.FillDirection.Horizontal, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	if opts.icon then
		C.icon(C.frame({ Name = "IconHolder", Size = UDim2.new(0, 62, 1, 0), LayoutOrder = 1, Parent = row }), opts.icon, opts.emoji or "", 31, 62)
	end
	C.label({ Name = "Text", Text = string.upper(opts.title), FontFace = Fonts.western, TextSize = 36, TextColor3 = Colors.woodText, TextWrapped = false, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromScale(0, 1), LayoutOrder = 2, Parent = row })

	local under = C.label({ Name = "Under", Text = "", FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodText, TextXAlignment = Enum.TextXAlignment.Center, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 55), Size = UDim2.fromOffset(width + 40, 24), Parent = board })
	return board, under
end

---------------------------------------------------------------------------
-- Pieces of the upgrade panels (on paper cards)
---------------------------------------------------------------------------
-- A label on the left and a value on the right. Returns the value label.
function C.statRow(parent: Instance, label: string, layoutOrder: number): TextLabel
	local row = C.frame({ Name = label, Size = UDim2.new(1, 0, 0, 24), LayoutOrder = layoutOrder, Parent = parent })
	C.label({
		Text = label,
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.woodTextDim,
		Size = UDim2.new(0.55, 0, 1, 0),
		TextWrapped = false,
		Parent = row,
	})
	local value = C.label({
		Name = "Value",
		Text = "",
		FontFace = Fonts.number,
		TextSize = 16,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Right,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.new(0.45, 0, 1, 0),
		TextWrapped = false,
		Parent = row,
	})
	return value
end

function C.sectionTitle(parent: Instance, text: string, layoutOrder: number)
	C.label({
		Text = text,
		FontFace = Fonts.western,
		TextSize = 22,
		TextColor3 = Colors.woodText,
		Size = UDim2.new(1, 0, 0, 28),
		LayoutOrder = layoutOrder,
		Parent = parent,
	})
end

-- Row of pips showing tier progress. Returns set(filled).
function C.pips(parent: Instance, count: number, layoutOrder: number)
	local row = C.frame({ Name = "Pips", Size = UDim2.new(1, 0, 0, 14), LayoutOrder = layoutOrder, Parent = parent })
	-- More than eighteen would be slivers on a phone, so they stand in two thinner rows.
	local rows = if count > 18 then 2 else 1
	local across = math.ceil(count / rows)
	if rows == 1 then
		Theme.list(row, Enum.FillDirection.Horizontal, 4, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	end
	local list = {}
	for i = 1, count do
		local pip = C.frame({
			Name = "Pip" .. i,
			Size = UDim2.new(1 / across, -4, 0, if rows == 1 then 10 else 5),
			Position = UDim2.new(((i - 1) % across) / across, 0, 0, (i - 1) // across * 9), -- the list places a single row
			BackgroundTransparency = 0,
			BackgroundColor3 = Colors.paperInset,
			LayoutOrder = i,
			Parent = row,
		})
		Theme.corner(pip, 999)
		Theme.stroke(pip, Colors.paperEdge, 1, 0)
		list[i] = pip
	end
	return function(filled: number)
		for i, pip in list do
			pip.BackgroundColor3 = if i <= filled then Colors.leaf else Colors.paperInset
		end
	end
end

---------------------------------------------------------------------------
-- Segmented selector (e.g. quantity 1 / 10 / 25). Returns { value, set }
---------------------------------------------------------------------------
function C.segmented(parent: Instance, values: { number }, onChange: (number) -> (), opts: { [string]: any }?)
	local o = opts or {}
	local row = C.frame({
		Name = "Segmented",
		Size = o.Size or UDim2.new(1, 0, 0, 28),
		LayoutOrder = o.LayoutOrder or 0,
		Parent = parent,
	})
	local gap = if o.wood then 8 else 4 -- wood has a thicker edge
	Theme.list(row, Enum.FillDirection.Horizontal, gap, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local on, off = if o.wood then "woodOn" else "primary", if o.wood then "wood" else "neutral"
	local api = { value = values[1], buttons = {} }
	local width = 1 / #values
	for i, v in values do
		local _, b = C.button({
			Name = "Q" .. v,
			text = (o.prefix or "x") .. tostring(v),
			style = off,
			textSize = 15,
			Size = UDim2.new(width, -gap, 1, 0),
			LayoutOrder = i,
			radius = 999,
			Parent = row,
			onClick = function()
				api.set(v)
			end,
		})
		api.buttons[v] = b
	end
	function api.set(v: number)
		api.value = v
		for value, b in api.buttons do
			b.setStyle(if value == v then on else off)
		end
		onChange(v)
	end
	for value, b in api.buttons do
		b.setStyle(if value == api.value then on else off)
	end
	return api
end

-- A small radial-ish glow made of stacked circles (no images needed).
function C.glow(parent: Instance, color: Color3, props: { [string]: any }?): Frame
	local holder = C.frame({
		Name = "Glow",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		ZIndex = 1,
	})
	if props then
		for k, v in props do
			(holder :: any)[k] = v
		end
	end
	for i, t in { 0.9, 0.84, 0.76, 0.68 } do
		local s = 1 - (i - 1) * 0.2
		local ring = C.frame({
			Name = "Ring" .. i,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromScale(s, s),
			BackgroundTransparency = t,
			BackgroundColor3 = color,
			ZIndex = holder.ZIndex,
			Parent = holder,
		})
		Theme.corner(ring, 999)
		local ar = Instance.new("UIAspectRatioConstraint")
		ar.Parent = ring
	end
	holder.Parent = parent
	return holder
end

-- Makes a preview frame a wooden shelf: a wall washed in `color` (the rarity), a
-- plank for the goods to stand on, and a frame around it.
function C.shelf(area: Frame, color: Color3)
	Theme.corner(area, 6)
	Theme.stroke(area, Theme.shade(color, -0.25), 2, 0)
	local wall = C.frame({ Name = "Wall", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 0, BackgroundColor3 = Colors.white, Parent = area })
	Theme.corner(wall, 6)
	Theme.gradient(wall, Theme.tint(color, 0.45), Theme.tint(color, 0.85))
	local plank = C.frame({ Name = "Shelf", Position = UDim2.fromScale(0, 0.78), Size = UDim2.fromScale(1, 0.22), Parent = area })
	Theme.woodSign(plank, 0)
	-- its front edge, in shadow
	C.frame({ Name = "Front", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 7), BackgroundTransparency = 0.35, BackgroundColor3 = Colors.woodEdge, Parent = plank })
end

-- A small wooden sign that fits its text, for the HUD.
function C.woodPill(text: string, props: { [string]: any }?): Frame
	local o = props or {}
	o.wood = true
	return C.pill(text, Colors.white, Colors.woodText, o)
end

-- A small key-cap hint ("B", "K") for HUD buttons on keyboards.
function C.keyHint(key: string, props: { [string]: any }?): Frame
	local o = props or {}
	o.textSize = o.textSize or 14
	o.stroke = o.stroke or Colors.woodEdge
	return C.pill(key, Color3.fromRGB(255, 244, 218), Colors.woodText, o)
end

return C
