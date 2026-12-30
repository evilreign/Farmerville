-- What a server in a world's own place takes out of the baked world (WorldBuilder.keepOwnWorlds).
--   lune run tests/places/worlds.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Instance, CFrame, Vector3 = roblox.Instance, roblox.CFrame, roblox.Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
-- Lune's own CFrame.lookAt looks the other way.
local Frames = setmetatable({ lookAt = function(at: any, to: any): any
	local way = to - at
	return CFrame.new(at) * CFrame.Angles(0, math.atan2(-way.X, -way.Z), 0)
end }, { __index = CFrame })

local function server(placeId: number, split: boolean): (any, any, any)
	local workspace = Instance.new("Folder")
	local loaded: { [string]: any } = {}
	local run
	local function node(path: string): any
		return setmetatable({ path = path }, { __index = function(_, key)
			if key == "WaitForChild" or key == "FindFirstChild" then
				return function(_, name)
					return if key == "WaitForChild" or fs.isFile(path .. "/" .. name .. ".luau") then node(path .. "/" .. name) else nil
				end
			end
			return node(if key == "Parent" then string.match(path, "^(.*)/") :: string else path .. "/" .. key)
		end })
	end
	function run(path: string): any
		if loaded[path] == nil then
			loaded[path] = luau.load(fs.readFile(path .. ".luau"), { debugName = path, environment = {
				script = node(path),
				require = function(what)
					return run(what.path)
				end,
				game = { PlaceId = placeId, GetService = function(_, name)
					return if name == "Workspace" then workspace elseif name == "ReplicatedStorage" then { Shared = node("src/shared") } else { IsStudio = function()
						return false
					end }
				end },
				workspace = workspace,
				Instance = Instance, CFrame = Frames, Vector3 = Vector3, Vector2 = roblox.Vector2, Color3 = roblox.Color3, Enum = roblox.Enum,
				NumberRange = roblox.NumberRange, UDim2 = roblox.UDim2, UDim = roblox.UDim, Font = roblox.Font, Random = { new = function() end }, Region3 = roblox.Region3,
				NumberSequence = roblox.NumberSequence, ColorSequence = roblox.ColorSequence, ColorSequenceKeypoint = roblox.ColorSequenceKeypoint, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
				typeof = roblox.typeof or typeof,
			} :: any })()
		end
		return loaded[path]
	end
	local Places = run("src/shared/Config/Places")
	Places.IDS[1], Places.IDS[2] = if split then 111 else nil, if split then 222 else nil
	-- The world as it is baked: a folder for everything, and the portals of all worlds in one.
	local world = Instance.new("Folder")
	world.Name, world.Parent = "World", workspace
	for _, name in { "Nature", "Village", "Market", "TradingPost", "Training", "Spawn", "World1", "World2", "Portal" } do
		local folder = Instance.new("Folder")
		folder.Name, folder.Parent = name, world
	end
	-- What Studio's template left in the file, outside of the world.
	local loose = Instance.new("SpawnLocation")
	loose.Parent = workspace
	local function put(name: string, at: any)
		local model = Instance.new("Model")
		local part = Instance.new("Part")
		part.CFrame, part.Parent = at, model
		model.PrimaryPart = part
		model.Name, model.Parent = name, world:FindFirstChild("Portal")
	end
	put("P0", run("src/shared/Config/WorldLayout").PORTAL_CFRAME)
	for id = 1, 2 do
		local layout = run("src/shared/Config/World" .. id .. "Layout")
		put("P" .. id, layout.PORTAL_CFRAME)
		put("First" .. id, layout.SELLERS[1].cframe)
		put("Last" .. id, layout.SELLERS[#layout.SELLERS].cframe)
	end
	run("src/server/WorldBuilder").keepOwnWorlds()
	return world, run, workspace
end
local function names(folder: any): string
	local list = {}
	for _, child in folder:GetChildren() do
		table.insert(list, child.Name)
	end
	table.sort(list)
	return table.concat(list, " ")
end
local ALL = "Market Nature Portal Spawn TradingPost Training Village World1 World2"
roblox.implementMethod("Model", "GetPivot", function(model)
	return model.PrimaryPart.CFrame
end)

local world = server(80522668374362, false)
check("one place for everything: nothing goes", names(world) == ALL and #world.Portal:GetChildren() == 7, names(world))
world = server(5, true)
check("a place nobody knows keeps everything", names(world) == ALL)
world = server(80522668374362, true)
check("the farm's place", names(world) == "Market Nature Portal Spawn TradingPost Training Village" and names(world.Portal) == "P0", names(world) .. " / " .. names(world.Portal))
for id, placeId in { 111, 222 } do
	local run, workspace
	world, run, workspace = server(placeId, true)
	check("World " .. id .. "'s place", names(world) == "Portal Spawn World" .. id, names(world))
	check("  with its own portal and all its sellers", names(world.Portal) == string.format("First%d Last%d P%d", id, id, id), names(world.Portal))
	local spawn = world.Spawn:FindFirstChildWhichIsA("SpawnLocation", true)
	local at = run("src/shared/Config/World" .. id .. "Layout").ARRIVAL_CFRAME.Position
	check("  and the spawn where the portal brings you", spawn ~= nil and (spawn.CFrame.Position - at).Magnitude < 1, spawn and tostring(spawn.CFrame.Position - at))
	local spawns = 0
	for _, thing in workspace:GetDescendants() do
		spawns += if thing:IsA("SpawnLocation") then 1 else 0
	end
	check("  and no other spawn", spawns == 1, spawns)
end
if failed > 0 then
	error(failed .. " failed")
end
print("all fine")
