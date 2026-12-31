-- An animal that is put down in a pen with food and water knows so at once: no bubbles over it
-- (client/NeedBubbles.luau), and it sets off right away. The real FarmAnimalService on a pretend
-- server (tests/leaving/server.luau).
--   lune run tests/food_near/check.luau
local serde = require("@lune/serde")
local CFrame = require("@lune/roblox").CFrame
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

-- `count` hungry and thirsty pigs, put down one second after another in a pen with `amount` in its
-- troughs, in reach or not. What the first one did.
local function farm(amount: number, open: boolean, count: number): any
	local store = World.newStore()
	local first = World.newServer(store).PlayerData
	local data = first.defaultData()
	data.landTier, data.barnTier = 5, 1
	data.barn = { x = 0, z = 75, yaw = 0 }
	for i = 1, count do
		table.insert(data.animals, { uid = "a" .. i, variant = "Pig_Pink", size = 1, name = "a" .. i, water = 0, food = 0, grow = 0 })
	end
	store.saved.u_1 = serde.encode("json", first.serialize(data))
	local server = World.newServer(store)
	server.run("src/shared/AnimalNav").body = function()
		return { side = 1.5, spine = 1.2, height = 2 }
	end
	server.PlotService.penAt = function(_, x, z)
		return if math.abs(x) < 40 and math.abs(z) < 40 then { key = "pen", area = 6400, yard = 0, inside = false } else nil
	end
	local left = { water = amount, food = amount }
	local there = false -- the troughs
	local function troughs(kind: string, x: number)
		return function()
			if not there then
				return {}
			end
			return { { uid = kind, x = x, z = 0, y = 0, yaw = 0, sizeX = 6, sizeZ = 2, sizeY = 1, water = left.water, feed = { left.food }, capacity = 100, penKey = "pen" } }
		end
	end
	local function take(kind: string)
		return function(_, _, a, b)
			local taken = math.min(left[kind], b or a)
			left[kind] -= taken
			return taken
		end
	end
	local Water, Feed = server.run("src/server/Services/WaterService"), server.run("src/server/Services/FeedService")
	Water.troughs, Water.drink = troughs("water", -15), take("water")
	Feed.troughs, Feed.eat = troughs("food", 15), take("food")
	server.run("src/shared/Config/Feed").edible = function(feed)
		return feed[1]
	end
	if not open then
		server.run("src/shared/PenWalk").plan = function()
			return nil
		end
	end
	server.run("src/server/Services/Net").check.cframe = function(value)
		return value
	end
	local out: any = { left = left }
	local start = 0
	local moveTo = server.Animals.moveTo
	server.Animals.moveTo = function(model, ...)
		if model:GetAttribute("AnimalUid") == "a1" then
			out.wentAt = out.wentAt or World.now() - start
		end
		return moveTo(model, ...)
	end
	local player = server.join(1)
	World.run(12)
	local plot = server.plots[player].info.cframe
	server.plots[player].models = {}
	there = true
	start = World.now()
	for i = 1, count do
		server.ask("PlaceAnimal", player, { uid = "a" .. i, cframe = plot * CFrame.new(0, 0, i * 6 - 12), confirmed = true }, function(result)
			assert(result.ok, result.error)
		end)
		World.run(0.1)
		assert(#World.errors == 0, World.errors[1])
		for _, model in server.animals() do
			if model:GetAttribute("AnimalUid") == "a" .. i then
				out.model = if i == 1 then model else out.model
				local near = model:GetAttribute("FoodNear") == true and model:GetAttribute("WaterNear") == true
				out.atOnce = (out.atOnce or 0) + (if near then 1 else 0)
			end
		end
		World.run(1)
	end
	World.run(6)
	out.later = out.model:GetAttribute("FoodNear") == true
	World.run(60)
	out.food, out.water = out.model:GetAttribute("Food"), out.model:GetAttribute("Water")
	server.close(true)
	return out
end

local o = farm(1e5, true, 4)
check("all four know at once that there is food and water", o.atOnce == 4, o.atOnce)
check("the first one sets off right away", o.wentAt ~= nil and o.wentAt < 0.4, o.wentAt)
check("and eats and drinks", o.food > 0 and o.water > 0, `{o.food} food, {o.water} water`)
o = farm(0, true, 1)
check("with empty troughs its owner still hears of it at once", o.atOnce == 0 and not o.later)
o = farm(1e5, false, 1)
check("and soon when it can't get to them", not o.later)

check("nothing went wrong on the way", #World.errors == 0, World.errors[1])

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
