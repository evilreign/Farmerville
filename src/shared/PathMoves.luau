--!strict
-- The moving parts of paths that are joined: cogs, koi, lily pads and dragon scales. Pure logic.
--
-- All paths of a kind that touch show one picture, also the moving ones. PathMoves.plan() finds a place
-- for the parts that move:
--   Cogs, koi and lily pads go one by one over the picture: a cog into every window, the others where they
--   have room. Nothing else of their models shows. A model beside the picture would leave a line.
--   Dragon scales come as a whole square (a "cell"). It lies over the picture where a full square of the
--   shape is free, in line with it, and only shows while its scales are up: when the wave of the path
--   comes by or somebody stands on it (client/DecorClips.luau). At rest there is only the picture, so
--   no line shows between two tiles. Where cells overlap, each row of scales is only in one of them. At
--   the round end of a curved path only the rows that are all on it rise.
--   A tile that is turned so that no row fits has its scales the way it lies itself: every tile that can be
--   seen lights up.
--
-- It also works out how far along the path every dragon tile is, from one end to the other, so
-- that its embers light up in order (Run). Every player sees the same: it goes by the server's clock.
-- The scales always point the way of the picture, but the path can run any way over it. So each tile has
-- the clip in which its rows rise the way the path runs there (Run.clip).
-- Tiles that lie on each other light up together, and so do those side by side across a wide path (Run.together).
--
--   PathMoves.plan(paths, shapes, group, close)   fills `moves` and `run` of the shapes
--   PathMoves.alone(id)          the moves of a path that touches nothing
--   PathMoves.runAt(run, x, z)   how far along the path a place on that tile is; nil if it is covered
--   PathMoves.since(run, now)    seconds since the wave was last at a place
--   PathMoves.isUp(run, now)     are the scales of a tile up in the wave?
--   PathMoves.clipTime(run, now) where the clip of a tile is, so that its scales rise with the wave

local PathFaces = require(script.Parent.PathFaces)
local PathLayers = require(script.Parent.PathLayers)

local PathMoves = {}

type Record = PathLayers.Record
type Frame = { x: number, z: number, yaw: number }
type Face = PathFaces.Face
type Shape = { frame: Frame, faces: { Face }?, more: { Face }, moves: Moves?, run: Run?, curved: string?, [string]: any }

-- `cell`: where the whole model stands. `rows`: which rows of it show, from the back; nil = all.
-- `over`: how much higher than others it lies, as it can reach over them.
-- `shown`: the cell is there all the time, without the picture.
-- `spots`: where each part turns or swims; a part that isn't in it is hidden.
export type Moves = { cell: Frame?, rows: { boolean }?, over: number?, shown: boolean?, spots: { [string]: Frame } }
-- `at`: studs from the start of the path to the middle (x, z). The path comes along `from` and goes on
-- along `to`. `open`: the faces of the tile that aren't under another kind; nil = all. `clip`: see CLIPS.
-- `together`: all of it is at `at`, like the tiles around it.
export type Run = { at: number, x: number, z: number, from: { PathFaces.Point }, to: { PathFaces.Point }, open: { Face }?, clip: string, together: boolean? }

local SIZE = 8 -- studs along a side of these paths
local HALF = SIZE / 2

-- `stepX`, `stepZ`: moved by so much the part or the model still fits the picture. `rows`: of its model.
-- `parts`: the middle of what each part does, from the middle of the model, and the room it needs.
type Part = { name: string, x: number, z: number, room: number }
type Kind = { stepX: number, stepZ: number, rows: number, parts: { Part }, still: PathFaces.Point? }
local KINDS: { [string]: Kind } = {
	path_brook = {
		stepX = 4,
		stepZ = 4,
		rows = 0,
		parts = {
			{ name = "PathFish", x = 0, z = 0, room = 1.35 },
			{ name = "PathFishB", x = -2, z = 2, room = 1.7 },
			{ name = "PathPadA", x = -0.1, z = 3, room = 0.65 },
			{ name = "PathPadB", x = 0.15, z = -2.95, room = 0.55 },
		},
	},
	path_cogs = {
		stepX = 4,
		stepZ = 4,
		rows = 0,
		parts = {
			{ name = "PathCogA", x = 2, z = 2, room = 1.45 },
			{ name = "PathCogB", x = -2, z = 2, room = 1.45 },
			{ name = "PathCogC", x = 2, z = -2, room = 1.45 },
		},
		still = { x = -2, z = -2 }, -- the sun; it is only covered if there is no other window
	},
	path_dragon = { stepX = 1, stepZ = 2, rows = 8, parts = {} },
}
PathMoves.KINDS = KINDS

