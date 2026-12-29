--!strict
-- The abandoned mine at the end of World 1, on this player's own screen (docs/WORLD2.md, "The way in").
-- It takes two tools, one hold of the prompt each. With the pickaxe every blow sends a boulder or
-- a board tumbling off, then with the shovel every scoop takes a heap of earth, which piles up at
-- the sides. Letting go keeps what is dug for as long as the player is in the game.
-- Once it is open the lamp burns, and the prompt in the doorway takes them down to World 2.
-- Another in the tunnel behind World 2's hub takes them back up.
--   AbandonedMine.start()
--
-- The model is one for everybody, tag W1_Mine, built buried by server/World/World1.luau. The
-- server keeps who has dug it out (MineService). Its prompts are made here, so that each player
-- has the ones they need.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Config = ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config")
local DigPoses: { [string]: { clip: string, length: number, hit: number } } = require(Config:WaitForChild("DigPoses")) :: any
local World2Layout = require(Config:WaitForChild("World2Layout"))
local Worlds = require(Config:WaitForChild("Worlds"))
local AnimationLibrary = require(script.Parent.Chase.AnimationLibrary)
local Controls = require(script.Parent.Controls)
local Loading = require(script.Parent.Loading)
local Net = require(script.Parent.Net)
local Riding = require(script.Parent.Riding)
local State = require(script.Parent.State)
local LeaveWarning = require(script.Parent.UI.LeaveWarning)
local Notifications = require(script.Parent.UI.Notifications)

local AbandonedMine = {}

local TAG = "W1_Mine"
local WORLD = 2 -- where it leads
local FROM = 1 -- and where it starts
local ENTER_SECONDS = 0.8
local REACH = 15
-- What goes when: what lies on the earth from front to back, and then the earth.
local ORDER = { "Boulder1", "Plank1", "Boulder2", "Boulder3", "Plank2", "Boulder4", "Boulder5", "Plank3", "Boulder6", "Dirt1", "Dirt2", "Dirt3", "Dirt4", "Dirt5" }
local TOOLS = { Pickaxe = "Break the rocks", Shovel = "Shovel the dirt" }
local AFTER = 0.25 -- seconds from the last blow until the hold is done
local STAND_OFF = 3.6 -- studs from the middle of the player to what they strike
local MAX_STEP, STEP_SECONDS = 6, 0.3
local TUMBLE, SINK = 1.1, 1.2 -- seconds one piece takes
local FLAT = 0.04 -- how high a heap still is when it is gone
local ASIDE = 13 -- studs to the side that a boulder rolls
local DUST = "rbxasset://textures/particles/smoke_main.dds"
local EARTH = ColorSequence.new(Color3.fromRGB(186, 118, 82), Color3.fromRGB(214, 160, 118))

type Rest = { cf: CFrame, size: Vector3 }
type Going = { part: BasePart, rest: Rest, since: number, earth: boolean, side: number }
type Mine = {
	model: Model,
	pieces: { BasePart }, -- in ORDER
	heaps: { BasePart }, -- the two that grow
	middle: Vector3,
	gone: number, -- how many of the pieces have been sent off
	heaped: number, -- how big the heaps are, 0 to 1. They follow the digging
	going: { Going },
	dust: ParticleEmitter?,
	dig: ProximityPrompt?,
	door: ProximityPrompt?,
}

-- How the pieces stood when they first came from the server. The same ones can come back after
-- streaming out, as we left them.
local rests: { [BasePart]: Rest } = setmetatable({}, { __mode = "k" }) :: any
local mines: { [Instance]: Mine } = {}
local dug = 0 -- how many of ORDER are gone: 0 buried, all of them open
local holding = false
local asking = false -- the server is being told
local back: ProximityPrompt? = nil -- in World 2, the way back up

local function restOf(part: BasePart): Rest
	local rest = rests[part]
	if not rest then
		rest = { cf = part.CFrame, size = part.Size }
		rests[part] = rest
	end
	return rest
end

