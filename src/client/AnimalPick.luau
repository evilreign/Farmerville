--!strict
-- Which animal a click or tap was meant for.
--   AnimalPick.at(point, radius, animals, range, onlyOnIt?) -> Model?
--       point: viewport point. radius: pixels round an animal's middle that
--       always count, however small or far away it is.
--       onlyOnIt: only a click on the animal itself, not one near it. For a click
--       that is on something else too, so that one isn't taken from it.
--
-- A raycast only knows the shape an animal's mesh was imported in, not the pose
-- it is in: a lowered head or a lifted leg is missed. So the bones count too, as
-- they are drawn right now, each as thick as the animal is wide.
--
-- An animal right under the point wins. Otherwise it is the closest one whose
-- target the point is in. Only what really hides an animal is in its way:
-- fences, troughs and invisible parts are looked past.
local Players = game:GetService("Players")

local Placement = require(script.Parent.Build.Placement)

local AnimalPick = {}

type Near = { animal: Model, score: number, frame: CFrame, size: Vector3, touched: Vector3? }

local EDGE = 8 -- pixels round an animal that is already bigger than `radius`
-- A tiny animal standing in front of a big one: this near its middle (as a
-- share of its target) the tap was for the tiny one.
local BULLSEYE = 0.35
-- Bones count as thick as the body, which is far too much for a head over a trough.
-- With onlyOnIt they are this share of it; the raycast finds the rest of the body.
local THIN = 0.5
local SEE_THROUGH = 0.9 -- transparency from which a part hides nothing
local MAX_LAYERS = 16

-- 0 in the middle of the target, 1 at its rim. The target is the oval round
-- what the animal covers on screen, never narrower than `radius` each way.
function AnimalPick.score(point: Vector2, low: Vector2, high: Vector2, radius: number): number
	local middle, half = (low + high) / 2, (high - low) / 2
	local x = (point.X - middle.X) / math.max(half.X + EDGE, radius)
	local y = (point.Y - middle.Y) / math.max(half.Y + EDGE, radius)
	return math.sqrt(x * x + y * y)
end

-- The corners of what the animal covers on screen, or nil if part of it is
-- behind the camera (then only a direct hit counts).
local function onScreen(camera: Camera, frame: CFrame, size: Vector3): (Vector2?, Vector2?)
	local lowX, lowY, highX, highY = math.huge, math.huge, -math.huge, -math.huge
	for x = -1, 1, 2 do
		for y = -1, 1, 2 do
			for z = -1, 1, 2 do
				local at = camera:WorldToViewportPoint(frame * (size / 2 * Vector3.new(x, y, z)))
				if at.Z <= 0 then
					return nil, nil
				end
				lowX, lowY = math.min(lowX, at.X), math.min(lowY, at.Y)
				highX, highY = math.max(highX, at.X), math.max(highY, at.Y)
			end
		end
	end
	return Vector2.new(lowX, lowY), Vector2.new(highX, highY)
end

-- How far the click is from the animal's bones as drawn: 0 on one, 1 where the
-- body ends (with `edge` more pixels), and the point of the body it is closest to.
-- Nil if no bone is in front of the camera.
local function onBody(camera: Camera, point: Vector2, animal: Model, size: Vector3, edge: number): (number?, Vector3?)
	local thickness = math.min(size.X, size.Y, size.Z) / 2
	local focal = camera.ViewportSize.Y / 2 / math.tan(math.rad(camera.FieldOfView / 2)) -- pixels per stud, one stud away
	local best: number?, touched: Vector3? = nil, nil
	for _, bone in animal:GetDescendants() do
		if not bone:IsA("Bone") or bone.Name == "Root" then -- that one lies on the ground
			continue
		end
		local parent = bone.Parent
		local to = bone.TransformedWorldCFrame.Position
		local from = if parent and parent:IsA("Bone") and parent.Name ~= "Root" then parent.TransformedWorldCFrame.Position else to
		local a, b = camera:WorldToViewportPoint(from), camera:WorldToViewportPoint(to)
		if a.Z <= 0 or b.Z <= 0 then
			continue
		end
		local start, along = Vector2.new(a.X, a.Y), Vector2.new(b.X - a.X, b.Y - a.Y)
		local length = along:Dot(along)
		local t = if length > 0 then math.clamp((point - start):Dot(along) / length, 0, 1) else 0
		local depth = a.Z + (b.Z - a.Z) * t
		local score = (point - (start + along * t)).Magnitude / (thickness * focal / depth + edge)
		if not best or score < best then
			best, touched = score, from:Lerp(to, t)
		end
	end
	return best, touched
