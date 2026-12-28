--!strict
-- Hank's delivery truck beside the order board (docs/ORDERS.md). Every order you fill hops into the bed as a
-- box. After 30 seconds without one the truck takes them away, and a while later it is back, empty.
--
--   OrderTruck.start(player)
--
-- Only you see your truck, because everyone has their own order board: nobody else's orders fill it, and
-- nobody else makes it leave. Where it drives and when is in Shared/Config/OrderTruck.luau; its wheels,
-- tailgate, springs and driver are ordinary clips (assets/animation/decor_truck.py).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Config.OrderTruck)
local DecorRig = require(Shared.Models.DecorRig)
local Assets = require(Shared.Util.Assets)
local Ground = require(Shared.Util.Ground)
local DecorClips = require(script.Parent.DecorClips)
local Riding = require(script.Parent.Riding)
local State = require(script.Parent.State)

local OrderTruck = {}

local ID = "order_truck"
local THROWN_FROM = 45 -- studs: from further away than this a box comes from beside the truck
local ARC = 4.5 -- studs a flying box rises above its way
local BESIDE, BESIDE_RIDING = 3, 9 -- studs the player keeps clear before the parked truck gets solid

-- What you bump into while it is parked: cab, floor of the bed, its three walls. { size, middle }
local SOLID = {
	{ Vector3.new(5, 5, 7.6), Vector3.new(0, 3, -3.2) },
	{ Vector3.new(5.6, 1.6, 6.3), Vector3.new(0, 1.92, 3.75) },
	{ Vector3.new(0.3, 2.3, 6.3), Vector3.new(-2.75, 3.87, 3.75) },
	{ Vector3.new(0.3, 2.3, 6.3), Vector3.new(2.75, 3.87, 3.75) },
}

type Box = { part: BasePart, rest: CFrame }
type Flight = { box: Box, from: CFrame, to: CFrame, since: number, slot: number? }

local player: Player
local folder: Folder
local model: Model? = nil
local root: BasePart
local body: BasePart
local bodyRest: CFrame -- the body in the truck's own space, before any clip
local clear: { [BasePart]: number } = {} -- how see-through each part is by itself
local emitters: { ParticleEmitter } = {}
local solids: { BasePart } = {}
local solid = false

local trips = Config.trips(0)
local heap: { Box } = {}
local loaded: { Box } = {}
local flights: { Flight } = {}
local nextHeap = 0
local fade = 0
local speed = 0
local level: number? = nil -- the last ground height found
local shut, dropped = false, false
local tracks: { [string]: AnimationTrack } = {}

-------------------------------------------------------------------------------
-- Clips
-------------------------------------------------------------------------------
local function play(clip: string, fadeTime: number?)
	local old = tracks[clip]
	if old then
		old:Play(fadeTime or 0)
	elseif model then
		tracks[clip] = DecorClips.play(model, clip, fadeTime) :: AnimationTrack
	end
end

local function stop(clip: string, fadeTime: number?)
	local track = tracks[clip]
	if track and track.IsPlaying then
		track:Stop(fadeTime or 0)
	end
end

local function roll(pose: Config.Pose)
	local clip, other = "Truck_Wheels", "Truck_WheelsBack"
	if pose.speed < 0 then
		clip, other = other, clip
	end
	if pose.speed ~= 0 then
		if not (tracks[clip] and tracks[clip].IsPlaying) then
			play(clip)
			stop(other)
		end
		if tracks[clip] then
			tracks[clip]:AdjustSpeed(math.abs(pose.speed) / Config.WHEEL_TURN)
		end
	elseif speed ~= 0 and tracks[clip] then
		tracks[clip]:AdjustSpeed(0)
		if tracks[other] then
			tracks[other]:AdjustSpeed(0)
		end
	end
	if pose.steer ~= 0 and not (tracks.Truck_Steer and tracks.Truck_Steer.IsPlaying) then
		play("Truck_Steer")
	end
	local steer = tracks.Truck_Steer
	if steer and steer.IsPlaying then
		steer:AdjustSpeed(0)
		steer.TimePosition = math.clamp(1 + pose.steer, 0.01, 1.99)
	end
	-- setting off and stopping rock it on its springs
	if speed == 0 and pose.speed ~= 0 then
		play("Truck_Drive", 0.4)
		if pose.speed > 0 and pose.fade < 1 then
			play("Truck_PullAway")
		end
	elseif speed ~= 0 and pose.speed == 0 then
		stop("Truck_Drive", 0.3)
		play("Truck_Brake")
	end
	if (speed == 0) ~= (pose.speed == 0) then
		for _, emitter in emitters do
			emitter.Enabled = pose.speed ~= 0
		end
	end
	speed = pose.speed
end

