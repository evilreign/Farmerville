-- What is written on the leaderboards (src/client/UI/BoardText.luau).
--   lune run tests/leaderboards/text.luau
-- Draws a board as a player sees it: rows, their own line, empty boards, and one that streams out.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local Instance = roblox.Instance

local failed = 0
local function check(what: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. what .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local handlers: { [string]: { (...any) -> () } } = {}
local function signal(key: string): any
	return { Connect = function(_, f)
		handlers[key] = handlers[key] or {}
		table.insert(handlers[key], f)
		return { Disconnect = function() end }
	end }
end
local function fire(key: string, ...)
	for _, f in handlers[key] or {} do
		f(...)
	end
end
roblox.implementMethod("Instance", "GetAttributeChangedSignal", function(inst, name)
	return signal(inst.Name .. "/" .. name)
end)
local me = Instance.new("Folder")
me.Name = "Me"
roblox.implementProperty("Instance", "UserId", function()
	return 7
end)
local tagged = {}
local services = {
	CollectionService = { GetInstanceAddedSignal = function()
		return signal("added")
	end, GetInstanceRemovedSignal = function()
		return signal("removed")
	end, GetTagged = function()
		return tagged
	end },
	HttpService = { JSONDecode = function(_, text)
		return serde.decode("json", text)
	end },
	Players = { LocalPlayer = me },
}
local function run(path: string, modules: { [string]: any }): any
	local function node(at: string): any
		return setmetatable({ at = at }, { __index = function(_, key)
			if key == "WaitForChild" then
				return function(_, name)
					return node(at .. "/" .. name)
				end
			end
			return node(if key == "Parent" then at else at .. "/" .. key)
		end })
	end
	return luau.load(fs.readFile(path), {
		debugName = path,
		environment = {
			game = { GetService = function(_, name)
				return services[name] or node("")
			end },
			script = node(""),
			require = function(what)
				local name = string.match(what.at, "[^/]+$")
				return modules[name] or error("no " .. name)
			end,
			Instance = Instance,
			Color3 = roblox.Color3,
			UDim = roblox.UDim,
			UDim2 = roblox.UDim2,
			Vector2 = roblox.Vector2,
			Enum = roblox.Enum,
		},
	})()
end
local function make(class: string, props: any): any
	local inst = Instance.new(class)
	for key, value in props do
		if key ~= "Parent" then
			inst[key] = value
		end
	end
	inst.Parent = props.Parent
	return inst
end
local gui = Instance.new("Folder")
local State = { current = {} :: any, received = false, Changed = signal("state") }
local Config = run("src/shared/Config/Leaderboards.luau", { Levels = run("src/shared/Config/Levels.luau", {}) })
local BoardText = run("src/client/UI/BoardText.luau", {
	Context = { playerGui = gui },
	State = State,
	Util = run("src/client/Util.luau", {}),
	Components = { make = make, label = function(props)
		return make("TextLabel", props)
	end },
	Theme = { Fonts = { western = roblox.Font.fromEnum(roblox.Enum.Font.Merriweather) } },
	Leaderboards = Config,
})

local function part(id: string): any
	local p = Instance.new("Part")
	p.Name = id
	p:SetAttribute("Board", id)
	return p
end
local money, level = part("money"), part("level")
tagged = { money, level }
BoardText.start()
local shown = gui:FindFirstChild("FV_Leaderboard_money")
check("a board is drawn for each part", shown ~= nil and gui:FindFirstChild("FV_Leaderboard_level") ~= nil)
local function lines(of: any): { any }
	local out = {}
	for _, c in of:GetChildren() do
		if c.Name == "Row" then
			table.insert(out, c)
		end
	end
	table.sort(out, function(a, b)
		return a.Position.Y.Offset < b.Position.Y.Offset
	end)
	return out
end
local rows = lines(shown)
check("ten rows and your own, all on the board", #rows == 11 and rows[11].Position.Y.Offset + rows[11].Size.Y.Offset <= shown.CanvasSize.Y, #rows)
check("it says that it is counting", shown.Empty.Visible and shown.Empty.Text == "Counting...")
money:SetAttribute("Read", true)
fire("money/Read")
check("then that nobody is on it", shown.Empty.Visible and string.find(shown.Empty.Text, "Nobody") ~= nil)

money:SetAttribute("Rows", serde.encode("json", { { userId = 3, name = "Ann", score = 48200000000 }, { userId = 7, name = "Bo", score = 412880 } }))
fire("money/Rows")
check("the first row has a name and a short number", rows[1].Player.Text == "Ann" and rows[1].Score.Text == "48.2B" and rows[1].Face.Visible)
check("yours stands out", rows[2].Score.Text == "412,880" and rows[2].BackgroundTransparency < 0.5 and rows[1].BackgroundTransparency > 0.9)
check("an unused row only has its number", not rows[3].Player.Visible and not rows[3].Face.Visible and rows[3].Rank.Text == "3")
check("and no words over them", not shown.Empty.Visible)

local old = State.current
State.current, State.received = { boards = { money = 1500, level = 620030 } }, true
fire("state", State.current, old)
check("your score, without a place", rows[11].Score.Text == "1,500" and rows[11].Rank.Text == "-" and rows[11].Player.Text == "You")
me:SetAttribute("BoardRank_money", 37)
fire("Me/BoardRank_money")
check("and with one", rows[11].Rank.Text == "#37")
check("a level reads as one", lines(gui.FV_Leaderboard_level)[11].Score.Text == "Level 62", lines(gui.FV_Leaderboard_level)[11].Score.Text)
old = State.current
State.current = {}
fire("state", State.current, old)
check("an admin reads why they aren't on it", string.find(rows[11].Player.Text, "Admins") ~= nil and not rows[11].Score.Visible)

fire("removed", money)
check("a board that streams out is taken away", gui:FindFirstChild("FV_Leaderboard_money") == nil)
fire("added", money)
check("and comes back with its rows", lines(gui.FV_Leaderboard_money)[1].Player.Text == "Ann")
print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
