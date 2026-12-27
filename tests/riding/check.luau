-- Riding your own animals: the real FarmAnimalService, LeashService, RideService and
-- LevelService on a pretend server (tests/leaving/server.luau), and the rider's steering.
--   lune run tests/riding/check.luau
-- Whatever ends a ride, the player has to stand on their own legs again at their own speed,
-- and the animal has to be anchored, without a rider, and saved at its place on the farm.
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
local function near(a: number, b: number): boolean
	return math.abs(a - b) < 0.01
end

-------------------------------------------------------------------------------
-- The server's side
-------------------------------------------------------------------------------
local server, player, Riding
local HOME = { x = 5, z = -30, yaw = 0 }

local function start(animals: { any })
	local store = World.newStore()
	server = World.newServer(store)
	Riding = server.run("src/shared/Riding")
	local data = server.PlayerData.defaultData()
	data.landTier, data.barnTier = 2, 2
	data.barn = { x = 0, z = 20, yaw = 0 }
	data.levels.speed = { level = 7, xp = 3 }
	for i, one in animals do
		table.insert(data.animals, { uid = "a" .. i, variant = one[1], size = one[2], name = one[1], water = 9, food = 9, grow = 10, placed = one[3] or table.clone(HOME) })
	end
	store.saved.u_1 = roblox and require("@lune/serde").encode("json", server.PlayerData.serialize(data))
	-- One closed pen, 40 wide, round where the animals are.
	server.PlotService.penAt = function(_, x, z)
		return if math.abs(x) < 20 and z < -10 and z > -50 then { key = "pen", area = 1600 } else nil
	end
	local Vector2 = roblox.Vector2
	local corners = { Vector2.new(-20, -10), Vector2.new(20, -10), Vector2.new(20, -50), Vector2.new(-20, -50) }
	server.PlotService.fencesOf = function()
		local walls = {}
		for i, corner in corners do
			table.insert(walls, { a = corner, b = corners[i % 4 + 1] })
		end
		return walls
	end
	server.PlotService.pensOf = function()
		return nil
	end
	player = server.join(1)
	World.run(12)
	return store
end
local function animal(uid: string): any
	for _, one in server.animals() do
		if one:GetAttribute("AnimalUid") == uid then
			return one
		end
	end
	return nil
end
local function stand(x: number, z: number)
	player.Character:PivotTo(CFrame.new(1000 + x, 3, z))
end
local function ask(name: string, uid: string, on: boolean, seconds: number?): any
	local answer = nil
	server.ask(name, player, { uid = uid, on = on }, function(result)
		answer = result
	end)
	World.run(seconds or 6)
	return answer or { ok = false, error = "no answer" }
end
local function speed(): number
	return player.Character.humanoid.WalkSpeed
end
local function free(uid: string): string?
	local one, humanoid = animal(uid), player.Character.humanoid
	if one:GetAttribute("RiddenBy") ~= nil or player:GetAttribute("Riding") ~= nil then
		return "still ridden"
	elseif not one.inside[1].Anchored then
		return "not anchored"
	elseif humanoid.HipHeight ~= 2 then
		return "HipHeight " .. humanoid.HipHeight
	elseif player.Character:GetAttribute("RideSpeed") ~= nil then
		return "still fast"
	end
	return nil
end
local function atHome(uid: string, model: any): string?
	local rec = nil
	for _, one in server.PlayerData.get(player).animals do
		rec = if one.uid == uid then one else rec
	end
	local p = model:GetPivot().Position
	if model:GetAttribute("Leashed") then
		return "still on the leash"
	elseif math.abs(p.X - 1000) > 20 or p.Z > -10 or p.Z < -50 then
		return "it is at " .. tostring(p)
	elseif math.abs(rec.placed.x) > 20 or rec.placed.z > -10 or rec.placed.z < -50 then
		return "saved elsewhere"
	end
	return nil
end

