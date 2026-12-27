-- How touching paths are drawn as one (src/shared/PathShape.luau, Models/PathSurface.luau).
--   lune run tests/paths/joined.luau
-- 1. The outline is drawn once all around, and nowhere inside; a seam wherever two kinds meet.
-- 2. The blocks and wedges cover exactly the square of a path, and the picture on every one of
--    them is where the shape says, as it was measured in Studio.
-- 3. How many parts big farms take.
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
loaded["src/shared/BarnPen"] = {}
loaded["src/shared/Config/Catalog"] = {
	get = function(id)
		local size = if id == "land_gravel_yard" then 16 else 8
		return { id = id, category = "Paths", size = roblox.Vector3.new(size, 0.4, size) }
	end,
}
local PathLayers = run("src/shared/PathLayers")
local PathShape = run("src/shared/PathShape")
local PathSurface = run("src/shared/Models/PathSurface")
local CFrame, Vector3 = roblox.CFrame, roblox.Vector3

local ids = {}
for id in PathLayers.LOOKS do
	table.insert(ids, id)
end
table.sort(ids)
local function kind(id: string): string
	return PathLayers.LOOKS[id].like or id
end
local function at(id: string, x: number, z: number, degrees: number?)
	return { id = id, x = x, y = 0, z = z, yaw = math.rad(degrees or 0) }
end
local function length(l: any): number
	return math.sqrt((l.x2 - l.x1) ^ 2 + (l.z2 - l.z1) ^ 2)
end
local function edges(paths: { any }): (number, number, { any }, { number })
	local lifts = PathLayers.lifts(paths)
	local shapes = PathShape.join(paths, lifts)
	local rim, seam = 0, 0
	for i in paths do
		for _, l in if shapes[i] then shapes[i].lines else {} do
			if l.other then
				seam += length(l)
			else
				rim += length(l)
			end
		end
	end
	return rim, seam, shapes, lifts
end
local function near(a: number, b: number, slack: number?): boolean
	return math.abs(a - b) < (slack or 0.01)
end

check("one tile has four sides", near(edges({ at("path_brick", 0, 0, 20) }), 32))
check("two side by side are one", near(edges({ at("path_brick", 0, 0), at("path_brick", 8, 0) }), 48))
check("two that overlap too, edges in line", near(edges({ at("path_brick", 0, 0), at("path_brick", 4, 0) }), 40))
check("two on one spot", near(edges({ at("path_brick", 0, 0), at("path_brick", 0, 0, 90) }), 32))
check("a yard and a gravel tile are one kind", near(edges({ at("land_gravel_yard", 0, 0), at("land_path_gravel", 12, 4) }), 80))
local rim, seam = edges({ at("path_brick", 0, 0), at("path_dirt", 8, 0) })
check("a seam side by side", near(rim, 48) and near(seam, 8), rim .. ", " .. seam)
rim, seam = edges({ at("path_brick", 0, 0), at("path_dirt", 4, 4) })
check("a seam where one overlaps the other", near(rim, 48) and near(seam, 8), rim .. ", " .. seam)
rim, seam = edges({ at("land_gravel_yard", 0, 0), at("path_dirt", 0, 0, 30) })
check("a seam all round one inside another", near(rim, 64) and near(seam, 32), rim .. ", " .. seam)
rim = edges({ at("path_brick", 0, 0), at("path_brick", 8.6, 0) })
check("a gap stays a gap", near(rim, 64))

-- Random farms: a point just outside every line isn't on a path of that kind, one just inside is,
-- and every step along the sides of a tile that is an outline is drawn once.
local function onKind(paths, shapes, k: string, x: number, z: number, more: number): boolean
	for i, p in paths do
		if shapes[i] and kind(p.id) == k then
			local squares = { { x = p.x, z = p.z, yaw = p.yaw, size = PathShape.sizeOf(p.id) } }
			for _, f in shapes[i].fill do
				table.insert(squares, f)
			end
			for _, q in squares do
				local l = (CFrame.new(q.x, 0, q.z) * CFrame.Angles(0, q.yaw, 0)):PointToObjectSpace(Vector3.new(x, 0, z))
				if math.abs(l.X) < q.size / 2 + more and math.abs(l.Z) < q.size / 2 + more then
					return true
				end
			end
		end
	end
	return false
end
local lines, inside, outside, missing, along, stuck = 0, 0, 0, 0, 0, 0
local seed = 5
local function random(n: number): number
	seed = (seed * 48271) % 2147483647
	return seed % n
