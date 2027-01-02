-- The delivery truck beside the order board: the real Config/OrderTruck and client/OrderTruck with a clock of their own.
--   lune run tests/order_truck/check.luau
-- Every filled order has to end up in the bed as one box, a truck with boxes has to leave after 30 seconds
-- without a new one, no order may be lost while it is away, and nobody may be hit or shut in by it.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector3, Instance = roblox.Vector3, roblox.Instance
local CFrame = setmetatable({
	lookAt = function(at, to) -- lune's own looks the wrong way
		local back = (at - to).Unit
		local right = Vector3.yAxis:Cross(back).Unit
		return roblox.CFrame.fromMatrix(at, right, back:Cross(right), back)
	end,
}, { __index = roblox.CFrame })

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function run(path: string, environment: { [string]: any }): any
	return luau.load(luau.compile(fs.readFile(path)), { debugName = path, environment = setmetatable(environment, { __index = getfenv() }) })()
end
local Config = run("src/shared/Config/OrderTruck.luau", { Vector3 = Vector3, CFrame = CFrame })

-------------------------------------------------------------------------------
-- The road
-------------------------------------------------------------------------------
-- What stands around it in the real place, as Studio lists it after the bake of January 1: x, z, radius.
-- Trees with their trunk, because their leaves are far above the truck. The leaderboards, the stall and the
-- order board are in tests/leaderboards/place.luau.
local THINGS = {
	{ "the birch behind the stall", -15.5, 130.7, 2 },
	{ "the birch in the west", -54.4, 113.9, 2 },
	{ "the white bush", -43.6, 111.5, 3 },
	{ "the big rock", -33.8, 118.6, 4 },
	{ "the rock behind it", -38.5, 122, 2.4 },
	{ "the small rock", -37.4, 128, 1.6 },
	{ "the autumn bush", -30.2, 123.3, 2 },
	{ "the mixed bush", -43.8, 127.3, 3.8 },
	{ "the bench in the east", 4.3, 185.4, 3 },
	{ "the bush at the bench", -2.7, 185.6, 2.3 },
	{ "the rocks in the south-west", -61.5, 202.9, 15 },
	{ "the bush at the rocks", -53, 202.8, 4.6 },
	{ "the autumn bush in the south", -13.4, 257.5, 2.6 },
	{ "the bench in the south", -19.8, 259.1, 3 },
	{ "the other bench in the south", -24.3, 266.9, 3 },
	{ "the spawn plaza", 0, 83, 6 },
}
for i = 1, Config.HEAP_MOST do
	local p = Config.heap(i).Position
	table.insert(THINGS, { "waiting box " .. i, p.X, p.Z, 1 })
end
local function gap(frame: any, x: number, z: number): number
	local p = frame:PointToObjectSpace(Vector3.new(x, 0, z))
	local dx = math.max(0, math.abs(p.X) - Config.SIZE.X / 2)
	local dz = math.max(0, math.abs(p.Z) - Config.SIZE.Z / 2)
	return math.sqrt(dx * dx + dz * dz)
end
local hit, jump, swing, slip = nil, 0, 0, 0
for _, phase in { "leaving", "coming" } do
	local before = nil
	local long = if phase == "leaving" then Config.LEAVING else Config.COMING
	for i = 0, math.ceil(long * 60) do
		local pose = Config.pose(phase, i / 60)
		for _, thing in THINGS do
			if gap(pose.frame, thing[2], thing[3]) < thing[4] then
				hit = `{thing[1]} while {phase} at {i / 60} s`
			end
		end
		if before then
			local moved = pose.frame.Position - before.frame.Position
			local pace = (pose.speed + before.speed) / 2
			-- out of sight it starts and stops at once
			jump = if before.fade == 1 or pose.fade == 1 then jump else math.max(jump, math.abs(moved.Magnitude - math.abs(pace) / 60))
			swing = math.max(swing, math.abs(pose.steer - before.steer))
			if moved.Magnitude > 0.02 then
				slip = math.max(slip, 1 - moved.Unit:Dot(pose.frame.LookVector) * math.sign(pace))
			end
		end
		before = pose
	end
end
check("the road is clear of everything around it", hit == nil, hit)
check("it never jumps, and its speed is how fast it really goes", jump < 0.02, jump)
check("it drives the way it points, never sideways", slip < 0.001, slip)
check("its front wheels turn smoothly", swing < 0.1, swing)
local function same(a: any, b: any): boolean
	return (a.Position - b.Position).Magnitude < 0.01 and a.LookVector:Dot(b.LookVector) > 0.9999