print("-- getting on")
start({ { "Horse_Bay", 1 }, { "Cow_Holstein", 1.5 }, { "Chicken_White", 1 }, { "Anaconda_Green", 2 } })
local before = speed()
stand(5, -30)
local result = ask("RideAnimal", "a1", true)
local horse = animal("a1")
check("on the horse", result.ok and horse:GetAttribute("RiddenBy") == 1 and player:GetAttribute("Riding") == "a1", result.error)
check("  it hangs from the rider", horse.inside[1].Anchored == false and horse.inside[1].Massless == true)
check("  and is on the leash", horse:GetAttribute("Leashed") == true)
local humanoid = player.Character.humanoid
local seat = Riding.seat(horse)
check("  held up at its back", near(humanoid.HipHeight, seat.height + seat.lift + Riding.sitting(player.Character) - 1), humanoid.HipHeight)
check("  faster than on foot", speed() > before * 1.3 and speed() < before * 1.6, speed())
server.run("src/server/Services/LevelService").refreshRunSpeed(player)
check("  also after a level", speed() > before * 1.3)
check("asking again changes nothing", ask("RideAnimal", "a1", true).ok and server.run("src/server/Services/RideService").isOn(player, horse))

print("-- another one")
result = ask("RideAnimal", "a2", true)
local cow = animal("a2")
check("straight from the horse onto the cow", result.ok and cow:GetAttribute("RiddenBy") == 1, result.error)
check("  the horse is let go", horse:GetAttribute("RiddenBy") == nil and horse.inside[1].Anchored == true)
World.run(3)
check("  and home", atHome("a1", horse) == nil, atHome("a1", horse))
check("  the cow is slower", speed() > before and speed() < before * 1.3, speed())

print("-- getting off")
check("in its own pen", ask("RideAnimal", "a2", false).ok and free("a2") == nil, free("a2"))
check("  that was the walk", atHome("a2", cow) == nil, atHome("a2", cow))
check("  back at their own speed", near(speed(), before), speed())

result = ask("RideAnimal", "a1", true)
player.Character:PivotTo(CFrame.new(1400, 8, 300))
horse:PivotTo(CFrame.new(1400, 0, 300))
World.run(1)
check("far away it is still on", result.ok and horse:GetAttribute("RiddenBy") == 1, result.error)
check("getting off there", ask("RideAnimal", "a1", false).ok and free("a1") == nil, free("a1"))
check("  it stays with them on the leash", horse:GetAttribute("Leashed") == true and (horse:GetPivot().Position - Vector3.new(1400, 0, 300)).Magnitude < 20)
check("and on again from the leash", ask("RideAnimal", "a1", true).ok and horse:GetAttribute("RiddenBy") == 1)
check("taking off the leash also takes them off", ask("LeashAnimal", "a1", false).ok and free("a1") == nil and atHome("a1", horse) == nil, free("a1") or atHome("a1", horse))

print("-- what ends a ride by itself")
local function again(what: string): boolean
	stand(5, -30)
	World.run(1)
	local ok = ask("RideAnimal", "a1", true)
	if not ok.ok then
		check(what .. ": getting on", false, ok.error)
	end
	return ok.ok
end
again("teleport")
server.TravelService.leaving(player, 0)
check("a teleport: off before the player is moved", free("a1") == nil, free("a1"))
World.run(3)
check("  and the animal is home", atHome("a1", horse) == nil, atHome("a1", horse))

again("dying")
player.Character.humanoid.Health = 0
player.Character.humanoid.Died:Fire()
check("dying: off at once", free("a1") == nil, free("a1"))
server.respawn(player)
World.run(3)
check("  home after the respawn", atHome("a1", horse) == nil, atHome("a1", horse))

again("falling")
player.Character.root.Position = Vector3.new(1000, -450, 0)
World.run(3)
check("falling off the world: the animal isn't lost", free("a1") == nil and animal("a1") == horse and atHome("a1", horse) == nil, free("a1") or atHome("a1", horse))

