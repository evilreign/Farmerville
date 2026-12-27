--!strict
-- How the paths of a farm join into one. Pure logic on saved records, no instances.
--
-- Every path is a flat square with a picture that repeats. All that touch and are of one kind
-- show one picture, lined up to one frame, so nothing is seen where they meet, at any angle.
-- Only the outside of the whole shape gets an edge, and where two kinds meet a soft strip runs
-- over the seam.
--
--   PathShape.join(paths, lifts, known?)   what to draw for each path (see Shape). `known` is a
--                                table that the caller keeps between calls: it makes them quick
--   PathShape.alone(size)          what to draw for one path that touches nothing
--   PathShape.triangles(face)      a face as right-angled triangles
--
-- All paths lie at one height. A path is cut away under the ones over it, because two pictures
-- over each other would change places with the distance.

local Catalog = require(script.Parent.Config.Catalog)
local PathLayers = require(script.Parent.PathLayers)

local PathShape = {}

type Record = PathLayers.Record

export type Frame = { x: number, z: number, yaw: number }
-- A line along a side of a path: a piece of the outline, or with `other` the seam to a path of that
-- kind. (nx, nz) points away from the path.
export type Line = { x1: number, z1: number, x2: number, z2: number, nx: number, nz: number, other: string? }
export type Point = { x: number, z: number }
export type Face = { Point } -- without a dent, in order round it
-- `faces`: the parts of the surface that show; nil if it is the whole square, uncut. `more`: over the
-- little steps that turned paths leave, and over little holes between them.
-- `whole`: nothing overlaps the path and the picture lies as it does, so its moving parts can show.
export type Shape = { frame: Frame, lines: { Line }, faces: { Face }?, more: { Face }, whole: boolean }
export type Known = { [string]: { lines: { Line }, faces: { Face }? } }
-- A triangle with its right angle at (x, z). Its sides from there go `along` the direction of `yaw`
-- (its -Z) and `across` it (its -X).
export type Corner = { x: number, z: number, yaw: number, along: number, across: number }

local QUARTER = math.pi / 2
local BESIDE = 0.1 -- how far outside a side is looked for what lies next to it
local EDGE = 0.05 -- a path reaches this much further when others look for it, so that no gap counts
local SHORT = 0.06 -- lines shorter than this are left out
local FAR = 23.5
local STEP = 1.3 -- a step in the outline up to this deep is evened out
local SLOPE = 3 -- over at most this many times its depth
local HOLE = 5 -- square studs of a gap between paths that is filled
local THIN = 0.02 -- studs; what is thinner isn't drawn

local function sizeOf(id: string): number
	return (Catalog.get(id) :: any).size.X
end
PathShape.sizeOf = sizeOf

local function kind(id: string): string
	return PathLayers.LOOKS[id].like or id
end

local function sameFloor(a: Record, b: Record): boolean
	return math.round(a.y * 10) == math.round(b.y * 10)
end

-- (x, z) seen from the middle of `p` in its own directions.
local function into(p: Record | Frame, x: number, z: number): (number, number)
	local dx, dz = x - p.x, z - p.z
	local c, s = math.cos(p.yaw), math.sin(p.yaw)
	return dx * c - dz * s, dx * s + dz * c
end

local function contains(p: Record, x: number, z: number, more: number): boolean
	local half = sizeOf(p.id) / 2 + more
	local lx, lz = into(p, x, z)
	return math.abs(lx) <= half and math.abs(lz) <= half
end

-- Where the line from (x, z) along (dx, dz) goes into and out of `p`.
local function crossing(p: Record, x: number, z: number, dx: number, dz: number, more: number): (number?, number?)
	local half = sizeOf(p.id) / 2 + more
	local ax, az = into(p, x, z)
	local bx, bz = into(p, x + dx, z + dz)
	local from, to = -math.huge, math.huge
	for _, axis in { { ax, bx - ax }, { az, bz - az } } do
		local at, step = axis[1], axis[2]
		if math.abs(step) < 1e-6 then
			if math.abs(at) > half then
				return nil, nil
			end
		else
			local a, b = (-half - at) / step, (half - at) / step
			from, to = math.max(from, math.min(a, b)), math.min(to, math.max(a, b))
		end
	end
	if from >= to then
		return nil, nil
	end
	return from, to