-------------------------------------------------------------------------------
-- Where it is
-------------------------------------------------------------------------------
local function groundY(x: number, z: number): number?
	local y = Ground.terrainY(x, z)
	level = y or level
	return level
end

-- A place on flat ground, lifted onto the terrain with both axles.
local function onGround(frame: CFrame): CFrame
	local ahead = frame.LookVector * Config.AXLE
	local front, back = frame.Position + ahead, frame.Position - ahead
	local a, b = groundY(front.X, front.Z) or 0, groundY(back.X, back.Z) or 0
	return CFrame.lookAt(Vector3.new(back.X, b, back.Z), Vector3.new(front.X, a, front.Z)) * CFrame.new(0, 0, -Config.AXLE)
end

local function truckFrame(): CFrame
	return root.CFrame * CFrame.new(0, -0.1, 0)
end

local function setFade(to: number)
	if to == fade then
		return
	end
	fade = to
	for part, own in clear do
		part.Transparency = own + (1 - own) * to
	end
	for _, box in loaded do
		box.part.Transparency = to
	end
end

local function place(pose: Config.Pose)
	root.CFrame = onGround(pose.frame) * CFrame.new(0, 0.1, 0)
	setFade(pose.fade)
	roll(pose)
end

-- Solid only while it stands still, and never around somebody.
local function setSolid(on: boolean)
	if on == solid then
		return
	end
	if on then
		local character = player.Character
		local at = character and character:FindFirstChild("HumanoidRootPart")
		if not (at and at:IsA("BasePart")) then
			return
		end
		local p = truckFrame():PointToObjectSpace(at.CFrame.Position)
		local beside = if Riding.animal() or Riding.behind() then BESIDE_RIDING else BESIDE
		if math.abs(p.X) < Config.SIZE.X / 2 + beside and math.abs(p.Z) < Config.SIZE.Z / 2 + beside and math.abs(p.Y) < 14 then
			return
		end
		for i, part in solids do
			part.CFrame = truckFrame() * CFrame.new(SOLID[i][2])
		end
	end
	solid = on
	for _, part in solids do
		part.CanCollide = on
	end
end

-------------------------------------------------------------------------------
-- Boxes
-------------------------------------------------------------------------------
local function newBox(look: string): Box?
	local template = Assets.get("Items", "Item_" .. look)
	if not template then
		return nil
	end
	local built = Instance.new("Model")
	DecorRig.build(built, template, look)
	local part = built:FindFirstChildWhichIsA("BasePart", true)
	if not part then
		return nil
	end
	part.Name = "OrderBox"
	part.CanCollide, part.CanQuery, part.Massless = false, false, true
	local rest = part.CFrame
	part.Parent = folder
	built:Destroy()
	return { part = part, rest = rest }
end

-- Where a box leaves the player's hands.
local function hands(): CFrame
	local character = player.Character
	local at = character and character:FindFirstChild("HumanoidRootPart")
	if at and at:IsA("BasePart") and (at.CFrame.Position - Config.PARK.Position).Magnitude < THROWN_FROM then
		return at.CFrame * CFrame.new(0, 0, -2)
	end
	return onGround(Config.HEAP)
end

local function throw(box: Box, from: CFrame, to: CFrame, now: number, slot: number?)
	box.part.CFrame = from * box.rest
	table.insert(flights, { box = box, from = from, to = to, since = now, slot = slot })
end

local function load(now: number)
	local slot = trips.sent
	local to = truckFrame() * Config.slot(slot)
	local waiting = table.remove(heap)
	if waiting then
		for i = #flights, 1, -1 do -- it may still be on its way to the heap
			if flights[i].box == waiting then
				table.remove(flights, i)
			end
		end
		throw(waiting, waiting.part.CFrame * waiting.rest:Inverse(), to, now, slot)
		return
	end
	local box = newBox(Config.look(slot))
	if box then
		throw(box, hands(), to, now, slot)
	end
end

