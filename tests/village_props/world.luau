-- A stand-in for Roblox that is big enough to build the farm world in, for the checks that do.
-- `seed` in what it returns moves every random choice, `env` is what the game's modules see.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local Instance, CFrame0, Vector3 = roblox.Instance, roblox.CFrame, roblox.Vector3

-------------------------------------------------------------------------------
-- What lune's Roblox library lacks
-------------------------------------------------------------------------------
local CFrame = setmetatable({
	lookAt = function(at, to, up)
		local back = (at - to).Unit
		local right = (up or Vector3.yAxis):Cross(back)
		right = if right.Magnitude < 1e-4 then Vector3.xAxis else right.Unit
		return CFrame0.fromMatrix(at, right, back:Cross(right), back)
	end,
}, { __index = CFrame0 })

local function partsOf(model)
	local out = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(out, d)
		end
	end
	return out
end

local function bounds(parts, frame)
	local lo, hi = Vector3.one * math.huge, Vector3.one * -math.huge
	for _, p in parts do
		local c, h = frame:ToObjectSpace(p.CFrame), p.Size / 2
		local r, u, b = c.RightVector * h.X, c.UpVector * h.Y, c.LookVector * h.Z
		local reach = Vector3.new(math.abs(r.X) + math.abs(u.X) + math.abs(b.X), math.abs(r.Y) + math.abs(u.Y) + math.abs(b.Y), math.abs(r.Z) + math.abs(u.Z) + math.abs(b.Z))
		lo, hi = lo:Min(c.Position - reach), hi:Max(c.Position + reach)
	end
	return lo, hi
end

local function getPivot(m)
	if not m:IsA("Model") then
		return m.CFrame
	end
	local root = m.PrimaryPart
	return if root then root.CFrame * (root.PivotOffset or CFrame.new()) else m:GetAttribute("TestPivot") or CFrame.new()
end
local function pivotTo(m, cf)
	local change = cf * getPivot(m):Inverse()
	for _, p in partsOf(m) do
		p.CFrame = change * p.CFrame
	end
	if not m.PrimaryPart then
		m:SetAttribute("TestPivot", cf)
	end
end
roblox.implementMethod("PVInstance", "GetPivot", getPivot)
roblox.implementMethod("PVInstance", "PivotTo", pivotTo)
roblox.implementMethod("Model", "GetScale", function(m)
	return m:GetAttribute("TestScale") or 1
end)
roblox.implementMethod("Model", "ScaleTo", function(m, to)
	local by, pivot = to / m:GetScale(), getPivot(m)
	for _, p in partsOf(m) do
		local at = pivot:ToObjectSpace(p.CFrame)
		p.Size *= by
		p.CFrame = pivot * (at + at.Position * (by - 1))
	end
	m:SetAttribute("TestScale", to)
end)
roblox.implementMethod("Model", "GetBoundingBox", function(m)
	local frame = getPivot(m)
	frame -= frame.Position
	local lo, hi = bounds(partsOf(m), frame)
	return frame * CFrame.new((lo + hi) / 2), hi - lo
end)

local out = { seed = 0 }
local Random = {}
Random.__index = Random
function Random.new(seed)
	return setmetatable({ s = ((seed or 1) + out.seed) % 2147483647 }, Random)
end
function Random:NextNumber(a, b)
	self.s = (self.s * 16807 + 11) % 2147483647
	return (a or 0) + ((b or 1) - (a or 0)) * self.s / 2147483647
end
function Random:NextInteger(a, b)
	return math.min(b, a + math.floor(self:NextNumber() * (b - a + 1)))
end
function Random:Shuffle(list)
	for i = #list, 2, -1 do
		local j = self:NextInteger(1, i)
		list[i], list[j] = list[j], list[i]
	end
end

-------------------------------------------------------------------------------
-- The game's modules, loaded from src
-------------------------------------------------------------------------------
local stubs = { StallGoods = { dress = function() end } }
local loaded = {}
local env
local function node(path)
	local self = { Name = string.match(path, "[^/]+$") }
	return setmetatable(self, {
		__index = function(_, key)
			if key == "Parent" then
				return node((string.gsub(path, "/[^/]+$", "")))
			elseif key == "FindFirstChild" or key == "WaitForChild" then
				return function(_, name)
					return if fs.isFile(path .. "/" .. name .. ".luau") or fs.isDir(path .. "/" .. name) then node(path .. "/" .. name) else nil
				end
			elseif key == "IsA" then
				return function(_, class)
					return class == "ModuleScript"
				end
			elseif key == "path" then
				return path
			end
			return node(path .. "/" .. key)
		end,
	})
