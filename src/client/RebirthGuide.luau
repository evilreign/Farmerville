-- Tells the player when it is time to rebirth: a card with a button to the
-- rebirth menu once both stats reach the level limit, and a mark on the
-- Rebirth button until they have done it.
--   RebirthGuide.start(player)   once, from App, after the HUD
--
-- The card waits for a quiet moment. It comes up once each time a rebirth
-- becomes possible, and once when a player who can already rebirth joins.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Progression = require(Shared.Config.Progression)

local Theme = require(script.Parent.UI.Theme)
local C = require(script.Parent.UI.Components)
local Window = require(script.Parent.UI.Window)
local Hud = require(script.Parent.UI.Hud)
local RebirthMenu = require(script.Parent.UI.RebirthMenu)
local NamingScreen = require(script.Parent.UI.NamingScreen)
local BuildMode = require(script.Parent.Build.BuildMode)
local State = require(script.Parent.State)
local Util = require(script.Parent.Util)
local Chase = require(script.Parent.Chase.Controller)
local Training = require(script.Parent.Training.Controller)

local RebirthGuide = {}

local Colors = Theme.Colors
local CELEBRATION = 4 -- seconds of quiet first, so the level-up plays out

local function busy(player: Player): boolean
	return player:GetAttribute("InMinigame") == true
		or Training.isActive()
		or Chase.isBusy()
		or BuildMode.active
		or NamingScreen.isOpen()
		or Window.isOpen()
end

local function showCard()
	local s = State.current
	local rebirth = s.rebirth
	local land, barn = Progression.tiersAt(rebirth.count + 1, s.landTier, s.barnTier)
	Window.open({
		name = "RebirthReady",
		title = "Time to rebirth!",
		subtitle = "Your Speed and Strength are as high as they can go.",
		accent = Colors.gold,
		width = 620,
		height = 330,
		build = function(win)
			C.label({
				Name = "Body",
				Text = string.format(
					"Start over at level 1 with a higher level limit, faster training and more coins for everything you earn.%s Your farm, animals and gear stay yours.\n\nRebirths so far: %s",
					if land > s.landTier or barn > s.barnTier then " Your land and barn grow too." else "",
					Util.commas(rebirth.count)
				),
				TextSize = 18,
				TextXAlignment = Enum.TextXAlignment.Center,
				TextYAlignment = Enum.TextYAlignment.Center,
				Size = UDim2.new(1, 0, 1, -64),
				Parent = win.content,
			})
			local row = C.frame({ Name = "Buttons", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 54), Parent = win.content })
			Theme.list(row, Enum.FillDirection.Horizontal, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
			C.button({ Name = "Later", text = "Later", style = "neutral", textSize = 20, Size = UDim2.fromOffset(170, 50), LayoutOrder = 1, Parent = row, onClick = win.close })
			C.button({
				Name = "Show",
				text = "Show me",
				style = "gold",
				textSize = 20,
				Size = UDim2.fromOffset(240, 50),
				LayoutOrder = 2,
				Parent = row,
				onClick = function()
					RebirthMenu.open()
				end,
			})
		end,
	})
end

function RebirthGuide.start(player: Player)
	local ready, waiting = false, false
	local function refresh()
		local now = State.current.rebirth.ready
		if now == ready then
			return
		end
		ready = now
		Hud.setRebirthAlert(ready)
		if not ready or waiting then
			return
		end
		waiting = true
		task.spawn(function()
			local quiet = 0
			while ready and quiet < CELEBRATION do
				quiet += task.wait(0.5)
				if busy(player) then
					quiet = 0
				end
			end
			waiting = false
			if ready then
				showCard()
			end
		end)
	end
	State.Changed:Connect(refresh)
	refresh()
end

return RebirthGuide
