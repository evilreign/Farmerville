-- A food trough remembers its feed, and E goes back to it. The real FeedService and PlayerData on
-- a pretend server (tests/leaving/server.luau), with stand-ins for the bag and the prompt.
--   lune run tests/trough_memory/check.luau
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

local function signal(): any
	local fns = {}
	return {
		Connect = function(_, f)
			table.insert(fns, f)
		end,
		Once = function() end,
		Fire = function(_, ...)
			for _, f in fns do
				f(...)
			end
		end,
	}
end
-- Anything in the game with attributes, children and a parent.
local SIGNALS = { Equipped = true, Unequipped = true, PromptButtonHoldBegan = true, PromptButtonHoldEnded = true, Triggered = true }
local function part(name: string, class: string): any
	local one: any = { Name = name, attributes = {}, children = {} }
	function one.GetAttribute(_, key)
		return one.attributes[key]
	end
	function one.SetAttribute(_, key, value)
		one.attributes[key] = value
	end
	function one.AddTag() end
	function one.IsA(_, what)
		return what == class
	end
	function one.GetChildren()
		return table.clone(one.children)
	end
	function one.FindFirstChild(_, what)
		for _, child in one.children do
			if child.Name == what then
				return child
			end
		end
		return nil
	end
	function one.Destroy()
		one.Parent = nil
	end
	local parent: any = nil
	return setmetatable(one, {
		__index = function(_, key)
			if key == "Parent" then
				return parent
			elseif SIGNALS[key] then
				one[key] = signal()
				return rawget(one, key)
			end
			return nil
		end,
		__newindex = function(_, key, value)
			if key ~= "Parent" then
				rawset(one, key, value)
				return
			end
			if parent then
				table.remove(parent.children, table.find(parent.children, one) :: number)
			end
			parent = value
			if value then
				table.insert(value.children, one)
			end
		end,
	})
end

local store = World.newStore()
local plain = World.newServer(store).PlayerData
local data = plain.defaultData()
data.inventory = { food_common = 4, food_uncommon = 2, food_rare = 2, food_legendary = 1 }
for i, x in { 0, 20, 40 } do
	table.insert(data.items, { uid = "t" .. i, id = "feedtrough_marble", x = x, y = 0, z = 0, yaw = 0 })
end
data.items[3].feed = { food_common = 5, food_rare = 50 } -- as in a save from before
local saved = plain.serialize(data)
saved.items[3].lastFeed = nil
store.saved.u_1 = serde.encode("json", saved)

local server, player, backpack, character, records, feed, prompts
local function start()
	local anything = setmetatable({}, { __index = function()
		return function() end
	end })
	server = World.newServer(store)
	feed = server.real("FeedService", {
		["src/shared/Models/FeedGrip"] = { scale = function() end, pourAt = function()
			return "Pour", 2
		end },
		["src/shared/Models/FeedBag"] = setmetatable({ tool = function(bag)
			local tool = part("Bag", "Tool")
			tool:SetAttribute("FV_FeedBag", bag.id)
			return tool
		end }, getmetatable(anything :: any)),
	})
	server.PlotService.penAt = function()
		return { key = "pen" }
	end
	feed.start()
	player = server.join(1)
	World.run(5)
	backpack, character = part("Backpack", "Backpack"), part("Character", "Model")
	local root = part("HumanoidRootPart", "BasePart")
	root.Position, root.Parent = roblox.Vector3.zero, character
	local humanoid = { Health = 100 }
	function humanoid.EquipTool(_, tool)
		tool.Parent = character
		tool.Equipped:Fire()
	end
	function humanoid.UnequipTools()
		local tool = character:FindFirstChild("Bag")
		if tool then
			tool.Parent = backpack
			tool.Unequipped:Fire()
		end
	end
	function character.FindFirstChildOfClass()
		return humanoid
	end
	player.Character = character
	function player.FindFirstChildOfClass()
		return backpack
	end
	local state = server.plots[player]
	state.models, prompts, records = {}, {}, {}
	for _, rec in server.PlayerData.get(player).items do
		local model, middle = part("Trough", "Model"), part("Root", "BasePart")
		middle.Position, model.PrimaryPart = roblox.Vector3.zero, middle
		state.records[rec.uid], state.models[rec.uid], records[rec.uid] = rec, model, rec
	end

	-- The prompts come from Instance.new: give those signals, and see which trough each is for.
	local made = {}
	local meta = getmetatable(player)
	local Thing = if type(meta.__index) == "table" then meta.__index else meta
	Thing.AddTag = function(self)
		table.insert(made, self)
	end
	meta.__index = function(self, key)
		if SIGNALS[key] and key ~= "Triggered" then
			rawset(self, key, signal())
			return rawget(self, key)
		end
		return Thing[key]
	end
	feed.refresh(player)
	for uid, model in state.models do
		for _, prompt in made do
			if prompt.Parent == model.PrimaryPart then
				prompts[uid] = prompt
				model.PrimaryPart.children = { prompt }
			end
		end
	end
	feed.refresh(player)
