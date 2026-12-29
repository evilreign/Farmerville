-- Selling animals at Hank's Trading Post (docs/ORDERS.md): your animals against the inside of the
-- bag, like the inventory. A click puts an X on one, another takes it off, and the button in the
-- corner sells all with an X, after asking once.
--   SellAnimals.open(anchor?, back)   back(): opens Hank's menu again
--   SellAnimals.sellable() -> { AnimalRecord }   those in the bag first, the newest first
--
-- server/Services/OrderService.luau decides, and pays Orders.animalPrice.
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Orders = require(Shared.Config.Orders)
local RidingRules = require(Shared.Riding)

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local AnimalCard = require(script.Parent.AnimalCard)
local AnimalPanel = require(script.Parent.AnimalPanel)
local BagBackground = require(script.Parent.BagBackground)
local ItemCard = require(script.Parent.ItemCard)
local Notifications = require(script.Parent.Notifications)
local Window = require(script.Parent.Window)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local SellAnimals = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local CENTER = Enum.TextXAlignment.Center

local INSET = 42 -- from the window's edge, clear of the leather rim
local TOP, FOOT = 54, 60 -- the title's row and the one with the Sell button
local TITLE_GOLD, TITLE_EDGE = Color3.fromRGB(255, 208, 84), Color3.fromRGB(44, 26, 12)
local CREAM = Color3.fromRGB(255, 240, 212)
local CROSS, CROSS_EDGE = Color3.fromRGB(214, 48, 40), Color3.fromRGB(255, 244, 226)
local LESS = 34 -- shorter cards on a phone on its side, so that the price is in view
local NAMED = 3 -- animals the question names, the dearest first

local function priceOf(rec: any): number
	local class = AnimalInfo.sizeClass(rec.size)
	return Orders.animalPrice(AnimalInfo.speciesOf(rec.variant), class and class.id, rec.finish)
end

