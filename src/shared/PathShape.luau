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
--   PathShape.pieces(size, turn)   the square as blocks and wedges along the picture

local Catalog = require(script.Parent.Config.Catalog)
local PathLayers = require(script.Parent.PathLayers)

local PathShape = {}

type Record = PathLayers.Record

export type Frame = { x: number, z: number, yaw: number }
-- A line along a side of a path: a piece of the outline, or with `other` the seam to a path of that
-- kind. (nx, nz) points away from the path.
export type Line = { x1: number, z1: number, x2: number, z2: number, nx: number, nz: number, other: string? }
-- `fill`: more squares of the same surface, over the little steps that turned paths leave.
export type Square = { x: number, z: number, yaw: number, size: number }
-- `whole`: nothing overlaps the path and the picture lies as it does, so its moving parts can show.
export type Shape = { frame: Frame, lines: { Line }, fill: { Square }, whole: boolean }
export type Known = { [string]: { Line } }
-- A block, or a wedge whose right angle is in the corner (cx, cz) of its box, each -1 or 1.
-- Places and sizes are in the directions of the picture, from the middle of the path.
export type Piece = { x: number, z: number, sx: number, sz: number, cx: number?, cz: number? }

local QUARTER = math.pi / 2
local BESIDE = 0.1 -- how far outside a side is looked for what lies next to it
local EDGE = 0.05 -- a path reaches this much further when others look for it, so that no gap counts
local SHORT = 0.06 -- lines shorter than this are left out
local FAR = 23.5
local STEP = 1.3 -- a step in the outline up to this deep is evened out
local SLOPE = 3 -- over at most this many times its depth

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
			table.insert(a.fill, { x = (px + tx - nx * across) / 2, z = (pz + tz - nz * across) / 2, yaw = math.atan2(nx, nz), size = across })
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

	local function above(j: number, i: number): boolean
		if math.abs(lifts[j] - lifts[i]) > 1e-6 then
			return lifts[j] > lifts[i]
		end
		return j > i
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
				for _, away in { -BESIDE, BESIDE } do
					local from, to = crossing(paths[j], x + nx * away, z + nz * away, dx, dz, EDGE)
					for _, t in { from or 0, to or 0 } do
						if t > 0 and t < 2 * half then
							table.insert(cuts, t)
						end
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
					local outside, inside = contains(q, ox, oz, EDGE), contains(q, ix, iz, EDGE)
					if kind(q.id) == kind(p.id) then
						-- It goes on there; or both end in one line, which one of them draws.
						local level = contains(q, mx, mz, 0.01) and not contains(q, mx + nx * 0.02, mz + nz * 0.02, 0)
						if outside or (j > i and level) then
							draw = false
						end
					elseif above(j, i) then
						draw = draw and not outside and not inside
					elseif outside and (not top or above(j, top)) then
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

	-- Only the paths round a change have to be looked at again.
	local marks: { string } = {}
	for _, i in shown do
		local p = paths[i]
		marks[i] = string.format("%s %.3f %.3f %.4f %.4f", p.id, p.x, p.z, p.yaw, lifts[i])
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
		local lines = (known and known[mark]) or outline(i)
		fresh[mark] = lines
		local copy = table.create(#lines)
		for n, l in lines do
			copy[n] = table.clone(l)
		end
		out[i] = { frame = frameOf[first(i)], lines = copy, fill = {}, whole = whole }
	end
	if known then
		table.clear(known)
		for mark, lines in fresh do
			known[mark] = lines
		end
	end
	for _, i in shown do
		for _, j in close[i] do
			if kind(paths[i].id) == kind(paths[j].id) and lifts[i] == lifts[j] then
				evenOut(out[i] :: Shape, out[j] :: Shape)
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
		fill = {},
		whole = true,
	}
end

-- A square that is turned by `turn` from its picture, as four wedges round a block. All of them
-- lie along the picture, which a part can't turn on its own surface.
function PathShape.pieces(size: number, turn: number): { Piece }
	local a = turn % QUARTER
	if a < 0.0005 or a > QUARTER - 0.0005 then
		return { { x = 0, z = 0, sx = size, sz = size } }
	end
	local long, short = size * math.cos(a), size * math.sin(a)
	local reach = (long + short) / 2 -- of the box round the turned square
	local out: { Piece } = {}
	for q = 0, 3 do
		-- One wedge on each side: its long side is a side of the square.
		local sx, sz = if q % 2 == 0 then long else short, if q % 2 == 0 then short else long
		local cx, cz
		if q == 0 then -- on the -z side
			cx, cz = 1, 1
		elseif q == 1 then -- +x
			cx, cz = -1, 1
		elseif q == 2 then -- +z
			cx, cz = -1, -1
		else
			cx, cz = 1, -1
		end
		table.insert(out, { x = 0, z = 0, sx = sx, sz = sz, cx = cx, cz = cz })
	end
	-- The corners of the square, seen along the picture.
	local e = reach
	local corners = { { -e + short, -e }, { e, -e + short }, { e - short, e }, { -e, e - short } }
	for q, piece in out do
		local p, r = corners[q], corners[q % 4 + 1]
		piece.x, piece.z = (p[1] + r[1]) / 2, (p[2] + r[2]) / 2
		-- The right angle is on the side of the middle.
		local mx, mz = (p[1] + r[1]) / 2, (p[2] + r[2]) / 2
		piece.sx, piece.sz = math.abs(p[1] - r[1]), math.abs(p[2] - r[2])
		local one = p[1] * mx + r[2] * mz -- the corner (p.x, r.z) or (r.x, p.z), whichever is nearer
		local two = r[1] * mx + p[2] * mz
		if one < two then
			piece.cx, piece.cz = math.sign(p[1] - mx), math.sign(r[2] - mz)
		else
			piece.cx, piece.cz = math.sign(r[1] - mx), math.sign(p[2] - mz)
		end
	end
	local middle = math.abs(long - short)
	if middle > 0.001 then
		table.insert(out, { x = 0, z = 0, sx = middle, sz = middle })
	end
	return out
end

return PathShape
