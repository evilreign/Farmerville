-- The Admin button in the top-right corner and the menu under it. Only shown
-- to players the server lists as admins (src/server/Admins.luau); the server
-- checks again on every action (src/server/Services/AdminService.luau).
--   AdminPanel.init()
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

local WIDTH = 264
local started = false

function AdminPanel.init()
	if started then
		return
	end
	started = true
	local gui, root = C.screen("FV_Admin", 16)
	gui.Enabled = false

	local menu, body = C.panel({
		Name = "Menu",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -16, 0, 60),
		Size = UDim2.fromOffset(WIDTH, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "card",
		Parent = root,
	})
	menu.Visible = false
	C.freeMouse(menu)
	Theme.padding(body, 14, 14, 14, 14)
	Theme.list(body, Enum.FillDirection.Vertical, 8)
	local header = C.frame({ Name = "Header", Size = UDim2.new(1, 0, 0, 32), LayoutOrder = 0, Parent = body })
	C.label({
		Name = "Title",
		Text = "Admin",
		FontFace = Theme.Fonts.headingHeavy,
		TextSize = Theme.TextSize.title,
		Size = UDim2.new(1, -88, 1, 0),
		Parent = header,
	})

	-- The pages, and the numbered buttons beside the title that switch them.
	local pages: { Frame } = {}
	local tabs: { any } = {}
	local shownPage = 1
	-- With the perks off there are no pages, only the switch to turn them on.
	local function showPage(number: number)
		shownPage = number
		for i, frame in pages do
			frame.Visible = State.current.isAdmin and i == number
			tabs[i].button.Visible = State.current.isAdmin
			tabs[i].setStyle(if i == number then "gold" else "neutral")
		end
	end
	local function newPage(number: number): Frame
		local frame = C.frame({
			Name = "Page" .. number,
			Size = UDim2.fromScale(1, 0),
			AutomaticSize = Enum.AutomaticSize.Y,
			LayoutOrder = number + 1, -- under the perks switch
			Parent = body,
		})
		Theme.list(frame, Enum.FillDirection.Vertical, 8)
		local _, tab = C.button({
			Name = "Tab" .. number,
			text = tostring(number),
			style = "neutral",
			textSize = 17,
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.new(1, (number - 2) * 44, 0, 0),
			Size = UDim2.fromOffset(38, 32),
			Parent = header,
			onClick = function()
				showPage(number)
			end,
		})
		pages[number], tabs[number] = frame, tab
		return frame
	end
	local page1, page2 = newPage(1), newPage(2)
	showPage(1)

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

	local function row(page: Frame, order: number, text: string, onClick: () -> ())
		local _, api = C.button({
			Name = "Row" .. order,
			text = text,
			style = "neutral",
			Size = UDim2.new(1, 0, 0, 38),
			textSize = 17,
			LayoutOrder = order,
			Parent = page,
			onClick = onClick,
		})
		return api
	end

	-- A button that asks the server, busy until it answers.
	local function action(page: Frame, order: number, text: string, name: string, done: (any) -> string)
		local api: any
		api = row(page, order, text, function()
			api.setBusy(true)
			local result = Net.call(name, {})
			api.setBusy(false)
			if result.ok then
				Notifications.show(done(result), "success")
			end
		end)
	end

	-- An on/off button for a Player attribute that the server sets, gold while the
	-- attribute is there. `inverted`: having the attribute means off.
	local player = Context.player
	local function switch(page: Frame, order: number, text: string, name: string, attribute: string, inverted: boolean?)
		local function isOn(): boolean
			return (player:GetAttribute(attribute) == true) ~= (inverted == true)
		end
		local api: any
		api = row(page, order, text, function()
			api.setEnabled(false)
			Net.call(name, { on = not isOn() })
			api.setEnabled(true)
		end)
		local function show()
			api.setText(string.format("%s: %s", text, if isOn() then "on" else "off"))
			api.setStyle(if player:GetAttribute(attribute) == true then "gold" else "neutral")
		end
		player:GetAttributeChangedSignal(attribute):Connect(show)
		show()
	end

	-- A title over the tier you have now, with arrows to the one before and after,
	-- going round at the ends.
	local function tierPicker(page: Frame, order: number, title: string, line: string, kind: string)
		local tiers = Upgrades.BY_ID[line].tiers
		local frame = C.frame({ Name = "Tier_" .. line, Size = UDim2.new(1, 0, 0, 62), LayoutOrder = order, Parent = page })
		C.label({ Name = "Title", Text = title, FontFace = Theme.Fonts.bodyBold, Size = UDim2.new(1, 0, 0, 20), Parent = frame })
		local name = C.label({
			Name = "Tier",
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
				style = "neutral",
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

	local fly = row(page1, 1, "Fly: off", Flight.toggle)
	switch(page1, 2, "Battles", "AdminSetBattles", "BattlesOff", true)

	action(page1, 3, "Spawn 100 animals", "AdminSpawnAnimals", function(result)
		return string.format("Spawning %d animals around you.", result.count)
	end)
	-- One random animal of a chosen size, ordinary unless the button beside the title
	-- says gold or diamond. The button isn't there where the server would refuse it.
	local finishes = { "Ordinary" }
	local finish = 1
	local title = C.frame({ Name = "SizesTitle", Size = UDim2.new(1, 0, 0, 32), LayoutOrder = 4, Parent = page1 })
	C.label({ Name = "Text", Text = "Spawn one animal", FontFace = Theme.Fonts.bodyBold, Size = UDim2.new(1, -100, 1, 0), Parent = title })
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
			style = "neutral",
			textSize = 16,
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.fromScale(1, 0),
			Size = UDim2.fromOffset(92, 32),
			Parent = title,
			onClick = function()
				finish = finish % #finishes + 1
				api.setText(finishes[finish])
				api.setStyle(if finish > 1 then "gold" else "neutral")
			end,
		})
	end
	local sizes = C.frame({ Name = "Sizes", Size = UDim2.new(1, 0, 0, 84), LayoutOrder = 5, Parent = page1 })
	local grid = Instance.new("UIGridLayout")
	grid.CellSize = UDim2.new(0.5, -4, 0, 38)
	grid.CellPadding = UDim2.fromOffset(8, 8)
	grid.SortOrder = Enum.SortOrder.LayoutOrder
	grid.Parent = sizes
	for i, class in { "Normal", "Big", "Huge", "Gigantic" } do
		local api: any
		_, api = C.button({
			Name = class,
			text = class,
			style = "neutral",
			textSize = 17,
			LayoutOrder = i,
			Parent = sizes,
			onClick = function()
				api.setBusy(true)
				local result = Net.call("AdminSpawnSized", { class = class, finish = if finish > 1 then finishes[finish] else nil })
				api.setBusy(false)
				if result.ok then
					Notifications.show(string.format("%s (%s), %d studs away", result.label, AnimalInfo.sizeText(result.size), result.distance), "success")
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
		stats.setStyle(if on then "gold" else "neutral")
	end)

	action(page2, 8, "Replay the tutorial", "AdminReplayTutorial", function()
		return "The tutorial starts again from the first step."
	end)

	Flight.Changed:Connect(function(flying)
		fly.setText(if flying then "Fly: on" else "Fly: off")
		fly.setStyle(if flying then "gold" else "neutral")
	end)

	local function refresh()
		gui.Enabled = State.current.adminPanel
		Flight.setAllowed(State.current.isAdmin)
		showPage(shownPage)
	end
	State.Changed:Connect(refresh)
	refresh()
end

return AdminPanel