-- The wave of a dragon path: every `every` seconds, `pace` seconds for each stud. `at` is when the clip
-- Path_Dragon_Idle has it in the middle of a tile (assets/animation/decor_paths.py).
-- Its scales are up from `before` to `after` that.
local WAVE = { every = 18, at = 12.75, pace = 0.16, before = 1.1, after = 2.2 }
PathMoves.WAVE = WAVE
local RUNS = "path_dragon"
-- The rows of scales rise from the back to the front of the picture, from the front to the back, or all
-- at once where the path runs across it. The wave is at the same time in all three.
local CLIPS = { ahead = "Path_Dragon_Idle", back = "Path_Dragon_Back", across = "Path_Dragon_Across" }
PathMoves.CLIPS = CLIPS
local ALONG = 0.5 -- the least share of its way that a path runs along the picture, for a clip that does too

-- Tiles are on each other if they share this many square studs: less for two that lie the same way, as
-- tiles always overlap a little in a bend.
local ON, ON_TURNED = 8, 16
local ABREAST = 4 -- studs along the path between two that lie side by side across it, at most

local FEW = 4 -- rows: with fewer free ones in the picture, a tile has its scales where and how it lies itself
local ROUND = 0.9 -- square studs of a row that may reach over a round corner
local OWN = 0.3 -- the share of a row that no other scales may be in, where no row is free

local ENOUGH = 0.05 -- square studs that may be missing

local function outOf(frame: Frame, x: number, z: number): (number, number)
	local c, s = math.cos(frame.yaw), math.sin(frame.yaw)
	return frame.x + x * c + z * s, frame.z - x * s + z * c
end

local function into(frame: Frame, x: number, z: number): (number, number)
	local dx, dz = x - frame.x, z - frame.z
	local c, s = math.cos(frame.yaw), math.sin(frame.yaw)
	return dx * c - dz * s, dx * s + dz * c
end

local function middle(face: Face): (number, number)
	local x, z = 0, 0
	for _, p in face do
		x += p.x / #face
		z += p.z / #face
	end
	return x, z
end

-- Faces by where they are, so that only the near ones are looked at. None is larger than a tile.
type Map = { [number]: { Face } }
local BLOCK = 12
local function blockOf(x: number, z: number, dx: number, dz: number): number
	return (math.floor(x / BLOCK) + dx) * 4096 + math.floor(z / BLOCK) + dz
end
local function put(map: Map, face: Face)
	local x, z = middle(face)
	local key = blockOf(x, z, 0, 0)
	map[key] = map[key] or {}
	table.insert(map[key], face)
end

-- How much of a face is left without those of `map`.
local function rest(face: Face, map: Map): number
	local x, z = middle(face)
	local left = { face }
	for dx = -1, 1 do
		for dz = -1, 1 do
			for _, other in map[blockOf(x, z, dx, dz)] or {} do
				left = PathFaces.without(left, other)
				if #left == 0 then
					return 0
				end
			end
		end
	end
	return PathFaces.areaOf(left)
end

local function covered(face: Face, map: Map): boolean
	-- Most that aren't miss a corner: that is quick to see.
	local x, z = middle(face)
	for n = 1, #face, 2 do
		local p = { x = face[n].x * 0.99 + x * 0.01, z = face[n].z * 0.99 + z * 0.01 }
		local found = false
		for dx = -1, 1 do
			for dz = -1, 1 do
				for _, other in map[blockOf(x, z, dx, dz)] or {} do
					found = found or PathFaces.holds(other, p)
				end
			end
		end
		if not found then
			return false
		end
	end
	return rest(face, map) < ENOUGH
