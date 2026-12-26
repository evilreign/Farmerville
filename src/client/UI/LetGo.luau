-- The red button for letting go of the animal on your lasso, before it is claimed at
-- the Meadow Gate. Held, not tapped, and longer than the chase's LEAVE button: a rare
-- animal is easy to lose. On screen only while the rope is on.
--   LetGo.start(player)
local CollectionService = game:GetService("CollectionService")
local ContextActionService = game:GetService("ContextActionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Art)
local AutoTickets = require(script.Parent.AutoTickets)
local C = require(script.Parent.Components)
local NamingScreen = require(script.Parent.NamingScreen)
local Notifications = require(script.Parent.Notifications)
local Theme = require(script.Parent.Theme)
local Window = require(script.Parent.Window)
local AnimalPlacer = require(script.Parent.Parent.Build.AnimalPlacer)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local Chase = require(script.Parent.Parent.Chase.Controller)
local Western = require(script.Parent.Parent.Chase.QteUI.Western)
local Net = require(script.Parent.Parent.Net)

local LetGo = {}

local ACTION = "FV_LetGo"
local KEYS = { Enum.KeyCode.Backspace, Enum.KeyCode.ButtonSelect } -- as in the chase
local HOLD = 1 -- seconds
local WIDTH, HEIGHT = 300, 52
local FINGER = 40 -- real pixels it is always tall, however small our own scale gets
local GAP = 10 -- above the auto-buy button
local ROPE_TAG = "FV_Lassoed" -- LeadService.ROPE_TAG
local WARY = 20 -- seconds before walking near it starts a new chase (ESCAPE_COOLDOWN)

-- What the hold has filled after `dt` more seconds: 0 to 1, and it drains quickly.
function LetGo.fill(progress: number, dt: number, holding: boolean): number
	return if holding then math.min(1, progress + dt / HOLD) else math.max(0, progress - dt * 3)
end

local function onRope(player: Player): Model?
	if not player:GetAttribute("LeadingAnimal") then
		return nil
	end
	for _, animal in CollectionService:GetTagged(ROPE_TAG) do
		-- Caught: not one of your own out on its leash.
		if animal:IsA("Model") and animal:GetAttribute("LedBy") == player.UserId and animal:GetAttribute("Caught") then
			return animal
		end
	end
	return nil
end

local function wording(): string
	local last = UserInputService:GetLastInputType()
	if string.sub(last.Name, 1, 7) == "Gamepad" then
		return "HOLD VIEW TO LET GO"
	elseif last == Enum.UserInputType.Touch or not UserInputService.KeyboardEnabled then
		return "HOLD TO LET GO"
	end
	return "HOLD TO LET GO  [BKSP]"
end

function LetGo.start(player: Player)
	local _, root = C.screen("FV_LetGo", 12)
	local button = C.make("TextButton", {
		Name = "LetGo",
		Text = "",
		AutoButtonColor = false,
		BackgroundColor3 = Western.RED,
		BorderSizePixel = 0,
		AnchorPoint = Vector2.new(0.5, 1),
		Selectable = false,
		ClipsDescendants = true,
		Visible = false,
		Parent = root,
	})
	Theme.corner(button, 10)
	local scale = Instance.new("UIScale")
	scale.Parent = button
	local fill = C.frame({ Name = "Fill", BackgroundColor3 = Western.RED:Lerp(Color3.new(), 0.55), BackgroundTransparency = 0.35, Size = UDim2.fromScale(0, 1), ZIndex = 2, Parent = button })
	Theme.corner(fill, 10)
	local text = C.label({
		Name = "Text",
		FontFace = Western.CONDENSED,
		TextSize = 23,
		TextColor3 = Western.CREAM,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		Size = UDim2.fromScale(1, 1),
		ZIndex = 3,
		Parent = button,
	})
	Theme.stroke(text, Western.INK, 1.5, 0)
	local art = Art.back(button, UIArt.Kit.ButtonRed, HEIGHT / UIArt.Kit.ButtonRed.size.Y)
	if not art then
		Theme.stroke(button, Western.INK, 2.5, 0)
	end

	local held: { [any]: boolean } = {} -- what is holding it: an InputObject or a key
	local progress = 0
	local sending = false
	local shown = false
	local animal: Model? = nil

	local function onKey(_: string, state: Enum.UserInputState, input: InputObject): Enum.ContextActionResult
		if state == Enum.UserInputState.Begin then
			if UserInputService:GetFocusedTextBox() then
				return Enum.ContextActionResult.Pass
			end
			held[input.KeyCode] = true
		else
			held[input.KeyCode] = nil
		end
		return Enum.ContextActionResult.Sink
	end

	local function show(on: boolean)
		if on == shown then
			return
		end
		shown = on
		button.Visible = on
		progress = 0
		table.clear(held)
		if on then
			ContextActionService:BindActionAtPriority(ACTION, onKey, false, Enum.ContextActionPriority.High.Value, table.unpack(KEYS))
		else
			ContextActionService:UnbindAction(ACTION)
		end
	end

	local function letGo(model: Model)
		sending = true
		show(false)
		-- Before the server lets it loose beside you, or it would be a new chase at once.
		Chase.leaveBe(model, WARY)
		local result = Net.request("LetGoAnimal", {})
		if not result.ok and onRope(player) then -- not when it was claimed just before
			Notifications.show(tostring(result.error), "error")
		end
		sending = false
	end

	button.InputBegan:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.Touch or input.UserInputType == Enum.UserInputType.MouseButton1 then
			held[input] = true
		end
	end)
	button.InputEnded:Connect(function(input)
		held[input] = nil -- also when the finger slides off
	end)
	UserInputService.InputEnded:Connect(function(input)
		held[input] = nil
	end)
	UserInputService.WindowFocusReleased:Connect(function()
		table.clear(held)
	end)

	task.spawn(function()
		while true do
			animal = if sending
					or Chase.isBusy()
					or BuildMode.active
					or AnimalPlacer.active
					or Window.isOpen()
					or NamingScreen.isOpen()
				then nil
				else onRope(player)
			if animal then
				local height = math.max(HEIGHT, FINGER / C.currentScale)
				button.Size = UDim2.fromOffset(WIDTH, math.ceil(height))
				button.Position = UDim2.new(0.5, 0, 1, -AutoTickets.top(player) - GAP)
				if art then
					art.SliceScale = height / UIArt.Kit.ButtonRed.size.Y
				end
				text.Text = wording()
			end
			show(animal ~= nil)
			task.wait(0.1)
		end
	end)
	RunService.Heartbeat:Connect(function(dt)
		if not shown then
			return
		end
		local holding = next(held) ~= nil
		progress = LetGo.fill(progress, dt, holding)
		fill.Size = UDim2.fromScale(progress, 1)
		scale.Scale = if holding then 0.95 else 1
		if progress >= 1 and animal and not sending then
			task.spawn(letGo, animal)
		end
	end)
end

return LetGo
