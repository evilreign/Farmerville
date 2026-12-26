-- FenceGraph: finds the enclosure (pen) a fence section belongs to.
--
-- Pure logic, no instances. Players place fences with complete freedom, so the
-- sections are turned into a planar arrangement first:
--   1. endpoints closer than MERGE_DIST are merged into one vertex,
--   2. sections are split at every crossing and wherever an endpoint touches
--      another section's interior (T-junctions), and overlapping collinear
--      sections are merged into shared edges,
--   3. faces are traced with half-edges: at every vertex the outgoing
--      half-edges are sorted counter-clockwise by angle, and the face after
--      half-edge u->v continues with the outgoing half-edge at v that comes
--      just clockwise of v->u. Bounded faces come out counter-clockwise
--      (positive shoelace area); each connected component's outside comes out
--      clockwise (negative area, or zero for a tree of fences).
--   4. components lying inside a bounded face of another component are holes
--      of that face (a pen inside a pen, or a loose fence inside a pen).
--
-- Coordinates are 2D: pass plot-local XZ as Vector2.new(x, z).
--
--   FenceGraph.findEnclosure(segments, segmentId)
--     segments: { { id = any, a = Vector2, b = Vector2 } }
--     returns { enclosed = boolean, area = number (square studs),
--               boundaryIds = { id } } -- sections that wall the pen in
--
--   FenceGraph.enclosureAt(graph, x, z)   -- graph = FenceGraph.build(segments)
--     returns the pen a point is in: { key = string, area = number,
--       boundaryIds = { id }, loops = { { Vector2 } } }, or nil when the point
--       is not fenced in. loops[1] is the outer wall, the rest are holes. Two
--       points are in the same pen exactly when their keys are equal.

local FenceGraph = {}

FenceGraph.MERGE_DIST = 0.05
local MERGE_DIST = FenceGraph.MERGE_DIST
local MERGE2 = MERGE_DIST * MERGE_DIST
local AREA_EPS = 1e-6
local CELL = 16 -- spatial hash cell size for segment pair tests

type Seg = { id: any, ax: number, ay: number, bx: number, by: number }

local function isFinite(n: number): boolean
	return n == n and n ~= math.huge and n ~= -math.huge
end

-------------------------------------------------------------------------------
-- Vertex merging (grid hash with cell = 2 * MERGE_DIST)
-------------------------------------------------------------------------------
local function newVertexSet()
	local self = { xs = {}, ys = {}, grid = {}, count = 0 }
	local gs = MERGE_DIST * 2
	function self.add(x: number, y: number): number
		local cx, cy = math.floor(x / gs), math.floor(y / gs)
		for dx = -1, 1 do
			local col = self.grid[cx + dx]
			if col then
				for dy = -1, 1 do
					local cell = col[cy + dy]
					if cell then
						for _, vi in cell do
							local ex, ey = self.xs[vi] - x, self.ys[vi] - y
							if ex * ex + ey * ey <= MERGE2 then
								return vi
							end
						end
					end
				end
			end
		end
		self.count += 1
		local vi = self.count
		self.xs[vi] = x
		self.ys[vi] = y
		local col = self.grid[cx]
		if not col then
			col = {}
			self.grid[cx] = col
		end
		local cell = col[cy]
		if not cell then
			cell = {}
			col[cy] = cell
		end
		table.insert(cell, vi)
		return vi
	end
	return self
end

-------------------------------------------------------------------------------
-- Geometry helpers
-------------------------------------------------------------------------------

-- Closest point parameter of p on segment s (unclamped) and squared distance
-- to the clamped closest point.
local function project(s: Seg, px: number, py: number): (number, number)
	local dx, dy = s.bx - s.ax, s.by - s.ay
	local len2 = dx * dx + dy * dy
	if len2 < 1e-12 then
		local ex, ey = px - s.ax, py - s.ay
		return 0, ex * ex + ey * ey
	end
	local t = ((px - s.ax) * dx + (py - s.ay) * dy) / len2
	local tc = math.clamp(t, 0, 1)
	local cx, cy = s.ax + dx * tc, s.ay + dy * tc
	local ex, ey = px - cx, py - cy
	return t, ex * ex + ey * ey
