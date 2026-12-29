--!strict
-- The valleys of World 1 and World 2 on the client:
--   * opens the zone barriers for this player when they may pass (they hold
--     its ticket, auto-buy can pay for it, or they are already inside), and says so when they may not;
--   * warns them near the way out if they are leaving without an animal, and
--     reminds them where to take the one on their lasso;
--   * asks first when they reset their character in a zone, which ends the trip too;
--   * blinks the eyes in the animal tunnels;
--   * keeps the jungle's fires licking and flickering.
-- The server has the last word on who gets through (World1Service).
--   World1.start(player)
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")
local StarterGui = game:GetService("StarterGui")

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Valleys = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Valleys"))
local Worlds = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Worlds"))
local OpenZones = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("OpenZones"))
local ZoneNeeds = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ZoneNeeds"))
local Chase = require(script.Parent.Chase.Controller)
local State = require(script.Parent.State)
local LeaveWarning = require(script.Parent.UI.LeaveWarning)
local Notifications = require(script.Parent.UI.Notifications)
local Util = require(script.Parent.Util)
local Window = require(script.Parent.UI.Window)
local WorldUI = require(script.Parent.UI.WorldUI)

local World1 = {}

-- How see-through a barrier is. World 2's stand in the dark, where they would glare.
local OPEN: { [string]: number } = { W1_Barrier = 0.88, W2_Barrier = 0.93 }
local SHUT: { [string]: number } = { W1_Barrier = 0.74, W2_Barrier = 0.82 }
local HINT_EVERY = 6
local WARN_WITHIN = 34 -- studs from the way out
local WARN_AGAIN = 50 -- after going back in at least this far, or...
local WARN_EVERY = 20 -- ...after this many seconds
local REMIND_EVERY = 45 -- seconds between reminders while leading an animal

-- `zone` counts on through the worlds, like the attributes (OpenZones).
local function mayPass(player: Player, barrier: Instance, zone: number): boolean
	if not barrier:GetAttribute("NeedsTicket") then
		return true
	end
	local here = player:GetAttribute("World1Zone")
	if type(here) == "number" and here >= zone and OpenZones.worldOf(here) == OpenZones.worldOf(zone) then
		return true
	end
	local tickets = player:GetAttribute("TicketsZone" .. zone)
	return type(tickets) == "number" and tickets > 0
end

-- Auto-buy would pay for this zone, but nothing in it is within the player's reach.
local function mustAsk(zone: Worlds.Zone?, number: number): boolean
	local s = State.current
	return zone ~= nil
		and zone.open
		and s.autoTickets
		and not (number == 1 and s.freeTicket)
		and s.coins >= zone.price
		and ZoneNeeds.tooHard(number, s.levels.speed.level, s.levels.strength.level)
end

local ASK_AGAIN = 14 -- studs to step back from a barrier before it asks again

local function runBarrier(player: Player)
	local asked: { [Instance]: boolean } = {}
	local shutAt: { [Instance]: number? } = {}
	local nextHint = 0
	while true do
		task.wait(0.1)
		for _, valley in Valleys.LIST do
			local world = Worlds.get(valley.world)
			for _, barrier in CollectionService:GetTagged(valley.barrier) do
				if not barrier:IsA("BasePart") then
					continue
				end
				local id = barrier:GetAttribute("Zone") :: number
				local number = OpenZones.number(valley.world, id)
				local open = mayPass(player, barrier, number)
				if open then
					shutAt[barrier] = nil
				elseif not barrier.CanCollide then
					-- Spending the ticket and entering the zone arrive one after the
					-- other: wait a moment before closing on someone walking through.
					local at = shutAt[barrier] or os.clock() + 0.4
					shutAt[barrier] = at
					open = os.clock() < at
				end
				if barrier.CanCollide == open then
					barrier.CanCollide = not open
				end
				barrier.Transparency = if open then OPEN[valley.barrier] else SHUT[valley.barrier]
				if asked[barrier] then
					local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
					if root and root:IsA("BasePart") and math.abs(barrier.CFrame:PointToObjectSpace(root.Position).Z) > ASK_AGAIN then
						asked[barrier] = nil
					end
				end
				if not open and os.clock() > nextHint then
					local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
					if root and root:IsA("BasePart") then
						local p = barrier.CFrame:PointToObjectSpace(root.Position)
						if math.abs(p.Z) < 4 and math.abs(p.X) < barrier.Size.X / 2 then
							local zone = Worlds.zone(valley.world, id)
							if mustAsk(zone, number) then
								if not asked[barrier] and not Window.isOpen() and not Chase.isBusy() then
									asked[barrier] = true
									WorldUI.askAutoTicket(id, root.Position, valley.world)
								end
								continue
							end
							nextHint = os.clock() + HINT_EVERY
							local seller = Worlds.TICKET_SELLER.name
							local short = if zone then zone.price - State.current.coins else 0
							local text = if not (zone and zone.open and world and world.open)
								then string.format("Zone %d isn't open yet.", id)
								elseif number == 1 and State.current.freeTicket then string.format("%s beside the gate has a free ticket for you.", seller)
								elseif State.current.autoTickets and short > 0 then string.format("You need %s more coins for a Zone %d ticket.", Util.commas(short), id)
								else string.format("You need a Zone %d ticket to go in. Buy one from %s beside the gate.", id, seller)
							Notifications.show(text, "info")
						end
					end
				end
			end
		end
	end
