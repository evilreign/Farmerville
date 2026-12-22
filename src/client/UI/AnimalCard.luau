-- An owned animal in the inventory, and the details shown while hovering over it.
--   AnimalCard.create(record, opts) -> Frame, api { set(record) }
--     opts: group, Parent, onPlace(uid)?, onHover(record, card)?, onLeave(card)?
--   AnimalCard.tooltip(parent) -> { show(record, card), hide(card?) }
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local ItemCard = require(script.Parent.ItemCard)
local Viewport = require(script.Parent.Viewport)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)

local AnimalCard = {}

-- Badge colours by size class (AnimalInfo.SIZE_CLASSES): background, text.
local CLASS_COLORS: { [string]: { Color3 } } = {
	Big = { Color3.fromRGB(44, 110, 176), Color3.new(1, 1, 1) },
	Huge = { Color3.fromRGB(124, 62, 176), Color3.new(1, 1, 1) },
	Gigantic = { Color3.fromRGB(255, 205, 80), Color3.fromRGB(52, 30, 8) },
}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

function AnimalCard.create(record: AnimalInfo.AnimalRecord, opts: { [string]: any })
	local current = record
	local holder, body = C.panel({
		Name = "Animal_" .. record.uid,
		Size = UDim2.fromOffset(ItemCard.INVENTORY_CARD.X, ItemCard.INVENTORY_CARD.Y),
		style = "card",
		radius = Theme.Radius.medium,
		shadowStrength = 0.7,
		shadowOffset = 3,
	})
	local border = body:FindFirstChildOfClass("UIStroke")
	if border then
		border.Color = Colors.leaf
		border.Thickness = 2.5
		border.Transparency = 0
	end
	Theme.padding(body, 7)
	Theme.list(body, Enum.FillDirection.Vertical, 4, Enum.HorizontalAlignment.Center)

	local area = C.frame({
		Name = "PreviewArea",
		Size = UDim2.new(1, 0, 0, if opts.onPlace then 112 else 152),
		LayoutOrder = 1,
		ClipsDescendants = true,
		Parent = body,
	})
	Theme.corner(area, Theme.Radius.medium)
	Viewport.backdrop(area, Colors.leaf)
	Viewport.create(area, function()
		return Animals.build(record.variant)
	end, { group = opts.group, ZIndex = 2, yaw = 55, pitch = 12 })
	C.pill(AnimalInfo.sizeText(record.size), Colors.white, Colors.text, {
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -5, 0, 5),
		ZIndex = 3,
		textSize = 15,
		transparency = 0.05,
		stroke = Colors.line,
		Parent = area,
	})
	local class = AnimalInfo.sizeClass(record.size)
	if class then
		local colors = CLASS_COLORS[class.id] or CLASS_COLORS.Big
		C.pill(string.upper(class.name), colors[1], colors[2], {
			Name = "SizeClass",
			AnchorPoint = Vector2.new(0, 1),
			Position = UDim2.new(0, 5, 1, -5),
			ZIndex = 3,
			textSize = 14,
			Parent = area,
		})
	end
	local nameLabel = C.label({
		Name = "AnimalName",
		Text = record.name,
		FontFace = Fonts.heading,
		TextSize = 15,
		TextTruncate = Enum.TextTruncate.AtEnd,
		TextYAlignment = Enum.TextYAlignment.Top,
		Size = UDim2.new(1, 0, 0, 38),
		LayoutOrder = 2,
		Parent = body,
	})
	C.label({
		Name = "Kind",
		Text = AnimalInfo.label(record.variant), -- the badge says how big
		FontFace = Fonts.bodyBold,
		TextSize = 14,
		TextColor3 = Colors.textDim,
		Size = UDim2.new(1, 0, 0, 18),
		LayoutOrder = 3,
		Parent = body,
	})
	if opts.onPlace then
		C.button({
			Name = "Place",
			text = "Place",
			style = "primary",
			Size = UDim2.new(1, 0, 0, 36),
			textSize = 16,
			LayoutOrder = 4,
			Parent = body,
			onClick = function()
				opts.onPlace(record.uid)
			end,
		})
	end

	holder.MouseEnter:Connect(function()
		if opts.onHover then
			opts.onHover(current, holder)
		end
	end)
	holder.MouseLeave:Connect(function()
		if opts.onLeave then
			opts.onLeave(holder)
		end
	end)
	holder.Parent = opts.Parent

	local api = {}
	function api.set(rec: AnimalInfo.AnimalRecord)
		current = rec
		nameLabel.Text = rec.name
	end
	return holder, api
end

local TOOLTIP_SIZE = Vector2.new(250, 152)

function AnimalCard.tooltip(parent: Frame)
	local tip, body = C.panel({
		Name = "AnimalTooltip",
		Size = UDim2.fromOffset(TOOLTIP_SIZE.X, TOOLTIP_SIZE.Y),
		style = "card",
		radius = Theme.Radius.medium,
		ZIndex = 20,
		active = false, -- never takes the hover away from the card under it
		Parent = parent,
	})
	tip.Visible = false
	Theme.padding(body, 12, 14, 12, 14)
	Theme.list(body, Enum.FillDirection.Vertical, 6)
	local title = C.label({
		Name = "Title",
		Text = "",
		FontFace = Fonts.heading,
		TextSize = 18,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		LayoutOrder = 1,
		Parent = body,
	})
	local function row(name: string, order: number): TextLabel
		local line = C.frame({ Name = name, Size = UDim2.new(1, 0, 0, 24), LayoutOrder = order, Parent = body })
		C.label({ Name = "Label", Text = name, TextColor3 = Colors.textDim, Size = UDim2.fromScale(0.6, 1), Parent = line })
		return C.label({
			Name = "Value",
			Text = "",
			FontFace = Fonts.bodyHeavy,
			TextXAlignment = Enum.TextXAlignment.Right,
			Position = UDim2.fromScale(0.4, 0),
			Size = UDim2.fromScale(0.6, 1),
			Parent = line,
		})
	end
	local size = row("Size", 2)
	local space = row("Space needed", 3)
	local product = row("Produces", 4)

	local shownFor: Frame? = nil
	local api = {}
	function api.show(record: AnimalInfo.AnimalRecord, card: Frame)
		local needs = AnimalInfo.derive(record.variant, record.size)
		title.Text = record.name
		local class = AnimalInfo.sizeClass(record.size)
		size.Text = AnimalInfo.sizeText(record.size) .. (if class then " (" .. class.name .. ")" else "")
		space.Text = Util.round1(needs.space)
		product.Text = needs.product
		-- Beside the card, on whichever side has room. Absolute positions are
		-- in screen pixels; offsets inside the window are before its UIScale.
		local scale = card.AbsoluteSize.X / card.Size.X.Offset
		local at = (card.AbsolutePosition - parent.AbsolutePosition) / scale
		local cardSize = card.AbsoluteSize / scale
		local area = parent.AbsoluteSize / scale
		local x = at.X + cardSize.X + 8
		if x + TOOLTIP_SIZE.X > area.X then
			x = at.X - TOOLTIP_SIZE.X - 8
		end
		tip.Position = UDim2.fromOffset(x, math.clamp(at.Y + 20, 0, math.max(area.Y - TOOLTIP_SIZE.Y, 0)))
		tip.Visible = true
		shownFor = card
	end
	-- With a card, hides only if the details shown are that card's: moving
	-- from one card to the next can report the enter before the leave.
	function api.hide(card: Frame?)
		if card == nil or card == shownFor then
			tip.Visible = false
			shownFor = nil
		end
	end
	return api
end

return AnimalCard
