-- The surprises of the rooster race against a small stand-in for Roblox.
--   lune run tests/race_surprises/check.luau
-- 1. Every race has a stampede and a tornado, one of each, away from the bridges.
-- 2. There is a way past both of them whenever you get there.
-- 3. The bulls you see are where the rules have them, and the row behind leaves the same way open.
--    They leap over the fence on both sides without touching it, and only appear beyond it.
-- 4. The tornado stands where the rules say. Once you are past, it swerves over the fence and keeps
--    up with you, out of your lanes and in front of the camera, and then goes up.
--    Its lightning comes one bolt at a time, less than once a second, and strikes beyond the fence.
-- 5. Boards only snap behind the runner, and nothing of them is left.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local CFrame, Vector3 = roblox.CFrame, roblox.Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local alive = {}
local function thing(class: string): any
	local t: any = { ClassName = class, parts = {}, Pivot = CFrame.identity, CFrame = CFrame.identity }
	alive[t] = true
	function t:IsA(name)
		return name == class or name == "BasePart" and class == "Part"
	end
	function t:GetDescendants()
		return self.parts
	end
	function t:GetPivot()
		return self.Pivot
	end
	function t:PivotTo(cf)
		self.Pivot = cf
	end
	function t:AddTag() end
	function t:FindFirstChildOfClass()
		return nil
	end
	function t:Destroy()
		alive[self] = nil
	end
	t.Destroying = { Once = function() end }
	return t
end
local function piece(name: string): any
	local m, p = thing("Model"), thing("Part")
	m.Name, p.Name = name, "Funnel"
	m.parts = { p }
	return m
end

local built = {}
local fakes: { [string]: any } = {
	["src/shared/Animals"] = { TAG = "a", speed = function()
		return 10.35
	end, build = function()
		local m = piece("Bull")
		table.insert(built, m)
		return m
	end },
	["src/shared/Util/Assets"] = { get = function(_, name)
		return name
	end, spawn = function(name, cf)
		local m = piece(name)
		table.insert(built, m)
		m.Pivot = cf
		return m
	end },
	["src/shared/Util/Build"] = { part = function(props)
		local p = thing("Part")
		for k, v in props do
			p[k] = v
		end
		return p
	end },
	["src/shared/Training/Models"] = {},
	["src/client/AnimalAnimator"] = { setOverride = function() end },
}
local function node(path: string): any
	return setmetatable({ path = path }, { __index = function(_, key)
		if key == "WaitForChild" then
			return function(_, name)
				return node(path .. "/" .. name)
			end
		end
		return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
	end })
end
local cache = {}
local function load(path: string): any
	if fakes[path] then
		return fakes[path]
	end
	cache[path] = cache[path] or luau.load(luau.compile(fs.readFile(path .. ".luau"), { optimizationLevel = 2 }), {
		debugName = path,
		environment = {
			script = node(path), Vector3 = Vector3, Vector2 = roblox.Vector2, CFrame = CFrame, Color3 = roblox.Color3, Enum = roblox.Enum,
			ColorSequence = roblox.ColorSequence, NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
			NumberRange = roblox.NumberRange, math = math, Instance = { new = thing },
			game = { GetService = function()
				return { WaitForChild = function()
					return node("src/shared")
				end }
			end },
			Random = { new = function(seed: number)
				local x = seed % 2147483646 + 1
				local function nextOne()
					x = x * 48271 % 2147483647
					return x / 2147483647
				end
				nextOne()
				return { NextNumber = function(_, a, b)
					return (a or 0) + nextOne() * ((b or 1) - (a or 0))
				end, NextInteger = function(_, a, b)
					return a + math.floor(nextOne() * (b - a + 1))
				end }
			end },
			require = function(n)
				return load(n.path)
			end,
		} :: any,
	})()
	return cache[path]
end
local Rules = load("src/shared/Training/RoosterRace")
local Bridges = load("src/shared/Training/Bridges")
local Layout = load("src/shared/Config/TrainingLayout")
local Surprises = load("src/client/Training/RaceSurprises")