again("putting away")
ask("StoreAnimal", "a1", false)
check("putting it in the inventory", player:GetAttribute("Riding") == nil and player.Character.humanoid.HipHeight == 2 and animal("a1") == nil)

print("-- who can't")
stand(5, -30)
result = ask("RideAnimal", "a3", true)
check("a small chicken", not result.ok and string.find(result.error, "too small", 1, true) ~= nil, result.error)
result = ask("RideAnimal", "a4", true)
check("a snake", not result.ok and string.find(result.error, "no back", 1, true) ~= nil, result.error)
stand(300, 300)
result = ask("RideAnimal", "a2", true)
check("from far off", not result.ok and string.find(result.error, "Walk up to", 1, true) ~= nil, result.error)
result = ask("RideAnimal", "nobody", true)
check("one that isn't theirs", not result.ok)
check("none of that left one out", animal("a2"):GetAttribute("Leashed") == nil and animal("a3"):GetAttribute("Leashed") == nil)

print("-- gates")
local function gate(x: number, y: number, z: number): any
	local base = { Name = "GateBase", Position = Vector3.new(1000 + x, y, z), IsA = function()
		return true
	end }
	local one: any = setmetatable({ Name = "BarnGate", isGate = true }, { __index = getmetatable(player).__index })
	one.attributes = { Label = "Fence gate" }
	function one.FindFirstChild(_, name)
		return if name == "GateBase" then base else nil
	end
	function one.FindFirstChildWhichIsA()
		return base
	end
	function one.GetChildren()
		return {}
	end
	function one.IsDescendantOf()
		return true
	end
	function one.GetBoundingBox()
		return CFrame.new(base.Position)
	end
	return setmetatable(one, getmetatable(player))
end
local BarnGate = server.run("src/shared/BarnGate")
local function open(one: any): any
	local answer: any = nil
	server.ask("OpenGate", player, { gate = one }, function(result)
		answer = result
	end)
	World.run(0.1)
	return answer
end
for _, size in { 1, 8 } do
	start({ { "Elephant_Gray", size, { x = 5, z = -30, yaw = 0 } } })
	stand(5, -30)
	local shut, far, loft = gate(5, 0, -44), gate(5, 0, -300), gate(5, 20 * size, -30)
	for _, one in { shut, far, loft } do
		server.tag(one, BarnGate.TAG)
	end
	check(size .. "x elephant: not on foot", not open(shut).ok and shut:GetAttribute("Open") == false)
	local on = ask("RideAnimal", "a1", true)
	check("  open from its back", on.ok and open(shut).ok and shut:GetAttribute("Open") == true, on.error)
	check("  and shut", open(shut).ok and shut:GetAttribute("Open") == false)
	check("  not one far away, or a floor up", not open(far).ok and not open(loft).ok)
	check("  nor something that is no gate", not open(gate(5, 0, -44)).ok and not open(nil).ok)
	shut:SetAttribute(BarnGate.HELD, true)
	open(shut)
	check("  one held open for a pen is left alone", shut:GetAttribute("Open") == false)
end

