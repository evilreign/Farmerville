-- What was changed by hand in the world comes back after a bake (src/server/MapEdits.luau).
--   lune run tests/map_edits/check.luau
-- Builds the real scenery and village of the farm world twice, with stand-ins for the imported
-- models. In between, things are changed as somebody would in Studio.
local fs = require("@lune/fs")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local T = require("../village_props/world")
local Instance, CFrame, Vector3 = T.Instance, T.CFrame, T.Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

-- The services MapEdits needs -------------------------------------------------------------
local storage = Instance.new("Folder")
local guid = 0
local services = {
	ServerStorage = storage,
	CollectionService = { GetTags = function(_, inst)
		return inst:GetTags()
	end, GetTagged = function()
		return {}
	end },
	HttpService = {
		JSONEncode = function(_, value)
			return serde.encode("json", value)
		end,
		JSONDecode = function(_, text)
			return serde.decode("json", text)
		end,
		GenerateGUID = function()
			guid += 1
			return "guid" .. guid
		end,
	},
}
local getService = T.env.game.GetService
T.env.game.GetService = function(self, name)
	return services[name] or getService(self, name)
end

for _, name in { "Props", "Buildings", "Flowers", "Trees", "Bushes", "Rocks", "Lamps", "Grass" } do
	local into = T.category(name)
	for _, file in fs.readDir("assets/" .. name) do
		if string.match(file, "%.glb$") and (not string.match(file, "^FarmPack_") or file == "FarmPack_PortalSign.glb") then
			for model, parts in T.readGlb("assets/" .. name .. "/" .. file) do
				T.template(into, model, parts)
			end
		end
	end
end
local MapEdits = T.load(T.node("src/server/MapEdits"))
local Nature, Village = T.load(T.node("src/server/World/Nature")), T.load(T.node("src/server/World/Village"))
local PortalSign = T.load(T.node("src/server/World/PortalSign"))
local Assets = T.load(T.replicated.Shared.Util.Assets)
local function worldAt(at: any): number
	return if at.X > 7500 then 2 elseif at.X > 2500 then 1 else 0
end

-- The first two are really built, to see that they come out the same; then copies save time.
local builds, spare = 0, nil :: any
local function build(): any
	builds += 1
	if builds > 2 then
		local copy = spare:Clone()
		copy.Parent = T.place
		return copy
	end
	local world = Instance.new("Folder")
	world.Name, world.Parent = "World", T.place
	Nature.build(world)
	Village.build(world)
	spare = world:Clone()
	return world
end
local function bake(old: any?): (any, any)
	if old then
		MapEdits.adopt(old, worldAt)
		MapEdits.capture(old)
		old:Destroy()
	end
	local world = build()
	MapEdits.remember(world)
	return world, MapEdits.apply(world)
end
-- Every thing in the world as a line of text, to compare two worlds with.
local function picture(world: any): { [string]: number }
	local out = {}
	local function walk(folder: any, path: string)
		for _, c in folder:GetChildren() do
			if c:IsA("Folder") then
				walk(c, path .. "/" .. c.Name)
			else
				local sizes = 0
				for _, p in T.partsOf(c) do
					sizes += p.Size.Magnitude + p.Color.R
				end
				local n = { T.getPivot(c):GetComponents() }
				for i, v in n do
					n[i] = string.format("%.1f", v + 0.0213) :: any
				end
				local key = string.format("%s/%s %s %.1f", path, c.Name, table.concat(n :: any, " "), sizes)
				out[key] = (out[key] or 0) + 1
			end
		end
	end
	walk(world, "")
	return out
end
local function difference(a: any, b: any): (number, string)
	local n, first = 0, ""
	for _, pair in { { a, b }, { b, a } } do
		for key, count in pair[1] do
			if pair[2][key] ~= count then
				n += 1
				first = if first == "" then key else first
			end
		end
	end
	return n, first
end
local function size(t: any): number
	local n = 0
	for _, count in t do
		n += count
	end
	return n
end
local function firstAsset(folder: any, nth: number): any
	local n = 0
	for _, m in folder:GetChildren() do
		n += if m:IsA("Model") then 1 else 0
		if n == nth then
			return m
		end
	end
	error("no model in " .. folder.Name)
end

