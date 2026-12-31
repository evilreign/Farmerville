-- The Admin menu's Items page: coins, set to any amount or added to, and any thing in the game,
-- as many as you type (server AdminService, AdminSetCoins and AdminGiveItem). What there is comes
-- from the game's own lists, so new items are here by themselves. Only for AdminPanel.
--   AdminItems.build(page, list, turnTo) -> onShow      the same as AdminSpawn.build
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local ItemCard = require(script.Parent.ItemCard)
local Notifications = require(script.Parent.Notifications)
local Parts = require(script.Parent.AdminParts)
local Viewport = require(script.Parent.Viewport)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:WaitForChild("Shared")
local AdminGifts = require(Shared.Config.AdminGifts)
local Catalog = require(Shared.Config.Catalog)
local Goods = require(Shared.Config.Goods)
local Upgrades = require(Shared.Config.Upgrades)
local Gear = require(Shared.Models.Gear)
local Good = require(Shared.Models.Good)
local Models = require(Shared.Models)

local AdminItems = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local ROW = Parts.ROW
local PREVIEW = 104
local GROUP = "adminItems"
local SIZES = { "Normal", "Big", "Huge", "Gigantic" } -- of what an animal gives
local FINISHES = { "Ordinary", "Gold", "Diamond" }
local COUNTS = { 1, 10, 100, 1000 }
local CATEGORIES = {
	{ "Fence", "Fences" },
	{ "Water", "Water troughs" },
	{ "FoodTrough", "Food troughs" },
	{ "Food", "Animal feed" },
	{ "Landscaping", "Paths and garden" },
	{ "Decoration", "Decorations" },
}

-- "2500", "2,500" or "2.5k" -> 2500, up to `most`. Nil for anything else.
function AdminItems.readNumber(text: string, least: number, most: number): number?
	local n = Util.parseNumber(text)
	return n and math.clamp(n, least, most)
end

-- Everything there is. A row's id is "<kind>/<id>".
local function sections(): { Parts.Section }
	local out: { Parts.Section } = {}
	for _, category in CATEGORIES do
		local rows = {}
		for _, item in Catalog.byCategory(category[1]) do
			table.insert(rows, { id = "item/" .. item.id, name = item.name })
		end
		table.insert(out, { title = category[2], rows = rows })
	end
	local crates, goods = {}, {}
	for _, crate in Catalog.CRATES do
		table.insert(crates, { id = "crate/" .. crate.id, name = crate.name })
	end
	for _, good in Goods.LIST do
		table.insert(goods, { id = "good/" .. good.id, name = good.name })
	end
	table.insert(out, { title = "Crates", rows = crates })
	table.insert(out, { title = "From animals", rows = goods })
	for _, lineId in AdminGifts.GEAR do
		local line = Upgrades.BY_ID[lineId]
		local rows = {}
		for tier, info in line.tiers do
			table.insert(rows, { id = string.format("gear/%s:%d", lineId, tier), name = info.name })
		end
		table.insert(out, { title = line.title, rows = rows })
	end
	return out
end

