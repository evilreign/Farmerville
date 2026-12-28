--!strict
-- The abandoned mine at the end of World 1, on this player's own screen (docs/WORLD2.md, "The way in").
-- Holding the prompt digs: boulders and boards tumble off, the earth sinks away heap by heap and
-- piles up at the sides. Letting go keeps what is dug for as long as the player is in the game.
-- Once it is open the lamp burns, and the prompt in the doorway takes them down to World 2.
--   AbandonedMine.start()
--
-- The model is one for everybody, tag W1_Mine, built buried by server/World/World1.luau. The
-- server keeps who has dug it out (MineService). Its prompts are made here, so that each player
-- has the ones they need.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Worlds = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Worlds"))
local Loading = require(script.Parent.Loading)
local Net = require(script.Parent.Net)
local State = require(script.Parent.State)
local LeaveWarning = require(script.Parent.UI.LeaveWarning)
local Notifications = require(script.Parent.UI.Notifications)

local AbandonedMine = {}

local TAG = "W1_Mine"
local WORLD = 2 -- where it leads
local DIG_SECONDS = 7 -- of holding, in all
local ENTER_SECONDS = 0.8
local REACH = 15
-- What goes when, front to back. Each starts as soon as this share of the digging is done.
local ORDER = { "Boulder1", "Plank1", "Boulder2", "Boulder3", "Dirt1", "Plank2", "Boulder4", "Dirt2", "Boulder5", "Plank3", "Dirt3", "Boulder6", "Dirt4", "Dirt5" }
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
	going: { Going },
	dust: ParticleEmitter?,
	dig: ProximityPrompt?,
	door: ProximityPrompt?,
}

-- How the pieces stood when they first came from the server. The same ones can come back after
-- streaming out, as we left them.
local rests: { [BasePart]: Rest } = setmetatable({}, { __mode = "k" }) :: any
local mines: { [Instance]: Mine } = {}
local progress = 0 -- 0 buried, 1 open
local holding = false
local asking = false -- the server is being told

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

local function sendOff(mine: Mine, index: number)
	local part = mine.pieces[index]
	local rest = restOf(part)
	local earth = string.sub(part.Name, 1, 4) == "Dirt"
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

local function growHeaps(mine: Mine, share: number)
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

-- The mine as it is at `progress`, at once, without anything flying about.
local function settle(mine: Mine)
	table.clear(mine.going)
	mine.gone = math.floor(progress * #mine.pieces + 1e-6)
	for i, part in mine.pieces do
		putBack(part)
		if i <= mine.gone then
			hide(part)
		end
	end
	growHeaps(mine, progress)
	lamp(mine, progress >= 1)
end

local function advance()
	for _, mine in mines do
		-- The last piece leaves just before the end, so that the way is free when it comes.
		local want = if progress >= 1 then #mine.pieces else math.floor(progress * #mine.pieces)
		while mine.gone < want do
			mine.gone += 1
			sendOff(mine, mine.gone)
		end
		growHeaps(mine, progress)
	end
end

local function refreshPrompts()
	local dug = State.current.unlocks.mine == true
	for _, mine in mines do
		if mine.dig then
			mine.dig.Enabled = State.current.mineOpen and not dug and not asking
			if not holding then
				mine.dig.HoldDuration = math.max(DIG_SECONDS * (1 - progress), 0.2)
				mine.dig.ActionText = if progress > 0 then "Keep digging" else "Dig it out"
			end
		end
		if mine.door then
			mine.door.Enabled = State.current.mineOpen and dug
		end
	end
end

-- What the server says: dug out, or (also after an admin buried it again) not.
local function refresh()
	if not holding and not asking then
		local dug = State.current.unlocks.mine == true
		if dug ~= (progress >= 1) then
			progress = if dug then 1 else 0
			for _, mine in mines do
				settle(mine)
			end
		end
	end
	refreshPrompts()
end

local function finished()
	progress = 1
	asking = true
	advance()
	refreshPrompts()
	local result = Net.call("DigMine", {})
	asking = false
	if result.ok then
		for _, mine in mines do
			lamp(mine, true)
		end
		Notifications.show("You uncovered an old mine! Go in and see where it leads.", "success")
	else
		progress = 0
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
			Notifications.show("There's an old portal down here. Link it, and you can come back any time.", "info")
		end
	end)
end

local function prompt(mine: Mine, spot: string, name: string, action: string, object: string, seconds: number): ProximityPrompt?
	local part = mine.model:FindFirstChild(spot, true)
	if not part then
		return nil
	end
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

local function hookDig(p: ProximityPrompt)
	local from = 0 -- how far it was when this hold began
	local began = 0
	p.PromptButtonHoldBegan:Connect(function()
		if holding or asking then
			return
		end
		holding = true
		from, began = progress, os.clock()
		while holding and p.Parent do
			-- Not to the end: that is Triggered's.
			progress = math.min(from + (os.clock() - began) / DIG_SECONDS, 0.99)
			advance()
			RunService.Heartbeat:Wait()
		end
		holding = false
		if not asking then
			refresh()
		end
	end)
	p.PromptButtonHoldEnded:Connect(function()
		holding = false
	end)
	p.Triggered:Connect(function()
		holding = false
		if not asking and State.current.unlocks.mine ~= true then
			finished()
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
	local mine: Mine = { model = model, pieces = {}, heaps = {}, middle = dig.Position - Vector3.new(0, 3, 0), gone = 0, going = {} }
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
	mine.dig = prompt(mine, "DigSpot", "DigPrompt", "Dig it out", "Buried mine", DIG_SECONDS)
	mine.door = prompt(mine, "DoorSpot", "MinePrompt", "Go down", "Abandoned mine", ENTER_SECONDS)
	if mine.dig then
		hookDig(mine.dig)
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
		holding = false
		for _, p in { mine.dig, mine.door } :: { any } do
			p:Destroy()
		end
		if mine.dust then
			(mine.dust.Parent :: Instance):Destroy()
		end
	end
end

function AbandonedMine.start()
	CollectionService:GetInstanceAddedSignal(TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(TAG):Connect(remove)
	for _, model in CollectionService:GetTagged(TAG) do
		add(model)
	end
	State.Changed:Connect(refresh)
	refresh()
	RunService.Heartbeat:Connect(function()
		for _, mine in mines do
			if #mine.going > 0 then
				animate(mine)
			end
		end
	end)
end

return AbandonedMine