end

local function shoelace(xs: { number }, ys: { number }, loop: { number }): number
	local sum = 0
	local n = #loop
	for i = 1, n do
		local a = loop[i]
		local b = loop[i % n + 1]
		sum += xs[a] * ys[b] - xs[b] * ys[a]
	end
	return sum / 2
end

-- Even-odd point in polygon test on a vertex loop.
local function pointInLoop(px: number, py: number, xs: { number }, ys: { number }, loop: { number }): boolean
	local inside = false
	local n = #loop
	local j = n
	for i = 1, n do
		local xi, yi = xs[loop[i]], ys[loop[i]]
		local xj, yj = xs[loop[j]], ys[loop[j]]
		if (yi > py) ~= (yj > py) then
			local xCross = (xj - xi) * (py - yi) / (yj - yi) + xi
			if px < xCross then
				inside = not inside
			end
		end
		j = i
	end
	return inside
end

-------------------------------------------------------------------------------
-- Arrangement
-------------------------------------------------------------------------------

-- Builds the planar arrangement. Returns a graph table used by the queries.
function FenceGraph.build(segments: { any })
	local segs: { Seg } = {}
	for _, s in segments do
		local a, b = s.a, s.b
		if a and b then
			local ax, ay, bx, by = a.X, a.Y, b.X, b.Y
			if isFinite(ax) and isFinite(ay) and isFinite(bx) and isFinite(by) then
				table.insert(segs, { id = s.id, ax = ax, ay = ay, bx = bx, by = by })
			end
		end
	end
	local n = #segs

	-- Points on each segment (start with its endpoints).
	local pointsX: { { number } } = {}
	local pointsY: { { number } } = {}
	for i, s in segs do
		pointsX[i] = { s.ax, s.bx }
		pointsY[i] = { s.ay, s.by }
	end
	local function addPoint(i: number, x: number, y: number)
		table.insert(pointsX[i], x)
		table.insert(pointsY[i], y)
	end

	-- Spatial hash of segment bounding boxes, to only test nearby pairs.
	local grid: { [number]: { [number]: { number } } } = {}
	for i, s in segs do
		local x0 = math.floor((math.min(s.ax, s.bx) - MERGE_DIST) / CELL)
		local x1 = math.floor((math.max(s.ax, s.bx) + MERGE_DIST) / CELL)
		local y0 = math.floor((math.min(s.ay, s.by) - MERGE_DIST) / CELL)
		local y1 = math.floor((math.max(s.ay, s.by) + MERGE_DIST) / CELL)
		for cx = x0, x1 do
			local col = grid[cx]
			if not col then
				col = {}
				grid[cx] = col
			end
			for cy = y0, y1 do
				local cell = col[cy]
				if not cell then
					cell = {}
					col[cy] = cell
				end
				table.insert(cell, i)
			end
		end
	end

	local tested: { [number]: boolean } = {}
	local function testPair(i: number, j: number)
		local s, t = segs[i], segs[j]
		-- Endpoint of one lying on the other's interior (T-junctions, overlaps).
		for _, pair in { { s, t, j }, { t, s, i } } do
			local from, onto, ontoIndex = pair[1], pair[2], pair[3]
			for k = 0, 1 do
				local px = if k == 0 then from.ax else from.bx
				local py = if k == 0 then from.ay else from.by
				local _, d2 = project(onto, px, py)
				if d2 <= MERGE2 then
					addPoint(ontoIndex, px, py)
				end
			end
		end
		-- Proper crossing.
		local rx, ry = s.bx - s.ax, s.by - s.ay
		local sx, sy = t.bx - t.ax, t.by - t.ay
		local denom = rx * sy - ry * sx
		local lenR = math.sqrt(rx * rx + ry * ry)
		local lenS = math.sqrt(sx * sx + sy * sy)
		if lenR < 1e-9 or lenS < 1e-9 then
			return
		end
		if math.abs(denom) < 1e-9 * lenR * lenS then
			return -- parallel; overlaps were handled by the endpoint test
		end
		local qx, qy = t.ax - s.ax, t.ay - s.ay
		local u1 = (qx * sy - qy * sx) / denom -- along s
		local u2 = (qx * ry - qy * rx) / denom -- along t
		local e1 = MERGE_DIST / lenR
		local e2 = MERGE_DIST / lenS
		if u1 > -e1 and u1 < 1 + e1 and u2 > -e2 and u2 < 1 + e2 then
			local px, py = s.ax + rx * u1, s.ay + ry * u1
			addPoint(i, px, py)
			addPoint(j, px, py)
		end
	end
	for _, col in grid do
		for _, cell in col do
			local m = #cell
			for a = 1, m - 1 do
				for b = a + 1, m do
					local i, j = cell[a], cell[b]
					if i > j then
						i, j = j, i
					end
					local key = i * (n + 1) + j
					if not tested[key] then
						tested[key] = true
						testPair(i, j)
					end
				end
			end
		end
	end

	-- Vertices and edges.
	local verts = newVertexSet()
	local edgeByKey: { [string]: number } = {}
	local edgeA: { number } = {}
	local edgeB: { number } = {}
	local edgeIds: { { any } } = {}
	local segEdges: { [any]: { number } } = {}

	local function addEdge(segId: any, va: number, vb: number)
		if va == vb then
			return
		end
		local lo, hi = math.min(va, vb), math.max(va, vb)
		local key = lo .. ":" .. hi
		local e = edgeByKey[key]
		if not e then
			table.insert(edgeA, lo)
			table.insert(edgeB, hi)
			table.insert(edgeIds, {})
			e = #edgeA
			edgeByKey[key] = e
		end
		local ids = edgeIds[e]
		if not table.find(ids, segId) then
			table.insert(ids, segId)
		end
		local list = segEdges[segId]
		if not list then
			list = {}
			segEdges[segId] = list
		end
		if not table.find(list, e) then
			table.insert(list, e)
		end
	end

	for i, s in segs do
		local dx, dy = s.bx - s.ax, s.by - s.ay
		local xs, ys = pointsX[i], pointsY[i]
		local order = {}
		for k = 1, #xs do
			order[k] = { t = (xs[k] - s.ax) * dx + (ys[k] - s.ay) * dy, v = verts.add(xs[k], ys[k]) }
		end
		table.sort(order, function(p, q)
			return p.t < q.t
		end)
		local prev = order[1].v
		for k = 2, #order do
			local v = order[k].v
			if v ~= prev then
				addEdge(s.id, prev, v)
				prev = v
			end
		end
		if not segEdges[s.id] then
			segEdges[s.id] = {}
		end
	end

	-- Half-edges: edge e gives half-edge 2e-1 (A->B) and 2e (B->A).
	local vx, vy = verts.xs, verts.ys
	local heFrom: { number } = {}
	local heTo: { number } = {}
	local outgoing: { [number]: { number } } = {}
	for e = 1, #edgeA do
		local a, b = edgeA[e], edgeB[e]
		heFrom[2 * e - 1], heTo[2 * e - 1] = a, b
		heFrom[2 * e], heTo[2 * e] = b, a
		outgoing[a] = outgoing[a] or {}
		outgoing[b] = outgoing[b] or {}
		table.insert(outgoing[a], 2 * e - 1)
		table.insert(outgoing[b], 2 * e)
	end
	local heAngle: { number } = {}
	for h = 1, #heFrom do
		heAngle[h] = math.atan2(vy[heTo[h]] - vy[heFrom[h]], vx[heTo[h]] - vx[heFrom[h]])
	end
	local posAt: { number } = {} -- index of a half-edge in its origin's sorted list
	for _, list in outgoing do
		table.sort(list, function(p, q)
			return heAngle[p] < heAngle[q]
		end)
		for k, h in list do
			posAt[h] = k
		end
	end
	local function twin(h: number): number
		return if h % 2 == 1 then h + 1 else h - 1
	end
	local function nextHe(h: number): number
		local t = twin(h)
		local list = outgoing[heTo[h]]
		local k = posAt[t] - 1
		if k < 1 then
			k = #list
		end
		return list[k]
	end

	-- Trace face cycles.
	local heFace: { number } = {}
	local faces = {} -- { loop = {vertex}, hes = {halfedge}, area }
	for h = 1, #heFrom do
		if not heFace[h] then
			local f = #faces + 1
			local loop, hes = {}, {}
			local cur = h
			local guard = 0
			repeat
				heFace[cur] = f
				table.insert(loop, heFrom[cur])
				table.insert(hes, cur)
				cur = nextHe(cur)
				guard += 1
			until cur == h or guard > 4 * #heFrom + 4
			faces[f] = { loop = loop, hes = hes, area = shoelace(vx, vy, loop), holes = {} }
		end
	end

	-- Connected components (union-find on vertices).
	local parent: { number } = {}
	local function find(v: number): number
		while parent[v] and parent[v] ~= v do
			local p = parent[v]
			parent[v] = parent[p] or p
			v = p
		end
		return v
	end
	for v = 1, verts.count do
		parent[v] = v
	end
	for e = 1, #edgeA do
		local ra, rb = find(edgeA[e]), find(edgeB[e])
		if ra ~= rb then
			parent[ra] = rb
		end
	end
	for f, face in faces do
		face.comp = find(face.loop[1])
		face.id = f
	end

	-- Each component's outer cycle = its face with the smallest signed area.
	local outerOf: { [number]: number } = {}
	for f, face in faces do
		local o = outerOf[face.comp]
		if not o or face.area < faces[o].area then
			outerOf[face.comp] = f
		end
	end
	for _, face in faces do
		face.bounded = face.area > AREA_EPS and outerOf[face.comp] ~= face.id
	end

	-- Hole assignment: a component's outer cycle lies inside the smallest
	-- bounded face (of another component) that contains one of its vertices.
	local parentFace: { [number]: number } = {}
	for comp, of in outerOf do
		local probe = faces[of].loop[1]
		local px, py = vx[probe], vy[probe]
		local best, bestArea = nil, math.huge
		for f, face in faces do
			if face.bounded and face.comp ~= comp and face.area < bestArea then
				if pointInLoop(px, py, vx, vy, face.loop) then
					best, bestArea = f, face.area
				end
			end
		end
		if best then
			parentFace[comp] = best
			table.insert(faces[best].holes, of)
		end
	end

	return {
		xs = vx,
		ys = vy,
		faces = faces,
		heFace = heFace,
		edgeIds = edgeIds,
		edgeA = edgeA, -- the vertices half-edge 2e - 1 runs from and to
		edgeB = edgeB,
		segEdges = segEdges,
		outerOf = outerOf,
		parentFace = parentFace,
		vertexCount = verts.count,
		edgeCount = #edgeA,
	}
