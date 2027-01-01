-- VillageProps.luau
-- Puts the Blender props of FarmPack_Village (assets/blender/village_props.py) in
-- the place of the ones Village.luau and Market.luau build from parts: hay bales,
-- crates, barrels, milk churns, carts, troughs, benches, flower pots, planters,
-- mailboxes, signposts, rail fences, stepping stones, cafe tables, and what grows
-- and stands in the vegetable garden and the orchard.
--
--   VillageProps.swap(world?): number
--
-- It works on the world as it stands, so a baked world needs no new bake and
-- things that were moved by hand stay where they are. It runs at the end of a
-- build, after sortAssets(), and at server start for a world that was saved
-- before. What has been swapped is left alone the next time. Without the pack
-- nothing is touched.

local Workspace = game:GetService("Workspace")

local Shared = game:GetService("ReplicatedStorage").Shared
local Assets = require(Shared.Util.Assets)

local VillageProps = {}

local V3 = Vector3.new
local CF = CFrame.new
local RGB = Color3.fromRGB
local HALF_TURN = CFrame.Angles(0, math.pi, 0)
local DONE = "FV_PropsSwapped"

-- Every model of the pack, without its Prop_.
VillageProps.MODELS = {
	"Barrel", "Bed_Cabbages", "Bed_Carrots", "Bed_Lettuce", "Bed_Pumpkins", "CafeTable", "CafeUmbrella_Blue", "CafeUmbrella_Butter",
	"CafeUmbrella_Green", "CafeUmbrella_Pink", "Crate_Apples", "Crate_Cabbages", "Crate_Carrots", "Crate_Corn", "Crate_Potatoes",
	"Crate_Pumpkins", "FlowerBox", "HayBaleRound", "HayBaleSquare", "Mailbox_Blue", "Mailbox_Green", "Mailbox_Lilac", "Mailbox_Red",
	"Mailbox_Yellow", "MilkChurn", "Mulch", "OrchardLadder", "Pot_Daisy", "Pot_Marigold", "Pot_Rose", "Pot_Tulip", "Rail", "RailPost",
	"SignArrow", "SignPost", "SteppingStone_A", "SteppingStone_B", "WaterTrough", "WateringCan", "Wheelbarrow",
}

-- The colours the part-built props were made in, to tell what they are.
local SOIL = RGB(140, 104, 76)
local PRODUCE = {
	Apples = RGB(214, 72, 60),
	Carrots = RGB(240, 132, 48),
	Cabbages = RGB(160, 206, 110),
	Pumpkins = RGB(236, 132, 52),
	Potatoes = RGB(206, 176, 124),
	Corn = RGB(246, 206, 92),
}
local UMBRELLAS = {
	{ RGB(246, 170, 196), "Pink" },
	{ RGB(250, 214, 110), "Butter" },
	{ RGB(150, 206, 236), "Blue" },
	{ RGB(176, 220, 140), "Green" },
	{ RGB(250, 246, 236), "Butter" },
	{ RGB(206, 176, 236), "Pink" },
}
local MAILBOXES = { "Blue", "Green", "Red", "Yellow", "Lilac" } -- in the order of Village's PAINT_COLORS
local POTS = { "Rose", "Marigold", "Tulip", "Daisy" }
local BEDS = { "Cabbages", "Carrots", "Lettuce", "Pumpkins" } -- from the garden's back (-Z) to its front

local RAIL_LENGTH = 5.5 -- as modelled
local RAIL_RADIUS = 0.17
local POT_RIM = 1.32 -- the part-built pot's rim at size 1
local TABLE_CENTRE = 0.61 -- how far the cafe table's pole is from the middle of its bounding box

-------------------------------------------------------------------------------
-- Helpers
-------------------------------------------------------------------------------

-- A whole number that depends on where something stands, so that the props vary
-- but come out the same every time.
local function pick(p: Vector3, n: number): number
	return math.floor(math.abs(p.X) * 0.37 + math.abs(p.Z) * 0.61) % n + 1