end

-- On the way out of the first zone: leaving ends the trip, and the tickets with it.
local function runLeaving(player: Player)
	local warned, warnedAt = false, 0
	local before: number? = nil -- studs from the way out at the last look
	local remindAt: number? = nil
	while true do
		task.wait(0.2)
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
		local zone = player:GetAttribute("World1Zone")
		local valley = Valleys.of(player)
		if not (root and root:IsA("BasePart") and valley and type(zone) == "number" and zone > 0) then
			warned, before, remindAt = false, nil, nil
			continue
		end
		local now = os.clock()
		local out = valley.layout.BARRIER_Z - valley.layout.toLocal(root.Position).Z
		local animal = player:GetAttribute("LeadingAnimal")
		if animal then
			-- The first message comes from the server as the lasso goes on.
			remindAt = remindAt or now + REMIND_EVERY
			if now > (remindAt :: number) then
				remindAt = now + REMIND_EVERY
				Notifications.show(string.format("Take your %s back to the %s to claim it!", tostring(animal), valley.gate), "info")
			end
		else
			remindAt = nil
			if out > WARN_AGAIN or now - warnedAt > WARN_EVERY then
				warned = false
			end
			local leaving = before ~= nil and out < (before :: number) - 0.4
			if not warned and leaving and out < WARN_WITHIN and Valleys.hasTickets(valley) and not player:GetAttribute("NoCatch") then
				warned, warnedAt = true, now
				Notifications.show("You haven't caught an animal yet! If you leave now, your ticket is wasted.", "error")
			end
		end
		before = out
	end
end

-- Reset Character in Roblox's own menu. Ours only takes its place while they are in a zone.
local function watchReset(player: Player)
	local asked = Instance.new("BindableEvent")
	asked.Event:Connect(function()
		local function reset()
			local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
			if humanoid then
				humanoid.Health = 0
			end
		end
		if Chase.isBusy() then
			reset() -- the way out if a chase ever gets stuck
		else
			LeaveWarning.check(reset)
		end
	end)
	local ours = false
	while true do
		local zone = player:GetAttribute("World1Zone")
		local want = type(zone) == "number" and zone > 0
		-- Fails until Roblox's menu has loaded, so keep trying.
		if want ~= ours and pcall(StarterGui.SetCore, StarterGui, "ResetButtonCallback", if want then asked else true) then
			ours = want
		end
		task.wait(0.5)
	end
end

local function setEyes(eyes: Instance, shown: boolean)
	for _, part in eyes:GetChildren() do
		if part:IsA("BasePart") then
			part.Transparency = if shown then 0.1 else 1
		end
	end
end

