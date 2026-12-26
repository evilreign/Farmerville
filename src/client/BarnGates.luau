--!strict
-- Swings the leaves of the barns' and fences' gates open and shut (see Shared.BarnGate).
-- Runs only while a gate is moving.
--
-- On the server the leaves always hang shut, so a part comes in shut when it streams in,
-- and again when the server moves the barn or fence. Every such part is put where it
-- belongs right away: how a gate looks always follows its attribute Open.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local RunService = game:GetService("RunService")

local BarnGate = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("BarnGate"))

local BarnGates = {}

type Swing = {
	at: number, -- 0 shut, 1 open
	goal: number,
	step: RBXScriptConnection?, -- while it moves
	parts: { [BasePart]: RBXScriptConnection }, -- the leaves' parts, and the base
	conns: { RBXScriptConnection },
}
local swings: { [Model]: Swing } = {}

local function leafOf(gate: Model, part: Instance): Instance?
	local at = part.Parent
	while at and at ~= gate do
		if at.Name == BarnGate.LEAF_NAME and at.Parent == gate then
			return at
		end
		at = at.Parent
	end
	return nil
end

-- Puts one part where it belongs. Does nothing while a piece of the gate is still missing:
-- when that comes in, this runs again.
local function posePart(gate: Model, swing: Swing, part: BasePart)
	local base, leaf = BarnGate.base(gate), leafOf(gate, part)
	local shut = part:GetAttribute(BarnGate.SHUT) :: CFrame?
	local hinge = if leaf then leaf:GetAttribute(BarnGate.HINGE) :: CFrame? else nil
	if not base or not leaf or not shut or not hinge then
		return
	end
	local eased = TweenService:GetValue(swing.at, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut)
	local angle = (leaf:GetAttribute("OpenAngle") :: number?) or 90
	local turned = hinge * CFrame.Angles(0, math.rad(angle) * eased, 0) * hinge:Inverse()
	local cf = base.CFrame * turned * shut
	-- Setting it runs this again (see watch): only when it really is somewhere else.
	if (part.CFrame.Position - cf.Position).Magnitude > 0.005 or part.CFrame.LookVector:Dot(cf.LookVector) < 0.99999 or part.CFrame.UpVector:Dot(cf.UpVector) < 0.99999 then
		part.CFrame = cf
	end
end

local function pose(gate: Model, swing: Swing)
	for part in swing.parts do
		posePart(gate, swing, part)
	end
end

local function move(gate: Model, swing: Swing)
	swing.goal = if gate:GetAttribute("Open") then 1 else 0
	if swing.step or swing.at == swing.goal then
		return
	end
	swing.step = RunService.Heartbeat:Connect(function(dt)
		local step = dt / BarnGate.SWING_SECONDS
		swing.at += math.clamp(swing.goal - swing.at, -step, step)
		pose(gate, swing)
		if swing.at == swing.goal and swing.step then
			swing.step:Disconnect()
			swing.step = nil
		end
	end)
end

local function watch(gate: Model, swing: Swing, inst: Instance)
	if not inst:IsA("BasePart") or swing.parts[inst] then
		return
	end
	local isBase = inst == BarnGate.base(gate)
	if not isBase and not leafOf(gate, inst) then
		return
	end
	local function placed()
		if isBase then
			pose(gate, swing)
		else
			posePart(gate, swing, inst)
		end
	end
	swing.parts[inst] = inst:GetPropertyChangedSignal("CFrame"):Connect(placed)
	placed()
end

local function add(inst: Instance)
	if not inst:IsA("Model") or swings[inst] then
		return
	end
	local gate = inst :: Model
	local swing: Swing = { at = 0, goal = 0, step = nil, parts = {}, conns = {} }
	swings[gate] = swing
	swing.conns = {
		gate:GetAttributeChangedSignal("Open"):Connect(function()
			move(gate, swing)
		end),
		gate.DescendantAdded:Connect(function(d)
			watch(gate, swing, d)
		end),
		gate.DescendantRemoving:Connect(function(d)
			local conn = swing.parts[d :: BasePart]
			if conn then
				conn:Disconnect()
				swing.parts[d :: BasePart] = nil
			end
		end),
	}
	for _, d in gate:GetDescendants() do
		watch(gate, swing, d)
	end
	move(gate, swing)
end

local function remove(inst: Instance)
	local swing = swings[inst :: Model]
	if not swing then
		return
	end
	swings[inst :: Model] = nil
	if swing.step then
		swing.step:Disconnect()
	end
	for _, conn in swing.conns do
		conn:Disconnect()
	end
	for _, conn in swing.parts do
		conn:Disconnect()
	end
end

function BarnGates.start()
	CollectionService:GetInstanceAddedSignal(BarnGate.TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(BarnGate.TAG):Connect(remove)
	for _, gate in CollectionService:GetTagged(BarnGate.TAG) do
		add(gate)
	end
end

return BarnGates