end

local function yawAt(p: Vector3): CFrame
	return CFrame.Angles(0, (p.X * 0.7 + p.Z * 1.3) % (2 * math.pi), 0)
end

local function near(a: number, b: number, by: number?): boolean
	return math.abs(a - b) <= (by or 0.03)
end

local function sized(p: BasePart, x: number, y: number, z: number): boolean
	return near(p.Size.X, x) and near(p.Size.Y, y) and near(p.Size.Z, z)
end

-- A part-built cylinder of this height and diameter (cylinders lie along their X).
local function round(p: BasePart, height: number, diameter: number): boolean
	return p:IsA("Part") and p.Shape == Enum.PartType.Cylinder and near(p.Size.X, height) and near(p.Size.Y, diameter)
end

local function box(p: BasePart): boolean
	return p:IsA("Part") and p.Shape == Enum.PartType.Block
end

local function distance(a: Color3, b: Color3): number
	return (a.R - b.R) ^ 2 + (a.G - b.G) ^ 2 + (a.B - b.B) ^ 2
end

-- A model of the pack standing on cf (the middle of its bottom), front to
-- cf.LookVector like everything else in the village.
local function spawn(name: string, cf: CFrame, scale: number?, solid: boolean): Model
	local template = Assets.get("Props", "Prop_" .. name) :: Instance
	local model = Assets.spawn(template, cf * HALF_TURN, scale, nil)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			if not solid then
				d.CanCollide = false
				d.CastShadow = false -- small or low things; saves phones the shadows
			end
			if d.Name == "Water" then
				d.Material = Enum.Material.Glass
				d.Transparency = 0.25
				d.CanCollide = false
				d.CastShadow = false
			end
			d:SetAttribute("FV_Styled", true) -- painted already
		end
	end
	return model
end

-- The same, as loose parts inside an object that has more to it.
local function add(m: Instance, name: string, cf: CFrame, scale: number?, solid: boolean): { BasePart }
	local model = spawn(name, cf, scale, solid)
	local parts = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(parts, d)
		end
	end
	for _, d in parts do
		d.Name = if #parts == 1 then name else name .. "_" .. d.Name
		d.Parent = m
	end
	model:Destroy()
	return parts
end

-- The parts an object was built from, without its invisible Root.
local function built(m: Instance): { BasePart }
	local out = {}
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") and d.Name ~= "Root" then
			table.insert(out, d)
		end
	end
	return out
end

local function clear(parts: { BasePart })
	for _, p in parts do
		p:Destroy()
	end
end

-- Puts one model in the place of a whole part-built object.
local function replace(old: Model, model: Model)
	model.Name = old.Name
	for key, value in old:GetAttributes() do
		if key ~= "FV_GroundOffset" then -- measured on the old one; snapToGround measures again
			model:SetAttribute(key, value)
		end
	end
	model:SetAttribute(DONE, true)
	model.Parent = old.Parent
	old:Destroy()
end

local function finish(m: Model)
	m:SetAttribute("FV_GroundOffset", nil)
	m:SetAttribute(DONE, true)
end

-------------------------------------------------------------------------------
-- What each object becomes
-------------------------------------------------------------------------------

-- The heap in a part-built crate stands on a tray in the colour of the produce.
local function produceIn(crate: Model): string
	local best, kind = math.huge, "Apples"
	for _, p in built(crate) do
		if box(p) and p.Material ~= Enum.Material.Wood then
			for name, colour in PRODUCE do
				local d = distance(p.Color, colour:Lerp(SOIL, 0.18):Lerp(RGB(255, 248, 236), 0.1))
				if d < best then
					best, kind = d, name
				end
			end
		end
	end
	return kind
end