end
for farm = 1, 60 do
	local paths = {}
	for _ = 1, 25 do
		local id = ids[random(4) + 1]
		table.insert(paths, if farm % 2 == 0 then at(id, random(4000) / 100, random(4000) / 100, random(360)) else at(id, random(10) * 4, random(10) * 4, random(4) * 90))
	end
	local _, _, shapes = edges(paths)
	local rims = {}
	for i, p in paths do
		for _, l in if shapes[i] then shapes[i].lines else {} do
			lines += 1
			if not l.other then
				table.insert(rims, l)
			end
			local x, z = (l.x1 + l.x2) / 2, (l.z1 + l.z2) / 2
			if not onKind(paths, shapes, kind(p.id), x - l.nx * 0.03, z - l.nz * 0.03, 0) then
				inside += 1
			end
			if onKind(paths, shapes, kind(p.id), x + l.nx * 0.2, z + l.nz * 0.2, 0) then
				outside += 1
			end
		end
		for _, f in if shapes[i] then shapes[i].fill else {} do -- fills cover only little steps
			local back = f.size / 2 - 0.05
			for _, side in { -1, 1 } do
				local q = (CFrame.new(f.x, 0, f.z) * CFrame.Angles(0, f.yaw, 0)) * Vector3.new(side * back, 0, -back)
				local plain = table.clone(shapes)
				for n, shape in plain do
					plain[n] = { fill = {} }
				end
				if not onKind(paths, plain, kind(p.id), q.X, q.Z, 1.4) then
					stuck += 1
				end
			end
		end
	end
	-- Walk round every tile.
	for i, p in paths do
		if not shapes[i] then
			continue
		end
		local half = PathShape.sizeOf(p.id) / 2
		for side = 0, 3 do
			local cf = CFrame.new(p.x, 0, p.z) * CFrame.Angles(0, p.yaw + side * math.pi / 2, 0)
			for t = -half + 0.35, half - 0.35, 0.5 do
				local out, on = cf * Vector3.new(t, 0, -half - 0.2), cf * Vector3.new(t, 0, -half)
				local free = true
				for _, id in ids do
					free = free and not onKind(paths, shapes, kind(id), out.X, out.Z, 0)
				end
				if free then
					along += 1
					local best = math.huge
					for _, l in rims do
						local size = length(l)
						local dx, dz = (l.x2 - l.x1) / size, (l.z2 - l.z1) / size
						local s = math.clamp((on.X - l.x1) * dx + (on.Z - l.z1) * dz, 0, size)
						best = math.min(best, math.sqrt((l.x1 + dx * s - on.X) ^ 2 + (l.z1 + dz * s - on.Z) ^ 2))
					end
					if best > 0.12 then
						missing += 1
					end
				end
			end
		end
	end
end
check("every line has its path on one side", inside == 0, inside .. " of " .. lines)
check("and none of that kind on the other", outside <= lines * 0.01, outside .. " of " .. lines)
check("the outline has no gaps", missing <= along * 0.005, missing .. " of " .. along)
check("the squares over little steps stay on their path", stuck == 0, stuck)

-- What a wedge or a block covers, seen from above, and where its picture is, as measured in Studio
-- (edit mode, 27 December 2026): the top of a block and the sides of a wedge.
local AXES = {
	Top = { u = Vector3.new(-1, 0, 0), v = Vector3.new(0, 0, -1) },
	Right = { u = Vector3.new(0, 0, -1), v = Vector3.new(0, -1, 0) },
	Left = { u = Vector3.new(0, 0, 1), v = Vector3.new(0, -1, 0) },
}
local function covers(part: any, p: any): boolean
	local l, h = part.CFrame:PointToObjectSpace(p), part.Size / 2
	if math.abs(l.X) > h.X + 1e-3 or math.abs(l.Y) > h.Y + 1e-3 or math.abs(l.Z) > h.Z + 1e-3 then
		return false
	end
	return part.ClassName ~= "WedgePart" or l.Y / h.Y <= l.Z / h.Z + 1e-3 -- full height at the back
end
local function picture(part: any, p: any): (number, number)
	local texture = part:FindFirstChildOfClass("Texture")
	local axes = AXES[texture.Face.Name]
	local l, h = part.CFrame:PointToObjectSpace(p), part.Size / 2
	local function along(axis, offset: number, per: number): number
		return ((l:Dot(axis) + math.abs(h:Dot(axis)) + offset) / per) % 1
	end
	return along(axes.u, texture.OffsetStudsU, texture.StudsPerTileU), along(axes.v, texture.OffsetStudsV, texture.StudsPerTileV)
end
local function apart(a: number, b: number): number
	local d = math.abs(a - b) % 1
	return math.min(d, 1 - d)
