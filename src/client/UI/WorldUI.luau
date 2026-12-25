-- The world portal's menu and the ticket seller's shop.
--   WorldUI.start(player)   hooks the two prompts (PortalPrompt, TicketPrompt),
--                           walking into the swirl, and the portal's glow
--   WorldUI.openPortal(portal) / WorldUI.openTickets(anchor, zoneId)
--   WorldUI.askAutoTicket(zoneId, position)   auto-buy: is the player sure?
--
-- The portals and booths are built by server/World/Portal.luau. Worlds, zones,
-- prices and the ticket limit come from Shared/Config/Worlds.luau.
local CollectionService = game:GetService("CollectionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Worlds = require(Shared.Config.Worlds)
local ZoneNeeds = require(Shared.ZoneNeeds)

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Notifications = require(script.Parent.Notifications)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Context = require(script.Parent.Parent.Context)
local Util = require(script.Parent.Parent.Util)

local WorldUI = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local PORTAL_TAG = "FV_WorldPortal"
local PORTAL_BLUE = Color3.fromRGB(72, 150, 236)

local function rootPart(): BasePart?
	local character = Context.player and Context.player.Character
	return character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function centred(props: { [string]: any }): TextLabel
	props.TextXAlignment = Enum.TextXAlignment.Center
	return C.label(props)
end

local CARD_GAP = 14
-- Equal cards side by side. With `count` above 4 the row scrolls sideways.
local function cardRow(win: any, top: number, count: number?): Frame
	local props = { Name = "Cards", Position = UDim2.fromOffset(0, top), Size = UDim2.new(1, 0, 1, -top), Parent = win.content } :: { [string]: any }
	local row: any
	if count and count > 4 then
		props.ScrollingDirection = Enum.ScrollingDirection.X
		props.AutomaticCanvasSize = Enum.AutomaticSize.None
		props.CanvasSize = UDim2.fromScale(count / 4, 0)
		row = C.scroll(props)
	else
		row = C.frame(props)
	end
	Theme.list(row, Enum.FillDirection.Horizontal, CARD_GAP, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Top)
	return row
end

local function card(row: Frame, order: number, count: number, style: string): Frame
	local _, body = C.panel({
		Name = "Card" .. order,
		Size = UDim2.new(1 / count, -math.ceil(CARD_GAP * (count - 1) / count), 1, -8),
		LayoutOrder = order,
		style = style,
		shadowStrength = 0.6,
		Parent = row,
	})
	Theme.padding(body, 14)
	return body
end

-- A turning swirl in the world's colour. Grey when the world isn't open.
local function swirlBadge(parent: Instance, color: Color3, win: any)
	local holder = C.frame({ Name = "Swirl", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0), Size = UDim2.fromOffset(112, 112), Parent = parent })
	for i, size in { 1, 0.78, 0.55, 0.3 } do
		local ring = C.frame({
			Name = "Ring" .. i,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromScale(size, size),
			BackgroundTransparency = 0,
			BackgroundColor3 = Color3.new(1, 1, 1),
			Parent = holder,
		})
		Theme.corner(ring, 999)
		local g = Theme.gradient(ring, Theme.shade(color, 0.15 + i * 0.15), Theme.shade(color, -0.5 + i * 0.1), 0)
		if i == 1 then
			Theme.stroke(ring, Color3.fromRGB(140, 140, 166), 6)
		end
		local turn = TweenService:Create(g, TweenInfo.new(9 - i * 1.7, Enum.EasingStyle.Linear, Enum.EasingDirection.In, -1), { Rotation = 360 })
		turn:Play()
		win.maid:give(function()
			turn:Cancel()
		end)
	end
end

---------------------------------------------------------------------------
-- Travelling
---------------------------------------------------------------------------
local flash: Frame? = nil
local travelling = false

local function travelTo(world: Worlds.World)
	if travelling then
		return
	end
	travelling = true
	Window.close()
	if not flash then
		local _, root = C.screen("FV_PortalFlash", 60, true)
		local f = C.frame({ Name = "Flash", Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(1, 1, 1), Parent = root })
		Theme.gradientSeq(f, { { 0, Color3.fromRGB(190, 232, 255) }, { 0.5, Color3.fromRGB(70, 150, 240) }, { 1, Color3.fromRGB(190, 232, 255) } }, 35)
		flash = f
	end
	local screen = flash :: Frame
	Theme.tween(screen, 0.35, { BackgroundTransparency = 0 }).Completed:Wait()
	local result = Net.call("UsePortal", { worldId = world.id })
	if result.ok then
		task.wait(0.25) -- the character's new position reaches us just after the reply
		Notifications.show("Welcome to " .. world.name .. "!", "success")
	end
	Theme.tween(screen, 0.6, { BackgroundTransparency = 1 })
	travelling = false
