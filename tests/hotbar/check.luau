-- The numbered bar: what is in which slot, what is saved, and dragging.
--   lune run tests/hotbar/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector2, Enum = roblox.Vector2, roblox.Enum

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function load(path: string, env: { [string]: any })
	env.require = function(at)
		return at
	end
	return luau.load(fs.readFile(path), { debugName = path, environment = env })()
end
local function text(slots: { [any]: string }): string
	local out = {}
	for i = 1, 9 do
		local ref = slots[i] or slots[tostring(i)]
		if ref then
			table.insert(out, i .. "=" .. ref)
		end
	end
	return table.concat(out, " ")
end
local function is(name: string, slots: any, expected: string)
	check(name, text(slots) == expected, text(slots))
end

---------------------------------------------------------------------------
-- 1. The slots
---------------------------------------------------------------------------
do
	local S = load("src/client/UI/HotbarSlots.luau", {})
	local shown = S.fill({}, { "hammer" }, {}, 9)
	is("the hammer starts in 1", shown, "1=hammer")
	shown = S.fill({ ["2"] = "a" }, { "hammer", "bucket" }, shown, 9)
	is("a new tool takes the first free slot", shown, "1=hammer 2=a 3=bucket")
	shown = S.fill({ ["1"] = "b", ["2"] = "a" }, { "hammer", "bucket" }, shown, 9)
	is("one that loses its slot moves, the others stay", shown, "1=b 2=a 3=bucket 4=hammer")
	is("a slot this screen has no room for: a tool is still reachable", S.fill({ ["8"] = "hammer" }, { "hammer" }, {}, 5), "1=hammer")
	local saved = { ["2"] = "a", ["3"] = "b" }
	shown = S.fill(saved, { "hammer" }, {}, 9)
	is("onto an empty slot", S.drop(saved, shown, "c", 5), "2=a 3=b 5=c")
	is("onto a filled one", S.drop(saved, shown, "c", 2), "2=c 3=b")
	is("slot to slot swaps", S.drop(saved, shown, "a", 3), "2=b 3=a")
	is("slot to an empty slot moves", S.drop(saved, shown, "a", 9), "3=b 9=a")
	is("the hammer swaps too", S.drop(saved, shown, "a", 1), "1=a 2=hammer 3=b")
	is("off the bar", S.drop(saved, shown, "a", nil), "3=b")
	is("what was saved is left alone", saved, "2=a 3=b")
end

---------------------------------------------------------------------------
-- 2. What the server keeps
---------------------------------------------------------------------------
do
	local H = load("src/shared/Config/Hotbar.luau", {
		script = { Parent = {
			Catalog = { get = function(id)
				return if id == "fence" then {} else nil
			end, CRATES_BY_ID = { gold = {} } },
			Goods = { parse = function(key)
				return if key == "cow_milk:Big" then {} else nil
			end },
		} },
	})
	local function owns(uid: string): boolean
		return uid == "mine"
	end
	is("good ones stay", H.clean({ ["1"] = "hammer", ["3"] = "item/fence", ["5"] = "crate/gold", ["6"] = "good/cow_milk:Big", ["9"] = "animal/mine" }, owns), "1=hammer 3=item/fence 5=crate/gold 6=good/cow_milk:Big 9=animal/mine")
	is("nonsense goes", H.clean({ ["1"] = "item/nothing", ["2"] = 5, ["3"] = "sword", ["4"] = "animal/other", ["5"] = "item/fence", ["6"] = "item/fence", ["10"] = "bucket", x = "bucket" }, owns), "5=item/fence")
	is("no table", H.clean("hammer"), "")
	is("too long", H.clean({ ["1"] = "animal/" .. string.rep("x", 100) }), "")
end

