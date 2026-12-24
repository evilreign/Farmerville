-- The Admin button in the top-right corner and the menu under it. Only shown
-- to players the server lists as admins (src/server/Admins.luau); the server
-- checks again on every action (src/server/Services/AdminService.luau).
--   AdminPanel.init()
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Notifications = require(script.Parent.Notifications)
local Context = require(script.Parent.Parent.Context)
local Flight = require(script.Parent.Parent.Flight)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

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
	Theme.padding(body, 14, 14, 14, 14)
	Theme.list(body, Enum.FillDirection.Vertical, 8)
	C.label({
		Name = "Title",
		Text = "Admin",
		FontFace = Theme.Fonts.headingHeavy,
		TextSize = Theme.TextSize.title,
		LayoutOrder = 0,
		Parent = body,
	})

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

	local function row(order: number, text: string, onClick: () -> ())
		local _, api = C.button({
			Name = "Row" .. order,
			text = text,
			style = "neutral",
			Size = UDim2.new(1, 0, 0, 44),
			textSize = 17,
			LayoutOrder = order,
			Parent = body,
			onClick = onClick,
		})
		return api
	end

	-- A button that asks the server, busy until it answers.
	local function action(order: number, text: string, name: string, done: (any) -> string)
		local api: any
		api = row(order, text, function()
			api.setBusy(true)
			local result = Net.call(name, {})
			api.setBusy(false)
			if result.ok then
				Notifications.show(done(result), "success")
			end
		end)
	end

	local fly = row(1, "Fly: off", Flight.toggle)
	-- The server sets the attribute; the chase reads it on both sides.
	local player = Context.player
	local battles: any
	battles = row(2, "Battles: on", function()
		battles.setEnabled(false)
		Net.call("AdminSetBattles", { on = player:GetAttribute("BattlesOff") == true })
		battles.setEnabled(true)
	end)
	local function showBattles()
		local off = player:GetAttribute("BattlesOff") == true
		battles.setText(if off then "Battles: off" else "Battles: on")
		battles.setStyle(if off then "gold" else "neutral")
	end
	player:GetAttributeChangedSignal("BattlesOff"):Connect(showBattles)
	showBattles()

	action(3, "Spawn 100 animals", "AdminSpawnAnimals", function(result)
		return string.format("Spawning %d animals around you.", result.count)
	end)
	action(4, "Clear spawned animals", "AdminClearAnimals", function(result)
		return string.format("Clearing %d animals.", result.count)
	end)
	action(5, "+100,000 coins", "AdminAddCoins", function(result)
		return string.format("+%s coins", Util.commas(result.coins))
	end)
	action(6, "Level up both stats", "AdminLevelUp", function(result)
		return string.format("Speed %d, Strength %d", result.speed, result.strength)
	end)
	action(9, "Animals ready to collect", "AdminReadyAnimals", function(result)
		return if result.count > 0 then string.format("%d animals are ready.", result.count) else "Place an animal on your farm first."
	end)

	action(7, "Max out my index", "AdminFillIndex", function(result)
		return string.format("All %d animals filled in at every size.", result.count)
	end)
	action(8, "Clear my index", "AdminClearIndex", function()
		return "Your animal index is empty."
	end)

	Flight.Changed:Connect(function(flying)
		fly.setText(if flying then "Fly: on" else "Fly: off")
		fly.setStyle(if flying then "gold" else "neutral")
	end)

	local function refresh()
		local admin = State.current.isAdmin
		gui.Enabled = admin
		Flight.setAllowed(admin)
	end
	State.Changed:Connect(refresh)
	refresh()
end

return AdminPanel