end

local function round(x: number, z: number, radius: number): Face
	local out = {}
	for n = 0, 7 do
		out[n + 1] = { x = x + radius * math.cos(n * math.pi / 4), z = z + radius * math.sin(n * math.pi / 4) }
	end
	return out
end

local function tile(p: Record): Face
	return PathFaces.square(p.x, p.z, p.yaw, SIZE, SIZE)
end

-- The places for a model or a part round (x, z) in the frame, the nearest first. `off` is where one is.
type Place = { x: number, z: number, far: number }
local function places(x: number, z: number, offX: number, offZ: number, stepX: number, stepZ: number, reach: number): { Place }
	local out = {}
	for i = math.ceil((x - reach - offX) / stepX - 1e-3), math.floor((x + reach - offX) / stepX + 1e-3) do
		for j = math.ceil((z - reach - offZ) / stepZ - 1e-3), math.floor((z + reach - offZ) / stepZ + 1e-3) do
			local px, pz = offX + i * stepX, offZ + j * stepZ
			table.insert(out, { x = px, z = pz, far = math.sqrt((px - x) ^ 2 + (pz - z) ^ 2) })
		end
	end
	table.sort(out, function(a, b)
		if math.abs(a.far - b.far) > 1e-3 then
			return a.far < b.far
		elseif math.abs(a.x - b.x) > 1e-3 then
			return a.x < b.x
		end
		return a.z < b.z
	end)
	return out
end

local function sameTurn(a: number, b: number): boolean
	return math.abs(math.sin((a - b) / 2)) < 0.002
end

