-- The preview of "Move all": a whole closed pen or a whole path in the player's hand
-- (Shared/PenGroup and Shared/PathGroup say what goes along and where it fits, and the server's
-- MovePen and MovePath check the same).
--   PenMove.of(fence, plotModel, plotCF, groundY) -> pen?, why?   why: a key of PenGroup.WHY
--   PenMove.ofPath(tile, plotModel, plotCF, groundY) -> pen?   a path; nil for a tile by itself
--   PenMove.joined(fence, plotModel, plotCF) -> { Model }   that fence and all it hangs together with
--   pen.request         what to ask the server for: "MovePen" or "MovePath"
--   pen.models          the placed models that go along
--   pen.home            the point it is held at, on the ground
--   pen:ghost()         a model of all of it, its base at the middle; stands at CFrame.new(home)
--                       turned like the plot
--   pen:refusal(cf, landSize) -> Placement.Refusal?   for the ghost at cf
--   pen:heldAt(cf)      where the fence or tile it was picked by stands then
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Placement = require(script.Parent.Placement)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local FarmPens = require(Shared.FarmPens)
local PathGroup = require(Shared.PathGroup)
local PathLayers = require(Shared.PathLayers)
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
		if PathLayers.isPath(id) and rec.y < PathLayers.HIDDEN / 2 then
			rec.y -= PathLayers.HIDDEN -- all under another path: only its model is that low
		end
		records[own], models[own] = rec, model
		if rec.len then
			local half = Vector2.new(math.cos(rec.yaw), -math.sin(rec.yaw)) * (rec.len / 2)
			local middle = Vector2.new(rec.x, rec.z)
			table.insert(segments, { id = own, a = middle - half, b = middle + half })
		end
	end
	return records, models, segments
end

-- The point it is held at: on the grid, near the middle.
local function homeAt(plotCF: CFrame, middle: Vector2, groundY: number): Vector3
	local at = plotCF:PointToWorldSpace(Vector3.new(math.round(middle.X / GRID) * GRID, 0, math.round(middle.Y / GRID) * GRID))
	return Vector3.new(at.X, groundY, at.Z)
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
		request = "MovePen",
		radius = group.radius,
		lift = 0,
		held = fence,
		plotCF = plotCF,
		barn = barn,
		tier = tier,
	}, PenMove)
	for own in self.members do
		table.insert(self.models, models[own])
	end
	self.home = homeAt(plotCF, group.centre, groundY)
	return self, nil
end

function PenMove.ofPath(tile: Model, plotModel: Instance, plotCF: CFrame, groundY: number): any
	local records, models = read(plotModel, plotCF)
	local members = PathGroup.members(records, tile:GetAttribute("Uid"))
	local barn, tier = Placement.barnOn(plotModel:FindFirstChild("Barn"), plotCF)
	local self = setmetatable({
		members = members,
		models = {},
		request = "MovePath",
		lift = PathLayers.GAP, -- or it would flicker with the paths it is held over
		held = tile,
		plotCF = plotCF,
		barn = barn,
		tier = tier,
	}, PenMove)
	local low, high = Vector2.one * math.huge, Vector2.one * -math.huge
	for own, rec in members do
		table.insert(self.models, models[own])
		low = Vector2.new(math.min(low.X, rec.x), math.min(low.Y, rec.z))
		high = Vector2.new(math.max(high.X, rec.x), math.max(high.Y, rec.z))
	end
	if #self.models < 2 then
		return nil
	end
	self.radius = (high - low).Magnitude / 2
	self.home = homeAt(plotCF, (low + high) / 2, groundY)
	return self
end

function PenMove:ghost(): Model
	local ghost = Instance.new("Model")
	ghost.Name = "PenPreview"
	local size = Vector3.new(self.radius * 2, TALL, self.radius * 2)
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
		if self.lift > 0 then
			copy:PivotTo(model:GetPivot() + Vector3.new(0, self.lift, 0))
		end
		copy.Parent = ghost
	end
	return ghost
end

function PenMove:refusal(cf: CFrame, landSize: number): Placement.Refusal?
	local from, to = self.plotCF:PointToObjectSpace(self.home), self.plotCF:PointToObjectSpace(cf.Position)
	local motion = PenGroup.motion({ x = from.X, z = from.Z, yaw = 0 }, { x = to.X, z = to.Z, yaw = math.rad(Placement.yawOf(cf, self.plotCF)) })
	local problem = if self.group
		then PenGroup.problem(self.group, self.records, self.members, motion, self.barn, self.tier, landSize / 2)
		else PathGroup.problem(self.members, motion, self.barn, self.tier, landSize / 2)
	return if problem then { sign = (string.gsub(problem, "%.$", "")), notice = problem } else nil
end

function PenMove:heldAt(cf: CFrame): CFrame
	return cf * Placement.makeCFrame(self.home, 0, self.plotCF):ToObjectSpace(self.held:GetPivot())
end

return PenMove
