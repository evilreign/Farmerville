--!strict
-- Builds the 3D model for any catalog item, any barn tier, or a crate.
-- Runs on both server (placing items in plots) and client (build-mode
-- previews and shop viewports), so it lives in ReplicatedStorage.
--
--   Models.build(itemId)            -> Model for a placeable item or food
--   Models.buildFence(itemId, len, gate?)  -> Model for one straight fence run, or for a
--                                     gate of that fence (gate = 1 opens to +Z, -1 to -Z)
--   Models.buildBarn(tier)          -> Model for a barn tier (1..11)
--   Models.buildCrate(crateId)      -> Model of a crate (shop display)
--
-- Every model returned has:
--   * PrimaryPart "Root": invisible box the size of the item, bottom on the pivot
--   * pivot at the bottom centre, front facing -Z
--   * attribute ItemId (or BarnTier / CrateId)

local Build = require(script.Parent.Util.Build)
local Catalog = require(script.Parent.Config.Catalog)
local Progression = require(script.Parent.Config.Progression)
local Style = require(script.Parent.Util.Style)
local Feed = require(script.Parent.Config.Feed)
local Water = require(script.Parent.Config.Water)
local Assets = require(script.Parent.Util.Assets)
local FenceMesh = require(script.FenceMesh)
local DecorRig = require(script.DecorRig)
local PathLayers = require(script.Parent.PathLayers)
local PathSurface = require(script.PathSurface)

-- A builder adds parts to `model`, built around the origin with the base at Y = 0,
-- staying inside `size`. rng is seeded per item id so the same item always
-- looks the same.
export type ItemBuilder = (model: Model, size: Vector3, rng: Random) -> ()
export type FenceBuilder = (model: Model, length: number, height: number, rng: Random) -> ()

local itemBuilders: { [string]: ItemBuilder } = {}
local fenceBuilders: { [string]: FenceBuilder } = {}
local gateBuilder: ((model: Model, tier: number, length: number, height: number, gate: number) -> ())? = nil

local function registerAll(moduleScript: Instance)
	local ok, result = pcall(require, moduleScript)
	if not ok then
		warn("[Models] failed to load", moduleScript:GetFullName(), result)
		return
	end
	local defs = result :: any
	if defs.items then
		for id, fn in defs.items do
			itemBuilders[id] = fn
		end
	end
	if defs.fences then
		for id, fn in defs.fences do
			fenceBuilders[id] = fn
		end
	end
	gateBuilder = defs.gate or gateBuilder
end

local Models = {}

local function seedFor(id: string): number
	local h = 0
	for i = 1, #id do
		h = (h * 31 + string.byte(id, i)) % 2147483647
	end
	return h
end

-- A neat wooden crate used when an item has no builder yet.
local function placeholder(model: Model, size: Vector3)
	Build.part({
		Name = "Placeholder",
		Size = size,
		CFrame = CFrame.new(0, size.Y / 2, 0),
		Material = Enum.Material.WoodPlanks,
		Color = Color3.fromRGB(160, 118, 76),
		Parent = model,
	})
end

-- Imported art (ReplicatedStorage.Assets) replaces the procedural model when
-- available: Assets.Items.Item_<itemId> (put together by DecorRig) if it exists, else one of these.
type AssetOverride = { category: string, names: { string }, contains: { string } }
Models.ASSET_OVERRIDES = {
	land_tree_oak = { category = "Trees", names = { "Tree_Oak_Large", "Tree_Broadleaf_A" }, contains = { "Oak", "Broadleaf" } },
	land_tree_birch = { category = "Trees", names = { "Tree_Birch_A" }, contains = { "Birch" } },
	land_tree_pine = { category = "Trees", names = { "Tree_Young_A" }, contains = { "Young" } }, -- no pine asset exists
	deco_golden_maple = { category = "Trees", names = { "Tree_Autumn_B", "Tree_Autumn_A" }, contains = { "Autumn" } },
	deco_grand_oak = { category = "Trees", names = { "Tree_Oak_Large" }, contains = { "Oak" } },
} :: { [string]: AssetOverride }
for _, trough in Water.TROUGHS do
	Models.ASSET_OVERRIDES[trough.id] = { category = "Water", names = { trough.asset }, contains = {} }
