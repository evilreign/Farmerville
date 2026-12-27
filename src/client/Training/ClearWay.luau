--!strict
-- What of the farm world stands in the way of the racer's own course: the trees, bushes,
-- lamps and stones on it. They go on the racer's screen only, for as long as the race takes.
-- (No house, gate or farm is in the way: Shared/Training/LongCourse goes round them.)
--
--   local way = ClearWay.start()   they are gone when it returns
--   way.follow()                   every frame: also what Roblox streams in meanwhile
--   way.stop()                     everything is back as it was
--   ClearWay.hide(instance, was)   hides one thing; `was` collects what restore() needs
--   ClearWay.restore(was)

local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Layout = require(Shared.Config.TrainingLayout)
local Bridges = require(Shared.Training.Bridges)
local LongCourse = require(Shared.Training.LongCourse)

local ClearWay = {}

local HALF = Layout.RAIL_OFFSET + 1.5 -- studs on each side of the middle line that are kept clear
local AT_BRIDGE = 14.5 -- and beside a bridge, which has stone piers
local PLACES = { "Nature", "Village" } -- the folders of Workspace.World with things out in the open
local PER_FRAME = 12

export type Was = { [Instance]: number | boolean }
export type Way = { follow: () -> (), stop: () -> () }

local SWITCHED = { "Light", "ParticleEmitter", "SurfaceGui", "BillboardGui", "Fire", "Smoke", "Sparkles", "Beam", "Trail" }

-- Transparency and not LocalTransparencyModifier: PhoneMode uses that on the plants, and the
-- game on the player's own character.
local function hideOne(d: any, was: Was)
	if was[d] ~= nil then
		return
	end
	if d:IsA("BasePart") or d:IsA("Decal") then
		was[d] = d.Transparency
		d.Transparency = 1
		return
	end
	for _, class in SWITCHED do
		if d:IsA(class) then
			was[d] = d.Enabled
			d.Enabled = false
			return
		end
	end
end

function ClearWay.hide(instance: Instance, was: Was)
	hideOne(instance, was)
	for _, d in instance:GetDescendants() do
		hideOne(d, was)
	end
end

function ClearWay.restore(was: Was)
	for d, value in was :: { [any]: any } do
		if type(value) == "number" then
			d.Transparency = value
		else
			d.Enabled = value
		end
	end
	table.clear(was)
end

-- Is it on the track? Its box counts, crown of a tree and all.
function ClearWay.inTheWay(item: Instance): boolean
	if not item:IsA("PVInstance") then
		return false
	end
	local at = item:GetPivot().Position
	local s, offset = LongCourse.nearest(at.X, at.Z)
	if math.abs(offset) > 60 then
		return false
	end
	local box: CFrame, size: Vector3
	if item:IsA("Model") then
		box, size = item:GetBoundingBox()
	else
		box, size = (item :: BasePart).CFrame, (item :: BasePart).Size
	end
	s, offset = LongCourse.nearest(box.Position.X, box.Position.Z)
	local across = LongCourse.at(s).RightVector
	local reach = (math.abs(across:Dot(box.RightVector)) * size.X + math.abs(across:Dot(box.UpVector)) * size.Y + math.abs(across:Dot(box.LookVector)) * size.Z) / 2
	return math.abs(offset) - reach < (if Bridges.between(s, s) then AT_BRIDGE else HALF)
end

function ClearWay.start(): Way
	local was: Was = {}
	-- Every folder of things, looked at a bit each frame.
	local folders: { Instance } = {}
	local world = Workspace:FindFirstChild("World")
	for _, name in PLACES do
		local place = world and world:FindFirstChild(name)
		if place then
			for _, folder in place:GetChildren() do
				if folder:IsA("Folder") then
					table.insert(folders, folder)
				end
			end
		end
	end

	local function look(item: Instance)
		if ClearWay.inTheWay(item) then
			ClearWay.hide(item, was)
		end
	end
	for _, folder in folders do
		for _, item in folder:GetChildren() do
			look(item)
		end
	end

	local which, items, at = 0, {} :: { Instance }, 0
	return {
		follow = function()
			if at >= #items then
				if #folders == 0 then
					return
				end
				which = which % #folders + 1
				items, at = folders[which]:GetChildren(), 0
			end
			for _ = 1, math.min(PER_FRAME, #items - at) do
				at += 1
				if items[at].Parent then
					look(items[at])
				end
			end
		end,
		stop = function()
			ClearWay.restore(was)
		end,
	}
end

return ClearWay
