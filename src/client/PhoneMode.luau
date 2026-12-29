--!strict
-- Makes the game lighter on phones and tablets, and for who asks for it in the settings menu.
-- Other computers aren't touched, and neither are the animals, except for their shadows at
-- the last level.
--
--   PhoneMode.start(isBusy)   once; isBusy() is true while a chase owns the camera
--   PhoneMode.level()         0 on a computer, 1 on a phone, 2 or 3 on one that is slow
--   PhoneMode.setLow(on)      "Lower graphics" in the settings menu: the last level, on a computer too
--   PhoneMode.Changed         BindableEvent (level)
--
-- What cost the most, measured in the place that was published on Dec 26, 2026: 2.5
-- million triangles within 1,000 studs of the market and 1.7 million round Zone 1,
-- where Roblox advises to stay under a million. Most of it is plants (they always
-- show full detail, or they flicker) and what throws shadows, which is drawn twice.
--
-- So on a phone small plants are only there when you are close enough to make them
-- out, trees far off throw no shadow, and Roblox may simplify the lighting before
-- anything else. One that still can't keep up goes a level further, and stays there
-- until the player joins again, so nothing flips back and forth.
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Animals = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Animals"))

local PhoneMode = {}
PhoneMode.Changed = Instance.new("BindableEvent")

type Level = {
	plants: number, -- how far small plants show, compared to level 1
	shadows: number, -- studs within which trees and bushes throw a shadow
	grass: boolean, -- the grass blades on the ground
	bloom: boolean,
	animalShadows: boolean,
}
local LEVELS: { Level } = {
	{ plants = 1, shadows = 150, grass = true, bloom = true, animalShadows = true },
	{ plants = 0.7, shadows = 70, grass = false, bloom = false, animalShadows = true },
	{ plants = 0.45, shadows = 0, grass = false, bloom = false, animalShadows = false },
}

-- A level further when it is slower than this for two looks in a row. Phones that
-- save power stop at 30, which is no reason to go to level 3.
local TOO_SLOW = { 40, 24 }
local LOOK = 5 -- seconds a look takes
local SETTLE = 20 -- seconds after joining, or after a change, that don't count

-- Plants, by folder in Workspace.World.
local PLANT_FOLDERS = {
	{ "Nature", "Flowers" },
	{ "Nature", "Grass" },
	{ "Nature", "Bushes" },
	{ "Nature", "Trees" },
	{ "Village", "Plants" },
	{ "World1", "Plants" },
	{ "World1", "Trees" },
	{ "World2", "Small" },
}
local SMALL = 8 -- studs; what is bigger never disappears
local SEEN_FROM = 32 -- times its own size, for one that is small
local NEAREST, FURTHEST = 100, 230 -- studs
local HYSTERESIS = 1.1 -- it goes a bit further off than it comes
local PER_FRAME = 120 -- plants looked at in a frame

type Plant = { part: BasePart, at: Vector3, seenFrom: number?, shadow: boolean, hidden: boolean, dark: boolean }
local plants: { Plant } = {}
local indexOf: { [BasePart]: number } = {}
local cursor = 0
local level = 0
local own = 0 -- the level this machine has without the setting
local low = false
local started = false

function PhoneMode.level(): number
	return level
end

local function addPlant(inst: Instance)
	if not inst:IsA("BasePart") or indexOf[inst] then
		return
	end
	local size = math.max(inst.Size.X, inst.Size.Y, inst.Size.Z)
	local small = size <= SMALL
	if not small and not inst.CastShadow then
		return -- nothing to save
	end
	table.insert(plants, {
		part = inst,
		at = inst.Position,
		seenFrom = if small then math.clamp(size * SEEN_FROM, NEAREST, FURTHEST) else nil,
		shadow = inst.CastShadow,
		hidden = false,
		dark = inst.CastShadow,
	})
	indexOf[inst] = #plants
end