-- Squashes a part to a share of its height, its foot staying where it is. Importers can turn a
-- mesh on its side, so its own axis that points up is looked for.
local function squash(part: BasePart, rest: Rest, height: number, width: number)
	local cf, s = rest.cf, rest.size
	local x, y, z = math.abs(cf.RightVector.Y), math.abs(cf.UpVector.Y), math.abs(cf.LookVector.Y)
	local up = if x > y and x > z then Vector3.xAxis elseif y >= z then Vector3.yAxis else Vector3.zAxis
	local by = Vector3.one * width + up * (height - width)
	part.Size = s * by
	local tall = s:Dot(up)
	part.CFrame = cf + Vector3.new(0, -tall * (1 - height) / 2, 0)
end

local function hide(part: BasePart)
	part.Transparency = 1
	part.CanCollide = false
	part.CanQuery = false
end

local function putBack(part: BasePart)
	local rest = restOf(part)
	part.Size, part.CFrame = rest.size, rest.cf
	part.Transparency = 0
	part.CanCollide = true
	part.CanQuery = true
end

local function puff(mine: Mine, at: Vector3, count: number)
	local dust = mine.dust
	if dust then
		(dust.Parent :: Attachment).WorldPosition = at
		dust:Emit(count)
	end
end

local function isEarth(name: string?): boolean
	return name ~= nil and string.sub(name, 1, 4) == "Dirt"
end

local function sendOff(mine: Mine, index: number)
	local part = mine.pieces[index]
	local rest = restOf(part)
	local earth = isEarth(part.Name)
	local off = rest.cf.Position.X - mine.middle.X
	part.CanCollide = false
	part.CanQuery = false
	table.insert(mine.going, {
		part = part,
		rest = rest,
		since = os.clock(),
		earth = earth,
		side = if math.abs(off) < 1.5 then (if index % 2 == 0 then 1 else -1) else math.sign(off),
	})
	puff(mine, rest.cf.Position, if earth then 16 else 7)
end

-- The share of the earth that is dug: that is what the heaps are made of.
local function earthDug(): number
	local all, gone = 0, 0
	for i, name in ORDER do
		if isEarth(name) then
			all += 1
			gone += if i <= dug then 1 else 0
		end
	end
	return gone / all
end

local function growHeaps(mine: Mine, share: number)
	mine.heaped = share
	for _, heap in mine.heaps do
		local shown = share > 0.08
		heap.Transparency = if shown then 0 else 1
		heap.CanCollide = shown
		if shown then
			local size = 0.3 + 0.7 * share
			squash(heap, restOf(heap), size, size)
		end
	end
end

-- Moves what is on its way out. Boulders and boards roll down to the side and sink into the
-- ground there; earth sinks where it lies.
local function animate(mine: Mine)
	for i = #mine.going, 1, -1 do
		local g = mine.going[i]
		local t = (os.clock() - g.since) / (if g.earth then SINK else TUMBLE)
		if t >= 1 or not g.part.Parent then
			hide(g.part)
			table.remove(mine.going, i)
		elseif g.earth then
			local e = t * t * (3 - 2 * t)
			squash(g.part, g.rest, 1 - (1 - FLAT) * e, 1 - 0.25 * e)
		else
			local from = g.rest.cf.Position
			local low = math.min(g.rest.size.X, g.rest.size.Y, g.rest.size.Z) / 2
			local floor = mine.middle.Y + low
			-- Up a little and then down, as thrown; for the last part it sinks into the ground.
			local fall = math.min(t / 0.7, 1)
			local y = from.Y + (floor - from.Y) * fall * fall + 3 * math.sin(math.pi * fall)
			local under = math.max(t - 0.7, 0) / 0.3 * low * 2.6
			local at = Vector3.new(from.X + g.side * ASIDE * fall, y - under, from.Z + 4 * fall)
			g.part.CFrame = CFrame.new(at) * CFrame.Angles(fall * 1.6, 0, -g.side * fall * 4.2) * g.rest.cf.Rotation
		end
	end
end

