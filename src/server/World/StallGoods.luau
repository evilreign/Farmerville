--!strict
-- StallGoods.luau
-- Puts what each market shop really sells on its stall: the models players buy, small,
-- on the shelves at the back, with a few near the ends of the counter and at the front
-- corners. The middle of the counter stays empty, so nothing hides the shopkeeper's face.
--
--   StallGoods.dress(stall, npc, shopId)  one imported stall (Market.build calls it)
--   StallGoods.ensure()                   server start: every stall of a baked market,
--                                         so new things for sale show up without a new bake
--   StallGoods.layout(shopId)             where everything goes
--
-- The Stall_ meshes were made with made-up wares in one part, "Goods". It is taken
-- away here. Dusty's "Goods" are only pegs, hay and lanterns, so his stay, and his "Gear"
-- (six lassos and some boots) goes instead.
--
-- Layouts are in the stall's own space: origin on the ground between the four posts,
-- customers at -Z, and +X on the customers' left.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local Catalog = require(Shared.Config.Catalog)
local Feed = require(Shared.Config.Feed)
local FeedBag = require(Shared.Models.FeedBag)
local Gear = require(Shared.Models.Gear)
local Models = require(Shared.Models)
local Shops = require(Shared.Config.Shops)
local Water = require(Shared.Config.Water)

local StallGoods = {}

local FOLDER = "ShopGoods"

-- From assets/blender/market.py.
local DECK = 0.4
local COUNTER = Vector3.new(0, 3.5, -3.1)
local SHELVES = { 3.19, 5.19, 7.09 } -- tops of the boards
local SHELF_Z = 3.3
local SHELF_ROOM = Vector3.new(0, 1.55, 1.25) -- room above a board, and how deep things may be
-- The middle of the "Frame" part, behind (+Z) or in front of the middle of the stall.
local FRAME_Z = { decor = -0.58, feed = -0.58, fences = -0.242, water = -0.242, training = -0.242 } :: { [string]: number }
-- Which part of the mesh holds the wares that go, and what hangs on it.
local REMOVE = { training = { "Gear" } } :: { [string]: { string } }
local REMOVE_OTHERS = { "Goods", "Glass", "Water" }
-- Shopkeepers stand on the deck, close to the counter. (Dusty already does.)
local KEEPER = Vector3.new(0, DECK, -0.9)

export type Spot = {
	kind: "item" | "fence" | "crate" | "gear",
	id: string, -- catalog id, crate id or line in Config/Upgrades
	at: Vector3, -- where the middle of its bottom goes
	box: Vector3, -- it is shrunk to fit in this
	tier: number?, -- gear
	yaw: number?, -- degrees, 0 faces the customers
	solid: boolean?, -- stands on the ground where players walk
	filled: boolean?, -- a trough with water or feed in it
}

-------------------------------------------------------------------------------
-- What goes where
-------------------------------------------------------------------------------
local layouts: { [string]: (add: (Spot) -> ()) -> () } = {}

local function shelf(level: number, x: number): Vector3
	return Vector3.new(x, SHELVES[level], SHELF_Z)
end

local function counter(x: number): Vector3
	return COUNTER + Vector3.new(x, 0, 0)
end

local function room(width: number): Vector3
	return Vector3.new(width, SHELF_ROOM.Y, SHELF_ROOM.Z)
end

-- Every crate in the catalog, and some of what comes out of them.
layouts.decor = function(add)
	local slots = {}
	for level = 2, 1, -1 do
		for _, x in { 5.2, 2.6, -2.6, -5.2 } do
			table.insert(slots, shelf(level, x))
		end
	end
	for i, crate in Catalog.CRATES do
		if slots[i] then
			add({ kind = "crate", id = crate.id, at = slots[i], box = room(1.5) })
		end
	end
	for i, id in { "deco_flowerpot", "deco_gnome", "deco_birdbath", "deco_mushroom_ring", "deco_barrel", "deco_beehives" } do
		add({ kind = "item", id = id, at = shelf(3, 5.4 - (i - 1) * 2.16), box = Vector3.new(1.7, 1.15, SHELF_ROOM.Z) })
	end
	add({ kind = "item", id = "deco_flowerpot", at = counter(4.7), box = Vector3.new(1.3, 1, 1.3) })
	add({ kind = "item", id = "deco_gnome", at = counter(-4.7), box = Vector3.new(1.3, 1.1, 1.3), yaw = -12 })
	add({ kind = "crate", id = "crate_garden", at = Vector3.new(6.7, 0, -5.4), box = Vector3.one * 2, yaw = 12, solid = true })
	add({ kind = "crate", id = "crate_whimsy", at = Vector3.new(-6.7, 0, -5.4), box = Vector3.one * 2, yaw = -12, solid = true })
