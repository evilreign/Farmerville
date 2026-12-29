-- An owned animal in the inventory, and the details shown while hovering over it.
--   AnimalCard.create(record, opts) -> Frame, api { set(record) }
--     opts: group, Parent, onPlace(uid)?, onRename(record)?, onRelease(record)?, onHover(record, card)?, onLeave(card)?
--   AnimalCard.rarityColor(variant) -> Color3   what is behind its picture
--   AnimalCard.tooltip(parent) -> { show(record, card), hide(card?) }
--   AnimalCard.badges(area, "Big", "Gold")   the size and finish in a picture's bottom left corner
--   AnimalCard.finishBadge("Gold", opts) -> Frame   a shiny pill; opts are those of C.pill, and text
--   AnimalCard.sizeBadge("Big", opts) -> Frame   the size class in its colours; opts are those of C.pill
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Bubble = require(script.Parent.Bubble)
local ItemCard = require(script.Parent.ItemCard)
local AnimalPictureFit = require(script.Parent.AnimalPictureFit)
local Viewport = require(script.Parent.Viewport)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Catalog = require(Shared.Config.Catalog)
local Feed = require(Shared.Config.Feed)
local Finishes = require(Shared.Config.Finishes)
local Orders = require(Shared.Config.Orders)
local Rarity = require(Shared.Config.Rarity)
local Animals = require(Shared.Animals)
local WildOdds = require(Shared.WildOdds)

local AnimalCard = {}

-- Badge colours by size class (AnimalInfo.SIZE_CLASSES): background, text.
AnimalCard.CLASS_COLORS = {
	Big = { Color3.fromRGB(44, 110, 176), Color3.new(1, 1, 1) },
	Huge = { Color3.fromRGB(124, 62, 176), Color3.new(1, 1, 1) },
	Gigantic = { Color3.fromRGB(255, 205, 80), Color3.fromRGB(52, 30, 8) },
} :: { [string]: { Color3 } }
local Colors = Theme.Colors
local Fonts = Theme.Fonts

function AnimalCard.rarityColor(variant: string): Color3
	return Rarity.get(Feed.rarityOfSpecies(AnimalInfo.speciesOf(variant))).color
end

-- A gleam runs across it, so that a gold badge can't pass for a Gigantic one.
function AnimalCard.finishBadge(finishId: string, opts: { [string]: any }?): Frame
	local finish = Finishes.get(finishId) :: Finishes.Finish
	local o: { [string]: any } = table.clone(opts or {})
	o.Name = o.Name or "Finish"
	o.stroke = finish.ink
	local pill = C.pill(o.text or string.upper(finish.name), Colors.white, finish.ink, o)
	Theme.gradientSeq(pill, {
		{ 0, finish.color },
		{ 0.38, Theme.tint(finish.color, 0.15) },
		{ 0.5, Colors.white },
		{ 0.62, Theme.tint(finish.color, 0.15) },
		{ 1, Theme.shade(finish.color, -0.12) },
	}, 20)
	C.fitPill(pill, o.onWidth)
	return pill
end

function AnimalCard.sizeBadge(classId: string, opts: { [string]: any }?): Frame
	local colors = AnimalCard.CLASS_COLORS[classId] or AnimalCard.CLASS_COLORS.Big
	local o: { [string]: any } = table.clone(opts or {})
	o.Name = o.Name or "SizeClass"
	local pill = C.pill(string.upper(classId), colors[1], colors[2], o)
	C.fitPill(pill, o.onWidth)
	return pill
end

-- onWidth(width) hears the width of each badge once its text is measured.
function AnimalCard.badges(area: Instance, classId: string?, finishId: string?, onWidth: ((number) -> ())?)
	local corner = C.frame({
		Name = "Badges",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 5, 1, -5),
		Size = UDim2.new(1, -10, 0, 54),
		ZIndex = 3,
		Parent = area,
	})
	Theme.list(corner, Enum.FillDirection.Vertical, 4, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Bottom)
	if Finishes.get(finishId) then
		AnimalCard.finishBadge(finishId :: string, { textSize = 14, tight = true, onWidth = onWidth, ZIndex = 3, LayoutOrder = 1, Parent = corner })
	end
	if classId then
		AnimalCard.sizeBadge(classId, { textSize = 14, tight = true, onWidth = onWidth, ZIndex = 3, LayoutOrder = 2, Parent = corner })
	end
