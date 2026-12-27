--!strict
-- The gates in the barns' doorways and in the players' fences: a prompt opens or closes one for everyone,
-- and it closes by itself after a while. Animals never go through a doorway
-- (BarnPen) or a fence (PlotService.fencesOf), so an open gate lets nothing out.
-- The exception is a barn gate with a pen joined to it (FarmPens): that one has the
-- attribute BarnGate.HELD and stays open, for the animals.
--
-- Request: OpenGate { gate }   for riders, who are too high up for the prompt
-- (src/client/RideGates.luau). Opens or closes it, like the prompt.
--
-- The server only keeps the attribute Open on the gate and lets players
-- through; src/client/BarnGates.luau swings the leaves. Here they always hang shut.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local BarnGate = require(ReplicatedStorage.Shared.BarnGate)
local Riding = require(ReplicatedStorage.Shared.Riding)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)
local RideService = require(script.Parent.RideService)

local BarnGateService = {}

local SLACK = 6 -- studs more than a rider's client allows: they are on the move

type Gate = { leaves: { BasePart }, prompt: ProximityPrompt, turn: number }
local gates: { [Model]: Gate } = {}

local function setOpen(model: Model, open: boolean)
	local gate = gates[model]
	if not gate or model:GetAttribute("Open") == open then
		return
	end
	gate.turn += 1
	local turn = gate.turn
	model:SetAttribute("Open", open)
	gate.prompt.ActionText = if open then "Close" else "Open"
	if open then
		for _, part in gate.leaves do
			part.CanCollide = false
		end
	end
	task.delay(if open then BarnGate.OPEN_SECONDS else BarnGate.SWING_SECONDS, function()
		if gates[model] ~= gate or gate.turn ~= turn then
			return
		end
		if open then
			if not model:GetAttribute(BarnGate.HELD) then
				setOpen(model, false)
			end
		else
			for _, part in gate.leaves do
				part.CanCollide = true
			end
		end
	end)
end

-- After a change on its farm: open for as long as a pen is joined to the barn there,
-- shut otherwise.
local function settle(model: Model)
	local gate = gates[model]
	if gate then
		local held = model:GetAttribute(BarnGate.HELD) == true
		gate.prompt.Enabled = not held
		setOpen(model, held)
	end
end

local function add(inst: Instance)
	if not inst:IsA("Model") or gates[inst] or not inst:IsDescendantOf(workspace) then
		return
	end
	local model = inst :: Model
	local leaves: { BasePart } = {}
	local base = BarnGate.base(model)
	for _, leaf in model:GetChildren() do
		if leaf.Name == BarnGate.LEAF_NAME and leaf:IsA("Model") then
			if base then
				leaf:SetAttribute(BarnGate.HINGE, base.CFrame:ToObjectSpace(leaf:GetPivot()))
			end
			for _, d in leaf:GetDescendants() do
				if d:IsA("BasePart") then
					if base then
						d:SetAttribute(BarnGate.SHUT, base.CFrame:ToObjectSpace(d.CFrame))
					end
					if d.CanCollide then
						table.insert(leaves, d)
					end
				end
			end
		end
	end
	-- A hinge post, because the leaves (and anything on them) swing away.
	local anchor = model:FindFirstChildWhichIsA("BasePart") or model:FindFirstChildWhichIsA("BasePart", true)
	if not anchor then
		return
	end
	-- In the middle of the doorway, at hand height.
	local box = model:GetBoundingBox()
	local spot = Instance.new("Attachment")
	spot.Name = "GatePrompt"
	spot.Parent = anchor
	spot.WorldPosition = box.Position
	local prompt = Instance.new("ProximityPrompt")
	prompt.ObjectText = (model:GetAttribute("Label") :: string?) or BarnGate.LABEL
	prompt.ActionText = "Open"
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = BarnGate.REACH
	prompt.Parent = spot
	gates[model] = { leaves = leaves, prompt = prompt, turn = 0 }
	model:SetAttribute("Open", false)
	prompt.Triggered:Connect(function()
		setOpen(model, not model:GetAttribute("Open"))
	end)
	settle(model)
end

local function openGate(player: Player, payload: any): any
	local model = payload.gate
	local gate = if typeof(model) == "Instance" then gates[model :: Model] else nil
	local base = gate and BarnGate.base(model)
	local animal = RideService.animalOf(player)
	local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
	if not gate or not base or not animal or not root or not root:IsA("BasePart") then
		return Net.fail("You can't open that right now.")
	end
	if BarnGate.away(base.Position, root.Position, animal:GetPivot().Position.Y) > Riding.gateReach(animal) + SLACK then
		return Net.fail("Ride up to the gate first.")
	end
	if not model:GetAttribute(BarnGate.HELD) then
		setOpen(model, not model:GetAttribute("Open"))
	end
	return { ok = true, noStateChange = true }
end

function BarnGateService.start()
	Net.register("OpenGate", openGate)
	CollectionService:GetInstanceAddedSignal(BarnGate.TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(BarnGate.TAG):Connect(function(inst)
		gates[inst :: Model] = nil
	end)
	for _, inst in CollectionService:GetTagged(BarnGate.TAG) do
		add(inst)
	end
	PlotService.LayoutChanged.Event:Connect(function(player)
		local id = PlotService.getPlotId(player)
		local state = id and PlotService.getPlotState(id)
		if state then
			for model in gates do
				if model:IsDescendantOf(state.model) then
					settle(model)
				end
			end
		end
	end)
end

return BarnGateService