end
for _, trough in Feed.TROUGHS do
	Models.ASSET_OVERRIDES[trough.id] = { category = "Feed", names = { trough.asset }, contains = {} }
end
for _, bag in Feed.BAGS do
	Models.ASSET_OVERRIDES[bag.id] = { category = "Feed", names = { bag.asset }, contains = {} }
end

-- Returns the imported template to use for an item, or nil.
function Models.assetTemplate(itemId: string): Instance?
	local o = Models.ASSET_OVERRIDES[itemId]
	if not o then
		return nil
	end
	for _, name in o.names do
		local t = Assets.get(o.category, name)
		if t and (t:IsA("Model") or t:IsA("BasePart")) then
			return t
		end
	end
	for _, t in Assets.list(o.category) do
		local lower = string.lower(t.Name)
		for _, word in o.contains do
			if string.find(lower, string.lower(word), 1, true) then
				return t
			end
		end
	end
	return nil
end

-- Fills `model` with the item or crate made in Blender for exactly this id, if it is imported.
local function buildFromPack(model: Model, id: string): boolean
	local template = Assets.get("Items", "Item_" .. id)
	if not template then
		return false
	end
	local ok, err = pcall(DecorRig.build, model, template, id)
	if not ok then
		warn("[Models] could not put together", template.Name, err)
		model:ClearAllChildren()
	end
	return ok
end

-- Fills `model` with a copy of the asset, uniformly scaled so its height
-- matches the item's catalog height, base on Y = 0, centred on the origin.
local function buildFromAsset(model: Model, template: Instance, size: Vector3): boolean
	local h = Assets.templateHeight(template)
	local scale = if h > 0 then size.Y / h else 1
	local ok, result = pcall(Assets.spawn, template, CFrame.new(), scale, nil)
	if not ok or typeof(result) ~= "Instance" then
		warn("[Models] asset override failed for", template.Name, result)
		return false
	end
	local spawned = result :: any
	for _, child in spawned:GetChildren() do
		child.Parent = model
	end
	model:SetAttribute("AssetName", template.Name)
	spawned:Destroy()
	return true
end

function Models.build(itemId: string): Model
	local item = Catalog.get(itemId)
	assert(item, "unknown item " .. itemId)
	local model = Build.model(item.name)
	local builder = itemBuilders[itemId]
	local template = Models.assetTemplate(itemId)
	if PathLayers.isPath(itemId) and not PathSurface.moves(itemId) then
		PathSurface.alone(model, itemId, item.size.X)
	elseif PathLayers.isPath(itemId) and buildFromPack(model, itemId) then
		-- Its moving parts lie on the picture that it shares with others of its kind.
		PathSurface.alone(model, itemId, item.size.X)
	elseif buildFromPack(model, itemId) or (template and buildFromAsset(model, template, item.size)) then
		-- built from the imported asset
	elseif builder then
		local ok, err = pcall(builder, model, item.size, Random.new(seedFor(itemId)))
		if not ok then
			warn("[Models] builder error for", itemId, err)
			model:ClearAllChildren()
			placeholder(model, item.size)
		end
	else
		placeholder(model, item.size)
	end
	Build.root(model, item.size)
	model:SetAttribute("ItemId", itemId)
	Style.apply(model)
	return model
end