end

function AnimalCard.create(record: AnimalInfo.AnimalRecord, opts: { [string]: any })
	local current = record
	local finish = Finishes.get(record.finish)
	local species = AnimalInfo.speciesOf(record.variant)
	local rarity = AnimalCard.rarityColor(record.variant)
	local cardSize = if opts.onRelease then ItemCard.ANIMAL_CARD else ItemCard.INVENTORY_CARD
	local holder, body = C.panel({
		Name = "Animal_" .. record.uid,
		Size = UDim2.fromOffset(cardSize.X, cardSize.Y),
		style = "paper",
		radius = 10,
		shadowStrength = 0.7,
		shadowOffset = 3,
	})
	local border = body:FindFirstChildOfClass("UIStroke")
	if border then
		border.Color = if finish then finish.color else rarity
		border.Thickness = 2.5
		border.Transparency = 0
	end
	Theme.padding(body, 7)
	Theme.list(body, Enum.FillDirection.Vertical, 4, Enum.HorizontalAlignment.Center)

	local area = C.frame({
		Name = "PreviewArea",
		Size = UDim2.new(1, 0, 0, 124),
		LayoutOrder = 1,
		ClipsDescendants = true,
		Parent = body,
	})
	Theme.corner(area, Theme.Radius.medium)
	Viewport.backdrop(area, rarity)
	Viewport.create(area, function()
		return Animals.build(record.variant, nil, record.finish)
	end, { group = opts.group, ZIndex = 2, yaw = 55, pitch = 12, zoom = AnimalPictureFit[species] or 1 })
	C.rarityPill(Feed.rarityOfSpecies(species), { Position = UDim2.fromOffset(5, 5), ZIndex = 3, textSize = 14, Parent = area })
	AnimalCard.badges(area, nil, record.finish)
	local nameLabel = C.label({
		Name = "AnimalName",
		Text = record.name,
		FontFace = Fonts.western,
		TextColor3 = Colors.woodText,
		TextScaled = true, -- a long name shrinks
		Size = UDim2.new(1, 0, 0, 20),
		LayoutOrder = 2,
		Parent = body,
	})
	local largest = Instance.new("UITextSizeConstraint")
	largest.MaxTextSize = 16
	largest.Parent = nameLabel
	local class = AnimalInfo.sizeClass(record.size)
	-- The odds count its rarity, size class and finish, like the sign in a chase (OddsSign).
	for i, line in {
		{ "Size", (if class then class.name .. ", " else "") .. AnimalInfo.sizeText(record.size) },
		{ "Odds", WildOdds.text(WildOdds.chance(record.variant, record.size, record.finish)) },
	} do
		C.label({
			Name = line[1],
			Text = string.format("<font color=\"%s\">%s:</font> %s", Theme.hex(Colors.woodTextDim), line[1], line[2]),
			RichText = true,
			FontFace = Fonts.bodyBold,
			TextSize = 15,
			TextColor3 = Colors.woodText,
			TextWrapped = false,
			Size = UDim2.new(1, 0, 0, 18),
			LayoutOrder = 2 + i,
			Parent = body,
		})
	end
	local actions = C.frame({ Name = "Actions", Size = UDim2.new(1, 0, 0, 34), LayoutOrder = 5, Parent = body })
	Theme.list(actions, Enum.FillDirection.Horizontal, 6)
	local buttonSize = if opts.onPlace and opts.onRename then UDim2.new(0.5, -3, 1, 0) else UDim2.fromScale(1, 1)
	if opts.onPlace then
		C.button({
			Name = "Place",
			text = "Place",
			style = "woodOn",
			Size = buttonSize,
			textSize = 16,
			LayoutOrder = 1,
			Parent = actions,
			onClick = function()
				opts.onPlace(record.uid)
			end,
		})
	end
	if opts.onRename then
		C.button({
			Name = "Rename",
			text = "Rename",
			style = "wood",
			Size = buttonSize,
			textSize = 16,
			LayoutOrder = 2,
			Parent = actions,
			onClick = function()
				opts.onRename(current)
			end,
		})
	end

	if opts.onRelease then
		C.button({
			Name = "Release",
			text = "Release",
			style = "wood",
			Size = UDim2.new(1, 0, 0, 30),
			textSize = 16,
			LayoutOrder = 6,
			Parent = body,
			onClick = function()
				opts.onRelease(current)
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

-- Room to leave for the tooltip when choosing which side of the card it goes.
local TOOLTIP_ROOM = Vector2.new(300, 208)

-- Players choose animal names, so they can't be allowed to act as rich text.
local function plain(text: string): string
	return (string.gsub(string.gsub(string.gsub(text, "&", "&amp;"), "<", "&lt;"), ">", "&gt;"))
end

-- Where the details stand: beside the card, on the side with room for them, or over or under
-- it when neither side has any (an upright phone). at, size: of the card. All in the parent's own
-- offsets. Returns the anchor and the position.
function AnimalCard.tooltipSpot(at: Vector2, size: Vector2, area: Vector2): (Vector2, Vector2)
	local room = TOOLTIP_ROOM
	local y = math.clamp(at.Y + 20, 0, math.max(area.Y - room.Y, 0))
	if at.X + size.X + 8 + room.X <= area.X then
		return Vector2.zero, Vector2.new(at.X + size.X + 8, y)
	elseif at.X - 8 - room.X >= 0 then
		return Vector2.new(1, 0), Vector2.new(at.X - 8, y)
	end
	local x = math.clamp(at.X + size.X / 2 - room.X / 2, 0, math.max(area.X - room.X, 0))
	if at.Y + size.Y + 8 + room.Y <= area.Y or at.Y - 8 < room.Y then
		return Vector2.zero, Vector2.new(x, math.clamp(at.Y + size.Y + 8, 0, math.max(area.Y - room.Y, 0)))
	end
	return Vector2.new(0, 1), Vector2.new(x, at.Y - 8)
end

function AnimalCard.tooltip(parent: Frame)
	-- Shows how much the window is scaled. A card can't: in a grid its own Size says nothing.
	local ruler = C.frame({ Name = "Ruler", Size = UDim2.fromOffset(100, 100), Parent = parent })
	local bubble = Bubble.create({
		Name = "AnimalTooltip",
		richText = true,
		maxWidth = TOOLTIP_ROOM.X - 28,
		ZIndex = 20,
		Visible = false,
		Parent = parent,
	})
	local tip = bubble.frame
	local faint = Theme.hex(Colors.woodTextDim)
	local function row(name: string, value: string): string
		return string.format("\n<font color=\"%s\">%s:</font> %s", faint, name, plain(value))
	end

	local shownFor: Frame? = nil
	local api = {}
	function api.show(record: AnimalInfo.AnimalRecord, card: Frame)
		local needs = AnimalInfo.derive(record.variant, record.size)
		local class = AnimalInfo.sizeClass(record.size)
		local finish = Finishes.get(record.finish)
		bubble.setText(
			string.format("<font size=\"19\">%s</font>", plain(record.name))
				.. row("Kind", AnimalInfo.label(record.variant, nil, record.finish))
				.. row("Size", AnimalInfo.sizeText(record.size) .. (if class then " (" .. class.name .. ")" else ""))
				.. (if finish then row("Finish", string.format("%s (items worth up to %sx)", finish.name, tostring(Orders.timesOf(if class then class.id else nil, finish.id)))) else "")
				.. row("Space needed", Util.sqFt(needs.space))
				.. row("Fence needed", Catalog.fenceNeed(AnimalInfo.speciesOf(record.variant)))
				.. (if needs.product then row("Produces", needs.product) else "")
		)
		-- Absolute positions are in screen pixels; offsets inside the window are before its UIScale.
		local scale = ruler.AbsoluteSize.X / 100
		if scale <= 0 then
			return -- not on the screen yet
		end
		local anchor, spot = AnimalCard.tooltipSpot((card.AbsolutePosition - parent.AbsolutePosition) / scale, card.AbsoluteSize / scale, parent.AbsoluteSize / scale)
		tip.AnchorPoint = anchor
		tip.Position = UDim2.fromOffset(spot.X, spot.Y)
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