-- Orders filled while the truck is away or full wait on the grass.
local function pile(now: number)
	if trips.phase == "parked" and trips.sent < Config.CAPACITY then
		return
	end
	if #heap < math.min(trips.waiting, Config.HEAP_MOST) and now >= nextHeap then
		nextHeap = now + Config.THROW_GAP
		local box = newBox(Config.look(#heap + 1))
		if box then
			table.insert(heap, box)
			local spot = Config.heap(#heap)
			local ground = groundY(spot.X, spot.Z) or 0
			throw(box, hands(), spot + Vector3.new(0, ground, 0), now, nil)
		end
	end
end

local function land(flight: Flight)
	local box = flight.box
	if not flight.slot then
		box.part.CFrame = flight.to * box.rest
		return
	end
	-- it stays in its place in the bed, whatever the springs do just now
	local inBody = bodyRest:Inverse() * Config.slot(flight.slot) * box.rest
	box.part.CFrame = body.CFrame * inBody
	local weld = Instance.new("Weld")
	weld.Part0, weld.Part1, weld.C0 = body, box.part, inBody
	weld.Parent = box.part
	box.part.Anchored = false
	table.insert(loaded, box)
	play("Truck_Load")
end

local function fly(now: number)
	for i = #flights, 1, -1 do
		local flight = flights[i]
		local t = (now - flight.since) / Config.FLIGHT
		if t >= 1 then
			table.remove(flights, i)
			land(flight)
		else
			local across = t * t * (3 - 2 * t)
			local up = 4 * ARC * t * (1 - t)
			flight.box.part.CFrame = (flight.from:Lerp(flight.to, across) + Vector3.new(0, up, 0)) * flight.box.rest
		end
	end
end

-------------------------------------------------------------------------------
-- Every frame
-------------------------------------------------------------------------------
local PARKED: Config.Pose = { frame = Config.PARK, speed = 0, steer = 0, fade = 0 }

local function happen(event: string?, now: number)
	if event == "load" then
		load(now)
	elseif event == "leave" then
		shut = false
		stop("Truck_Parked")
		play("Truck_GateShut")
		play("Truck_Engine", 0.3)
		play("Truck_Wave")
	elseif event == "gone" then
		for _, box in loaded do
			box.part:Destroy()
		end
		table.clear(loaded)
		place(Config.pose("gone", 0))
		stop("Truck_Engine")
	elseif event == "come" then
		dropped = false
		play("Truck_Engine")
	elseif event == "park" then
		place(PARKED)
		stop("Truck_Steer", 0.3)
	end
end

local lastLook = 0
local function step()
	local now = os.clock()
	happen(trips.step(now), now)
	pile(now)
	fly(now)
	if trips.phase == "parked" then
		if now - lastLook > 0.25 then
			lastLook = now
			setSolid(true)
		end
		return
	end
	setSolid(false)
	if trips.phase == "gone" then
		return
	end
	local elapsed = now - trips.since
	place(Config.pose(trips.phase, elapsed))
	if trips.phase == "coming" and elapsed >= Config.BACK and not dropped then
		dropped = true
		stop("Truck_Engine", 0.4)
		play("Truck_Parked") -- holds the tailgate once the drop is over
		play("Truck_GateDrop")
	end
end

-------------------------------------------------------------------------------
-- Start
-------------------------------------------------------------------------------
local function build(template: Instance)
	folder = Instance.new("Folder")
	folder.Name = "OrderTruck"
	local truck = Instance.new("Model")
	truck.Name = "Truck"
	DecorRig.build(truck, template, ID)
	truck:RemoveTag(DecorRig.TAG) -- its clips are played here
	root = truck:FindFirstChild("HumanoidRootPart") :: BasePart
	body = truck:FindFirstChild("TruckBody") :: BasePart
	bodyRest = body.CFrame
	for _, d in truck:GetDescendants() do
		if d:IsA("BasePart") and d ~= root then
			clear[d] = d.Transparency
		elseif d:IsA("ParticleEmitter") then
			table.insert(emitters, d)
		end
	end
	for _, wall in SOLID do
		local part = Instance.new("Part")
		part.Name = "Solid"
		part.Size = wall[1]
		part.Transparency = 1
		part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery, part.CastShadow = true, false, false, false, false
		part.Parent = folder
		table.insert(solids, part)
	end
	truck.Parent = folder
	model = truck
	root.CFrame = onGround(Config.PARK) * CFrame.new(0, 0.1, 0)
	folder.Parent = workspace
	play("Truck_Parked")
end

-- How many orders were filled between two states: the same board, with more of it done.
function OrderTruck.filled(new: State.OrderBoard, old: State.OrderBoard): number
	if new.window ~= old.window or #new.list ~= #old.list then
		return 0
	end
	local count = 0
	for i, order in new.list do
		if order.done and not old.list[i].done then
			count += 1
		end
	end
	return count
end

function OrderTruck.start(who: Player)
	if model or player then
		return
	end
	player = who
	task.spawn(function()
		-- Without the imported pack, or before the ground is there, there is no truck.
		local template
		repeat
			task.wait(1)
			template = Assets.get("Items", "Item_" .. ID)
		until template and Ground.terrainY(Config.PARK.X, Config.PARK.Z)
		build(template :: Instance)
		trips = Config.trips(os.clock())
		State.Changed:Connect(function(new: State.PlayerState, old: State.PlayerState)
			local count = OrderTruck.filled(new.orders, old.orders)
			if count > 0 then
				trips.order(count, os.clock())
			end
		end)
		RunService.RenderStepped:Connect(step)
	end)
end

return OrderTruck