local function runEyes()
	local rng = Random.new()
	while true do
		task.wait(rng:NextNumber(0.6, 1.8))
		local all = CollectionService:GetTagged("W1_Eyes")
		if #all > 0 then
			local eyes = all[rng:NextInteger(1, #all)]
			task.spawn(function()
				for _ = 1, rng:NextInteger(1, 3) do
					setEyes(eyes, true)
					task.wait(rng:NextNumber(0.8, 2.4))
					setEyes(eyes, false)
					task.wait(0.14)
				end
			end)
		end
	end
end

-- The modelled flames stretch, shrink and lean, and the light on them flickers.
-- The sparks and smoke are particles that the server put there.
local FIRE_DISTANCE = 260
type Fire = { size: Vector3, cf: CFrame, up: Enum.Axis, tall: number, seed: number, lights: { { light: PointLight, brightness: number } } }

local function runFires()
	local fires: { [BasePart]: Fire } = {}
	local function add(flame: Instance)
		if not flame:IsA("BasePart") or not flame:IsDescendantOf(workspace) then
			return
		end
		local cf, size = flame.CFrame, flame.Size
		-- The part's own axis that points up, however the importer turned it.
		local x, y, z = math.abs(cf.RightVector.Y), math.abs(cf.UpVector.Y), math.abs(cf.LookVector.Y)
		local up = if y >= x and y >= z then Enum.Axis.Y elseif x >= z then Enum.Axis.X else Enum.Axis.Z
		fires[flame] = {
			size = size,
			cf = cf,
			up = up,
			tall = if up == Enum.Axis.Y then size.Y elseif up == Enum.Axis.X then size.X else size.Z,
			seed = (cf.X * 0.37 + cf.Z * 0.73) % 100,
			lights = {},
		}
	end
	CollectionService:GetInstanceAddedSignal("W1_Fire"):Connect(add)
	CollectionService:GetInstanceRemovedSignal("W1_Fire"):Connect(function(flame)
		local fire = fires[flame :: BasePart]
		if fire then
			-- It may come back when the player does: leave it as it was.
			(flame :: BasePart).Size = fire.size;
			(flame :: BasePart).CFrame = fire.cf
			fires[flame :: BasePart] = nil
		end
	end)
	for _, flame in CollectionService:GetTagged("W1_Fire") do
		add(flame)
	end
	RunService.RenderStepped:Connect(function()
		local camera = workspace.CurrentCamera
		if not camera then
			return
		end
		local eye = camera.CFrame.Position
		local t = os.clock()
		for flame, fire in fires do
			if (fire.cf.Position - eye).Magnitude > FIRE_DISTANCE then
				continue
			end
			local slow = math.noise(t * 1.7, fire.seed)
			local quick = math.noise(t * 5.5, fire.seed, 7)
			local stretch = 1 + slow * 0.3 + quick * 0.3
			local s = fire.size
			flame.Size = if fire.up == Enum.Axis.Y
				then Vector3.new(s.X, s.Y * stretch, s.Z)
				elseif fire.up == Enum.Axis.X then Vector3.new(s.X * stretch, s.Y, s.Z)
				else Vector3.new(s.X, s.Y, s.Z * stretch)
			-- Stretches and leans from its foot. A wide part holds two fires, which only stretch.
			local lean = if math.max(s.X, s.Y, s.Z) > fire.tall * 3 then 0 else 0.16
			local foot = CFrame.new(fire.cf.Position - Vector3.new(0, fire.tall / 2, 0))
			flame.CFrame = foot
				* CFrame.Angles(math.noise(t * 1.9, fire.seed, 20) * lean, 0, math.noise(t * 1.9, fire.seed, 40) * lean)
				* CFrame.new(0, fire.tall * stretch / 2, 0)
				* fire.cf.Rotation
			if #fire.lights == 0 and flame.Parent then
				for _, d in flame.Parent:GetDescendants() do
					if d:IsA("PointLight") then
						table.insert(fire.lights, { light = d, brightness = d.Brightness })
					end
				end
			end
			for _, l in fire.lights do
				l.light.Brightness = l.brightness * (1 + slow * 0.35 + quick * 0.5)
			end
		end
	end)
end

function World1.start(player: Player)
	task.spawn(runBarrier, player)
	task.spawn(runLeaving, player)
	task.spawn(watchReset, player)
	task.spawn(runEyes)
	runFires()
end

return World1