end

-- One piece of each fence, cheapest at the bottom.
layouts.fences = function(add)
	for tier = 1, 4 do
		local x = if tier % 2 == 1 then 3.5 else -3.5
		add({ kind = "fence", id = "fence_t" .. tier, at = shelf(math.ceil(tier / 2), x), box = Vector3.new(4.2, 1.5, 1) })
	end
	-- The tall ones come out narrow.
	for i, x in { 5, 2.5, 0, -2.5, -5 } do
		add({ kind = "fence", id = "fence_t" .. i + 4, at = shelf(3, x), box = Vector3.new(2.3, 1.3, 1) })
	end
	add({ kind = "fence", id = "fence_t1", at = counter(4.5), box = Vector3.new(2.4, 0.9, 1) })
	add({ kind = "fence", id = "fence_t2", at = counter(-4.5), box = Vector3.new(2.4, 0.9, 1) })
	add({ kind = "fence", id = "fence_t3", at = Vector3.new(6.4, 0, -5.2), box = Vector3.new(3.2, 2.4, 2), yaw = 12, solid = true })
	add({ kind = "fence", id = "fence_t4", at = Vector3.new(-6.4, 0, -5.2), box = Vector3.new(3.2, 2.4, 2), yaw = -12, solid = true })
end

layouts.water = function(add)
	for i, trough in Water.TROUGHS do
		local x = if i % 2 == 1 then 3.6 else -3.6
		add({ kind = "item", id = trough.id, at = shelf(math.ceil(i / 2), x), box = Vector3.new(3.9, 1.3, 1.5), filled = true })
	end
	-- The golden bucket and the five above it: there is no room for all nine that are for sale.
	for i, x in { 5.5, 4.3, 3.1, -3.1, -4.3, -5.5 } do
		add({ kind = "gear", id = "bucket", tier = i + 4, at = counter(x), box = Vector3.one * 1.1 })
	end
	add({ kind = "item", id = "trough_plastic", at = Vector3.new(6.3, 0, -5.5), box = Vector3.new(3.4, 2, 2), yaw = 10, solid = true, filled = true })
	add({ kind = "item", id = "trough_wooden", at = Vector3.new(-6.3, 0, -5.5), box = Vector3.new(3.4, 2, 2), yaw = -10, solid = true, filled = true })
end

-- The nine feeds in the middle, the six troughs above and below.
layouts.feed = function(add)
	-- Five on one side and four on the other: the shopkeeper's hat hides the middle.
	local across = { 5.75, 4.81, 3.87, 2.93, 1.99, -2.6, -3.65, -4.7, -5.75 }
	for i, bag in Feed.BAGS do
		add({ kind = "item", id = bag.id, at = shelf(2, across[i]), box = room(0.92) })
	end
	for i, trough in Feed.TROUGHS do
		local at = if i <= 2 then shelf(1, if i == 1 then 3.6 else -3.6) else shelf(3, 4.8 - (i - 3) * 3.2)
		add({ kind = "item", id = trough.id, at = at, box = Vector3.new(if i <= 2 then 3.4 else 2.9, 1.15, 1.4), filled = true })
	end
	add({ kind = "item", id = Feed.BAGS[1].id, at = counter(4.7), box = Vector3.new(1.2, 1.2, 1.2), yaw = 10 })
	add({ kind = "item", id = Feed.BAGS[2].id, at = counter(-4.7), box = Vector3.new(1.2, 1.2, 1.2), yaw = -10 })
	for i, spot in { Vector3.new(5.7, 0, -5.4), Vector3.new(7.4, 0, -5.2), Vector3.new(-5.7, 0, -5.4), Vector3.new(-7.4, 0, -5.2) } do
		add({ kind = "item", id = Feed.BAGS[i].id, at = spot, box = Vector3.one * 2.3, yaw = if spot.X > 0 then 12 else -12, solid = true })
	end
end

