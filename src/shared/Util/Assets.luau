--!strict
-- Imported art assets (trees, bushes, flowers, grass tufts, rocks, lamps,
-- village buildings, market stalls, market props and shopkeeper figures).
--
-- The meshes are made in Blender (see assets/ and docs/ASSETS.md) and imported
-- into Studio once with Import 3D. After importing, they live in:
--
--   ReplicatedStorage.Assets            (Folder)
--     Trees, Bushes, Flowers, Grass, Rocks, Lamps,
--     Buildings, Stalls, Props, NPCs, Portal, Water,
--     World1 (the meadow valley, W1_...), World2 (the cave, W2_...), Lasso, Gear,
--     Goods, Fences, Feed,
--     Items (decorations and crates, Item_<catalog id>)   (Folders)
--       <AssetName>                    (Model or MeshPart from the importer)
--
-- Everything that places vegetation, rocks or lamps goes through this module.
-- If a category is empty (assets not imported yet), placement returns nil and
-- the world simply has none of that thing: no placeholder spheres.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Assets = {}

Assets.CATEGORIES = { "Trees", "Bushes", "Flowers", "Grass", "Rocks", "Lamps", "Buildings", "Stalls", "Props", "NPCs", "Portal", "Water", "World1", "World2", "Lasso", "Saddles", "Gear", "Goods", "Finishes", "Fences", "Feed", "Items" }

-- Part-name hints used to set up imported parts (names come from the Blender
-- object names, so keep them when importing).
local LEAF_HINTS = { "leaves", "leaf", "petal", "flower", "blossom", "grass", "bloom" }
local GLOW_HINTS = { "glass", "bulb", "glow", "flame" }

local function nameHas(name: string, hints: { string }): boolean
	local lower = string.lower(name)
	for _, h in hints do
		if string.find(lower, h, 1, true) then
			return true
		end
	end
	return false
end

function Assets.folder(): Folder?
	return ReplicatedStorage:FindFirstChild("Assets") :: Folder?
end

-- All templates in a category, sorted by name (stable for seeded picks).
-- Assets the owner removed from the game. They are skipped even if an older
-- import is still sitting in ReplicatedStorage.Assets.
Assets.RETIRED = { Tree_Blossom_A = true }

function Assets.list(category: string): { Instance }
	local root = Assets.folder()
	local folder = root and root:FindFirstChild(category)
	if not folder then
		return {}
	end
	local out = {}
	for _, child in folder:GetChildren() do
		if (child:IsA("Model") or child:IsA("BasePart")) and not Assets.RETIRED[child.Name] then
			table.insert(out, child)
		end
	end
	table.sort(out, function(a, b)
		return a.Name < b.Name
	end)
	return out
end

function Assets.has(category: string): boolean
	return #Assets.list(category) > 0
end

-- Finds a template by exact name in a category.
function Assets.get(category: string, name: string): Instance?
	local root = Assets.folder()
	local folder = root and root:FindFirstChild(category)
	return folder and folder:FindFirstChild(name)
end

