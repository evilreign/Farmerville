--!strict
-- The gates in the barns' doorways and in the players' fences: a prompt opens or closes one for everyone,
-- and it closes by itself after a while. It also opens by itself for a player who comes really
-- close, on foot or riding, and closes behind them. It never closes on a player, or on an animal
-- that follows one. Animals never go through a doorway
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
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Animals = require(ReplicatedStorage.Shared.Animals)
local BarnGate = require(ReplicatedStorage.Shared.BarnGate)
local Riding = require(ReplicatedStorage.Shared.Riding)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)
local RideService = require(script.Parent.RideService)

local BarnGateService = {}

local SLACK = 6 -- studs more than a rider's client allows: they are on the move
local CHECK_SECONDS = 0.1
local STANDING = 3 -- studs from the ground up to a player's root part
local BODY = 1.5 -- studs from the middle of a player to their side, and a bit

type Gate = {
	leaves: { BasePart },
	prompt: ProximityPrompt,
	half: Vector2, -- half its opening: along it, and through it
	shutAt: number, -- open: when it may close
	solidAt: number?, -- shutting: when its leaves are back in the opening
	byHand: boolean, -- shut with the button by somebody close to it: it doesn't open again until they are gone
	held: boolean,
}
local gates: { [Model]: Gate } = {}

local function setOpen(model: Model, open: boolean, seconds: number?)
	local gate = gates[model]
	if not gate or model:GetAttribute("Open") == open then
		return
	end
	model:SetAttribute("Open", open)
	gate.prompt.ActionText = if open then "Close" else "Open"
	gate.byHand = false
	if open then
		gate.shutAt = os.clock() + (seconds or BarnGate.OPEN_SECONDS)
		gate.solidAt = nil
		for _, part in gate.leaves do
			part.CanCollide = false
		end
	else
		gate.solidAt = os.clock() + BarnGate.SWING_SECONDS
	end
end

-- The button: this player wants it the other way round.
local function press(model: Model)
	local open = not model:GetAttribute("Open")
	setOpen(model, open)
	local gate = gates[model]
	if gate then
		gate.byHand = not open
	end
end

-- After a change on its farm: open for as long as a pen is joined to the barn there. One that
-- no longer is shuts as soon as nobody is in the way (tick).
local function settle(model: Model)
	local gate = gates[model]
	if gate then
		local held = model:GetAttribute(BarnGate.HELD) == true
		gate.prompt.Enabled = not held
		if held then
			setOpen(model, true)
		elseif gate.held then
			gate.shutAt = 0
		end
		gate.held = held
	end
end

-------------------------------------------------------------------------------
-- By itself
-------------------------------------------------------------------------------
-- `feet`: how high the ground is under them; `reach`: studs from there to the front of them.
type Mover = { at: Vector3, soon: Vector3, feet: number, reach: number }

-- How far an animal sticks out. Measuring one takes a while, so not every time.
local MEASURE_SECONDS = 5
local measured: { [Model]: { reach: number, at: number } } = setmetatable({}, { __mode = "k" }) :: any
local function reachOf(animal: Model): number
	local known = measured[animal]
	if not known or os.clock() - known.at > MEASURE_SECONDS then
		known = { reach = Riding.gateReach(animal) - BarnGate.REACH, at = os.clock() }
		measured[animal] = known
	end
	return known.reach
end

local function movers(): { Mover }
	local out: { Mover } = {}
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if root and not RideService.isGuest(player) then
			local animal = RideService.animalOf(player)
			local at = if animal then animal:GetPivot().Position else root.Position
			table.insert(out, {
				at = at,
				soon = at + root.AssemblyLinearVelocity * BarnGate.AHEAD_SECONDS,
				feet = if animal then at.Y else at.Y - STANDING,
				reach = if animal then reachOf(animal) else 0,
			})
		end
	end
	return out
end

-- The ones that walk along behind a player.
local function followers(): { Mover }
	local out: { Mover } = {}
	for _, one in CollectionService:GetTagged(Animals.TAG) do
		if one:IsA("Model") and (one:GetAttribute("Leashed") or one:GetAttribute("LedBy")) then
			local at = Animals.currentCFrame(one).Position
			table.insert(out, { at = at, soon = at, feet = at.Y, reach = reachOf(one) })
		end
	end
	return out
