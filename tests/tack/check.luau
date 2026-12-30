-- Saddles and reins: every rideable animal has a saddle, people sit on top of it at any size, it goes
-- exactly where the bones under it go, and the reins go from the neck over it to both hands.
--   lune run tests/tack/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local World = require("../leaving/server")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local server = World.newServer(World.newStore())
local Shapes = server.run("src/shared/Config/SaddleShapes")
local Seats = server.run("src/shared/Config/AnimalSeats")
local Saddles = server.run("src/shared/Saddles")
local Riding = server.run("src/shared/Riding")
local Animals = server.run("src/shared/Animals")

print("-- the saddles")
local missing, odd = nil, nil
for name in Seats do
	missing = missing or (if Shapes[name] then nil else name)
end
for name, shape in Shapes do
	local all = 0
	for _, bone in shape.bones do
		all += bone[2]
	end
	if not Seats[name] or math.abs(all - 1) > 0.01 or shape.seat < -0.25 * shape.size.X or shape.seat > 0.45 * shape.size.X or #shape.tops ~= (if name == "Yeti" then 0 else 25) or shape.least <= 0 then
		odd = `{name}: seat {shape.seat}, bones {all}`
	end
end
check("every animal with a seat has one", missing == nil, missing)
check("  and none is odd", odd == nil, odd)
check("a bull has its own, a horse of any colour the horse's", Saddles.shape("Cow_Bull") == Shapes.Cow_Bull and Saddles.shape("Horse_Bay") == Shapes.Horse)
check("a snake has none", Saddles.shape("KingCobra_Black") == nil)

print("-- sitting on them")
local horse, hippo = Animals.build("Horse_Bay", 1), Animals.build("Hippo_Grey", 8)
check("not imported: bareback, as before", Riding.seat(horse).saddle == 0 and Riding.guestSeat(hippo, 1).saddle == 0)
local real = Saddles.template
Saddles.template = function()
	return {}
end
local seat, big = Riding.seat(horse), Riding.seat(Animals.build("Horse_Bay", 3))
check("imported: on top of it", math.abs(seat.saddle - Shapes.Horse.seat) < 1e-6, seat.saddle)
check("  three times as big, three times as high", math.abs(big.saddle - 3 * seat.saddle) < 1e-6, big.saddle)
local wrong, most = nil, 0
for name in Seats do
	for _, scale in { 1, 1.75, 3.5, 5.5, 8 } do
		local model = Animals.build(name, scale)
		local n = Riding.guests(model)
		local before = Riding.seat(model)
		most = math.max(most, n)
		for i = 1, n do
			local guest = Riding.guestSeat(model, i)
			local at = guest.z / guest.scale
			if not Saddles.top(Saddles.shape(name), at + 0.39 / guest.scale) or guest.z - before.z < 1.59 or guest.saddle < -0.7 * guest.half or guest.height + guest.saddle < 1 then
				wrong = `{name} {scale}x place {i}: {guest.saddle} over {guest.height}`
			end
			before = guest
		end
	end
end
check("every passenger sits on the saddle, whatever the animal and its size", wrong == nil, wrong)
local function room(variant: string, scale: number): number
	return Riding.guests(Animals.build(variant, scale))
end
check("room for one behind the rider on a horse, a cow and a rhino", room("Horse_Bay", 1) == 1 and room("Cow_Holstein", 1) == 1 and room("Rhino", 1) >= 1, room("Horse_Bay", 1))
check("  and for more on a big one", room("Horse_Bay", 3.5) >= 2 and most == 7, room("Horse_Bay", 3.5))
local rows = server.run("src/shared/Config/SaddleSeats")
local bent = nil
for name, one in rows do
	for gait, bob in Seats[name].bob do
		for i, wave in one.bob[gait].waves do
			for _, place in one.behind do
				if place.bob[gait].waves[i][1] ~= wave[1] then
					bent = `{name} {gait}`
				end
			end
		end
	end