end

local BAGS: any
local function offers(uid: string): string
	local prompt = prompts[uid]
	for _, bag in BAGS.BAGS do
		if prompt.Enabled and prompt.ActionText == "Pour " .. bag.name then
			return bag.rarity
		end
	end
	return "nothing"
end
local function inHand(): string
	local tool = character:FindFirstChild("Bag")
	return if tool then BAGS.BAGS_BY_ID[tool:GetAttribute("FV_FeedBag")].rarity else "nothing"
end
-- Holds E for `seconds`, or until the ring is full.
local function pour(uid: string, seconds: number?)
	local prompt = prompts[uid]
	local left = seconds or prompt.HoldDuration
	prompt.PromptButtonHoldBegan:Fire(player)
	while left > 0 do
		feed.step(math.min(left, 0.1))
		left -= 0.1
	end
	if seconds then
		prompt.PromptButtonHoldEnded:Fire(player)
	else
		prompt.Triggered:Fire(player)
	end
end
local function take(id: string)
	server.requests.HoldFeed(player, { itemId = id })
end
local function see(name: string, got: string, want: string)
	check(name, got == want, got .. ", not " .. want)
end

start()
BAGS = server.run("src/shared/Config/Feed")
local own = server.PlayerData.get(player)

print("-- each trough goes back to its own feed")
see("an empty trough with nothing in your hands: the plainest", offers("t1"), "Common")
see("a trough from before: what there is most of in it", offers("t3"), "Rare")
take("food_rare")
see("a bag you take out is what you pour", offers("t1"), "Rare")
pour("t1", 3)
take("food_common")
pour("t2", 3)
see("the first trough goes back to its feed", offers("t1"), "Rare")
see("the second keeps its own", offers("t2"), "Common")
pour("t1", 2)
see("and the bag in your hands is changed for it", inHand(), "Rare")
see("with that one in your hands the second still has its own", offers("t2"), "Common")
feed.hold(player, "food_legendary")
see("a bag you just bought doesn't change that", offers("t1"), "Rare")

print("-- another feed for a trough")
local hands = character:FindFirstChildOfClass("Humanoid")
local bag = character:FindFirstChild("Bag")
hands:UnequipTools()
see("a bag on the hotbar doesn't count", offers("t2"), "Common")
hands:EquipTool(bag)
see("taken out again, it does", offers("t2"), "Legendary")
pour("t2", 0.3)
see("let go before anything came out: nothing is changed", tostring(records.t2.lastFeed), "food_common")
hands:UnequipTools()

print("-- run out")
records.t1.feed, records.t2.feed = nil, nil
own.inventory.food_rare, own.feedOpen.food_rare = 1, nil
feed.refresh(player)
pour("t1")
see("the last bag is empty: the rarity underneath comes out", inHand(), "Uncommon")
see("and that is what you pour next", offers("t1"), "Uncommon")
pour("t1", 3)
own.inventory.food_uncommon, own.feedOpen.food_uncommon = nil, nil
feed.bagsChanged(player)
see("none of that either: the next one down", offers("t1"), "Common")
own.inventory.food_rare = 1
feed.refresh(player)
see("its own feed again once you have it", offers("t1"), "Rare")
own.inventory.food_rare, own.inventory.food_common, own.feedOpen = nil, nil, {}
feed.bagsChanged(player)
see("nothing plainer: a better one", offers("t1"), "Legendary")
own.inventory = {}
feed.bagsChanged(player)
see("no feed at all", offers("t1"), "nothing")

print("-- saved")
own.inventory = { food_common = 1, food_rare = 1, food_legendary = 1 }
server.leave(player)
World.run(10)
start()
see("the next time you play it still knows", offers("t1"), "Rare")
see("the other one too", offers("t2"), "Common")

for _, text in World.errors do
	check("no errors", false, text)
end
print(if failed == 0 then "All fine." else failed .. " failed")
if failed > 0 then
	require("@lune/process").exit(1)
end