end

local function near(value: number, step: number): boolean
	return math.abs(value - math.round(value / step) * step) < 0.01
end

-- Does the picture of `id` look the same from both frames?
local function sameFrame(id: string, a: Frame | Record, b: Frame | Record): boolean
	local look = PathLayers.LOOKS[id]
	local x, z = into(a, b.x, b.z)
	return math.abs(math.sin((a.yaw - b.yaw) * math.pi / look.turn)) < 0.004 and near(x, look.cell) and near(z, look.cell)
end

local function lengthOf(l: Line): number
	return math.sqrt((l.x2 - l.x1) ^ 2 + (l.z2 - l.z1) ^ 2)
end

-- Where a short line of `a` runs into a line of `b` with the ground between them, the outline
-- goes straight across instead.
local function evenOut(a: Shape, b: Shape)
	for n = #a.lines, 1, -1 do
		local short = a.lines[n]
		local depth = lengthOf(short)
		if depth > STEP then
			continue
		end
		for m, long in b.lines do
			local size = lengthOf(long)
			if size < depth or long.other ~= short.other then
				continue
			end
			-- Both as seen from where they meet.
			local px, pz, qx, qz, x, z
			local fromStart = math.abs(long.x1 - short.x2) + math.abs(long.z1 - short.z2) < 0.05
			if fromStart then
				x, z, px, pz, qx, qz = long.x1, long.z1, short.x1, short.z1, long.x2, long.z2
			elseif math.abs(long.x2 - short.x1) + math.abs(long.z2 - short.z1) < 0.05 then
				x, z, px, pz, qx, qz = long.x2, long.z2, short.x2, short.z2, long.x1, long.z1
			else
				continue
			end
			if (px - x) * long.nx + (pz - z) * long.nz < 0.02 then
				continue
			end
			local reach = math.min(size, depth * SLOPE)
			local tx, tz = x + (qx - x) / size * reach, z + (qz - z) / size * reach
			local dx, dz = tx - px, tz - pz
			local across = math.sqrt(dx * dx + dz * dz)
			local nx, nz = dz / across, -dx / across
			if (px - x) * nx + (pz - z) * nz < 0 then
				nx, nz = -nx, -nz
			end
			-- Its third corner lies a little behind the meeting point, away from the other two, so that
			-- it goes under both paths and no line shows between them.
			local bx, bz = (px - x) / depth + (tx - x) / reach, (pz - z) / depth + (tz - z) / reach
			table.insert(a.more, { { x = px, z = pz }, { x = tx, z = tz }, { x = x - bx * 0.2, z = z - bz * 0.2 } })
			if fromStart then
				a.lines[n] = { x1 = px, z1 = pz, x2 = tx, z2 = tz, nx = nx, nz = nz, other = short.other }
				long.x1, long.z1 = tx, tz
			else
				a.lines[n] = { x1 = tx, z1 = tz, x2 = px, z2 = pz, nx = nx, nz = nz, other = short.other }
				long.x2, long.z2 = tx, tz
			end
			if size - reach < SHORT then
				table.remove(b.lines, m)
			end
			break
		end
	end
end

local function corners(p: Record): Face
	local h = sizeOf(p.id) / 2
	local c, s = math.cos(p.yaw), math.sin(p.yaw)
	local out = {}
	for n, at in { { -h, -h }, { h, -h }, { h, h }, { -h, h } } do
		out[n] = { x = p.x + at[1] * c + at[2] * s, z = p.z - at[1] * s + at[2] * c }
	end
	return out