-- The new pots and planters have flowers of their own.
local function pullFlowers(plants: Instance?, spots: { Vector3 })
	for _, plant in if plants then plants:GetChildren() else {} do
		if plant:IsA("Model") and plant:GetAttribute("AssetCategory") == "Flowers" then
			local at = plant:GetPivot().Position
			for _, spot in spots do
				local off = at - spot
				if V3(off.X, 0, off.Z).Magnitude < 0.6 and math.abs(off.Y) < 0.8 then
					plant:Destroy()
					break
				end
			end
		end
	end
end

local simple: { [string]: (Model, CFrame, Instance?) -> Model? } = {}

function simple.Barrel(_, at)
	return spawn("Barrel", at * yawAt(at.Position), nil, true)
end

function simple.Crate(m, at)
	return spawn("Crate_" .. produceIn(m), at, nil, true)
end

function simple.HayBale(_, at)
	return spawn(if pick(at.Position, 2) == 1 then "HayBaleRound" else "HayBaleSquare", at, nil, true)
end

function simple.MilkChurn(_, at)
	return spawn("MilkChurn", at, nil, true)
end

function simple.Trough(_, at)
	return spawn("WaterTrough", at, nil, true)
end
simple.WaterTrough = simple.Trough

function simple.Mailbox(m, at)
	local plot = m:GetAttribute("PlotId")
	return spawn("Mailbox_" .. MAILBOXES[(if type(plot) == "number" then plot else 0) % #MAILBOXES + 1], at, nil, true)
end

function simple.FlowerPot(m, at, plants)
	local root = m.PrimaryPart
	local scale = if root then root.Size.X / POT_RIM else 1
	pullFlowers(plants, { at * V3(0, 1.12 * scale, 0) })
	return spawn("Pot_" .. POTS[pick(at.Position, #POTS)], at, scale, true)
end

function simple.Planter(_, at, plants)
	pullFlowers(plants, { at * V3(-1.5, 1.18, 0), at * V3(0, 1.18, 0), at * V3(1.5, 1.18, 0) })
	return spawn("FlowerBox", at, nil, true)
end

-- The market's own bench and cart, which came in with its first props.
function simple.Bench(_, at)
	return if Assets.get("Props", "Prop_Bench") then spawn("Bench", at, nil, true) else nil
end

function simple.Cart(_, at) -- its shafts point to -X, the village's cart has them in front
	return if Assets.get("Props", "Prop_Cart") then spawn("Cart", at * CFrame.Angles(0, math.pi / 2, 0), nil, true) else nil
end

-- Swaps the posts and rails in `parts`; returns the parts that are neither.
local function fence(m: Instance, parts: { BasePart }): { BasePart }
	local rest = {}
	for _, p in parts do
		if box(p) and sized(p, 0.55, 3.5, 0.55) then
			local foot = p.CFrame.Position - V3(0, 1.45, 0)
			add(m, "RailPost", CF(foot) * yawAt(foot), nil, true)
			p:Destroy()
		elseif box(p) and sized(p, 0.7, 0.2, 0.7) then
			p:Destroy() -- the post's cap
		elseif p.Size.X > 1 and round(p, p.Size.X, 0.32) and near(p.Size.Y, 0.32, 0.005) then
			local along = p.CFrame.RightVector
			local up = (Vector3.yAxis - along * along.Y).Unit
			local cf = CFrame.fromMatrix(p.CFrame.Position, along, up)
			local rail = add(m, "Rail", cf * CF(0, -RAIL_RADIUS, 0), nil, false)[1]
			-- Stretched along whichever of its own axes the importer laid lengthwise.
			local own = rail.CFrame
			local x, y, z = math.abs(own.RightVector:Dot(along)), math.abs(own.UpVector:Dot(along)), math.abs(own.LookVector:Dot(along))
			local by = p.Size.X / RAIL_LENGTH
			rail.Size *= if x > 0.9 then V3(by, 1, 1) elseif y > z then V3(1, by, 1) else V3(1, 1, by)
			p:Destroy()
		else
			table.insert(rest, p)
		end
	end
	return rest
end

local function railFence(m: Model)
	fence(m, built(m))
end

-- The board stays as the see-through part that carries the lettering.
local function signpost(m: Model, at: CFrame)
	for _, p in built(m) do
		if p:FindFirstChildWhichIsA("SurfaceGui") then
			local board = p.CFrame
			add(m, "SignArrow", board * CF(0.4, -0.45, 0) * HALF_TURN, nil, false)
			p.Name = "Lettering"
			p.Transparency = 1
			p.CastShadow = false
			p.Size = V3(p.Size.X, p.Size.Y, 0.24)
		else
			p:Destroy()
		end
	end
	add(m, "SignPost", at, nil, true)
end

local function vegetables(m: Model, at: CFrame)
	local beds = {}
	local rest = fence(m, built(m))
	for _, p in rest do
		if box(p) and sized(p, 11, 1.3, 2.6) then
			table.insert(beds, p.CFrame)
		elseif box(p) and sized(p, 2, 0.9, 2.8) then -- the wheelbarrow's tray, which leans back
			add(m, "Wheelbarrow", p.CFrame * CFrame.Angles(math.rad(8), 0, 0) * CF(0, -1.3, 0.4), nil, true)
		elseif round(p, 1.2, 1) then -- the watering can, spout to the garden's +X
			add(m, "WateringCan", CF(p.CFrame.Position - V3(0, 0.6, 0)) * at.Rotation * HALF_TURN, nil, false)
		elseif round(p, 0.24, 1.6) then
			local foot = p.CFrame.Position - V3(0, 0.1, 0)
			add(m, "SteppingStone_" .. (if pick(foot, 2) == 1 then "A" else "B"), CF(foot) * yawAt(foot), 0.8, false)
		end
	end
	table.sort(beds, function(a, b)
		return at:PointToObjectSpace(a.Position).Z < at:PointToObjectSpace(b.Position).Z
	end)
	for i, cf in beds do
		add(m, "Bed_" .. BEDS[(i - 1) % #BEDS + 1], cf * CF(0, -0.35, 0), nil, true)
	end
	clear(rest)
end

local function orchard(m: Model, at: CFrame)
	local ladder
	local rest = fence(m, built(m))
	for _, p in rest do
		if round(p, 0.15, 2.2) then
			local foot = p.CFrame.Position - V3(0, 0.05, 0)
			add(m, "Mulch", CF(foot) * yawAt(foot), nil, false)
		elseif box(p) and near(p.Size.X, 0.22) and near(p.Size.Y, 0.22) then
			local foot = p.CFrame * V3(0, 0, -p.Size.Z / 2) -- one of its two rails
			ladder = if ladder then (ladder + foot) / 2 else foot
		end
	end
	if ladder then -- its third leg to the tree
		add(m, "OrchardLadder", CF(ladder) * at.Rotation * CFrame.Angles(0, -math.pi / 2, 0), nil, false)
	end
	clear(rest)
end

local function cafeTable(m: Model, at: CFrame)
	local cloth
	local parts = built(m)
	for _, p in parts do
		if round(p, 0.35, 6.4) then
			cloth = p.Color
		end
	end
	local turned = at * yawAt(at.Position)
	add(m, "CafeTable", turned * CF(0, 0, -TABLE_CENTRE), nil, true)
	if cloth then
		local best, name = math.huge, "Pink"
		for _, u in UMBRELLAS do
			local d = distance(cloth, (u[1] :: Color3):Lerp(RGB(250, 240, 214), 0.42):Lerp(RGB(255, 248, 236), 0.1))
			if d < best then
				best, name = d, u[2] :: string
			end
		end
		for _, p in add(m, "CafeUmbrella_" .. name, turned * CF(0, 6.13, 0), nil, false) do
			p.CanQuery = false -- so that a click or the camera goes through it
			p.CastShadow = true
		end
	end
	clear(parts)
end

-- Their pole would otherwise make one big cone of table and stools. The template
-- has this from Assets.prepareTemplates, but the copies in the world don't always
-- take it over. It can only be set from the Command Bar (sortAssets, bake); when the
-- game runs it quietly does nothing.
local function openTables(decor: Instance?)
	for _, d in if decor then decor:GetDescendants() else {} do
		if d.Name == "CafeTable" and d:IsA("MeshPart") then
			pcall(function()
				(d :: any).CollisionFidelity = Enum.CollisionFidelity.PreciseConvexDecomposition
			end)
		end
	end
end

local function roundBales(m: Model, at: CFrame)
	local parts = built(m)
	add(m, "HayBaleRound", at, 3.2 / 3.1, true)
	add(m, "HayBaleRound", at * CF(0, 0, 3.4) * CFrame.Angles(0, -0.5, 0), 3 / 3.1, true)
	clear(parts)
end

local parts: { [string]: (Model, CFrame) -> () } = {
	RailFence = railFence,
	Signpost = signpost,
	VegetableGarden = vegetables,
	Orchard = orchard,
	CafeTable = cafeTable,
	RoundBales = roundBales,
}

local function steppingStones(folder: Instance): number
	local n = 0
	for _, p in folder:GetDescendants() do
		if p.Name == "SteppingStone" and p:IsA("Part") then
			local foot = p.CFrame.Position - V3(0, 0.1, 0)
			local new = add(p.Parent :: Instance, "SteppingStone_" .. (if pick(foot, 2) == 1 then "A" else "B"), CF(foot) * yawAt(foot), p.Size.Y / 2, false)
			for _, s in new do
				s.Name = "SteppingStone"
			end
			p:Destroy()
			n += 1
		end
	end
	return n
end

-------------------------------------------------------------------------------
-- The swap
-------------------------------------------------------------------------------

function VillageProps.ready(): boolean
	for _, name in VillageProps.MODELS do
		if not Assets.get("Props", "Prop_" .. name) then
			return false
		end
	end
	return true
end

-- Returns how many objects it swapped.
function VillageProps.swap(world: Instance?): number
	local root = world or Workspace:FindFirstChild("World")
	if not (root and VillageProps.ready()) then
		return 0
	end
	local village, market = root:FindFirstChild("Village"), root:FindFirstChild("Market")
	local plants = village and village:FindFirstChild("Plants")
	local count = 0
	local function visit(folder: Instance?)
		for _, m in if folder then folder:GetChildren() else {} do
			if not m:IsA("Model") or m:GetAttribute(DONE) or m:GetAttribute("AssetName") or m:GetAttribute("FV_Hand") then
				continue
			end
			local whole, inside = simple[m.Name], parts[m.Name]
			local ok, problem = true, nil
			if whole then
				ok, problem = pcall(function()
					local new = whole(m, m:GetPivot(), plants)
					if new then
						replace(m, new)
						count += 1
					end
				end)
			elseif inside then
				ok, problem = pcall(function()
					inside(m, m:GetPivot())
					finish(m)
					count += 1
				end)
			end
			if not ok then
				warn("[Farmerville] Could not swap " .. m:GetFullName() .. ": " .. tostring(problem))
			end
		end
	end
	if village then
		for _, name in { "Props", "Signposts", "Fences", "Buildings" } do
			visit(village:FindFirstChild(name))
		end
		local footpaths = village:FindFirstChild("Footpaths")
		if footpaths then
			count += steppingStones(footpaths)
		end
	end
	local decor = market and market:FindFirstChild("Decor")
	visit(decor)
	openTables(decor)
	if count > 0 then
		print(string.format("[Farmerville] Put Blender props in the place of %d part-built ones", count))
	end
	return count
end

return VillageProps
