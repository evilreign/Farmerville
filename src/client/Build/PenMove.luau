-- The preview of "Move all": a whole closed pen in the player's hand (Shared/PenGroup says what
-- goes along and where it fits, and the server's MovePen checks the same).
--   PenMove.of(fence, plotModel, plotCF, groundY) -> pen?, why?   why: a key of PenGroup.WHY
--   PenMove.joined(fence, plotModel, plotCF) -> { Model }   that fence and all it hangs together with
--   pen.models          the placed models that go along
--   pen.home            the point it is held at, on the ground
--   pen:ghost()         a model of all of it, its base at the middle; stands at CFrame.new(home)
--                       turned like the plot
--   pen:refusal(cf, landSize) -> Placement.Refusal?   for the ghost at cf
--   pen:fenceAt(cf)     where the fence it was picked by stands then
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Placement = require(script.Parent.Placement)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local FarmPens = require(Shared.FarmPens)
local PenGroup = require(Shared.PenGroup)

local PenMove = {}
PenMove.__index = PenMove

local GRID = 4 -- turned round a point of build mode's grid, the fences stay on it
local TALL = 6 -- studs: where the sign over it hangs

-- What is placed on the plot, by uid, and its fences for FarmPens.
local function read(plotModel: Instance, plotCF: CFrame): (any, { [string]: Model }, { any })
	local items = plotModel:FindFirstChild("Items")
	local records, models, segments = {}, {}, {}
	for _, model in if items then items:GetChildren() else {} do
		local id, own = model:GetAttribute("ItemId"), model:GetAttribute("Uid")
		local item = type(id) == "string" and Catalog.get(id)
		if not item or type(own) ~= "string" or not model:IsA("Model") then
			continue
		end
		local at = plotCF:ToObjectSpace(model:GetPivot())
		local rec = { uid = own, id = id, x = at.X, y = at.Y, z = at.Z, yaw = math.rad(Placement.yawOf(model:GetPivot(), plotCF)), len = model:GetAttribute("FenceLength") }
		records[own], models[own] = rec, model
		if rec.len then
			local half = Vector2.new(math.cos(rec.yaw), -math.sin(rec.yaw)) * (rec.len / 2)
			local middle = Vector2.new(rec.x, rec.z)
			table.insert(segments, { id = own, a = middle - half, b = middle + half })
		end
	end
	return records, models, segments
end

function PenMove.joined(fence: Model, plotModel: Instance, plotCF: CFrame): { Model }
	local _, models, segments = read(plotModel, plotCF)
	local out = {}
	for uid in FarmPens.joined(segments, fence:GetAttribute("Uid")) do
		table.insert(out, models[uid])
	end
	return out
end

function PenMove.of(fence: Model, plotModel: Instance, plotCF: CFrame, groundY: number): (any, string?)
	local uid = fence:GetAttribute("Uid")
	local records, models, segments = read(plotModel, plotCF)
	if not records[uid] then
		return nil, "open"
	end
	local barn, tier = Placement.barnOn(plotModel:FindFirstChild("Barn"), plotCF)
	local group, why = PenGroup.of(FarmPens.build(segments, barn, tier), uid)
	if not group then
		return nil, why
	end
	local self = setmetatable({
		group = group,
		records = records,
		members = PenGroup.members(group, records),
		models = {},
		fence = fence,
		plotCF = plotCF,
		barn = barn,
		tier = tier,
	}, PenMove)
	for own in self.members do
		table.insert(self.models, models[own])
	end
	local x, z = math.round(group.centre.X / GRID) * GRID, math.round(group.centre.Y / GRID) * GRID
	local home = plotCF:PointToWorldSpace(Vector3.new(x, 0, z))
	self.home = Vector3.new(home.X, groundY, home.Z)
	return self, nil
end

function PenMove:ghost(): Model
	local ghost = Instance.new("Model")
	ghost.Name = "PenPreview"
	local size = Vector3.new(self.group.radius * 2, TALL, self.group.radius * 2)
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = size
	root.Transparency = 1
	root.Anchored = true
	root.CanCollide = false
	root.PivotOffset = CFrame.new(0, -TALL / 2, 0)
	root.CFrame = Placement.makeCFrame(self.home, 0, self.plotCF) * CFrame.new(0, TALL / 2, 0)
	root.Parent = ghost
	ghost.PrimaryPart = root
	for _, model in self.models do
		local copy = model:Clone()
		-- Only a picture: nothing may take it for the real gate or trough.
		for _, d in copy:GetDescendants() do
			for _, tag in CollectionService:GetTags(d) do
				CollectionService:RemoveTag(d, tag)
			end
		end
		copy.Parent = ghost
	end
	return ghost
end

function PenMove:refusal(cf: CFrame, landSize: number): Placement.Refusal?
	local from, to = self.plotCF:PointToObjectSpace(self.home), self.plotCF:PointToObjectSpace(cf.Position)
	local motion = PenGroup.motion({ x = from.X, z = from.Z, yaw = 0 }, { x = to.X, z = to.Z, yaw = math.rad(Placement.yawOf(cf, self.plotCF)) })
	local problem = PenGroup.problem(self.group, self.records, self.members, motion, self.barn, self.tier, landSize / 2)
	return if problem then { sign = (string.gsub(problem, "%.$", "")), notice = problem } else nil
end

function PenMove:fenceAt(cf: CFrame): CFrame
	return cf * Placement.makeCFrame(self.home, 0, self.plotCF):ToObjectSpace(self.fence:GetPivot())
end

return PenMove
