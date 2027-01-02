-- Auto-buy for the zone tickets: with it on, walking through a zone gate buys the
-- missing ticket (server TicketService).
--   AutoTickets.button(opts)   a button that shows whether it is on and switches it
--                              (opts as for C.button) -> button, disconnect
--   AutoTickets.start(player)  the one at the bottom of the screen in a valley with tickets
--   AutoTickets.top(player)    how far its top edge is above the bottom, in our scaled pixels
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local HotbarShown = require(script.Parent.HotbarShown)
local Notifications = require(script.Parent.Notifications)
local AnimalPlacer = require(script.Parent.Parent.Build.AnimalPlacer)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local MapMode = require(script.Parent.Parent.Build.MapMode)
local Chase = require(script.Parent.Parent.Chase.Controller)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)

local Valleys = require(game:GetService("ReplicatedStorage").Shared.Valleys)

local AutoTickets = {}

local PILL = 40 -- the bucket and feed pill over the numbered bar (WaterUI), with some room
local LOWEST = 96 -- our own, scaled pixels above the bottom; clear of the flight buttons on touch screens
local OVER_PILL = 130 -- the same, clear of the bucket and feed pill (WaterUI)

local setting = false
local function toggle()
	if setting then
		return
	end
	setting = true
	local on = not State.current.autoTickets
	local result = Net.call("SetAutoTickets", { on = on })
	setting = false
	if result.ok then
		local text = if not on
			then "Auto-buy is off."
			elseif State.current.isAdmin then "Auto-buy is on. Admins go in free, so it only buys with your admin perks off."
			else "Auto-buy is on. Walk through a gate and its ticket is bought for you."
		Notifications.show(text, "success")
	end
end

function AutoTickets.button(opts: { [string]: any }): (TextButton, () -> ())
	opts.style = "wood"
	opts.onClick = toggle
	local button, api = C.button(opts)
	local function refresh()
		local on = State.current.autoTickets
		api.setText(if on then "Auto-buy tickets: on" else "Auto-buy tickets: off")
		api.setStyle(if on then "woodOn" else "wood")
	end
	refresh()
	local connection = State.Changed:Connect(refresh)
	return button, function()
		connection:Disconnect()
	end
end

-- Whether the bucket and feed pill is on screen.
local function holdsWaterOrFeed(player: Player): boolean
	local tool = player.Character and player.Character:FindFirstChildOfClass("Tool")
	return tool ~= nil and (tool:GetAttribute("FV_Bucket") ~= nil or tool:GetAttribute("FV_FeedBag") ~= nil)
end

local HEIGHT = 48
local function liftFor(player: Player): number
	local bar = HotbarShown.HEIGHT / C.currentScale
	return math.ceil(if holdsWaterOrFeed(player) then math.max(bar + PILL, OVER_PILL) else math.max(bar, LOWEST))
end

function AutoTickets.top(player: Player): number
	return liftFor(player) + HEIGHT
end

function AutoTickets.start(player: Player)
	local _, root = C.screen("FV_AutoTickets", 11)
	local button = AutoTickets.button({
		Name = "AutoTickets",
		font = Theme.Fonts.western,
		textSize = 18,
		radius = 14,
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromOffset(250, HEIGHT),
		Parent = root,
	})
	button.Visible = false
	task.spawn(function()
		while true do
			-- A chase and building have their own bars down here.
			local valley = Valleys.of(player)
			local shown = valley ~= nil
				and Valleys.hasTickets(valley)
				and not Chase.isBusy()
				and not BuildMode.active
				and not MapMode.active
				and not AnimalPlacer.active
			if shown then
				button.Position = UDim2.new(0.5, 0, 1, -liftFor(player))
			end
			button.Visible = shown
			task.wait(0.1)
		end
	end)
end

return AutoTickets
