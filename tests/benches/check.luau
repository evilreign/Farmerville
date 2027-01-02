-- Sitting on the benches of the map: the real BenchService, on pretend benches with the sizes of the real model.
--   lune run tests/benches/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local CFrame, Vector3 = roblox.CFrame, roblox.Vector3
local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Pretend instances
local function signal(): any
	local all = {}
	return {
		Connect = function(_, fn)
			table.insert(all, fn)
		end,
		fire = function(inst)
			for _, fn in all do
				fn(inst)
			end
		end,
	}
end
local function thing(class: string, name: string?): any
	local one: any = { ClassName = class, Name = name or class, attributes = {}, children = {}, live = true }
	function one:IsA(what)
		return what == class or (what == "BasePart" and (class == "MeshPart" or class == "Seat"))
	end
	function one:GetAttribute(key)
		return one.attributes[key]
	end
	function one:FindFirstChild(key)
		return one.children[key]
	end
	function one:GetPivot()
		return one.pivot
	end
	function one:IsDescendantOf()
		return one.live
	end
	function one:Destroy()
		one.gone = true
	end
	return one
end

-- The real model: its two parts, each with the middle and size of its box
local file = fs.readFile("assets/Props/Prop_Bench.glb")
local glb = serde.decode("json", string.sub(file, 21, 20 + string.unpack("<I4", file, 13)))
local bin = 20 + string.unpack("<I4", file, 13) + 8
local parts: { [string]: any } = {}
local vertices: { any } = {}
for _, node in glb.nodes do
	local accessor = glb.accessors[glb.meshes[node.mesh + 1].primitives[1].attributes.POSITION + 1]
	local lo, hi = Vector3.new(table.unpack(accessor.min)), Vector3.new(table.unpack(accessor.max))
	parts[node.name] = { middle = (lo + hi) / 2, size = hi - lo }
	if node.name == "Seat" then
		local view = glb.bufferViews[accessor.bufferView + 1]
		local from = bin + (view.byteOffset or 0) + (accessor.byteOffset or 0)
		for i = 0, accessor.count - 1 do
			table.insert(vertices, Vector3.new(string.unpack("<fff", file, from + i * (view.byteStride or 12) + 1)))
		end
	end
end
local boards, front, back = 0, -math.huge, math.huge
for _, v in vertices do
	if v.Y < 1.6 then -- the boards, and above them the back
		boards = math.max(boards, v.Y)
		front = math.max(front, v.Z)
	else
		back = math.min(back, v.Z)
	end
end
check("the model's front is at +Z in its file", front > 0.5 and back < -0.5, string.format("%.2f to %.2f", back, front))

local function bench(at: any, turn: number, scale: number, pivot: any?): any
	local model = thing("Model", "Bench")
	model.attributes.AssetName = "Prop_Bench"
	model.pivot = pivot or at
	for name, part in parts do
		local copy = thing("MeshPart", name)
		copy.CFrame = at * CFrame.Angles(0, turn, 0) * CFrame.new(part.middle * scale)
		copy.Size = part.size * scale
		model.children[name] = copy
	end
	return model
end

-- The service
local world = thing("Folder", "World")
world.DescendantAdded, world.DescendantRemoving = signal(), signal()
local workspace: any = thing("Workspace")
workspace.children.World = world
local offered, cleared = {}, {}
local modules: any = {
	MapThings = { WORLD = "World" },
	Sitting = { clear = function(folder)
		cleared[folder] = true
	end },
	SwingService = { offer = function(seat, still, what)
		table.insert(offered, { seat = seat, still = still, what = what })
	end },
}
local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, key)
		return node(key)
	end })
end
local env: any = {
	CFrame = CFrame,
	Vector3 = Vector3,
	script = node("script"),
	game = { GetService = function(_, name)
		return if name == "Workspace" then workspace else node(name)
	end },
	require = function(what)
		return modules[what.name]
	end,
	Instance = { new = thing },
}
local path = "src/server/Services/BenchService.luau"
local Service = luau.load(fs.readFile(path), { debugName = path, injectGlobals = true, environment = env })()

print("-- where they sit")
local spot = CFrame.new(40, 3, -25) * CFrame.Angles(0, 0.7, 0)
local function fits(name: string, model: any, at: any, scale: number)
	local places = Service.places(model)
	local worst, apart = nil, (places[1].Position - places[2].Position).Magnitude
	for _, cf in places do
		local own = at:ToObjectSpace(cf) -- in the file's directions: the front is +Z
		local p = own.Position / scale
		if own.LookVector.Z < 0.999 or own.UpVector.Y < 0.999 then
			worst = "looks at " .. tostring(own.LookVector)
		elseif math.abs(own.Position.Y + 0.1 - boards * scale) > 0.05 then
			worst = string.format("%.2f high, the boards are at %.2f", own.Position.Y + 0.1, boards * scale)
		elseif p.Z < -0.3 or p.Z > 0.3 or math.abs(p.X) > 1.4 then
			worst = tostring(p)
		end
	end
	check(name, #places == 2 and worst == nil and apart > 2, worst or string.format("%.2f apart", apart))
end
fits("on the boards, with their back to the back", bench(spot, 0, 1), spot, 1)
fits("on a bench that was imported the other way round", bench(spot, math.pi, 1), spot * CFrame.Angles(0, math.pi, 0), 1)
fits("whatever its pivot is", bench(spot, 0, 1, spot * CFrame.Angles(0, 2, 0)), spot, 1)
fits("on a larger one", bench(spot, 0, 1.3), spot, 1.3)
local hill = spot * CFrame.Angles(0.15, 0, 0.1)
fits("on one that stands at a slant", bench(hill, 0, 1), hill, 1)
local built = thing("Model", "Bench")
built.pivot = spot
fits("on one built from parts", built, spot * CFrame.Angles(0, math.pi, 0), 1.68 / boards) -- those have their front at -Z

print("-- which ones")
local first = bench(spot, 0, 1)
local copied = bench(spot, 0, 1)
copied.Name = "Prop_Bench"
function world:GetDescendants()
	return { first, thing("Model", "Barrel"), copied, thing("Folder", "Benches"), first.children.Seat }
end
Service.start()
check("two seats for every bench, and only for benches", #offered == 4 and offered[1].what == "Bench", #offered)
local seat = offered[1].seat
check("nobody bumps into a seat or is caught by it", seat.Anchored and not seat.CanCollide and not seat.CanTouch and not seat.CanQuery and seat.Transparency == 1)
check("the bench itself stays as it was", seat.Parent.Parent.Name == "BenchSeats" and seat.Parent.Parent.Parent == workspace)

print("-- an admin moves one")
local moved = bench(spot * CFrame.new(10, 0, 0), 0, 1)
world.DescendantAdded.fire(moved)
world.DescendantRemoving.fire(first)
check("whoever sat there gets off, and its seats go", cleared[seat.Parent] and seat.Parent.gone)
check("the seats are where it is now", #offered == 6 and math.abs((offered[5].seat.CFrame.Position - seat.CFrame.Position).Magnitude - 10) < 1e-3)
local short = bench(spot, 0, 1)
short.live = false
world.DescendantAdded.fire(short)
check("one that is gone again gets none", #offered == 6)

if failed > 0 then
	error(failed .. " failed")
end