-- Nothing changed ---------------------------------------------------------------------------
local world = bake()
local clean = picture(world)
print(string.format("      %d things in the world", size(clean)))
local s = MapEdits.capture(world)
check("nothing changed: nothing noted", s and s.moved + s.gone + s.kept + #s.needed == 0, s and MapEdits.describe(s))
world = bake(world)
check("and a bake gives the same world", difference(picture(world), clean) == 0, select(2, difference(picture(world), clean)))

-- Changes by hand -----------------------------------------------------------------------------
local nature, village = world.Nature, world.Village
firstAsset(nature.Trees, 5):PivotTo(CFrame.new(40, 3, 60) * CFrame.Angles(0, 1.1, 0)) -- moved and turned
firstAsset(village.Buildings, 2):PivotTo(T.getPivot(firstAsset(village.Buildings, 2)) * CFrame.Angles(0, 0.4, 0)) -- only turned
local deleted = T.getPivot(firstAsset(nature.Trees, 9)).Position
firstAsset(nature.Trees, 9):Destroy()
for _ = 1, 30 do
	firstAsset(nature.Flowers, 12):Destroy() -- neighbours with the same name
end
local twin = firstAsset(nature.Bushes, 3):Clone() -- Ctrl+D, then dragged away
twin.Parent = nature.Bushes
twin:PivotTo(CFrame.new(-30, 1, 55))
local both = firstAsset(nature.Bushes, 7) -- and one where the first one was moved as well
local copy = both:Clone()
copy.Parent = nature.Bushes
copy:PivotTo(CFrame.new(-34, 1, 58))
both:PivotTo(CFrame.new(-38, 1, 58))
firstAsset(nature.Rocks, 4):ScaleTo(2.5)
for _, p in T.partsOf(firstAsset(village.Buildings, 4)) do
	p.Color = roblox.Color3.fromRGB(10, 200, 90)
end
local group = Instance.new("Model") -- Ctrl+G
group.Name = "MyGroup"
group.Parent = nature.Trees
firstAsset(nature.Trees, 11).Parent = group
local toolbox = Instance.new("Model")
toolbox.Name = "Barrel" -- not one of ours, though it has the name
local part = Instance.new("Part")
part.Size, part.CFrame, part.Anchored, part.Parent = Vector3.new(3, 3, 3), CFrame.new(20, 1.5, 70), false, toolbox
toolbox.Parent = village.Props
local own = Instance.new("Folder")
own.Name, own.Parent = "My things", world
local inOwn = firstAsset(nature.Rocks, 8)
inOwn.Parent = own
local pasted = nature.Trees:GetChildren()[20]:Clone() -- Ctrl+V: lands in Workspace
pasted.Parent = T.place
pasted:PivotTo(CFrame.new(5040, 2, -300))
Assets.prepareTemplates() -- marks the models in Assets
local raw = T.assets.Trees:GetChildren()[1]:Clone() -- straight from Assets
raw.Parent = T.place
raw:PivotTo(CFrame.new(60, 4, 80))
check("a pasted tree and one from Assets go into the world", MapEdits.adopt(world, worldAt) == 2 and pasted.Parent == world.World1.Props and raw.Parent == village.Props)
local import = Instance.new("Model") -- a new import, which sortAssets has to find
import.Name, import.Parent = "Tree_New", T.place
check("a new import stays for sortAssets", MapEdits.adopt(world, worldAt) == 0 and import.Parent == T.place)
import:Destroy()

s = MapEdits.capture(world)
print("      " .. MapEdits.describe(s))
check("all of it is noted", s.moved == 4 and s.gone == 34 and s.kept == 8 and #s.needed == 0, MapEdits.describe(s))
local mine = picture(world)
check("  and the world itself is as it was", size(mine) == size(picture(world)))
world = bake(world)
check("after a bake the map is mine", difference(picture(world), mine) == 0, string.format("%d: %s", difference(picture(world), mine)))
check("  the toolbox model is fixed in place", world.Village.Props:FindFirstChild("Barrel") ~= nil and (function()
	for _, m in world.Village.Props:GetChildren() do
		if m.Name == "Barrel" and m:GetAttribute("FV_Hand") and not T.partsOf(m)[1].Anchored then
			return false
		end
	end
	return true
end)())
world = bake(world)
world = bake(world)
check("and after two more", difference(picture(world), mine) == 0, string.format("%d: %s", difference(picture(world), mine)))

-- More changes on top, one of them back ---------------------------------------------------------
for _, m in world.Nature.Bushes:GetChildren() do
	if (T.getPivot(m).Position - Vector3.new(-30, 1, 55)).Magnitude < 0.1 then
		m:Destroy() -- the copy from before
	end
end
firstAsset(world.Village.Props, 3):PivotTo(CFrame.new(12, 2, 90))
mine = picture(world)
world = bake(world)
check("later changes, also to things that were added", difference(picture(world), mine) == 0, string.format("%d: %s", difference(picture(world), mine)))

-- What the game needs ------------------------------------------------------------------------------
local gates = world.Village.Gates
local gate = firstAsset(gates, 1)
local gateName, gateAt = gate.Name, CFrame.new(T.getPivot(gate).Position) * CFrame.Angles(0, 2, 0)
gate:PivotTo(gateAt)
local lost = firstAsset(gates, 2).Name
firstAsset(gates, 2):Destroy()
s = MapEdits.capture(world)
check("a deleted farm gate is named", #s.needed == 1 and s.needed[1] == lost, MapEdits.describe(s))
world = bake(world)
check("  and back after the bake, a turned one stays turned", world.Village.Gates:FindFirstChild(lost) ~= nil and (T.getPivot(world.Village.Gates[gateName]).LookVector - gateAt.LookVector).Magnitude < 0.01)

-- sortAssets: new models for what is in the world already ---------------------------------------------
PortalSign.ensure(world)
MapEdits.remember(world)
mine = picture(world)
local signs = world.Village.Signposts
local sign = signs:FindFirstChild("PortalSign_" .. T.load(T.replicated.Shared.Config.WorldLayout).PORTAL_SIGNS[1].name)
check("there is a sign to the portal", sign ~= nil)
if sign then
	local name = sign.Name
	sign:Destroy()
	local hut = firstAsset(world.Village.Buildings, 1)
	hut:PivotTo(CFrame.new(77, 3, 77))
	local other = firstAsset(world.Village.Buildings, 3)
	local otherAt = T.getPivot(other)
	MapEdits.around(world, function()
		PortalSign.ensure(world)
		for _, m in { hut, other } do
			m:PivotTo(T.getPivot(m) * CFrame.new(0, 0.5, 0)) -- the new model stands half a stud higher
			m:ScaleTo(1.2)
		end
		return 1
	end)
	check("sortAssets doesn't bring a deleted sign back", signs:FindFirstChild(name) == nil)
	s = MapEdits.capture(world)
	check("  nor takes its own changes for handwork", s.moved == 1 and s.kept == 0 and s.gone == 1, MapEdits.describe(s))
	check("  and the house that was not moved still counts as the code's", (T.getPivot(other).Position - otherAt.Position).Magnitude < 1.5, T.getPivot(other).Position - otherAt.Position)
end

-- Handwork from before the list -------------------------------------------------------------------------
local old = firstAsset(world.Village.Gates, 3)
local oldName = old.Name
local middle = CFrame.new(T.getPivot(old).Position)
for _, p in T.partsOf(old) do -- turned round its middle, with its pivot left behind
	p.CFrame = middle * CFrame.Angles(0, math.pi, 0) * middle:Inverse() * p.CFrame
end
MapEdits.remember(world)
s = MapEdits.capture(world)
local wasAt = T.partsOf(old)[2].CFrame
check("handwork from before the list isn't known", s.kept == 0)
check("  until it is named", MapEdits.keepAsIs(world, "Village/Gates/" .. oldName) == 1)
world = bake(world)
world = bake(world)
local same = 0
for _, g in world.Village.Gates:GetChildren() do
	same += if g.Name == oldName then 1 else 0
end
check("  then it stays, once, exactly as it was", same == 1 and (T.partsOf(world.Village.Gates[oldName])[2].CFrame.Position - wasAt.Position).Magnitude < 0.01)

world.Village.Gates[oldName]:Destroy()
world = bake(world)
check("  and when that is deleted, the code's own is back", world.Village.Gates:FindFirstChild(oldName) ~= nil)

-- Code that builds less for once, and then again ------------------------------------------------------
firstAsset(world.Nature.Trees, 6):PivotTo(CFrame.new(41, 2, 61))
firstAsset(world.Nature.Trees, 14):Destroy()
world, s = bake(world)
local usual = s.waiting
mine = picture(world)
MapEdits.capture(world)
world:Destroy()
world = build()
world.Nature:Destroy()
MapEdits.remember(world)
s = MapEdits.apply(world)
check("changes wait while the scenery isn't built", s.waiting == usual + 2, s.waiting)
MapEdits.capture(world)
world:Destroy()
world = build()
MapEdits.remember(world)
s = MapEdits.apply(world)
check("  and come back with it", s.waiting == usual and difference(picture(world), mine) == 0, string.format("%d: %s", difference(picture(world), mine)))

-- Start over ---------------------------------------------------------------------------------------------
MapEdits.forget()
check("forgotten: this world has no list any more", MapEdits.capture(world) == nil)
world = bake(world)
check("  and the next bake is as the code has it", difference(picture(world), clean) == 0, string.format("%d: %s", difference(picture(world), clean)))

-- The commands themselves, with the scenery and the village only ------------------------------------------
world:Destroy()
T.stubs.Training = { clearBlades = function() end } -- paints terrain, which there is none of here
local WorldBuilder = T.load(T.node("src/server/WorldBuilder"))
WorldBuilder.ORDER = { "Nature", "Village" }
world = WorldBuilder.bake()
local tree, bush = firstAsset(world.Nature.Trees, 5), firstAsset(world.Nature.Bushes, 2)
tree:PivotTo(CFrame.new(40, 3, 60))
bush:Destroy()
mine = picture(world)
WorldBuilder.sortAssets()
check("sortAssets() leaves my map alone", difference(picture(world), mine) == 0, string.format("%d: %s", difference(picture(world), mine)))
world = WorldBuilder.bake()
check("bake() gives my map", difference(picture(world), mine) == 0, string.format("%d: %s", difference(picture(world), mine)))
WorldBuilder.clear()
world = WorldBuilder.bake()
check("  also after clear()", difference(picture(world), mine) == 0, string.format("%d: %s", difference(picture(world), mine)))

if failed > 0 then
	error(failed .. " failed")
end
print("all fine")
