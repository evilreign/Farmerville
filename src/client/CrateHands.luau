--!strict
-- The crate in your arms: opening it with a click, a tap on the world, the right trigger or
-- the button over the hotbar.
--   CrateHands.start(player, mayOpen)
--   CrateHands.held() -> string?     the id of the crate you carry
-- The arms are FeedBag's clip, the server has the crate (CrateService), CrateShow opens it.
local UserInputService = game:GetService("UserInputService")

local CrateShow = require(script.Parent.CrateShow)
local Riding = require(script.Parent.Riding)
local AutoTickets = require(script.Parent.UI.AutoTickets)
local C = require(script.Parent.UI.Components)
local Theme = require(script.Parent.UI.Theme)
local Window = require(script.Parent.UI.Window)

local CrateHands = {}

local WIDTH, HEIGHT = 230, 50
local FINGER = 44 -- real pixels it is always tall, however small our own scale gets
local GAP = 10
local GET_OFF = 116 -- the two buttons of UI/GetOff are there while you ride

local player: Player? = nil

local function heldTool(): Tool?
	local character = player and player.Character
	local tool = character and character:FindFirstChildOfClass("Tool")
	return if tool and tool:GetAttribute("FV_Crate") then tool else nil
end

function CrateHands.held(): string?
	local tool = heldTool()
	return tool and tool:GetAttribute("FV_Crate") :: string?
end

local function openHeld()
	local id = CrateHands.held()
	if id then
		CrateShow.open(id)
	end
end

local function wording(): string
	local last = UserInputService:GetLastInputType()
	if string.sub(last.Name, 1, 7) == "Gamepad" then
		return "Open the crate  [RT]"
	elseif last == Enum.UserInputType.Touch or not UserInputService.MouseEnabled then
		return "Open the crate"
	end
	return "Click to open the crate"
end

function CrateHands.start(localPlayer: Player, mayOpen: () -> boolean)
	player = localPlayer
	local _, root = C.screen("FV_CrateHands", 12)
	local button, api = C.button({
		Name = "OpenCrate",
		text = "Open the crate",
		style = "gold",
		art = true,
		font = Theme.Fonts.western,
		textSize = 18,
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromOffset(WIDTH, HEIGHT),
		Parent = root,
		onClick = openHeld,
	})
	-- How high the button is over the bottom of the screen
	local function place(): number
		local riding = Riding.animal() or Riding.behind()
		return AutoTickets.top(localPlayer) + GAP + (if riding then GET_OFF else 0)
	end
	local function tall(): number
		return math.ceil(math.max(HEIGHT, FINGER / C.currentScale))
	end
	CrateShow.setBottom(function()
		return place() + tall() + GAP
	end)
	button.Visible = false
	button.Selectable = false -- a gamepad has the trigger for it, and may not get stuck on this one

	local known = setmetatable({}, { __mode = "k" }) :: { [Instance]: boolean }
	local function watch(character: Instance)
		character.ChildAdded:Connect(function(child)
			if child:IsA("Tool") and child:GetAttribute("FV_Crate") and not known[child] then
				known[child] = true
				child.Activated:Connect(openHeld) -- a click, a tap or the trigger, never one on a menu
			end
		end)
	end
	localPlayer.CharacterAdded:Connect(watch)
	if localPlayer.Character then
		watch(localPlayer.Character)
	end

	task.spawn(function()
		while true do
			local on = heldTool() ~= nil and not CrateShow.watching() and not CrateShow.full() and not Window.isOpen() and mayOpen()
			if on then
				button.Size = UDim2.fromOffset(WIDTH, tall())
				button.Position = UDim2.new(0.5, 0, 1, -place())
				api.setText(wording())
			end
			button.Visible = on
			task.wait(0.1)
		end
	end)
end

return CrateHands
