-- BullRing.luau
-- The rodeo ring round the mechanical bulls: a fence with one way in under the
-- arch, two bucking chutes with a deck and an announcer's booth at the back, and
-- two small stands. Where each piece goes is Shared/Config/TrainingLayout.ring().
--
--   BullRing.build(folder)     called by World/Training; everything goes in the Folder BullRing
--   BullRing.missing(folder)   true if it isn't there, or stands there in plain shapes
--                              although the models have been imported since
--
-- The models are assets/World1/W1Pack_BullRing.glb (assets/blender/bull_ring.py).
-- Until it is imported, plain shapes of the same size stand in.
--
-- You bump into invisible boxes and not into the models: that is cheaper, stairs
-- and benches are easy to walk on, and the player's camera doesn't jump forward
-- when a rail comes between it and them (it only does that for parts you can see).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Ground = require(Shared.Util.Ground)
local Layout = require(Shared.Config.TrainingLayout)
local RaceSigns = require(Shared.Training.RaceSigns)

local BullRing = {}

BullRing.NAME = "BullRing"
local PREFIX = "W1_BullRing_"

type Box = { size: Vector3, at: Vector3 }

local function box(x: number, y: number, z: number, atX: number, atY: number, atZ: number): Box
	return { size = Vector3.new(x, y, z), at = Vector3.new(atX, atY, atZ) }
end

-- What you bump into, in each piece's own frame: the middle of its footprint on
-- the ground, -Z towards the bulls. A jump lifts your feet 4.6 studs, so nobody
-- gets shut in.
local FENCE = { box(8.4, 4, 0.5, 0, 2, 0) }
local DECK = 5.4
local RAILING = 2.6
local SOLID: { [string]: { Box } } = {
	Rail = FENCE,
	Banner = FENCE,
	Wing = { box(6.4, 4, 0.5, 0, 2, 0) },
	Stand = {
		box(13, 1.42, 6.4, 0, 0.71, 0),
		box(13, 2.72, 4.3, 0, 1.36, 1.05),
		box(13, 4.02, 2.2, 0, 2.01, 2.1),
		box(13, 6.3, 0.4, 0, 3.15, 2.9),
	},
	Chutes = {
		box(16.9, DECK, 8, 0, DECK / 2, -0.93), -- up to the deck
		box(2.9, DECK, 2.5, 0.5, DECK / 2, 4.27), -- the landing behind it
		-- Railing: front, sides, back, landing
		box(5, RAILING, 0.4, 5.7, DECK + RAILING / 2, -4.63),
		box(5, RAILING, 0.4, -5.7, DECK + RAILING / 2, -4.63),
		box(0.4, RAILING, 7.6, 8, DECK + RAILING / 2, -0.93),
		box(0.4, RAILING, 7.6, -8, DECK + RAILING / 2, -0.93),
		box(6.2, RAILING, 0.4, 4.9, DECK + RAILING / 2, 2.77),
		box(7.25, RAILING, 0.4, -4.4, DECK + RAILING / 2, 2.77),
		box(0.4, RAILING, 2.5, 1.8, DECK + RAILING / 2, 4.27),
		box(2.9, RAILING, 0.4, 0.5, DECK + RAILING / 2, 5.32),
		-- The booth is open at the back.
		box(6.4, 2.8, 0.6, 0, DECK + 1.4, -4.73),
		box(0.5, 2.8, 4.1, 3, DECK + 1.4, -2.68),
		box(0.5, 2.8, 4.1, -3, DECK + 1.4, -2.68),
	},
}
-- The stairs: a ramp from the ground to the landing.
local STAIRS_FROM, STAIRS_TO, STAIRS_WIDTH = Vector3.new(-8.7, 0, 4.32), Vector3.new(-0.9, DECK, 4.32), 2.2

local HIDDEN = {
	Name = "Solid",
	Transparency = 1,
	CanQuery = false,
	noShadow = true,
}

local function hidden(extra: { [string]: any }): { [string]: any }
	local props = table.clone(HIDDEN) :: { [string]: any }
	for key, value in extra do
		props[key] = value
	end
	return props
end

local function addSolids(piece: string, cf: CFrame, model: Model)
	for _, b in SOLID[piece] do
		Build.part(hidden({ Size = b.size, CFrame = cf * CFrame.new(b.at), Parent = model }))
	end
	if piece == "Chutes" then
		-- The top of the ramp, not its middle, runs along the steps.
		local down = Vector3.new(0, -0.3, 0)
		Build.beam(cf * (STAIRS_FROM + down), cf * (STAIRS_TO + down), hidden({ Width = STAIRS_WIDTH, Thickness = 0.5, Parent = model }))
	end
end

-- Plain shapes, only seen before the pack is imported: the boxes themselves.
local TIMBER, RED = Color3.fromRGB(176, 128, 86), Color3.fromRGB(196, 82, 64)
local function standIn(piece: string, cf: CFrame): Model
	local model = Instance.new("Model")
	model.Name = PREFIX .. piece
	local function show(size: Vector3, at: Vector3, color: Color3)
		Build.part({ Name = "Body", Size = size, CFrame = cf * CFrame.new(at), Color = color, decor = true, Parent = model })
	end
	if piece == "Rail" or piece == "Banner" or piece == "Wing" then
		local length = SOLID[piece][1].size.X
		for _, y in { 0.85, 1.85, 2.85, 3.8 } do
			show(Vector3.new(length, 0.5, 0.25), Vector3.new(0, y, 0), TIMBER)
		end
		if piece ~= "Wing" then
			show(Vector3.new(0.6, 4.5, 0.6), Vector3.new(4, 2.25, 0), TIMBER)
		end
	else
		for i, b in SOLID[piece] do
			show(b.size, b.at, if i % 2 == 0 then TIMBER else RED)
		end
	end
	return model
end

function BullRing.missing(parent: Instance): boolean
	local ring = parent:FindFirstChild(BullRing.NAME)
	if not ring then
		return true
	end
	return ring:GetAttribute("StandIn") == true and Assets.get("World1", PREFIX .. "Chutes") ~= nil
end

function BullRing.build(parent: Instance): Folder
	local old = parent:FindFirstChild(BullRing.NAME)
	if old then
		old:Destroy()
	end
	local folder = Build.folder(BullRing.NAME, parent)
	for _, piece in Layout.ring() do
		local cf = piece.cframe
		local y = Ground.footprintY(cf, Vector3.zero, 0)
		if y and math.abs(y - cf.Position.Y) < 6 then
			cf += Vector3.new(0, y - cf.Position.Y, 0)
		end
		local template = Assets.get("World1", PREFIX .. piece.model)
		local model: Model
		if template then
			-- Models from a pack have their front at +Z.
			model = Assets.spawn(template, cf * CFrame.Angles(0, math.pi, 0), nil, nil)
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") then
					d.CanCollide = false
				end
			end
		else
			model = standIn(piece.model, cf)
			folder:SetAttribute("StandIn", true)
		end
		addSolids(piece.model, cf, model)
		if piece.model == "Chutes" then
			RaceSigns.write(model, "RODEO", Color3.fromRGB(74, 44, 28))
		end
		model:SetAttribute("FV_NoSnap", true)
		model:SetAttribute("FV_Object", true)
		model.Parent = folder
	end
	return folder
end

return BullRing