function SellAnimals.sellable(): { any }
	local away: { [string]: boolean } = {}
	for _, model in AnimalPanel.animals() do
		if model:GetAttribute("Leashed") or model:GetAttribute("Loose") or model:GetAttribute(RidingRules.RIDER) ~= nil then
			away[model:GetAttribute("AnimalUid") :: string] = true
		end
	end
	local bag, farm = {}, {}
	for i = #State.current.animals, 1, -1 do
		local rec = State.current.animals[i]
		if not rec.placed then
			table.insert(bag, rec)
		elseif not rec.placed.loose and not away[rec.uid] then
			table.insert(farm, rec)
		end
	end
	return table.move(farm, 1, #farm, #bag + 1, bag)
end

-- The big X over a card, hidden until it is picked.
local function crossOver(card: Frame, middle: number): Frame
	local shade = C.frame({ Name = "Cross", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 0.55, BackgroundColor3 = TITLE_EDGE, ZIndex = 8, Visible = false, Parent = card })
	Theme.corner(shade, 10)
	for layer, look in { { 134, 32, CROSS_EDGE }, { 126, 22, CROSS } } do
		for _, angle in { 45, -45 } do
			local bar = C.frame({
				Name = "Bar",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.new(0.5, 0, 0, middle),
				Size = UDim2.fromOffset(look[1], look[2]),
				Rotation = angle,
				BackgroundTransparency = 0,
				BackgroundColor3 = look[3],
				ZIndex = 8 + layer,
				Parent = shade,
			})
			Theme.corner(bar, 999)
		end
	end
	return shade
end

-- Asks once, in the middle: away from the button that brought it up, so that a double click can't sell.
local function askFirst(win: any, recs: { any }, coins: number, steering: boolean, onYes: () -> ())
	local shade = C.make("TextButton", { Name = "Shade", Text = "", AutoButtonColor = false, BackgroundColor3 = Colors.woodEdge, BackgroundTransparency = 0.35, Size = UDim2.fromScale(1, 1), ZIndex = 30, Parent = win.content })
	local sheet = C.frame({ Name = "Question", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -40, 0, 262), Parent = shade })
	Theme.paper(sheet, 6)
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(520, 262)
	limit.Parent = sheet
	local one = #recs == 1
	C.label({ Name = "Heading", Text = if one then "Sell this animal?" else string.format("Sell these %d animals?", #recs), FontFace = Fonts.western, TextSize = 26, TextColor3 = Colors.woodText, TextXAlignment = CENTER, TextWrapped = false, Position = UDim2.fromOffset(16, 14), Size = UDim2.new(1, -32, 0, 34), Parent = sheet })

	local byPrice = table.clone(recs)
	table.sort(byPrice, function(a, b)
		local pa, pb = priceOf(a), priceOf(b)
		return if pa == pb then a.uid < b.uid else pa > pb
	end)
	local names = {}
	for i = 1, math.min(NAMED, #byPrice) do
		local rec = byPrice[i]
		local kind = AnimalInfo.label(rec.variant, rec.size, rec.finish)
		table.insert(names, if rec.name == kind then kind else string.format("%s (%s)", rec.name, kind))
	end
	if #recs > NAMED then
		table.insert(names, string.format("and %d more", #recs - NAMED))
	end
	C.label({ Name = "Names", Text = table.concat(names, "\n"), FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodText, TextXAlignment = CENTER, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(16, 52), Size = UDim2.new(1, -32, 0, 82), Parent = sheet })
	C.label({
		Name = "Warning",
		Text = string.format("You get %s coins. %s gone for good!", Util.commas(coins), if one then "It will be" else "They will be"),
		FontFace = Fonts.bodyHeavy,
		TextSize = 17,
		TextColor3 = Colors.woodBad,
		TextXAlignment = CENTER,
		Position = UDim2.fromOffset(16, 138),
		Size = UDim2.new(1, -32, 0, 44),
		Parent = sheet,
	})
	local keep = C.button({ Name = "Keep", text = if one then "Keep it" else "Keep them", style = "wood", art = true, font = Fonts.western, textSize = 18, AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(0.5, -8, 1, -18), Size = UDim2.fromOffset(150, 50), Parent = sheet, onClick = function()
		shade:Destroy()
	end })
	C.button({ Name = "SellYes", text = "Yes, sell", style = "danger", art = true, font = Fonts.western, textSize = 18, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0.5, 8, 1, -18), Size = UDim2.fromOffset(150, 50), Parent = sheet, onClick = function()
		shade:Destroy()
		onYes()
	end })
	if steering then
		GuiService.SelectedObject = keep
	end
	return shade
end

function SellAnimals.open(anchor: BasePart?, back: () -> ())
	-- With a gamepad on the buttons it goes on from the first animal; the old button is about to go.
	local steering = GuiService.SelectedObject ~= nil
	local less = if Window.room().Y < 520 then LESS else 0
	Window.open({
		name = "Sell animals",
		bare = true,
		build = function(win)
			local panel = win.content
			if anchor then
				Window.closeWhenFar(win, anchor.Position)
			end
			BagBackground.create(panel)
			C.button({ Name = "Back", text = "Back", style = "wood", art = true, font = Fonts.western, textSize = 18, Position = UDim2.fromOffset(INSET, INSET - 6), Size = UDim2.fromOffset(92, 42), ZIndex = 4, Parent = panel, onClick = back })
			local title = C.label({
				Name = "Title",
				Text = "Sell animals",
				FontFace = Fonts.headingHeavy,
				TextSize = 36,
				TextColor3 = TITLE_GOLD,
				TextXAlignment = CENTER,
				TextWrapped = false,
				Position = UDim2.fromOffset(INSET + 96, INSET - 8),
				Size = UDim2.new(1, -(INSET + 96) * 2, 0, 46),
				ZIndex = 2,
				Parent = panel,
			})
			Theme.textStroke(title, TITLE_EDGE, 2, 0)
			local close = C.closeButton(panel, win.close, true)
			close.AnchorPoint = Vector2.new(1, 0)
			close.Position = UDim2.new(1, -INSET, 0, INSET - 6)
			close.ZIndex = 4

			local scroll = C.scroll({ Name = "Grid", Position = UDim2.fromOffset(INSET, INSET + TOP), Size = UDim2.new(1, -INSET * 2, 1, -INSET * 2 - TOP - FOOT), ScrollBarImageColor3 = CREAM, ZIndex = 2, Parent = panel })
			Theme.padding(scroll, 6, 14, 14, 8)
			local layout = Instance.new("UIGridLayout")
			layout.CellSize = UDim2.fromOffset(ItemCard.INVENTORY_CARD.X, ItemCard.INVENTORY_CARD.Y - less)
			layout.CellPadding = UDim2.fromOffset(12, 14)
			layout.SortOrder = Enum.SortOrder.LayoutOrder
			layout.HorizontalAlignment = Enum.HorizontalAlignment.Center
			layout.Parent = scroll
			local empty = C.label({
				Name = "Empty",
				Text = "No animals to sell here. One that is on a walk with you or has run off can't be sold.",
				FontFace = Fonts.heading,
				TextSize = 20,
				TextColor3 = CREAM,
				TextXAlignment = CENTER,
				Position = UDim2.new(0.1, 0, 0, INSET + TOP + 60),
				Size = UDim2.new(0.8, 0, 0, 60),
				ZIndex = 2,
				Parent = panel,
			})

			local foot = C.frame({ Name = "Foot", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, INSET, 1, -INSET + 8), Size = UDim2.new(1, -INSET * 2, 0, FOOT - 8), ZIndex = 4, Parent = panel })
			local hint = C.label({ Name = "Hint", Text = "", FontFace = Fonts.bodyBold, TextSize = 18, TextColor3 = CREAM, Size = UDim2.new(1, -200, 0, 24), TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Parent = foot })
			local _, total = C.price(0, { textSize = 22, color = TITLE_GOLD, Position = UDim2.fromOffset(0, 24), Parent = foot })

			local picked: { [string]: boolean } = {}
			local cards: { [string]: { holder: Frame, api: any, cross: Frame, button: TextButton } } = {}
			local sending = false
			local question: Instance? = nil
			local refresh: () -> ()

			local function chosen(): ({ any }, number)
				local recs, coins = {}, 0
				for _, rec in SellAnimals.sellable() do
					if picked[rec.uid] then
						table.insert(recs, rec)
						coins += priceOf(rec)
					end
				end
				return recs, coins
			end

			local function sell(recs: { any })
				local uids = {}
				for _, rec in recs do
					table.insert(uids, rec.uid)
				end
				sending = true
				refresh()
				local result = Net.call("SellAnimals", { uids = uids, confirmed = true })
				sending = false
				if result.ok then
					table.clear(picked)
					Notifications.show(string.format("Sold %s for %s coins.", if #recs == 1 then recs[1].name else #recs .. " animals", Util.commas(result.paid)), "success")
				end
				if not win.closed then
					refresh()
				end
			end

			local _, sellApi = C.button({
				Name = "Sell",
				text = "Sell",
				style = "gold",
				art = true,
				font = Fonts.western,
				textSize = 22,
				AnchorPoint = Vector2.new(1, 0),
				Position = UDim2.fromScale(1, 0),
				Size = UDim2.new(0, 180, 1, 0),
				Parent = foot,
				onClick = function()
					local recs, coins = chosen()
					if #recs > 0 and not sending then
						question = askFirst(win, recs, coins, steering, function()
							sell(recs)
						end)
					end
				end,
			})

			local function addCard(rec: any)
				local holder, api = AnimalCard.create(rec, { group = win.group, Parent = scroll })
				local row = holder:FindFirstChild("Actions", true) :: Frame
				(row:FindFirstChildOfClass("UIListLayout") :: UIListLayout).HorizontalAlignment = Enum.HorizontalAlignment.Center
				C.price(priceOf(rec), { textSize = 18, color = Colors.woodText, Parent = row })
				local area = holder:FindFirstChild("PreviewArea", true) :: Frame
				area.Size -= UDim2.fromOffset(0, less)
				if rec.placed then
					C.woodPill("On farm", { AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -5, 1, -5), ZIndex = 3, textSize = 13, Parent = area })
				end
				local cross = crossOver(holder, 72 - less / 2)
				local button = C.make("TextButton", { Name = "Pick", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 12, Parent = holder })
				button.Activated:Connect(function()
					if not sending then
						picked[rec.uid] = if picked[rec.uid] then nil else true
						refresh()
					end
				end)
				cards[rec.uid] = { holder = holder, api = api, cross = cross, button = button }
			end

			function refresh()
				local seen = {}
				local list = SellAnimals.sellable()
				for i, rec in list do
					seen[rec.uid] = true
					if not cards[rec.uid] then
						addCard(rec)
					end
					local card = cards[rec.uid]
					card.api.set(rec)
					card.holder.LayoutOrder = i
					card.cross.Visible = picked[rec.uid] == true
				end
				for uid, card in cards do
					if not seen[uid] then
						card.holder:Destroy()
						cards[uid] = nil
						picked[uid] = nil
					end
				end
				empty.Visible = #list == 0
				local recs, coins = chosen()
				hint.Text = if #recs > 0 then string.format("%d chosen", #recs) elseif #list > 0 then "Click the animals to sell" else ""
				total.frame.Visible = #recs > 0
				total.set(coins)
				sellApi.setEnabled(#recs > 0 and not sending)
				sellApi.setText(if sending then "Selling..." elseif #recs > 1 then "Sell " .. #recs else "Sell")
			end
			refresh()
			win.maid:give(State.Changed:Connect(function()
				local before = #(chosen())
				local had = 0
				for _ in picked do
					had += 1
				end
				if question and before ~= had then
					question:Destroy() -- one of them can't be sold any more: look again
				end
				refresh()
			end))
			if steering then
				local first = SellAnimals.sellable()[1]
				GuiService.SelectedObject = if first then cards[first.uid].button else close
			end
		end,
	})
end

return SellAnimals