-- 1, 2 ------------------------------------------------------------------------
local both, races, first, bridges, free, onlyWay = 0, 0, 0, true, 3, true
local latest = 0
for tier, T in Rules.TIERS do
	for seed = 1, 200 do
		local n = { bull = 0, tornado = 0 }
		for _, o in Rules.course(seed, tier) do
			if not n[o.kind] then
				continue
			end
			n[o.kind] += 1
			latest = math.max(latest, o.s / Rules.DISTANCE)
			first += if o.kind == "bull" and n.tornado == 0 then 1 else 0
			local at = Rules.half(seed) * Rules.DISTANCE + o.s
			bridges = bridges and not Bridges.between(at - 50, at + 15)
			if seed <= 12 then
				for tick = 0, 300 do
					local open = 0
					for lane = 1, 3 do
						open += if math.abs(Rules.laneOf(o, T, tick, lane) - lane) >= Rules.reach(o) then 1 else 0
					end
					free = math.min(free, open)
					if o.kind == "tornado" then
						local safe = if o.lane == 1 then 3 else 1
						onlyWay = onlyWay and math.abs(Rules.laneOf(o, T, tick, safe) - safe) >= 1
					end
				end
			end
		end
		races += 1
		both += if n.bull == 1 and n.tornado == 1 then 1 else 0
	end
end
check("every race has one stampede and one tornado", both == races, string.format("%d of %d", both, races))
check("either can be the first", first > races * 0.4 and first < races * 0.6, first / races)
check("neither is near a bridge", bridges)
check("the last of them comes well before the finish", latest < 0.97, latest)
check("one lane is open past them at any moment", free >= 1, free)
check("a tornado never comes into the third lane", onlyWay)

-- 3 ---------------------------------------------------------------------------
local function place(s: number, offset: number): any
	return CFrame.new(-offset, 0, -s)
end
local off, low, late, seen, land, rowOff, faces = 0, math.huge, 0, math.huge, 0, 0, true
for _, tier in { 1, 9, 18, 36 } do
	for _, way in { 1, -1 } do
		built = {}
		local T = Rules.TIERS[tier]
		local o = { s = 300, lane = 2, kind = "bull", index = 1, row = 9, phase = 1.3, way = way, bridge = false, swings = false }
		local herd = Surprises.herd(tier, nil, false)
		for tick = 0, 240, 0.5 do
			herd.place(place, o, tick, 0, 0.3)
			if #built < 6 then
				continue
			end
			for lane = 1, 3 do
				local near, behind = math.huge, math.huge
				for i, m in built do
					local x = -m.Pivot.X
					local d = (x - Layout.laneOffset(lane)) / Layout.LANE_WIDTH
					if i <= 3 then
						near = if math.abs(d) < math.abs(near) then d else near
					else
						-- Where it is by the time the runner has come as far as its row.
						d += way * (5 / T.speed) * Rules.herdSpeed(T)
						behind = if math.abs(d) < math.abs(behind) then d else behind
					end
				end
				local rule = Rules.laneOf(o, T, tick, lane) - lane
				if math.abs(rule) < 1.5 then
					off = math.max(off, math.abs(near - rule))
					rowOff = math.max(rowOff, math.abs(behind - rule))
				end
			end
			for _, m in built do
				local x, hidden = -m.Pivot.X, m.parts[1].LocalTransparencyModifier or 0
				faces = faces and m.Pivot.LookVector.X * -way > 0
				-- The lowest its hooves are while any of them is over the fence.
				for _, side in { 1, -1 } do
					for _, h in { -1.8, 0, 1.8 } do
						local hoof = m.Pivot * Vector3.new(0, 0, h)
						if math.abs(-hoof.X - side * Layout.RAIL_OFFSET) < 0.6 then
							low = math.min(low, hoof.Y)
						end
					end
				end
				if hidden > 0 then
					seen = math.min(seen, math.abs(x))
				end
				if math.abs(x) > 20.01 then
					late = math.max(late, 1 - hidden)
				end
				if math.abs(x) < Layout.laneOffset(3) - 4 then
					land = math.max(land, m.Pivot.Y)
				end
			end
		end
	end
end
check("the bulls you see are where the rules have them", off < 1e-3, off)
check("the row behind leaves the same way open", rowOff < 1e-3, rowOff)
check("they face the way they run", faces)
check("they clear the tallest fence, 3.7 studs, on both sides", low > 3.9, low)
check("they are on the ground again in the middle of the track", land < 0.01, land)
check("they are all there as they cross, and gone where they go round", seen > 16 and late < 0.01, seen)

