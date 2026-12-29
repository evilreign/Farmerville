--!strict
-- Curved paths: takes the corners off the outline that PathShape works out. Pure logic.
--
--   PathCurves.round(paths, shapes, groupOf, kindOf, sizeOf)   changes the shapes round every path with
--                                `curved`. A corner that sticks out is round if its own path is, and the
--                                inside of a bend if the path in the bend is. All others stay as they are
--   PathCurves.pieces(face)      a face as few right-angled pieces (see Piece)
--
-- The outline of a shape is a ring of straight sides. A corner that sticks out is cut off along an arc and
-- one that goes in is filled up to an arc, so a bend is a curve and the end of a path is round. Two corners share
-- the side between them, so steps turn into waves. The ground a path covers stays about the same.
--
-- What lies outside an arc is always a few triangles that overlap, each with one of its corners in the corner
-- of the outline: paths of a kind show one picture, so it can't be seen where they lie over each other.

local PathFaces = require(script.Parent.PathFaces)
local PathLayers = require(script.Parent.PathLayers)

local PathCurves = {}

type Record = { id: string, x: number, y: number, z: number, yaw: number, curved: boolean? }
type Point = PathFaces.Point
type Face = PathFaces.Face
type Line = { x1: number, z1: number, x2: number, z2: number, nx: number, nz: number, other: string? }
type Shape = { lines: { Line }, faces: { Face }?, more: { Face }, curved: string?, [string]: any }

-- Studs from a corner to where its arc starts.
local OUT = 4.5 -- of one that sticks out
local BEND_LEAST, BEND_MOST = 4.5, 10 -- of the outside of a bend: as much as the path is wide there
local IN = 4 -- of one that goes in
local END = 3 -- of the two at the end of a path: a little of it stays straight, to lie against a gate
local END_WIDTH = 8.5
local FLAT = math.rad(8) -- a turn smaller than this stays
local STRAIGHT = math.rad(1.5) -- and this is no turn at all
local OFF = 0.1 -- how far the straight bits of an arc may be off
local LINK = 0.15
local AT = 0.2 -- a corner of a path this near is there
local NEAR = 24
local THIN = PathFaces.THIN

type Bit = { owner: number, line: Line }
type Side = { x: number, z: number, dx: number, dz: number, length: number, other: string?, bits: { Bit }, from: Side?, to: Side?, cutFrom: number, cutTo: number }

local function lengthOf(l: Line): number
	return math.sqrt((l.x2 - l.x1) ^ 2 + (l.z2 - l.z1) ^ 2)
end

-- Positive where the outline turns towards the ground beside the path: such a corner goes in.
local function turnOf(a: Side, b: Side, normal: Line): number
	local cross, dot = a.dx * b.dz - a.dz * b.dx, a.dx * b.dx + a.dz * b.dz
	local out = a.dx * normal.nz - a.dz * normal.nx
	return math.atan2(cross * (if out > 0 then 1 else -1), dot)
end