-- The first six lassos on their pegs and boots at the bottom, and the boots above those between them.
layouts.training = function(add)
	for tier, x in { 5.2, 3.1, 1.05, -1.05, -3.1, -5.2 } do
		add({ kind = "gear", id = "lasso", tier = tier, at = Vector3.new(x, 7.02, 3.1), box = Vector3.one * 1.5 })
	end
	for i, x in { 5, 2.8, -2.8, -5 } do
		add({ kind = "gear", id = "boots", tier = i + 6, at = shelf(2, x), box = room(1.4) })
	end
	for tier, x in { 5.4, 3.75, 2.1, -2.1, -3.75, -5.4 } do
		add({ kind = "gear", id = "boots", tier = tier, at = shelf(1, x), box = Vector3.new(1.25, 1.35, SHELF_ROOM.Z) })
	end
	add({ kind = "gear", id = "boots", tier = 4, at = counter(4.7), box = Vector3.one * 1.4, yaw = 8 })
	add({ kind = "gear", id = "boots", tier = 11, at = counter(-4.7), box = Vector3.one * 1.4, yaw = -8 })
	add({ kind = "gear", id = "lasso", tier = 2, at = Vector3.new(6.9, 1.09, -5.4), box = Vector3.one * 1.5, yaw = -10 }) -- on the hay bale
end

function StallGoods.layout(shopId: string): { Spot }
	local spots: { Spot } = {}
	local layout = layouts[shopId]
	if layout then
		layout(function(spot)
			table.insert(spots, spot)
		end)
	end
	return spots
end

-------------------------------------------------------------------------------
-- Building
-------------------------------------------------------------------------------
local HALF_TURN = CFrame.Angles(0, math.pi, 0)

-- Feed bags are separate files, which Studio turns round on import: the tear strip's tab
-- sticks out at +X when the label is at +Z.
local function bagTurn(model: Model): CFrame
	local bag, top = model:FindFirstChild("Bag", true), model:FindFirstChild("Top", true)
	if bag and top and bag:IsA("BasePart") and top:IsA("BasePart") and top.Position.X < bag.Position.X - 0.01 then
		return CFrame.identity
	end
	return HALF_TURN
end

local function water(model: Model, trough: Water.Trough)
	local basin = trough.basin
	local y = basin.floorY + (basin.fullY - basin.floorY) * 0.85
	local size = basin.floor:Lerp(basin.full, 0.85)
	local at = model:GetPivot() * CFrame.new(0, y, 0)
	local function sheet(length: number, name: string)
		return { Name = name, Size = Vector3.new(length, 0.06, size.Y), CFrame = at, Material = Enum.Material.Glass, Color = Color3.fromRGB(150, 214, 220), Transparency = 0.35, decor = true, Parent = model }
	end
	if basin.round then
		-- Round ends: a sheet between them and a disc at each.
		Build.part(sheet(size.X - size.Y, "Water"))
		for _, s in { -1, 1 } do
			Build.cylinder({ Name = "Water", Height = 0.05, Diameter = size.Y, CFrame = at * CFrame.new(s * (size.X - size.Y) / 2, 0, 0), Material = Enum.Material.Glass, Color = Color3.fromRGB(150, 214, 220), Transparency = 0.35, decor = true, Parent = model })
		end
	else
		Build.part(sheet(size.X, "Water"))
	end
end

-- The model for a spot at its full size, its bottom at the origin and its front at -Z.
local function make(spot: Spot): (Model, Vector3)
	if spot.kind == "fence" then
		local height = ((Catalog.get(spot.id) :: any).stats :: any).height
		-- As long as fills the box once it is shrunk to the box's height.
		local length = math.min(spot.box.X / spot.box.Y * height, Catalog.FENCE_SECTION_LENGTH * 1.5) - 1.2
		return Models.buildFence(spot.id, length), Vector3.new(length + 1.2, height, 1.2)
	elseif spot.kind == "crate" then
		return Models.buildCrate(spot.id), Vector3.one * 4
	elseif spot.kind == "gear" then
		local model = Gear.build(spot.id, spot.tier or 1)
		local cf, size = model:GetBoundingBox()
		model.PrimaryPart = nil
		model.WorldPivot = CFrame.new(cf.Position - Vector3.yAxis * size.Y / 2) * HALF_TURN
		return model, size
	end
	local model = Models.build(spot.id)
	local size = (Catalog.get(spot.id) :: any).size
	local feedTrough = Feed.TROUGHS_BY_ID[spot.id]
	if spot.filled and feedTrough then
		local index = table.find(Feed.TROUGHS, feedTrough) or 1
		FeedBag.showPile(model, feedTrough, { [Feed.BAGS[index].id] = feedTrough.capacity })
	elseif spot.filled and Water.TROUGHS_BY_ID[spot.id] then
		water(model, Water.TROUGHS_BY_ID[spot.id])
	elseif Feed.BAGS_BY_ID[spot.id] then
		local root = model.PrimaryPart :: BasePart
		root.PivotOffset *= bagTurn(model)
	end
	return model, size
