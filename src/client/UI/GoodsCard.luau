-- Something an animal gave, in the inventory's Goods tab.
--   GoodsCard.create(key, opts) -> Frame, api { setCount(n), setHeld(on) }
--     key: Shared/Config/Goods.luau;  opts: group, count, Parent, onHold(key)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local AnimalCard = require(script.Parent.AnimalCard)
local ItemCard = require(script.Parent.ItemCard)
local Viewport = require(script.Parent.Viewport)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Finishes = require(Shared.Config.Finishes)
local Goods = require(Shared.Config.Goods)
local Good = require(Shared.Models.Good)

local GoodsCard = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

function GoodsCard.create(key: string, opts: { [string]: any })
	local good, class, finishId = Goods.parse(key)
	assert(good, "no such good: " .. key)
	local finish = Finishes.get(finishId)
	local classColors = if class then AnimalCard.CLASS_COLORS[class] else nil
	local accent = if finish then finish.color elseif classColors then classColors[1] else Colors.leaf
	local holder, body = C.panel({
		Name = "Good_" .. key,
		Size = UDim2.fromOffset(ItemCard.INVENTORY_CARD.X, ItemCard.INVENTORY_CARD.Y),
		style = "card",
		radius = Theme.Radius.medium,
		shadowStrength = 0.7,
		shadowOffset = 3,
	})
	local border = body:FindFirstChildOfClass("UIStroke")
	if border then
		border.Color = accent
		border.Thickness = 2.5
		border.Transparency = 0
	end
	Theme.padding(body, 7)
	Theme.list(body, Enum.FillDirection.Vertical, 4, Enum.HorizontalAlignment.Center)

	local area = C.frame({ Name = "PreviewArea", Size = UDim2.new(1, 0, 0, 134), LayoutOrder = 1, ClipsDescendants = true, Parent = body })
	Theme.corner(area, Theme.Radius.medium)
	Viewport.backdrop(area, accent)
	Viewport.create(area, function()
		return Good.build(Goods.key(good.id, nil, finishId)) -- the same picture at every size; the badge tells them apart
	end, { group = opts.group, ZIndex = 2, yaw = 24, pitch = 16 })
	local countPill = C.pill("x0", Colors.white, Colors.text, {
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -5, 0, 5),
		ZIndex = 3,
		textSize = 15,
		transparency = 0.05,
		stroke = Colors.line,
		Parent = area,
	})
	local countText = countPill:FindFirstChild("Text") :: TextLabel
	AnimalCard.badges(area, class, finishId)
	C.label({
		Name = "GoodName",
		Text = Goods.label(key),
		FontFace = Fonts.heading,
		TextSize = 15,
		TextYAlignment = Enum.TextYAlignment.Top,
		Size = UDim2.new(1, 0, 0, 38),
		LayoutOrder = 2,
		Parent = body,
	})
	local _, hold = C.button({
		Name = "Hold",
		text = "Hold",
		style = "primary",
		Size = UDim2.new(1, 0, 0, 36),
		textSize = 16,
		LayoutOrder = 3,
		Parent = body,
		onClick = function()
			opts.onHold(key)
		end,
	})

	local api = {}
	function api.setCount(n: number)
		countText.Text = "x" .. Util.compact(n)
	end
	function api.setHeld(on: boolean)
		hold.setText(if on then "Put away" else "Hold")
		hold.setStyle(if on then "neutral" else "primary")
	end
	api.setCount(opts.count or 0)
	holder.Parent = opts.Parent
	return holder, api
end

return GoodsCard
