-- The loft goes over the barn's porch, and all of it is in the barn: for the troughs that may
-- stand there and for the animals. The porch itself, on the ground, is outside.
--   lune run tests/loft_trough/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

-- Stands for the services that some of the modules look at.
local anything: any
anything = setmetatable({}, {
	__index = function()
		return anything
	end,
	__call = function()
		return anything
	end,
	__iter = function()
		return function() end
	end,
})
-- The real modules; a path stands for a ModuleScript.
local loaded: { [string]: any } = {}
local function node(path: string): any
	return setmetatable({ path = path }, { __index = function(_, key)
		if key == "FindFirstChild" then
			return function() end
		end
		return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
	end })
end
local function load(path: string): any
	if loaded[path] == nil then
		local file = if fs.isFile(path .. ".luau") then path .. ".luau" else path .. "/init.luau"
		loaded[path] = luau.load(fs.readFile(file), {
			debugName = path,
			environment = {
				Vector2 = roblox.Vector2, Vector3 = roblox.Vector3, Color3 = roblox.Color3, CFrame = roblox.CFrame, Enum = roblox.Enum,
				game = anything,
				RaycastParams = anything, OverlapParams = anything, workspace = anything, task = anything,
				script = node(path),
				require = function(module)
					return load(module.path)
				end,
			},
		})()
	end
	return loaded[path]
end

local Progression = load("src/shared/Config/Progression")
local BarnPen = load("src/shared/BarnPen")
local BarnWalls = load("src/shared/BarnWalls")
local FarmPens = load("src/shared/FarmPens")
local PenWalk = load("src/shared/PenWalk")
local Water = load("src/shared/Config/Water")
local Vector2 = roblox.Vector2

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

for _, tier in Progression.BARN_TIERS do
	local barn = { x = 12, z = -7, yaw = 0 }
	local farm = FarmPens.build({}, barn, tier)
	local stood, outside = 0, nil
	for x = 0.5 - tier.width / 2, tier.width / 2 do
		for z = 0.5 - tier.depth / 2, tier.depth / 2 do
			local p = BarnPen.fromBuilding(barn, tier, Vector2.new(x, z))
			for _, trough in Water.TROUGHS do
				for _, yaw in { 0, math.pi / 2 } do
					if not BarnWalls.blocks(barn, tier, { id = trough.id, x = p.X, y = tier.groundHeight, z = p.Y, yaw = yaw }) then
						stood += 1
						local pen = FarmPens.at(farm, p.X, p.Y, true)
						if not pen or pen.key ~= BarnPen.KEY or not pen.inside then
							outside = string.format("%s at %.1f, %.1f", trough.id, x, z)
						end
					end
				end
			end
		end
	end
	check(tier.name .. ": every trough on the loft is in the barn", stood > 1000 and outside == nil, outside or stood .. " places")

	-- Just inside the front wall, over the front door.
	local front = BarnPen.fromBuilding(barn, tier, Vector2.new(0, 3 - tier.depth / 2))
	local porch = tier.tier >= 9
	check("  over the front door there is loft for animals", BarnPen.upperContains(barn, tier, front.X, front.Y) and PenWalk.wallDistance(BarnPen.upperEdges(barn, tier), front) > 1.9)
	check("  and on the ground there it is " .. (if porch then "the porch, outside" else "the barn"), (FarmPens.at(farm, front.X, front.Y) == nil) == porch)
	local beyond = BarnPen.fromBuilding(barn, tier, Vector2.new(0, -3 - tier.depth / 2))
	check("  in front of the barn nothing is inside, however high", FarmPens.at(farm, beyond.X, beyond.Y, true) == nil)
end

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
