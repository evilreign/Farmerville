-- Client bootstrap: wires the network, state, HUD, shops, build mode, flight,
-- market/home teleports and the animator.
-- Keys: 1 to 9 the numbered bar, with the hammer (build mode) in 1 at first, B build, I inventory (pick an item to build it), K teleport to the market, H home,
--       U rebirth menu, P shop, T trade, J animal index, N what's new, C emotes, F fly (admins only), V fast flight (while flying), Space/Ctrl up/down while flying,
--       X get off the animal you ride.
--   App.start()   call once from the LocalScript
local Players = game:GetService("Players")
local ContextActionService = game:GetService("ContextActionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local UserInputService = game:GetService("UserInputService")

local WorldLayout = require(game:GetService("ReplicatedStorage").Shared.Config.WorldLayout)
local Tutorial = require(game:GetService("ReplicatedStorage").Shared.Config.Tutorial)
local Water = require(game:GetService("ReplicatedStorage").Shared.Config.Water)
local Places = require(game:GetService("ReplicatedStorage").Shared.Config.Places)
local Worlds = require(game:GetService("ReplicatedStorage").Shared.Config.Worlds)

local Context = require(script.Parent.Context)
local Loading = require(script.Parent.Loading)
local Net = require(script.Parent.Net)
local State = require(script.Parent.State)
local Animator = require(script.Parent.Animator)
local AnimalPick = require(script.Parent.AnimalPick)
local AnimalAnimator = require(script.Parent.AnimalAnimator)
local AnimalSounds = require(script.Parent.AnimalSounds)
local BarnGates = require(script.Parent.BarnGates)
local GatePrompts = require(script.Parent.GatePrompts)
local CrateHands = require(script.Parent.CrateHands)
local CrateShow = require(script.Parent.CrateShow)
local DecorClips = require(script.Parent.DecorClips)
local RocketShow = require(script.Parent.RocketShow)
local PathReady = require(script.Parent.PathReady)
local Fountain = require(script.Parent.Fountain)
local WelcomeClouds = require(script.Parent.WelcomeClouds)
local DayNight = require(script.Parent.DayNight)
local MorningBonus = require(script.Parent.UI.MorningBonus)
local Flight = require(script.Parent.Flight)
local KeepWalking = require(script.Parent.KeepWalking)
local Riding = require(script.Parent.Riding)
local SaddleReady = require(script.Parent.SaddleReady)
local Tack = require(script.Parent.Tack)
local HopOn = require(script.Parent.HopOn)
local RideGates = require(script.Parent.RideGates)
local Harvest = require(script.Parent.Harvest)
local TouchTap = require(script.Parent.TouchTap)
local PhoneMode = require(script.Parent.PhoneMode)
local Settings = require(script.Parent.Settings)
local NeedBubbles = require(script.Parent.NeedBubbles)
local TroughSigns = require(script.Parent.TroughSigns)
local BoardText = require(script.Parent.UI.BoardText)
local Notifications = require(script.Parent.UI.Notifications)
local Announcement = require(script.Parent.UI.Announcement)
local FriendTravel = require(script.Parent.UI.FriendTravel)
local RestartNotice = require(script.Parent.UI.RestartNotice)
local LoadingScreen = require(game:GetService("ReplicatedStorage").Shared.LoadingScreen)
local Window = require(script.Parent.UI.Window)
local Hud = require(script.Parent.UI.Hud)
local ShopWindow = require(script.Parent.UI.ShopWindow)
local Inventory = require(script.Parent.UI.Inventory)
local Hotbar = require(script.Parent.UI.Hotbar)
local WaterUI = require(script.Parent.UI.WaterUI)
local FeedBag = require(script.Parent.FeedBag)
local EnclosurePopup = require(script.Parent.UI.EnclosurePopup)
local RebirthMenu = require(script.Parent.UI.RebirthMenu)
local ShopMenu = require(script.Parent.UI.ShopMenu)
local ChangelogMenu = require(script.Parent.UI.ChangelogMenu)
local SettingsMenu = require(script.Parent.UI.SettingsMenu)
local EmoteMenu = require(script.Parent.UI.EmoteMenu)
local IndexWindow = require(script.Parent.UI.IndexWindow)
local AnimalPanel = require(script.Parent.UI.AnimalPanel)
local NamingScreen = require(script.Parent.UI.NamingScreen)
local AdminPanel = require(script.Parent.UI.AdminPanel)
local AutoTickets = require(script.Parent.UI.AutoTickets)
local LetGo = require(script.Parent.UI.LetGo)
local GetOff = require(script.Parent.UI.GetOff)
local LeaveWarning = require(script.Parent.UI.LeaveWarning)
local FlightControls = require(script.Parent.UI.FlightControls)
local WorldUI = require(script.Parent.UI.WorldUI)
local TradingUI = require(script.Parent.UI.TradingUI)
local OrderTruck = require(script.Parent.OrderTruck)
local SuggestionUI = require(script.Parent.UI.SuggestionUI)
local TradeUI = require(script.Parent.UI.TradeUI)
local PlayerCard = require(script.Parent.UI.PlayerCard)
local BuildMode = require(script.Parent.Build.BuildMode)
local Building = require(script.Parent.Build.Building)
local Hammer = require(script.Parent.Build.Hammer)
local MapMode = require(script.Parent.Build.MapMode)
local Placement = require(script.Parent.Build.Placement)
local AnimalPlacer = require(script.Parent.Build.AnimalPlacer)
local Chase = require(script.Parent.Chase.Controller)
local Scout = require(script.Parent.Chase.Scout)
local World1 = require(script.Parent.World1)
local AbandonedMine = require(script.Parent.AbandonedMine)
local LinkPortal = require(script.Parent.LinkPortal)
local World2Light = require(script.Parent.World2Light)
local Training = require(script.Parent.Training.Controller)
local LevelUp = require(script.Parent.LevelUp)
local Emotes = require(script.Parent.Emotes)
local Music = require(script.Parent.Music)
local RebirthGuide = require(script.Parent.RebirthGuide)
local ChangelogGuide = require(script.Parent.ChangelogGuide)
local TutorialGuide = require(script.Parent.Tutorial.Guide)
local BuildLesson = require(script.Parent.Tutorial.BuildLesson)

local App = {}
local started = false

local function teleportHome()
	if Training.isPlaying() then
		return
	end
	if not State.current.plotId and Places.holds(Worlds.HOME) then
		Notifications.show(if State.received then "You don't have a farm yet - they are all taken right now." else "Still loading your farm...", "info")
		return
	end
	LeaveWarning.check(function()
		Window.close()
		local plot = State.plotInfo()
		local result = Loading.travel("Going to your farm...", plot and plot.cframe.Position, function()
			return Net.call("TeleportHome", {})
		end)
		if result and result.ok then
			Notifications.show("Welcome home!", "success")
		end
	end)
end

-- Market button / K: straight into the farmers market square.
App.MARKET_SHOP_ID = "market"
local function travelToMarket()
	if Training.isPlaying() then
		return
	end
	if BuildMode.active then
		BuildMode.exit()
	end
	LeaveWarning.check(function()
		Window.close()
		local result = Loading.travel("Going to the market...", WorldLayout.MARKET_CENTER, function()
			return Net.call("TeleportToShop", { shopId = App.MARKET_SHOP_ID })
		end)
		if result and result.ok then
			Notifications.show("Welcome to the farmers market!", "success")
		end
	end)
end
App.travelToMarket = travelToMarket

-- Admin menu: to another player, wherever they are.
local function visitPlayer(other: Player)
	if Training.isPlaying() then
		return
	end
	if BuildMode.active then
		BuildMode.exit()
	end
	local function go()
		Window.close()
		-- Nil when they are too far off for this computer to know where.
		local root = other.Character and other.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local result = Loading.travel(string.format("Going to %s...", other.DisplayName), root and root.Position, function()
			return Net.call("AdminVisit", { userId = other.UserId })
		end)
		if result and result.ok then
			Notifications.show(string.format("You're with %s.", other.DisplayName), "success")
		end
	end
	-- Admins have tickets without end, so only an animal on the lasso is worth a question.
	if Context.player:GetAttribute("LeadingAnimal") then
		LeaveWarning.check(go)
	else
		go()
	end
end

-- Admin menu: another player to you.
local function bringPlayer(other: Player)
	local result = Net.call("AdminBring", { userId = other.UserId })
	if result.ok then
		Notifications.show(string.format("%s is here.", other.DisplayName), "success")
	end
end

local function devCoins()
	local result = Net.call("DevAddCoins", {})
	if result.ok then
		Notifications.show("+100,000 coins (Studio only)", "success")
	end
end

-- Pixels round an animal's middle that count as a click or tap on it, however
-- small it looks: a fingertip needs more than a mouse.
local CLICK_RADIUS, TAP_RADIUS = 24, 44
local PICK_RANGE = 900
local PLAYER_RANGE = 300

local function mayInspect(): boolean
	-- With a crate in your arms a click opens that.
	return not (BuildMode.active or AnimalPlacer.active or MapMode.active or Training.isPlaying() or Chase.isBusy() or CrateHands.held() or CrateShow.watching() or RocketShow.riding())
end

-- The animal on or near a click, and what shows how it is doing. A few have nothing
-- to show, but the click was still for it and not for what is behind.
local function animalAt(point: Vector2, radius: number, range: number?, onlyOnIt: boolean?): (Model?, ((Model) -> ())?)
	local mine, wild = AnimalPanel.animals(), Scout.animals()
	local all = table.clone(wild)
	local farm = workspace:FindFirstChild("FarmAnimals")
	for _, model in if farm then farm:GetChildren() else {} do
		if model:IsA("Model") then
			table.insert(all, model)
		end
	end
	local animal = AnimalPick.at(point, radius, all, range or PICK_RANGE, onlyOnIt)
	if not animal then
		return nil, nil
	end
	return animal, if table.find(mine, animal) then AnimalPanel.show elseif table.find(wild, animal) then Scout.show elseif table.find(AnimalPanel.theirs(), animal) then AnimalPanel.show else nil
end

-- Only one thing at a time shows how it is doing: this closes the animal's or the player's.
local function closeLooks()
	AnimalPanel.hide()
	Scout.release()
	PlayerCard.hide()
end

local function showAnimal(animal: Model, show: (Model) -> ())
	PlayerCard.hide()
	if show == AnimalPanel.show then
		Scout.release()
	else
		AnimalPanel.hide()
	end
	show(animal)
end

-- The animal a click was for when it is on something placed too, which is in front of
-- it, behind it or right beside it.
--   On an item: only an animal that is clicked itself, in front of the item.
--   On a fence or the barn, which are behind and around everything: one near the click
--   counts as well, unless it is the one already showing. Then the click is to get away.
local function animalOver(point: Vector2, radius: number, hit: Instance, item: Model): (Model?, ((Model) -> ())?)
	local well = item:FindFirstChild("Well")
	local onWell = well ~= nil and hit:IsDescendantOf(well)
	if Placement.isFence(item) or (item == Placement.barnModelFrom(hit) and not onWell) then
		local animal, show = animalAt(point, radius)
		if not animal or (animal ~= AnimalPanel.shown() and animal ~= Scout.clicked()) then
			return animal, show
		end
	end
	local ray = Placement.screenRay(point, true)
	return animalAt(point, radius, ray and Placement.seenAt(ray, if onWell then well :: any else item), true)
end

-- The other player on or near a click.
local function playerAt(point: Vector2, radius: number, range: number, onlyOnThem: boolean?): Player?
	local characters, who = {}, {}
	for _, other in Players:GetPlayers() do
		if other ~= Context.player and other.Character then
			table.insert(characters, other.Character)
			who[other.Character] = other
		end
	end
	local character = AnimalPick.at(point, radius, characters, range, onlyOnThem)
	return if character then who[character] else nil
end

-- The player a click is right on, with no animal and none of the placed things in front of them.
-- A fence is looked past, as for an animal. item: what the click is on besides them.
local function playerOver(point: Vector2, item: Model?): Player?
	local ray = Placement.screenRay(point, true)
	if not ray then
		return nil
	end
	local range = PLAYER_RANGE
	if item and not Placement.isFence(item) then
		range = math.min(range, Placement.seenAt(ray, item) or range)
	end
	local other = playerAt(point, 0, range, true)
	if not other then
		return nil
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	local list: { Instance } = { other.Character :: Model }
	for _, name in { "FarmAnimals", "WildAnimals" } do
		local folder = workspace:FindFirstChild(name)
		if folder then
			table.insert(list, folder)
		end
	end
	params.FilterDescendantsInstances = list
	local first = workspace:Raycast(ray.Origin, ray.Direction.Unit * range, params)
	return if first and first.Instance:IsDescendantOf(other.Character :: Model) then other else nil
end

-- Outside build mode a click on another player shows their card, a click on or near one of your animals shows how it is
-- doing, one on somebody else's its name and size, a click on or near a wild one shows its Speed and Strength, a click on
-- something you placed opens build mode with it selected, and a click on your barn
-- shows how much space it gives. Any well shows its tier.
-- livingOnly: just animals and players. notPlayers: build mode saw what the click is for.
local function inspectAt(point: Vector2, radius: number, livingOnly: boolean, notPlayers: boolean?)
	if not mayInspect() then
		return
	end
	local ray = if livingOnly then nil else Placement.screenRay(point, true)
	local result = ray and Placement.raycast(ray, "select", nil)
	local model, plot = nil :: Model?, nil :: Model?
	if result then
		model, plot = Placement.placedModelFrom(result.Instance)
	end
	local other = if notPlayers then nil else playerOver(point, model)
	if other then
		PlayerCard.show(other)
		return
	end
	local animal, show
	if result and model then
		animal, show = animalOver(point, radius, result.Instance, model)
	else
		animal, show = animalAt(point, radius)
	end
	if animal then
		if show then
			showAnimal(animal, show)
		end
		return
	end
	if not result or not model then
		-- A miss by a few pixels still counts when there is nothing else there.
		other = if notPlayers then nil else playerAt(point, radius, PLAYER_RANGE)
		if other then
			PlayerCard.show(other)
		end
		return
	end
	if BuildMode.edit(model, plot, point) then
		Scout.release()
		return
	end
	if Placement.isFence(model) then
		EnclosurePopup.show(model, point)
	elseif model == Placement.barnModelFrom(result.Instance) then
		local well = model:FindFirstChild("Well")
		if well and result.Instance:IsDescendantOf(well) then
			local isMine = plot ~= nil and plot:GetAttribute("PlotId") == State.current.plotId
			EnclosurePopup.showWell(well, point, isMine)
		else
			EnclosurePopup.showBarn(model, point)
		end
	end
	if EnclosurePopup.isOpen() then
		closeLooks()
	end
end

function App.start(player: Player?)
	PathReady.start() -- before the first farm comes in
	if started then
		return
	end
	started = true
	local localPlayer = player or Players.LocalPlayer
	Context.player = localPlayer
	Context.playerGui = localPlayer:FindFirstChildOfClass("PlayerGui") or localPlayer:WaitForChild("PlayerGui")

	Loading.start(localPlayer)

	Net.setErrorHandler(function(message, kind)
		Notifications.show(message, kind)
	end)
	Notifications.init()
	RestartNotice.start(localPlayer)
	Window.init()

	local function toggleEmotes()
		if Training.isPlaying() or Chase.isBusy() then
			return
		end
		if BuildMode.active then
			BuildMode.exit()
		end
		EmoteMenu.toggle()
	end

	local function toggleTrade()
		if Training.isPlaying() or Chase.isBusy() then
			return
		end
		if BuildMode.active then
			BuildMode.exit()
		end
		TradeUI.toggle()
	end
	Hud.init({
		onInventory = function()
			if Training.isPlaying() then
				return
			end
			Inventory.toggle()
		end,
		onMarket = travelToMarket,
		onHome = teleportHome,
		onRebirth = function()
			if Training.isPlaying() then
				if State.current.rebirth.ready then
					RebirthGuide.go() -- there is no more XP to lose in the round
				end
				return
			end
			if BuildMode.active then
				BuildMode.exit()
			end
			RebirthMenu.toggle()
		end,
		onShop = function()
			if Training.isPlaying() then
				return
			end
			if BuildMode.active then
				BuildMode.exit()
			end
			ShopMenu.toggle()
		end,
		onIndex = function()
			if Training.isPlaying() then
				return
			end
			if BuildMode.active then
				BuildMode.exit()
			end
			IndexWindow.toggle()
		end,
		onNews = function()
			if Training.isPlaying() then
				return
			end
			if BuildMode.active then
				BuildMode.exit()
			end
			ChangelogMenu.toggle()
		end,
		onSettings = function()
			if Training.isPlaying() then
				return
			end
			if BuildMode.active then
				BuildMode.exit()
			end
			SettingsMenu.toggle()
		end,
		onEmotes = toggleEmotes,
		onTrade = toggleTrade,
		onDevCoins = devCoins,
	})

	-- flight (F / admin menu / mobile buttons)
	Flight.init(localPlayer)
	FlightControls.init()
	AdminPanel.init(visitPlayer, bringPlayer, function()
		if Training.isPlaying() or Chase.isBusy() or RocketShow.riding() then
			return
		end
		Building.stop()
		closeLooks()
		MapMode.start()
	end)
	MapMode.init()
	Hud.start({
		isFree = function()
			return mayInspect() and not NamingScreen.isOpen()
		end,
		isBusy = function()
			return Chase.isBusy() or Training.isPlaying() or RocketShow.riding()
		end,
		window = function()
			return Window.current and Window.current.holder
		end,
		closeWindow = function()
			if Window.current and not Window.current.keepOpen then
				Window.close()
			end
		end,
	})
	Flight.Changed:Connect(function(flying, fast)
		Hud.setFlying(flying, fast)
		FlightControls.setVisible(flying)
	end)
	BuildMode.Changed:Connect(function(active)
		Hud.setBuildActive(active)
		if active then
			EnclosurePopup.hide()
			AnimalPanel.hide()
			PlayerCard.hide()
			AnimalPlacer.stop()
			MapMode.stop()
		end
	end)
	-- A click in build mode does what it does outside when it is on an animal in
	-- front of the item there, or when there is nothing to select and it is near an
	-- animal or on someone else's well. (One click on a fence opens build
	-- mode, so without this the next click on an animal would go to what is behind.)
	-- Not for another player's animal: like a click on a player, that stays with building.
	BuildMode.onClick = function(point, hit, touch)
		local radius = if touch then TAP_RADIUS else CLICK_RADIUS
		local item, plot = Placement.placedModelFrom(hit)
		if item and (plot == State.plotModel() or Placement.isFence(item)) then
			local ray = Placement.screenRay(point, true)
			local animal, show = animalAt(point, radius, ray and Placement.seenAt(ray, item), true)
			if not animal or not show or table.find(AnimalPanel.theirs(), animal) then
				return false
			end
			BuildMode.exit()
			showAnimal(animal, show)
			return true
		end
		local near, show = animalAt(point, radius)
		if near and table.find(AnimalPanel.theirs(), near) then
			show = nil -- somebody else's farm is often in view behind yours
		end
		local barn = Placement.barnModelFrom(hit)
		local well = barn and barn:FindFirstChild("Well")
		if not show and not (well and hit:IsDescendantOf(well)) then
			return false
		end
		BuildMode.exit()
		inspectAt(point, radius, false, true)
		return true
	end
	local function placeAnimal(uid: string)
		if BuildMode.active then
			BuildMode.exit()
		end
		MapMode.stop()
		AnimalPanel.hide()
		AnimalPlacer.start(uid)
	end
	Inventory.setPlaceHandler(function(itemId)
		BuildMode.enter(itemId)
	end)
	Inventory.setAnimalPlaceHandler(placeAnimal)
	-- The same slot again stops placing.
	local placing: string? = nil
	Hotbar.start(localPlayer, {
		place = function(itemId)
			local session = BuildMode.getSession()
			if session and session.itemId == itemId then
				BuildMode.exit()
			else
				AnimalPlacer.stop()
				BuildMode.enter(itemId)
			end
		end,
		placeAnimal = function(uid)
			if AnimalPlacer.active and placing == uid then
				AnimalPlacer.stop()
			else
				placing = uid
				placeAnimal(uid)
			end
		end,
		away = function()
			return Chase.isBusy() or MapMode.active
		end,
	})

	-- network
	local welcomed = false
	Net.StateChanged:Connect(function(raw)
		State.set(raw)
		if not welcomed then
			welcomed = true
			local plotId, here = State.current.plotId, Places.here()
			local world = if here then Worlds.get(here) else nil
			if world then
				Notifications.show(string.format("Welcome to %s! H takes you home to your farm.", world.name), "success")
			elseif plotId and Loading.fromOtherPlace() then
				Notifications.show("Welcome home!", "success")
			elseif plotId then
				Notifications.show(string.format("Welcome to Farmerville! Your farm is Plot %d. I for your inventory, H to go home to it, K for the market.", plotId), "success")
			else
				Notifications.show("Welcome to Farmerville! Every farm is taken right now, but feel free to explore.", "info")
			end
			-- A player with no animals yet: where to begin, unless the tutorial says so.
			if not world and #State.current.animals == 0 and not State.current.isAdmin and State.current.tutorial.step == Tutorial.DONE then
				if State.current.freeTicket then
					Notifications.show(string.format("%s has a free Zone 1 ticket for you. Go through the portal beside the market to %s and get it from the booth there!", Worlds.TICKET_SELLER.name, (Worlds.get(1) :: Worlds.World).name), "info")
				elseif Worlds.ticketTotal(State.current.tickets) > 0 then
					Notifications.show("You have a zone ticket! Go through the portal beside the market and catch your first animal.", "info")
				end
			end
		end
	end)
	Net.Notify:Connect(function(message, kind)
		Notifications.show(message, kind)
	end)
	local function mayOpenCrate(): boolean
		return not (BuildMode.active or AnimalPlacer.active or MapMode.active or NamingScreen.isOpen() or Training.isPlaying() or Chase.isBusy())
	end
	CrateShow.start(localPlayer, mayOpenCrate) -- before the first event can come
	Net.init()

	-- shops
	ProximityPromptService.PromptTriggered:Connect(function(prompt, who)
		if who ~= localPlayer then
			return
		end
		local shopId = prompt:GetAttribute("ShopId")
		if shopId or prompt:GetAttribute("Trading") or prompt:GetAttribute("SuggestionBoard") then
			Building.stop() -- these open a window; TradingUI and SuggestionUI have their own
		end
		if type(shopId) == "string" then
			ShopWindow.open(shopId, prompt.Parent)
		end
		-- Other players' prompts are hidden, so this is always your own well.
		if prompt.Name == Water.WELL_UPGRADE_PROMPT then
			Building.stop()
			local well = prompt:FindFirstAncestor("Well")
			if well and mayInspect() then
				EnclosurePopup.showWell(well, nil, true)
			end
		end
	end)

	-- keyboard shortcuts and world clicks
	local mouseDown: Vector2? = nil
	UserInputService.InputBegan:Connect(function(input, processed)
		if input.UserInputType == Enum.UserInputType.MouseButton1 then
			mouseDown = if processed or not mayInspect() then nil else UserInputService:GetMouseLocation()
			return
		end
		if processed or input.UserInputType ~= Enum.UserInputType.Keyboard or NamingScreen.isOpen() or Training.isPlaying() or MapMode.active then
			return
		end
		local key = input.KeyCode
		if key == Enum.KeyCode.B then
			Window.close()
			BuildMode.toggle()
		elseif key == Enum.KeyCode.H then
			teleportHome()
		elseif key == Enum.KeyCode.K then
			travelToMarket()
		elseif key == Enum.KeyCode.U then
			if BuildMode.active then
				BuildMode.exit()
			end
			RebirthMenu.toggle()
		elseif key == Enum.KeyCode.P then
			if BuildMode.active then
				BuildMode.exit()
			end
			ShopMenu.toggle()
		elseif key == Enum.KeyCode.T and not BuildMode.active and not AnimalPlacer.active then -- T turns what is being placed
			toggleTrade()
		elseif key == Enum.KeyCode.J then
			if BuildMode.active then
				BuildMode.exit()
			end
			IndexWindow.toggle()
		elseif key == Enum.KeyCode.N then
			if BuildMode.active then
				BuildMode.exit()
			end
			ChangelogMenu.toggle()
		elseif key == Enum.KeyCode.L then
			if BuildMode.active then
				BuildMode.exit()
			end
			SettingsMenu.toggle()
		elseif key == Enum.KeyCode.C then
			toggleEmotes()
		end
		-- I (inventory) is below; F (flight) and V (fast flight) are handled by Flight
	end)
	-- Keys that Roblox uses too, taken before its own scripts hear them. (InputBegan
	-- can't do that: the camera would still get the key.)
	-- I zooms the camera in, and seven presses end in first person.
	local first = Enum.ContextActionPriority.High.Value
	ContextActionService:BindActionAtPriority("FV_Inventory", function(_, inputState: Enum.UserInputState)
		if UserInputService:GetFocusedTextBox() then
			return Enum.ContextActionResult.Pass
		end
		if inputState == Enum.UserInputState.Begin and not NamingScreen.isOpen() and not Training.isPlaying() and not MapMode.active then
			Inventory.toggle()
		end
		return Enum.ContextActionResult.Sink
	end, false, first, Enum.KeyCode.I)
	-- Shift turns on Shift Lock for players who have that setting, which holds the
	-- mouse in the middle. While placing things it means something else.
	ContextActionService:BindActionAtPriority("FV_NoShiftLock", function()
		return if BuildMode.active or AnimalPlacer.active or MapMode.active then Enum.ContextActionResult.Sink else Enum.ContextActionResult.Pass
	end, false, first, Enum.KeyCode.LeftShift, Enum.KeyCode.RightShift)
	UserInputService.InputEnded:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseButton1 then
			local down = mouseDown
			mouseDown = nil
			if down then
				local up = UserInputService:GetMouseLocation()
				if (up - down).Magnitude <= 8 then
					inspectAt(up, CLICK_RADIUS, false)
				end
			end
		end
	end)
	-- Where the thumbstick is, a tap only counts for animals and players.
	TouchTap.connect(mayInspect, function(point, onStick)
		inspectAt(point, TAP_RADIUS, onStick)
	end)

	-- respawns: nothing in the UI depends on the character, but leave build
	-- mode's ghost alone and just make sure windows are not stuck open
	localPlayer.CharacterAdded:Connect(function()
		EnclosurePopup.hide()
	end)

	Hammer.start(localPlayer, function()
		return not (Training.isPlaying() or Chase.isBusy() or NamingScreen.isOpen())
	end)
	WaterUI.start(localPlayer)
	FeedBag.start(localPlayer)
	CrateHands.start(localPlayer, mayOpenCrate)
	WorldUI.start(localPlayer)
	AutoTickets.start(localPlayer)
	LetGo.start(localPlayer)
	GetOff.start(localPlayer)
	TradingUI.start(localPlayer)
	OrderTruck.start(localPlayer)
	SuggestionUI.start(localPlayer)
	TradeUI.start(localPlayer, function()
		return Training.isPlaying() or Chase.isBusy()
	end, function()
		if BuildMode.active then
			BuildMode.exit()
		end
		AnimalPlacer.stop()
	end)
	PlayerCard.start(localPlayer, mayInspect, closeLooks)
	AnimalPanel.start(mayInspect, closeLooks)
	Emotes.start(localPlayer, mayInspect)
	EmoteMenu.start(function()
		return mayInspect() and not NamingScreen.isOpen()
	end)
	Animator.start()
	DecorClips.start()
	RocketShow.start(localPlayer)
	AnimalAnimator.start()
	AnimalSounds.start()
	BarnGates.start()
	GatePrompts.start(localPlayer)
	Fountain.start()
	WelcomeClouds.start()
	Harvest.start()
	NeedBubbles.start()
	TroughSigns.start()
	BoardText.start()
	Chase.start()
	local function minigame(): boolean
		return Chase.hasControls() or Training.isPlaying() or RocketShow.riding()
	end
	KeepWalking.start(localPlayer, minigame)
	Announcement.start(function()
		return minigame() or Chase.isBusy()
	end)
	FriendTravel.start(localPlayer)
	Riding.start(localPlayer, minigame)
	SaddleReady.start()
	Tack.start()
	RideGates.start(localPlayer)
	HopOn.start(localPlayer)
	PhoneMode.start(Chase.isBusy)
	Settings.start()
	require(script.Parent.Chase.Watch).start()
	Scout.start()
	World1.start(localPlayer)
	AbandonedMine.start()
	LinkPortal.start()
	World2Light.start()
	DayNight.start()
	MorningBonus.start(function()
		-- A chase, building and the minigames have their own buttons in that corner.
		return not (BuildMode.active or AnimalPlacer.active or MapMode.active or Chase.isBusy() or minigame())
	end, function()
		return not (LoadingScreen.isShown() or NamingScreen.isOpen() or Window.isOpen())
	end, function(on)
		LevelUp.hold("Morning", on)
	end)
	LevelUp.start()
	Training.start()
	Music.start(localPlayer)
	RebirthGuide.start(localPlayer)
	ChangelogGuide.start()
	TutorialGuide.start(localPlayer)
	BuildLesson.start()
end

return App
