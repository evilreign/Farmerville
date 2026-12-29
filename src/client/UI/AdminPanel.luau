-- The Admin button in the top-right corner and the menu under it. Only shown
-- to players the server lists as admins (src/server/Admins.luau); the server
-- checks again on every action (src/server/Services/AdminService.luau).
--   AdminPanel.init(visit, bring)   visit(other): goes to that player; bring(other): brings them (App)
-- Pages 1 and 2 are here, the Spawn page in AdminSpawn, the Items page in AdminItems, the Players
-- page in AdminPlayers, the Saves page in AdminSaves and the Talk page in AdminTalk.
local AdminItems = require(script.Parent.AdminItems)
local AdminPlayers = require(script.Parent.AdminPlayers)
local AdminSaves = require(script.Parent.AdminSaves)
local AreYouSure = require(script.Parent.AreYouSure)
local AdminSpawn = require(script.Parent.AdminSpawn)
local AdminTalk = require(script.Parent.AdminTalk)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Notifications = require(script.Parent.Notifications)
local PhoneStats = require(script.Parent.PhoneStats)
local Context = require(script.Parent.Parent.Context)
local Flight = require(script.Parent.Parent.Flight)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local AnimalInfo = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("AnimalInfo"))
local Animals = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Animals"))
local FinishLook = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("FinishLook"))
local Finishes = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Finishes"))
local Upgrades = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Upgrades"))

local AdminPanel = {}

local WIDTH = 390 -- the tabs side by side
local ROW, GAP = 32, 4 -- how high a button is, and what is between two
local TOP = 54 + C.PANEL_SIGN
local HALF = UDim2.new(0.5, -4, 0, ROW)
local SMALLER = 14 -- text on a half button that has more of it
-- From the top of the screen to the page: the menu's place, its sign, the numbers and the perks
-- switch. Then the frame under the page.
local ABOVE = TOP + 39 + 28 + GAP + ROW + GAP
local BELOW = C.PANEL_EDGE + 4
local LIST_OF = { [5] = 3, [8] = 7 } -- a list to choose from -> the page it belongs to
local started = false

