-- Curved paths (src/shared/PathCurves.luau): round corners and bends.
--   lune run tests/paths/curved.luau [file for the parts of the scenes, to draw them]
-- 1. Everything drawn has its line: grass right outside it, and path right inside.
-- 2. Nowhere do two kinds lie over each other, and away from the corners the same path shows as with
--    straight ones. No hole opens in a path or between two kinds.
-- 3. About as much ground is covered as before.
-- 4. The blocks and wedges cover just what the shape says.
-- 5. The parts of moving paths still move, and big farms stay light.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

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
-- The same paths, all of them curved or those that `which` says.
local function curved(paths, which: ((number) -> boolean)?): { any }
	local out = {}
	for i, p in paths do
		out[i] = table.clone(p)
		out[i].curved = not which or which(i)
	end
	return out
end
local PathLayers = run("src/shared/PathLayers")
local PathShape = run("src/shared/PathShape")
local PathFaces = run("src/shared/PathFaces")
local PathSurface = run("src/shared/Models/PathSurface")

local function kind(id: string): string
	return PathLayers.LOOKS[id].like or id
end
local function at(id: string, x: number, z: number, degrees: number?)
	return { id = id, x = x, y = 0, z = z, yaw = math.rad(degrees or 0) }
end
-- "x" is a tile, on a grid of `step` studs.
local function map(id: string, rows: { string }, x0: number?, z0: number?, step: number?): { any }
	local out = {}
	for r, row in rows do
		for c = 1, #row do
			if string.sub(row, c, c) == "x" then
				table.insert(out, at(id, (x0 or 0) + (c - 1) * (step or 8), (z0 or 0) + (r - 1) * (step or 8)))
			end
		end
	end
	return out