end

local function place(spot: Spot, origin: CFrame, folder: Instance)
	local model, size = make(spot)
	local fit = spot.box / size
	model:ScaleTo(model:GetScale() * math.min(fit.X, fit.Y, fit.Z))
	model:PivotTo(origin * CFrame.new(spot.at) * CFrame.Angles(0, math.rad(spot.yaw or 0), 0))
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide = d.CanCollide and spot.solid == true
			d.CanTouch = false
			d.CanQuery = false
		elseif d:IsA("Light") or d:IsA("ParticleEmitter") then
			d:Destroy() -- made for the full size
		end
	end
	model.Name = "Goods_" .. spot.id
	model.Parent = folder
end

-- The middle of a stall on the ground, looking at the customers. The sign hangs at the front.
local function originOf(stall: Model, shopId: string): CFrame?
	local frame, sign = stall:FindFirstChild("Frame", true), stall:FindFirstChild("Sign", true)
	if not (frame and sign and frame:IsA("BasePart") and sign:IsA("BasePart")) then
		return nil
	end
	local toFront = (sign.Position - frame.Position) * Vector3.new(1, 0, 1)
	if toFront.Magnitude < 0.5 then
		return nil
	end
	local cf, size = stall:GetBoundingBox()
	local ground = Vector3.new(frame.Position.X, cf.Position.Y - size.Y / 2, frame.Position.Z)
	return CFrame.lookAt(ground, ground + toFront) * CFrame.new(0, 0, -(FRAME_Z[shopId] or 0))
end

function StallGoods.dress(stall: Model, npc: Model?, shopId: string)
	if not stall:GetAttribute("FromAsset") then
		return -- built from parts, wares and all
	end
	local old = stall:FindFirstChild(FOLDER)
	if old then
		old:Destroy()
	end
	local origin = originOf(stall, shopId)
	if not origin then
		return
	end
	for _, name in REMOVE[shopId] or REMOVE_OTHERS do
		local part = stall:FindFirstChild(name, true)
		if part then
			part:Destroy()
		end
	end
	local folder = Build.folder(FOLDER, nil)
	for _, spot in StallGoods.layout(shopId) do
		local ok, err = pcall(place, spot, origin, folder)
		if not ok then
			warn("[Farmerville] couldn't put", spot.id, "on the", shopId, "stall:", err)
		end
	end
	folder.Parent = stall

	-- Only the imported figures: their HumanoidRootPart is 3 studs above their feet.
	local root = npc and npc.PrimaryPart
	if npc and root and shopId ~= "training" and not npc:FindFirstChildOfClass("Humanoid") then
		local at = (origin * CFrame.new(KEEPER + Vector3.new(0, 3, 0))).Position
		npc:PivotTo(npc:GetPivot() + (at - root.Position))
	end
end

function StallGoods.ensure()
	local world = Workspace:FindFirstChild("World")
	local market = (world and world:FindFirstChild("Market")) or Workspace:FindFirstChild("Market")
	local stalls, npcs = market and market:FindFirstChild("Stalls"), market and market:FindFirstChild("NPCs")
	if not stalls then
		return
	end
	-- By shop, not by name: a shopkeeper may have had another name when the market was baked.
	local keepers: { [string]: Model } = {}
	for _, npc in if npcs then npcs:GetChildren() else {} do
		local id = npc:GetAttribute("ShopId")
		if id and npc:IsA("Model") then
			keepers[id] = npc
		end
	end
	for _, shop in Shops do
		local stall = stalls:FindFirstChild("Stall_" .. shop.id)
		if stall and stall:IsA("Model") then
			StallGoods.dress(stall, keepers[shop.id], shop.id)
		end
	end
end

return StallGoods
