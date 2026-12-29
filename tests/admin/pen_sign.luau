-- The sign on a clicked fence, on somebody else's farm: only for admins with their perks on. The real
-- FarmAnimalService answers (tests/leaving/server.luau has the rest of the server), and the real
-- EnclosurePopup shows it (tests/build_touch/farm.luau).
--   lune run tests/admin/pen_sign.luau
local serde = require("@lune/serde")
local roblox = require("@lune/roblox")
local World = require("../leaving/server")
local F = require("../build_touch/farm")
local CFrame, Vector2, Instance = roblox.CFrame, roblox.Vector2, roblox.Instance

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- The server
---------------------------------------------------------------------------
local store = World.newStore()
local server = World.newServer(store)
local PlayerData = server.PlayerData
local data = PlayerData.defaultData()
data.coins, data.landTier, data.barnTier = 5, 2, 2
data.barn = { x = 0, z = 20, yaw = 0 }
data.animals = { { uid = "cow", variant = "Cow_Holstein", size = 1, name = "Cow", water = 90, food = 90, grow = 10, placed = { x = -20, z = -10, yaw = 1 } } }
store.saved.u_1 = serde.encode("json", PlayerData.serialize(PlayerData.sanitize(PlayerData.serialize(data))))
local owner, visitor = server.join(1), server.join(2)
World.run(12)

local plot = server.plots[owner]
local FarmPens = server.run("src/shared/FarmPens")
local corners = { Vector2.new(-28, -24), Vector2.new(-4, -24), Vector2.new(-4, -2), Vector2.new(-28, -2) }
local fences = {}
for i, a in corners do
	table.insert(fences, { id = "f" .. i, a = a, b = corners[i % 4 + 1] })
end
plot.pens = FarmPens.build(fences, plot.data.barn, server.run("src/shared/Config/Progression").BARN_TIERS[plot.data.barnTier])
for _, model in server.animals() do
	server.Animals.halt(model)
	model:PivotTo(plot.info.cframe * CFrame.new(-20, 0, -10))
end
local owned = true
server.PlotService.getEnclosure = function(uid)
	if uid ~= "f1" then
		return nil
	end
	return { ok = true, enclosed = true, units = 100 }, if owned then owner else nil, FarmPens.ofFence(plot.pens, uid).key
end
local admins = {}
server.run("src/server/Services/AdminList").isAdmin = function(player)
	return admins[player] == true
end
local function ask(player)
	return server.requests.GetEnclosure(player, { uid = "f1" })
end

local own = ask(owner)
check("an owner sees their own pen", own.ok and own.used > 0, own.used)
check("a visitor doesn't", not ask(visitor).ok)
admins[visitor] = true
local seen = ask(visitor)
check("an admin with perks on does, with the owner's animals", seen.ok and seen.used == own.used, seen.used)
owned = false
check("a farm without an owner has no answer", not ask(visitor).ok)

---------------------------------------------------------------------------
-- The sign
---------------------------------------------------------------------------
local quiet
quiet = setmetatable({}, { __index = function()
	return quiet
end, __call = function()
	return quiet
end })
local text: string? = nil
local function look(more: { [string]: any })
	return setmetatable(more, { __index = quiet })
end
for path, stub in {
	["src/client/UI/EnclosurePopup"] = false,
	["src/client/Maid"] = { new = function()
		return { give = function(_, thing)
			return thing
		end, clean = function() end }
	end },
	["src/client/UI/Components"] = look({ currentScale = 1, screen = function()
		return Instance.new("ScreenGui"), Instance.new("Frame")
	end, frame = function()
		return look({ AbsoluteSize = Vector2.new(), TestSize = Vector2.new(), TestPosition = Vector2.new() })
	end }),
	["src/client/UI/Theme"] = look({ hex = function()
		return ""
	end, Colors = setmetatable({}, { __index = function()
		return roblox.Color3.new()
	end }) }),
	["src/client/UI/Bubble"] = { create = function(props)
		text = props.text
		return { setText = function(new)
			text = new
		end }
	end },
	["src/client/Util"] = { sqFt = function(units)
		return units .. " Sq Ft"
	end },
	["src/client/Net"] = { request = function(name, payload)
		table.insert(F.sent, { name = name, payload = payload })
		return { ok = true, enclosed = false, fenceName = "Fence" }
	end },
} do
	F.stubs[path] = if stub == false then nil else stub
end
F.env.Instance = { new = function(class)
	return if class == "UIScale" or class == "SelectionBox" then look({}) else Instance.new(class)
end }
local Popup = F.load("src/client/UI/EnclosurePopup")

local function fence(parent: any): any
	local model = Instance.new("Model")
	model:SetAttribute("Uid", "f1")
	model:SetAttribute("FenceLength", 8)
	model.Parent = parent
	return model
end
local theirPlot = Instance.new("Model")
theirPlot.Parent = F.workspace
local theirs, mine = fence(theirPlot), fence(F.plot)
local function click(model: any, admin: boolean): string?
	F.State.current.isAdmin, text = admin, nil
	Popup.show(model, Vector2.new(100, 100))
	return text
end
check("no sign on someone else's fence", click(theirs, false) == nil)
local theirText = click(theirs, true)
check("one for an admin", theirText ~= nil and string.find(theirText, "Not a closed pen yet", 1, true) ~= nil)
check("without how to build it", theirText ~= nil and not string.find(theirText, "Connect the ends", 1, true))
local myText = click(mine, false)
check("your own still says how", myText ~= nil and string.find(myText, "Connect the ends", 1, true) ~= nil)
check("no errors", #F.problems == 0, table.concat(F.problems, "; "))
if failed > 0 then
	error(failed .. " failed")
end
print("all good")