end
check("driver and passengers move at one beat", bent == nil, bent)

print("-- not on top of a back")
for name, over in { Stegosaurus = 3, Spinosaurus = 4 } do
	local tower = Animals.build(name, 1)
	local up, bare = Riding.seat(tower), Seats[name]
	check(`{name}: on stilts, over the plates`, up.height > bare.height + over and up.saddle == 0 and up.lift > 0 and up.slope == 0, up.height)
	local wide = Riding.guests(tower)
	local last = if wide > 0 then Riding.guestSeat(tower, wide) else nil
	check("  passengers on it as well", wide >= 1 and last.height > bare.height + over and math.abs(last.saddle) < 0.01, wide)
end
local yeti = Riding.seat(Animals.build("Yeti", 1))
check("a yeti: hung on its back, lower and behind", yeti.height < Seats.Yeti.height - 0.5 and yeti.z > Seats.Yeti.z + 1 and yeti.saddle == 0 and yeti.lift == 0, yeti.height)
Saddles.template = real
check("  not imported: as before", Riding.seat(Animals.build("Yeti", 1)).height == Seats.Yeti.height)

print("-- too small for a saddle")
local function carries(variant: string, size: number): boolean
	return Riding.canCarry(Animals.build(variant, size))
end
check("a horse, a goat and a pig at their usual size carry a player", carries("Horse_Bay", 1) and carries("Goat_White", 1) and carries("Pig_Pink", 1))
check("a small turkey or chicken doesn't, a big one does", not carries("Turkey", 1) and not carries("Chicken_White", 1) and carries("Turkey", 2) and carries("Chicken_White", 2))
local never = nil
for name, shape in Shapes do
	if shape.least > 2 then
		never = `{name}: {shape.least}`
	end
end
check("none needs more than twice its usual size for it", never == nil, never)

print("-- the picture")
local placed: { [string]: any } = {}
local drawnPaths: { any } = {}
local step: any = nil
local function rope()
	local r = { on = true }
	function r:setPath(p)
		self.path = p
	end
	function r:setVisible(on)
		self.on = on
	end
	function r:setThickness(t)
		self.thick = t
	end
	function r:destroy()
		self.gone = true
	end
	table.insert(drawnPaths, r)
	return r
end
local RopeMesh = {
	rope = rope,
	loop = function()
		local l = rope()
		function l:setRingOnly() end
		function l:place(...)
			self.at = { ... }
		end
		return l
	end,
	sag = function(a, b, sag, n)
		local out = {}
		for i = 0, n do
			local t = i / n
			out[i + 1] = a:Lerp(b, t) - Vector3.new(0, sag * 4 * t * (1 - t), 0)
		end
		return out
	end,
}
local function thing(class: string, fields: any)
	fields.IsA = function(_, what)
		return what == class or (what == "BasePart" and class == "MeshPart")
	end
	return fields
end
local at = CFrame.new(100, 5, -40) * CFrame.Angles(0, 1, 0)
local bones, inside = {}, {}
for i, one in Shapes.Horse.bones do
	local rest = at * CFrame.new(0, 5, i - 1) * CFrame.Angles(0.3 * i, 0, 0)
	bones[i] = thing("Bone", { Name = one[1], rest = rest, TransformedWorldCFrame = rest, IsDescendantOf = function()
		return true
	end })
	table.insert(inside, bones[i])
end
local size = 1
local model = {
	Name = "Horse_Bay",
	GetAttribute = function()
		return nil
	end,
	GetDescendants = function()
		return inside
	end,
	GetPivot = function()
		return at
	end,
}
local hands = {
	LeftHand = thing("BasePart", { Position = at * Vector3.new(-0.42, 6.4, -0.9) }),
	RightHand = thing("BasePart", { Position = at * Vector3.new(0.42, 6.4, -0.9) }),
}
local character = { FindFirstChild = function(_, name)
	return hands[name]
end }
local player = { Character = character }
local riding: any = nil
-- As Studio may leave it: turned a quarter.
local template = { CFrame = CFrame.new(7, 7, 7) * CFrame.Angles(0, math.pi / 2, 0) }
function template:Clone()
	local p = {}
	placed.saddle = p
	return p