function AdminItems.build(page: Frame, list: Frame, turnTo: (boolean) -> ()): () -> ()
	-- Coins
	local have = C.label({ Name = "Coins", Text = "", FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodText, Size = UDim2.new(1, 0, 0, 24), LayoutOrder = 1, Parent = page })
	local coinRow = Parts.line(page, 2, "CoinRow", ROW)
	local coinBox = Parts.textBox(coinRow, { Name = "CoinBox", Text = "", PlaceholderText = "Any amount, like 5000 or 2.5m", TextXAlignment = Enum.TextXAlignment.Center, Position = UDim2.fromOffset(2, 2), Size = UDim2.new(1, -4, 1, -4) })
	coinBox.TextSize = 16
	local coinApis: { any } = {}
	_, coinApis = Parts.choices(page, 3, "CoinButtons", { "Set coins", "Add coins" }, function(i)
		local coins = AdminItems.readNumber(coinBox.Text, 0, AdminGifts.MAX_COINS)
		if not coins then
			Notifications.show("Type an amount first, like 5000 or 2.5m.", "error")
			return
		end
		coinBox.Text = Util.commas(coins)
		for _, api in coinApis do
			api.setEnabled(false)
		end
		local result = Net.call("AdminSetCoins", { coins = coins, add = i == 2 })
		for _, api in coinApis do
			api.setEnabled(true)
		end
		if result.ok then
			Notifications.show(string.format("You have %s coins now.", Util.commas(result.coins)), "success")
		end
	end)
	local function showCoins()
		have.Text = "Coins: " .. Util.short(State.current.coins)
	end
	State.Changed:Connect(showCoins)
	showCoins()

	-- Things
	local kind, thing = "item", Catalog.ITEMS[1].id
	local size, finish, count = 1, 1, 1
	local shown: string? = nil -- in the preview
	local refresh: () -> ()

	local preview = Parts.line(page, 4, "PreviewArea", PREVIEW)
	preview.ClipsDescendants = true
	Theme.corner(preview, Theme.Radius.medium)
	Viewport.backdrop(preview, Colors.leaf)

	local _, itemApi = C.button({
		Name = "Item",
		text = "",
		style = "wood",
		art = true,
		textSize = 16,
		Size = UDim2.new(1, 0, 0, ROW),
		LayoutOrder = 5,
		Parent = page,
		onClick = function()
			turnTo(true)
		end,
	})
	local sizeRow, sizes = Parts.choices(page, 6, "Sizes", SIZES, function(i)
		size = i
		refresh()
	end, 14)
	local finishRow, finishes = Parts.choices(page, 7, "Finishes", FINISHES, function(i)
		finish = i
		refresh()
	end)
	local countRow = Parts.between(page, 8, "Count", "-", "+", function(by)
		count = math.clamp(count + by, 1, AdminGifts.MAX_COUNT)
		refresh()
	end)
	local countBox = Parts.textBox(countRow, { Name = "CountBox", Text = "", PlaceholderText = "How many?", TextXAlignment = Enum.TextXAlignment.Center, Position = UDim2.fromOffset(46, 2), Size = UDim2.new(1, -92, 1, -4) })
	local function readCount()
		count = AdminItems.readNumber(countBox.Text, 1, AdminGifts.MAX_COUNT) or count
		refresh()
	end
	countBox.FocusLost:Connect(readCount)
	local countTexts = {}
	for i, one in COUNTS do
		countTexts[i] = Util.commas(one)
	end
	local countsRow, counts = Parts.choices(page, 9, "Counts", countTexts, function(i)
		count = COUNTS[i]
		refresh()
	end)

	-- What the server is asked for, with the size and the finish.
	local function wanted(): string
		if kind ~= "good" then
			return thing
		end
		return Goods.key(thing, if size > 1 then SIZES[size] else nil, if finish > 1 then FINISHES[finish] else nil)
	end

	local function build(ofKind: string, id: string): Model?
		if ofKind == "item" then
			return ItemCard.buildPreview(id)
		elseif ofKind == "crate" then
			return Models.buildCrate(id)
		elseif ofKind == "good" then
			return Good.build(id)
		end
		local line, tier = AdminGifts.gear(id)
		return if line then Gear.build(line.id, tier) else nil
	end

	local giveApi: any
	_, giveApi = C.button({
		Name = "Give",
		text = "",
		style = "gold",
		art = true,
		font = Fonts.western,
		textSize = 19,
		Size = UDim2.new(1, 0, 0, ROW + 6),
		LayoutOrder = 10,
		Parent = page,
		onClick = function()
			readCount() -- a click here can come before the box has let go of what was typed
			local gear = kind == "gear"
			giveApi.setBusy(true)
			local ofKind, id = kind, wanted()
			local result = Net.call("AdminGiveItem", { kind = ofKind, id = id, count = if gear then 1 else count })
			giveApi.setBusy(false)
			if result.ok and gear then
				Notifications.show(string.format("You have the %s now.", result.name), "success")
			elseif result.ok then
				Notifications.item(result.name, result.count, function()
					return build(ofKind, id)
				end)
			end
		end,
	})

	function refresh()
		sizeRow.Visible = kind == "good"
		finishRow.Visible = kind == "good"
		countRow.Visible = kind ~= "gear"
		countsRow.Visible = kind ~= "gear"
		for i, api in sizes do
			api.setStyle(if i == size then "gold" else "wood")
		end
		for i, api in finishes do
			api.setStyle(if i == finish then "gold" else "wood")
		end
		for i, api in counts do
			api.setStyle(if COUNTS[i] == count then "gold" else "wood")
		end
		countBox.Text = Util.commas(count)
		giveApi.setText(if kind == "gear" then "Use this one" else "Give me")
		local id = wanted()
		itemApi.setText((AdminGifts.label(kind, id) or "?") .. " (change)")
		if shown ~= kind .. id then
			shown = kind .. id
			local old = preview:FindFirstChildOfClass("ViewportFrame")
			if old then
				old:Destroy()
			end
			local ofKind = kind
			Viewport.create(preview, function()
				return build(ofKind, id)
			end, { group = GROUP, ZIndex = 2, yaw = 28, pitch = 14 })
			Viewport.setGroupActive(GROUP, true)
		end
	end

	local filled = false
	return function()
		if filled then
			return
		end
		filled = true
		Parts.picker(list, sections(), "Nothing with that name.", function(id)
			kind, thing = string.match(id, "^(%a+)/(.+)$") :: any, string.match(id, "/(.+)$") :: any
			size, finish = 1, 1
			refresh()
		end, turnTo)
		refresh()
	end
end

return AdminItems
