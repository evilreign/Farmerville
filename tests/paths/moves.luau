-- The moving parts of paths that are joined (src/shared/PathMoves.luau, Models/PathSurface.luau).
--   lune run tests/paths/moves.luau [folder for the parts of the scenes, to draw them]
-- 1. Every tile of the brook and the cogs still moves, however it lies on others; so do dragon scales
--    wherever a full square is free.
-- 2. The picture is everywhere, and no two models are in one place.
-- 3. The embers of a dragon scale path light up in order from one end to the other.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local loaded: { [string]: any } = {}
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			return node(if key == "Parent" then string.match(path, "^(.*)/") :: string else path .. "/" .. key)
		end,
	})
end
local function run(path: string): any
	if loaded[path] == nil then
		loaded[path] = luau.load(fs.readFile(path .. ".luau"), {
			debugName = path,
			environment = {
				script = node(path),
				require = function(n)
					return run(n.path)
				end,
				Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame, Color3 = roblox.Color3, Enum = roblox.Enum, Instance = roblox.Instance,
			},
		})()
	end
	return loaded[path]
end
-- Lune doesn't know this property yet.
roblox.implementProperty("Texture", "Rotation", function(texture)
	return texture:GetAttribute("Rotation") or 0
end, function(texture, value)
	texture:SetAttribute("Rotation", math.max(value, 0)) -- as Roblox does
end)
loaded["src/shared/BarnPen"] = {}
loaded["src/shared/Config/Catalog"] = {
	get = function(id)
		local size = if id == "land_gravel_yard" then 16 else 8
		return { id = id, category = "Paths", size = roblox.Vector3.new(size, 0.4, size) }
	end,
}
local PathLayers = run("src/shared/PathLayers")
local PathShape = run("src/shared/PathShape")
local PathFaces = run("src/shared/PathFaces")
local PathMoves = run("src/shared/PathMoves")
local PathSurface = run("src/shared/Models/PathSurface")
local CFrame, Vector3 = roblox.CFrame, roblox.Vector3

local function at(id: string, x: number, z: number, degrees: number?)
	return { id = id, x = x, y = 0, z = z, yaw = math.rad(degrees or 0) }
end
local function join(paths)
	return PathShape.join(paths, PathLayers.lifts(paths))