end

local function anyWithin(list: { Mover }, base: BasePart, half: Vector2, studs: number): boolean
	for _, one in list do
		if
			BarnGate.gap(base.CFrame, half, one.at, one.feet) <= one.reach + studs
			or BarnGate.gap(base.CFrame, half, one.soon, one.feet) <= one.reach + studs
		then
			return true
		end
	end
	return false
end

local function tick()
	local now = os.clock()
	local players = movers()
	local behind: { Mover }? = nil -- only looked up when a gate wants to shut
	local function clear(base: BasePart, half: Vector2, studs: number): boolean
		if anyWithin(players, base, half, studs) then
			return false
		end
		behind = behind or followers()
		return not anyWithin(behind :: { Mover }, base, half, 0)
	end
	for model, gate in gates do
		local base = BarnGate.base(model)
		if not base or model:GetAttribute(BarnGate.HELD) then
			continue
		elseif model:GetAttribute("Open") then
			if now >= gate.shutAt - BarnGate.LINGER then
				if not clear(base, gate.half, BarnGate.AWAY) then
					gate.shutAt = now + BarnGate.LINGER
				elseif now >= gate.shutAt then
					setOpen(model, false)
				end
			end
			continue
		end
		if gate.byHand then
			gate.byHand = anyWithin(players, base, gate.half, BarnGate.AWAY)
		elseif anyWithin(players, base, gate.half, BarnGate.NEAR) then
			setOpen(model, true, BarnGate.LINGER)
			continue
		end
		-- Never solid with somebody in it: they would be stuck, or thrown out.
		if gate.solidAt and now >= gate.solidAt and clear(base, gate.half, BODY) then
			gate.solidAt = nil
			for _, part in gate.leaves do
				part.CanCollide = true
			end
		end
	end
end

local function add(inst: Instance)
	if not inst:IsA("Model") or gates[inst] or not inst:IsDescendantOf(workspace) then
		return
	end
	local model = inst :: Model
	local leaves: { BasePart } = {}
	local base = BarnGate.base(model)
	local half = Vector2.zero
	for _, leaf in model:GetChildren() do
		if leaf.Name == BarnGate.LEAF_NAME and leaf:IsA("Model") then
			if base then
				leaf:SetAttribute(BarnGate.HINGE, base.CFrame:ToObjectSpace(leaf:GetPivot()))
			end
			for _, d in leaf:GetDescendants() do
				if d:IsA("BasePart") then
					if base then
						local shut = base.CFrame:ToObjectSpace(d.CFrame)
						d:SetAttribute(BarnGate.SHUT, shut)
						local x, y, z = shut.RightVector * d.Size.X / 2, shut.UpVector * d.Size.Y / 2, shut.LookVector * d.Size.Z / 2
						half = half:Max(Vector2.new(
							math.abs(shut.X) + math.abs(x.X) + math.abs(y.X) + math.abs(z.X),
							math.abs(shut.Z) + math.abs(x.Z) + math.abs(y.Z) + math.abs(z.Z)
						))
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
	gates[model] = { leaves = leaves, prompt = prompt, half = half, shutAt = 0, solidAt = nil, byHand = false, held = false }
	model:SetAttribute("Open", false)
	prompt.Triggered:Connect(function()
		press(model)
	end)
	settle(model)
end

local function openGate(player: Player, payload: any): any
	local model = payload.gate
	local gate = if typeof(model) == "Instance" then gates[model :: Model] else nil
	local base = gate and BarnGate.base(model)
	local animal = RideService.animalOf(player)
	if not gate or not base or not animal then
		return Net.fail("You can't open that right now.")
	end
	local at = animal:GetPivot().Position
	if BarnGate.away(base.Position, at, at.Y) > Riding.gateReach(animal) + SLACK then
		return Net.fail("Ride up to the gate first.")
	end
	if not model:GetAttribute(BarnGate.HELD) then
		press(model)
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
	task.spawn(function()
		while true do
			tick()
			task.wait(CHECK_SECONDS)
		end
	end)
end

return BarnGateService