end
local modules: { [string]: any } = {
	Animals = { modelScale = function()
		return size
	end },
	SaddleShapes = Shapes,
	Saddles = setmetatable({ template = function()
		return template
	end }, { __index = Saddles }),
	Lasso = { neckOf = function()
		return function()
			return at * Vector3.new(0, 6.6, -2), at:VectorToWorldSpace(Vector3.new(0, 0.8, -0.6)), at:VectorToWorldSpace(Vector3.new(0, 0.6, 0.8))
		end, 1.1, 0.61, 1
	end },
	Riding = { riddenBy = function()
		return riding
	end },
	RopeMesh = RopeMesh,
	BoneRest = function(bone)
		return bone.rest
	end,
}
local function node(name: string): any
	return setmetatable({ WaitForChild = function(_, child)
		return node(child)
	end }, { __index = function(_, child)
		return if child == "name" then name else node(child)
	end })
end
local services: { [string]: any } = {
	Players = { PlayerRemoving = { Connect = function() end }, GetPlayers = function()
		return { player }
	end },
	ReplicatedStorage = node("ReplicatedStorage"),
	RunService = { RenderStepped = { Connect = function(_, f)
		step = f
	end } },
}
local Tack = luau.load(fs.readFile("src/client/Tack.luau"), {
	debugName = "Tack",
	environment = {
		game = { GetService = function(_, name)
			return services[name]
		end },
		workspace = { CurrentCamera = { CFrame = at } },
		script = node("Tack"),
		Vector3 = Vector3,
		CFrame = CFrame,
		Instance = { new = function()
			return { Destroy = function(self)
				self.gone = true
				placed.gone = true
			end }
		end },
		warn = function(...)
			check("no errors", false, (select(2, ...)))
		end,
		require = function(what)
			return assert(modules[what.name], what.name)
		end,
	},
})()

local function near(a: any, b: any): boolean
	return (a - b).Magnitude < 1e-3
end
local function same(a: any, b: any): boolean
	return near(a.Position, b.Position) and near(a.LookVector, b.LookVector) and near(a.UpVector, b.UpVector)
