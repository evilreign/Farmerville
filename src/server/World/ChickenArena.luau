--!strict
-- ChickenArena.luau
-- The western arena round the rooster track: a gate with a hanging CHICKEN RUN sign, two
-- towers, covered stands with a judges' box, and a fence. Where each piece goes is
-- Shared/Config/TrainingLayout.arena().
--
--   ChickenArena.ensure(world?): number   puts it up in World.Training if it isn't there yet,
--                                         returns how many pieces it placed. Also takes the
--                                         plants off the path to the gate
--
-- The models are assets/Props/FarmPack_ChickenArena.glb (assets/blender/chicken_arena.py).
-- Until they are imported there is no arena. It works on the world as it stands: no new
-- bake is needed. To rebuild it, delete World.Training.ChickenArena.
--
-- You bump into invisible boxes and not into the models, like at the bulls' ring
-- (BullRing.luau): the benches are easy to walk on, and the camera doesn't jump.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Ground = require(Shared.Util.Ground)
local Layout = require(Shared.Config.TrainingLayout)

local ChickenArena = {}

ChickenArena.NAME = "ChickenArena"
local PREFIX = "Prop_Arena"

type Box = { size: Vector3, at: Vector3 }

local function box(x: number, y: number, z: number, atX: number, atY: number, atZ: number): Box
	return { size = Vector3.new(x, y, z), at = Vector3.new(atX, atY, atZ) }
end

-- The three benches, each a step up to the next, and the wall behind them.
local function benches(width: number): { Box }
	return {
		box(width, 1.42, 6.44, 0, 0.71, 4.18),
		box(width, 2.72, 4.34, 0, 1.36, 5.23),
		box(width, 4.02, 2.24, 0, 2.01, 6.28),
		box(width, 6.62, 0.4, 0, 3.31, 7.3),
	}
end
-- In each piece's own frame, on the ground, -Z towards the track.
local POST = box(0.8, 10.9, 0.8, 0, 5.45, 0)
local SOLID: { [string]: { Box } } = {
	Fence = { box(9.3, 4, 0.5, 0, 2, 0) },
	Stand = benches(10),
	Bend = benches(13.2),
	Frame = { POST },
	End = { POST, box(0.4, 5, 7, 0, 2.5, 3.75) },
	Tower = { box(6, 10, 6, 0, 5, 0) },
	Gate = {
		box(2.8, 1.6, 2.8, 11.35, 0.8, 0),
		box(1.7, 14, 1.7, 11.35, 7, 0),
		box(2.8, 1.6, 2.8, -11.35, 0.8, 0),
		box(1.7, 14, 1.7, -11.35, 7, 0),
	},
	Box = {}, -- up on the roof, out of reach
}
ChickenArena.SOLID = SOLID

local function ready(): boolean
	for piece in SOLID do
		if not Assets.get("Props", PREFIX .. piece) then
			return false
		end
	end
	return true
end

-- Trees and props that stand where a piece goes. Each model is about as wide as its spots.
local function clear(world: Instance, spots: { Vector3 })
	for _, name in { "Nature", "Village" } do
		local container = world:FindFirstChild(name)
		for _, d in if container then container:GetDescendants() else {} do
			local parent = d.Parent
			if (d:IsA("Model") or d:IsA("BasePart")) and parent and parent:IsA("Folder") then
				local p = (d :: any):GetPivot().Position
				for _, spot in spots do
					if Vector3.new(p.X - spot.X, 0, p.Z - spot.Z).Magnitude < 5.5 then
						d:Destroy()
						break
					end
				end
			end
		end
	end
end

-- Plants on the path to the gate, and trees beside it that hide the sign from the market.
local TREE_ROOM = 14
local function clearWay(world: Instance)
	local nature = world:FindFirstChild("Nature")
	local gone = 0
	for _, folder in if nature then nature:GetChildren() else {} do
		local room = if folder.Name == "Trees" then TREE_ROOM else Layout.ARENA_PATH_HALF + 2
		for _, d in folder:GetChildren() do
			if d:IsA("Model") or d:IsA("BasePart") then
				local p = (d :: any):GetPivot().Position
				if Layout.arenaPathOffset(p.X, p.Z) < room then
					d:Destroy()
					gone += 1
				end
			end
		end
	end
	if gone > 0 then
		print(string.format("[Farmerville] Took %d plants out of the way to the chicken run", gone))
	end
end

function ChickenArena.ensure(world: Instance?): number
	local root = world or Workspace:FindFirstChild("World")
	local training = root and root:FindFirstChild("Training")
	if not (root and training) or not ready() then
		return 0
	end
	if not root:GetAttribute("MapBase") then -- baked with room for it; what stands there now was put there by hand
		clearWay(root)
	end
	if training:FindFirstChild(ChickenArena.NAME) then
		return 0
	end
	local pieces = Layout.arena()
	local spots = {}
	for _, piece in pieces do
		local shift = Layout.ARENA_SHIFT[piece.model]
		table.insert(spots, piece.cframe * Vector3.new(shift.X, 0, shift.Y))
	end
	clear(root, spots)

	-- All on one level, so that roofs and rails meet. The ground there is flat.
	local middle = Layout.TRACK_CFRAME
	local y = Ground.footprintY(middle, Vector3.zero, 0)
	local up = Vector3.new(0, if y and math.abs(y - middle.Position.Y) < 6 then y - middle.Position.Y else 0, 0)

	local folder = Build.folder(ChickenArena.NAME, training)
	for i, piece in pieces do
		local cf = piece.cframe + up
		-- Models from a pack have their front at +Z.
		local at = CFrame.new(spots[i] + up) * cf.Rotation
		if piece.model == "Box" then
			at += Vector3.new(0, Layout.ARENA_BOX_UP, 0) -- it stands on the frames
		end
		local model = Assets.spawn(Assets.get("Props", PREFIX .. piece.model) :: Instance, at * CFrame.Angles(0, math.pi, 0), nil, nil)
		for _, d in model:GetDescendants() do
			if d:IsA("BasePart") then
				d:SetAttribute("FV_Styled", true) -- painted already
				d.CanCollide = false
				d.CanQuery = false
				d.CanTouch = false
			end
		end
		for _, b in SOLID[piece.model] do
			Build.part({ Name = "Solid", Size = b.size, CFrame = cf * CFrame.new(b.at), Transparency = 1, CanQuery = false, noShadow = true, Parent = model })
		end
		model:SetAttribute("FV_NoSnap", true)
		model:SetAttribute("FV_Object", true)
		model.Parent = folder
	end
	print(string.format("[Farmerville] Put up the arena round the chicken run (%d pieces)", #pieces))
	return #pieces
end

return ChickenArena