end

-- Area and walls of a bounded face including its holes.
local function describeFace(graph, f: number)
	local faces = graph.faces
	local face = faces[f]
	local area = face.area
	local cycles = { f }
	for _, holeFace in face.holes do
		area += faces[holeFace].area -- outer cycles are negative (or zero)
		table.insert(cycles, holeFace)
	end
	local inFace: { [number]: boolean } = {}
	for _, c in cycles do
		inFace[c] = true
	end
	local ids, seen = {}, {}
	for _, c in cycles do
		for _, h in faces[c].hes do
			local t = if h % 2 == 1 then h + 1 else h - 1
			-- Skip spurs and loose fences: both sides of them are this face.
			if not inFace[graph.heFace[t]] then
				local e = math.ceil(h / 2)
				for _, id in graph.edgeIds[e] do
					if not seen[id] then
						seen[id] = true
						table.insert(ids, id)
					end
				end
			end
		end
	end
	return math.max(area, 0), ids
end

-- Names a pen by its walls and size: the same pen always gets the same key.
local function penKey(ids: { any }, area: number): string
	local names = {}
	for _, id in ids do
		table.insert(names, tostring(id))
	end
	table.sort(names)
	return string.format("%s:%d", table.concat(names, ","), math.floor(area * 10 + 0.5))
