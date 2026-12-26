--!strict
-- The gates in the barns' doorways and in the players' fences: a prompt opens or closes one for everyone,
-- and it closes by itself after a while. Animals never go through a doorway
-- (BarnPen) or a fence (PlotService.fencesOf), so an open gate lets nothing out.
-- The exception is a barn gate with a pen joined to it (FarmPens): that one has the
-- attribute BarnGate.HELD and stays open, for the animals.
--
-- The server only keeps the attribute Open on the gate and lets players
-- through; src/client/BarnGates.luau swings the leaves.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local BarnGate = require(ReplicatedStorage.Shared.BarnGate)
local PlotService = require(script.Parent.PlotService)

local BarnGateService = {}

local REACH = 9

type Gate = { leaves: { BasePart }, prompt: ProximityPrompt, turn: number, at: CFrame }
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

-- After a change on its farm. A gate that was moved closes first, held or not: the
-- clients hang its leaves anew where it is now.
local function settle(model: Model)
	local gate = gates[model]
	if not gate then
		return
	end
	local held = model:GetAttribute(BarnGate.HELD) == true
	gate.prompt.Enabled = not held
	local moved = (model:GetPivot().Position - gate.at.Position).Magnitude > 0.01
	gate.at = model:GetPivot()
	if not held or (moved and model:GetAttribute("Open")) then
		setOpen(model, false)
	end
	if held and not moved then
		setOpen(model, true)
	elseif held then
		task.delay(BarnGate.SWING_SECONDS + 0.1, settle, model)
	end
end

local function add(inst: Instance)
	if not inst:IsA("Model") or gates[inst] or not inst:IsDescendantOf(workspace) then
		return
	end
	local model = inst :: Model
	local leaves: { BasePart } = {}
	for _, leaf in model:GetChildren() do
		if leaf.Name == BarnGate.LEAF_NAME then
			for _, d in leaf:GetDescendants() do
				if d:IsA("BasePart") and d.CanCollide then
					table.insert(leaves, d)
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
	prompt.ObjectText = (model:GetAttribute("Label") :: string?) or "Barn gate"
	prompt.ActionText = "Open"
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = REACH
	prompt.Parent = spot
	gates[model] = { leaves = leaves, prompt = prompt, turn = 0, at = model:GetPivot() }
	model:SetAttribute("Open", false)
	prompt.Triggered:Connect(function()
		setOpen(model, not model:GetAttribute("Open"))
	end)
	settle(model)
end

function BarnGateService.start()
	CollectionService:GetInstanceAddedSignal(BarnGate.TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(BarnGate.TAG):Connect(function(inst)
		gates[inst :: Model] = nil
	end)
	for _, inst in CollectionService:GetTagged(BarnGate.TAG) do
		add(inst)
	end
	-- A moved barn or fence starts with its gates closed, except where a pen is joined.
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