end

local function lookPast(): { Instance }
	local list = Placement.natureFolders()
	for _, name in { "FarmAnimals", "WildAnimals", "FV_BuildClient" } do
		local folder = workspace:FindFirstChild(name)
		if folder then
			table.insert(list, folder)
		end
	end
	for _, player in Players:GetPlayers() do
		if player.Character then
			table.insert(list, player.Character)
		end
	end
	return list
end

local function hidden(from: Vector3, to: Vector3, past: { Instance }): boolean
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = true
	for _ = 1, MAX_LAYERS do
		params.FilterDescendantsInstances = past
		local hit = workspace:Raycast(from, to - from, params)
		if not hit then
			return false
		end
		local part = hit.Instance
		if part:IsA("Terrain") then
			return true
		end
		local item = Placement.placedModelFrom(part)
		if item and not Placement.barnModelFrom(part) then
			table.insert(past, item)
		elseif part:IsA("BasePart") and math.max(part.Transparency, part.LocalTransparencyModifier) >= SEE_THROUGH then
			table.insert(past, part)
		else
			return true
		end
	end
	return false
end

function AnimalPick.at(point: Vector2, radius: number, animals: { Model }, range: number, onlyOnIt: boolean?): Model?
	local camera = workspace.CurrentCamera
	if not camera or #animals == 0 then
		return nil
	end
	local eye = camera.CFrame.Position
	local past = lookPast()

	local ray = camera:ViewportPointToRay(point.X, point.Y)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = animals :: any
	local hit = workspace:Raycast(ray.Origin, ray.Direction.Unit * range, params)
	local direct: Model? = nil
	if hit and not hidden(eye, hit.Position, past) then
		for _, animal in animals do
			if hit.Instance:IsDescendantOf(animal) then
				direct = animal
				break
			end
		end
	end
	if onlyOnIt and direct then
		-- The ray may have met a raised head that is really down in a trough.
		local _, size = direct:GetBoundingBox()
		local body = onBody(camera, point, direct, size, 0)
		if body and body > 1 then
			direct = nil
		end
	end

	local near: { Near } = {}
	for _, animal in animals do
		local frame, size = animal:GetBoundingBox()
		local distance = (frame.Position - eye).Magnitude
		if animal == direct or distance - size.Magnitude / 2 > range then
			continue
		end
		if direct and hit and distance > hit.Distance then
			continue
		end
		local score, touched = math.huge, nil :: Vector3?
		-- Not worth looking at its bones when the click is nowhere near it.
		if ray.Direction.Unit:Cross(frame.Position - eye).Magnitude <= size.Magnitude then
			local body, at = onBody(camera, point, animal, size, if onlyOnIt then 0 else EDGE)
			if body and at and (at - eye).Magnitude <= range then
				score, touched = body, at
			end
		end
		if not onlyOnIt then
			local low, high = onScreen(camera, frame, size)
			if low and high then
				score = math.min(score, AnimalPick.score(point, low, high, radius))
			end
		end
		if score <= (if direct then BULLSEYE elseif onlyOnIt then THIN else 1) then
			table.insert(near, { animal = animal, score = score, frame = frame, size = size, touched = touched })
		end
	end
	table.sort(near, function(a: Near, b: Near)
		return a.score < b.score
	end)
	for _, entry in near do
		if entry.touched and not hidden(eye, entry.touched, past) then
			return entry.animal
		end
		-- In view if its middle, top or either side is.
		local half = entry.size / 2 * 0.8
		for _, offset in { Vector3.zero, Vector3.yAxis * half.Y, camera.CFrame.RightVector * half.X, -camera.CFrame.RightVector * half.X } do
			if not hidden(eye, entry.frame.Position + offset, past) then
				return entry.animal
			end
		end
	end
	return direct
end

return AnimalPick
