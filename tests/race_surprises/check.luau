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
-- 6. Then a hole opens ahead, in the lane they are in, and only leaving the lane helps.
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
	function t:GetScale()
		return 1
	end
	function t:ScaleTo() end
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
local holeModel = false
local fakes: { [string]: any } = {
	["src/shared/Animals"] = { TAG = "a", speed = function()
		return 10.35
	end, build = function()
		local m = piece("Bull")
		table.insert(built, m)
		return m
	end },
	["src/shared/Util/Assets"] = { get = function(_, name)
		return if name == "W1_Race_Surprise_Hole" and not holeModel then nil else name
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

-- 6 ---------------------------------------------------------------------------
do
	-- Someone who only changes lane as they are told, at any speed, and lands wherever that is.
	local function run(seed: number, tier: number, act: (any, any) -> number?): any
		local sim = Rules.new(seed, tier)
		local hole
		for i, o in sim.obstacles do
			if o.kind == "hole" then
				hole = o
			end
		end
		local seen = { opened = nil :: number?, lane = nil :: number?, fell = 0, stuck = 0, out = nil :: number? }
		sim.obstacles = { hole }
		hole.index = 1
		while not sim.done and sim.s < hole.s + 40 do
			sim:step(act(sim, hole))
			for _, e in sim.events do
				if e.kind == "crack" then
					seen.opened, seen.lane = hole.s - sim.s, sim.lane
				elseif e.kind == "hole" then
					seen.fell += 1
				elseif e.kind == "out" then
					seen.out = sim.s - hole.s
				end
			end
			seen.stuck += if sim.falling > 0 then 1 else 0
		end
		return seen, sim, hole
	end
	local one, bridge_, near, yours, stays, goes, jumps, corn = true, true, math.huge, true, true, true, true, true
	for tier = 1, #Rules.TIERS, 5 do
		for seed = 1, 40 do
			local n = 0
			for i, o in Rules.course(seed, tier) do
				if o.kind == "hole" then
					n += 1
					bridge_ = bridge_ and math.abs(Bridges.height((Rules.half(seed) * Rules.DISTANCE + o.s) % (2 * Rules.DISTANCE)) - Bridges.TOP) < 0.01
				elseif n == 1 and o.kind == "corn" then
					for _, h in Rules.course(seed, tier) do
						corn = corn and not (h.kind == "hole" and o.s > h.s and o.s < h.s + Rules.HOLE)
					end
				end
			end
			one = one and n == 1
			local still, sim = run(seed, tier, function() end)
			near = math.min(near, still.opened / (sim.tier.speed * Rules.BOOST))
			yours = yours and still.lane == 2
			stays = stays and still.fell == 1 and sim.hits == 1 and sim.streak == 0 and still.out > Rules.HOLE and still.stuck == Rules.FALL_TICKS
			local away, clean = run(seed, tier, function(sim_, hole)
				return if hole.open and sim_.lane == hole.lane then Rules.LEFT else nil
			end)
			goes = goes and away.fell == 0 and clean.hits == 0 and clean.cleared == 1
			local jumped = run(seed, tier, function(sim_, hole)
				return if hole.s - sim_.s < 5 then Rules.JUMP else nil
			end)
			jumps = jumps and jumped.fell == 1
		end
	end
	check("one bridge a race gives way, on its flat top", one and bridge_)
	check("it opens in the lane you are in, in time to leave it", yours and near > 0.6, near)
	check("whoever stays falls in once, loses the streak and comes out behind it", stays)
	check("whoever changes lane at once gets past", goes)
	check("a jump does not help", jumps)
	check("no corn hangs over the hole", corn)
	local side, inTo = run(4, 1, function(sim_, hole)
		return if hole.open and sim_.lane == 2 and sim_.s < hole.s then Rules.LEFT elseif sim_.s > hole.s + 2 and sim_.lane == 3 then Rules.RIGHT else nil
	end)
	check("nor does stepping into it from the side", side.fell == 1 and inTo.falling == 0)

	alive = {}
	local hole = Surprises.hole(nil, function(s)
		return CFrame.new(6, 0, -s)
	end, 50, 2)
	hole.update(2.1)
	local wide, first, last, flying = 0, math.huge, -math.huge, 0
	for t in alive do
		if t.Name == "Hole" then
			wide = math.max(wide, t.Size.X)
			first, last = math.min(first, -t.CFrame.Z - t.Size.Z / 2), math.max(last, -t.CFrame.Z + t.Size.Z / 2)
		elseif t.ClassName == "Model" then
			flying += 1
		end
	end
	check("the hole you see is where the rules have it", wide < Layout.LANE_WIDTH and math.abs(first - 50) < 0.01 and math.abs(last - 50 - Rules.HOLE) < 0.01 and flying == 6, `{first} to {last}`)
	hole.update(4)
	hole.clear()
	holeModel = true
	table.clear(built)
	local modelled = Surprises.hole(nil, function(s)
		return CFrame.new(6, 0, -s)
	end, 50, 2)
	check("the model lies in the middle of it, facing the way they run", built[1].Name == "W1_Race_Surprise_Hole" and (built[1].Pivot.Position - Vector3.new(6, 0, -50 - Rules.HOLE / 2)).Magnitude < 0.01)
	modelled.clear()
	local kept = 0
	for t in alive do
		kept += if t.ClassName == "Model" or t.Name == "Hole" or t.Name == "Water" then 1 else 0
	end
	check("and nothing is left of it", kept == 0, kept)
end

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
