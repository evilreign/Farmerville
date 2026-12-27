-- Placing and moving things at the barn, with the real server code (PlotService).
--   lune run tests/barn_walls/server.luau
-- Nothing goes through the barn, whatever a client asks for, and what already does on an
-- older farm stays there until its owner moves or stores it.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Stands for anything the server needs that these checks don't.
local anything: any
anything = setmetatable({}, {
	__index = function()
		return anything
	end,
	__call = function()
		return anything
	end,
})

-- The shared modules are real, except what builds models; a path stands for a ModuleScript.
local function isReal(path: string): boolean
	if string.match(path, "^src/shared/Models") or string.match(path, "^src/shared/Util/") then
		return false
	end
	return string.match(path, "^src/shared/") ~= nil or string.match(path, "PlotService$") ~= nil
end
local function same(value)
	return value
end
-- A model is only where it stands.
local function newModel(id: string)
	local at = roblox.CFrame.new()
	return setmetatable({
		id = id,
		PivotTo = function(_, cf)
			at = cf
		end,
		GetPivot = function()
			return at
		end,
	}, { __index = anything })
end
local uids = 0
local handlers: { [string]: (any, any) -> any } = {}
local loaded: { [string]: any } = {
	["src/server/Services/Net"] = setmetatable({
		check = { string = same, cframe = same, vector3 = same },
		register = function(action, handler)
			handlers[action] = handler
		end,
		fail = function(message)
			return { ok = false, error = message }
		end,
	}, { __index = anything }),
	["src/shared/Models"] = setmetatable({ build = newModel }, { __index = anything }),
}
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "FindFirstChild" then
				return function() end
			end
			return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
		end,
	})
end
-- The plots are the server's own; these checks put a farm on one.
local function source(path: string): string
	local text = fs.readFile(path .. ".luau")
	if string.match(path, "PlotService$") then
		text = string.gsub(text, "return PlotService%s*$", "PlotService._plotOf = plotOf\nreturn PlotService\n")
	end
	return text
end
local function load(path: string): any
	if loaded[path] == nil then
		if not isReal(path) then
			return anything
		end
		loaded[path] = luau.load(source(path), {
			debugName = path,
			environment = {
				game = { GetService = function(_, name)
					if name == "HttpService" then
						return { GenerateGUID = function()
							uids += 1
							return "uid" .. uids
						end }
					end
					return if name == "ReplicatedStorage" then { Shared = node("src/shared") } else anything
				end },
				script = node(path),
				require = function(n)
					return load(n.path)
				end,
				warn = function(...)
					check("no warnings", false, table.concat({ ... }, " "))
				end,
				Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame, Color3 = roblox.Color3,
				Enum = roblox.Enum, Instance = { new = function()
					return anything
				end },
				Random = anything, RaycastParams = anything, OverlapParams = anything, workspace = anything, task = anything, Font = anything,
			},
		})()
	end
	return loaded[path]
end

local Progression = load("src/shared/Config/Progression")
local PlotService = load("src/server/Services/PlotService")
local CFrame, Vector3 = roblox.CFrame, roblox.Vector3
local HOME = CFrame.new(100, 5, -40) * CFrame.Angles(0, math.pi / 2, 0)
local BARN = { x = 0, z = 40, yaw = 0 }
local TIER = Progression.BARN_TIERS[3]
local LEFT = -(TIER.width + TIER.penDepth) / 2 -- the outside of the left wall
local BLOCKED = "The barn is in the way."

local function farm(items: { any })
	local player = {}
	local state = {
		info = { id = 1, cframe = HOME },
		model = anything, land = anything, locked = anything, items = anything, owner = player,
		data = { landTier = #Progression.LAND_TIERS, barnTier = 3, barn = table.clone(BARN), items = items, inventory = { fence_t1 = 100, deco_gnome = 5, trough_wooden = 5, path_brick = 5, land_tree_pine = 5 } },
		records = {}, models = {}, visualTier = 1,
	}
	for _, rec in items do
		state.records[rec.uid] = rec
		state.models[rec.uid] = newModel(rec.id)
	end
	PlotService._plotOf[player] = state
	return player, state
end
local function at(x: number, z: number, y: number?)
	return HOME * CFrame.new(x, y or 0, z)
end
local player, state = farm({})
local function place(id: string, x: number, z: number, y: number?): any
	return handlers.Place(player, { itemId = id, cframe = at(x, z, y) })
end
local function fence(ax: number, az: number, bx: number, bz: number): any
	return handlers.PlaceFence(player, { itemId = "fence_t1", a = at(ax, az).Position, b = at(bx, bz).Position })
end
local function refused(result: any): boolean
	return not result.ok and result.error == BLOCKED
end

for _, id in { "deco_gnome", "trough_wooden", "land_tree_pine" } do
	check(id .. " can't stand in a wall", refused(place(id, LEFT, 40)))
end
check("nothing was taken for it", state.data.inventory.deco_gnome == 5 and #state.data.items == 0)
check("a trough can stand in the barn", place("trough_wooden", LEFT + TIER.width / 2, 40).ok)
check("a pine can't", refused(place("land_tree_pine", LEFT + TIER.width / 2, 40)))
check("a path can lie half in the barn", place("path_brick", LEFT, 40).ok)
check("a fence can't go through the barn", refused(fence(LEFT - 16, 40, LEFT + TIER.width + 16, 40)))
check("nor in through the front door", refused(fence(LEFT + TIER.width / 2, 40 - TIER.depth / 2 - 10, LEFT + TIER.width / 2, 40)))
check("no sections were used", state.data.inventory.fence_t1 == 100)
local ends = fence(LEFT - 16, 40, LEFT - 0.4, 40)
check("it can end at the wall", ends.ok and math.abs(state.records[ends.uids[2]].x + 4 - LEFT) < 1e-6, ends.error)
check("a fence can stand in the barn from wall to wall", fence(LEFT + 1, 45, LEFT + TIER.width - 1, 45).ok)
local gnome = place("deco_gnome", LEFT - 10, 30)
check("a thing can't be moved into a wall", refused(handlers.Move(player, { uid = gnome.uid, cframe = at(LEFT, 30) })))
check("nor a section of fence", refused(handlers.Move(player, { uid = ends.uids[1], cframe = at(LEFT, 30) })))
check("beside the wall is fine", handlers.Move(player, { uid = gnome.uid, cframe = at(LEFT - 3, 30) }).ok)

-- A farm from before.
player, state = farm({
	{ uid = "old", id = "fence_t1", x = LEFT, y = 0, z = 40, yaw = 0, len = 8 },
	{ uid = "tree", id = "land_tree_pine", x = LEFT, y = 0, z = 30, yaw = 0 },
})
check("other things can still be placed there", place("deco_gnome", LEFT - 20, 40).ok and state.records.old.x == LEFT and state.records.tree.x == LEFT)
check("what goes through the barn can be moved away", handlers.Move(player, { uid = "old", cframe = at(LEFT - 20, 20) }).ok and state.records.old.x < LEFT - 19)
check("and stored", handlers.Store(player, { uid = "tree" }).ok and state.records.tree == nil)
if failed > 0 then
	error(failed .. " failed")
end
print("all good")