end

-- Twice the area to the side of the line a-b on which a face lies, 0 on the line.
local function side(a: Point, b: Point, p: Point): number
	return (b.x - a.x) * (p.z - a.z) - (b.z - a.z) * (p.x - a.x)
end

local function area(face: Face): number
	local sum = 0
	for n = 2, #face - 1 do
		sum += side(face[1], face[n], face[n + 1])
	end
	return sum / 2
end

local function areaOf(faces: { Face }): number
	local sum = 0
	for _, face in faces do
		sum += math.abs(area(face))
	end
	return sum
end

-- The part of a face on one side of the line a-b.
local function clip(face: Face, a: Point, b: Point, keep: number): Face
	local out = {}
	for n, p in face do
		local q = face[n % #face + 1]
		local sp, sq = side(a, b, p) * keep, side(a, b, q) * keep
		if sp >= 0 then
			table.insert(out, p)
		end
		if (sp > 0 and sq < 0) or (sp < 0 and sq > 0) then
			local t = sp / (sp - sq)
			table.insert(out, { x = p.x + (q.x - p.x) * t, z = p.z + (q.z - p.z) * t })
		end
	end
	return out
end

-- How wide a face is where it is slimmest, near enough.
local function width(face: Face): number
	local longest = 0
	for n, p in face do
		local q = face[n % #face + 1]
		longest = math.max(longest, (q.x - p.x) ^ 2 + (q.z - p.z) ^ 2)
	end
	return if longest > 0 then math.abs(area(face)) / math.sqrt(longest) else 0
end

-- Takes a face away from others.
local function without(faces: { Face }, hole: Face): { Face }
	local turn = if area(hole) > 0 then 1 else -1
	local out = {}
	for _, face in faces do
		local inside = face
		local pieces = {}
		for n, a in hole do
			local b = hole[n % #hole + 1]
			local outside = clip(inside, a, b, -turn)
			if #outside >= 3 and width(outside) > THIN / 2 then
				table.insert(pieces, outside)
			end
			inside = clip(inside, a, b, turn)
			if #inside < 3 then
				break
			end
		end
		if #inside >= 3 and width(inside) > THIN / 2 then
			for _, piece in pieces do
				table.insert(out, piece)
			end
		else
			table.insert(out, face) -- they don't meet
		end
	end
	return out
end

-- Little gaps where paths meet at angles look like holes: the path with the longest side there
-- goes on over them.
local function fillHoles(paths: { Record }, shapes: { [number]: Shape? })
	local function spot(x: number, z: number): string
		return math.round(x * 2) .. "," .. math.round(z * 2)
	end
	type Side = { line: Line, owner: number, used: boolean? }
	local starts: { [string]: { Side } } = {}
	local all: { Side } = {}
	for i in paths do
		local shape = shapes[i]
		for _, line in if shape then shape.lines else {} do
			if not line.other then
				local entry: Side = { line = line, owner = i }
				table.insert(all, entry)
				local key = spot(line.x1, line.z1)
				starts[key] = starts[key] or {}
				table.insert(starts[key], entry)
			end
		end
	end
	local function after(entry: Side): Side?
		local best: Side?, far = nil, 0.15
		local x, z = entry.line.x2, entry.line.z2
		for dx = -0.5, 0.5, 0.5 do
			for dz = -0.5, 0.5, 0.5 do
				for _, other in starts[spot(x + dx, z + dz)] or {} do
					local d = math.abs(other.line.x1 - x) + math.abs(other.line.z1 - z)
					if d < far and other ~= entry and not other.used and sameFloor(paths[other.owner], paths[entry.owner]) then
						best, far = other, d
					end
				end
			end
		end
		return best
	end
	for _, start in all do
		if start.used or lengthOf(start.line) > 8 then
			continue
		end
		local loop = { start }
		local at = start
		local closed = false
		while #loop < 12 do
			if #loop > 1 and math.abs(at.line.x2 - start.line.x1) + math.abs(at.line.z2 - start.line.z1) < 0.15 then
				closed = true
				break
			end
			local nextOne = after(at)
			if not nextOne or table.find(loop, nextOne) then
				break
			end
			at = nextOne
			table.insert(loop, at)
		end
		if not closed then
			continue
		end
		local face: Face = {}
		local owner = start
		local x, z = 0, 0
		for n, entry in loop do
			face[n] = { x = entry.line.x1, z = entry.line.z1 }
			x += entry.line.x1 / #loop
			z += entry.line.z1 / #loop
			if lengthOf(entry.line) > lengthOf(owner.line) then
				owner = entry
			end
		end
		-- Round a hole the sides face inwards.
		local inwards = true
		for _, entry in loop do
			local l = entry.line
			inwards = inwards and (x - l.x1) * l.nx + (z - l.z1) * l.nz > -0.05
		end
		if not inwards or math.abs(area(face)) > HOLE then
			continue
		end
		local id = paths[owner.owner].id
		for _, entry in loop do
			entry.used = true
			if kind(paths[entry.owner].id) ~= kind(id) then
				entry.line.other = id
			else
				local lines = (shapes[entry.owner] :: Shape).lines
				table.remove(lines, table.find(lines, entry.line) :: number)
			end
		end
		for _, p in face do -- a little under its neighbours, so that no line shows
			p.x += (p.x - x) * 0.03
			p.z += (p.z - z) * 0.03
		end
		-- From its middle, so that a dent in it is no trouble.
		for n, p in face do
			table.insert((shapes[owner.owner] :: Shape).more, { p, face[n % #face + 1], { x = x, z = z } })
		end
	end
end

function PathShape.join(paths: { Record }, lifts: { number }, known: Known?): { Shape? }
	local count = #paths
	local shown = {}
	for i in paths do
		if lifts[i] >= 0 then
			table.insert(shown, i)
		end
	end
	-- Who is near whom, and which are one shape: all of a kind that touch.
	local close: { [number]: { number } } = {}
	local group: { number } = table.create(count, 0)
	for i in paths do
		group[i] = i
		close[i] = {}
	end
	local function first(i: number): number
		while group[i] ~= i do
			group[i] = group[group[i]]
			i = group[i]
		end
		return i
	end
	for n, i in shown do
		local p = paths[i]
		for m = n + 1, #shown do
			local j = shown[m]
			local q = paths[j]
			if math.abs(p.x - q.x) < FAR and math.abs(p.z - q.z) < FAR and sameFloor(p, q) and PathLayers.touches(p, q) then
				table.insert(close[i], j)
				table.insert(close[j], i)
				if kind(p.id) == kind(q.id) then
					local a, b = first(i), first(j)
					group[math.max(a, b)] = math.min(a, b)
				end
			end
		end
	end

	-- The picture of a shape lies as it does for most of its paths, so a new one never turns the
	-- picture of a big yard.
	local frames: { [number]: { { frame: Frame, area: number } } } = {}
	for _, i in shown do
		local p = paths[i]
		local g = first(i)
		frames[g] = frames[g] or {}
		local area = sizeOf(p.id) ^ 2
		local found = false
		for _, f in frames[g] do
			if sameFrame(p.id, f.frame, p) then
				f.area += area
				found = true
				break
			end
		end
		if not found then
			table.insert(frames[g], { frame = { x = p.x, z = p.z, yaw = p.yaw }, area = area })
		end
	end
	local frameOf: { [number]: Frame } = {}
	for g, list in frames do
		local best = list[1]
		for _, f in list do
			if f.area > best.area then
				best = f
			end
		end
		frameOf[g] = best.frame
	end

	-- The sides of one path that show, before little steps are evened out.
	local function outline(i: number): { Line }
		local p = paths[i]
		local half = sizeOf(p.id) / 2
		local c, s = math.cos(p.yaw), math.sin(p.yaw)
		local lines: { Line } = {}
		for side = 0, 3 do
			local a = side * QUARTER
			local lnx, lnz = math.round(math.cos(a)), math.round(math.sin(a))
			local ldx, ldz = -lnz, lnx
			local nx, nz = lnx * c + lnz * s, -lnx * s + lnz * c
			local dx, dz = ldx * c + ldz * s, -ldx * s + ldz * c
			local x, z = p.x + (nx - dx) * half, p.z + (nz - dz) * half
			local cuts = { 0, 2 * half }
			for _, j in close[i] do
				local from, to = crossing(paths[j], x, z, dx, dz, 0.001)
				if not from then -- it only comes close
					from, to = crossing(paths[j], x, z, dx, dz, EDGE)
				end
				if not from then
					from, to = crossing(paths[j], x, z, dx, dz, EDGE + BESIDE)
				end
				for _, t in { from or 0, to or 0 } do
					if t > 0 and t < 2 * half then
						table.insert(cuts, t)
					end
				end
			end
			table.sort(cuts)
			local last: Line? = nil
			for n = 2, #cuts do
				local from, to = cuts[n - 1], cuts[n]
				if to - from < 1e-3 then
					continue
				end
				local mid = (from + to) / 2
				local mx, mz = x + dx * mid, z + dz * mid
				local ox, oz = mx + nx * BESIDE, mz + nz * BESIDE
				local ix, iz = mx - nx * BESIDE, mz - nz * BESIDE
				local draw = true
				local top: number? = nil
				for _, j in close[i] do
					local q = paths[j]
					local more = if kind(q.id) == kind(p.id) then EDGE else 0
					local outside, inside = contains(q, ox, oz, more), contains(q, ix, iz, more)
					if kind(q.id) == kind(p.id) then
						-- It goes on there; or both end in one line, which one of them draws.
						local level = contains(q, mx, mz, 0.01) and not contains(q, mx + nx * 0.02, mz + nz * 0.02, 0)
						if outside or (j > i and level) then
							draw = false
						end
					elseif j > i then
						draw = draw and not outside and not inside
					elseif outside and (not top or j > top) then
						top = j
					end
				end
				local other = if top then paths[top].id else nil
				if not draw then
					last = nil
				elseif last and last.other == other then
					last.x2, last.z2 = x + dx * to, z + dz * to
				else
					last = { x1 = x + dx * from, z1 = z + dz * from, x2 = x + dx * to, z2 = z + dz * to, nx = nx, nz = nz, other = other }
					table.insert(lines, last :: Line)
				end
			end
		end
		for n = #lines, 1, -1 do
			local l = lines[n]
			if lengthOf(l) < SHORT then
				table.remove(lines, n)
			end
		end
		return lines
	end

	-- What is left of a path under the others.
	local function cut(i: number): { Face }?
		local p = paths[i]
		local faces: { Face }? = nil
		for _, j in close[i] do
			if j > i and kind(paths[j].id) ~= kind(p.id) and PathLayers.overlaps(p, paths[j]) then
				faces = without(faces or { corners(p) }, corners(paths[j]))
			end
		end
		return faces
	end

	-- Only the paths round a change have to be looked at again.
	local marks: { string } = {}
	for _, i in shown do
		local p = paths[i]
		marks[i] = string.format("%s %.3f %.3f %.4f", p.id, p.x, p.z, p.yaw)
	end
	local fresh: Known = {}
	local out: { Shape? } = {}
	for _, i in shown do
		local p = paths[i]
		local around = { marks[i] }
		local whole = sameFrame(p.id, frameOf[first(i)], p)
		for _, j in close[i] do
			table.insert(around, (if j > i then ">" else "<") .. marks[j])
			whole = whole and not PathLayers.overlaps(p, paths[j])
		end
		local mark = table.concat(around, "|")
		local found = (known and known[mark]) or { lines = outline(i), faces = cut(i) }
		fresh[mark] = found
		local lines = found.lines
		local copy = table.create(#lines)
		for n, l in lines do
			copy[n] = table.clone(l)
		end
		out[i] = { frame = frameOf[first(i)], lines = copy, faces = found.faces, more = {}, whole = whole }
	end
	if known then
		table.clear(known)
		for mark, found in fresh do
			known[mark] = found
		end
	end
	for _, i in shown do
		for _, j in close[i] do
			if kind(paths[i].id) == kind(paths[j].id) then
				evenOut(out[i] :: Shape, out[j] :: Shape)
			end
		end
	end
	fillHoles(paths, out)
	-- What was filled in goes over the paths below, too.
	for _, i in shown do
		local shape = out[i] :: Shape
		for _, j in close[i] do
			if j > i and #shape.more > 0 and kind(paths[i].id) ~= kind(paths[j].id) then
				shape.more = without(shape.more, corners(paths[j]))
			end
		end
		for _, face in shape.more do
			for _, j in close[i] do
				local below = out[j] :: Shape
				if j < i and kind(paths[i].id) ~= kind(paths[j].id) then
					local whole = { corners(paths[j]) }
					local left = without(below.faces or whole, face)
					if below.faces or areaOf(left) < areaOf(whole) - 0.01 then
						below.faces = left
						below.whole = false
					end
				end
			end
		end
	end
	return out
end

function PathShape.alone(size: number): Shape
	local h = size / 2
	return {
		frame = { x = 0, z = 0, yaw = 0 },
		lines = {
			{ x1 = h, z1 = -h, x2 = h, z2 = h, nx = 1, nz = 0 },
			{ x1 = h, z1 = h, x2 = -h, z2 = h, nx = 0, nz = 1 },
			{ x1 = -h, z1 = h, x2 = -h, z2 = -h, nx = -1, nz = 0 },
			{ x1 = -h, z1 = -h, x2 = h, z2 = -h, nx = 0, nz = -1 },
		} :: { Line },
		more = {},
		whole = true,
	}
end

-- Every triangle is cut from its widest corner to the side across.
function PathShape.triangles(face: Face): { Corner }
	local out: { Corner } = {}
	for n = 2, #face - 1 do
		local t = { face[1], face[n], face[n + 1] }
		local longest, k = 0, 1
		for m = 1, 3 do
			local a, b = t[m], t[m % 3 + 1]
			local size = math.sqrt((b.x - a.x) ^ 2 + (b.z - a.z) ^ 2)
			if size > longest then
				longest, k = size, m
			end
		end
		local a, b, c = t[k], t[k % 3 + 1], t[(k + 1) % 3 + 1]
		if longest == 0 or math.abs(side(a, b, c)) / longest < THIN then
			continue
		end
		local dx, dz = (b.x - a.x) / longest, (b.z - a.z) / longest
		local foot = (c.x - a.x) * dx + (c.z - a.z) * dz
		local x, z = a.x + dx * foot, a.z + dz * foot
		local up = { x = c.x - x, z = c.z - z }
		local height = math.sqrt(up.x ^ 2 + up.z ^ 2)
		up.x, up.z = up.x / height, up.z / height
		-- One side is its -Z and the other its -X: whichever way round is a turn.
		for _, half in { { dx, dz, longest - foot }, { -dx, -dz, foot } } do
			local hx, hz, size = half[1], half[2], half[3]
			if size < THIN then
				continue
			elseif hz * up.x - hx * up.z > 0 then
				table.insert(out, { x = x, z = z, yaw = math.atan2(-hx, -hz), along = size, across = height })
			else
				table.insert(out, { x = x, z = z, yaw = math.atan2(-up.x, -up.z), along = height, across = size })
			end
		end
	end
	return out
end

return PathShape