local function place(paths: { Record }, shapes: { [number]: Shape? }, group: { number })
	local kind = KINDS[paths[group[1]].id]
	local frame = (shapes[group[1]] :: Shape).frame
	local cover: Map = {} -- all that the shape shows
	for _, i in group do
		for _, face in (shapes[i] :: Shape).faces or { tile(paths[i]) } do
			put(cover, face)
		end
	end
	local takenMap: Map, rowsTaken: Map = {}, {}

	local depth = SIZE / math.max(kind.rows, 1)
	local function rowFace(x: number, z: number, n: number, within: Frame?): Face
		local base = within or frame
		local wx, wz = outOf(base, x, z + HALF - (n - 0.5) * depth)
		return PathFaces.square(wx, wz, base.yaw, SIZE, depth)
	end
	-- The most rows that hang together, so that one sheet of embers lies under them.
	local function longest(free: { boolean }): number
		local from, best, size = 1, 1, 0
		for n = 1, kind.rows do
			if not free[n] then
				from = n + 1
			elseif n - from + 1 > size then
				best, size = from, n - from + 1
			end
		end
		for n = 1, kind.rows do
			free[n] = n >= best and n < best + size
		end
		return size
	end
	-- The rows of a model at (x, z) that have room, and how many.
	local function room(x: number, z: number, share: number, over: number?, within: Frame?): ({ boolean }, number)
		local free = {}
		for n = 1, kind.rows do
			local face = rowFace(x, z, n, within)
			-- Beside a round corner the ends of a row may reach over it a little.
			free[n] = (covered(face, cover) or over and rest(face, cover) < over) and rest(face, rowsTaken) > SIZE * depth * share - ENOUGH
		end
		return free, longest(free)
	end
	local function try(i: number, at: Place): boolean
		local wx, wz = outOf(frame, at.x, at.z)
		local face = PathFaces.square(wx, wz, frame.yaw, SIZE, SIZE)
		if not covered(face, cover) then
			return false
		end
		local rows: { boolean }? = nil
		if rest(face, takenMap) < SIZE * SIZE - ENOUGH then
			local free, size = room(at.x, at.z, 1)
			if size == 0 then
				return false
			end
			rows = free
		end
		for n = 1, kind.rows do
			if not rows or rows[n] then
				put(rowsTaken, rowFace(at.x, at.z, n))
			end
		end
		put(takenMap, face)
		local shape = shapes[i] :: Shape
		shape.moves = { cell = { x = wx, z = wz, yaw = frame.yaw }, rows = rows, spots = {} }
		return true
	end

	-- Models that can stay where their path is, then the others round theirs.
	local waiting, left = {}, {}
	for _, i in if kind.rows > 0 then group else {} do
		local p = paths[i]
		local x, z = into(frame, p.x, p.z)
		local cell = PathLayers.LOOKS[p.id].cell
		local home = sameTurn(p.yaw, frame.yaw) and math.abs(x - math.round(x / cell) * cell) < 0.01 and math.abs(z - math.round(z / cell) * cell) < 0.01
		if not (home and try(i, { x = x, z = z, far = 0 })) then
			table.insert(waiting, i)
		end
	end
	for _, i in waiting do
		local x, z = into(frame, paths[i].x, paths[i].z)
		local found = false
		for _, at in places(x, z, 0, 0, kind.stepX, kind.stepZ, 2) do
			if try(i, at) then
				found = true
				break
			end
		end
		if not found then
			table.insert(left, i)
		end
	end
	-- Where no whole model fits: as many rows as do, in the picture or else the way the tile lies.
	for _, i in left do
		local p = paths[i]
		local x, z = into(frame, p.x, p.z)
		local best: Moves, most = { cell = nil, rows = nil, spots = {} }, 0
		local within, bestX, bestZ = frame, 0, 0
		local over = if (shapes[i] :: Shape).curved then ROUND else nil
		local turned = not sameTurn(p.yaw, frame.yaw)
		for _, at in places(x, z, 0, 0, kind.stepX, kind.stepZ, if turned then 1 else 2) do
			local free, size = room(at.x, at.z, 1, over)
			if size > most then
				local wx, wz = outOf(frame, at.x, at.z)
				best, most = { cell = { x = wx, z = wz, yaw = frame.yaw }, rows = free, spots = {} }, size
				bestX, bestZ = at.x, at.z
			end
		end
		if most < FEW then
			local own = { x = p.x, z = p.z, yaw = p.yaw }
			local free, size = room(0, 0, OWN, over, own)
			if size > most then
				best, most = { cell = own, rows = free, over = 0.012 * (1 + i % 4), spots = {} }, size
				within, bestX, bestZ = own, 0, 0
			end
		end
		for n = 1, kind.rows do
			if best.rows and best.rows[n] then
				put(rowsTaken, rowFace(bestX, bestZ, n, within))
			end
		end
		(shapes[i] :: Shape).moves = best
	end

	-- Part by part: first those that can stay where they are in their model, then the nearest free
	-- place. The still picture in a window is only covered if there is no other.
	local used: { PathFaces.Point } = {}
	for _, i in if #kind.parts > 0 then group else {} do
		(shapes[i] :: Shape).moves = { cell = nil, rows = nil, spots = {} }
	end
	for pass = 1, if kind.still then 3 else 2 do
		for _, part in kind.parts do
			for _, i in group do
				local spots = ((shapes[i] :: Shape).moves :: Moves).spots
				if spots[part.name] then
					continue
				end
				local x, z = into(frame, outOf(paths[i], part.x, part.z))
				for _, at in places(x, z, part.x, part.z, kind.stepX, kind.stepZ, if pass == 1 then 0.05 else SIZE) do
					local still = kind.still
					if still and pass > 1 then
						local covers = math.abs((at.x - still.x + HALF) % SIZE - HALF) < 0.1 and math.abs((at.z - still.z + HALF) % SIZE - HALF) < 0.1
						if covers ~= (pass == 3) then
							continue
						end
					end
					local wx, wz = outOf(frame, at.x, at.z)
					local free = at.far <= SIZE
					for _, u in used do
						free = free and (u.x - wx) ^ 2 + (u.z - wz) ^ 2 > 0.5
					end
					-- On its own tile, if that isn't cut, there is room.
					if free and (pass == 1 and not (shapes[i] :: Shape).faces or covered(round(wx, wz, part.room), cover)) then
						table.insert(used, { x = wx, z = wz })
						spots[part.name] = { x = wx, z = wz, yaw = frame.yaw }
						break
					end
				end
			end
		end
	end