end

-- The pen (a face) a half-edge looks into, or 0 for open ground.
function FenceGraph.regionOf(graph, halfEdge: number): number
	local f = graph.heFace[halfEdge]
	local face = graph.faces[f]
	if face.bounded then
		return f
	end
	return if graph.outerOf[face.comp] == f then graph.parentFace[face.comp] or 0 else 0
end

-- Square studs of a bounded face, without the pens inside it.
function FenceGraph.areaOf(graph, f: number): number
	return (describeFace(graph, f))
end

-- With `skip`, a face that doesn't count as a pen. Also returns the pen's face.
function FenceGraph.findEnclosureInGraph(graph, segmentId: any, skip: number?): (any, number?)
	local edges = graph.segEdges[segmentId]
	local bestFace, bestArea = nil, math.huge
	if edges then
		for _, e in edges do
			for _, h in { 2 * e - 1, 2 * e } do
				local f = graph.heFace[h]
				local face = graph.faces[f]
				local candidate = nil
				if face.bounded then
					candidate = f
				elseif graph.outerOf[face.comp] == f then
					candidate = graph.parentFace[face.comp]
				end
				if candidate and candidate ~= bestFace and candidate ~= skip then
					local area = describeFace(graph, candidate)
					if area > AREA_EPS and area < bestArea then
						bestFace, bestArea = candidate, area
					end
				end
			end
		end
	end
	if not bestFace then
		return { enclosed = false, area = 0, boundaryIds = {} }, nil
	end
	local area, ids = describeFace(graph, bestFace)
	return { enclosed = true, key = penKey(ids, area), area = area, boundaryIds = ids }, bestFace