-- A straight fence run of `length` studs along local X, centred on the pivot.
-- Blender meshes once they are imported, built from parts until then.
function Models.buildFence(itemId: string, length: number, gate: number?): Model
	local item = Catalog.get(itemId)
	assert(item and item.category == "Fence", "not a fence " .. itemId)
	local height, tier = (item.stats :: any).height, (item.stats :: any).tier
	local model = Build.model(item.name)
	local builder = fenceBuilders[itemId]
	local meshed, ok = pcall(FenceMesh.build, model, tier, length, height, gate)
	if not meshed then
		warn("[Models] fence mesh error for", itemId, ok)
		model:ClearAllChildren()
		ok = false
	end
	if not ok and builder then
		local success, err = pcall(function()
			builder(model, length, height, Random.new(seedFor(itemId)))
			if gate and gateBuilder then
				gateBuilder(model, tier, length, height, gate)
			end
		end)
		ok = success
		if not success then
			warn("[Models] fence builder error for", itemId, err)
			model:ClearAllChildren()
		end
	end
	if not ok then
		placeholder(model, Vector3.new(length, height, 0.6))
	end
	Build.root(model, Vector3.new(length, height, 1.2))
	model:SetAttribute("ItemId", itemId)
	model:SetAttribute("FenceLength", length)
	model:SetAttribute("Gate", gate)
	Style.apply(model)
	return model
end

local barnBuilder: ((model: Model, tier: any, rng: Random) -> ())? = nil

function Models.buildBarn(tierNumber: number): Model
	local tier = Progression.BARN_TIERS[tierNumber]
	assert(tier, "unknown barn tier " .. tostring(tierNumber))
	local footprint = Progression.barnFootprint(tier)
	local totalHeight = tier.groundHeight + tier.upperHeight + tier.width * 0.45 + 4
	local model = Build.model("Barn")
	local ok = false
	if barnBuilder then
		local success, err = pcall(barnBuilder, model, tier, Random.new(1234 + tierNumber))
		ok = success
		if not success then
			warn("[Models] barn builder error", err)
			model:ClearAllChildren()
		end
	end
	if not ok then
		placeholder(model, Vector3.new(tier.width, tier.groundHeight + tier.upperHeight, tier.depth))
	end
	local root = Build.root(model, Vector3.new(footprint.X, totalHeight, footprint.Y))
	root.CanQuery = false -- the barn is selected through its walls/floors, not its bounding box
	model:SetAttribute("BarnTier", tierNumber)
	Style.apply(model)
	return model
end

local crateBuilder: ((model: Model, crate: any) -> ())? = nil

function Models.buildCrate(crateId: string): Model
	local crate = Catalog.CRATES_BY_ID[crateId]
	assert(crate, "unknown crate " .. crateId)
	local model = Build.model(crate.name)
	local size = Vector3.new(4, 4, 4)
	if buildFromPack(model, crateId) then
		-- built from the imported asset
	elseif crateBuilder then
		local ok, err = pcall(crateBuilder, model, crate)
		if not ok then
			warn("[Models] crate builder error", err)
			model:ClearAllChildren()
			placeholder(model, size)
		end
	else
		placeholder(model, size)
	end
	Build.root(model, size)
	model:SetAttribute("CrateId", crateId)
	Style.apply(model)
	return model
end

function Models.hasBuilder(itemId: string): boolean
	return itemBuilders[itemId] ~= nil or fenceBuilders[itemId] ~= nil
end

-- Load every builder module under Models/Items (and its subfolders).
local itemsFolder = script:FindFirstChild("Items")
if itemsFolder then
	for _, child in itemsFolder:GetDescendants() do
		if child:IsA("ModuleScript") then
			registerAll(child)
		end
	end
end

local barnModule = script:FindFirstChild("Barn")
if barnModule then
	local ok, result = pcall(require, barnModule)
	if ok then
		barnBuilder = (result :: any).build
	else
		warn("[Models] failed to load Barn", result)
	end
end

local crateModule = script:FindFirstChild("Crate")
if crateModule then
	local ok, result = pcall(require, crateModule)
	if ok then
		crateBuilder = (result :: any).build
	else
		warn("[Models] failed to load Crate", result)
	end
end

return Models