end

-- How far everything in `group` is from `start`, along the paths, and what it is reached from.
local function distances(paths: { Record }, close: { [number]: { number } }, inside: { [number]: boolean }, group: { number }, start: number, on: { [number]: { [number]: boolean } }): ({ [number]: number }, { [number]: number })
	local far: { [number]: number } = { [start] = 0 }
	local from: { [number]: number } = {}
	local done: { [number]: boolean } = {}
	while true do
		local best: number? = nil
		for _, i in group do
			if far[i] and not done[i] and (not best or far[i] < far[best] - 1e-6) then
				best = i
			end
		end
		if not best then
			return far, from
		end
		done[best] = true
		local p = paths[best]
		for _, j in close[best] do
			if inside[j] and not done[j] then
				local d = far[best] + (if on[best][j] then 0 else math.sqrt((paths[j].x - p.x) ^ 2 + (paths[j].z - p.z) ^ 2))
				if not far[j] or d < far[j] - 1e-6 then
					far[j], from[j] = d, best
				end
			end
		end
	end
end

local function runs(paths: { Record }, shapes: { [number]: Shape? }, group: { number }, close: { [number]: { number } })
	local inside = {}
	for _, i in group do
		inside[i] = true
	end
	-- Which lie on each other.
	local on: { [number]: { [number]: boolean } } = {}
	for _, i in group do
		on[i] = {}
	end
	for _, i in group do
		for _, j in close[i] do
			if inside[j] and i < j then
				local shared = SIZE * SIZE - PathFaces.areaOf(PathFaces.without({ tile(paths[i]) }, tile(paths[j])))
				local turn = paths[i].yaw - paths[j].yaw
				if shared > (if math.abs(math.sin(2 * turn)) < 0.01 then ON else ON_TURNED) - ENOUGH then
					on[i][j], on[j][i] = true, true
				end
			end
		end
	end
	local function farthest(start: number): number
		local far = distances(paths, close, inside, group, start, on)
		local best = start
		for _, i in group do
			if far[i] > far[best] + 1e-3 then
				best = i
			end
		end
		return best
	end
	local frame = (shapes[group[1]] :: Shape).frame
	local aheadX, aheadZ = -math.sin(frame.yaw), -math.cos(frame.yaw)
	local to: { [number]: { PathFaces.Point } } = {}
	local function direction(i: number, j: number): PathFaces.Point?
		local dx, dz = paths[j].x - paths[i].x, paths[j].z - paths[i].z
		local size = math.sqrt(dx * dx + dz * dz)
		return if size > 0.01 then { x = dx / size, z = dz / size } else nil
	end
	-- From one end to the other: the way the scales point, if it goes along them, or else from the end
	-- that was laid first.
	local one = farthest(group[1])
	local other = farthest(one)
	one, other = math.min(one, other), math.max(one, other)
	local far, from = distances(paths, close, inside, group, one, on)
	local function along(reached: { [number]: number }): number
		local sum = 0
		for i, j in reached do
			local d = direction(j, i)
			sum += if d then d.x * aheadX + d.z * aheadZ else 0
		end
		return sum
	end
	if other ~= one then
		local far2, from2 = distances(paths, close, inside, group, other, on)
		if along(from2) > along(from) + 1e-3 then
			far, from = far2, from2
		end
	end
	-- Those that light up together. In a wide path or a yard, four tiles all touch each other; of these
	-- the ones that are about as far along are side by side.
	local set: { [number]: number } = {}
	for _, i in group do
		set[i] = i
	end
	local function first(i: number): number
		while set[i] ~= i do
			i = set[i]
		end
		return i
	end
	local function touch(i: number, j: number): boolean
		return table.find(close[i], j) ~= nil
	end
	local function four(i: number, j: number): boolean
		local both = {}
		for _, k in close[i] do
			if inside[k] and k ~= j and touch(j, k) then
				for _, other in both do
					if touch(k, other) then
						return true
					end
				end
				table.insert(both, k)
			end
		end
		return false
	end
	for _, i in group do
		for _, j in close[i] do
			if inside[j] and i < j and (on[i][j] or math.abs(far[i] - far[j]) < ABREAST and four(i, j)) then
				local a, b = first(i), first(j)
				set[math.max(a, b)] = math.min(a, b)
			end
		end
	end
	local start: { [number]: number }, count: { [number]: number } = {}, {}
	for _, i in group do
		local s = first(i)
		start[s] = math.min(start[s] or math.huge, far[i])
		count[s] = (count[s] or 0) + 1
	end
	for _, i in group do
		to[i] = {}
	end
	for _, i in group do
		local d = from[i] and direction(from[i], i)
		if d then
			table.insert(to[from[i]], d)
		end
	end
	for _, i in group do
		local p, shape = paths[i], shapes[i] :: Shape
		local came = from[i] and direction(from[i], i)
		-- Alone it goes from its back to its front.
		local ahead = if #to[i] > 0 then to[i] else { came or { x = -math.sin(p.yaw), z = -math.cos(p.yaw) } }
		local before = if came then { came } else ahead
		local wayX, wayZ = 0, 0
		for _, list in { before, ahead } do
			for _, d in list do
				wayX += d.x / #list
				wayZ += d.z / #list
			end
		end
		local size = math.sqrt(wayX * wayX + wayZ * wayZ)
		local cell = shape.moves and shape.moves.cell
		local yaw = if cell then cell.yaw else frame.yaw
		local share = if size > 0.01 then -(wayX * math.sin(yaw) + wayZ * math.cos(yaw)) / size else 0
		local clip = if share > ALONG then CLIPS.ahead elseif share < -ALONG then CLIPS.back else CLIPS.across
		local s = first(i)
		local together = count[s] > 1
		if together then
			clip = CLIPS.across -- all rows at once
		end
		shape.run = { at = if together then start[s] else far[i], x = p.x, z = p.z, from = before, to = ahead, open = shape.faces, clip = clip, together = together }
	end