-- 4 ---------------------------------------------------------------------------
built = {}
local twister = Surprises.tornado(nil, false, false)
local foot = CFrame.new(10, 2, -50)
twister.place(foot, 1.2, 0, 0, 1)
local funnel = twister.model.parts[1]
check("the tornado stands where it should", (funnel.CFrame.Position - foot.Position).Magnitude < 0.01)
twister.place(foot, 1.2, 1, 0, 1)
check("and is up and away when you are past", funnel.CFrame.Y > 20 and funnel.LocalTransparencyModifier == 1)

do
	local still, jump, near, behind, lasts = true, 0, math.huge, math.huge, 0
	for _, lane in { 1, 2 } do
		for _, across in { Layout.laneOffset(lane), Layout.laneOffset(lane + 1) } do
			local on, left = Surprises.ride(-5, lane, across)
			still = still and on == 0 and left == across
			local beforeOn, beforeLeft = Surprises.ride(0, lane, across)
			for past = 0.1, Surprises.RIDE_ENDS, 0.1 do
				local on_, left_, _, gone_ = Surprises.ride(past, lane, across)
				jump = math.max(jump, math.abs(on_ - beforeOn), math.abs(left_ - beforeLeft))
				beforeOn, beforeLeft = on_, left_
				behind = math.min(behind, on_ - past)
				if past > 16 then
					for you = 1, 3 do
						near = math.min(near, math.abs(left_ - Layout.laneOffset(you)))
					end
				end
				lasts = if gone_ == 0 then past else lasts
			end
			local _, _, _, up = Surprises.ride(Surprises.RIDE_ENDS, lane, across)
			still = still and up == 1
		end
	end
	check("it stays in its lanes until you are past, and is gone at the end", still)
	check("then it comes along, never behind you, without a jump", behind >= 0 and jump < 0.5, jump)
	check("for more than two seconds, even for the fastest", lasts / Rules.TIERS[18].speed / Rules.BOOST > 1.9, lasts / Rules.TIERS[18].speed)
	check("and out of all your lanes", near > 7, near)
end

do
	local flashes, together, outside, lit, dark = 0, 0, true, nil, true
	for frame = 84, 60 * 28 do
		local clock = frame / 60
		local offset = if clock < 14 then 5 else -4
		twister.place(CFrame.new(-offset, 0, 0), clock, 0, 0, offset)
		local on = {}
		for _, m in built do
			if string.find(m.Name, "Bolt") or string.find(m.Name, "Crawl") then
				if m.parts[1].LocalTransparencyModifier < 1 then
					table.insert(on, m)
				end
			end
		end
		together = math.max(together, #on)
		if on[1] and on[1] ~= lit then
			flashes += 1
			if string.find(on[1].Name, "Bolt") then
				local a = string.find(on[1].Name, "BoltA") ~= nil
				local foot_ = on[1].Pivot * Vector3.new(if a then 2.8 else 2.31, 0, 0)
				outside = outside and math.abs(foot_.X) > Layout.RAIL_OFFSET + 2 and foot_.X * offset < 0
			end
		end
		lit = on[1]
	end
	twister.place(foot, 14.01, 1, 0, 1)
	for _, m in built do
		dark = dark and (not (string.find(m.Name, "Bolt") or string.find(m.Name, "Crawl")) or m.parts[1].LocalTransparencyModifier == 1)
	end
	check("lightning comes one bolt at a time, less than once a second", together == 1 and flashes == 20, `{flashes} in 26.6 seconds`)
	check("it strikes beyond the fence, on the side the tornado is on", outside)
	check("and stops when the tornado is gone", dark)
end

-- 5 ---------------------------------------------------------------------------
alive = {}
local boards = Surprises.boards(nil, function(s)
	return CFrame.new(0, 0, -s)
end, 100, 160)
local ahead, most, s, clock = -math.huge, 0, 80, 0
while s < 300 do
	boards.update(s, clock)
	local holes = 0
	for t in alive do
		if t.Name == "Hole" then
			holes += 1
			ahead = math.max(ahead, -t.CFrame.Z - s)
		end
	end
	most = math.max(most, holes)
	s += 0.5
	clock += 0.5 / 35
end
check("boards snap, always behind the runner", most >= 5 and ahead < -4, `{most} at once`)
local left = 0
for t in alive do
	left += if t.ClassName == "Model" or t.Name == "Hole" then 1 else 0
end
check("nothing is left of them", left == 0, left)

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
