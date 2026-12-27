--!strict
-- Opening gates from the back of an animal.
--   RideGates.start(player)
--   RideGates.nearest(gates, at, feet, reach) -> Model?   the gate a rider can open
--
-- A gate's own prompt (BarnGateService) is meant for somebody standing at it: on a tall animal the
-- rider is too far above it, and a giant hides it. So a rider gets a prompt of their own, on
-- themselves, whenever their animal is at a gate. It is always the closest one, so an animal beside
-- it that is ready to collect doesn't take the button. Only the rider has it, so it asks the
-- server (OpenGate).

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local BarnGate = require(Shared:WaitForChild("BarnGate"))
local Rules = require(Shared:WaitForChild("Riding"))

local Net = require(script.Parent.Net)
local Riding = require(script.Parent.Riding)

local RideGates = {}

local CHECK_SECONDS = 0.15
local BELOW = Vector2.new(0, 90) -- pixels: under the rider, not over their face

-- `at`: the middle of the animal; `feet`: how high the ground is under it.
function RideGates.nearest(gates: { Instance }, at: Vector3, feet: number, reach: number): Model?
	local best: Model?, bestAway = nil, math.huge
	for _, gate in gates do
		local base = BarnGate.base(gate)
		-- One that is held open for a pen has nothing to open.
		if base and not gate:GetAttribute(BarnGate.HELD) then
			local away = BarnGate.away(base.Position, at, feet)
			if away <= reach and away < bestAway then
				best, bestAway = gate :: Model, away
			end
		end
	end
	return best
end

function RideGates.start(player: Player)
	local prompt: ProximityPrompt? = nil
	local gate: Model? = nil

	local function make(root: BasePart): ProximityPrompt
		local new = Instance.new("ProximityPrompt")
		new.Name = "RideGatePrompt"
		new.KeyboardKeyCode = Enum.KeyCode.E
		new.RequiresLineOfSight = false
		new.MaxActivationDistance = 20 -- it is on the rider themselves
		new.UIOffset = BELOW
		new.Triggered:Connect(function()
			if gate then
				Net.call("OpenGate", { gate = gate })
			end
		end)
		new.Parent = root
		return new
	end

	task.spawn(function()
		while true do
			local animal = Riding.animal()
			local character = player.Character
			local root = character and character:FindFirstChild("HumanoidRootPart")
			gate = nil
			if animal and root and root:IsA("BasePart") then
				local at = animal:GetPivot().Position
				gate = RideGates.nearest(CollectionService:GetTagged(BarnGate.TAG), at, at.Y, Rules.gateReach(animal))
			end
			if prompt and (not gate or prompt.Parent ~= root) then
				prompt:Destroy()
				prompt = nil
			end
			if gate and root and root:IsA("BasePart") then
				local shown = prompt or make(root)
				prompt = shown
				shown.ObjectText = (gate:GetAttribute("Label") :: string?) or BarnGate.LABEL
				shown.ActionText = if gate:GetAttribute("Open") then "Close" else "Open"
			end
			task.wait(CHECK_SECONDS)
		end
	end)
end

return RideGates