end
local holes, wrong, flips, up = 0, 0, 0, 0
for n = 1, 300 do
	local id = ids[n % #ids + 1]
	local rec = at(id, random(4000) / 100, random(4000) / 100, if n % 4 == 0 then random(4) * 90 else random(3600) / 10)
	local frame = { x = random(4000) / 100, z = random(4000) / 100, yaw = math.rad(random(3600) / 10) }
	local size = PathShape.sizeOf(id)
	local model = roblox.Instance.new("Model")
	local home = CFrame.new(100, 7, 30) * CFrame.Angles(0, 1.1, 0)
	local stands = home * CFrame.new(rec.x, 0.02, rec.z) * CFrame.Angles(0, rec.yaw, 0)
	PathSurface.apply(model, id, { frame = frame, lines = {}, fill = {}, whole = false }, rec, stands)
	local parts = model:GetChildren()
	local look = PathLayers.LOOKS[id]
	for _ = 1, 30 do
		local x, z = (random(1000) / 1000 - 0.5) * size, (random(1000) / 1000 - 0.5) * size
		local p = stands * Vector3.new(x, look.top, z)
		local found = 0
		for _, part in parts do
			if covers(part, p) then
				found += 1
				local face = part.CFrame:VectorToWorldSpace(if part.ClassName == "Part" then Vector3.yAxis elseif part:FindFirstChildOfClass("Texture").Face.Name == "Right" then Vector3.xAxis else -Vector3.xAxis)
				if face.Y < 0.999 then
					up += 1
				end
				local texture = part:FindFirstChildOfClass("Texture")
				local u, v = picture(part, p)
				local there = (home * CFrame.new(frame.x, 0, frame.z) * CFrame.Angles(0, frame.yaw, 0)):PointToObjectSpace(p)
				local U, V = (look.cell / 2 - there.X) / look.cell, (look.cell / 2 - there.Z) / look.cell
				-- Is this picture lying the right way round?
				local su = part.CFrame:VectorToWorldSpace(AXES[texture.Face.Name].u)
				local want = (home * CFrame.Angles(0, frame.yaw, 0)):VectorToWorldSpace(Vector3.new(-1, 0, 0))
				if su:Dot(want) < 0 then
					U, V = 1 - U, 1 - V
				elseif su:Dot(want) < 0.999 then
					flips += 1
				end
				if apart(u, U) > 0.002 or apart(v, V) > 0.002 then
					wrong += 1
				end
			end
		end
		if found == 0 then
			holes += 1
		end
	end
	-- Nothing sticks out.
	for _, part in parts do
		local h = part.Size / 2
		for _, c in if part.ClassName == "WedgePart" then { Vector3.new(h.X, -h.Y, h.Z), Vector3.new(h.X, h.Y, h.Z), Vector3.new(h.X, -h.Y, -h.Z) } else { Vector3.new(h.X, h.Y, h.Z), Vector3.new(-h.X, h.Y, -h.Z) } do
			local l = stands:PointToObjectSpace(part.CFrame * c)
			if math.max(math.abs(l.X), math.abs(l.Z)) > size / 2 + 0.01 then
				holes += 1
			end
		end
	end
end
check("the pieces cover the square and no more", holes == 0, holes)
check("their pictures look up", up == 0, up)
check("and lie where the shape says", wrong == 0 and flips == 0, wrong .. " wrong")

-- Parts on big farms.
local function parts(paths: { any }): number
	local _, _, shapes = edges(paths)
	local count = 0
	for i, p in paths do
		local shape = shapes[i]
		if shape then
			count += #PathShape.pieces(PathShape.sizeOf(p.id), p.yaw - shape.frame.yaw)
			for _, f in shape.fill do
				count += #PathShape.pieces(f.size, f.yaw - shape.frame.yaw)
			end
			for _, l in shape.lines do
				count += if l.other or PathSurface.LOOSE[kind(p.id)].slope then 1 else 0
			end
		end
	end
	return count
end
local grid, free = {}, {}
for i = 0, 224 do
	local x, z = (i % 15) * 8, (i // 15) * 8
	table.insert(grid, at(ids[(i % 15 // 5 + i // 75) % #ids + 1], x, z))
	table.insert(free, at(ids[(i % 15 // 5 + i // 75) % #ids + 1], x + random(200) / 100, z + random(200) / 100, random(360)))
end
print(string.format("225 tiles: %d parts on the grid, %d all at different angles", parts(grid), parts(free)))
local known = {}
local t = os.clock()
PathShape.join(free, PathLayers.lifts(free), known)
local first = os.clock() - t
free[100].x += 1
t = os.clock()
PathShape.join(free, PathLayers.lifts(free), known)
print(string.format("%.0f ms at first, %.0f ms after a change", first * 1000, (os.clock() - t) * 1000))

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