local store = start({ { "Horse_Bay", 1 } })
stand(5, -30)
ask("RideAnimal", "a1", true)
player.Character:PivotTo(CFrame.new(1400, 8, 300))
server.leave(player)
World.run(10)
local saved = store.read("u_1").animals[1]
check("leaving the game on its back: saved at home", saved.placed ~= nil and math.abs(saved.placed.x) < 20 and saved.placed.z < -10, saved.placed and saved.placed.z)
check("no errors on the server", #World.errors == 0, World.errors[1])

-------------------------------------------------------------------------------
-- The numbers
-------------------------------------------------------------------------------
print("-- which animals")
local Animals = server.run("src/shared/Animals")
local Seats = server.run("src/shared/Config/AnimalSeats")
for name in Animals.SPECIES do
	if not Seats[name] and name ~= "Anaconda" and name ~= "KingCobra" then
		check(name .. " has a seat", false)
	end
end
for name, one in Seats do
	local species = Animals.speciesOf(name)
	if not Animals.SPECIES[species] or #one.fits ~= 3 or one.fits[1] > one.fits[2] or one.fits[2] > one.fits[3] or not (one.bob.Idle and one.bob.Walk and one.bob.Run and one.bob.Flee) or one.height <= 0 then
		check(name .. "'s seat", false)
	end
end
local function fast(variant: string, size: number): number
	return Riding.speedFactor(Animals.build(variant, size))
end
check("a horse is faster than a tortoise", fast("Horse_Bay", 1) > fast("GiantTortoise_Green", 1) + 0.2)
check("a giant isn't faster than half as fast again", fast("Horse_Bay", 9) == 1.5, fast("Horse_Bay", 9))
check("none is slower than walking", fast("Duck_White", 0.5) > 1)

-------------------------------------------------------------------------------
-- The rider's side
-------------------------------------------------------------------------------
print("-- steering")
local anything: any
anything = setmetatable({}, { __index = function()
	return anything
end, __call = function()
	return anything
end })
local Client = luau.load(fs.readFile("src/client/Riding.luau"), {
	debugName = "Riding",
	environment = {
		game = anything,
		workspace = anything,
		script = anything,
		Enum = roblox.Enum,
		Vector3 = Vector3,
		CFrame = CFrame,
		require = function()
			return Riding
		end,
	},
})()
local AHEAD, BEHIND, LEFT = Vector3.new(0, 0, -1), Vector3.new(0, 0, 1), Vector3.new(-1, 0, 0)
local function go(yaw: number, pace: number, want: any, seconds: number): (number, number, number)
	local least = math.huge
	for _ = 1, math.round(seconds * 60) do
		yaw, pace = Client.steer(yaw, pace, want, 4, 1 / 60)
		least = math.min(least, pace)
	end
	return yaw, pace, least
end
local yaw, pace = go(0, 0, AHEAD, 1)
check("straight ahead: full speed", near(yaw, 0) and near(pace, 1), pace)
yaw, pace = go(0, 1, LEFT, 1)
check("to the left: it turns left", near(yaw, math.pi / 2) and near(pace, 1), yaw)
yaw = Client.steer(0, 1, LEFT, 4, 1 / 60)
check("  not all at once", yaw > 0 and yaw < 0.1, yaw)
local _, _, least = go(0, 1, BEHIND, 1.5)
check("round: slower, but it keeps going", least < 0.6 and least > 0.2, least)
yaw, pace = go(1, 1, Vector3.zero, 1)
check("letting go: it stops, facing the same way", near(yaw, 1) and pace == 0, pace)
_, pace = go(0, 0, AHEAD * 0.5, 1)
check("half a thumbstick: half as fast", near(pace, 0.5), pace)

local Gates = luau.load(fs.readFile("src/client/RideGates.luau"), {
	debugName = "RideGates",
	environment = { game = anything, script = anything, Vector2 = roblox.Vector2, Vector3 = Vector3, math = math, Enum = roblox.Enum, require = function()
		return BarnGate
	end },
})()
do
	local near1, near2, up, held = gate(0, 0, 6), gate(0, 0, 9), gate(0, 14, 1), gate(0, 0, 2)
	held:SetAttribute(BarnGate.HELD, true)
	local rider = Vector3.new(1000, 85, 0)
	check("the nearest gate, however high up they sit", Gates.nearest({ near2, up, held, near1 }, rider, 0, 12) == near1)
	check("none in reach", Gates.nearest({ near1, near2 }, rider, 0, 5) == nil)
end

print("-- up and down with its back")
local function pose(variant: string, size: number): (string, string?, number)
	return Riding.pose(Riding.seat(Animals.build(variant, size)))
end
check("a goat: legs close to it", pose("Goat_White", 1) == "Mount_Close", pose("Goat_White", 1))
check("a hippo is too wide to straddle", pose("Hippo_Grey", 1) == "Mount_Front", pose("Hippo_Grey", 1))
check("so is a giant horse", pose("Horse_Bay", 8) == "Mount_Front", pose("Horse_Bay", 8))
do
	-- Growing, the legs only ever go further out, without a jump until they go ahead.
	local place = { Mount_Close = 0, Mount_Round = 1, Mount_Broad = 2, Mount_Front = 3 }
	local before, wrong = 0, nil
	for size = 0.3, 3, 0.01 do
		local one, other, k = pose("Horse_Bay", size)
		local now = place[one] + (if other then k else 0)
		if now < before - 1e-6 or (now ~= 3 and now > before + 0.2) or (other and place[other] ~= place[one] + 1) then
			wrong = wrong or size
		end
		before = now
	end
	check("the bigger, the further out", wrong == nil and before == 3, wrong)
end

-- Roblox plays a move of the hips `real` times as large as the clip has it. Whatever the
-- animal, the size and the gait, the rider has to go up and down as its back does.
local function off(variant: string, size: number, gait: string, real: number, guess: number): number
	local at = Riding.seat(Animals.build(variant, size))
	local stretch, bob = guess, at.bob[gait]
	local worst = 0
	for i = 0, 240 do
		local u = i % 60 / 60
		local weight, _, t, up = Client.bob(at, gait, 1.2, 0.6 * u, 0.6, stretch)
		local wave = math.sin(2 * math.pi * t)
		local clips = Riding.BOB * (weight * wave + up)
		if math.abs(wave) > 0.7 then
			stretch = Client.learn(stretch, clips * real, clips)
		end
		if i >= 180 then
			local back = at.scale * (bob.up + bob.studs * math.sin(2 * math.pi * (bob.times * u + bob.phase)))
			worst = math.max(worst, math.abs(clips * real - back))
		end
	end
	return worst
end
local worst, which = 0, ""
for name in Seats do
	local variant = Animals.build(name, 1) and name
	for _, size in { 1, 3, 8, 14 } do
		local high = Riding.seat(Animals.build(variant, size)).height / 2
		for _, gait in { "Idle", "Walk", "Run", "Flee" } do
			local much = off(variant, size, gait, math.max(1, high), math.max(1, high))
			if much > worst then
				worst, which = much, `{name} {size}x {gait}`
			end
		end
	end
end
check("every animal at every size and gait: on its back all the time", worst < 0.02, `{which}: {worst}`)
check("also where Roblox doesn't stretch it", off("Hippo_Grey", 8, "Run", 1, 17) < 0.1, off("Hippo_Grey", 8, "Run", 1, 17))
check("  or by something else", off("Horse_Bay", 3, "Run", 5, 9) < 0.1, off("Horse_Bay", 3, "Run", 5, 9))
check("nothing to measure: nothing learned", Client.learn(17, 0.01, 0) == 17 and Client.learn(17, 0.001, 0.0001) == 17)

-- The seats must not move the hips: Roblox would throw them up by the height of the animal.
do
	local wrong, seats = nil, 0
	for name, clip in server.run("src/shared/Clips/Mount").clips do
		if name ~= "Mount_Bob" and name ~= "Mount_Lift" then
			seats += 1
			for _, key in clip.keys do
				local hips = key.poses.LowerTorso
				if hips and (hips[4] ~= 0 or hips[5] ~= 0 or hips[6] ~= 0) then
					wrong = name
				end
			end
		end
	end
	check("the four seats leave the hips where they are", seats == 4 and wrong == nil, wrong or seats)
end

print(if failed == 0 then "all fine" else failed .. " failed")
if failed > 0 then
	error("riding checks failed")
end
