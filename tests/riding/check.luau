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
	-- They stay where they are put: how far one had wandered off would decide what follows.
	server.run("src/shared/PenWalk").leg = function()
		return nil, 0, true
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
	elseif humanoid.JumpHeight ~= 7.2 or humanoid.JumpPower ~= 50 then
		return "JumpHeight " .. humanoid.JumpHeight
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
check("  held up at its back", near(humanoid.HipHeight, seat.height + seat.lift + seat.saddle + Riding.sitting(player.Character) - 1), humanoid.HipHeight)
local onHorse = humanoid.JumpHeight
check("  jumps higher than on foot, by height and by power", onHorse > 7.2 * 1.2 and near(humanoid.JumpPower ^ 2 / 50 ^ 2, onHorse / 7.2), onHorse)
check("  faster than on foot", speed() > before * 1.3 and speed() < before * 1.6, speed())
server.run("src/server/Services/LevelService").refreshRunSpeed(player)
check("  also after a level", speed() > before * 1.3)
check("asking again changes nothing", ask("RideAnimal", "a1", true).ok and server.run("src/server/Services/RideService").isOn(player, horse))

print("-- another one")
result = ask("RideAnimal", "a2", true)
local cow = animal("a2")
check("straight from the horse onto the cow", result.ok and cow:GetAttribute("RiddenBy") == 1, result.error)
check("  its own jump, not on top of the horse's", near(humanoid.JumpHeight, 7.2 * Riding.jumpFactor(cow)), humanoid.JumpHeight)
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

