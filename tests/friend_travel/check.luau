-- Who hears that a friend went to another world (src/client/UI/FriendTravel.luau), and the message
-- with their picture (the real UI/Notifications).
--   lune run tests/friend_travel/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, key)
		return node(key)
	end })
end
local function run(path: string, modules: any, services: any, extra: any?): any
	local environment: any = {
		script = node("script"),
		require = function(at)
			return assert(modules[at.name], at.name)
		end,
		game = { GetService = function(_, name)
			return services[name] or node(name)
		end },
	}
	for key, value in extra or {} do
		environment[key] = value
	end
	return luau.load(fs.readFile(path), { debugName = path, environment = environment })()
end

print("-- who hears it")
local Worlds = run("src/shared/Config/Worlds.luau", {}, {}, { Color3 = require("@lune/roblox").Color3, require = function()
	return node("module")
end })
local function person(id: number, name: string, going: any?): any
	local one: any = { UserId = id, DisplayName = name, going = going }
	function one.GetAttribute(_, key)
		return if key == "ChangingPlace" then one.going else nil
	end
	return one
end
local me = person(1, "Me")
local down = false
me.IsFriendsWithAsync = function(_, id)
	assert(not down, "HTTP 500")
	return id == 2
end
local removing: any
local said: { any } = {}
run("src/client/UI/FriendTravel.luau", { Worlds = Worlds, Notifications = { person = function(id, text)
	table.insert(said, { id = id, text = text })
end } }, { Players = { PlayerRemoving = { Connect = function(_, f)
	removing = f
end } } }).start(me)
local function leaves(other: any): any
	table.clear(said)
	removing(other)
	assert(#said <= 1)
	return said[1]
end

local one = leaves(person(2, "Sam", 1))
check("a friend goes to World 1", one and one.id == 2 and one.text == "Your friend Sam went to World 1 Earth!", one and one.text)
one = leaves(person(2, "Sam", 2))
check("to World 2", one and one.text == "Your friend Sam went to World 2 Agartha!", one and one.text)
one = leaves(person(2, "Sam", 0))
check("and back", one and one.text == "Your friend Sam went back to Farmerville!", one and one.text)
check("not when they leave the game", leaves(person(2, "Sam")) == nil)
check("not for somebody who isn't a friend", leaves(person(3, "Kim", 1)) == nil)
me.going = 1
check("not on your own way out", leaves(person(2, "Sam", 1)) == nil and leaves(me) == nil)
me.going, down = nil, true
check("Roblox can't say who is a friend: nothing, and no error", leaves(person(2, "Sam", 1)) == nil)
check("the server uses that attribute", string.find(fs.readFile("src/server/Services/PlaceTravel.luau"), 'PlaceTravel.ATTRIBUTE = "ChangingPlace"', 1, true) ~= nil)

print("-- the message")
local function object(class: string, props: any): any
	local this: any = { class = class, children = {}, attributes = {} }
	function this.IsA(_, name)
		return name == class
	end
	function this.GetChildren()
		return this.children
	end
	function this.GetDescendants()
		local all = {}
		for _, child in this.children do
			table.insert(all, child)
			table.move(child:GetDescendants(), 1, #child:GetDescendants(), #all + 1, all)
		end
		return all
	end
	function this.FindFirstChild(_, name)
		for _, child in this.children do
			if child.Name == name then
				return child
			end
		end
		return nil
	end
	function this.GetAttribute(_, key)
		return this.attributes[key]
	end
	function this.SetAttribute(_, key, value)
		this.attributes[key] = value
	end
	function this.Destroy()
		if this.Parent then
			table.remove(this.Parent.children, table.find(this.Parent.children, this))
			this.Parent = nil
		end
	end
	return setmetatable(this, { __newindex = function(_, key, value)
		rawset(this, key, value)
		if key == "Parent" and value then
			table.insert(value.children, this)
		end
	end }), (function()
		for key, value in props do
			this[key] = value
		end
	end)()
end
local roblox = require("@lune/roblox")
local later: { { after: number, run: () -> () } } = {}
local loading, whenClear = false, nil :: any
local root = object("Frame", {})
local Notifications = run("src/client/UI/Notifications.luau", {
	LoadingScreen = { isShown = function()
		return loading
	end, whenClear = function(f)
		whenClear = f
	end },
	Theme = { Colors = {}, list = function() end, corner = function() end, tween = function(one, _, goal)
		for key, value in goal do
			one[key] = value
		end
	end },
	Components = { screen = function()
		return nil, root
	end, frame = function(props)
		return (object("Frame", props))
	end, make = function(class, props)
		return (object(class, props))
	end },
	Bubble = { create = function(look)
		local frame = object("Frame", look)
		return { frame = frame }
	end },
	Viewport = {},
	Util = {},
}, {}, {
	Enum = roblox.Enum,
	UDim2 = roblox.UDim2,
	Vector2 = roblox.Vector2,
	task = { delay = function(after, f)
		table.insert(later, { after = after, run = f })
	end },
})
loading = true
Notifications.person(2, "Your friend Sam went to World 1 Earth!")
check("waits behind the loading screen", #root.children == 0 and whenClear ~= nil)
loading = false
whenClear()
local holder = root.children[1]
local body = holder.children[1].children[1]
local face = body:FindFirstChild("Face")
check("the text", body.text == "Your friend Sam went to World 1 Earth!", body.text)
check("their picture, before the text", face and string.find(face.Image, "AvatarHeadShot&id=2&", 1, true) ~= nil and face.LayoutOrder < 2, face and face.Image)
check("stays long enough to read", #later == 1 and later[1].after >= 5)
later[1].run()
check("the picture fades with it", face.ImageTransparency == 1 and face.BackgroundTransparency == 1)
later[2].run()
check("and it is gone", #holder.children == 0)

print(if failed == 0 then "All good." else failed .. " FAILED")
require("@lune/process").exit(if failed == 0 then 0 else 1)