end
local function load(module)
	local path = module.path
	if stubs[module.Name] then
		return stubs[module.Name]
	end
	if not loaded[path] then
		local own = table.clone(env)
		own.script = node(path)
		loaded[path] = { luau.load(fs.readFile(path .. ".luau"), { debugName = path, environment = own, injectGlobals = true })() }
	end
	return loaded[path][1]
end

local assets = Instance.new("Folder")
assets.Name = "Assets"
local replicated = { Shared = node("src/shared") }
function replicated:FindFirstChild(name)
	return if name == "Assets" then assets elseif name == "Shared" then self.Shared else nil
end
replicated.WaitForChild = replicated.FindFirstChild
local place = Instance.new("Folder")
local quiet = setmetatable({}, {
	__index = function()
		return function()
			return nil
		end
	end,
})
env = {
	Instance = Instance, CFrame = CFrame, Vector3 = Vector3, Vector2 = roblox.Vector2, Color3 = roblox.Color3, Enum = roblox.Enum, UDim2 = roblox.UDim2, UDim = roblox.UDim,
	Font = roblox.Font, NumberRange = roblox.NumberRange, NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
	ColorSequence = roblox.ColorSequence, ColorSequenceKeypoint = roblox.ColorSequenceKeypoint, Rect = roblox.Rect, Region3 = roblox.Region3, PhysicalProperties = roblox.PhysicalProperties,
	Random = Random, workspace = place, require = load, task = { wait = function() end, spawn = function() end, defer = function() end, delay = function() end },
	warn = function(...)
		print("warn:", ...)
	end,
	game = {
		GetService = function(_, name)
			return if name == "ReplicatedStorage" then replicated elseif name == "Workspace" then place else quiet
		end,
	},
}

-------------------------------------------------------------------------------
-- Stand-ins for the imported models, at the size and place they have in the file
-------------------------------------------------------------------------------
local function category(name)
	local f = Instance.new("Folder")
	f.Name = name
	f.Parent = assets
	return f
end
local function template(folder, name, parts)
	local m = Instance.new("Model")
	m.Name = name
	for part, box in parts do
		local p = Instance.new("MeshPart")
		p.Name = part
		p.Size = box[2] - box[1]
		p.CFrame = CFrame.new((box[1] + box[2]) / 2)
		p.Anchored = true
		p.Parent = m
	end
	local lo, hi = bounds(partsOf(m), CFrame.new())
	m:SetAttribute("TestPivot", CFrame.new((lo.X + hi.X) / 2, lo.Y, (lo.Z + hi.Z) / 2))
	m.Parent = folder
end
local function readGlb(path)
	local data = fs.readFile(path)
	local js = serde.decode("json", string.sub(data, 21, 20 + string.unpack("<I4", data, 13)))
	local models = {}
	for _, n in js.nodes do
		if n.mesh then
			local at = n.translation or { 0, 0, 0 }
			local lo, hi
			for _, prim in js.meshes[n.mesh + 1].primitives do
				local a = js.accessors[prim.attributes.POSITION + 1]
				local l, h = Vector3.new(a.min[1] + at[1], a.min[2] + at[2], a.min[3] + at[3]), Vector3.new(a.max[1] + at[1], a.max[2] + at[2], a.max[3] + at[3])
				lo, hi = if lo then lo:Min(l) else l, if hi then hi:Max(h) else h
			end
			local model, part = string.match(n.name, "^(.-)__(.+)$")
			if not model then
				model, part = string.match(path, "([^/]+)%.glb$"), n.name
			end
			models[model] = models[model] or {}
			models[model][part] = { lo, hi }
		end
	end
	return models
end

for name, value in {
	Instance = Instance,
	CFrame = CFrame,
	Vector3 = Vector3,
	partsOf = partsOf,
	bounds = bounds,
	getPivot = getPivot,
	pivotTo = pivotTo,
	load = load,
	node = node,
	loaded = loaded,
	stubs = stubs,
	assets = assets,
	replicated = replicated,
	place = place,
	env = env,
	category = category,
	template = template,
	readGlb = readGlb,
} do
	out[name] = value
end
return out