-- Roblox deletes what falls to the bottom of the world, before the server has seen it fall.
local function deleted(what: string, model: any)
	local rec = server.PlayerData.get(player).animals[1]
	local size, name = rec.size, rec.name
	for _, part in model.inside do
		part:Destroy()
	end
	if what == "all of it" then
		model:Destroy()
	else
		player.Character.humanoid.Died:Fire()
	end
	server.respawn(player)
	World.run(3)
	local new = animal("a1")
	check(what .. " deleted under its rider: a new one stands on the farm", new ~= nil and new ~= model and free("a1") == nil and atHome("a1", new) == nil, if new then free("a1") or atHome("a1", new) else "it is gone")
	check("  the same animal, once", new ~= nil and new:GetAttribute("Size") == size and rec.name == name and #server.animals() == 4 and #server.PlayerData.get(player).animals == 4, #server.animals())
	horse = new
end
again("deleted")
deleted("all of it", horse)
again("deleted in part")
deleted("a part", horse)
check("  and it can be ridden again", again("anew") and horse:GetAttribute("RiddenBy") == 1)

print("-- through the ground")
do
	local Ground = server.run("src/shared/Util/Ground")
	local root = player.Character.root
	local lift = seat.height + seat.lift + seat.saddle + Riding.sitting(player.Character)
	Ground.override = function()
		return 0
	end
	root.Position, root.CFrame = Vector3.new(1005, -60, -30), CFrame.new(1005, -60, -30)
	root.AssemblyLinearVelocity = Vector3.new(0, -150, 0)
	World.run(0.3)
	check("under the map: back on top, still riding", near(root.CFrame.Position.Y, lift + 0.2) and root.AssemblyLinearVelocity.Y == 0 and horse:GetAttribute("RiddenBy") == 1, root.CFrame.Position)
	Ground.override = nil
	root.Position = Vector3.new(1005, -200, -30)
	root.AssemblyLinearVelocity = Vector3.new(0, -400, 0)
	World.run(0.3)
	check("falling fast: off long before the bottom", free("a1") == nil, free("a1"))
	root.AssemblyLinearVelocity = Vector3.zero
	World.run(3)
	check("  and home", animal("a1") == horse and atHome("a1", horse) == nil, atHome("a1", horse))
end

print("-- the check against flying")
do
	local watch = server.real("AdminService")._watch
	local root = player.Character.root
	local lift = seat.height + seat.lift + seat.saddle + Riding.sitting(player.Character)
	server.workspace.Raycast = function(_, from)
		return { Position = Vector3.new(from.X, 0, from.Z) }
	end
	local clock = 0
	local function hang(who: any)
		table.clear(server.told)
		who.Character.root.Position = Vector3.new(1005, 60, -30)
		who.Character:PivotTo(CFrame.new(1005, 60, -30))
		for _ = 0, 4 do -- the last one is when it steps in
			watch(who, clock)
			clock += 1
		end
	end
	hang(player)
	check("on foot: put on the ground and told", near(root.CFrame.Position.Y, 4) and #server.told == 1, root.CFrame.Position)
	again("in the air")
	hang(player)
	check("riding: put down at the animal's height, not told off", near(root.CFrame.Position.Y, lift + 0.2) and #server.told == 0 and horse:GetAttribute("RiddenBy") == 1, root.CFrame.Position)
	local friend = server.join(2)
	World.run(3)
	stand(5, -30)
	friend.Character:PivotTo(CFrame.new(1007, 3, -30))
	server.ask("HopOn", friend, { rider = 1 })
	World.run(0.2)
	check("a passenger", friend:GetAttribute(Riding.WITH) == 1)
	hang(friend)
	check("  is left alone", near(friend.Character.root.CFrame.Position.Y, 60) and #server.told == 0 and friend:GetAttribute(Riding.WITH) == 1, friend.Character.root.CFrame.Position)
	server.leave(friend)
	server.workspace.Raycast = function() end
	stand(5, -30)
	ask("RideAnimal", "a1", false)
	World.run(3)
end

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
	local base = { Name = "GateBase", Position = Vector3.new(1000 + x, y, z), CFrame = CFrame.new(1000 + x, y, z), IsA = function()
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

print("-- passengers")
do
	start({ { "Horse_Bay", 1 }, { "Goat_White", 1 }, { "Hippo_Grey", 8 } })
	local friends = { server.join(2), server.join(3) }
	World.run(3)
	local function send(who: any, name: string, payload: any): any
		local answer: any = nil
		server.ask(name, who, payload, function(result)
			answer = result
		end)
		World.run(0.1)
		return answer
	end
	local function hop(who: any): any
		who.Character:PivotTo(CFrame.new(1007, 3, -30))
		return send(who, "HopOn", { rider = 1 })
	end
	local function off(who: any): string?
		local humanoid = who.Character.humanoid
		if who:GetAttribute(Riding.WITH) ~= nil or who:GetAttribute(Riding.PLACE) ~= nil then
			return "still with them"
		elseif humanoid.HipHeight ~= 2 or humanoid.Sit then
			return "still sitting"
		elseif (who.Character.root.RootPriority or 0) ~= 0 then
			return "still light"
		end
		return nil
	end
	local one, two = friends[1], friends[2]
	stand(5, -30)
	check("nobody rides yet", not hop(one).ok)
	check("on a goat", ask("RideAnimal", "a2", true).ok)
	check("  no room for another", not hop(one).ok and off(one) == nil)
	check("on a horse", ask("RideAnimal", "a1", true).ok)
	local ridden = animal("a1")
	local result = hop(one)
	check("  one fits behind", result.ok and one:GetAttribute(Riding.WITH) == 1 and one:GetAttribute(Riding.PLACE) == 1 and one.Character.humanoid.Sit == true, result.error)
	check("  the animal knows", ridden:GetAttribute(Riding.GUESTS) == 1)
	local gap = player.Character.root.CFrame:PointToObjectSpace(one.Character.root.Position)
	check("  right behind, not in the rider", math.abs(gap.X) < 0.01 and gap.Z > 1.5 and gap.Z < 2.7 and math.abs(gap.Y) < 0.6, gap)
	check("  asking again changes nothing", hop(one).ok and ridden:GetAttribute(Riding.GUESTS) == 1)
	check("  no room for a third", not hop(two).ok and two:GetAttribute(Riding.WITH) == nil)
	check("a passenger can't be ridden along with", not send(two, "HopOn", { rider = 2 }).ok and not send(player, "HopOn", { rider = 1 }).ok)
	check("getting off: beside it, and their client knows where", send(one, "HopOff", {}).ok and typeof(one:GetAttribute(Riding.SPOT)) ~= "nil" and off(one) == nil and ridden:GetAttribute(Riding.GUESTS) == nil, off(one))
	check("  back on the ground, beside it", (one.Character.root.Position - ridden:GetPivot().Position).Magnitude < 8 and one.Character.root.Position.Y < 5, one.Character.root.Position)
	check("  now the other fits", hop(two).ok)
	two.Character.humanoid.Sit = false
	two.Character.humanoid.GetPropertyChangedSignal():Fire()
	check("  jumping gets off too", off(two) == nil, off(two))

	print("-- the ride ends")
	local function both(): boolean
		stand(5, -30)
		World.run(1)
		return ask("RideAnimal", "a3", true).ok and hop(one).ok and hop(two).ok
	end
	check("two on a giant hippo", both() and two:GetAttribute(Riding.PLACE) == 2)
	server.TravelService.leaving(player, 0)
	check("the rider teleports: both off, not taken along", off(one) == nil and off(two) == nil and free("a3") == nil, off(one) or off(two) or free("a3"))
	check("  beside each other", (one.Character.root.Position - two.Character.root.Position).Magnitude > 2)
	World.run(3)
	check("the rider gets off", both() and ask("RideAnimal", "a3", false).ok and off(one) == nil and off(two) == nil, off(one) or off(two))
	check("a passenger teleports: only they go", both() and (server.TravelService.leaving(one, 0) or true) and off(one) == nil and off(two) ~= nil and free("a3") ~= nil)
	one.Character:PivotTo(CFrame.new(5000, 3, 0))
	World.run(1)
	check("  the animal stays with its rider", (animal("a3"):GetPivot().Position - player.Character.root.Position).Magnitude < 60)

	print("-- My Farm and Market")
	check("both on again", hop(one).ok and off(two) ~= nil)
	local mount, root = animal("a3"), player.Character.root
	local spot = CFrame.new(300, 0, 44)
	check("the rider travels with everybody on", server.RideService.travel(player, spot) and off(one) ~= nil and off(two) ~= nil and free("a3") ~= nil and mount:GetAttribute("Leashed") == true)
	local at = root.CFrame.Position
	check("  with room: right there", near(at.X, 300) and at.Z >= 44 and at.Z < 68 and at.Y > 3, at)
	check("  their client turns along", near(player:GetAttribute(Riding.FACING).X, 0))
	World.run(3)
	check("  and the ride goes on", free("a3") ~= nil and off(one) ~= nil and mount:GetAttribute("Loose") == nil)
	-- Stalls on everything nearer than 40 studs behind the spot.
	server.workspace.Blockcast = function(_, from)
		return if from.Z < 84 then {} else nil
	end
	server.RideService.travel(player, spot)
	check("  no room: further back", near(root.CFrame.Z - at.Z, 40) and near(root.CFrame.X, 300), root.CFrame.Position)
	server.workspace.Blockcast = function()
		return {}
	end
	server.RideService.travel(player, spot)
	check("  nowhere any room: where they'd go on foot", near(root.CFrame.Z, at.Z), root.CFrame.Position)
	server.workspace.Blockcast = function() end
	check("who doesn't ride goes on foot", not server.RideService.travel(one, spot))
	server.RideService.hopOff(one, false)
	check("  no errors", #World.errors == 0, World.errors[1])

	server.leave(two)
	check("a passenger leaves the game", animal("a3"):GetAttribute(Riding.GUESTS) == nil)
	check("riding alone: the passenger gets off", hop(one).ok and send(player, "RideAlone", { alone = true }).ok and off(one) == nil, off(one))
	check("  and nobody gets on", not hop(one).ok)
	send(player, "RideAlone", { alone = false })
	check("  until they may again", hop(one).ok)
	ask("StoreAnimal", "a3", false)
	check("the animal is put away under them", off(one) == nil, off(one))
	check("no errors on the way", #World.errors == 0, World.errors[1])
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
	if not Animals.SPECIES[species] or #one.fits ~= 4 or one.fits[1] > one.fits[2] or one.fits[2] > one.fits[3] or one.fits[3] > one.fits[4] or not (one.bob.Idle and one.bob.Walk and one.bob.Run and one.bob.Flee) or one.height <= 0 then
		check(name .. "'s seat", false)
	end
end
local function fast(variant: string, size: number): number
	return Riding.speedFactor(Animals.build(variant, size))
end
check("a horse is faster than a tortoise", fast("Horse_Bay", 1) > fast("GiantTortoise_Green", 1) + 0.2)
check("a giant isn't faster than half as fast again", fast("Horse_Bay", 9) == 1.5, fast("Horse_Bay", 9))
check("none is slower than walking", fast("Duck_White", 0.5) > 1)
do
	local function high(variant: string, size: number): number
		return Riding.jumpFactor(Animals.build(variant, size))
	end
	local last = 0
	for _, size in { 0.5, 1, 2, 4, 8 } do
		local now = high("Horse_Bay", size)
		check(`a {size}x horse jumps higher than a smaller one`, now > last and now >= 1, now)
		last = now
	end
	check("an elephant higher than a horse", high("Elephant_Gray", 1) > high("Horse_Bay", 1) + 0.5, high("Elephant_Gray", 1))
	check("a small one as high as on foot", high("Duck_White", 1) == 1, high("Duck_White", 1))
	-- The check against flying may not take it for that (AdminService: MAX_AIR_TIME).
	local most = high("Elephant_Gray", 12)
	check("the biggest is back down soon", most == 5 and 2 * math.sqrt(2 * 7.2 * most / 196.2) < 1.5, most)
end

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
Riding.WIDE = false
check("a rhino, before Mount_Wide is uploaded: legs ahead", pose("Rhino_Gray", 1) == "Mount_Front" and pose("Horse_Bay", 1.5) == "Mount_Broad", pose("Rhino_Gray", 1))
Riding.WIDE = true
do
	local one, other, k = pose("Rhino_Gray", 1)
	check("  and with it: round its sides", one == "Mount_Broad" and other == "Mount_Wide" and k > 0.9, `{one} {other} {k}`)
end
check("an elephant is too wide to straddle", pose("Elephant_Gray", 1) == "Mount_Front", pose("Elephant_Gray", 1))
check("so is a giant horse", pose("Horse_Bay", 8) == "Mount_Front", pose("Horse_Bay", 8))
do
	-- Growing, the legs only ever go further out, without a jump until they go ahead.
	local place = { Mount_Close = 0, Mount_Round = 1, Mount_Broad = 2, Mount_Wide = 3, Mount_Front = 4 }
	local before, wrong = 0, nil
	for size = 0.3, 5, 0.01 do
		local one, other, k = pose("Horse_Bay", size)
		local now = place[one] + (if other and one ~= "Mount_Front" then k else 0)
		if now < before - 1e-6 or (now ~= 4 and now > before + 0.2) or (other and one ~= "Mount_Front" and place[other] ~= place[one] + 1) then
			wrong = wrong or size
		end
		before = now
	end
	check("the bigger, the further out", wrong == nil and before == 4, wrong)
end

-- Roblox plays a move of the hips `real` times as large as the clip has it. Whatever the
-- animal, the size and the gait, the rider has to move as its back does, in all six ways.
local function off(variant: string, size: number, gait: string, real: number, guess: number, place: number?): number
	local model = Animals.build(variant, size)
	local at = if place then Riding.guestSeat(model, place) else Riding.seat(model)
	local stretch, bob = guess, at.bob[gait]
	local reach = Client.reach(at, stretch)
	local worst = 0
	for i = 0, 240 do
		local u = i % 60 / 60
		local function played(weight: number): number -- as Roblox does: nothing under 0.001
			local set = Client.playable(weight)
			return if set < 0.001 then 0 else set
		end
		local moves, up = Client.moves(at, gait, 1.2, 0.6 * u, 0.6, stretch, reach)
		local function sine(n: number): number
			return played(moves[n].weight) * math.sin(2 * math.pi * moves[n].at)
		end
		local clips = reach.bob * (sine(1) + sine(2) + played(up))
		if math.abs(math.sin(2 * math.pi * moves[1].at)) > 0.7 then
			stretch = Client.learn(stretch, clips * real, clips)
			reach = Client.reach(at, stretch, reach)
		end
		if i >= 180 then
			local function back(n: number): number
				local wave = bob.waves[n]
				return wave[2] * math.sin(2 * math.pi * (wave[1] * u + wave[3]))
			end
			worst = math.max(worst, math.abs(clips * real - at.scale * (bob.up + back(1) + back(2))))
			for n = 3, 4 do
				worst = math.max(worst, math.abs(reach.bob * sine(n) * real - at.scale * back(n)))
			end
			for n = 5, 6 do
				worst = math.max(worst, math.abs(reach.tilt * sine(n) - back(n)) / 10)
			end
		end
	end
	return worst
end
local worst, which, heavy, heaviest = 0, "", 0, ""
local old, oldest = 0, ""
for name in Seats do
	for _, size in { 1, 3, 8, 12 } do
		local model = Animals.build(name, size)
		local high = math.max(1, Riding.seat(model).height / 2)
		for _, gait in { "Idle", "Walk", "Run", "Flee" } do
			for _, real in { 1, high } do -- with the newer avatar joints, and the old ones
				local much = off(name, size, gait, real, high)
				if real > 1 and much / size > old then
					old, oldest = much / size, `{name} {size}x {gait}, {real} times`
				elseif real == 1 and much > worst then
					worst, which = much, `{name} {size}x {gait}`
				end
			end
			-- Together over 1, and Roblox would make all of them smaller.
			local moves, up = Client.moves(Riding.seat(model), gait, 1, 0, 1, 1, Client.reach(Riding.seat(model), 1))
			for _, move in moves do
				up += move.weight
			end
			if up > heavy then
				heavy, heaviest = up, `{name} {size}x {gait}`
			end
		end
	end
end
check("every animal at every size and gait: on its back all the time", worst < 0.1, `{which}: {worst}`)
-- There the least that Roblox plays is stretched too: 0.0005 of 4 studs, 60 times as large.
check("  with the old joints, for its size", old < 0.03, `{oldest}: {old}`)
check("  also where Roblox does something in between", off("Horse_Bay", 3, "Run", 5, 9) < 0.05, off("Horse_Bay", 3, "Run", 5, 9))
check("  and a passenger", off("Hippo_Grey", 8, "Idle", 1, 17, 3) < 0.05, off("Hippo_Grey", 8, "Idle", 1, 17, 3))
check("the clips are never too heavy together", heavy < 1, `{heaviest}: {heavy}`)
check("nothing to measure: nothing learned", Client.learn(17, 0.001, 0) == 17 and Client.learn(17, 0.001, 0.00001) == 17)
do
	local moves, up = Client.moves(Riding.seat(Animals.build("Horse_Bay", 1)), nil, 0, 0, 0, 1, Riding.SMALL)
	check("no gait yet: nothing moves", #moves == 6 and moves[1].weight == 0 and up == 0)
end

print("-- the joint of the hips")
do
	local Hips = server.run("src/shared/Util/Hips")
	local function body(class: string?): any
		local function part(name: string, cframe: any): any
			return { Name = name, CFrame = cframe, Size = Vector3.new(2, 0.4, 1), IsA = function(_, what)
				return what == "BasePart"
			end }
		end
		local root, lower = part("HumanoidRootPart", CFrame.new(50, 20, 9) * CFrame.Angles(0, 1, 0)), part("LowerTorso", nil)
		root.Size = Vector3.new(2, 2, 1)
		local joint = { C0 = CFrame.new(0, -1, 0), C1 = CFrame.new(0, -0.2, 0), IsA = function(_, what)
			return what == class
		end }
		-- Held up by 0.3, and leaning.
		lower.CFrame = root.CFrame * joint.C0 * CFrame.new(0, 0.3, 0) * CFrame.Angles(0.2, 0, 0) * joint.C1:Inverse()
		function lower.FindFirstChild(_, name)
			return if name == "Root" and class then joint else nil
		end
		return { FindFirstChild = function(_, name)
			return if name == "LowerTorso" then lower elseif name == "HumanoidRootPart" then root else nil
		end }
	end
	for _, class in { "Motor6D", "AnimationConstraint" } do
		local one = body(class)
		check(class .. ": how high they sit, and how far they are lifted", near(Hips.sitting(one), 1) and math.abs(Hips.up(one) - 0.3) < 1e-4, Hips.up(one))
	end
	local none = body(nil)
	check("neither: half the root part", Hips.sitting(none) == 1 and Hips.up(none) == nil)
end

local function guests(variant: string, size: number): number
	return Riding.guests(Animals.build(variant, size))
end
check("room behind the rider: a horse 1, a goat none, a giant 7", guests("Horse_Bay", 1) == 1 and guests("Goat_White", 1) == 0 and guests("Hippo_Grey", 8) == 7, guests("Hippo_Grey", 8))
do
	local wrong = nil
	for name in Seats do
		local before = 0
		for size = 1, 14 do
			local model = Animals.build(name, size)
			local n = Riding.guests(model)
			local at = Riding.seat(model)
			for i = 1, n do
				local seat = Riding.guestSeat(model, i)
				-- Never into the one ahead, and on its back wherever that goes.
				if not seat or seat.z - at.z < 1.59 or seat.height < Riding.MIN_SEAT * 0.6 then
					wrong = `{name} {size}x place {i}`
				end
				at = seat
			end
			if n < before - 2 then
				wrong = `{name} {size}x has room for {n}, {size - 1}x for {before}`
			end
			before = n
		end
	end
	check("everybody has a place of their own", wrong == nil, wrong)
	local model = Animals.build("Horse_Bay", 1)
	local rows, seat = Seats.Horse.behind, Riding.guestSeat(model, 1)
	local low, high = math.min(rows[2].height, rows[3].height), math.max(rows[2].height, rows[3].height)
	check("between two measured places: between their heights", seat.height >= low - 1e-6 and seat.height <= high + 1e-6 and seat.bob.Run.waves[1][1] == rows[2].bob.Run.waves[1][1], seat.height)
end

-- The seats must not move the hips: Roblox would throw them up by the height of the animal.
do
	local wrong, seats = nil, 0
	for name, clip in server.run("src/shared/Clips/Mount").clips do
		if name == "Mount_Close" or name == "Mount_Round" or name == "Mount_Broad" or name == "Mount_Wide" or name == "Mount_Front" or name == "Mount_Uphill" or name == "Mount_Downhill" then
			seats += 1
			for _, key in clip.keys do
				local hips = key.poses.LowerTorso
				if hips and (hips[4] ~= 0 or hips[5] ~= 0 or hips[6] ~= 0) then
					wrong = name
				end
			end
		end
	end
	check("the seven seats leave the hips where they are", seats == 7 and wrong == nil, wrong or seats)
end

print("-- a passenger's own client puts them beside it")
do
	local from, spot = Vector3.new(0, 12, 0), Vector3.new(5, 3, 0)
	check("still on its back: over they go", Client.still(from, Vector3.new(0.4, 11, 0.2), spot))
	check("  also when they dropped straight down", Client.still(from, Vector3.new(0, 3, 0), spot))
	check("  not once they are there, or walk on", not Client.still(from, spot, spot) and not Client.still(from, Vector3.new(9, 3, 2), spot))
end

print("-- one jump at a time")
do
	-- A jump as Roblox does it, holding the button all the way, on ground that rises by `slope` studs/s.
	local function jumps(fps: number, slope: number, seconds: number): number
		local y, rise, ground, jumped, still, count = 0, 0, 0, nil :: number?, 0, 0
		local now, dt = 0, 1 / fps
		while now < seconds do
			still = if math.abs(rise) < 0.5 then still + dt else 0
			if Client.isDown(if jumped then now - jumped else nil, if y - ground < 1 then y - ground else nil, rise, still) then
				count += 1
				jumped, rise = now, 50
			end
			for _ = 1, 8 do
				ground += slope * dt / 8
				rise -= 196.2 * dt / 8
				y += rise * dt / 8
				if y <= ground then
					y, rise = ground, slope
				end
			end
			now += dt
		end
		return count
	end
	-- As many as fit in, each all the way up and down; a frame late at every landing.
	local function fit(fps: number, slope: number, count: number): boolean
		local air = 2 * (50 - slope) / 196.2
		return count <= math.ceil(3 / air) and count >= math.floor(3 / (air + 2 / fps))
	end
	for _, fps in { 20, 30, 60, 144 } do
		local count = jumps(fps, 0, 3)
		check(`holding jump for 3 s at {fps} frames/s: only from the ground`, fit(fps, 0, count), count)
	end
	local count = jumps(60, 15, 3)
	check("  also uphill, and it can still jump there", fit(60, 15, count), count)
	check("just pushed off: not again", not Client.isDown(0.02, 0.3, 45, 0))
	check("in the air: not again, up or down", not Client.isDown(0.25, 6, 1, 0) and not Client.isDown(0.4, nil, -20, 0))
	check("off a ledge without a jump: not in the air either", not Client.isDown(nil, nil, -20, 0))
	check("running over bumps: any time", Client.isDown(nil, 0.4, 12, 0) and Client.isDown(nil, -0.3, -12, 0))
	check("standing on an edge with nothing under its middle", Client.isDown(nil, nil, 0, 0.3) and Client.isDown(1, nil, 0, 0.3))
end

print("-- other players on the animal, as each of them sees it")
do
	-- One client. Its animal is at its own point of its stride, and every few frames something comes
	-- in for the clips the others play on their own client, where the animal is elsewhere in it.
	-- Per frame: what came in, Roblox poses everyone, then our Heartbeat.
	local Priority = roblox.Enum.AnimationPriority
	local function watch(me: number, real: number): (number, number, number)
		local model = Animals.build("Horse_Bay", 5)
		model:SetAttribute("AnimalUid", "a1")
		model:SetAttribute(Riding.RIDER, 1)
		local folder = { FindFirstChild = nil, GetChildren = function()
			return { model }
		end }
		model.Parent = folder
		local STUDIO = { Mount_Rock = true, Mount_Roll = true }
		local function track(on: { any }, id: string, priority: any): any
			local one: any = { id = id, Animation = { AnimationId = "id:" .. id }, Length = 1, Speed = 1, TimePosition = 0, WeightCurrent = 0, WeightTarget = 0, Priority = priority }
			function one:Play(_, weight)
				self.WeightCurrent, self.WeightTarget, self.on = weight or 1, weight or 1, true
			end
			function one:AdjustWeight(weight)
				self.WeightCurrent, self.WeightTarget = weight, weight
			end
			function one:AdjustSpeed(speed)
				self.Speed = speed
			end
			function one:Stop()
				self.on, self.WeightCurrent, self.WeightTarget = false, 0, 0
			end
			function one:Destroy() end
			table.insert(on, one)
			return one
		end
		local everyone, steps = {}, {}
		for id = 1, 4 do -- the last one stands by
			local on: { any } = {}
			local animator = { GetPlayingAnimationTracks = function()
				local playing = {}
				for _, one in on do
					if one.on then
						table.insert(playing, one)
					end
				end
				return playing
			end }
			local humanoid: any = { HipHeight = 7, on = on, StateChanged = { Connect = function() end } }
			function humanoid.FindFirstChildOfClass()
				return animator
			end
			function humanoid.SetStateEnabled() end
			function humanoid.GetState() end
			local root = { Position = Vector3.zero, Size = Vector3.one, AssemblyLinearVelocity = Vector3.zero, Parent = true, IsA = function()
				return true
			end }
			local character = { hips = 0, Parent = true }
			function character.FindFirstChildOfClass()
				return humanoid
			end
			function character.FindFirstChild(_, name)
				return if name == "HumanoidRootPart" then root else nil
			end
			local attributes = if id == 1 then { [Riding.RIDING] = "a1" } elseif id == 4 then {} else { [Riding.WITH] = 1, [Riding.PLACE] = id - 1 }
			everyone[id] = { UserId = id, Character = character, on = on, Move = function() end, GetAttribute = function(_, name)
				return (attributes :: any)[name]
			end }
		end
		local stride = { Speed = 1, TimePosition = 0, Length = 0.6 }
		local function connect(_, fn)
			table.insert(steps, fn)
			return { Disconnect = function() end }
		end
		local modules: any = {
			Riding = Riding,
			Animals = Animals,
			AnimalAnimator = { playing = function()
				return "Run", stride
			end },
			AnimationLibrary = {
				contentId = function(name)
					return "id:" .. name
				end,
				loadClip = function(humanoid, name)
					local move = string.find(name, "Bob") or string.find(name, "Sway") or string.find(name, "Surge") or string.find(name, "Lift") or STUDIO[name] or STUDIO[string.gsub(name, "_Small", "")]
					return track(humanoid.on, name, if move then Priority.Action2 else Priority.Action)
				end,
			},
			Hips = { up = function(character)
				return character.hips
			end },
			Flight = { setEnabled = function() end },
			Net = {},
			KeepWalking = { vector = function()
				return Vector3.zero
			end },
		}
		local function named(name: string): any
			return setmetatable({ name = name }, { __index = function(self, key)
				if key == "WaitForChild" then
					return function(_, child)
						return named(child)
					end
				elseif key == "Parent" then
					return self
				end
				return named(key)
			end })
		end
		local players = { LocalPlayer = everyone[me], PlayerRemoving = { Connect = connect }, GetPlayers = function()
			return everyone
		end, GetPlayerByUserId = function(_, id)
			return everyone[id]
		end }
		local beat: any, look: any
		local services: any = {
			Players = players,
			ReplicatedStorage = named("ReplicatedStorage"),
			RunService = { Heartbeat = { Connect = function(_, fn)
				beat = fn
			end }, BindToRenderStep = function(_, _, _, fn)
				look = fn
			end },
		}
		local clock, made, faced = 0, {}, nil
		everyone[me].GetAttributeChangedSignal = function()
			return { Connect = function(_, fn)
				faced = fn
			end }
		end
		local One = luau.load(fs.readFile("src/client/Riding.luau"), {
			debugName = "Riding",
			environment = {
				game = { GetService = function(_, name)
					return services[name]
				end },
				workspace = { CurrentCamera = { CFrame = model:GetPivot() }, FindFirstChild = function()
					return folder
				end, Raycast = function() end },
				RaycastParams = { new = function()
					return {}
				end },
				script = named("script"),
				Enum = roblox.Enum,
				Vector3 = Vector3,
				CFrame = CFrame,
				Instance = { new = function(class)
					made[class] = { Destroy = function() end }
					return made[class]
				end },
				task = { delay = function() end },
				os = { clock = function()
					return clock
				end },
				require = function(module)
					return modules[module.name]
				end,
			},
		})()
		-- What the others send of themselves.
		local sent: { [number]: { any } } = {}
		for id = 1, 3 do
			if id ~= me then
				sent[id] = {}
				track(everyone[id].on, "Mount_Broad", Priority.Action):Play(0, 1)
				for i, move in Riding.MOVES do
					sent[id][i] = track(everyone[id].on, move.clip .. "_Small", Priority.Action2)
					sent[id][i]:Play(0, 0.0001)
				end
				track(everyone[id].on, "Mount_Lift_Small", Priority.Action2):Play(0, 0.0001)
			end
		end
		if me ~= 1 then
			everyone[1].bag = track(everyone[1].on, "Feed_Hold", Priority.Action3)
			everyone[1].bag:Play(0, 1)
		end
		One.start(everyone[me], function()
			return false
		end)
		-- As Roblox mixes them: by priority, and what is left over goes to the ones below.
		local function hips(on: { any }): number
			local left, sum = 1, 0
			for _, level in { Priority.Action4, Priority.Action3, Priority.Action2, Priority.Action } do
				local weight, high = 0, 0
				for _, one in on do
					if one.on and one.Priority == level and one.id ~= "Feed_Hold" and one.WeightCurrent >= 0.001 then
						local size = if string.find(one.id, "_Small") then 4 else 20
						local y = if string.find(one.id, "Bob") then size * math.sin(2 * math.pi * one.TimePosition) elseif string.find(one.id, "Lift") then size else 0
						weight += one.WeightCurrent
						high += one.WeightCurrent * y
					end
				end
				sum += left * high / math.max(1, weight)
				left *= 1 - math.min(1, weight)
			end
			return sum
		end
		local worst, swing, dt = 0, 0, 1 / 60
		for frame = 1, 600 do
			clock += dt
			stride.Speed = 1 + 0.3 * math.sin(frame / 40) -- it never runs at quite the same speed
			stride.TimePosition = (stride.TimePosition + stride.Speed * dt) % stride.Length
			if frame % 7 == 0 then
				for id, tracks in sent do
					local place = id - 1
					local seat = if place == 0 then Riding.seat(model) else Riding.guestSeat(model, place)
					local moves = One.moves(seat, "Run", stride.Speed, stride.TimePosition + 0.2, 0.6, 1, Riding.SMALL)
					for i, one in tracks do
						one:AdjustWeight(One.playable(moves[i].weight))
						one:AdjustSpeed(moves[i].speed)
						one.TimePosition = moves[i].at
					end
				end
			end
			for id, player in everyone do
				for _, one in player.on do
					one.TimePosition = (one.TimePosition + one.Speed * dt) % 1
				end
				player.Character.hips = hips(player.on) * real
				local place = id - 1
				if place == 3 then
					continue
				end
				local seat = if place == 0 then Riding.seat(model) else Riding.guestSeat(model, place)
				local back = seat.bob.Run
				local goal = back.up
				for i = 1, 2 do
					local wave = back.waves[i]
					goal += wave[2] * math.sin(2 * math.pi * (wave[1] * stride.TimePosition / 0.6 + wave[3]))
				end
				if frame > 200 then
					worst = math.max(worst, math.abs(player.Character.hips - goal * seat.scale))
					swing = math.max(swing, math.abs(goal * seat.scale))
				end
			end
			look(dt)
			beat(dt)
		end
		local count = 0
		for _, player in everyone do
			for _, one in player.on do
				count += if one.on then 1 else 0
			end
		end
		if me ~= 1 then
			check("  a feed bag in the driver's hands stays over the seat", everyone[1].bag.Priority == Priority.Action4)
		end
		if me == 1 then
			local before = everyone[me].GetAttribute
			everyone[me].GetAttribute = function(self, name)
				return if name == Riding.FACING then roblox.Vector2.new(2, clock) else before(self, name)
			end
			faced()
			look(dt)
			local ahead = made.AlignOrientation.CFrame.LookVector
			check("  moved by the server, the animal keeps the way it was put", near(math.atan2(-ahead.X, -ahead.Z), 2), ahead)
		end
		return worst, swing, count
	end
	for _, real in { 1, 3.5 } do
		for me, who in { "the driver", "the first passenger", "the second passenger", "a bystander" } do
			local worst, swing, count = watch(me, real)
			check(`{who} sees everyone go with the back, hips stretched {real} times`, worst < 0.12 * swing, `{worst} of {swing} studs off`)
			check("  without clips piling up", count <= 3 * (8 + 9) + 1, count) -- those sent and our own, for three, and the bag
		end
	end
end

print("-- clips that never loaded")
do
	local modules = Riding :: any -- everything Client requires is this table here
	modules.contentId = function(name: string): string
		return "id:" .. name
	end
	local function track(id: string, length: number)
		return { Length = length, Animation = { AnimationId = id } }
	end
	local tracks = { track("id:Mount_Bob_Small", 0), track("id:Mount_Lift", 0), track("id:Mount_Uphill", 0), track("id:Mount_Bob", 1), track("rbxassetid://14618196485", 0), { Length = 0 } }
	local failed = Client.failed(tracks)
	check("only the riding clips are cleared", #failed == 3 and failed[1] == tracks[1] and failed[2] == tracks[2] and failed[3] == tracks[3], #failed)
	modules.contentId = nil
end

print("-- legs ahead, on a slope")
do
	local flat, uphill = Riding.seat(Animals.build("Hippo_Grey", 8)), Riding.seat(Animals.build("Giraffe_Tan", 8))
	local _, none = Riding.pose(flat)
	local _, up, k = Riding.pose(uphill)
	check("a hippo's back is about level", math.abs(flat.slope) < 10, flat.slope)
	check("a giant giraffe's goes up ahead: so do the legs", up == "Mount_Uphill" and k > 0.2 and k <= 1, `{up} {k}`)
	check("  legs down its sides don't care", Riding.seat(Animals.build("Horse_Bay", 1)).slope == 0 and none ~= "Mount_Close")
	-- Every passenger sits on its back as it is right there, not on a line between two measured places.
	local worst, which = 0, ""
	for name, at in Seats do
		local function top(z: number): number
			local n = (z - at.back.from) / at.back.step + 1
			local i = math.clamp(math.floor(n), 1, #at.back.tops - 1)
			return at.back.tops[i] + (at.back.tops[i + 1] - at.back.tops[i]) * (n - i)
		end
		-- Lower than at rest by what the gaits do to it, which is measured at four places.
		local least, most = math.huge, -math.huge
		local rows = { at, at.behind[1], at.behind[2], at.behind[3] }
		for _, row in rows do
			least, most = math.min(least, row.height - top(row.z)), math.max(most, row.height - top(row.z))
		end
		local model = Animals.build(name, 12)
		for n = 1, Riding.guests(model) do
			local seat = Riding.guestSeat(model, n)
			local over = seat.height - top(seat.z / seat.scale) * seat.scale
			local off = math.max(over - most * seat.scale, least * seat.scale - over)
			if off > worst then
				worst, which = off, `{name} place {n}`
			end
		end
	end
	check("passengers of a 12x sit on every hump and dip", worst < 0.01, `{which}: {worst}`)
end

print(if failed == 0 then "all fine" else failed .. " failed")
if failed > 0 then
	error("riding checks failed")
end
