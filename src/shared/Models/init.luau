--!strict
-- Builds the 3D model for any catalog item, any barn tier, or a crate.
-- Runs on both server (placing items in plots) and client (build-mode
-- previews and shop viewports), so it lives in ReplicatedStorage.
--
--   Models.build(itemId)            -> Model for a placeable item or food
--   Models.buildFence(itemId, len)  -> Model for one straight fence run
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

-- A builder adds parts to `model`, built around the origin with the base at Y = 0,
-- staying inside `size`. rng is seeded per item id so the same item always
-- looks the same.
export type ItemBuilder = (model: Model, size: Vector3, rng: Random) -> ()
export type FenceBuilder = (model: Model, length: number, height: number, rng: Random) -> ()

local itemBuilders: { [string]: ItemBuilder } = {}
local fenceBuilders: { [string]: FenceBuilder } = {}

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

function Models.build(itemId: string): Model
	local item = Catalog.get(itemId)
	assert(item, "unknown item " .. itemId)
	local model = Build.model(item.name)
	local builder = itemBuilders[itemId]
	if builder then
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
function Models.buildFence(itemId: string, length: number): Model
	local item = Catalog.get(itemId)
	assert(item and item.category == "Fence", "not a fence " .. itemId)
	local height = (item.stats :: any).height
	local model = Build.model(item.name)
	local builder = fenceBuilders[itemId]
	local ok = false
	if builder then
		local success, err = pcall(builder, model, length, height, Random.new(seedFor(itemId)))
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
	if crateBuilder then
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