end
local function both(...): { any }
	local out = {}
	for _, list in { ... } do
		table.move(list, 1, #list, #out + 1, out)
	end
	return out
end
local function arch(id: string, turn: number, far: number, count: number, x: number?, z: number?): { any }
	local out = {}
	local px, pz = x or 0, z or 0
	for n = 0, count - 1 do
		table.insert(out, at(id, px, pz, n * turn))
		px += far * math.cos(math.rad(n * turn + turn / 2))
		pz -= far * math.sin(math.rad(n * turn + turn / 2))
	end
	return out
end

local WAY = { "xxx..", "..x..", "..xxx", "....x", "....x" }
local scenes: { { name: string, paths: { any }, loose: boolean?, which: ((number) -> boolean)? } } = {
	{ name = "one tile", paths = map("land_path_gravel", { "x" }) },
	{ name = "a path with bends", paths = map("land_path_gravel", WAY) },
	{ name = "steps", paths = map("path_dirt", { "xx...", ".xx..", "..xx.", "...xx" }) },
	{ name = "a cross", paths = map("path_brick", { "..x..", "..x..", "xxxxx", "..x..", "..x.." }) },
	{ name = "a yard with a hole", paths = map("land_path_cobble", { "xxxx", "x..x", "x..x", "xxxx" }) },
	{ name = "corner to corner", paths = map("path_mosaic", { "x..", ".x.", "..x" }) },
	{ name = "two wide", paths = map("path_log", { "xxxx..", "xxxx..", "..xx..", "..xxxx", "..xxxx" }) },
	{ name = "half a tile along", paths = { at("path_brook", 0, 0), at("path_brook", 8, 4), at("path_brook", 16, 8), at("path_brook", 24, 12) } },
	{ name = "over a yard", paths = both(map("path_dirt", { "xxxxxxx", "xxxxxxx", "xxxxxxx", "xxxxxxx", "xxxxxxx" }), map("path_mosaic", { "xxx", "..x", "..xx" }, 8, 8)) },
	{ name = "over a yard, off its grid", paths = both(map("path_dirt", { "xxxxxxx", "xxxxxxx", "xxxxxxx", "xxxxxxx", "xxxxxxx" }), map("path_brick", { "xxx", "..x", "..xx" }, 11, 10)) },
	{ name = "into another path", paths = both(map("land_path_flagstone", { "xxxxx" }), map("land_path_boardwalk", { "x", "x", "x" }, 16, 8)) },
	{ name = "big and small gravel", paths = both({ at("land_gravel_yard", 0, 0) }, map("land_path_gravel", { "xxx", "..x" }, 12, 4)) },
	{ name = "cogs", paths = map("path_cogs", WAY) },
	{ name = "a brook", paths = map("path_brook", WAY) },
	{ name = "dragon scales", paths = map("path_dragon", WAY) },
	{ name = "turned bit by bit", paths = arch("land_path_cobble", 15, 7, 9), loose = true },
	{ name = "turned more", paths = arch("path_dirt", 30, 8, 5), loose = true },
}

-- Every scene again with every other tile curved, and with the first ones.
for n = 1, #scenes do
	local one = scenes[n]
	if #one.paths > 1 then
		table.insert(scenes, { name = one.name .. ", every other tile", paths = one.paths, loose = one.loose, which = function(i)
			return i % 2 == 1
		end })
		table.insert(scenes, { name = one.name .. ", two tiles", paths = one.paths, loose = one.loose, which = function(i)
			return i == 3 or i == #one.paths - 3
		end })
	end
end

local function covers(faces, x: number, z: number): boolean
	for _, face in faces do
		if PathFaces.holds(face, { x = x, z = z }) then
			return true
		end
	end
	return false
end
local function facesOf(p, shape): { any }
	local size = PathShape.sizeOf(p.id)
	local out = table.clone(shape.faces or { PathFaces.square(p.x, p.z, p.yaw, size, size) })
	for _, face in shape.more do
		table.insert(out, face)
	end
	return out
end
-- What shows at a place: { [kind] = true }.
local function shows(paths, all, x: number, z: number): { [string]: boolean }
	local out = {}
	for i, p in paths do
		if all[i] and math.abs(p.x - x) < 24 and math.abs(p.z - z) < 24 and covers(all[i], x, z) then
			out[kind(p.id)] = true
		end
	end
	return out
end
local function faces(paths, shapes)
	local all = {}
	for i, p in paths do
		all[i] = shapes[i] and facesOf(p, shapes[i])
	end
	return all
end
local function covered(piece, x: number, z: number, more: number): boolean
	local dx, dz = x - piece.x, z - piece.z
	local c, s = math.cos(piece.yaw), math.sin(piece.yaw)
	local lx, lz = dx * c - dz * s, dx * s + dz * c
	local hx, hz = piece.sx / 2 + more, piece.sz / 2 + more
	return math.abs(lx) <= hx and math.abs(lz) <= hz and (not piece.wedge or lx / piece.sx - lz / piece.sz >= -more / math.min(piece.sx, piece.sz))
end

-- Where a real part shows and which spot of its picture, as in joined.luau (measured in Studio).
local V = roblox.Vector3
local AXES = { Top = { u = V.new(-1, 0, 0), v = V.new(0, 0, -1) }, Right = { u = V.new(0, 0, -1), v = V.new(0, -1, 0) } }
local function partsOf(p, shape): any
	local model = roblox.Instance.new("Model")
	PathSurface.apply(model, p.id, shape, p, roblox.CFrame.new(p.x, 0, p.z) * roblox.CFrame.Angles(0, p.yaw, 0))
	return model
end
local function shownBy(part, p): boolean
	local l, h = part.CFrame:PointToObjectSpace(p), part.Size / 2
	return math.abs(l.X) <= h.X + 1e-3 and math.abs(l.Y) <= h.Y + 1e-3 and math.abs(l.Z) <= h.Z + 1e-3 and (part.ClassName ~= "WedgePart" or l.Y / h.Y <= l.Z / h.Z + 1e-3)
end
local function pictureAt(part, p): (number, number)
	local texture = part:FindFirstChildOfClass("Texture")
	local axes = AXES[texture.Face.Name]
	local l, h = part.CFrame:PointToObjectSpace(p), part.Size / 2
	local turn = math.rad(texture.Rotation)
	local a, b, c, d = l:Dot(axes.u), l:Dot(axes.v), math.cos(turn), math.sin(turn)
	return ((a * c + b * d + math.abs(h:Dot(axes.u)) + texture.OffsetStudsU) / texture.StudsPerTileU) % 1, ((b * c - a * d + math.abs(h:Dot(axes.v)) + texture.OffsetStudsV) / texture.StudsPerTileV) % 1
end
local function apart(a: number, b: number): number
	local d = math.abs(a - b) % 1
	return math.min(d, 1 - d)
end

local film = {}
for _, scene in scenes do
	local paths = scene.paths
	local lifts = PathLayers.lifts(paths)
	local straight = PathShape.join(paths, lifts)
	local round = PathShape.join(curved(paths, scene.which), lifts)
	local before, after = faces(paths, straight), faces(paths, round)
	local x1, z1, x2, z2 = math.huge, math.huge, -math.huge, -math.huge
	for _, p in paths do
		x1, z1, x2, z2 = math.min(x1, p.x - 12), math.min(z1, p.z - 12), math.max(x2, p.x + 12), math.max(z2, p.z + 12)
	end
	local pieces = {}
	local count = 0
	for i, shape in round do
		if shape then
			pieces[i] = PathSurface.pieces(paths[i].id, shape, paths[i])
			count += #pieces[i]
		end
	end
	local was, now, twice, wrong, holes = 0, 0, 0, 0, 0
	for x = x1 + 0.123, x2, 0.63 do
		for z = z1 + 0.071, z2, 0.63 do
			local a, b = shows(paths, before, x, z), shows(paths, after, x, z)
			was += if next(a) then 1 else 0
			now += if next(b) then 1 else 0
			local kinds = 0
			for _ in b do
				kinds += 1
			end
			-- Not right on a line.
			local clear = true
			for dx = -1, 1, 2 do
				for dz = -1, 1, 2 do
					local c = shows(paths, after, x + dx * 0.04, z + dz * 0.04)
					for k in b do
						clear = clear and c[k]
					end
					for k in c do
						clear = clear and b[k]
					end
				end
			end
			if not clear then
				continue
			end
			twice += if kinds > 1 then 1 else 0
			local drawn = {}
			for i, list in pieces do
				for _, piece in list do
					if covered(piece, x, z, 0) then
						drawn[kind(paths[i].id)] = true
						break
					end
				end
			end
			for k in b do
				wrong += if drawn[k] then 0 else 1
			end
			for k in drawn do
				wrong += if b[k] then 0 else 1
			end
		end
	end
	-- The lines: closed all round, with the path on one side only.
	local off = 0
	for i, shape in round do
		for _, l in if shape then shape.lines else {} do
			local mx, mz = (l.x1 + l.x2) / 2, (l.z1 + l.z2) / 2
			local mine = kind(paths[i].id)
			local inside, outside = shows(paths, after, mx - l.nx * 0.1, mz - l.nz * 0.1), shows(paths, after, mx + l.nx * 0.1, mz + l.nz * 0.1)
			if not inside[mine] or outside[mine] or (l.other ~= nil) ~= (next(outside) ~= nil) then
				off += 1
			end
		end
	end
	-- The real parts: something shows on every face of the shape, with the right spot of the picture.
	local bad = 0
	for i, shape in round do
		local p = paths[i]
		if not shape or not shape.curved then
			continue
		end
		local look, frame = PathLayers.LOOKS[p.id], shape.frame
		local model = partsOf(p, shape)
		for _, face in after[i] do
			for n = 1, #face do
				local a, b, c = face[1], face[n], face[n % #face + 1]
				local at = V.new(a.x * 0.2 + b.x * 0.37 + c.x * 0.43, look.top, a.z * 0.2 + b.z * 0.37 + c.z * 0.43)
				local there = (roblox.CFrame.new(frame.x, 0, frame.z) * roblox.CFrame.Angles(0, frame.yaw, 0)):PointToObjectSpace(at)
				local found = false
				for _, part in model:GetChildren() do
					if part.Name == "Surface" and shownBy(part, at) then
						found = true
						local u, v = pictureAt(part, at)
						local up = part.CFrame:VectorToWorldSpace(if part.ClassName == "Part" then V.yAxis else V.xAxis).Y
						if up < 0.999 or apart(u, (look.cell / 2 - there.X) / look.cell) > 0.002 or apart(v, (look.cell / 2 - there.Z) / look.cell) > 0.002 then
							bad += 1
						end
					end
				end
				bad += if found then 0 else 1
			end
		end
	end
	local change = (now - was) / was
	check(scene.name, twice == 0 and wrong == 0 and bad == 0 and off <= (if scene.loose then 3 else 0) and math.abs(change) < (if #paths == 1 then 0.2 else 0.1), string.format("%d twice, %d not as the shape, %d pictures off, %d lines off, ground %+.1f%%, %d pieces for %d tiles", twice, wrong, bad, off, change * 100, count, #paths))
	table.insert(film, { name = scene.name, paths = paths, lifts = lifts, round = round, straight = straight })
end

-- Over a yard no grass may show, whatever the corners do.
for _, scene in film do
	if string.find(scene.name, "over a yard", 1, true) then
		local all = faces(scene.paths, scene.round)
		local grass = 0
		for x = 1.03, 47, 0.31 do
			for z = 1.07, 31, 0.31 do
				grass += if next(shows(scene.paths, all, x, z)) then 0 else 1
			end
		end
		check(scene.name .. ": no hole", grass == 0, grass)
	end
end

for _, scene in film do
	local all, still = 0, 0
	for _, shape in scene.round do
		if shape and shape.moves then
			all += 1
			still += if shape.moves.cell or next(shape.moves.spots) then 0 else 1
		end
	end
	if all > 0 then
		print(string.format("      %s: %d of %d tiles have moving parts", scene.name, all - still, all))
	end
end

-- One tile of a path with two bends: only what is round it changes.
do
	local paths = map("land_path_gravel", WAY)
	local lifts = PathLayers.lifts(paths)
	local straight = faces(paths, PathShape.join(paths, lifts))
	for i, p in paths do
		local round = PathShape.join(curved(paths, function(n)
			return n == i
		end), lifts)
		local all = faces(paths, round)
		local far, own = 0, 0
		for x = -8.1, 44, 0.71 do
			for z = -8.1, 44, 0.71 do
				if next(shows(paths, straight, x, z)) ~= next(shows(paths, all, x, z)) then
					local away = math.max(math.abs(x - p.x), math.abs(z - p.z))
					if away > 8.01 then
						far += 1
					else
						own += 1
					end
				end
			end
		end
		local corner = i == 1 or i == 3 or i == 5 or i == 7 or i == 9
		check("only tile " .. i .. " is curved", far == 0 and (own > 0) == corner and (round[i].curved ~= nil) == corner, own)
	end
end

-- A big farm.
do
	local seed = 5
	local function random(n: number): number
		seed = (seed * 48271) % 2147483647
		return seed % n
	end
	local paths, x, z = {}, 0, 0
	for _ = 1, 400 do
		table.insert(paths, at("land_path_gravel", x * 8, z * 8))
		if random(2) == 0 then
			x = math.clamp(x + random(3) - 1, 0, 30)
		else
			z = math.clamp(z + random(3) - 1, 0, 30)
		end
	end
	local lifts = PathLayers.lifts(paths)
	local function parts(shapes): number
		local n = 0
		for i, shape in shapes do
			n += if shape then #PathSurface.pieces(paths[i].id, shape, paths[i]) + #shape.lines else 0
		end
		return n
	end
	local known = {}
	local straight = PathShape.join(paths, lifts, known)
	local t = os.clock()
	local round = PathShape.join(curved(paths), lifts, known)
	local took = (os.clock() - t) * 1000
	t = os.clock()
	PathShape.join(paths, lifts, known)
	print(string.format("400 tiles: %d parts, %d curved; %.0f ms, %.0f ms curved", parts(straight), parts(round), (os.clock() - t) * 1000, took))
	check("turning it off again gives the straight ones", parts(PathShape.join(paths, lifts, known)) == parts(straight))
end

local file = process.args[1]
if file then
	local out = {}
	for _, scene in film do
		for _, look in { "straight", "round" } do
			local parts = {}
			for i, shape in scene[look] do
				if shape then
					local p = scene.paths[i]
					for _, part in partsOf(p, shape):GetChildren() do
						local texture = part:FindFirstChildOfClass("Texture")
						table.insert(parts, {
							name = part.Name,
							wedge = part.ClassName == "WedgePart",
							at = { part.CFrame:GetComponents() },
							size = { part.Size.X, part.Size.Y, part.Size.Z },
							color = { part.Color.R, part.Color.G, part.Color.B },
							tint = texture and { texture.Color3.R, texture.Color3.G, texture.Color3.B },
							kind = kind(p.id),
							clear = part.Transparency,
						})
					end
				end
			end
			table.insert(out, { name = scene.name, look = look, parts = parts })
		end
	end
	fs.writeFile(file, serde.encode("json", out))
end

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
