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
--     World1 (the meadow valley, W1_...), Lasso    (Folders)
--       <AssetName>                    (Model or MeshPart from the importer)
--
-- Everything that places vegetation, rocks or lamps goes through this module.
-- If a category is empty (assets not imported yet), placement returns nil and
-- the world simply has none of that thing: no placeholder spheres.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Assets = {}

Assets.CATEGORIES = { "Trees", "Bushes", "Flowers", "Grass", "Rocks", "Lamps", "Buildings", "Stalls", "Props", "NPCs", "Portal", "Water", "World1", "Lasso" }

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

-- Sets up a freshly cloned asset: anchored, no touch events, leaves don't
-- collide, glowing lamp parts get a warm light. Category tunes collisions.
local function prepare(model: Model, category: string)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanTouch = false
			local leafy = nameHas(d.Name, LEAF_HINTS)
			if category == "Flowers" or category == "Grass" or leafy then
				d.CanCollide = false
				d.CastShadow = category == "Trees" or category == "Bushes" or category == "World1"
			end
			if category == "Flowers" or category == "Grass" then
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
			local soft = SOFT[cat] == true
			for _, d in folder:GetDescendants() do
				if d:IsA("MeshPart") and (soft or nameHas(d.Name, LEAF_HINTS)) then
					local ok = pcall(function()
						(d :: any).RenderFidelity = Enum.RenderFidelity.Precise
						;(d :: any).DoubleSided = false
					end)
					d.Transparency = 0
					d.CastShadow = not soft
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
		pcall(function()
			(stone :: any).CollisionFidelity = Enum.CollisionFidelity.PreciseConvexDecomposition
		end)
	end
	print(string.format("[Farmerville] Foliage render settings applied to %d parts", changed))
	return changed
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
	{ "Bucket_", "Water" },
	{ "Well_", "Water" },
	{ "W1_", "World1" }, -- the meadow valley (server World/World1.luau)
	{ "Lasso_", "Lasso" }, -- the rope pieces (client Chase/RopeMesh.luau)
}
function Assets.sortImported(from: Instance?): number
	local source = from or workspace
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
