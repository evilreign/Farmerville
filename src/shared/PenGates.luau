--!strict
-- PenGates: which fence sections have to be gates, so that every pen has a way in.
--
-- Pure logic on FenceGraph's result, no instances. A pen counts as reachable when a
-- player can walk into it from open ground through gates; a pen inside another pen
-- may be reached through the outer one. Gates that are already there stay.
--
--   PenGates.missing(segments, graph, isGate, options) -> { { id, side } }
--     segments, graph   the plot's fences { id, a, b } and FenceGraph.build of them
--     isGate            { [id]: anything truthy } the sections that are gates now
--     options.entrance  plot-local point players arrive from (the gate faces it)
--     options.blocked   (point) -> boolean: does something stand there?
--   side is 1 or -1: which way the gate opens, along the section's own +Z or -Z
--   (+Z is left of the walk from a to b). It opens away from the pen.

local PenGates = {}

-- Smaller gaps than this (square studs) are where fences overlap, not pens.
PenGates.MIN_AREA = 9
local WIDE = 6 -- sections this long make a comfortable gate
local CLEARANCE = 2.5 -- room wanted in front of and behind a gate
local OUTSIDE = 0

type Segment = { id: any, a: Vector2, b: Vector2 }
export type Options = { entrance: Vector2, blocked: ((Vector2) -> boolean)? }
type Wall = { ids: { any }, left: number, right: number, from: number, to: number }

-- The pen (a face) a half-edge looks into, or OUTSIDE.
local function regionOf(graph: any, halfEdge: number): number
	local f = graph.heFace[halfEdge]
	local face = graph.faces[f]
	if face.bounded then
		return f
	end
	return if graph.outerOf[face.comp] == f then graph.parentFace[face.comp] or OUTSIDE else OUTSIDE
end

-- Every piece of fence with a different region on each side. `left` is the
-- region left of the walk from vertex `from` to vertex `to`.
local function wallsOf(graph: any): { Wall }
	local walls = {}
	for e, ids in graph.edgeIds do
		local left, right = regionOf(graph, 2 * e - 1), regionOf(graph, 2 * e)
		if left ~= right then
			table.insert(walls, { ids = ids, left = left, right = right, from = graph.edgeA[e], to = graph.edgeB[e] })
		end
	end
	return walls
end

local function areaOf(graph: any, f: number): number
	local area = graph.faces[f].area
	for _, hole in graph.faces[f].holes do
		area += graph.faces[hole].area -- holes are negative
	end
	return area
end

function PenGates.missing(segments: { Segment }, graph: any, isGate: { [any]: any }, options: Options): { { id: any, side: number } }
	local byId: { [any]: Segment } = {}
	for _, s in segments do
		byId[s.id] = s
	end
	local walls = wallsOf(graph)
	-- Which way the fences leave each vertex, to tell corners from straight runs.
	local leaving: { [number]: { Vector2 } } = {}
	for e in graph.edgeIds do
		local a, b = graph.edgeA[e], graph.edgeB[e]
		local dir = Vector2.new(graph.xs[b] - graph.xs[a], graph.ys[b] - graph.ys[a]).Unit
		leaving[a], leaving[b] = leaving[a] or {}, leaving[b] or {}
		table.insert(leaving[a], dir)
		table.insert(leaving[b], -dir)
	end
	local function straight(v: number): boolean
		local dirs = leaving[v]
		return #dirs == 2 and dirs[1]:Dot(dirs[2]) < -0.98
	end

	-- How bad a spot for a gate this is. The best one is a long section in the
	-- middle of a straight side, facing the farm's entrance, with room around it.
	local function cost(wall: Wall, reached: { [number]: boolean }): number
		local s = byId[wall.ids[1]]
		local along = s.b - s.a
		local length = along.Magnitude
		local mid = (s.a + s.b) / 2
		local normal = Vector2.new(-along.Y, along.X) / math.max(length, 1e-6)
		local total = (mid - options.entrance).Magnitude
		total += math.max(0, WIDE - length) * 15
		total += if #wall.ids > 1 then 300 else 0
		total += if #graph.segEdges[s.id] > 1 then 200 else 0 -- another fence runs into it
		total += (if straight(wall.from) then 0 else 6) + (if straight(wall.to) then 0 else 6)
		total += if (if reached[wall.left] then wall.left else wall.right) == OUTSIDE then 0 else 60
		if options.blocked then
			for _, side in { -1, 1 } do
				total += if options.blocked(mid + normal * side * CLEARANCE) then 120 else 0
			end
		end
		return total
	end

	local added: { { id: any, side: number } } = {}
	local gates = table.clone(isGate)
	while true do
		-- Everywhere a player can get to through the gates there are.
		local reached: { [number]: boolean } = { [OUTSIDE] = true }
		local grew = true
		while grew do
			grew = false
			for _, wall in walls do
				if reached[wall.left] ~= reached[wall.right] then
					local open = true
					for _, id in wall.ids do
						open = open and gates[id] ~= nil and gates[id] ~= false
					end
					if open then
						reached[wall.left], reached[wall.right] = true, true
						grew = true
					end
				end
			end
		end
		local shut = false
		for f, face in graph.faces do
			shut = shut or (face.bounded and not reached[f] and areaOf(graph, f) >= PenGates.MIN_AREA)
		end
		if not shut then
			return added
		end
		local best: Wall?, bestCost, bestMid = nil, math.huge, Vector2.zero
		for _, wall in walls do
			if reached[wall.left] ~= reached[wall.right] then
				local c = cost(wall, reached)
				local s = byId[wall.ids[1]]
				local mid = (s.a + s.b) / 2
				-- Equally good spots: always pick the same one.
				local closer = math.abs(c - bestCost) < 1e-3 and (mid.X < bestMid.X - 1e-3 or (math.abs(mid.X - bestMid.X) <= 1e-3 and mid.Y < bestMid.Y))
				if c < bestCost - 1e-3 or closer then
					best, bestCost, bestMid = wall, c, mid
				end
			end
		end
		if not best then
			return added
		end
		local wall = best :: Wall
		local walk = Vector2.new(graph.xs[wall.to] - graph.xs[wall.from], graph.ys[wall.to] - graph.ys[wall.from])
		for _, id in wall.ids do
			if not gates[id] then
				gates[id] = true
				-- The side a player comes from, seen along this section.
				local s = byId[id]
				local onLeft = reached[wall.left] == true
				if (s.b - s.a):Dot(walk) < 0 then
					onLeft = not onLeft
				end
				table.insert(added, { id = id, side = if onLeft then 1 else -1 })
			end
		end
	end
	return added
end

return PenGates