local function lamp(mine: Mine, on: boolean)
	local glow = mine.model:FindFirstChild("Glow", true)
	if glow and glow:IsA("BasePart") then
		glow.Material = if on then Enum.Material.Neon else Enum.Material.SmoothPlastic
		glow.Color = if on then Color3.fromRGB(255, 206, 134) else Color3.fromRGB(120, 108, 92)
		local light = glow:FindFirstChildOfClass("PointLight")
		if light then
			light.Enabled = on
		end
	end
end

-- The mine as it is with `dug` pieces gone, at once, without anything flying about.
local function settle(mine: Mine)
	table.clear(mine.going)
	mine.gone = dug
	for i, part in mine.pieces do
		putBack(part)
		if i <= mine.gone then
			hide(part)
		end
	end
	growHeaps(mine, earthDug())
	lamp(mine, dug >= #ORDER)
end

local function advance()
	for _, mine in mines do
		while mine.gone < math.min(dug, #mine.pieces) do
			mine.gone += 1
			sendOff(mine, mine.gone)
		end
	end
end

-- What the next pieces take: the tool, and how many of them it is good for.
local function nextStage(): (string, number)
	local earth = isEarth(ORDER[dug + 1])
	local count = 0
	for i = dug + 1, #ORDER do
		if isEarth(ORDER[i]) ~= earth then
			break
		end
		count += 1
	end
	return if earth then "Shovel" else "Pickaxe", count
end

-- The player's level in what the tool takes.
local function levelFor(tool: string): number
	return (State.current.levels :: any)[Worlds.MINE_NEEDS[tool].stat].level
end

local function mayUse(tool: string): boolean
	return State.current.isAdmin or levelFor(tool) >= Worlds.MINE_NEEDS[tool].level
end

local function refreshPrompts()
	local open = State.current.unlocks.mine == true
	for _, mine in mines do
		local dig = mine.dig
		if dig then
			dig.Enabled = State.current.mineOpen and not open and not asking and dug < #ORDER
			if not holding and dug < #ORDER then
				local tool, count = nextStage()
				local pose = DigPoses[tool]
				local need = Worlds.MINE_NEEDS[tool]
				local able = mayUse(tool)
				dig.HoldDuration = if able then (count - 1) * pose.length + pose.hit + AFTER else 0
				dig.ActionText = TOOLS[tool]
				dig.ObjectText = if able then "Buried mine" else string.format("Needs %s %d", need.name, need.level)
			end
		end
		if mine.door then
			mine.door.Enabled = State.current.mineOpen and open
		end
	end
	if back then
		back.Enabled = open or State.current.isAdmin
	end
end

-- What the server says: dug out, or (also after an admin buried it again) not.
local function refresh()
	if not holding and not asking then
		local open = State.current.unlocks.mine == true
		if open ~= (dug >= #ORDER) then
			dug = if open then #ORDER else 0
			for _, mine in mines do
				settle(mine)
			end
		end
	end
	refreshPrompts()
end

local function finished()
	asking = true
	refreshPrompts()
	local result = Net.call("DigMine", {})
	asking = false
	if result.ok then
		for _, mine in mines do
			lamp(mine, true)
		end
		Notifications.show("You uncovered an old mine! Go in and see where it leads.", "success")
	else
		dug = 0
		for _, mine in mines do
			settle(mine)
		end
	end
	refresh()
end

local function enter()
	LeaveWarning.check(function()
		local result = Loading.travel("Down into the old mine...", nil, function()
			return Net.call("EnterMine", {})
		end, WORLD)
		if not (result and result.ok) then
			return
		end
		local world = Worlds.get(WORLD) :: Worlds.World
		if State.current.unlocks[world.unlock :: string] then
			Notifications.show("Welcome to " .. world.name .. "!", "success")
		else
			Notifications.show("You dug all the way through! Link the old portal just outside, and you can come back any time.", "info")
		end
	end)
end

local function goBack()
	LeaveWarning.check(function()
		local result = Loading.travel("Back up through the old mine...", nil, function()
			return Net.call("LeaveMine", {})
		end, FROM)
		if result and result.ok then
			Notifications.show("You're back in World 1! Catching here takes tickets, from the first gate.", "info")
		end
	end)
end

local function promptIn(part: Instance, name: string, action: string, object: string, seconds: number): ProximityPrompt
	-- One that was here before the mine streamed out and back.
	local old = part:FindFirstChild(name)
	if old then
		old:Destroy()
	end
	local p = Instance.new("ProximityPrompt")
	p.Name = name
	p.ActionText = action
	p.ObjectText = object
	p.HoldDuration = seconds
	p.MaxActivationDistance = REACH
	p.RequiresLineOfSight = false
	p.Enabled = false
	p.Parent = part
	return p
end

local function prompt(mine: Mine, spot: string, name: string, action: string, object: string, seconds: number): ProximityPrompt?
	local part = mine.model:FindFirstChild(spot, true)
	return if part then promptIn(part, name, action, object, seconds) else nil
end

-- The tunnel in World 2 is one still model for everybody, so this stands in it by itself.
local function addBack()
	local spot = Instance.new("Part")
	spot.Name = "MineBackSpot"
	spot.Size = Vector3.one
	spot.CFrame = CFrame.new(World2Layout.ENTRY_BACK)
	spot.Transparency = 1
	spot.Anchored = true
	spot.CanCollide, spot.CanTouch, spot.CanQuery = false, false, false
	spot.Parent = workspace
	local p = promptIn(spot, "BackPrompt", "Go back up", "To World 1", ENTER_SECONDS)
	p.Triggered:Connect(goBack)
	back = p
end

-- Turns the player to a piece and brings them up to what lies in front of it.
local function stepUp(root: BasePart, piece: BasePart)
	local to = restOf(piece).cf.Position - root.Position
	local flat = Vector3.new(to.X, 0, to.Z)
	if flat.Magnitude < 0.5 then
		return
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { root.Parent :: Instance }
	params.RespectCanCollide = true
	local hit = workspace:Raycast(root.Position - Vector3.new(0, 1, 0), flat, params)
	local free = if hit then (hit.Position - root.Position) * Vector3.new(1, 0, 1) else flat
	local step = math.clamp(free.Magnitude - STAND_OFF, 0, MAX_STEP)
	local spot = root.Position + flat.Unit * step
	TweenService:Create(root, TweenInfo.new(STEP_SECONDS, Enum.EasingStyle.Sine, Enum.EasingDirection.Out), {
		CFrame = CFrame.lookAt(spot, spot + flat),
	}):Play()
end

local function walking(on: boolean)
	pcall(function()
		local controls = Controls.get()
		if controls and on then
			controls:Enable()
		elseif controls then
			controls:Disable()
		end
	end)
end

-- Digs with the tool that is next for as long as the prompt is held: one piece goes each time it strikes.
local function dig(mine: Mine, still: () -> boolean)
	local character = Players.LocalPlayer.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not humanoid or not (root and root:IsA("BasePart")) then
		return
	end
	local tool, count = nextStage()
	local pose = DigPoses[tool]
	humanoid:UnequipTools()
	walking(false)
	local track = AnimationLibrary.loadClip(humanoid, pose.clip)
	if track then
		track:Play(0.12)
	end
	task.spawn(Net.call, "HoldDigTool", { tool = tool })
	local began = os.clock()
	for blow = 1, count do
		local piece = mine.pieces[dug + 1]
		if piece then
			stepUp(root, piece)
		end
		local lands = (blow - 1) * pose.length + pose.hit
		while still() and os.clock() - began < lands do
			RunService.Heartbeat:Wait()
		end
		if not still() then
			break
		end
		dug += 1
		advance()
		puff(mine, (root.CFrame * CFrame.new(0, -1.8, -STAND_OFF)).Position, 6)
		if blow < count then
			-- The step to the next piece waits until the tool is up again.
			while still() and os.clock() - began < blow * pose.length do
				RunService.Heartbeat:Wait()
			end
		else
			task.wait(AFTER)
		end
	end
	if track then
		track:Stop(0.2)
		task.delay(0.5, function()
			track:Destroy()
		end)
	end
	if dug < #ORDER then
		task.spawn(Net.call, "HoldDigTool", {})
	end
end

local function hookDig(mine: Mine, p: ProximityPrompt)
	local held = false -- the button is down
	p.PromptButtonHoldBegan:Connect(function()
		if holding or asking or dug >= #ORDER or not mayUse((nextStage())) then
			return
		elseif Riding.animal() then
			Notifications.show("Get off your animal first.", "info")
			return
		end
		holding, held = true, true
		local character = Players.LocalPlayer.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		local ok, problem = pcall(dig, mine, function()
			return held and p.Parent ~= nil and mines[mine.model] == mine and humanoid ~= nil and humanoid.Health > 0
		end)
		walking(true)
		holding = false
		if not ok then
			warn("[Farmerville] Digging:", problem)
		end
		if dug >= #ORDER and State.current.unlocks.mine ~= true then
			finished()
		else
			refresh()
		end
	end)
	p.PromptButtonHoldEnded:Connect(function()
		held = false
	end)
	p.Triggered:Connect(function()
		if holding or asking or dug >= #ORDER then
			return
		end
		local tool = nextStage()
		if not mayUse(tool) then
			local need = Worlds.MINE_NEEDS[tool]
			Notifications.show(string.format("You need %s %d for the %s. You have %d.", need.name, need.level, string.lower(tool), levelFor(tool)), "info")
		end
	end)
end

local function add(model: Instance)
	if mines[model] or not model:IsA("Model") then
		return
	end
	local dig = model:FindFirstChild("DigSpot", true)
	if not (dig and dig:IsA("BasePart")) then
		return
	end
	local mine: Mine = { model = model, pieces = {}, heaps = {}, middle = dig.Position - Vector3.new(0, 3, 0), gone = 0, heaped = 0, going = {} }
	for _, name in ORDER do
		local part = model:FindFirstChild(name, true)
		if part and part:IsA("BasePart") then
			table.insert(mine.pieces, part)
		end
	end
	for _, name in { "Spoil1", "Spoil2" } do
		local heap = model:FindFirstChild(name, true)
		if heap and heap:IsA("BasePart") then
			table.insert(mine.heaps, heap)
		end
	end
	local at = Instance.new("Attachment")
	at.Name = "Dust"
	local dust = Instance.new("ParticleEmitter")
	dust.Texture = DUST
	dust.Color = EARTH
	dust.Size = NumberSequence.new(2.5, 6.5)
	dust.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.45), NumberSequenceKeypoint.new(1, 1) })
	dust.Lifetime = NumberRange.new(0.8, 1.6)
	dust.Speed = NumberRange.new(3, 8)
	dust.SpreadAngle = Vector2.new(70, 70)
	dust.Drag = 2
	dust.RotSpeed = NumberRange.new(-40, 40)
	dust.Enabled = false
	dust.Parent = at
	at.Parent = dig
	mine.dust = dust
	mine.dig = prompt(mine, "DigSpot", "DigPrompt", TOOLS.Pickaxe, "Buried mine", 1)
	mine.door = prompt(mine, "DoorSpot", "MinePrompt", "Go down", "Abandoned mine", ENTER_SECONDS)
	if mine.dig then
		hookDig(mine, mine.dig)
	end
	if mine.door then
		mine.door.Triggered:Connect(enter)
	end
	mines[model] = mine
	settle(mine)
	refreshPrompts()
end

local function remove(model: Instance)
	local mine = mines[model]
	if mine then
		mines[model] = nil
		for _, p in { mine.dig, mine.door } :: { any } do
			p:Destroy()
		end
		if mine.dust then
			(mine.dust.Parent :: Instance):Destroy()
		end
	end
end

function AbandonedMine.start()
	addBack()
	CollectionService:GetInstanceAddedSignal(TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(TAG):Connect(remove)
	for _, model in CollectionService:GetTagged(TAG) do
		add(model)
	end
	State.Changed:Connect(refresh)
	refresh()
	RunService.Heartbeat:Connect(function(dt)
		local earth = earthDug()
		for _, mine in mines do
			if mine.heaped ~= earth then
				local by = dt / 0.9
				growHeaps(mine, mine.heaped + math.clamp(earth - mine.heaped, -by, by))
			end
			if #mine.going > 0 then
				animate(mine)
			end
		end
	end)
end

return AbandonedMine
