-- World 2's portal, which stands dead until a player links it: it has to come back with all of its swirl.
--   lune run tests/link_portal/check.luau
-- The parts here are pretend ones that work like Roblox's in the way that matters: scripts hold a
-- handle to a part, and once no script holds it the handle is thrown away, though the part stays.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local task = require("@lune/task")

local failed = 0
local function check(ok: boolean, what: string)
	print((if ok then "ok    " else "FAIL  ") .. what)
	if not ok then
		failed += 1
	end
end

local handles: any = setmetatable({}, { __mode = "v" })
local function handle(data: any): any
	local one = handles[data]
	if not one then
		one = setmetatable({}, {
			__index = function(_, key)
				return data[key]
			end,
			__newindex = function(_, key, value)
				data[key] = value
			end,
		})
		handles[data] = one
	end
	return one
end
local function collect()
	local seen = setmetatable({ {} }, { __mode = "v" }) :: any
	for _ = 1, 400 do
		for _ = 1, 2000 do
			local _ = { {} }
		end
		if seen[1] == nil then
			seen[1] = {}
		end
		task.wait()
		if next(handles) == nil then
			return
		end
	end
end

local function signal()
	local list = {}
	return {
		Connect = function(_, f)
			table.insert(list, f)
		end,
		Fire = function(...)
			for _, f in list do
				f(...)
			end
		end,
	}
end
local function part(name: string, color: string, solid: number?): any
	return {
		Name = name, Color = color, Material = "Neon", Transparency = solid or 0,
		IsA = function(_, class)
			return class == "BasePart"
		end,
	}
end

local AWAKE = { Runes = "sky", Crystals = "blue", SwirlBack = "navy", SwirlArms1 = "mid", SwirlArms2 = "light", SwirlArms3 = "pale", SwirlCore = "white", Mote = "ice" }

local function scene(linkedLater: boolean)
	local parts = {}
	for name, color in AWAKE do
		table.insert(parts, part(name, color))
	end
	local prompt: any
	local gate = {}
	local attributes: any = { Link = "world2", WorldId = 2 }
	local model: any = {
		GetAttribute = function(_, name)
			return attributes[name]
		end,
		SetAttribute = function(_, name, value)
			attributes[name] = value
		end,
		FindFirstChild = function()
			return gate
		end,
		IsA = function(_, class)
			return class == "Model"
		end,
		GetDescendants = function()
			local list = {}
			for _, data in parts do
				table.insert(list, handle(data))
			end
			return list
		end,
	}
	local state = { current = { unlocks = {} :: any, mineOpen = true }, Changed = signal() }
	local added, removed = signal(), signal()
	local services: any = {
		CollectionService = {
			GetInstanceAddedSignal = function()
				return added
			end,
			GetInstanceRemovedSignal = function()
				return removed
			end,
			GetTagged = function()
				return { model }
			end,
		},
		TweenService = {
			Create = function(_, target, _, goal)
				return {
					Play = function()
						for key, value in goal do
							target[key] = value
						end
					end,
				}
			end,
		},
	}
	local modules: any = {
		Worlds = {
			get = function()
				return { id = 2, name = "World 2" }
			end,
		},
		Net = {
			call = function()
				state.current.unlocks.world2 = true
				return { ok = true }
			end,
		},
		State = state,
		Notifications = { show = function() end },
		WorldUI = {
			breathe = function()
				return {}
			end,
		},
	}
	local tree: any
	tree = setmetatable({}, {
		__index = function(_, key)
			return if key == "WaitForChild" then function(_, name)
				return modules[name] or tree
			end else modules[key] or tree
		end,
	})
	services.ReplicatedStorage = tree
	local LinkPortal = luau.load(fs.readFile("src/client/LinkPortal.luau"), {
		debugName = "LinkPortal",
		injectGlobals = true,
		environment = {
			task = task,
			script = { Parent = tree },
			require = function(module)
				return module
			end,
			game = {
				GetService = function(_, name)
					return services[name]
				end,
			},
			Color3 = {
				fromRGB = function(r, g, b)
					return string.format("%d %d %d", r, g, b)
				end,
			},
			Enum = setmetatable({}, {
				__index = function(all)
					return setmetatable({ SmoothPlastic = "SmoothPlastic" }, getmetatable(all))
				end,
			}),
			TweenInfo = {
				new = function()
					return {}
				end,
			},
			Instance = {
				new = function()
					prompt = { PromptButtonHoldBegan = signal(), PromptButtonHoldEnded = signal(), Triggered = signal(), Destroy = function() end }
					return prompt
				end,
			},
		},
	})()
	LinkPortal.start()

	local function awake(): (boolean, string)
		for _, data in parts do
			if data.Color ~= AWAKE[data.Name] or data.Material ~= "Neon" or data.Transparency ~= 0 then
				return false, string.format("%s is %s, %s, transparency %s", data.Name, data.Color, tostring(data.Material), tostring(data.Transparency))
			end
		end
		return true, "all lit"
	end
	check(not awake() and attributes.Asleep == true, "it stands dead before it is linked")
	collect()
	if linkedLater then
		prompt.PromptButtonHoldBegan.Fire()
		collect()
		prompt.Triggered.Fire()
		task.wait(1.3)
	else
		state.current.unlocks.world2 = true -- the save arrives after the portal
		state.Changed.Fire()
	end
	local ok, why = awake()
	check(ok and attributes.Asleep == nil, (if linkedLater then "linking it" else "a save that arrives late") .. " brings the whole swirl back: " .. why)
	collect()
	removed.Fire(model)
	collect()
	added.Fire(model)
	ok, why = awake()
	check(ok, "walking away and back leaves it so: " .. why)
end

scene(true)
scene(false)
process.exit(if failed == 0 then 0 else 1)
