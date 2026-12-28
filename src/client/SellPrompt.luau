--!strict
-- Selling one of your animals by looking at it: the one of yours in the middle of the view, close by,
-- has a prompt (X, D-pad down, or a tap) that opens its panel on the question whether to sell it.
--   SellPrompt.start(player, free, ask)   free(): nothing else has the screen or the clicks
--                                         ask(model): put the question
--   SellPrompt.lookedAt(animals, eye, at) -> Model?   the one that a player standing at `at` looks at
--
-- Not for an animal on the leash, which is right behind you all the time: its panel sells it too.

local AnimalPanel = require(script.Parent.UI.AnimalPanel)
local Window = require(script.Parent.UI.Window)
local Riding = require(script.Parent.Riding)

local SellPrompt = {}
SellPrompt.NAME = "SellPrompt" -- the tutorial looks past it (Tutorial/Guide)

local CHECK_SECONDS = 0.2
local REACH = 9 -- studs from the animal's body
local WIDEST = math.cos(math.rad(25)) -- from the middle of the view
local BELOW = Vector2.new(0, 80) -- pixels: under the E prompt of an animal that is ready

function SellPrompt.lookedAt(animals: { Model }, eye: CFrame, at: Vector3): Model?
	local best: Model?, bestDot = nil, WIDEST
	for _, model in animals do
		if model:GetAttribute("Loose") == true or model:GetAttribute("Leashed") == true then
			continue
		end
		local middle = model:GetPivot().Position
		local to = middle - eye.Position
		if (middle - at).Magnitude > REACH + model:GetExtentsSize().Magnitude / 2 or to.Magnitude < 0.01 then
			continue
		end
		local dot = eye.LookVector:Dot(to.Unit)
		if dot > bestDot then
			best, bestDot = model, dot
		end
	end
	return best
end

function SellPrompt.start(player: Player, free: () -> boolean, ask: (Model) -> ())
	local prompt: ProximityPrompt? = nil
	local animal: Model? = nil

	local function make(part: BasePart, model: Model): ProximityPrompt
		local new = Instance.new("ProximityPrompt")
		new.Name = SellPrompt.NAME
		new.KeyboardKeyCode = Enum.KeyCode.X
		new.GamepadKeyCode = Enum.KeyCode.DPadDown
		new.ActionText = "Sell"
		new.RequiresLineOfSight = false
		new.MaxActivationDistance = REACH + 4 + model:GetExtentsSize().Magnitude / 2 -- lookedAt() decides
		new.UIOffset = BELOW
		new.Triggered:Connect(function()
			if animal and free() then
				ask(animal)
			end
		end)
		new.Parent = part
		return new
	end

	task.spawn(function()
		while true do
			local character = player.Character
			local root = character and character:FindFirstChild("HumanoidRootPart")
			local camera = workspace.CurrentCamera
			animal = nil
			if camera and root and root:IsA("BasePart") and free() and not Window.isOpen() and not Riding.animal() and not Riding.behind() and not AnimalPanel.isSelling() then
				animal = SellPrompt.lookedAt(AnimalPanel.animals(), camera.CFrame, root.Position)
			end
			local part = if animal then animal.PrimaryPart or animal:FindFirstChildWhichIsA("BasePart", true) else nil
			if prompt and prompt.Parent ~= part then
				prompt:Destroy()
				prompt = nil
			end
			if animal and part then
				local shown = prompt or make(part, animal)
				prompt = shown
				shown.ObjectText = (animal:GetAttribute("AnimalName") :: string?) or "Animal"
			end
			task.wait(CHECK_SECONDS)
		end
	end)
end

return SellPrompt
