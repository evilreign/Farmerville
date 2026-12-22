-- The one text bubble: a rounded box that is always exactly as big as its text.
-- Use it for every message, hint and tooltip instead of a frame of a fixed size.
--   local bubble = Bubble.create({ Parent = root, text = "Hello", kind = "success" })
--   bubble.frame        the bubble; position it, or show and hide it
--   bubble.setText(text)   bubble.setKind(kind)
--
-- opts: text, kind ("plain" | "info" | "success" | "error", default "plain"),
--   icon (true shows the kind's round badge), maxWidth (default 440; longer
--   text wraps), textSize (default 17), richText, align (TextXAlignment),
--   and Name, Position, AnchorPoint, LayoutOrder, ZIndex, Visible, Parent.
--
-- For an ordinary message to the player, don't build one: call
-- Notifications.show(message, kind), or Net.notify(player, message, kind) on
-- the server. Those already appear in this bubble.
local TextService = game:GetService("TextService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)

local Bubble = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

export type Bubble = {
	frame: Frame,
	label: TextLabel,
	setText: (string) -> (),
	setKind: (string) -> (),
}

local KINDS: { [string]: { accent: Color3, soft: Color3, icon: string } } = {
	plain = { accent = Colors.textDim, soft = Colors.line, icon = "" },
	info = { accent = Colors.skyDark, soft = Colors.sky, icon = "i" },
	success = { accent = Colors.leafDark, soft = Colors.leaf, icon = "+" },
	error = { accent = Colors.coralDark, soft = Colors.coral, icon = "!" },
}

local MAX_WIDTH = 440

function Bubble.create(opts: { [string]: any }): Bubble
	local maxWidth = opts.maxWidth or MAX_WIDTH
	local frame = C.frame({
		Name = opts.Name or "Bubble",
		AutomaticSize = Enum.AutomaticSize.XY,
		Size = UDim2.new(),
		Position = opts.Position or UDim2.new(),
		AnchorPoint = opts.AnchorPoint or Vector2.zero,
		LayoutOrder = opts.LayoutOrder or 0,
		ZIndex = opts.ZIndex or 1,
		Visible = opts.Visible ~= false,
		BackgroundTransparency = 0.04,
		BackgroundColor3 = Color3.new(1, 1, 1),
	})
	Theme.corner(frame, 16)
	local gradient = Theme.gradient(frame, Colors.panelTop, Colors.panelTop)
	local stroke = Theme.stroke(frame, Colors.line, 1.5, 0.1)
	Theme.padding(frame, 8, 14, 8, if opts.icon then 10 else 14)
	Theme.list(frame, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)

	local badge: Frame? = nil
	local badgeText: TextLabel? = nil
	if opts.icon then
		local b = C.frame({ Name = "Badge", Size = UDim2.fromOffset(28, 28), BackgroundTransparency = 0, LayoutOrder = 1, Parent = frame })
		Theme.corner(b, 999)
		badge = b
		badgeText = C.label({
			Name = "Icon",
			FontFace = Fonts.numberHeavy,
			TextSize = 18,
			TextColor3 = Colors.white,
			TextXAlignment = Enum.TextXAlignment.Center,
			Size = UDim2.fromScale(1, 1),
			Parent = b,
		})
	end

	local label = C.label({
		Name = "Text",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = opts.textSize or 17,
		TextColor3 = Colors.text,
		TextXAlignment = opts.align or Enum.TextXAlignment.Left,
		RichText = opts.richText == true,
		AutomaticSize = Enum.AutomaticSize.XY,
		Size = UDim2.new(),
		LayoutOrder = 2,
		Parent = frame,
	})
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(maxWidth, math.huge)
	limit.Parent = label

	local api = { frame = frame, label = label } :: any

	-- Automatic size fits a single line by itself. Text that wraps keeps the
	-- full maximum width, though, so pull the limit in to its longest line.
	local latest = 0
	function api.setText(text: string)
		if label.Text == text then
			return
		end
		label.Text = text
		limit.MaxSize = Vector2.new(maxWidth, math.huge)
		latest += 1
		local mine = latest
		task.spawn(function()
			local params = Instance.new("GetTextBoundsParams")
			params.Text = text
			params.Font = label.FontFace
			params.Size = label.TextSize
			params.RichText = label.RichText
			params.Width = maxWidth
			local ok, bounds = pcall(function()
				return TextService:GetTextBoundsAsync(params)
			end)
			if ok and mine == latest then
				-- a little spare, because UI scaling rounds letter widths
				limit.MaxSize = Vector2.new(math.min(math.ceil(bounds.X * 1.01) + 2, maxWidth), math.huge)
			end
		end)
	end

	function api.setKind(kind: string)
		local style = KINDS[kind] or KINDS.plain
		gradient.Color = ColorSequence.new(Colors.panelTop, Theme.tint(style.soft, 0.88))
		stroke.Color = style.soft
		if badge and badgeText then
			badge.BackgroundColor3 = style.accent
			badgeText.Text = style.icon
		end
	end

	api.setKind(opts.kind or "plain")
	api.setText(tostring(opts.text or ""))
	frame.Parent = opts.Parent
	return api :: Bubble
end

return Bubble