---------------------------------------------------------------------------
-- 3. Dragging
---------------------------------------------------------------------------
do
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
	local UIS = { InputBegan = signal(), InputChanged = signal(), InputEnded = signal(), WindowFocusReleased = signal() }
	local now, waiting = 0, {}
	local D = load("src/client/UI/ItemDrag.luau", {
		game = { GetService = function()
			return UIS
		end },
		Vector2 = Vector2,
		Enum = Enum,
		os = { clock = function()
			return now
		end },
		task = { delay = function(_, f)
			table.insert(waiting, f)
		end },
	})
	local screen = { IsA = function(_, class)
		return class == "LayerCollector"
	end, Enabled = true }
	local function object(x: number, y: number, w: number, h: number)
		return { AbsolutePosition = Vector2.new(x, y), AbsoluteSize = Vector2.new(w, h), Visible = true, Parent = screen, Destroying = signal(), IsA = function(_, class)
			return class == "GuiObject"
		end }
	end
	local list: any = object(0, 0, 400, 300)
	list.ScrollingEnabled = true
	local card, below, slot = object(10, 10, 100, 100), object(10, 320, 100, 100), object(200, 400, 60, 60)
	D.source(card, "card", list)
	D.source(below, "below", list)
	D.source(slot, "slot")
	local log = {}
	D.start({
		may = function()
			return true
		end,
		picked = function(ref, _, _, fromList)
			table.insert(log, "picked " .. ref .. (if fromList then "" else " from the bar"))
		end,
		moved = function() end,
		dropped = function(at)
			table.insert(log, if at then "dropped" else "off")
		end,
	})
	local input: any
	local touch = false
	local function at(x: number, y: number)
		return { X = x, Y = y }
	end
	local function down(x, y)
		log, waiting = {}, {}
		now += 10
		input = { UserInputType = if touch then Enum.UserInputType.Touch else Enum.UserInputType.MouseButton1, UserInputState = Enum.UserInputState.Begin, Position = at(x, y) }
		UIS.InputBegan.fire(input)
	end
	local function move(x, y)
		if touch then
			input.Position = at(x, y)
			UIS.InputChanged.fire(input)
		else
			UIS.InputChanged.fire({ UserInputType = Enum.UserInputType.MouseMovement, Position = at(x, y) })
		end
	end
	local function rest()
		for _, f in waiting do
			f()
		end
	end
	local function up(x, y)
		input.Position = at(x, y)
		input.UserInputState = Enum.UserInputState.End
		UIS.InputEnded.fire(input)
	end
	local function did(name: string, expected: string, drag: boolean)
		check(name, table.concat(log, ", ") == expected and D.wasDrag() == drag, table.concat(log, ", "))
	end
	down(50, 50)
	move(53, 50)
	up(53, 50)
	did("a click is a click", "", false)
	down(50, 50)
	move(80, 50)
	up(50, 50)
	did("a mouse drags at once, and its end is no click", "picked card, dropped", true)
	now += 1
	check("the next click is one again", not D.wasDrag())
	down(50, 350)
	move(90, 350)
	did("not what is scrolled out of the list", "", false)
	up(90, 350)
	touch = true
	down(50, 50)
	move(50, 80)
	rest()
	did("a swipe scrolls", "", false)
	check("and the list still can", list.ScrollingEnabled)
	up(50, 80)
	down(50, 50)
	rest()
	check("a finger that rests picks it up, and the list stands still", log[1] == "picked card" and not list.ScrollingEnabled)
	up(50, 50)
	did("a long press that goes nowhere is a click", "picked card, off", false)
	check("the list scrolls again", list.ScrollingEnabled)
	down(50, 50)
	rest()
	move(230, 430)
	up(230, 430)
	did("dragged by finger", "picked card, dropped", true)
	down(230, 430)
	move(230, 380)
	did("a slot needs no rest", "picked slot from the bar", true)
	UIS.WindowFocusReleased.fire()
	check("leaving the game's window drops nothing", log[2] == "off")
end

print(if failed == 0 then "All good" else failed .. " failed")
if failed > 0 then
	require("@lune/process").exit(1)
end