local function removePlant(inst: Instance)
	local i = indexOf[inst :: BasePart]
	if not i then
		return
	end
	local p, last = plants[i], plants[#plants]
	-- Roblox may bring the same part back later: leave it as it was.
	if p.hidden then
		p.part.LocalTransparencyModifier = 0
	end
	p.part.CastShadow = p.shadow
	plants[i] = last
	indexOf[last.part] = i
	plants[#plants] = nil
	indexOf[inst :: BasePart] = nil
end

local function watchFolder(path: { string })
	local at = workspace:WaitForChild("World", math.huge) :: Instance
	for _, name in path do
		at = at:WaitForChild(name, math.huge) :: Instance
	end
	at.DescendantAdded:Connect(addPlant)
	at.DescendantRemoving:Connect(removePlant)
	for _, d in at:GetDescendants() do
		addPlant(d)
	end
end

local function look(eye: Vector3)
	local now = LEVELS[level]
	if not now then
		return
	end
	for _ = 1, math.min(PER_FRAME, #plants) do
		cursor = cursor % #plants + 1
		local p = plants[cursor]
		local distance = (p.at - eye).Magnitude
		local seenFrom = p.seenFrom
		if seenFrom then
			local reach = seenFrom * now.plants * (if p.hidden then 1 else HYSTERESIS)
			local hide = distance > reach
			if hide ~= p.hidden then
				p.hidden = hide
				p.part.LocalTransparencyModifier = if hide then 1 else 0
			end
		end
		if p.shadow then
			local dark = distance < now.shadows * (if p.dark then HYSTERESIS else 1)
			if dark ~= p.dark then
				p.dark = dark
				p.part.CastShadow = dark
			end
		end
	end
end

-- Back to how they came, for a computer that doesn't need this any more.
local function showPlants()
	for _, p in plants do
		if p.hidden then
			p.hidden = false
			p.part.LocalTransparencyModifier = 0
		end
		p.dark = p.shadow
		p.part.CastShadow = p.shadow
	end
end

local unshaded: { [BasePart]: boolean } = setmetatable({}, { __mode = "k" }) :: any -- animal parts that had a shadow
local animalAdded: RBXScriptConnection? = nil
local function animalShadow(model: Instance)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d.CastShadow then
			unshaded[d] = true
			d.CastShadow = false
		end
	end
end

local FULL: Level = { plants = 1, shadows = math.huge, grass = true, bloom = true, animalShadows = true }

local function setLevel(to: number)
	level = to
	local now = LEVELS[to] or FULL
	if to == 0 then
		showPlants()
	end
	-- Plays without these: an older client may not let a script set one of them.
	pcall(function()
		(Lighting :: any).PrioritizeLightingQuality = to == 0
	end)
	pcall(function()
		(workspace.Terrain :: any).Decoration = now.grass
	end)
	for _, effect in Lighting:GetChildren() do
		if effect:IsA("SunRaysEffect") and effect.Name == "SunRays" then
			effect.Enabled = to == 0
		elseif effect:IsA("BloomEffect") and effect.Name == "Bloom" then
			effect.Enabled = now.bloom
		end
	end
	if now.animalShadows then
		if animalAdded then
			animalAdded:Disconnect()
			animalAdded = nil
		end
		for part in unshaded do
			part.CastShadow = true
		end
		table.clear(unshaded)
	elseif not animalAdded then
		animalAdded = CollectionService:GetInstanceAddedSignal(Animals.TAG):Connect(animalShadow)
		for _, model in CollectionService:GetTagged(Animals.TAG) do
			animalShadow(model)
		end
	end
	PhoneMode.Changed:Fire(to)
end

local busy: () -> boolean = function()
	return false
end
local watching = false
-- Once, and only on a machine that needs it.
local function watch()
	if watching then
		return
	end
	watching = true
	for _, path in PLANT_FOLDERS do
		task.spawn(watchFolder, path)
	end

	local quiet, time, frames, slow = SETTLE, 0, 0, 0
	RunService.Heartbeat:Connect(function(dt: number)
		-- A chase hides what is in front of its camera and puts it back afterwards.
		-- Leave the plants alone meanwhile.
		local camera = workspace.CurrentCamera
		if camera and not busy() then
			look(camera.CFrame.Position)
		end
		if low or own == 0 then
			quiet, time, frames, slow = SETTLE, 0, 0, 0 -- how fast it is now says nothing about its own level
			return
		end
		if quiet > 0 then
			quiet -= dt
			return
		end
		time += dt
		frames += 1
		if time < LOOK then
			return
		end
		local limit = TOO_SLOW[own]
		slow = if limit and frames / time < limit then slow + 1 else 0
		time, frames = 0, 0
		if slow >= 2 then
			slow, quiet = 0, SETTLE
			own += 1
			setLevel(own)
		end
	end)
end

function PhoneMode.setLow(on: boolean)
	low = on
	local to = if low then #LEVELS else own
	if to ~= level then
		setLevel(to)
	end
	if to > 0 then
		watch()
	end
end

function PhoneMode.start(isBusy: () -> boolean)
	if started then
		return
	end
	started = true
	busy = isBusy
	if UserInputService.TouchEnabled and not UserInputService.MouseEnabled then
		own = 1
		PhoneMode.setLow(low)
	end
end

return PhoneMode