-- Picks a random template; `contains` optionally filters by a name substring
-- (e.g. "Autumn", "Blossom"). Falls back to any template if nothing matches.
function Assets.pick(category: string, rng: Random, contains: string?): Instance?
	local list = Assets.list(category)
	if #list == 0 then
		return nil
	end
	if contains then
		local filtered = {}
		for _, t in list do
			if string.find(string.lower(t.Name), string.lower(contains), 1, true) then
				table.insert(filtered, t)
			end
		end
		if #filtered > 0 then
			list = filtered
		end
	end
	return list[rng:NextInteger(1, #list)]
end

-- Categories whose whole mesh is see-through cards (leaf clumps, petals, blades).
local SOFT = { Bushes = true, Flowers = true, Grass = true }

-- World 1's low plants live in the World1 folder with everything else there, but
-- are treated like the farm's flowers and grass: no shadows, nothing to bump into.
local LOW_PLANTS = { "W1_Flowers_", "W1_Bush_", "W1_CloverPatch", "W1_Reeds", "W1_TallGrass", "W1_FernPatch", "W1_JungleGrass",
	"W1_GoldenGrass", "W1_OliveGrass", "W1_RedGrass", "W1_DryPatch", "W1_Papyrus" }

local function isLowPlant(name: string): boolean
	for _, prefix in LOW_PLANTS do
		if string.sub(name, 1, #prefix) == prefix then
			return true
		end
	end
	return false
end

-- Models players walk through, over or into, so their collision has to follow
-- the mesh instead of wrapping round it.
local OPEN_SHAPES = {
	"W1_CaveMouth_B", "W1_Footbridge", "W1_Jetty", "W1_Pond", "W1_Rowboat", "W1_RuinArch",
	"W1_RuinSteps", "W1_Stile", "W1_Train_ArchSpeed", "W1_Bull_Arch", "W1_WaterfallCliff", "W1_WillowArch", "W1_Windpump",
	-- the jungle
	"W1_BambooRaft", "W1_CaveMouth_C", "W1_CaveMouth_D", "W1_DugoutCanoe", "W1_ExplorerTent", "W1_Hammock", "W1_JungleFalls",
	"W1_JungleGate", "W1_JungleTemple", "W1_Lagoon", "W1_MangroveRoots", "W1_RopeBridge", "W1_StiltHut", "W1_TempleArch", "W1_VineArch",
	-- the savannah
	"W1_AbandonedMine", "W1_AcaciaLog", "W1_BaobabArch", "W1_Boardwalk", "W1_BoneRibs", "W1_Campfire", "W1_CaveMouth_E", "W1_CaveMouth_F", "W1_LionRock", "W1_RockArch",
	"W1_SafariTent", "W1_SafariTower", "W1_SafariTruck", "W1_SavannahFalls", "W1_SavannahGate", "W1_SpringPool", "W1_WateringHole",
}

-- Words in the names of World 2 models you can walk under or into: their Body collides as it looks, not as a box round it.
local WORLD2_OPEN = { "Arch", "Gate", "Mouth", "Bridge", "House", "Frame", "Rail", "Rocket", "W2_Glow", "W2_Crystal", "W2_Frost" }

-- Sets up a freshly cloned asset: anchored, no touch events, leaves don't
-- collide, glowing lamp parts get a warm light. Category tunes collisions.
local function prepare(model: Model, category: string)
	local low = isLowPlant(model.Name)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanTouch = false
			local leafy = nameHas(d.Name, LEAF_HINTS)
			if category == "Flowers" or category == "Grass" or leafy then
				d.CanCollide = false
				d.CastShadow = category == "Trees" or category == "Bushes" or category == "World1"
			end
			if d.Name == "Water" and (category == "World1" or category == "World2") then
				d.CanCollide = false -- wade in, don't walk on it
				d.CastShadow = false
			end
			if category == "Flowers" or category == "Grass" or low then
				d.CanCollide = false -- also the stalks of the big-leaved jungle plants
				d.CanQuery = false
				d.CastShadow = false
			end
			if category == "Lamps" and nameHas(d.Name, GLOW_HINTS) and not d:FindFirstChildOfClass("PointLight") then
				local light = Instance.new("PointLight")
				light.Color = Color3.fromRGB(255, 214, 150)
				light.Range = 16
				light.Brightness = 1.2
				light.Shadows = false
				light.Parent = d
			end
		elseif d:IsA("SurfaceAppearance") then
			-- Leaf cards need cut-out alpha. AlphaMode can only be set with
			-- plugin permissions (the bake command runs with them); at runtime
			-- this quietly does nothing and the imported setting is kept.
			local partName = (d.Parent :: Instance).Name
			if SOFT[category] or nameHas(partName, LEAF_HINTS) or nameHas(partName, GLOW_HINTS) then
				pcall(function()
					(d :: any).AlphaMode = Enum.AlphaMode.Transparency
				end)
			end
		end
	end
end

-- On each model in Assets: its category. A copy of it that was pasted into the world by hand can be
-- told from a new import of the same model by it (server/MapEdits.luau).
Assets.TEMPLATE = "FV_Template"

-- The same for such a copy.
function Assets.settle(model: Model, category: string)
	prepare(model, category)
	model:SetAttribute("AssetName", model.Name)
	model:SetAttribute("AssetCategory", category)
end

-- Makes a mesh collide as it looks. Studio can refuse while the mesh is still loading, right
-- after an import: such ones are kept for finishShapes.
local EXACT = Enum.CollisionFidelity.PreciseConvexDecomposition
local unfinished: { any } = {}
local function exactShape(part: any)
	if not part:IsA("MeshPart") or part.CollisionFidelity == EXACT then
		return
	end
	local ok = pcall(function()
		part.CollisionFidelity = EXACT
	end)
	if not ok or part.CollisionFidelity ~= EXACT then
		table.insert(unfinished, part)
	end
end

-- Waits a few seconds for those. A bake copies the templates right after this, so one that
-- isn't finished would give the whole world simple shapes.
local function finishShapes()
	for _ = 1, 10 do
		if #unfinished == 0 then
			return
		end
		task.wait(0.5)
		local again = unfinished
		unfinished = {}
		for _, part in again do
			exactShape(part)
		end
	end
	local names = {}
	for _, part in unfinished do
		table.insert(names, part:GetFullName())
	end
	unfinished = {}
	warn(string.format("[Farmerville] %d models keep a simple collision shape. Run this again: %s", #names, table.concat(names, ", ")))
end

-- Render settings for foliage templates in ReplicatedStorage.Assets. These
-- properties can only be set with plugin permissions, so this runs from the
-- Command Bar (sortAssets and bake call it). Clones keep the settings.
--   * RenderFidelity Precise: no automatic level-of-detail swaps while you
--     walk closer (those swaps read as strobing on flowers and grass).
--   * DoubleSided off: the cards are already modelled front and back; double
--     sided rendering makes the two copies fight (flicker).
--   * Transparency 0 + AlphaMode Transparency: hard cut-out edges that are
--     drawn like opaque surfaces (no sorting flicker, correct depth).
--   * Small plants (grass, flowers, bushes) cast no shadows: Roblox shadows
--     use the whole card, not the cut-out, so they never line up.
function Assets.prepareTemplates(): number
	local root = Assets.folder()
	if not root then
		return 0
	end
	local changed = 0
	for _, cat in Assets.CATEGORIES do
		local folder = root:FindFirstChild(cat)
		if folder then
			for _, template in folder:GetChildren() do
				template:SetAttribute(Assets.TEMPLATE, cat)
			end
			local soft = SOFT[cat] == true
			for _, d in folder:GetDescendants() do
				if d:IsA("MeshPart") and (soft or nameHas(d.Name, LEAF_HINTS)) then
					local ok = pcall(function()
						(d :: any).RenderFidelity = Enum.RenderFidelity.Precise
						;(d :: any).DoubleSided = false
					end)
					d.Transparency = 0
					local owner = d:FindFirstAncestorWhichIsA("Model")
					d.CastShadow = not soft and not isLowPlant(if owner then owner.Name else d.Name)
					if ok then
						changed += 1
					end
					local sa = d:FindFirstChildOfClass("SurfaceAppearance")
					if sa then
						pcall(function()
							(sa :: any).AlphaMode = Enum.AlphaMode.Transparency
						end)
					end
				end
			end
		end
	end
	-- The portal's ring needs a hole players can walk up to, so its collision
	-- has to follow the mesh instead of wrapping round it.
	local arch = Assets.get("Portal", "Portal_Arch")
	local stone = arch and arch:FindFirstChild("Stone", true)
	if stone then
		exactShape(stone)
	end
	for _, name in OPEN_SHAPES do
		local model = Assets.get("World1", name)
		local body = model and model:FindFirstChild("Body", true)
		if body then
			exactShape(body)
		end
	end
	-- World 2's are known by a word in their name.
	local cave = root:FindFirstChild("World2")
	for _, model in if cave then cave:GetChildren() else {} do
		local body = model:FindFirstChild("Body", true)
		for _, word in WORLD2_OPEN do
			if body and string.find(model.Name, word, 1, true) then
				exactShape(body)
				break
			end
		end
	end
	-- Decorations have arches, cages, benches and basins: what you bump into follows the mesh.
	local items = root:FindFirstChild("Items")
	for _, d in if items then items:GetDescendants() else {} do
		if d.Name == "Body" and d:IsA("MeshPart") then
			exactShape(d)
		end
	end
	-- The cafe table's pole would otherwise make one big cone of table and stools.
	local cafe = Assets.get("Props", "Prop_CafeTable")
	for _, d in if cafe then cafe:GetDescendants() else {} do
		if d:IsA("MeshPart") then
			exactShape(d)
		end
	end
	-- Things are put on the market's tables and shelves, and people walk under its arch.
	local props = root:FindFirstChild("Props")
	for _, model in if props then props:GetChildren() else {} do
		local body = if string.sub(model.Name, 1, 9) == "Prop_Mkt_" then model:FindFirstChild("Body", true) else nil
		if body then
			exactShape(body)
		end
	end
	finishShapes()
	print(string.format("[Farmerville] Foliage render settings applied to %d parts", changed))
	return changed
end

-- A copy doesn't always take over its template's exact collision shape. Gives it to the
-- copies in `container` that lack it. Bake only, like prepareTemplates.
function Assets.matchShapes(container: Instance)
	for _, model in container:GetDescendants() do
		local name, category = model:GetAttribute("AssetName"), model:GetAttribute("AssetCategory")
		local template = if name and category then Assets.get(category, name) else nil
		for _, part in if template then (template :: Instance):GetDescendants() else {} do
			if part:IsA("MeshPart") and (part :: any).CollisionFidelity == EXACT then
				for _, copy in model:GetDescendants() do
					if copy.Name == part.Name then
						exactShape(copy)
					end
				end
			end
		end
	end
	finishShapes()
end

-- Command-bar helper: after Import 3D drops models into Workspace, this moves
-- every recognised asset (by name prefix) into ReplicatedStorage.Assets/<Category>,
-- creating the folders, and sets cut-out alpha on leaves, petals, grass and
-- lamp glass. Returns how many it moved. Unrecognised models are left alone.
local PREFIXES = {
	{ "Tree_", "Trees" },
	{ "Bush_", "Bushes" },
	{ "Flowers_", "Flowers" },
	{ "GrassTuft_", "Grass" },
	{ "Rock_", "Rocks" },
	{ "Lamp_", "Lamps" },
	{ "Building_", "Buildings" },
	{ "Stall_", "Stalls" },
	{ "Prop_", "Props" },
	{ "Market_", "Props" },
	{ "NPC_", "NPCs" },
	{ "Portal_", "Portal" },
	{ "Trough_", "Water" },
	{ "FeedTrough_", "Feed" }, -- food troughs, feed bags and the feed in a trough (Models/FeedBag.luau)
	{ "FeedBag_", "Feed" },
	{ "FeedPile_", "Feed" },
	{ "Bucket_", "Water" },
	{ "Well_", "Water" },
	{ "W1_", "World1" }, -- the meadow valley (server World/World1.luau)
	{ "W2_", "World2" }, -- the cave under the earth (server World/World2)
	{ "Gear_", "Gear" }, -- the training shop's lassos and boots (Models/Gear.luau)
	{ "Hammer_", "Gear" }, -- the building hammer (Models/Hammer.luau)
	{ "Good_", "Goods" }, -- what the animals give (Models/Good.luau)
	{ "Finish_", "Finishes" }, -- gold skins, each on a small plate (FinishLook.luau)
	{ "Prize_", "Goods" }, -- the wheel of wanted posters (client UI/PrizeWheel.luau)
	{ "Fence_", "Fences" }, -- the players' fences and gates (Models/FenceMesh.luau)
	{ "Item_", "Items" }, -- decorations, landscaping and crates by catalog id (Models/DecorRig.luau)
	{ "Saddle_", "Saddles" }, -- one for every animal that can be ridden (client Tack.luau)
	{ "Lasso_", "Lasso" }, -- the rope pieces (client Chase/RopeMesh.luau)
}

-- Asset packs. One imported file, W1Pack_<Name>, W2Pack_<Name> or FarmPack_<Name>, holds many
-- models so there are few files to import and few textures to upload
-- (assets/blender/world1_packs.py, upgrade_shops.py and animal_items.py).
-- Every mesh in it is called <Model>__<Part>. This takes the packs apart into
-- ordinary models (W1_Windpump with parts Body and Fan) left in `source`.
--
-- Studio sometimes turns a file round when importing it. A pack's models stand in
-- a row along +X in alphabetical order, so the row shows which way it was turned,
-- and it is turned back here. A pack with one model shows it by the side of the middle it
-- comes in on, so don't move or turn it by hand before this. Every model then has its front at +Z, and carries
-- the attribute FrontFixed.
local PACK_PREFIXES = { "W1Pack_", "W2Pack_", "FarmPack_" }

local function isPack(name: string): boolean
	for _, prefix in PACK_PREFIXES do
		if string.sub(name, 1, #prefix) == prefix then
			return true
		end
	end
	return false
end

local function footprint(parts: { BasePart }): (Vector3, Vector3)
	local lo, hi = Vector3.one * math.huge, Vector3.one * -math.huge
	for _, p in parts do
		local c, h = p.CFrame, p.Size / 2
		local r, u, b = c.RightVector * h.X, c.UpVector * h.Y, c.LookVector * h.Z
		local reach = Vector3.new(
			math.abs(r.X) + math.abs(u.X) + math.abs(b.X),
			math.abs(r.Y) + math.abs(u.Y) + math.abs(b.Y),
			math.abs(r.Z) + math.abs(u.Z) + math.abs(b.Z)
		)
		lo, hi = lo:Min(c.Position - reach), hi:Max(c.Position + reach)
	end
	return lo, hi
end

function Assets.splitPacks(from: Instance?): number
	local source = from or workspace
	local made = 0
	for _, pack in source:GetChildren() do
		if not isPack(pack.Name) then
			continue
		end
		local groups: { [string]: { BasePart } } = {}
		local names: { string } = {}
		for _, d in pack:GetDescendants() do
			if d:IsA("BasePart") then
				local model = string.match(d.Name, "^(.-)__")
				if model then
					if not groups[model] then
						groups[model] = {}
						table.insert(names, model)
					end
					table.insert(groups[model], d)
				end
			end
		end
		if #names == 0 then
			warn("[Farmerville] " .. pack.Name .. " has no models in it. Import it again with the default settings.")
			continue
		end
		table.sort(names)
		-- Which way does the row run?
		local turn = CFrame.identity
		local lo2, hi2 = footprint(groups[names[#names]])
		local along = (lo2 + hi2) / 2 -- one model has no row, but it was made beside the middle too, along +X
		if #names > 1 then
			local lo1, hi1 = footprint(groups[names[1]])
			along -= (lo1 + hi1) / 2
		end
		if math.max(math.abs(along.X), math.abs(along.Z)) > 0.5 then
			local quarter = math.pi / 2
			turn = CFrame.Angles(0, -math.round(math.atan2(-along.Z, along.X) / quarter) * quarter, 0)
		end
		for _, name in names do
			local parts = groups[name]
			for _, p in parts do
				p.Anchored = true
				p.CFrame = turn * p.CFrame
			end
			local lo, hi = footprint(parts)
			local model = Instance.new("Model")
			model.Name = name
			for _, p in parts do
				p.Name = string.match(p.Name, "__(.+)$") or p.Name
				p.Parent = model
			end
			model.WorldPivot = CFrame.new((lo.X + hi.X) / 2, lo.Y, (lo.Z + hi.Z) / 2)
			model:SetAttribute("FrontFixed", true)
			model.Parent = source
			made += 1
		end
		pack:Destroy()
	end
	if made > 0 then
		print(string.format("[Farmerville] Took the asset packs apart into %d models", made))
	end
	return made
end

-- Where the pictures of these models glow: Studio's import leaves that empty, and like AlphaMode it can
-- only be set in Studio, not while the game runs.
local GLOW_PICTURES: { [string]: string } = {
	Item_land_dino_stones = "108222066541603", -- assets/textures/dino_stones_shine.png
}

local function setGlow(model: Instance)
	local picture = GLOW_PICTURES[model.Name]
	if not picture then
		return
	end
	local set = 0
	for _, d in model:GetDescendants() do
		if d:IsA("SurfaceAppearance") then
			local ok, err = pcall(function()
				(d :: any).EmissiveMaskContent = (Content :: any).fromUri("rbxassetid://" .. picture)
			end)
			if ok then
				set += 1
			else
				warn("[Farmerville] Set EmissiveMaskContent of " .. d:GetFullName() .. " to " .. picture .. " by hand:", err)
			end
		end
	end
	print(string.format("[Farmerville] %s glows on %d parts", model.Name, set))
end

function Assets.sortImported(from: Instance?): number
	local source = from or workspace
	Assets.splitPacks(source)
	local root = Assets.folder()
	if not root then
		local f = Instance.new("Folder")
		f.Name = "Assets"
		f.Parent = ReplicatedStorage
		root = f
	end
	for _, cat in Assets.CATEGORIES do
		if not (root :: Folder):FindFirstChild(cat) then
			local f = Instance.new("Folder")
			f.Name = cat
			f.Parent = root
		end
	end
	local moved = 0
	local alphaFixed = 0
	for _, child in source:GetChildren() do
		if child:IsA("Model") or child:IsA("MeshPart") then
			for _, pair in PREFIXES do
				if string.sub(child.Name, 1, #pair[1]) == pair[1] then
					local dest = (root :: Folder):FindFirstChild(pair[2]) :: Instance
					local old = dest:FindFirstChild(child.Name)
					if old and old ~= child then
						old:Destroy()
					end
					-- Single-mesh files import as a lone MeshPart, so include it.
					local parts = child:GetDescendants()
					table.insert(parts, child)
					local soft = SOFT[pair[2]] == true
					-- Foliage cards: full-detail meshes so Studio's automatic
					-- simplification doesn't weld card copies and swap detail
					-- levels while you walk (dark/light flicker).
					for _, d in parts do
						if d:IsA("MeshPart") and (soft or nameHas(d.Name, LEAF_HINTS)) then
							pcall(function()
								(d :: any).RenderFidelity = Enum.RenderFidelity.Precise
								;(d :: any).DoubleSided = false
							end)
						end
					end
					for _, d in parts do
						if d:IsA("SurfaceAppearance") then
							local partName = (d.Parent :: Instance).Name
							if soft or nameHas(partName, LEAF_HINTS) or nameHas(partName, GLOW_HINTS) then
								local ok = pcall(function()
									(d :: any).AlphaMode = Enum.AlphaMode.Transparency
								end)
								if ok then
									alphaFixed += 1
								end
							end
						elseif d:IsA("MeshPart") and not d:FindFirstChildOfClass("SurfaceAppearance") then
							-- Some imports keep the colour map on MeshPart.TextureID.
							-- Move it into a SurfaceAppearance so leaf cards get
							-- cut-out alpha instead of showing as dark squares.
							if soft or nameHas(d.Name, LEAF_HINTS) or nameHas(d.Name, GLOW_HINTS) then
								pcall(function()
									if d.TextureID == "" then
										return
									end
									local sa = Instance.new("SurfaceAppearance")
									;(sa :: any).ColorMap = d.TextureID
									;(sa :: any).AlphaMode = Enum.AlphaMode.Transparency
									sa.Parent = d
									d.TextureID = ""
									alphaFixed += 1
								end)
							end
						end
					end
					setGlow(child)
					child.Parent = dest
					moved += 1
					break
				end
			end
		end
	end
	Assets.prepareTemplates()
	print(string.format(
		"[Farmerville] Moved %d imported assets into ReplicatedStorage.Assets and set see-through edges on %d leaf/petal/grass/glass parts",
		moved,
		alphaFixed
	))
	return moved
end

-- Clones a template and places it with its BASE on `cframe` (the bottom of its
-- bounding box at cframe.Y, centred on cframe's XZ), optionally scaled.
-- Returns the new Model (a MeshPart template is wrapped in a Model).
function Assets.spawn(template: Instance, cframe: CFrame, scale: number?, parent: Instance?): Model
	local model: Model
	local clone = template:Clone()
	if clone:IsA("Model") then
		model = clone
	else
		model = Instance.new("Model")
		model.Name = template.Name
		clone.Parent = model
		model.PrimaryPart = clone :: BasePart
	end
	local category = template.Parent and template.Parent.Name or ""
	prepare(model, category)
	if scale and scale ~= 1 then
		model:ScaleTo(model:GetScale() * scale)
	end
	-- Put the bounding box bottom on the target point.
	local bbCf, bbSize = model:GetBoundingBox()
	local pivot = model:GetPivot()
	local bottomOffset = pivot.Position.Y - (bbCf.Position.Y - bbSize.Y / 2)
	local centreOffset = Vector3.new(pivot.Position.X - bbCf.Position.X, 0, pivot.Position.Z - bbCf.Position.Z)
	local rot = cframe - cframe.Position
	model:PivotTo(CFrame.new(cframe.Position + rot:VectorToWorldSpace(centreOffset) + Vector3.new(0, bottomOffset, 0)) * rot)
	model:SetAttribute("AssetName", template.Name)
	model:SetAttribute("AssetCategory", category)
	if parent then
		model.Parent = parent
	end
	return model
end

local heightCache: { [Instance]: number } = {}
-- Height of a template's bounding box (studs), cached.
function Assets.templateHeight(template: Instance): number
	local cached = heightCache[template]
	if cached then
		return cached
	end
	local h = 0
	if template:IsA("Model") then
		local _, size = template:GetBoundingBox()
		h = size.Y
	elseif template:IsA("BasePart") then
		h = template.Size.Y
	end
	heightCache[template] = h
	return h
end

-- Convenience: pick + spawn at a ground point with a random yaw.
-- opts.height scales the asset to that many studs tall; opts.sink lowers it
-- into the ground by that many studs (e.g. for rocks).
function Assets.place(
	category: string,
	rng: Random,
	position: Vector3,
	opts: { contains: string?, scale: number?, scaleRange: NumberRange?, height: number?, yaw: number?, parent: Instance?, sink: number? }?
): Model?
	local o = opts or {}
	local template = Assets.pick(category, rng, o.contains)
	if not template then
		return nil
	end
	local scale = o.scale or 1
	if o.scaleRange then
		scale *= rng:NextNumber(o.scaleRange.Min, o.scaleRange.Max)
	end
	if o.height then
		-- Scale so the asset's bounding-box height equals o.height (times scaleRange).
		local h = Assets.templateHeight(template)
		if h > 0 then
			scale *= o.height / h
		end
	end
	local yaw = o.yaw or rng:NextNumber(0, math.pi * 2)
	local pos = position - Vector3.new(0, o.sink or 0, 0)
	return Assets.spawn(template, CFrame.new(pos) * CFrame.Angles(0, yaw, 0), scale, o.parent)
end

return Assets
