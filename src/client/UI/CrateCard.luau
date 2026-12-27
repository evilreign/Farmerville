-- A crate that isn't opened yet, in the inventory.
--   CrateCard.create(crate, opts) -> Frame, api { setCount(n), setHeld(on) }
--     crate: Catalog.CRATES;  opts: group, count, Parent, onOpen(id), onHold(id)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local ItemCard = require(script.Parent.ItemCard)
local Viewport = require(script.Parent.Viewport)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Models = require(Shared.Models)

local CrateCard = {}

function CrateCard.create(crate: Catalog.Crate, opts: { [string]: any })
	local holder, body = C.panel({
		Name = "Crate_" .. crate.id,
		Size = UDim2.fromOffset(ItemCard.INVENTORY_CARD.X, ItemCard.INVENTORY_CARD.Y),
		style = "paper",
		radius = 10,
		shadowStrength = 0.7,
		shadowOffset = 3,
	})
	local border = body:FindFirstChildOfClass("UIStroke")
	if border then
		border.Color = crate.color
		border.Thickness = 2.5
		border.Transparency = 0
	end
	Theme.padding(body, 7)
	Theme.list(body, Enum.FillDirection.Vertical, 4, Enum.HorizontalAlignment.Center)

	local area = C.frame({ Name = "PreviewArea", Size = UDim2.new(1, 0, 0, 134), LayoutOrder = 1, ClipsDescendants = true, Parent = body })
	Theme.corner(area, Theme.Radius.medium)
	Viewport.backdrop(area, crate.color)
	Viewport.create(area, function()
		return Models.buildCrate(crate.id)
	end, { group = opts.group, ZIndex = 2, yaw = 28, pitch = 18 })
	local countPill = C.woodPill("x0", {
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -5, 0, 5),
		ZIndex = 3,
		textSize = 15,
		Parent = area,
	})
	local countText = countPill:FindFirstChild("Text") :: TextLabel
	C.label({
		Name = "CrateName",
		Text = crate.name,
		FontFace = Theme.Fonts.western,
		TextColor3 = Theme.Colors.woodText,
		TextSize = 15,
		TextYAlignment = Enum.TextYAlignment.Top,
		Size = UDim2.new(1, 0, 0, 38),
		LayoutOrder = 2,
		Parent = body,
	})
	local row = C.frame({ Name = "Buttons", Size = UDim2.new(1, 0, 0, 36), LayoutOrder = 3, Parent = body })
	C.button({
		Name = "Open",
		text = "Open",
		style = "gold",
		Size = UDim2.new(0.5, -3, 1, 0),
		textSize = 16,
		Parent = row,
		onClick = function()
			opts.onOpen(crate.id)
		end,
	})
	local _, hold = C.button({
		Name = "Hold",
		text = "Hold",
		style = "woodOn",
		Size = UDim2.new(0.5, -3, 1, 0),
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		textSize = 16,
		Parent = row,
		onClick = function()
			opts.onHold(crate.id)
		end,
	})

	local api = {}
	function api.setCount(n: number)
		countText.Text = "x" .. Util.compact(n)
	end
	function api.setHeld(on: boolean)
		hold.setText(if on then "Put away" else "Hold")
		hold.setStyle(if on then "wood" else "woodOn")
	end
	api.setCount(opts.count or 0)
	holder.Parent = opts.Parent
	return holder, api
end

return CrateCard