function AdminPanel.init(visit: (any) -> (), bring: (any) -> ())
	if started then
		return
	end
	started = true
	local gui, root = C.screen("FV_Admin", 16)
	gui.Enabled = false

	local menu, body
	menu, body = C.panel({
		Name = "Menu",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -20, 0, TOP),
		Size = UDim2.fromOffset(WIDTH, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "board",
		sign = "Admin",
		onClose = function()
			menu.Visible = false
		end,
		Parent = root,
	})
	menu.Visible = false
	C.freeMouse(menu)
	Theme.list(body, Enum.FillDirection.Vertical, GAP)
	local header = C.frame({ Name = "Header", Size = UDim2.new(1, 0, 0, 28), LayoutOrder = 0, Visible = false, Parent = body })
	Theme.list(header, Enum.FillDirection.Horizontal, 4, Enum.HorizontalAlignment.Center)

	-- As high as its page, or what the screen has room for: then the page scrolls.
	local view = C.scroll({ Name = "Pages", Size = UDim2.new(1, 0, 0, 0), LayoutOrder = 2, Visible = false, ScrollBarImageColor3 = Theme.Colors.woodEdge, ScrollBarImageTransparency = 0, Parent = body })

	-- The pages, and the buttons under the sign that switch them.
	local pages: { Frame } = {}
	local tabs: { any } = {}
	local onShow: { [number]: () -> () } = {}
	local shownPage = 1
	local function fit()
		local content = -GAP
		for _, item in pages[shownPage]:GetChildren() do
			if item:IsA("GuiObject") and item.Visible then
				content += item.Size.Y.Offset + GAP
			end
		end
		local room = root.AbsoluteSize.Y / C.currentScale - ABOVE - BELOW
		local scrolls = content > room
		view.Size = UDim2.new(1, 0, 0, math.min(content, math.max(room, ROW * 2)))
		view.ScrollingEnabled = scrolls
		pages[shownPage].Size = UDim2.new(1, if scrolls then -6 else 0, 0, 0) -- beside the scroll bar
	end
	-- With the perks off there are no pages, only the switch to turn them on.
	local function showPage(number: number)
		shownPage = number
		header.Visible = State.current.isAdmin
		view.Visible = State.current.isAdmin
		for i, frame in pages do
			frame.Visible = State.current.isAdmin and i == number
			if tabs[i] then
				tabs[i].setStyle(if i == number or i == LIST_OF[number] then "gold" else "wood")
			end
		end
		fit()
	end
	-- Without a `tab` only another page leads there.
	local function newPage(number: number, tab: string?, width: number?): Frame
		local frame = C.frame({
			Name = "Page" .. number,
			Size = UDim2.fromScale(1, 0),
			AutomaticSize = Enum.AutomaticSize.Y,
			LayoutOrder = number,
			Parent = view,
		})
		Theme.list(frame, Enum.FillDirection.Vertical, GAP)
		pages[number] = frame
		if not tab then
			return frame
		end
		local _, api = C.button({
			Name = "Tab" .. number,
			text = tab,
			style = "wood",
			art = true,
			textSize = 14,
			Size = UDim2.fromOffset(width or 26, 28),
			LayoutOrder = number,
			Parent = header,
			onClick = function()
				view.CanvasPosition = Vector2.zero
				if onShow[number] then
					onShow[number]()
				end
				showPage(number)
			end,
		})
		tabs[number] = api
		return frame
	end
	local page1, page2 = newPage(1, "1"), newPage(2, "2")
	local spawnPage, playersPage, animalList = newPage(3, "Spawn", 54), newPage(4, "Players", 62), newPage(5)
	local savesPage = newPage(6, "Saves", 50)
	local itemsPage, itemList = newPage(7, "Items", 50), newPage(8)
	local talkPage = newPage(9, "Talk", 42)

	local toggle = C.button({
		Name = "Toggle",
		text = "Admin",
		style = "wood",
		font = Theme.Fonts.western,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -16, 0, 12),
		Size = UDim2.fromOffset(92, 38),
		Parent = root,
	})
	toggle.Activated:Connect(function()
		menu.Visible = not menu.Visible
	end)

	local function row(page: Frame, order: number, text: string, onClick: () -> (), size: UDim2?, textSize: number?)
		local _, api = C.button({
			Name = "Row" .. order,
			text = text,
			style = "wood",
			art = true,
			Size = size or UDim2.new(1, 0, 0, ROW),
			textSize = textSize or 17,
			LayoutOrder = order,
			Parent = page,
			onClick = onClick,
		})
		return api
	end

	-- A button that asks the server, busy until it answers.
	local function action(page: Frame, order: number, text: string, name: string, done: (any) -> string, size: UDim2?, textSize: number?)
		local api: any
		api = row(page, order, text, function()
			api.setBusy(true)
			local result = Net.call(name, {})
			api.setBusy(false)
			if result.ok then
				Notifications.show(done(result), "success")
			end
		end, size, textSize)
	end

	-- An on/off button for a Player attribute that the server sets, gold while the
	-- attribute is there. `inverted`: having the attribute means off.
	local player = Context.player
	local function switch(page: Frame, order: number, text: string, name: string, attribute: string, inverted: boolean?, size: UDim2?)
		local function isOn(): boolean
			return (player:GetAttribute(attribute) == true) ~= (inverted == true)
		end
		local api: any
		api = row(page, order, text, function()
			api.setEnabled(false)
			Net.call(name, { on = not isOn() })
			api.setEnabled(true)
		end, size)
		local function show()
			api.setText(string.format("%s: %s", text, if isOn() then "on" else "off"))
			api.setStyle(if player:GetAttribute(attribute) == true then "gold" else "wood")
		end
		player:GetAttributeChangedSignal(attribute):Connect(show)
		show()
	end

	-- A title over the tier you have now, with arrows to the one before and after,
	-- going round at the ends.
	local function tierPicker(page: Frame, order: number, title: string, line: string, kind: string)
		local tiers = Upgrades.BY_ID[line].tiers
		local frame = C.frame({ Name = "Tier_" .. line, Size = UDim2.new(1, 0, 0, 62), LayoutOrder = order, Parent = page })
		C.label({ Name = "Title", Text = title, FontFace = Theme.Fonts.western, TextColor3 = Theme.Colors.woodText, Size = UDim2.new(1, 0, 0, 20), Parent = frame })
		local name = C.label({
			Name = "Tier",
			FontFace = Theme.Fonts.bodyBold,
			TextColor3 = Theme.Colors.woodText,
			TextXAlignment = Enum.TextXAlignment.Center,
			Position = UDim2.fromOffset(44, 24),
			Size = UDim2.new(1, -88, 0, 38),
			Parent = frame,
		})
		local function current(): number
			return (State.current.upgrades :: any)[line] or 1
		end
		local arrows: { any } = {}
		for i, step in { -1, 1 } do
			local _, api = C.button({
				Name = if step < 0 then "Previous" else "Next",
				text = if step < 0 then "<" else ">",
				style = "wood",
				art = true,
				textSize = 20,
				AnchorPoint = Vector2.new(i - 1, 0),
				Position = UDim2.new(i - 1, 0, 0, 24),
				Size = UDim2.fromOffset(38, 38),
				Parent = frame,
				onClick = function()
					for _, arrow in arrows do
						arrow.setEnabled(false)
					end
					Net.call("TrainSetTier", { kind = kind, tier = (current() - 1 + step) % #tiers + 1 })
					for _, arrow in arrows do
						arrow.setEnabled(true)
					end
				end,
			})
			arrows[i] = api
		end
		local function show()
			local tier = current()
			name.Text = string.format("%d. %s", tier, tiers[tier].name)
		end
		State.Changed:Connect(show)
		show()
	end

	switch(body, 1, "Admin perks", "AdminSetPerks", "AdminPerksOn")

	-- Two buttons on one row, so that the page fits on a phone.
	local pair = C.frame({ Name = "Pair", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 1, Parent = page1 })
	Theme.list(pair, Enum.FillDirection.Horizontal, 8)
	local fly = row(pair, 1, "Fly: off", Flight.toggle, HALF)
	switch(pair, 2, "Battles", "AdminSetBattles", "BattlesOff", true, HALF)

	action(page1, 3, "Spawn 100 animals", "AdminSpawnAnimals", function(result)
		return string.format("Spawning %d animals around you.", result.count)
	end)
	-- One random animal of a chosen size, ordinary unless the button beside the title
	-- says gold or diamond. The button isn't there where the server would refuse it.
	local finishes = { "Ordinary" }
	local finish = 1
	local title = C.frame({ Name = "SizesTitle", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 4, Parent = page1 })
	C.label({ Name = "Text", Text = "Spawn one", FontFace = Theme.Fonts.western, TextColor3 = Theme.Colors.woodText, Size = UDim2.new(1, -100, 1, 0), Parent = title })
	for i = #Finishes.LIST, 1, -1 do -- rarest first there
		local id = Finishes.LIST[i].id
		for _, model in Animals.list() do
			if FinishLook.has(model.Name, id) then
				table.insert(finishes, id)
				break
			end
		end
	end
	if #finishes > 1 then
		local api: any
		_, api = C.button({
			Name = "Finish",
			text = finishes[1],
			style = "wood",
			art = true,
			textSize = 16,
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.fromScale(1, 0),
			Size = UDim2.fromOffset(92, ROW),
			Parent = title,
			onClick = function()
				finish = finish % #finishes + 1
				api.setText(finishes[finish])
				api.setStyle(if finish > 1 then "gold" else "wood")
			end,
		})
	end
	local sizes = C.frame({ Name = "Sizes", Size = UDim2.new(1, 0, 0, ROW * 2 + GAP), LayoutOrder = 5, Parent = page1 })
	local grid = Instance.new("UIGridLayout")
	grid.CellSize = UDim2.new(0.5, -4, 0, ROW)
	grid.CellPadding = UDim2.fromOffset(8, GAP)
	grid.SortOrder = Enum.SortOrder.LayoutOrder
	grid.Parent = sizes
	for i, class in { "Normal", "Big", "Huge", "Gigantic" } do
		local api: any
		_, api = C.button({
			Name = class,
			text = class,
			style = "wood",
			art = true,
			textSize = 17,
			LayoutOrder = i,
			Parent = sizes,
			onClick = function()
				api.setBusy(true)
				local result = Net.call("AdminSpawnSized", { class = class, finish = if finish > 1 then finishes[finish] else nil })
				api.setBusy(false)
				if result.ok then
					Notifications.show(string.format("%s (%s), %s away", result.label, AnimalInfo.sizeText(result.size), Util.length(result.distance)), "success")
				end
			end,
		})
	end

	action(page1, 6, "Clear spawned animals", "AdminClearAnimals", function(result)
		return string.format("Clearing %d animals.", result.count)
	end)
	action(page1, 7, "+100,000 coins", "AdminAddCoins", function(result)
		return string.format("+%s coins", Util.commas(result.coins))
	end)
	action(page1, 8, "Level up both stats", "AdminLevelUp", function(result)
		return string.format("Speed %d, Strength %d", result.speed, result.strength)
	end)
	action(page1, 11, "Animals ready to collect", "AdminReadyAnimals", function(result)
		return if result.count > 0 then string.format("%d animals are ready.", result.count) else "Place an animal on your farm first."
	end)

	action(page1, 9, "Max out my index", "AdminFillIndex", function(result)
		return string.format("All %d animals filled in at every size.", result.count)
	end)
	action(page1, 10, "Clear my index", "AdminClearIndex", function()
		return "Your animal index is empty."
	end)

	-- Page 2
	action(page2, 1, "+25 starlight fences", "AdminAddFences", function(result)
		return string.format("+%d Starlight Crystal Fences", result.count)
	end)
	action(page2, 6, "All new decorations", "AdminAddDecorations", function(result)
		return string.format("%d decorations and paths are in your inventory.", result.count)
	end)
	action(page2, 2, "Max my farm size", "AdminMaxLand", function(result)
		return string.format("Your farm is now %d x %d.", result.size, result.size)
	end)
	switch(page2, 3, "Match animal stats", "AdminMatchStats", "MatchAnimalStats")
	tierPicker(page2, 4, "Race chicken", "race", "speed")
	tierPicker(page2, 5, "Training bull", "bull", "strength")

	local stats: any
	stats = row(page2, 7, "Performance numbers: off", function()
		local on = PhoneStats.toggle()
		stats.setText(if on then "Performance numbers: on" else "Performance numbers: off")
		stats.setStyle(if on then "gold" else "wood")
	end)

	local again = C.frame({ Name = "Again", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 8, Parent = page2 })
	Theme.list(again, Enum.FillDirection.Horizontal, 8)
	action(again, 8, "Replay tutorial", "AdminReplayTutorial", function()
		return "The tutorial starts again from the first step."
	end, HALF, SMALLER)

	action(again, 9, "Bury the mine", "AdminBuryMine", function()
		return "The mine at the end of World 1 is buried, and World 2's portal isn't linked."
	end, HALF, SMALLER)

	-- Everybody moves to a new server, on the version that was published last.
	local restarts = C.frame({ Name = "Restarts", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 9, Parent = page2 })
	Theme.list(restarts, Enum.FillDirection.Horizontal, 8)
	for i, everywhere in { false, true } do
		local api: any
		api = row(restarts, i, if everywhere then "Restart all" else "Restart server", function()
			AreYouSure.ask({
				name = "RestartServer",
				subtitle = if everywhere then "Restart all servers" else "Restart this server",
				warning = if everywhere then "Everyone in every server moves to a new one." else "Everyone in this server moves to a new one.",
				detail = "They get a 30 second countdown and their farms are saved. They come back on the version published last.",
				last = "Chases, races and trades still going on will end.",
				noText = "Cancel",
				yesText = "Restart",
				yes = function()
					api.setBusy(true)
					local result = Net.call("AdminRestart", { everywhere = everywhere })
					api.setBusy(false)
					if result.ok and everywhere then
						Notifications.show("The other servers are restarting too.", "success")
					end
				end,
			})
		end, HALF, SMALLER)
	end

	onShow[3] = AdminSpawn.build(spawnPage, animalList, function(choosing)
		view.CanvasPosition = Vector2.zero
		showPage(if choosing then 5 else 3)
	end)
	onShow[7] = AdminItems.build(itemsPage, itemList, function(choosing)
		view.CanvasPosition = Vector2.zero
		showPage(if choosing then 8 else 7)
	end)
	onShow[4] = AdminPlayers.build(playersPage, visit, bring, fit)
	onShow[6] = AdminSaves.build(savesPage, fit)
	AdminTalk.build(talkPage)

	Flight.Changed:Connect(function(flying)
		fly.setText(if flying then "Fly: on" else "Fly: off")
		fly.setStyle(if flying then "gold" else "wood")
	end)

	local function refresh()
		gui.Enabled = State.current.adminPanel
		Flight.setAllowed(State.current.isAdmin)
		showPage(shownPage)
	end
	State.Changed:Connect(refresh)
	refresh()
	root:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	root:GetPropertyChangedSignal("Size"):Connect(fit) -- the menus' scale changed
end

return AdminPanel
