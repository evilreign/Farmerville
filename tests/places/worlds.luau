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

local function names(folder: any): string
	local list = {}
	for _, child in folder:GetChildren() do
		table.insert(list, child.Name)
	end
	table.sort(list)
	return table.concat(list, " ")
end
local handmade = "" -- what is left of it after that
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
	local terrain = Instance.new("Terrain")
	terrain.Parent = workspace
	local plate = Instance.new("Part")
	plate.Name, plate.Parent = "Baseplate", workspace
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
	-- Put there by hand: in a folder of its own, and straight into World.
	local own = Instance.new("Folder")
	own.Name, own.Parent = "My things", world
	for id = 0, 2 do
		local at = if id == 0 then CFrame.new(60, 2, 200) else run("src/shared/Config/World" .. id .. "Layout").ARRIVAL_CFRAME * CFrame.new(3, 0, 9)
		for name, into in { Mine = own, Loose = world } do
			local model, part = Instance.new("Model"), Instance.new("Part")
			part.CFrame, part.Parent = at, model
			model.PrimaryPart = part
			model.Name, model.Parent = name .. id, into
		end
	end
	run("src/server/WorldBuilder").keepOwnWorlds()
	handmade = names(own)
	for _, child in world:GetChildren() do
		if string.match(child.Name, "^Loose") then
			handmade ..= " " .. child.Name
			child:Destroy()
		end
	end
	own:Destroy()
	return world, run, workspace
end
local ALL = "Market Nature Portal Spawn TradingPost Training Village World1 World2"
roblox.implementMethod("Model", "GetPivot", function(model)
	return model.PrimaryPart.CFrame
end)

-- The land that is taken out, as boxes { low corner, high corner }.
local cleared: { any } = {}
roblox.implementMethod("Terrain", "FillBlock", function(_, at, size, material)
	assert(material == roblox.Enum.Material.Air, "only air")
	table.insert(cleared, { at.Position - size / 2, at.Position + size / 2 })
end)
local function isCleared(x: number, y: number, z: number): boolean
	for _, box in cleared do
		if x >= box[1].X and x <= box[2].X and y > box[1].Y and y < box[2].Y and z >= box[1].Z and z <= box[2].Z then
			return true
		end
	end
	return false
end
-- Every corner and the middle of each world's land, with its hills and its roof.
local LANDS = {
	[0] = { { -945, 945 }, { -945, 945 } },
	[1] = { { 5000 - 176, 5000 + 176 }, { -3606 - 96, 46 + 96 } },
	[2] = { { 10000 - 120, 10000 + 120 }, { -3646 - 40, 46 + 40 } },
}
local function checkLand(own: number?)
	for id, land in LANDS do
		local all, none = true, true
		for _, x in { land[1][1], (land[1][1] + land[1][2]) / 2 + 1, land[1][2] } do
			for step = 0, 20 do
				for _, y in { -30, 5, 250 } do
					local gone = isCleared(x, y, land[2][1] + (land[2][2] - land[2][1]) * step / 20)
					all, none = all and gone, none and not gone
				end
			end
		end
		local stays = own == nil or own == id
		check(string.format("  the land of world %d %s", id, if stays then "stays" else "goes"), if stays then none else all)
	end
	table.clear(cleared)
end

local world = server(80522668374362, false)
check("one place for everything: nothing goes", names(world) == ALL and #world.Portal:GetChildren() == 7, names(world))
check("  nor what was put there by hand", handmade == "Mine0 Mine1 Mine2 Loose0 Loose1 Loose2", handmade)
world = server(5, true)
check("a place nobody knows keeps everything", names(world) == ALL)
checkLand(nil)
world = server(80522668374362, true)
check("the farm's place", names(world) == "Market Nature Portal Spawn TradingPost Training Village" and names(world.Portal) == "P0", names(world) .. " / " .. names(world.Portal))
check("  with what was put there by hand", handmade == "Mine0 Loose0", handmade)
checkLand(0)
for id, placeId in { 111, 222 } do
	local run, workspace
	world, run, workspace = server(placeId, true)
	check("World " .. id .. "'s place", names(world) == "Portal Spawn World" .. id, names(world))
	check("  with what was put there by hand", handmade == string.format("Mine%d Loose%d", id, id), handmade)
	check("  with its own portal and all its sellers", names(world.Portal) == string.format("First%d Last%d P%d", id, id, id), names(world.Portal))
	local spawn = world.Spawn:FindFirstChildWhichIsA("SpawnLocation", true)
	local at = run("src/shared/Config/World" .. id .. "Layout").ARRIVAL_CFRAME.Position
	check("  and the spawn where the portal brings you", spawn ~= nil and (spawn.CFrame.Position - at).Magnitude < 1, spawn and tostring(spawn.CFrame.Position - at))
	local spawns = 0
	for _, thing in workspace:GetDescendants() do
		spawns += if thing:IsA("SpawnLocation") then 1 else 0
	end
	check("  and no other spawn", spawns == 1, spawns)
	check("  nor Studio's baseplate", workspace:FindFirstChild("Baseplate") == nil)
	checkLand(id)
end
if failed > 0 then
	error(failed .. " failed")
end
print("all fine")