end
Tack.start()
step()
check("nobody rides: nothing is drawn", placed.saddle == nil and #drawnPaths == 0)
riding = model
step()
local rested = placed.saddle.CFrame
local shape = Shapes.Horse
check("on its back, its front ahead", near(rested.Position, at * shape.middle)
	and near(rested:VectorToWorldSpace(template.CFrame:VectorToObjectSpace(Vector3.new(0, 0, 1))), at.LookVector), rested)
check("  its size, however it was imported", near(placed.saddle.Size, Vector3.new(shape.size.Z, shape.size.Y, shape.size.X)), placed.saddle.Size)
local move = CFrame.new(3, 1.5, -2) * CFrame.Angles(0.2, 0.4, -0.1)
for _, bone in bones do
	bone.TransformedWorldCFrame = move * bone.rest
end
step()
check("the back moves: the saddle goes along, exactly", same(placed.saddle.CFrame, move * rested), placed.saddle.CFrame)
for _, bone in bones do
	bone.TransformedWorldCFrame = bone.rest
end
bones[1].TransformedWorldCFrame = CFrame.new(0, 1, 0) * bones[1].rest
step()
check("one bone moves: by its share", near(placed.saddle.CFrame.Position, rested.Position + Vector3.new(0, shape.bones[1][2], 0)))
bones[1].TransformedWorldCFrame = bones[1].rest
step()
local loop, left, right = drawnPaths[1], drawnPaths[2], drawnPaths[3]
check("reins from the neck to both hands", loop.on and loop.at ~= nil and near(left.path[#left.path], hands.LeftHand.Position) and near(right.path[#right.path], hands.RightHand.Position))
check("  each on its own side", at:PointToObjectSpace(left.path[1]).X < -0.3 and at:PointToObjectSpace(right.path[1]).X > 0.3)
hands.LeftHand = nil
step()
check("no hands: no reins, still a saddle", not left.on and not loop.on and placed.gone == nil)
size = 2
hands.LeftHand = thing("BasePart", { Position = at.Position })
step()
check("it grew: a new saddle, twice as big", placed.gone == true and near(placed.saddle.Size, Vector3.new(shape.size.Z, shape.size.Y, shape.size.X) * 2))
placed.gone = nil
riding = nil
step()
check("getting off takes it all away", placed.gone == true and left.gone and right.gone and loop.gone)

print("-- the reins over every saddle")
local through = nil
for name, one in Shapes do
	for _, scale in { 1, 4, 8 } do
		for _, side in { -1, 1 } do
			local from = Vector3.new(side * 0.4 * one.size.X, one.anchor.Y, one.from - 1) * scale
			local hand = one.anchor * scale + Vector3.new(side * 0.42, one.seat * scale + 0.72, -1.18)
			local path = Tack.rein(from, hand, CFrame.identity, one, scale, side)
			for i = 2, #path - 1 do
				local p = path[i] / scale
				local top = Saddles.top(one, p.Z)
				if top and (p.Y < top - 0.5 * p.X * p.X / (one.size.X / 2) - 1e-3 or (math.abs(p.Z - one.horn[1]) < one.horn[2] and p.Y < one.horn[3] - 1e-3 and math.abs(p.X) < one.horn[2] - 1e-3)) then
					through = `{name} x{scale}, point {i}`
				end
			end
		end
	end
end
check("never through the leather or the horn", through == nil, through)

print("-- loaded before anybody gets on")
do
	local parts = { Horse = {}, Cow = {}, Pig = {} }
	local loaded: { any }, tries = {}, 0
	local function animal(variant: string, owner: number): any
		return {
			Name = variant,
			IsA = function(_, what)
				return what == "Model"
			end,
			GetAttribute = function(_, name)
				return if name == "Variant" then variant else owner
			end,
		}
	end
	local came: any = nil
	local here = { animal("Cow_Holstein", 2), animal("Horse_Bay", 1), animal("Horse_Black", 1), animal("KingCobra_Black", 1) }
	local folder = { ChildAdded = { Connect = function(_, f)
		came = f
	end }, GetChildren = function()
		return here
	end }
	local things: { [string]: any } = {
		Players = { LocalPlayer = { UserId = 1 } },
		ReplicatedStorage = node("ReplicatedStorage"),
		ContentProvider = { PreloadAsync = function(_, list, told)
			tries += 1
			local good = tries ~= 1 -- the first one fails once
			told("", if good then "ok" else "no")
			if good then
				table.insert(loaded, list[1])
			end
		end },
	}
	luau.load(fs.readFile("src/client/SaddleReady.luau"), {
		debugName = "SaddleReady",
		environment = {
			game = { GetService = function(_, name)
				return things[name]
			end },
			workspace = { WaitForChild = function()
				return folder
			end },
			Enum = { AssetFetchStatus = { Success = "ok" } },
			task = { spawn = function(f, ...)
				f(...)
			end, defer = function(f, ...)
				f(...)
			end, wait = function() end },
			require = function()
				return { template = function(variant)
					return parts[string.match(variant, "^[^_]+")]
				end }
			end,
		},
	})().start()
	check("your own first, each kind once, again if it failed", #loaded == 2 and loaded[1] == parts.Horse and loaded[2] == parts.Cow and tries == 3, #loaded)
	came(animal("Pig_Pink", 2))
	came(animal("Cow_Bull", 1))
	check("  and those of animals that come later", #loaded == 3 and loaded[3] == parts.Pig, #loaded)
end

print(if failed == 0 then "all fine" else failed .. " failed")
if failed > 0 then
	error("failed")
end
