-- The ticket seller's shop, and what opens it and the world portal's menu (PortalMenu.luau).
--   WorldUI.start(player)   hooks the two prompts (PortalPrompt, TicketPrompt),
--                           walking into the swirl, and the portal's glow
--   WorldUI.openTickets(anchor, zoneId, worldId)   that world's tickets
--   WorldUI.breathe(portal)   makes its light and runes glow in and out. Returns the tweens, to stop it
--   WorldUI.askAutoTicket(zoneId, position, worldId)   auto-buy: is the player sure?
--
-- The portals and booths are built by server/World/Portal.luau. Worlds, zones,
-- prices and the ticket limit come from Shared/Config/Worlds.luau.
local CollectionService = game:GetService("CollectionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Worlds = require(Shared.Config.Worlds)
local OpenZones = require(Shared.OpenZones)
local ZoneNeeds = require(Shared.ZoneNeeds)

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local AreYouSure = require(script.Parent.AreYouSure)
local AutoTickets = require(script.Parent.AutoTickets)
local PortalMenu = require(script.Parent.PortalMenu)
local Window = require(script.Parent.Window)
local Notifications = require(script.Parent.Notifications)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Building = require(script.Parent.Parent.Build.Building)
local Context = require(script.Parent.Parent.Context)
local Util = require(script.Parent.Parent.Util)

local WorldUI = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local PORTAL_TAG = "FV_WorldPortal"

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

---------------------------------------------------------------------------
-- Ticket shop
---------------------------------------------------------------------------
-- Asks if the player is sure about a ticket for a zone where they can't match any animal.
local function askTooHard(worldId: number, zone: Worlds.Zone, position: Vector3, yes: () -> (), no: (() -> ())?)
	local needs = ZoneNeeds.of(OpenZones.number(worldId, zone.id)) :: ZoneNeeds.Needs
	local levels = State.current.levels
	local win = AreYouSure.ask({
		name = "TicketWarning",
		subtitle = zone.name .. " ticket",
		warning = string.format("The animals in %s are too strong for you right now.", zone.name),
		detail = string.format("Easiest animal: %s. It needs Speed %d and Strength %d.", needs.name, needs.speed, needs.strength),
		last = string.format("You have Speed %d and Strength %d.", levels.speed.level, levels.strength.level),
		noText = "Not yet",
		yesText = string.format("Buy for %s", Util.commas(zone.price)),
		yes = yes,
		no = no,
	})
	Window.closeWhenFar(win, position)
end

-- Auto-buy is on and the player is at the gate of a zone that is too hard for them.
function WorldUI.askAutoTicket(zoneId: number, position: Vector3, worldId: number)
	Building.stop()
	local zone = Worlds.zone(worldId, zoneId)
	if zone then
		askTooHard(worldId, zone, position, function()
			if Net.call("AllowAutoTicket", { worldId = worldId, zoneId = zoneId }).ok then
				Notifications.show(string.format("Walk through the gate to buy your %s ticket and go in.", zone.name), "success")
			end
		end)
	end
end

-- `zoneId` and `worldId`: the zone at whose gate the booth stands. Its ticket is in view first.
function WorldUI.openTickets(anchor: BasePart, zoneId: number?, worldId: number?)
	Building.stop()
	local seller = Worlds.TICKET_SELLER
	local world = Worlds.get(worldId or 1) :: Worlds.World
	local win = Window.open({
		name = "Tickets",
		title = seller.name .. "'s " .. seller.title,
		subtitle = seller.tagline,
		accent = seller.accent,
		stall = { figure = seller.figure },
		width = math.clamp(60 + 265 * #world.zones, 860, 1120),
		height = 620,
		build = function(win)
			local carrying = C.label({ Name = "Carrying", FontFace = Fonts.western, TextSize = 19, TextColor3 = Colors.woodText, Size = UDim2.new(1, -250, 0, 44), Position = UDim2.fromOffset(4, 0), Parent = win.content })
			local _, stopAuto = AutoTickets.button({
				Name = "AutoBuy",
				textSize = 18,
				AnchorPoint = Vector2.new(1, 0),
				Position = UDim2.fromScale(1, 0),
				Size = UDim2.fromOffset(230, 44),
				Parent = win.content,
			})
			win.maid:give(stopAuto)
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
				local number = OpenZones.number(world.id, zone.id)
				local needs = ZoneNeeds.of(number)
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

				-- Side by side, also without a ticket to give back: Buy must not turn into Refund under a second tap.
				local buying, refunding = false, false
				local refresh
				local _, buy = C.button({
					Name = "Buy",
					style = "woodOn",
					textSize = 20,
					AnchorPoint = Vector2.new(0, 1),
					Position = UDim2.fromScale(0, 1),
					Size = UDim2.new(0.5, -4, 0, 50),
					Parent = body,
					onClick = function()
						if buying or refunding then
							return
						end
						local levels = State.current.levels
						local free = number == 1 and State.current.freeTicket
						if not free and ZoneNeeds.tooHard(number, levels.speed.level, levels.strength.level) then
							local function back()
								WorldUI.openTickets(anchor, zone.id, world.id)
							end
							askTooHard(world.id, zone, anchor.Position, function()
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
				local _, refund = C.button({
					Name = "Refund",
					style = "wood",
					textSize = 18,
					AnchorPoint = Vector2.new(1, 1),
					Position = UDim2.fromScale(1, 1),
					Size = UDim2.new(0.5, -4, 0, 50),
					Parent = body,
					onClick = function()
						if buying or refunding then
							return
						end
						refunding = true
						refresh()
						local result = Net.call("RefundTicket", { worldId = world.id, zoneId = zone.id })
						refunding = false
						if result.ok then
							Notifications.show(string.format("%s ticket sold back for %s coins.", zone.name, Util.commas(result.coins)), "success")
						end
						if not win.closed then
							refresh()
						end
					end,
				})
				function refresh()
					local tickets = State.current.tickets
					local count = tickets[Worlds.ticketKey(world.id, zone.id)] or 0
					local cost = if number == 1 and State.current.freeTicket then 0 else zone.price
					local full = cost > 0 and Worlds.ticketTotal(tickets, world.id) >= Worlds.MAX_TICKETS
					local afford = State.current.coins >= cost
					local admin = State.current.isAdmin
					local paid = State.current.ticketsPaid[Worlds.ticketKey(world.id, zone.id)] or {}
					local free = count - #paid
					local note = if free < 1 then "" elseif #paid == 0 then " (free)" else string.format(" (%d free)", free)
					owned.Text = if ready and admin then "You have unlimited" elseif ready then "You have " .. count .. note else "Coming soon"
					priceApi.set(cost, afford)
					if needs and needed then
						local levels = State.current.levels
						local able = levels.speed.level >= needs.speed and levels.strength.level >= needs.strength
						needed.TextColor3 = if able then Colors.woodGood else Colors.woodBad
					end
					buy.setText(if not ready then "Coming soon" elseif admin then "Unlimited" elseif buying then "Buying..." elseif full then "Tickets full" elseif not afford then "Not enough coins" elseif cost == 0 then "Take free ticket" else "Buy ticket")
					buy.setEnabled(ready and not admin and not buying and not refunding and not full and afford)
					local sells = ready and not admin
					buy.button.Size = UDim2.new(if sells then 0.5 else 1, if sells then -4 else 0, 0, 50)
					refund.button.Visible = sells
					refund.setText(if refunding then "Refunding..." elseif #paid > 0 then "Refund\n" .. Util.commas(paid[#paid]) else "Refund")
					refund.setEnabled(#paid > 0 and not buying and not refunding)
				end
				table.insert(refreshers, refresh)
			end

			local function refreshAll()
				local levels = State.current.levels
				local held = if State.current.isAdmin then "Admins have unlimited tickets" else string.format("Carrying %d of %d tickets", Worlds.ticketTotal(State.current.tickets, world.id), Worlds.MAX_TICKETS)
				carrying.Text = string.format("%s  ·  You: Speed %d, Strength %d", held, levels.speed.level, levels.strength.level)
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
		if gate and gate:IsA("BasePart") and not portal:GetAttribute("Asleep") then
			local p = gate.CFrame:PointToObjectSpace(position)
			if math.abs(p.X) < 6 and math.abs(p.Y) < 8 and math.abs(p.Z) < 1.9 then
				return portal
			end
		end
	end
	return nil
end

function WorldUI.breathe(portal: Instance): { Tween }
	local tweens: { Tween } = {}
	local info = TweenInfo.new(1.8, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true)
	local function glow(d: Instance)
		if d:IsA("PointLight") and d.Parent and d.Parent.Name == "Light" then
			table.insert(tweens, TweenService:Create(d, info, { Brightness = d.Brightness * 1.7, Range = d.Range + 4 }))
			tweens[#tweens]:Play()
		elseif d:IsA("BasePart") and d.Name == "Runes" then
			table.insert(tweens, TweenService:Create(d, info, { Color = Color3.fromRGB(28, 104, 190) }))
			tweens[#tweens]:Play()
		end
	end
	for _, d in portal:GetDescendants() do
		glow(d)
	end
	portal.DescendantAdded:Connect(glow)
	return tweens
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
				PortalMenu.open(portal)
			end
		elseif prompt.Name == "TicketPrompt" and prompt.Parent and prompt.Parent:IsA("BasePart") then
			local npc = prompt:FindFirstAncestorOfClass("Model")
			WorldUI.openTickets(prompt.Parent, npc and npc:GetAttribute("Zone") :: number?, npc and npc:GetAttribute("WorldId") :: number?)
		end
	end)

	-- One that has to be linked first does it from then on (LinkPortal.luau).
	local function found(portal: Instance)
		if not portal:GetAttribute("Link") then
			WorldUI.breathe(portal)
		end
	end
	CollectionService:GetInstanceAddedSignal(PORTAL_TAG):Connect(found)
	for _, portal in CollectionService:GetTagged(PORTAL_TAG) do
		found(portal)
	end

	-- Walking into the swirl opens the menu once, until the player steps back.
	local inside = false
	task.spawn(function()
		while true do
			task.wait(0.15)
			local root = rootPart()
			local portal = root and touchedPortal(root.Position)
			if portal and not inside and ProximityPromptService.Enabled and not Window.isOpen() then
				PortalMenu.open(portal)
			end
			inside = portal ~= nil
		end
	end)
end

return WorldUI