end

---------------------------------------------------------------------------
-- Portal menu
---------------------------------------------------------------------------
function WorldUI.openPortal(portal: Model)
	local here = portal:GetAttribute("WorldId")
	local hereWorld = Worlds.get(here)
	if travelling or not hereWorld then
		return
	end
	local win = Window.open({
		name = "WorldPortal",
		title = "World Portal",
		subtitle = "You are in " .. hereWorld.name .. ". Where to?",
		accent = PORTAL_BLUE,
		width = 860,
		height = 500,
		build = function(win)
			local row = cardRow(win, 0)
			local order = 0
			for _, world in Worlds.LIST do
				-- In the farm world: Worlds 1 to 3. In a world: home takes its place.
				if world.id == here then
					continue
				end
				order += 1
				local open = State.current.worlds[tostring(world.id)] == true
				local body = card(row, order, #Worlds.LIST - 1, "card")
				swirlBadge(body, if open then world.color else Color3.fromRGB(176, 182, 188), win)
				centred({ Text = world.name, FontFace = Fonts.headingHeavy, TextSize = 24, Position = UDim2.fromOffset(0, 124), Parent = body })
				centred({ Text = if open then world.theme else "Coming soon", FontFace = Fonts.bodyBold, TextSize = 17, TextColor3 = Colors.textDim, Position = UDim2.fromOffset(0, 154), Parent = body })
				centred({ Text = world.blurb, TextSize = 16, TextColor3 = Colors.textDim, Position = UDim2.fromOffset(0, 182), Size = UDim2.new(1, 0, 0, 60), TextYAlignment = Enum.TextYAlignment.Top, Parent = body })
				local _, go = C.button({
					Name = "Go",
					text = if not open then "Coming soon" elseif world.id == Worlds.HOME then "Go home" else "Travel",
					style = "blue",
					textSize = 20,
					AnchorPoint = Vector2.new(0.5, 1),
					Position = UDim2.fromScale(0.5, 1),
					Size = UDim2.new(1, 0, 0, 50),
					Parent = body,
					onClick = function()
						travelTo(world)
					end,
				})
				go.setEnabled(open)
			end
		end,
	})
	Window.closeWhenFar(win, portal:GetPivot().Position)
end

---------------------------------------------------------------------------
-- Ticket shop
---------------------------------------------------------------------------
-- Asks if the player is sure about a ticket for a zone where they can't match any animal.
local function askTooHard(zone: Worlds.Zone, position: Vector3, yes: () -> (), no: (() -> ())?)
	local needs = ZoneNeeds.of(zone.id) :: ZoneNeeds.Needs
	local levels = State.current.levels
	local win = Window.open({
		name = "TicketWarning",
		title = "Are you sure?",
		subtitle = zone.name .. " ticket",
		accent = Colors.coral,
		stall = {},
		width = 560,
		height = 390,
		build = function(win)
			local note = C.frame({ Name = "Note", Size = UDim2.new(1, 0, 1, -64), Parent = win.content })
			Theme.paper(note, 10)
			centred({
				Name = "Warning",
				Text = string.format("The animals in %s are too strong for you right now.", zone.name),
				FontFace = Fonts.bodyBold,
				TextSize = 20,
				TextColor3 = Colors.woodText,
				Position = UDim2.fromOffset(14, 8),
				Size = UDim2.new(1, -28, 0, 50),
				Parent = note,
			})
			centred({
				Name = "Needs",
				Text = string.format("Easiest animal: %s. It needs Speed %d and Strength %d.", needs.name, needs.speed, needs.strength),
				TextSize = 18,
				TextColor3 = Colors.woodText,
				Position = UDim2.fromOffset(14, 58),
				Size = UDim2.new(1, -28, 0, 44),
				Parent = note,
			})
			centred({
				Name = "Yours",
				Text = string.format("You have Speed %d and Strength %d.", levels.speed.level, levels.strength.level),
				FontFace = Fonts.bodyBold,
				TextSize = 18,
				TextColor3 = Colors.woodBad,
				Position = UDim2.fromOffset(14, 106),
				Size = UDim2.new(1, -28, 0, 26),
				Parent = note,
			})
			local function choice(name: string, text: string, style: string, side: number, onClick: () -> ())
				C.button({
					Name = name,
					text = text,
					style = style,
					textSize = 20,
					AnchorPoint = Vector2.new(side, 1),
					Position = UDim2.fromScale(side, 1),
					Size = UDim2.new(0.5, -7, 0, 50),
					Parent = win.content,
					onClick = onClick,
				})
			end
			choice("No", "Not yet", "wood", 0, function()
				win.close()
				if no then
					no()
				end
			end)
			choice("Yes", string.format("Buy for %s", Util.commas(zone.price)), "woodOn", 1, function()
				win.close()
				yes()
			end)
		end,
	})
	Window.closeWhenFar(win, position)
end

-- Auto-buy is on and the player is at the gate of a zone that is too hard for them.
function WorldUI.askAutoTicket(zoneId: number, position: Vector3)
	local zone = Worlds.zone(1, zoneId)
	if zone then
		askTooHard(zone, position, function()
			if Net.call("AllowAutoTicket", { worldId = 1, zoneId = zoneId }).ok then
				Notifications.show(string.format("Walk through the gate to buy your %s ticket and go in.", zone.name), "success")
			end
		end)
	end
end

-- `zoneId`: the zone at whose gate the booth stands. Its ticket is in view first.
function WorldUI.openTickets(anchor: BasePart, zoneId: number?)
	local seller = Worlds.TICKET_SELLER
	local world = Worlds.get(1) :: Worlds.World
	local win = Window.open({
		name = "Tickets",
		title = seller.name .. "'s " .. seller.title,
		subtitle = seller.tagline,
		accent = seller.accent,
		stall = { figure = seller.figure },
		width = math.clamp(60 + 265 * #world.zones, 860, 1120),
		height = 620,
		build = function(win)
			local carrying = C.label({ Name = "Carrying", FontFace = Fonts.western, TextSize = 19, TextColor3 = Colors.woodText, Size = UDim2.new(1, -210, 0, 44), Position = UDim2.fromOffset(4, 0), Parent = win.content })
			local setting = false
			local _, auto = C.button({
				Name = "AutoBuy",
				style = "wood",
				textSize = 18,
				AnchorPoint = Vector2.new(1, 0),
				Position = UDim2.fromScale(1, 0),
				Size = UDim2.fromOffset(190, 44),
				Parent = win.content,
				onClick = function()
					if setting then
						return
					end
					setting = true
					local on = not State.current.autoTickets
					local result = Net.call("SetAutoTickets", { on = on })
					setting = false
					if result.ok then
						Notifications.show(if on then "Auto-buy is on. Walk through a gate and its ticket is bought for you." else "Auto-buy is off.", "success")
					end
				end,
			})
			local row = cardRow(win, 54, #world.zones)
			if zoneId and row:IsA("ScrollingFrame") then
				-- After the layout, when the row knows how wide it is.
				task.defer(function()
					row.CanvasPosition = Vector2.new((zoneId - 1) * row.AbsoluteCanvasSize.X / #world.zones, 0)
				end)
			end
			local refreshers = {}
			for i, zone in world.zones do
				local body = card(row, i, #world.zones, "paper")
				local ready = State.current.ticketsOnSale[Worlds.ticketKey(world.id, zone.id)] == true

				local lift = if win.short then 24 else 0 -- a lower ticket, and all under it moves up
				-- the ticket itself, with a notch at each side
				local ticket = C.frame({
					Name = "Ticket",
					AnchorPoint = Vector2.new(0.5, 0),
					Position = UDim2.new(0.5, 0, 0, 4),
					Size = UDim2.new(1, -16, 0, 96 - lift),
					BackgroundTransparency = 0,
					BackgroundColor3 = Color3.new(1, 1, 1),
					ClipsDescendants = true,
					Parent = body,
				})
				Theme.corner(ticket, 10)
				local tint = if ready then world.color else Color3.fromRGB(176, 182, 188)
				Theme.gradient(ticket, Theme.tint(tint, 0.45), Theme.tint(tint, 0.2))
				for _, x in { 0, 1 } do
					local notch = C.frame({ Name = "Notch", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(x, 0.5), Size = UDim2.fromOffset(26, 26), BackgroundTransparency = 0, BackgroundColor3 = Colors.paperTop, Parent = ticket })
					Theme.corner(notch, 999)
				end
				centred({ Text = string.upper(world.name), FontFace = Fonts.bodyBold, TextSize = 15, Position = UDim2.fromOffset(0, 16 - lift / 2), Parent = ticket })
				centred({ Text = zone.name, FontFace = Fonts.western, TextSize = 32, Position = UDim2.fromOffset(0, 38 - lift / 2), Size = UDim2.new(1, 0, 0, 40), Parent = ticket })

				centred({ Text = zone.blurb, TextSize = 16, TextColor3 = Colors.woodTextDim, Position = UDim2.fromOffset(0, 108 - lift), Parent = body })
				local covers = if zone.id == 1 then "For one trip" elseif zone.id == 2 then "On top of the Zone 1 ticket" else string.format("On top of Zones 1 to %d", zone.id - 1)
				centred({ Name = "Covers", Text = covers, TextSize = 16, TextColor3 = Colors.woodTextDim, Position = UDim2.fromOffset(0, 130 - lift), Parent = body })
				local owned = centred({ Name = "Owned", FontFace = Fonts.bodyBold, TextSize = 18, Position = UDim2.fromOffset(0, 160 - lift), Parent = body })
				-- What you need to catch something there, so nobody buys a ticket too early.
				local needs = ZoneNeeds.of(zone.id)
				local needed: TextLabel? = nil
				if needs then
					centred({ Name = "Easiest", Text = "Easiest animal: " .. needs.name, TextSize = 16, TextColor3 = Colors.woodTextDim, Position = UDim2.fromOffset(0, 190 - lift), Parent = body })
					needed = centred({ Name = "Needed", Text = string.format("Speed %d, Strength %d", needs.speed, needs.strength), FontFace = Fonts.bodyBold, TextSize = 18, Position = UDim2.fromOffset(0, 211 - lift), Parent = body })
					centred({ Name = "Hardest", Text = string.format("Up to Speed %d, Strength %d", needs.topSpeed, needs.topStrength), TextSize = 15, TextColor3 = Colors.woodTextDim, Position = UDim2.fromOffset(0, 234 - lift), Parent = body })
				end
				local price, priceApi = C.price(zone.price, { textSize = 24, color = Colors.woodText })
				price.AnchorPoint = Vector2.new(0.5, 1)
				price.Position = UDim2.new(0.5, 0, 1, -64)
				price.Visible = ready
				price.Parent = body

				local buying = false
				local refresh
				local _, buy = C.button({
					Name = "Buy",
					style = "woodOn",
					textSize = 20,
					AnchorPoint = Vector2.new(0.5, 1),
					Position = UDim2.fromScale(0.5, 1),
					Size = UDim2.new(1, 0, 0, 50),
					Parent = body,
					onClick = function()
						if buying then
							return
						end
						local levels = State.current.levels
						local free = zone.id == 1 and State.current.freeTicket
						if not free and ZoneNeeds.tooHard(zone.id, levels.speed.level, levels.strength.level) then
							local function back()
								WorldUI.openTickets(anchor, zone.id)
							end
							askTooHard(zone, anchor.Position, function()
								local result = Net.call("BuyTicket", { worldId = world.id, zoneId = zone.id, confirmed = true })
								if result.ok then
									Notifications.show(zone.name .. " ticket added. It's used when you walk in.", "success")
								end
								back()
							end, back)
							return
						end
						buying = true
						refresh()
						local result = Net.call("BuyTicket", { worldId = world.id, zoneId = zone.id })
						buying = false
						if result.ok then
							Notifications.show(zone.name .. " ticket added. It's used when you walk in.", "success")
						end
						if not win.closed then
							refresh()
						end
					end,
				})
				function refresh()
					local tickets = State.current.tickets
					local count = tickets[Worlds.ticketKey(world.id, zone.id)] or 0
					local cost = if zone.id == 1 and State.current.freeTicket then 0 else zone.price
					local full = cost > 0 and Worlds.ticketTotal(tickets) >= Worlds.MAX_TICKETS
					local afford = State.current.coins >= cost
					local admin = State.current.isAdmin
					owned.Text = if ready and admin then "You have unlimited" elseif ready then "You have " .. count else "Coming soon"
					priceApi.set(cost, afford)
					if needs and needed then
						local levels = State.current.levels
						local able = levels.speed.level >= needs.speed and levels.strength.level >= needs.strength
						needed.TextColor3 = if able then Colors.woodGood else Colors.woodBad
					end
					buy.setText(if not ready then "Coming soon" elseif admin then "Unlimited" elseif buying then "Buying..." elseif full then "Tickets full" elseif not afford then "Not enough coins" elseif cost == 0 then "Take free ticket" else "Buy ticket")
					buy.setEnabled(ready and not admin and not buying and not full and afford)
				end
				table.insert(refreshers, refresh)
			end

			local function refreshAll()
				local levels = State.current.levels
				local held = if State.current.isAdmin then "Admins have unlimited tickets" else string.format("Carrying %d of %d tickets", Worlds.ticketTotal(State.current.tickets), Worlds.MAX_TICKETS)
				carrying.Text = string.format("%s  ·  You: Speed %d, Strength %d", held, levels.speed.level, levels.strength.level)
				auto.setText(if State.current.isAdmin then "Auto-buy: not needed" elseif State.current.autoTickets then "Auto-buy: on" else "Auto-buy: off")
				auto.setStyle(if State.current.autoTickets then "woodOn" else "wood")
				auto.setEnabled(not State.current.isAdmin)
				for _, refresh in refreshers do
					refresh()
				end
			end
			refreshAll()
			win.maid:give(State.Changed:Connect(refreshAll))
		end,
	})
	Window.closeWhenFar(win, anchor.Position)
end

---------------------------------------------------------------------------
-- Prompts, walking into the swirl, and the breathing glow
---------------------------------------------------------------------------
local started = false

-- The portal whose swirl the player is pressed up against, if any.
local function touchedPortal(position: Vector3): Model?
	for _, portal in CollectionService:GetTagged(PORTAL_TAG) do
		local gate = portal:FindFirstChild("Gate")
		if gate and gate:IsA("BasePart") then
			local p = gate.CFrame:PointToObjectSpace(position)
			if math.abs(p.X) < 6 and math.abs(p.Y) < 8 and math.abs(p.Z) < 1.9 then
				return portal
			end
		end
	end
	return nil
end

local function breathe(portal: Instance)
	local info = TweenInfo.new(1.8, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true)
	local function glow(d: Instance)
		if d:IsA("PointLight") and d.Parent and d.Parent.Name == "Light" then
			TweenService:Create(d, info, { Brightness = d.Brightness * 1.7, Range = d.Range + 4 }):Play()
		elseif d:IsA("BasePart") and d.Name == "Runes" then
			TweenService:Create(d, info, { Color = Color3.fromRGB(28, 104, 190) }):Play()
		end
	end
	for _, d in portal:GetDescendants() do
		glow(d)
	end
	portal.DescendantAdded:Connect(glow)
end

function WorldUI.start(player: Player)
	if started then
		return
	end
	started = true

	ProximityPromptService.PromptTriggered:Connect(function(prompt, who)
		if who ~= player then
			return
		end
		if prompt.Name == "PortalPrompt" then
			local portal = prompt:FindFirstAncestorOfClass("Model")
			if portal then
				WorldUI.openPortal(portal)
			end
		elseif prompt.Name == "TicketPrompt" and prompt.Parent and prompt.Parent:IsA("BasePart") then
			local npc = prompt:FindFirstAncestorOfClass("Model")
			WorldUI.openTickets(prompt.Parent, npc and npc:GetAttribute("Zone") :: number?)
		end
	end)

	CollectionService:GetInstanceAddedSignal(PORTAL_TAG):Connect(breathe)
	for _, portal in CollectionService:GetTagged(PORTAL_TAG) do
		breathe(portal)
	end

	-- Walking into the swirl opens the menu once, until the player steps back.
	local inside = false
	task.spawn(function()
		while true do
			task.wait(0.15)
			local root = rootPart()
			local portal = root and touchedPortal(root.Position)
			if portal and not inside and ProximityPromptService.Enabled and not Window.isOpen() then
				WorldUI.openPortal(portal)
			end
			inside = portal ~= nil
		end
	end)
end

return WorldUI