end

function PathMoves.plan(paths: { Record }, shapes: { [number]: any }, group: { number }, close: { [number]: { number } })
	place(paths, shapes, group)
	if paths[group[1]].id == RUNS then
		runs(paths, shapes, group, close)
	end
end

function PathMoves.alone(id: string): Moves
	local kind = KINDS[id]
	local spots = {}
	for _, part in kind.parts do
		spots[part.name] = { x = part.x, z = part.z, yaw = 0 }
	end
	return { cell = if kind.rows > 0 then { x = 0, z = 0, yaw = 0 } else nil, rows = nil, shown = kind.rows > 0, spots = spots }
end

-- `whole`: also where the tile is covered.
function PathMoves.runAt(run: Run, x: number, z: number, whole: boolean?): number?
	if run.open and not whole then
		local seen = false
		for _, face in run.open do
			seen = seen or PathFaces.holds(face, { x = x, z = z })
		end
		if not seen then
			return nil
		end
	end
	if run.together then
		return run.at
	end
	local dx, dz = x - run.x, z - run.z
	local back, ahead = 0, 0
	for _, d in run.from do
		back = math.min(back, dx * d.x + dz * d.z)
	end
	for _, d in run.to do
		ahead = math.max(ahead, dx * d.x + dz * d.z)
	end
	-- Beside a corner it is a bit of both.
	return run.at + back + ahead
end

function PathMoves.since(run: number, now: number): number
	return (now - WAVE.at - run * WAVE.pace) % WAVE.every
end

function PathMoves.isUp(run: number, now: number): boolean
	local since = PathMoves.since(run, now)
	return since < WAVE.after or since > WAVE.every - WAVE.before
end

function PathMoves.clipTime(run: number, now: number): number
	return (now - run * WAVE.pace) % WAVE.every
end

return PathMoves
