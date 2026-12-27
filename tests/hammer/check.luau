-- The building hammer (src/client/Build/Hammer.luau and src/shared/Models/Hammer.luau).
--   lune run tests/hammer/check.luau
-- 1. Build mode is on exactly while the hammer is in hand, however either one started.
-- 2. The imported mesh ends up upright with its grip in the hand and its face to the
--    front, whichever way round Studio imported it.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Instance, CFrame, Vector3 = roblox.Instance, roblox.CFrame, roblox.Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function signal()
	local list = {}
	return { Connect = function(_, f)
		table.insert(list, f)
	end, fire = function(...)
		for _, f in list do
			f(...)
		end
	end }
end
local function load(path: string, env)
	env.require = function(at)
		return at
	end
	return luau.load(fs.readFile(path), { debugName = path, environment = env })()
end

---------------------------------------------------------------------------
-- 1. The hammer and build mode
---------------------------------------------------------------------------
do
	local deferred = {}
	local function settle()
		while #deferred > 0 do
			table.remove(deferred, 1)()
		end
	end
	local BuildMode = { active = false, Changed = signal(), home = true, plot = true }
	function BuildMode.isHome()
		return BuildMode.home
	end
	function BuildMode.enter()
		if not BuildMode.active and BuildMode.plot then
			BuildMode.active = true
			BuildMode.Changed.fire(true)
		end
	end
	function BuildMode.exit()
		if BuildMode.active then
			BuildMode.active = false
			BuildMode.Changed.fire(false)
		end
	end
	local hammer, bucket = { hammer = true }, {}
	local character = { tools = {}, ChildAdded = signal(), ChildRemoved = signal() }
	local backpack = { tools = { hammer, bucket } }
	for _, place in { character, backpack } do
		function place:GetChildren()
			return table.clone(self.tools)
		end
	end
	local humanoid = { Health = 100 }
	function humanoid:UnequipTools()
		local tool = table.remove(character.tools)
		if tool then
			table.insert(backpack.tools, tool)
			character.ChildRemoved.fire(tool)
		end
	end
	function humanoid:EquipTool(tool)
		self:UnequipTools()
		table.remove(backpack.tools, table.find(backpack.tools, tool))
		table.insert(character.tools, tool)
		character.ChildAdded.fire(tool)
	end
	function character:FindFirstChildOfClass()
		return humanoid
	end
	local player = { Character = character, CharacterAdded = signal(), CharacterRemoving = signal() }
	function player:FindFirstChildOfClass()
		return backpack
	end
	local notices, may = 0, true
	local ui = { Notifications = { show = function()
		notices += 1
	end }, Window = { close = function() end } }
	load("src/client/Build/Hammer.luau", {
		game = { GetService = function()
			return { WaitForChild = function()
				return { Models = { Hammer = { isHammer = function(tool)
					return tool.hammer == true
				end } } }
			end }
		end },
		script = { Parent = { BuildMode = BuildMode, Parent = { UI = ui } } },
		task = { defer = function(f)
			table.insert(deferred, f)
		end },
	}).start(player, function()
		return may
	end)
	local function is(name: string, tool: any, building: boolean)
		settle()
		check(name, character.tools[1] == tool and BuildMode.active == building)
	end
	humanoid:EquipTool(hammer)
	is("taking the hammer out starts build mode", hammer, true)
	humanoid:UnequipTools()
	is("putting it away ends build mode", nil, false)
	BuildMode.enter()
	is("B takes the hammer out", hammer, true)
	BuildMode.exit()
	is("Done puts it away", nil, false)
	humanoid:EquipTool(hammer)
	settle()
	humanoid:EquipTool(bucket)
	is("taking the bucket ends build mode and keeps the bucket", bucket, false)
	BuildMode.enter()
	is("build mode swaps the bucket for the hammer", hammer, true)
	BuildMode.exit()
	BuildMode.home = false
	humanoid:EquipTool(hammer)
	is("away from the farm it goes back, with one notice", nil, false)
	check("one notice", notices == 1, notices)
	BuildMode.home, may = true, false
	humanoid:EquipTool(hammer)
	is("in a race or a chase it goes back", nil, false)
	may, BuildMode.plot = true, false
	humanoid:EquipTool(hammer)
	is("without a plot it goes back", nil, false)
	BuildMode.plot = true
	humanoid:EquipTool(hammer)
	settle()
	player.CharacterRemoving.fire()
	is("respawning ends build mode", nil, false)
end

---------------------------------------------------------------------------
-- 2. The tool
---------------------------------------------------------------------------
do
	local function part(props)
		local p = Instance.new("Part")
		for k, v in props do
			if k == "Height" then
				p.Size = Vector3.new(props.Height, props.Diameter, props.Diameter)
			elseif k ~= "Diameter" then
				(p :: any)[k] = v
			end
		end
		return p
	end
	local turn = nil -- nil: not imported yet
	local env = { script = { Parent = { Parent = {
		Util = {
			Assets = {
				get = function()
					return turn
				end,
				-- Blender (x, y, z) is Roblox (-x, z, y) or that turned round; sizes at the scale asked for.
				spawn = function(_, _, scale)
					local model = Instance.new("Model")
					local at = CFrame.new(5, 3, -7) * CFrame.Angles(0, turn, 0)
					for name, y in { Body = { 1.2225, -0.208 }, Face = { 2.12, 0.6425 } } do
						local p = part({ Name = name, Size = Vector3.one })
						p.CFrame = at * CFrame.new(0, y[1] * scale, -y[2] * scale)
						p.Parent = model
					end
					return model
				end,
			},
			Build = { part = part, cylinder = part },
		},
		Config = { UIArt = { Icons = { Hammer = { id = "" } } } },
	} } } }
	for name, value in roblox do
		env[name] = env[name] or value
	end
	env.Enum = roblox.Enum
	-- Lune before 0.11 gets lookAt wrong: it can come out facing the other way.
	env.CFrame = setmetatable({ lookAt = function(at, to)
		local look = (to - at).Unit
		local right = look:Cross(Vector3.yAxis).Unit
		local up = right:Cross(look)
		return CFrame.new(at.X, at.Y, at.Z, right.X, up.X, -look.X, right.Y, up.Y, -look.Y, right.Z, up.Z, -look.Z)
	end }, { __index = function(_, name)
		return CFrame[name]
	end })
	local Hammer = load("src/shared/Models/Hammer.luau", env)
	for _, way in { 0, math.pi / 2, math.pi, -1 } do
		turn = way
		local tool = Hammer.build()
		local handle, face, body = tool:FindFirstChild("Handle"), tool:FindFirstChild("Face"), tool:FindFirstChild("Body")
		local f = face:FindFirstChild("HammerWeld").C0.Position + handle.CFrame.Position
		local b = body:FindFirstChild("HammerWeld").C0.Position + handle.CFrame.Position
		check("mesh turned by " .. math.floor(math.deg(way)), (f - Vector3.new(0, 2.12, -0.6425) * 0.85).Magnitude < 1e-3 and (b - Vector3.new(0, 1.2225, 0.208) * 0.85).Magnitude < 1e-3, f)
	end
	turn = nil
	local tool = Hammer.build()
	check("before the import, parts stand in", #tool:GetChildren() == 5 and Hammer.isHammer(tool), #tool:GetChildren())
end
if failed > 0 then
	error(failed .. " failed")
end
