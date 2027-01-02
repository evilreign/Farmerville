-- The Admin button in the top-right corner and the menu under it. Only shown
-- to players the server lists as admins (src/server/Admins.luau); the server
-- checks again on every action (src/server/Services/AdminService.luau).
--   AdminPanel.init(visit, bring, moveMap)   visit(other): goes to that player; bring(other): brings them;
--       moveMap(): starts moving the map's pieces (App, Build/MapMode)
-- It opens on a list of its pages (PAGES), which scrolls where the screen is too low for it. A page has
-- a button back to the list. The simple pages are here, the others in AdminLevels, AdminSpawn,
-- AdminItems, AdminPlayers, AdminSaves and AdminTalk.
--
-- To add a page: a line in PAGES, and what is on it in `pages.<its id>`.
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")

local AdminItems = require(script.Parent.AdminItems)
local AdminLevels = require(script.Parent.AdminLevels)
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
local PadAim = require(script.Parent.Parent.Build.PadAim)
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

-- The list, in this order.
local PAGES = {
	{ id = "levels", title = "Levels" },
	{ id = "items", title = "Coins and items" },
	{ id = "players", title = "Go to or bring players" },
	{ id = "quick", title = "Fly and quick spawns" },
	{ id = "spawn", title = "Spawn any animal" },
	{ id = "farm", title = "My farm and index" },
	{ id = "training", title = "Chases and training" },
	{ id = "map", title = "Map and servers" },
	{ id = "saves", title = "My saves" },
	{ id = "talk", title = "Message everyone" },
}
-- Pages that another page leads to, and back to.
local UNDER = {
	{ id = "animalList", title = "Choose an animal", parent = "spawn" },
	{ id = "itemList", title = "Choose an item", parent = "items" },
	{ id = "levelEdit", title = "Change levels", parent = "levels" },
}
local HOME = "home"

local WIDTH = 390
local ROW, GAP = 32, 4 -- how high a button is, and what is between two
local OPEN = 44 -- and one in the list of pages
local TOP = 54 + C.PANEL_SIGN
local HALF = UDim2.new(0.5, -4, 0, ROW)
local SMALLER = 14 -- text on a half button that has more of it
-- From the top of the screen to the page: the menu's place, its sign and the perks switch, or the
-- header in its place. Then the frame under the page.
local ABOVE = TOP + 39 + ROW + GAP
local BELOW = C.PANEL_EDGE + 4
local PAD_ACTION = "FV_AdminMenu"
local started = false

