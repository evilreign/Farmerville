--!strict
-- Hopping on behind somebody who rides an animal with room for more.
--   HopOn.start(player)
--   HopOn.nearest(animals, at, room) -> Model?   the one a player standing at `at` can hop on;
--                                                room(model): places behind its rider
--
-- The prompt is on the player themselves, like the one for a rider at a gate (RideGates):
-- the animal is on the move, and a tall one's back is out of reach. It has a key of its own,
-- so that somebody riding by never takes E from what you are doing.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local AnimalNav = require(Shared:WaitForChild("AnimalNav"))
local Animals = require(Shared:WaitForChild("Animals"))
local Rules = require(Shared:WaitForChild("Riding"))

local BuildMode = require(script.Parent.Build.BuildMode)
local MapMode = require(script.Parent.Build.MapMode)
local AnimalPlacer = require(script.Parent.Build.AnimalPlacer)
local Riding = require(script.Parent.Riding)

local HopOn = {}

local CHECK_SECONDS = 0.2
local BELOW = Vector2.new(0, 150) -- pixels: under the place of an E prompt

function HopOn.nearest(animals: { Instance }, at: Vector3, room: (Model) -> number): Model?
	local best: Model?, bestAway = nil, math.huge
	for _, one in animals do
		if not one:GetAttribute(Rules.RIDER) then
			continue
		end
		local model = one :: Model
		local p, body = model:GetPivot().Position, AnimalNav.body(model)
		local away = Vector3.new(p.X - at.X, 0, p.Z - at.Z).Magnitude
		if away <= body.side + body.spine + Rules.HOP_REACH and away < bestAway and room(model) > ((model:GetAttribute(Rules.GUESTS) :: number?) or 0) then
			best, bestAway = model, away
		end
	end
	return best
end

local function room(model: Model): number
	local rider = Players:GetPlayerByUserId(model:GetAttribute(Rules.RIDER) :: number)
	return if rider and rider ~= Players.LocalPlayer and not rider:GetAttribute(Rules.ALONE) then Rules.guests(model) else 0
end

function HopOn.start(player: Player)
	local prompt: ProximityPrompt? = nil
	local animal: Model? = nil

	local function make(root: BasePart): ProximityPrompt
		local new = Instance.new("ProximityPrompt")
		new.Name = "HopOnPrompt"
		new.KeyboardKeyCode = Enum.KeyCode.G
		new.GamepadKeyCode = Enum.KeyCode.ButtonY
		new.ActionText = "Hop on"
		new.RequiresLineOfSight = false
		new.MaxActivationDistance = 20 -- it is on the player themselves
		new.UIOffset = BELOW
		new.Triggered:Connect(function()
			if animal then
				Riding.hopOn(animal)
			end
		end)
		new.Parent = root
		return new
	end

	task.spawn(function()
		while true do
			local character = player.Character
			local root = character and character:FindFirstChild("HumanoidRootPart")
			local free = not Riding.animal() and not Riding.behind() and not player:GetAttribute("InMinigame") and not BuildMode.active and not AnimalPlacer.active and not MapMode.active
			animal = nil
			if free and root and root:IsA("BasePart") then
				animal = HopOn.nearest(CollectionService:GetTagged(Animals.TAG), root.Position, room)
			end
			if prompt and (not animal or prompt.Parent ~= root) then
				prompt:Destroy()
				prompt = nil
			end
			if animal and root and root:IsA("BasePart") then
				local shown = prompt or make(root)
				prompt = shown
				shown.ObjectText = (animal:GetAttribute("AnimalName") :: string?) or "Animal"
			end
			task.wait(CHECK_SECONDS)
		end
	end)
end

return HopOn
