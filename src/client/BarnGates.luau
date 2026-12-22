--!strict
-- Swings the leaves of the barns' gates open and shut (see Shared.BarnGate).
-- Runs only while a gate is moving.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local RunService = game:GetService("RunService")

local BarnGate = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("BarnGate"))

local BarnGates = {}

type Swing = { closed: { [Model]: CFrame }, at: number, goal: number, conn: RBXScriptConnection? }
local swings: { [Model]: Swing } = {}

local function pose(gate: Model, swing: Swing)
	local eased = TweenService:GetValue(swing.at, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut)
	local base = gate:GetPivot()
	for _, leaf in gate:GetChildren() do
		if leaf:IsA("Model") and leaf.Name == BarnGate.LEAF_NAME then
			-- Where it hangs when closed, measured the first time it moves.
			local closed = swing.closed[leaf]
			if not closed then
				closed = base:ToObjectSpace(leaf:GetPivot())
				swing.closed[leaf] = closed
			end
			local angle = (leaf:GetAttribute("OpenAngle") :: number?) or 90
			leaf:PivotTo(base * closed * CFrame.Angles(0, math.rad(angle) * eased, 0))
		end
	end
end

local function move(gate: Model)
	local swing = swings[gate]
	if not swing then
		return
	end
	swing.goal = if gate:GetAttribute("Open") then 1 else 0
	if swing.conn or swing.at == swing.goal then
		return
	end
	swing.conn = RunService.Heartbeat:Connect(function(dt)
		local step = dt / BarnGate.SWING_SECONDS
		swing.at += math.clamp(swing.goal - swing.at, -step, step)
		pose(gate, swing)
		if swing.at == swing.goal and swing.conn then
			swing.conn:Disconnect()
			swing.conn = nil
		end
	end)
end

local function add(inst: Instance)
	if inst:IsA("Model") and not swings[inst] then
		local gate = inst :: Model
		swings[gate] = { closed = {}, at = 0, goal = 0, conn = nil }
		gate:GetAttributeChangedSignal("Open"):Connect(function()
			move(gate)
		end)
		move(gate)
	end
end

function BarnGates.start()
	CollectionService:GetInstanceAddedSignal(BarnGate.TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(BarnGate.TAG):Connect(function(inst)
		local swing = swings[inst :: Model]
		if swing and swing.conn then
			swing.conn:Disconnect()
		end
		swings[inst :: Model] = nil
	end)
	for _, gate in CollectionService:GetTagged(BarnGate.TAG) do
		add(gate)
	end
end

return BarnGates