end
check("it leaves from its place", same(Config.pose("leaving", 0).frame, Config.PARK))
check("it comes back to its place", same(Config.pose("coming", Config.COMING).frame, Config.PARK))
check("it is gone when it has left", Config.pose("leaving", Config.LEAVING).fade == 1 and Config.pose("coming", 0).fade == 1)
check("it is all there when it stands in its place", Config.pose("coming", Config.COMING).fade == 0 and Config.pose("leaving", 0).fade == 0)

local tight = math.huge
for a = 1, Config.CAPACITY do
	for b = a + 1, Config.CAPACITY do
		local d = Config.slot(a).Position - Config.slot(b).Position
		tight = math.min(tight, math.max(math.abs(d.X) - 1.62, math.abs(d.Y) - 1.3, math.abs(d.Z) - 1.78))
	end
end
check("no two boxes share a place in the bed", tight > 0, tight)
local open = false
for i = 1, Config.CAPACITY / 2 do
	open = open or Config.look(i) == "order_box_c"
end
check("the open box is only on top", not open)

-------------------------------------------------------------------------------
-- The truck itself
-------------------------------------------------------------------------------
local function newTruck()
	local w = { clock = 100, playing = {}, played = {} } :: any
	local changed, frame
	local workspaceFolder = Instance.new("Folder")
	local character = Instance.new("Model")
	local at = Instance.new("Part")
	at.Name = "HumanoidRootPart"
	at.CFrame = CFrame.new(-14, 3, 88)
	at.Parent = character
	w.at = at

	local DecorRig = { TAG = "FV_Clips" }
	function DecorRig.build(model: any, _template: any, id: string)
		if id == "order_truck" then
			local root = Instance.new("Part")
			root.Name = "HumanoidRootPart"
			root.CFrame = CFrame.new(0, 0.1, 0)
			root.Parent = model
			w.root = root
			model:AddTag("FV_Clips")
		end
		local part = Instance.new("Part")
		part.Name = if id == "order_truck" then "TruckBody" else "Body"
		part.CFrame = CFrame.new(0, if id == "order_truck" then 3 else 0.65, 0)
		part.Anchored = true
		part.CanCollide = true
		part.Parent = model
	end
	local modules: { [string]: any } = {
		["Config.OrderTruck"] = Config,
		["Models.DecorRig"] = DecorRig,
		["Util.Assets"] = { get = function(_, name)
			return if w.noPack then nil else name
		end },
		["Util.Ground"] = { terrainY = function(_, z)
			return if z > 235 then nil else 0.5 -- the far end hasn't streamed in
		end },
		["Parent.DecorClips"] = { play = function(_, clip)
			local track = { IsPlaying = true, TimePosition = 0, AdjustSpeed = function() end } :: any
			function track.Stop()
				track.IsPlaying = false
			end
			function track.Play()
				track.IsPlaying = true
				table.insert(w.played, clip)
			end
			track.Play()
			w.playing[clip] = track
			return track
		end },
		["Parent.Riding"] = { behind = function() end, animal = function()
			return w.riding
		end },
		["Parent.State"] = { Changed = { Connect = function(_, fn)
			changed = fn
		end } },
	}
	local function node(path: { string }): any
		return setmetatable({}, { __index = function(_, key)
			if key == "path" then
				return path
			elseif key == "FindFirstChild" then
				return function(_, child)
					return node({ child })
				end
			end
			return node({ path[#path], key })
		end })
	end
	local waits = 0
	local module = run("src/client/OrderTruck.luau", {
		Vector3 = Vector3,
		CFrame = CFrame,
		Instance = Instance,
		workspace = workspaceFolder,
		script = node({ "script" }),
		game = { GetService = function(_, name)
			if name == "RunService" then
				return { RenderStepped = { Connect = function(_, fn)
					frame = fn
				end } }
			end
			return node({ name })
		end },
		require = function(what)
			local key = table.concat(what.path, ".")
			return assert(modules[key], key)
		end,
		os = { clock = function()
			return w.clock
		end },
		task = { spawn = function(fn)
			fn()
		end, wait = function()
			waits += 1
			assert(waits < 5, "it never starts")
		end },
	})
	module.start({ Character = character })
	w.module = module
	w.folder = workspaceFolder:FindFirstChild("OrderTruck")

	local list, window = {}, 7
	for i = 1, 10 do
		list[i] = { done = false }
	end
	local function push(edit: () -> ())
		local old = { orders = { window = window, list = {} } }
		for i, order in list do
			old.orders.list[i] = { done = order.done }
		end
		edit()
		changed({ orders = { window = window, list = list } }, old)
	end
	function w.fill(count: number)
		push(function()
			for _, order in list do
				if count > 0 and not order.done then
					order.done = true
					count -= 1
				end
			end
		end)
		assert(count == 0, "the board has no such many open orders")
	end
	function w.newBoard(done: number)
		push(function()
			window += 1
			for i, order in list do
				order.done = i <= done
			end
		end)
	end
	function w.pass(seconds: number, each: (() -> ())?)
		for _ = 1, math.ceil(seconds * 30) do
			w.clock += 1 / 30
			frame()
			if each then
				each()
			end
		end
	end
	function w.boxes(): (number, number)
		local inBed, all = 0, 0
		for _, one in w.folder:GetChildren() do
			if one.Name == "OrderBox" then
				all += 1
				if one:FindFirstChildOfClass("Weld") then
					inBed += 1
				end
			end
		end
		return inBed, all
	end
	function w.solid(): boolean
		for _, one in w.folder:GetChildren() do
			if one.Name == "Solid" and one.CanCollide then
				return true
			end
		end
		return false
	end
	function w.home(): boolean
		local p = w.root.CFrame.Position
		return (Vector3.new(p.X, 0, p.Z) - Config.PARK.Position).Magnitude < 0.05 and w.body.Transparency == 0
	end
	w.body = w.folder.Truck:FindFirstChild("TruckBody")
	return w
end

local w = newTruck()
check("the module for placed decorations leaves its clips alone", not w.folder.Truck:HasTag("FV_Clips"))
w.pass(120)
check("an empty truck waits as long as it takes", w.home() and select(2, w.boxes()) == 0)
check("the parked truck is solid", w.solid())

w.fill(1)
w.pass(2)
check("one order is one box", w.boxes() == 1, w.boxes())
w.pass(20)
w.fill(3)
w.pass(3)
check("three at once are three more", w.boxes() == 4, w.boxes())
w.pass(24)
check("a new order makes it wait 30 seconds again", w.home() and w.boxes() == 4)
w.pass(6)
check("then it shuts the tailgate and drives off, without being solid", table.find(w.played, "Truck_GateShut") ~= nil and not w.solid())
w.pass(Config.LEAVING + 1)
check("it is gone, and so are the boxes", w.body.Transparency == 1 and select(2, w.boxes()) == 0)
w.pass(Config.AWAY + Config.COMING)
check("a while later it is back, empty", w.home() and select(2, w.boxes()) == 0)
check("with its tailgate down", w.playing.Truck_Parked.IsPlaying and not w.playing.Truck_Engine.IsPlaying)
w.pass(60)
check("and waits again", w.home())

-- Orders while it is away
w.fill(2)
w.pass(33)
w.fill(4)
w.pass(4)
local bed, all = w.boxes()
check("boxes filled while it drives off wait on the grass", bed == 2 and all == 6, `{bed} in the bed, {all} in all`)
w.pass(Config.LEAVING + Config.AWAY_WANTED + Config.COMING)
check("it comes back sooner for them, and they all get in", w.home() and w.boxes() == 4, w.boxes())

-- Full
w = newTruck()
w.fill(10)
w.pass(4)
w.newBoard(0)
w.pass(1)
check("a new board is not an order", select(2, w.boxes()) == 10)
w.newBoard(3)
w.pass(1)
check("nor is a board that comes with some done", select(2, w.boxes()) == 10)
w.newBoard(0)
w.fill(10)
w.pass(4)
bed, all = w.boxes()
check("a full truck holds " .. Config.CAPACITY .. ", the rest wait beside it", bed == Config.CAPACITY and all == 20, `{bed} in the bed, {all} in all`)
w.pass(3)
check("and it doesn't wait 30 seconds", not w.solid() and w.playing.Truck_Engine.IsPlaying)
w.pass(Config.LEAVING + Config.AWAY_WANTED + Config.COMING + 3)
check("the rest go with the next one", w.boxes() == 2, w.boxes())

-- Nobody is hit or shut in
w = newTruck()
w.at.CFrame = Config.PARK * CFrame.new(0, 3, 2)
w.pass(2)
check("it doesn't get solid around a player", not w.solid())
w.at.CFrame = CFrame.new(-14, 3, 86)
w.pass(1)
check("it does once they have stepped out", w.solid())
w.fill(1)
local hard = false
w.pass(28)
w.pass(4 + Config.LEAVING + Config.AWAY + Config.COMING - 2, function()
	hard = hard or (w.solid() and not w.home())
end)
check("it is never solid while it moves", not hard)
w = newTruck()
w.riding = {}
w.at.CFrame = Config.PARK * CFrame.new(-8, 3, 0)
w.pass(2)
check("a big animal you ride gets more room", not w.solid())

print(if failed == 0 then "\nall good" else `\n{failed} failed`)
if failed > 0 then
	error("tests/order_truck failed")
end