end

-- The pen containing a point: the smallest bounded face around it (a smaller
-- pen inside a bigger one wins, and the bigger one's area excludes it).
function FenceGraph.faceAt(graph, x: number, z: number): number?
	local best, bestArea = nil, math.huge
	for f, face in graph.faces do
		if face.bounded and face.area < bestArea and pointInLoop(x, z, graph.xs, graph.ys, face.loop) then
			best, bestArea = f, face.area
		end
	end
	return best
end

function FenceGraph.enclosureAt(graph, x: number, z: number)
	local best = FenceGraph.faceAt(graph, x, z)
	if not best then
		return nil
	end
	local area, ids = describeFace(graph, best)
	local loops = {}
	local function addLoop(loop: { number })
		local points = {}
		for _, v in loop do
			table.insert(points, Vector2.new(graph.xs[v], graph.ys[v]))
		end
		table.insert(loops, points)
	end
	addLoop(graph.faces[best].loop)
	for _, hole in graph.faces[best].holes do
		addLoop(graph.faces[hole].loop)
	end
	return {
		key = penKey(ids, area),
		area = area,
		boundaryIds = ids,
		loops = loops,
	}
end

function FenceGraph.findEnclosure(segments: { any }, segmentId: any)
	return FenceGraph.findEnclosureInGraph(FenceGraph.build(segments), segmentId)
end

return FenceGraph