function AdminPanel.init(visit: (any) -> (), bring: (any) -> (), moveMap: () -> ())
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
	-- Over a page: back to where it was opened from, and what it is.
	local header = C.frame({ Name = "Header", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 0, Visible = false, Parent = body })
	local heading = C.label({ Name = "Heading", Text = "", FontFace = Theme.Fonts.western, TextSize = 18, TextColor3 = Theme.Colors.woodText, TextXAlignment = Enum.TextXAlignment.Center, TextWrapped = false, Position = UDim2.fromOffset(86, 0), Size = UDim2.new(1, -86, 1, 0), Parent = header })

	-- As high as its page, or what the screen has room for: then the page scrolls.
	local view = C.scroll({ Name = "Pages", Size = UDim2.new(1, 0, 0, 0), LayoutOrder = 2, Visible = false, ScrollBarImageColor3 = Theme.Colors.woodEdge, ScrollBarImageTransparency = 0, Selectable = false, Parent = body })

	local pages: { [string]: Frame } = {}
	local titles: { [string]: string } = {}
	local parents: { [string]: string } = {}
	local openers: { [string]: GuiObject } = {} -- the buttons in the list
	local onShow: { [string]: () -> () } = {}
	local shownPage = HOME
	local perks: GuiObject -- the switch that turns them on
	local back: GuiObject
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
	local function showPage(id: string)
		local on = State.current.isAdmin
		shownPage = if on then id else HOME
		header.Visible = shownPage ~= HOME
		heading.Text = titles[shownPage] or ""
		perks.Visible = shownPage == HOME
		view.Visible = on
		for name, frame in pages do
			frame.Visible = on and name == shownPage
		end
		fit()
	end
	-- A gamepad's selection goes along, or it would be left on a button that is out of sight.
	local function choose(button: GuiObject)
		local chosen = GuiService.SelectedObject
		if PadAim.isOn() and chosen and chosen:IsDescendantOf(gui) then
			GuiService.SelectedObject = button
		end
	end
	local listAt = Vector2.zero -- how far the list was scrolled
	local function open(id: string)
		if shownPage == HOME then
			listAt = view.CanvasPosition
		end
		view.CanvasPosition = Vector2.zero
		if onShow[id] then
			onShow[id]()
		end
		showPage(id)
		choose(back)
	end
	local function goBack()
		local from = shownPage
		showPage(parents[from] or HOME)
		view.CanvasPosition = if shownPage == HOME then listAt else Vector2.zero
		choose(if shownPage == HOME then openers[from] or perks else back)
	end
	back = C.button({
		Name = "Back",
		text = "< Back",
		style = "wood",
		art = true,
		textSize = 16,
		Size = UDim2.fromOffset(80, ROW),
		Parent = header,
		onClick = goBack,
	})
	local function newPage(id: string, title: string, parent: string?)
		local frame = C.frame({
			Name = "Page_" .. id,
			Size = UDim2.fromScale(1, 0),
			AutomaticSize = Enum.AutomaticSize.Y,
			Visible = false,
			Parent = view,
		})
		Theme.list(frame, Enum.FillDirection.Vertical, GAP)
		pages[id], titles[id] = frame, title
		if parent then
			parents[id] = parent
		end
	end
	newPage(HOME, "")
	for i, page in PAGES do
		newPage(page.id, page.title)
		openers[page.id] = C.button({
			Name = "Open_" .. page.id,
			text = page.title,
			style = "wood",
			art = true,
			textSize = 18,
			Size = UDim2.new(1, 0, 0, OPEN),
			LayoutOrder = i,
			Parent = pages[HOME],
			onClick = function()
				open(page.id)
			end,
		})
	end
	for _, page in UNDER do
		newPage(page.id, page.title, page.parent)
	end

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
		if menu.Visible and PadAim.isOn() then
			GuiService.SelectedObject = if shownPage == HOME then perks else back
		end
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
	local function switch(page: Frame, order: number, text: string, name: string, attribute: string, inverted: boolean?, size: UDim2?): GuiObject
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
		return page:FindFirstChild("Row" .. order) :: GuiObject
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

	perks = switch(body, 1, "Admin perks", "AdminSetPerks", "AdminPerksOn")

	-- Fly and quick spawns
	local quick = pages.quick
	-- Two buttons on one row, so that the page fits on a phone.
	local pair = C.frame({ Name = "Pair", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 1, Parent = quick })
	Theme.list(pair, Enum.FillDirection.Horizontal, 8)
	local fly = row(pair, 1, "Fly: off", Flight.toggle, HALF)
	switch(pair, 2, "Battles", "AdminSetBattles", "BattlesOff", true, HALF)

	action(quick, 3, "Spawn 100 animals", "AdminSpawnAnimals", function(result)
		return string.format("Spawning %d animals around you.", result.count)
	end)
	-- One random animal of a chosen size, ordinary unless the button beside the title
	-- says gold or diamond. The button isn't there where the server would refuse it.
	local finishes = { "Ordinary" }
	local finish = 1
	local title = C.frame({ Name = "SizesTitle", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 4, Parent = quick })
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
	local sizes = C.frame({ Name = "Sizes", Size = UDim2.new(1, 0, 0, ROW * 2 + GAP), LayoutOrder = 5, Parent = quick })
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

	action(quick, 6, "Clear spawned animals", "AdminClearAnimals", function(result)
		return string.format("Clearing %d animals.", result.count)
	end)
	-- My farm and index
	local farm = pages.farm
	action(farm, 1, "Animals ready to collect", "AdminReadyAnimals", function(result)
		return if result.count > 0 then string.format("%d animals are ready.", result.count) else "Place an animal on your farm first."
	end)
	action(farm, 2, "Max my farm size", "AdminMaxLand", function(result)
		return string.format("Your farm is now %d x %d.", result.size, result.size)
	end)
	action(farm, 3, "Max out my index", "AdminFillIndex", function(result)
		return string.format("All %d animals filled in at every size.", result.count)
	end)
	action(farm, 4, "Clear my index", "AdminClearIndex", function()
		return "Your animal index is empty."
	end)
	action(farm, 5, "Replay tutorial", "AdminReplayTutorial", function()
		return "The tutorial starts again from the first step."
	end)

	-- Chases and training
	switch(pages.training, 1, "Match animal stats", "AdminMatchStats", "MatchAnimalStats")
	tierPicker(pages.training, 2, "Race chicken", "race", "speed")
	tierPicker(pages.training, 3, "Training bull", "bull", "strength")

	-- Map and servers
	local map = pages.map
	row(map, 1, "Move map pieces", function()
		menu.Visible = false
		moveMap()
	end)
	action(map, 2, "Bury the mine", "AdminBuryMine", function()
		return "The mine at the end of World 1 is buried, and World 2's portal isn't linked."
	end)
	local stats: any
	stats = row(map, 3, "Performance numbers: off", function()
		local on = PhoneStats.toggle()
		stats.setText(if on then "Performance numbers: on" else "Performance numbers: off")
		stats.setStyle(if on then "gold" else "wood")
	end)

	-- Everybody moves to a new server, on the version that was published last.
	local restarts = C.frame({ Name = "Restarts", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 4, Parent = map })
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

	-- turnTo for a page with a list to choose from: over to the list, and back.
	local function between(page: string, list: string): (boolean) -> ()
		return function(choosing)
			view.CanvasPosition = Vector2.zero
			local before = shownPage
			showPage(if choosing then list else page)
			if shownPage ~= before then -- not after every letter of a search
				choose(back)
			end
		end
	end
	onShow.levels = AdminLevels.build(pages.levels, pages.levelEdit, between("levels", "levelEdit"), fit)
	onShow.spawn = AdminSpawn.build(pages.spawn, pages.animalList, between("spawn", "animalList"))
	onShow.items = AdminItems.build(pages.items, pages.itemList, between("items", "itemList"))
	onShow.players = AdminPlayers.build(pages.players, visit, bring, fit)
	onShow.saves = AdminSaves.build(pages.saves, fit)
	AdminTalk.build(pages.talk)

	-- B on a gamepad: back to the list, and from there out of the menu.
	local bound = false
	local function padBack()
		local chosen = GuiService.SelectedObject
		local on = menu.Visible and chosen ~= nil and chosen:IsDescendantOf(menu)
		if on == bound then
			return
		end
		bound = on
		if not on then
			ContextActionService:UnbindAction(PAD_ACTION)
			return
		end
		ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState)
			if state == Enum.UserInputState.Begin then
				if shownPage ~= HOME then
					goBack()
				else
					menu.Visible = false
				end
			end
			return Enum.ContextActionResult.Sink
		end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonB)
	end
	GuiService:GetPropertyChangedSignal("SelectedObject"):Connect(padBack)
	menu:GetPropertyChangedSignal("Visible"):Connect(function()
		local chosen = GuiService.SelectedObject
		if not menu.Visible and chosen and chosen:IsDescendantOf(gui) then
			PadAim.letGo() -- so the stick walks again
		end
		padBack()
	end)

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