end
local function on(face, x: number, z: number, more: number): boolean
	local least, most = math.huge, -math.huge
	for n, a in face do
		local b = face[n % #face + 1]
		local size = math.max(math.sqrt((b.x - a.x) ^ 2 + (b.z - a.z) ^ 2), 1e-9)
		local d = PathFaces.side(a, b, { x = x, z = z }) / size
		least, most = math.min(least, d), math.max(most, d)
	end
	return least > -more or most < more
end
local function tile(p)
	return PathFaces.square(p.x, p.z, p.yaw, 8, 8)
end
local function moving(shape): boolean
	return shape.moves.cell ~= nil or next(shape.moves.spots) ~= nil
end
local seed = 11
local function random(n: number): number
	seed = (seed * 48271) % 2147483647
	return seed % n
end

local alone = join({ at("path_cogs", 3, 5, 40) })[1]
local function count(shape): number
	local n = 0
	for _ in shape.moves.spots do
		n += 1
	end
	return n
end
-- Has it all its parts, as many as its model has?
local function all(id: string, shape): boolean
	return if id == "path_dragon" then shape.moves.cell ~= nil else count(shape) == #PathMoves.KINDS[id].parts
end
check("alone, a cog path is the picture with three cogs", count(alone) == 3 and not alone.faces and not alone.moves.cell)
alone = join({ at("path_dragon", 3, 5, 40) })[1]
check("and dragon scales are the picture with their model over it", alone.moves.cell and not alone.faces)
for _, id in { "path_cogs", "path_brook" } do
	local three = join({ at(id, 0, 0), at(id, 8, 0), at(id, 16, 0) })
	local ok = true
	for i, shape in three do
		ok = ok and not shape.moves.cell and not shape.faces
		for _, part in PathMoves.KINDS[id].parts do
			local spot = shape.moves.spots[part.name]
			ok = ok and spot and math.abs(spot.x - part.x - (i - 1) * 8) + math.abs(spot.z - part.z) < 0.01
		end
	end
	check(id .. ": in a row every part keeps its place, and all is one picture", ok)
end
for _, id in { "path_cogs", "path_brook", "path_dragon" } do
	local quarter = join({ at(id, 0, 0), at(id, 8, 0, 90), at(id, 16, 0, 180), at(id, 16, 8, 270) })
	local ok = true
	for _, shape in quarter do
		ok = ok and all(id, shape)
	end
	check(id .. ": tiles turned by quarters all have their parts", ok)
	local shifted = join({ at(id, 0, 0), at(id, 8, 4), at(id, 16, 8) })
	check(id .. ": beside each other, half a tile along", all(id, shifted[1]) and all(id, shifted[2]) and all(id, shifted[3]))
	local over = join({ at(id, 0, 0), at(id, 0, 4) })
	check(id .. ": half over each other", moving(over[1]) and moving(over[2]))
	local crossed = join({ at(id, 0, 0), at("path_dirt", 8, 0), at(id, 16, 0) })
	check(id .. ": beside another kind", all(id, crossed[1]) and all(id, crossed[3]))
end
local turned = { still = 0, all = 0 }
for _, id in { "path_cogs", "path_brook" } do
	for a = 15, 75, 15 do
		for far = 7, 8.5, 0.5 do
			local curve = {}
			local x, z = 0, 0
			for n = 0, 5 do
				table.insert(curve, at(id, x, z, n * a))
				x += far * math.cos(math.rad(n * a))
				z -= far * math.sin(math.rad(n * a))
			end
			for i, shape in join(curve) do
				if shape and shape.moves then
					turned.all += 1
					if not moving(shape) then
						turned.still += 1
					end
				end
			end
		end
	end
end
check("on curves nearly every tile has something that moves", turned.still <= turned.all * 0.06, turned.still .. " of " .. turned.all .. " have not")

-- Random farms with all three and one that lies still.
local ids = { "path_cogs", "path_brook", "path_dragon", "path_dirt" }
local spots, bare, twice, off = 0, 0, 0, 0
for farm = 1, 40 do
	local paths = {}
	for _ = 1, 20 do
		local id = ids[random(if farm % 3 == 0 then 1 else 4) + 1]
		table.insert(paths, if farm % 2 == 0 then at(id, random(3200) / 100, random(3200) / 100, random(360)) else at(id, random(8) * 4, random(8) * 4, random(4) * 90))
	end
	local shapes = join(paths)
	local cells, places = {}, {}
	for i, shape in shapes do
		local moves = shape and shape.moves
		if moves and moves.cell then
			-- Only the rows that show count for what lies under them.
			local shown = {}
			for row = 1, if moves.rows then 8 else 0 do
				if moves.rows[row] then
					local q = CFrame.new(moves.cell.x, 0, moves.cell.z) * CFrame.Angles(0, moves.cell.yaw, 0) * Vector3.new(0, 0, 4.5 - row)
					table.insert(shown, PathFaces.square(q.X, q.Z, moves.cell.yaw, 8, 1))
				end
			end
			local face = PathFaces.square(moves.cell.x, moves.cell.z, moves.cell.yaw, 8, 8)
			table.insert(cells, { face = face, shown = if moves.rows then shown else { face }, id = paths[i].id, rows = moves.rows })
		end
		for name, spot in if moves then moves.spots else {} do
			table.insert(places, { x = spot.x, z = spot.z, name = name, id = paths[i].id })
		end
	end
	for n, a in cells do
		for m = n + 1, #cells do
			local b = cells[m]
			local left = PathFaces.areaOf(PathFaces.without({ a.face }, b.face))
			if left < 63.8 and not (a.id == "path_dragon" and b.id == a.id and b.rows) then
				twice += 1
			end
		end
	end
	for n, a in places do
		for m = n + 1, #places do
			if (a.x - places[m].x) ^ 2 + (a.z - places[m].z) ^ 2 < 0.5 then
				twice += 1
			end
		end
		local top
		for _, p in paths do
			if on(tile(p), a.x, a.z, 1e-3) then
				top = p.id
			end
		end
		if top ~= a.id then
			off += 1
		end
	end
	for _ = 1, 400 do
		local x, z = random(3200) / 100, random(3200) / 100
		local top, edge = nil, false
		for _, p in paths do
			if on(tile(p), x, z, 0) then
				top = p.id
			end
			edge = edge or on(tile(p), x, z, 0.05) ~= on(tile(p), x, z, -0.05)
		end
		if not top then
			continue
		end
		local cell, picture = 0, false
		for _, c in cells do
			for _, face in c.shown do
				edge = edge or on(face, x, z, 0.05) ~= on(face, x, z, -0.05)
				if on(face, x, z, 0) then
					cell += 1
					if c.id ~= top then
						off += if edge then 0 else 1
					end
				end
			end
		end
		for i, shape in shapes do
			if shape and not shape.faces then
				picture = picture or on(tile(paths[i]), x, z, 0)
			end
			for _, faces in if shape then { shape.faces or {}, shape.more } else {} do
				for _, face in faces do
					picture = picture or on(face, x, z, 0)
				end
			end
		end
		if edge then
			continue
		end
		spots += 1
		if not picture then
			bare += 1
		end
	end
end
check("the picture is everywhere", bare == 0, bare .. " of " .. spots .. " spots are bare")
check("no model or part stands in another", twice == 0, twice)
check("and none over another kind", off == 0, off)

-- The parts of a real model.
local function model(id: string)
	local m = roblox.Instance.new("Model")
	local function part(name: string, cf, size)
		local p = roblox.Instance.new("Part")
		p.Name, p.Size, p.CFrame, p.Parent = name, size, cf, m
		return p
	end
	local root = part("HumanoidRootPart", CFrame.new(0, 0.1, 0), Vector3.one * 0.2)
	part("Body", CFrame.new(0, -0.2, 0), Vector3.new(8, 0.7, 8))
	if id == "path_dragon" then
		part("PathScale0A", CFrame.new(0, 0.1, 3), Vector3.new(8, 0.1, 1.6))
	end
	for _, one in PathMoves.KINDS[id].parts do
		local p = part(one.name, CFrame.new(one.x, 0.16, one.z), Vector3.new(2 * one.room - 0.3, 0.09, 2 * one.room - 0.3))
		local motor = roblox.Instance.new("Motor6D")
		motor.Name, motor.Part0, motor.Part1 = one.name, root, p
		motor.C0 = root.CFrame:ToObjectSpace(CFrame.new(one.x, 0, one.z))
		motor.C1 = p.CFrame:ToObjectSpace(CFrame.new(one.x, 0, one.z))
		motor.Parent = p
	end
	return m
end
local wrong, seen = 0, 0
for a = 0, 90, 15 do
	local paths = { at("path_cogs", 0, 0, 20), at("path_cogs", 6, 3, a), at("path_cogs", 13, 4, a * 2) }
	local shapes = join(paths)
	local home = CFrame.new(40, 6, 9) * CFrame.Angles(0, 0.7, 0)
	for i, p in paths do
		local m = model("path_cogs")
		local stand = home * CFrame.new(p.x, 0, p.z) * CFrame.Angles(0, p.yaw, 0)
		for _, part in m:GetChildren() do
			part.CFrame = stand * part.CFrame
		end
		PathSurface.apply(m, p.id, shapes[i], p, stand)
		-- Joined to something else and back: everything is where it was.
		PathSurface.apply(m, p.id, join({ p })[1], p, stand)
		for _, part in m:GetChildren() do
			if part.Name == "Body" and (part.Transparency ~= 1 or part.CanCollide) then
				wrong += 1
			end
		end
		local discs = 0
		for _, part in m:GetChildren() do
			discs += if part.Name == "Disc" then 1 else 0
		end
		wrong += if discs == 3 then 0 else 1
		PathSurface.apply(m, p.id, shapes[i], p, stand)
		local moves = shapes[i].moves
		for _, joint in m:GetDescendants() do
			if joint:IsA("Motor6D") then
				seen += 1
				local world = home:PointToObjectSpace((joint.Part0.CFrame * joint.C0).Position)
				local spot = moves.spots[joint.Name]
				if spot then
					if math.abs(world.X - spot.x) + math.abs(world.Z - spot.z) > 0.01 or math.abs(world.Y - 0.11) > 0.01 then
						wrong += 1
					end
				elseif joint.Part1.Transparency ~= 1 then
					wrong += 1
				end
			end
		end
	end
end
-- A square of dragon scales goes to its cell and comes back.
do
	local paths = { at("path_dragon", 0, 0), at("path_dragon", 9, 0), at("path_dragon", 9.5, 7) }
	local shapes = join(paths)
	for i, p in paths do
		local m = model("path_dragon")
		local stand = CFrame.new(p.x, 0, p.z) * CFrame.Angles(0, p.yaw, 0)
		for _, part in m:GetChildren() do
			part.CFrame = stand * part.CFrame
		end
		shapes[i].run = nil -- there are no embers on this one
		PathSurface.apply(m, p.id, shapes[i], p, stand)
		local cell = shapes[i].moves.cell
		local body = m:FindFirstChild("Body")
		if cell then
			seen += 1
			local q = body.CFrame.Position
			if math.abs(q.X - cell.x) + math.abs(q.Z - cell.z) > 0.01 then
				wrong += 1
			end
		end
		-- At rest only the picture shows.
		if body.Transparency ~= 1 or body:GetAttribute(PathSurface.LIFTS) or m:FindFirstChild("PathScale0A").Transparency ~= 1
			or (m:FindFirstChild("PathScale0A"):GetAttribute(PathSurface.LIFTS) ~= nil) ~= (cell ~= nil and (not shapes[i].moves.rows or shapes[i].moves.rows[1])) then
			wrong += 1
		end
	end
end
check("the parts of a model go where they should, and back", wrong == 0 and seen > 0, wrong .. " of " .. seen)

-- In order along a dragon scale path.
local function order(paths): ({ any }, any)
	local shapes = join(paths)
	local list = {}
	for i, p in paths do
		local run = shapes[i] and shapes[i].run
		if run then
			for x = -3, 3, 3 do
				for z = -3, 3, 3 do
					local w = CFrame.new(p.x, 0, p.z) * CFrame.Angles(0, p.yaw, 0) * Vector3.new(x, 0, z)
					local far = PathMoves.runAt(run, w.X, w.Z)
					if far then
						table.insert(list, { tile = i, far = far, x = w.X, z = w.Z })
					end
				end
			end
		end
	end
	return list, shapes
end
local function inOrder(paths, tiles: { number }): boolean
	-- The middles of the tiles come one after the other, and so do all embers on a straight.
	local _, shapes = order(paths)
	for n = 2, #tiles do
		if shapes[tiles[n]].run.at <= shapes[tiles[n - 1]].run.at then
			return false
		end
	end
	return true
end
local straight = {}
for _, n in { 3, 1, 5, 2, 4, 0 } do -- laid in any order, turned any way
	table.insert(straight, at("path_dragon", n * 8, 0, n * 90))
end
local list = order(straight)
table.sort(list, function(a, b)
	return a.x < b.x
end)
local up, down = true, true
for n = 2, #list do
	if math.abs(list[n].x - list[n - 1].x) > 0.1 then
		up = up and list[n].far > list[n - 1].far
		down = down and list[n].far < list[n - 1].far
	end
end
check("on a straight path from one end to the other", up or down)
local corner = {}
for n = 0, 4 do
	table.insert(corner, at("path_dragon", n * 8, 0))
end
for n = 1, 4 do
	table.insert(corner, at("path_dragon", 32, n * 8, 90))
end
check("round a corner", inOrder(corner, { 1, 2, 3, 4, 5, 6, 7, 8, 9 }) or inOrder(corner, { 9, 8, 7, 6, 5, 4, 3, 2, 1 }))
local crossing = {}
for n = -3, 3 do
	table.insert(crossing, at("path_dragon", n * 8, 0))
end
for _, n in { -2, -1, 1, 2 } do
	table.insert(crossing, at("path_dragon", 0, n * 8))
end
check("on a crossing into every arm", (inOrder(crossing, { 1, 2, 3, 4, 5, 6, 7 }) and inOrder(crossing, { 4, 10, 11 }) and inOrder(crossing, { 4, 9, 8 }))
	or (inOrder(crossing, { 7, 6, 5, 4, 3, 2, 1 }) and inOrder(crossing, { 4, 10, 11 }) and inOrder(crossing, { 4, 9, 8 })))
local bend = {}
for n = 0, 8 do
	table.insert(bend, at("path_dragon", 20 * math.sin(n * 0.35), 20 * math.cos(n * 0.35), n * 20))
end
check("and in a bend", inOrder(bend, { 1, 2, 3, 4, 5, 6, 7, 8, 9 }) or inOrder(bend, { 9, 8, 7, 6, 5, 4, 3, 2, 1 }))
local one = order({ at("path_dragon", 0, 0) })
local front, back
for _, e in one do
	if e.x == 0 and e.z == -3 then
		front = e.far
	elseif e.x == 0 and e.z == 3 then
		back = e.far
	end
end
check("one alone lights up from its back to its front", front > back)
check("its clip has the wave in the middle when the embers do", math.abs(PathMoves.clipTime(10, 1000 + PathMoves.WAVE.every - PathMoves.since(10, 1000)) - PathMoves.WAVE.at) < 1e-6)
local up, seenUp = 0, true
for t = 0, 17.9, 0.1 do
	if PathMoves.isUp(10, t) then
		up += 1
		local clip = PathMoves.clipTime(10, t)
		seenUp = seenUp and clip > 11.6 and clip < 15.05 -- the wave in Path_Dragon_Idle is from 12 to 14.9
	end
end
check("the scales show as long as they are up in the clip", seenUp and up >= 30, up / 10 .. " s")
local hidden = join({ at("path_dragon", 0, 0), at("path_dirt", 4, 0) })[1].run
check("no embers from under another kind", PathMoves.runAt(hidden, 2, 0) == nil and PathMoves.runAt(hidden, -2, 0) ~= nil)

local many = {}
for i = 0, 224 do
	table.insert(many, at(ids[i % 15 // 5 + 1], (i % 15) * 8 + random(200) / 100, (i // 15) * 8 + random(200) / 100, random(360)))
end
local t = os.clock()
join(many)
local free = os.clock() - t
for i, p in many do
	p.x, p.z, p.yaw = (i - 1) % 15 * 8, (i - 1) // 15 * 8, 0
end
t = os.clock()
join(many)
local grid = os.clock() - t
local known = {}
local first = PathShape.join(many, PathLayers.lifts(many), known)
t = os.clock()
local again = PathShape.join(many, PathLayers.lifts(many), known)
print(string.format("225 moving tiles: %.0f ms all turned, %.0f ms on the grid, %.0f ms if nothing changed", free * 1000, grid * 1000, (os.clock() - t) * 1000))
check("what is known is used again", first[7] == again[7])

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