-- The sides of all outlines, in rings, each as long as it goes straight on.
local function sidesOf(paths: { Record }, shapes: { [number]: Shape? }, groupOf: (number) -> number, beside: (string?) -> string?): { Side }
	type Link = { bit: Bit, dx: number, dz: number, after: Link?, before: Link? }
	local links: { Link } = {}
	local starts: { [number]: { Link } } = {}
	local function spot(x: number, z: number, i: number, j: number): number
		return (math.floor(x + 0.5) + i) * 65536 + math.floor(z + 0.5) + j
	end
	for i in paths do
		local shape = shapes[i]
		for _, line in if shape then shape.lines else {} do
			local length = lengthOf(line)
			local link: Link = { bit = { owner = i, line = line }, dx = (line.x2 - line.x1) / length, dz = (line.z2 - line.z1) / length }
			table.insert(links, link)
			local key = spot(line.x1, line.z1, 0, 0)
			starts[key] = starts[key] or {}
			table.insert(starts[key], link)
		end
	end
	local function level(a: number, b: number): boolean
		return math.round(paths[a].y * 10) == math.round(paths[b].y * 10)
	end
	for _, link in links do
		local l = link.bit.line
		-- Where two paths only touch with their corners two outlines meet. They go in there, to join them.
		local best: Link?, most = nil, -math.huge
		for i = -1, 1 do
			for j = -1, 1 do
				for _, other in starts[spot(l.x2, l.z2, i, j)] or {} do
					local o = other.bit.line
					local off = math.abs(o.x1 - l.x2) + math.abs(o.z1 - l.z2)
					if off < LINK and other ~= link and not other.before and level(link.bit.owner, other.bit.owner) then
						local cross, dot = link.dx * other.dz - link.dz * other.dx, link.dx * other.dx + link.dz * other.dz
						local turn = math.atan2(cross * (if link.dx * l.nz - link.dz * l.nx > 0 then 1 else -1), dot)
						-- Grass goes on with grass, also where a path ends at another. Going right back isn't an outline.
						local score = (if beside(l.other) == beside(o.other) then 10 else 0) + (if groupOf(link.bit.owner) == groupOf(other.bit.owner) then 5 else 0) + (if math.abs(turn) > 3.1 then -20 else turn) - off
						if score > most then
							best, most = other, score
						end
					end
				end
			end
		end
		if best then
			link.after, best.before = best, link
		end
	end
	local function straight(a: Link, b: Link): boolean
		return beside(a.bit.line.other) == beside(b.bit.line.other)
			and groupOf(a.bit.owner) == groupOf(b.bit.owner)
			and a.dx * b.dx + a.dz * b.dz > 0
			and math.abs(a.dx * b.dz - a.dz * b.dx) < math.sin(STRAIGHT)
	end
	local sides: { Side } = {}
	local sideOf: { [Link]: Side } = {}
	for _, link in links do
		if sideOf[link] or (link.before and straight(link.before, link)) then
			continue
		end
		local bits, at = {}, link
		while true do
			table.insert(bits, at.bit)
			local after = at.after
			if not after or after == link or sideOf[after] or not straight(at, after) then
				break
			end
			at = after
		end
		local first, last = link.bit.line, at.bit.line
		local dx, dz = last.x2 - first.x1, last.z2 - first.z1
		local length = math.sqrt(dx * dx + dz * dz)
		local side: Side = { x = first.x1, z = first.z1, dx = dx / length, dz = dz / length, length = length, other = first.other, bits = bits, from = nil, to = nil, cutFrom = 0, cutTo = 0 }
		table.insert(sides, side)
		sideOf[link], sideOf[at] = side, side
	end
	for link, side in sideOf do
		local after = link.after
		if after and side.bits[#side.bits] == link.bit then
			local to = sideOf[after]
			if to and to.bits[1] == after.bit then
				side.to, to.from = to, side
			end
		end
	end
	return sides
end

type Turn = { a: Side, b: Side, x: number, z: number, turn: number, want: number, size: number, owner: number }

-- The points of the arc in a corner, from one side to the other.
local function arc(c: Turn): { Point }
	local a, b, t = c.a, c.b, c.size
	local half = math.abs(c.turn) / 2
	local radius = t / math.tan(half)
	local px, pz = c.x - a.dx * t, c.z - a.dz * t
	-- To the middle of the circle: square to side a, on the side to which it turns.
	local mx, mz = -a.dz, a.dx
	if mx * b.dx + mz * b.dz < 0 then
		mx, mz = -mx, -mz
	end
	local ox, oz = px + mx * radius, pz + mz * radius
	local step = 2 * math.acos(math.max(1 - OFF / radius, 0))
	local count = math.clamp(math.ceil(math.abs(c.turn) / step), 1, 6)
	local out = { { x = px, z = pz } }
	for n = 1, count - 1 do
		local angle = math.abs(c.turn) * n / count
		local s, k = math.sin(angle) * radius, math.cos(angle) * radius
		out[n + 1] = { x = ox - mx * k + a.dx * s, z = oz - mz * k + a.dz * s }
	end
	out[count + 1] = { x = c.x + b.dx * t, z = c.z + b.dz * t }
	return out
end

-- Triangles over what is between the corner and the arc.
local function outside(c: Turn, points: { Point }): { Face }
	local out: { Face } = {}
	local corner = { x = c.x, z = c.z }
	local function hit(side: Side, p: Point, q: Point): Point
		local ex, ez = q.x - p.x, q.z - p.z
		local t = ((p.x - c.x) * ez - (p.z - c.z) * ex) / (side.dx * ez - side.dz * ex)
		return { x = c.x + side.dx * t, z = c.z + side.dz * t }
	end
	for n = 1, #points - 1 do
		local p, q = points[n], points[n + 1]
		table.insert(out, { corner, if n == 1 then p else hit(c.a, p, q), if n == #points - 1 then q else hit(c.b, p, q) })
	end
	return out
end

local function insideOf(face: Face, hole: Face): { Face }
	local at = face
	local turn = if PathFaces.area(hole) > 0 then 1 else -1
	for n, a in hole do
		at = PathFaces.clip(at, a, hole[n % #hole + 1], turn)
		if #at < 3 then
			return {}
		end
	end
	return if PathFaces.width(at) > THIN / 2 then { at } else {}
end

function PathCurves.round(paths: { Record }, shapes: { [number]: Shape? }, groupOf: (number) -> number, kindOf: (string) -> string, sizeOf: (string) -> number)
	local function beside(other: string?): string?
		return if other then kindOf(other) else nil
	end
	local sides = sidesOf(paths, shapes, groupOf, beside)
	-- Is it round in the corner at (x, z), between two paths?
	local function isRound(x: number, z: number, turn: number, last: number, first: number): boolean
		if turn < 0 then
			return paths[last].curved == true and paths[first].curved == true
		end
		-- The path in the bend has none of the two sides; without one, a path that ends there decides.
		local bend, bendRound, ends, endRound = false, false, false, false
		for i, p in paths do
			local reach = sizeOf(p.id) / 2 + AT
			if not shapes[i] or math.abs(p.x - x) > 2 * reach or math.abs(p.z - z) > 2 * reach or math.round(p.y * 10) ~= math.round(paths[last].y * 10) then
				continue
			end
			local dx, dz, c, s = x - p.x, z - p.z, math.cos(p.yaw), math.sin(p.yaw)
			local lx, lz = math.abs(dx * c - dz * s), math.abs(dx * s + dz * c)
			if lx > reach or lz > reach then
				continue
			elseif i == last or i == first then
				if lx > reach - 2 * AT and lz > reach - 2 * AT then
					ends, endRound = true, endRound or p.curved == true
				end
			elseif groupOf(i) == groupOf(last) and groupOf(i) == groupOf(first) then
				bend, bendRound = true, bendRound or p.curved == true
			end
		end
		if bend then
			return bendRound
		elseif ends then
			return endRound
		end
		return paths[last].curved == true or paths[first].curved == true
	end
	-- How far a side goes from one of its ends along curved paths only.
	local function reachOf(side: Side, fromEnd: boolean): number
		local sum, bits = 0, side.bits
		for n = 1, #bits do
			local bit = bits[if fromEnd then #bits - n + 1 else n]
			if not paths[bit.owner].curved then
				break
			end
			sum += lengthOf(bit.line)
		end
		return sum
	end
	local turns: { Turn } = {}
	for _, a in sides do
		local b = a.to
		if not b then
			continue
		end
		local last, first = a.bits[#a.bits], b.bits[1]
		local one = groupOf(last.owner) == groupOf(first.owner)
		local turn = turnOf(a, b, last.line)
		-- Against another kind an outline stays as it is, unless it goes on along it round the corner.
		if beside(a.other) ~= beside(b.other) or math.abs(turn) < FLAT or math.abs(turn) > 3 or (not one and (turn < 0 or a.other)) then
			continue
		end
		-- Where the two sides would meet.
		local cross = a.dx * b.dz - a.dz * b.dx
		local t = ((b.x - a.x) * b.dz - (b.z - a.z) * b.dx) / cross
		table.insert(turns, { a = a, b = b, x = a.x + a.dx * t, z = a.z + a.dz * t, turn = turn, want = if turn > 0 then IN else OUT, size = 0, owner = if first.owner > last.owner then first.owner else last.owner })
	end
	local byStart: { [Side]: Turn }, byEnd: { [Side]: Turn } = {}, {}
	for _, c in turns do
		byStart[c.b], byEnd[c.a] = c, c
	end
	for _, c in turns do
		if c.turn < 0 then
			-- The inside of the bend is where the corner points away from.
			local mx, mz = c.b.dx - c.a.dx, c.b.dz - c.a.dz
			local size = math.sqrt(mx * mx + mz * mz)
			local far = math.huge
			for _, d in turns do
				local x, z = d.x - c.x, d.z - c.z
				local r = math.sqrt(x * x + z * z)
				if d.turn > 0 and r < far and r > 1 and (x * mx + z * mz) > 0.9 * r * size and groupOf(d.owner) == groupOf(c.owner) then
					far = r
				end
			end
			if far < BEND_MOST * 1.5 then
				c.want = math.clamp(far / math.sqrt(2), BEND_LEAST, BEND_MOST)
			end
			for _, other in { byEnd[c.b] or false, byStart[c.a] or false } :: { any } do
				local side = if other and other.a == c.b then c.b else c.a
				if other and other.turn < -1.2 and c.turn < -1.2 and side.length < END_WIDTH then
					c.want = math.min(c.want, END)
				end
			end
		end
	end
	for _, c in turns do
		if not isRound(c.x, c.z, c.turn, c.a.bits[#c.a.bits].owner, c.b.bits[1].owner) then
			c.want = 0
		end
	end
	for _, side in sides do
		local from, to = byStart[side], byEnd[side]
		local all = (if from then from.want else 0) + (if to then to.want else 0)
		local share = math.min(1, side.length / math.max(all, 1e-6))
		-- A straight path keeps its sides, so that it fits a round one next to it.
		side.cutFrom, side.cutTo = if from then from.want * share else 0, if to then to.want * share else 0
	end
	for _, c in turns do
		c.size = math.min(c.a.cutTo, c.b.cutFrom)
		if c.turn < 0 and c.size > 0 then
			c.size = math.min(c.size, reachOf(c.a, true), reachOf(c.b, false))
		end
	end

	local function square(i: number): Face
		local p = paths[i]
		local size = sizeOf(p.id)
		return PathFaces.square(p.x, p.z, p.yaw, size, size)
	end
	local fresh: { { owner: number, line: Line } } = {}
	local function mark(i: number, c: Turn)
		local shape = shapes[i] :: Shape
		shape.curved = (shape.curved or "") .. string.format("%.2f %.2f %.2f;", c.x, c.z, c.size)
	end
	for _, c in turns do
		c.a.cutTo, c.b.cutFrom = 0, 0
		if c.size < 0.3 then
			continue
		end
		c.a.cutTo, c.b.cutFrom = c.size, c.size
		local points = arc(c)
		local rest = outside(c, points)
		local owner = shapes[c.owner] :: Shape
		for n = 1, #points - 1 do
			local p, q = points[n], points[n + 1]
			local dx, dz = q.x - p.x, q.z - p.z
			local length = math.sqrt(dx * dx + dz * dz)
			-- Away from the path: to the same side as at the line before.
			local l = c.a.bits[#c.a.bits].line
			local way = if c.a.dx * l.nz - c.a.dz * l.nx > 0 then 1 else -1
			table.insert(fresh, { owner = c.owner, line = { x1 = p.x, z1 = p.z, x2 = q.x, z2 = q.z, nx = -dz / length * way, nz = dx / length * way, other = c.a.other } })
		end
		mark(c.owner, c)
		local floor, group = paths[c.owner].y, groupOf(c.owner)
		local whole: Face = { { x = c.x, z = c.z }, points[1], points[#points] }
		-- The other paths there, and those of the same shape.
		local others: { number }, same: { number } = {}, {}
		for i, p in paths do
			if shapes[i] and math.abs(p.x - c.x) < NEAR and math.abs(p.z - c.z) < NEAR and math.round(p.y * 10) == math.round(floor * 10) and #insideOf(square(i), whole) > 0 then
				table.insert(if groupOf(i) == group then same else others, i)
			end
		end
		if c.turn > 0 then
			-- Over the paths below, and under the ones above.
			for _, i in others do
				if i > c.owner then
					rest = PathFaces.without(rest, square(i))
				end
			end
			for _, face in rest do
				table.insert(owner.more, face)
			end
			for _, i in others do
				if i < c.owner then
					local below = shapes[i] :: Shape
					below.faces = below.faces or { square(i) }
					for _, face in rest do
						below.faces = PathFaces.without(below.faces :: { Face }, face)
						below.more = PathFaces.without(below.more, face)
					end
					mark(i, c)
				end
			end
			-- In between two kinds the seam goes on beside what was filled.
			local last, first = c.a.bits[#c.a.bits], c.b.bits[1]
			local mine = if c.owner == first.owner then first else last
			local theirs = if mine == first then last else first
			if groupOf(mine.owner) ~= groupOf(theirs.owner) then
				local side, way = if theirs == last then c.a else c.b, if theirs == last then -1 else 1
				table.insert(fresh, {
					owner = c.owner,
					line = { x1 = c.x, z1 = c.z, x2 = c.x + side.dx * c.size * way, z2 = c.z + side.dz * c.size * way, nx = -theirs.line.nx, nz = -theirs.line.nz, other = paths[theirs.owner].id },
				})
			end
			continue
		end
		-- Cut off from every path of the shape there.
		local corner = whole[1]
		for _, i in same do
			local shape = shapes[i] :: Shape
			local function cut(faces: { Face }): { Face }
				local out: { Face } = {}
				for _, face in faces do
					-- All of it on the inside of both sides: then each bit of the arc cuts it straight across.
					local simple = true
					for _, at in face do
						local pa = PathFaces.side(corner, points[1], at) * PathFaces.side(corner, points[1], points[#points])
						local pb = PathFaces.side(corner, points[#points], at) * PathFaces.side(corner, points[#points], points[1])
						simple = simple and pa > -0.02 and pb > -0.02
					end
					if simple then
						local left = face
						for n = 1, #points - 1 do
							local a, b = points[n], points[n + 1]
							if #left >= 3 then
								left = PathFaces.clip(left, a, b, if PathFaces.side(a, b, corner) > 0 then -1 else 1)
							end
						end
						if #left >= 3 and PathFaces.width(left) > THIN / 2 then
							table.insert(out, left)
						end
					else
						local left = { face }
						for _, hole in rest do
							left = PathFaces.without(left, hole)
						end
						for _, piece in left do
							table.insert(out, piece)
						end
					end
				end
				return out
			end
			shape.faces = cut(shape.faces or { square(i) })
			shape.more = cut(shape.more)
			mark(i, c)
		end
		-- On another kind, that one comes out again there: the highest that is left.
		local left = rest
		for n = #others, 1, -1 do
			local i = others[n]
			if i < c.owner then
				if c.a.other then
					local shape = shapes[i] :: Shape
					for _, face in left do
						for _, part in insideOf(face, square(i)) do
							table.insert(shape.more, part)
						end
					end
				end
				mark(i, c)
			end
			left = PathFaces.without(left, square(i))
		end
		-- One that lies all under this path isn't drawn: the nearest beside it does it then.
		local nearest, far = nil, NEAR
		for i, p in if c.a.other and PathFaces.areaOf(left) > 0.01 then paths else {} do
			local d = math.sqrt((p.x - c.x) ^ 2 + (p.z - c.z) ^ 2) - sizeOf(p.id) / 2
			if shapes[i] and i < c.owner and d < far and kindOf(p.id) == beside(c.a.other) and math.round(p.y * 10) == math.round(floor * 10) then
				nearest, far = i, d
			end
		end
		if nearest then
			local shape = shapes[nearest] :: Shape
			for _, face in left do
				table.insert(shape.more, face)
			end
			mark(nearest, c)
		end
	end

	-- The lines that are left of the sides, and the arcs.
	for _, side in sides do
		if side.cutFrom == 0 and side.cutTo == 0 then
			continue
		end
		for _, bit in side.bits do
			local l = bit.line
			local from = (l.x1 - side.x) * side.dx + (l.z1 - side.z) * side.dz
			local to = (l.x2 - side.x) * side.dx + (l.z2 - side.z) * side.dz
			local a, b = math.max(from, side.cutFrom), math.min(to, side.length - side.cutTo)
			local lines = (shapes[bit.owner] :: Shape).lines
			if b - a < 0.02 then
				table.remove(lines, table.find(lines, l) :: number)
				continue
			end
			l.x1, l.z1, l.x2, l.z2 = l.x1 + side.dx * (a - from), l.z1 + side.dz * (a - from), l.x2 + side.dx * (b - to), l.z2 + side.dz * (b - to)
		end
	end
	for _, new in fresh do
		table.insert((shapes[new.owner] :: Shape).lines, new.line)
	end
end

-- A right-angled piece of a face. `x`, `z`: its middle, or for a wedge the middle of the block it is half of.
-- `u`, `v`: its size along the direction of `yaw` (its X) and across (its Z). A wedge's right angle is at +X and -Z.
export type Piece = { x: number, z: number, yaw: number, u: number, v: number, wedge: boolean }

local GROW = 0.005 -- pieces go this far over each other

local function wedge(corner: Point, p: Point, q: Point): Piece?
	local ux, uz, vx, vz = p.x - corner.x, p.z - corner.z, q.x - corner.x, q.z - corner.z
	local u, v = math.sqrt(ux * ux + uz * uz), math.sqrt(vx * vx + vz * vz)
	if u < THIN or v < THIN then
		return nil
	end
	ux, uz, vx, vz = ux / u, uz / u, vx / v, vz / v
	if ux * vz - uz * vx > 0 then
		ux, uz, vx, vz, u, v = vx, vz, ux, uz, v, u
	end
	-- Bigger at the right angle, so that its long side stays where it is.
	local more = math.min(GROW / u + GROW / v, 0.05)
	local x, z = corner.x - (ux + vx) * GROW, corner.z - (uz + vz) * GROW
	u, v = u * (1 + more), v * (1 + more)
	-- Its own +X points against u, its +Z along v.
	return { x = x + (ux * u + vx * v) / 2, z = z + (uz * u + vz * v) / 2, yaw = math.atan2(uz, -ux), u = u, v = v, wedge = true }
end

local function triangle(a: Point, b: Point, c: Point, out: { Piece })
	local points = { a, b, c }
	local longest, k = 0, 1
	for n = 1, 3 do
		local p, q = points[n], points[n % 3 + 1]
		local size = math.sqrt((q.x - p.x) ^ 2 + (q.z - p.z) ^ 2)
		if size > longest then
			longest, k = size, n
		end
	end
	local p, q, top = points[k], points[k % 3 + 1], points[(k + 1) % 3 + 1]
	if longest == 0 or math.abs(PathFaces.side(p, q, top)) / longest < THIN then
		return
	end
	local dx, dz = (q.x - p.x) / longest, (q.z - p.z) / longest
	local dot = (p.x - top.x) * (q.x - top.x) + (p.z - top.z) * (q.z - top.z)
	if math.abs(dot) < 0.002 * longest then
		table.insert(out, wedge(top, p, q))
		return
	end
	local along = (top.x - p.x) * dx + (top.z - p.z) * dz
	local foot = { x = p.x + dx * along, z = p.z + dz * along }
	for _, piece in { wedge(foot, p, top) or false, wedge(foot, top, q) or false } :: { any } do
		if piece then
			table.insert(out, piece)
		end
	end
end

-- In strips along one direction, each a block with a wedge at its ends.
local function strips(face: Face, yaw: number): { Piece }
	local c, s = math.cos(yaw), math.sin(yaw)
	local function world(x: number, z: number): Point
		return { x = x * c + z * s, z = -x * s + z * c }
	end
	local flat: Face, levels = {}, {}
	for n, p in face do
		flat[n] = { x = p.x * c - p.z * s, z = p.x * s + p.z * c }
		levels[n] = flat[n].z
	end
	table.sort(levels)
	-- Where the face starts and ends at a height, a bit to one side of it.
	local function range(z: number): (number, number)
		local from, to = math.huge, -math.huge
		for n, p in flat do
			local q = flat[n % #flat + 1]
			if math.min(p.z, q.z) <= z and math.max(p.z, q.z) >= z and math.abs(p.z - q.z) > 1e-6 then
				local x = p.x + (q.x - p.x) * (z - p.z) / (q.z - p.z)
				from, to = math.min(from, x), math.max(to, x)
			end
		end
		return from, to
	end
	local out: { Piece } = {}
	local last = levels[1]
	for n = 2, #levels do
		local z = levels[n]
		if z - last < THIN then
			continue
		end
		-- Straight between the two heights, so what is a little inside them says it all.
		local e = (z - last) * 0.01
		local a1, b1 = range(last + e)
		local a2, b2 = range(z - e)
		a1, a2 = a1 - (a2 - a1) / 98, a2 + (a2 - a1) / 98
		b1, b2 = b1 - (b2 - b1) / 98, b2 + (b2 - b1) / 98
		local left, right = math.max(a1, a2), math.min(b1, b2)
		if right - left > -1e-3 then
			if right - left > THIN then
				local at = world((left + right) / 2, (last + z) / 2)
				table.insert(out, { x = at.x, z = at.z, yaw = yaw, u = right - left + 2 * GROW, v = z - last + 2 * GROW, wedge = false })
			end
			for _, ends in { { a1, a2, left }, { b1, b2, right } } do
				if math.abs(ends[1] - ends[2]) > THIN then
					local square, far = if ends[1] == ends[3] then last else z, if ends[1] == ends[3] then z else last
					-- The right angle is where the block's side meets the longer edge.
					local tip = if ends[1] == ends[3] then ends[2] else ends[1]
					local piece = wedge(world(ends[3], far), world(tip, far), world(ends[3], square))
					if piece then
						table.insert(out, piece)
					end
				end
			end
		else
			triangle(world(a1, last), world(b1, last), world(b2, z), out)
			triangle(world(a1, last), world(b2, z), world(a2, z), out)
		end
		last = z
	end
	return out
end

function PathCurves.pieces(face: Face): { Piece }
	local best: { Piece } = {}
	if #face == 3 then
		triangle(face[1], face[2], face[3], best)
		return best
	end
	for n = 2, #face - 1 do
		triangle(face[1], face[n], face[n + 1], best)
	end
	local tried: { number } = {}
	for n, p in face do
		local q = face[n % #face + 1]
		if (q.x - p.x) ^ 2 + (q.z - p.z) ^ 2 < 0.01 then
			continue
		end
		local yaw = math.atan2(-(q.z - p.z), q.x - p.x) % math.pi
		local new = true
		for _, before in tried do
			new = new and math.abs(math.sin(yaw - before)) > 0.01
		end
		if new then
			table.insert(tried, yaw)
			local list = strips(face, yaw)
			if #list < #best then
				best = list
			end
		end
	end
	return best
end

return PathCurves
