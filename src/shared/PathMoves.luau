--!strict
-- The moving parts of paths that are joined: cogs, koi, lily pads and dragon scales. Pure logic.
--
-- All paths of a kind that touch show one picture, also the moving ones. PathMoves.plan() finds a place
-- for the parts that move:
--   Cogs, koi and lily pads go one by one over the picture: a cog into every window, the others where they
--   have room. Nothing else of their models shows. A model beside the picture would leave a line.
--   Dragon scales rise out of the picture and go back into it when the wave of the path comes by or
--   somebody stands on them (client/DecorClips.luau). At rest there is only the picture, so no line shows
--   between two tiles. They always lie in rows with those of the picture, also where a tile is turned or
--   has round corners: every row of a model is as wide as the path is there, and where tiles lie on each
--   other they share it. So nothing sticks out, and no scale lies in another.
--
-- One wave runs over the whole of a joined dragon path, from its back to its front as the scales point, and
-- a little later the further it is to the side of where it starts (runAt). It only depends on the place, so
-- tiles that touch or lie on each other are always in step. Every player sees the same: it goes by the
-- server's clock.
--
--   PathMoves.plan(paths, shapes, group)   fills `moves` and `run` of the shapes
--   PathMoves.alone(id)          the moves of a path that touches nothing
--   PathMoves.runAt(run, x, z)   how far along the wave a place on that tile is; nil if it is covered
--   PathMoves.since(run, now)    seconds since the wave was last at a place
--   PathMoves.isUp(run, now)     are the scales of a tile up in the wave?
--   PathMoves.stepped(x, z)      the same wave from where somebody steps, both ways: which clip a tile plays, and when
--   PathMoves.clipTime(run, now) where the clip of a tile is, so that its scales rise with the wave

local PathFaces = require(script.Parent.PathFaces)
local PathLayers = require(script.Parent.PathLayers)

local PathMoves = {}

type Record = PathLayers.Record
type Frame = { x: number, z: number, yaw: number }
type Face = PathFaces.Face
type Shape = { frame: Frame, faces: { Face }?, more: { Face }, moves: Moves?, run: Run?, curved: string?, [string]: any }

-- `cell`: where the whole model stands. `rows`: its rows from the back; nil = all as they are in the model.
-- `shown`: the cell is there all the time, without the picture.
-- `spots`: where each part turns or swims; a part that isn't in it is hidden.
-- A row is moved by `x` to the side and is `wide` times as wide; false: it has no room.
export type Row = { x: number, wide: number } | false
export type Moves = { cell: Frame?, rows: { Row }?, shown: boolean?, spots: { [string]: Frame } }
-- The wave starts at (x, z) in the frame. `at`: how far along it the middle of the tile is.
-- `open`: the faces of the tile that aren't under another kind; nil = all.
export type Run = { at: number, x: number, z: number, frame: Frame, open: { Face }? }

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
-- The clips Path_Dragon_Step: their first row rises at `lead`, all are flat again at `flat`.
-- A tile that rose in such a wave stays down for the next one until `rest` seconds after it began.
PathMoves.STEP = { lead = 0.1, flat = 3.05, rest = 4 }
local RUNS = "path_dragon"
local ASIDE = 0.25 -- how much of the way to the side counts for the wave

local NARROW, WIDE = 3.2, 10 -- studs a row of scales can be squeezed or stretched to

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

-- Where the line at `z` of the frame is on one of the faces: { from, to, from, to, ... }, sorted.
local function onLine(faces: { Face }, z: number): { number }
	local spans: { { number } } = {}
	for _, face in faces do
		local least, most = math.huge, -math.huge
		for n, a in face do
			local b = face[n % #face + 1]
			if (a.z <= z) ~= (b.z <= z) then
				local x = a.x + (b.x - a.x) * (z - a.z) / (b.z - a.z)
				least, most = math.min(least, x), math.max(most, x)
			end
		end
		if most > least then
			table.insert(spans, { least, most })
		end
	end
	table.sort(spans, function(a, b)
		return a[1] < b[1]
	end)
	local out: { number } = {}
	for _, span in spans do
		if #out > 0 and span[1] <= out[#out] + 0.05 then
			out[#out] = math.max(out[#out], span[2])
		else
			table.insert(out, span[1])
			table.insert(out, span[2])
		end
	end
	return out
end

local function both(a: { number }, b: { number }): { number }
	local out: { number } = {}
	for n = 1, #a, 2 do
		for m = 1, #b, 2 do
			local from, to = math.max(a[n], b[m]), math.min(a[n + 1], b[m + 1])
			if to > from then
				table.insert(out, from)
				table.insert(out, to)
			end
		end
	end
	return out
end

-- The scales of a dragon path. All rows of the picture are numbered from back to front, and every model
-- has eight that follow each other.
local function scales(paths: { Record }, shapes: { [number]: Shape? }, group: { number })
	local count = KINDS[paths[group[1]].id].rows
	local frame = (shapes[group[1]] :: Shape).frame
	local faces: { Face } = {} -- of the whole path, in its frame
	for _, i in group do
		local shape = shapes[i] :: Shape
		for _, list in { shape.faces or { tile(paths[i]) }, shape.more } do
			for _, face in list do
				local moved = {}
				for n, p in face do
					local x, z = into(frame, p.x, p.z)
					moved[n] = { x = x, z = z }
				end
				table.insert(faces, moved)
			end
		end
	end
	-- Only the faces that reach a row are looked at.
	local near: { [number]: { Face } } = {}
	for _, face in faces do
		local least, most = math.huge, -math.huge
		for _, p in face do
			least, most = math.min(least, p.z), math.max(most, p.z)
		end
		for row = math.floor(HALF - most) - 1, math.ceil(HALF - least) do
			near[row] = near[row] or {}
			table.insert(near[row], face)
		end
	end

	type Model = { i: number, x: number, z: number, first: number, rows: { Row } }
	local models: { Model } = {}
	local byRow: { [number]: { Model } } = {}
	for _, i in group do
		local x, z = into(frame, paths[i].x, paths[i].z)
		-- Every other row is half a scale to the side.
		z = 2 * math.round(z / 2)
		local model = { i = i, x = x, z = z, first = -z, rows = table.create(count, false) :: { Row } }
		table.insert(models, model)
		for row = model.first, model.first + count - 1 do
			byRow[row] = byRow[row] or {}
			table.insert(byRow[row], model)
		end
	end
	for row, here in byRow do
		local back = HALF - row
		local list = near[row] or {}
		local room = onLine(list, back - 0.03)
		for _, deep in { 0.35, 0.65, 0.97 } do
			room = both(room, onLine(list, back - deep))
		end
		-- All rows but the last of a model reach over the next one.
		local tips = both(room, onLine(list, back - 1.5))
		table.sort(here, function(a, b)
			return if math.abs(a.x - b.x) > 1e-3 then a.x < b.x else a.i < b.i
		end)
		for n = 1, #room, 2 do
			local from, to = room[n], room[n + 1]
			local mine: { Model } = {}
			for _, model in here do
				if model.x > from - HALF and model.x < to + HALF and not model.rows[row - model.first + 1] then
					table.insert(mine, model)
				end
			end
			-- Each has what is nearest to it. The one with the least goes until all have enough.
			local function edge(k: number): number
				if k == 0 then
					return from
				elseif k == #mine then
					return to
				end
				return math.clamp((mine[k].x + mine[k + 1].x) / 2, from, to)
			end
			while #mine > 1 do
				local least, which = math.huge, 1
				for k = 1, #mine do
					local size = edge(k) - edge(k - 1)
					if size < least - 1e-6 then
						least, which = size, k
					end
				end
				if least >= NARROW then
					break
				end
				table.remove(mine, which)
			end
			for k, model in mine do
				local a, b = math.max(edge(k - 1), model.x - WIDE / 2), math.min(edge(k), model.x + WIDE / 2)
				local place = row - model.first + 1
				if place < count then
					local cut = both({ a, b }, tips)
					a, b = 0, 0
					for m = 1, #cut, 2 do
						if cut[m + 1] - cut[m] > b - a then
							a, b = cut[m], cut[m + 1]
						end
					end
				end
				if b - a >= NARROW then
					local x, wide = (a + b) / 2 - model.x, (b - a) / SIZE
					if math.abs(x) < 0.03 and math.abs(wide - 1) < 0.01 then
						x, wide = 0, 1
					end
					model.rows[place] = { x = x, wide = wide }
				end
			end
		end
	end
	for _, model in models do
		local any, whole = false, true
		for _, row in model.rows do
			any = any or row ~= false
			whole = whole and row ~= false and row.x == 0 and row.wide == 1
		end
		local x, z = outOf(frame, model.x, model.z)
		local shape = shapes[model.i] :: Shape
		shape.moves = { cell = if any then { x = x, z = z, yaw = frame.yaw } else nil, rows = if any and not whole then model.rows else nil, spots = {} }
	end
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

-- Where the wave starts: at the back, at the end that is the furthest from the rest.
local function runs(paths: { Record }, shapes: { [number]: Shape? }, group: { number })
	local frame = (shapes[group[1]] :: Shape).frame
	local xs, zs = {}, {}
	local startZ = -math.huge
	for _, i in group do
		xs[i], zs[i] = into(frame, paths[i].x, paths[i].z)
		startZ = math.max(startZ, zs[i])
	end
	local left: number?, right: number?, sum, count = nil, nil, 0, 0
	for _, i in group do
		if zs[i] > startZ - HALF then
			left = if not left or xs[i] < xs[left] - 1e-3 then i else left
			right = if not right or xs[i] > xs[right] + 1e-3 then i else right
		else
			sum += xs[i]
			count += 1
		end
	end
	local a, b = left :: number, right :: number
	local start = math.min(a, b) -- the one that was laid first
	if count > 0 then
		local off = (xs[a] + xs[b]) / 2 - sum / count
		start = if math.abs(off) < 0.01 then start elseif off < 0 then a else b
	end
	for _, i in group do
		local shape = shapes[i] :: Shape
		local run: Run = { at = 0, x = xs[start], z = startZ, frame = frame, open = shape.faces }
		run.at = PathMoves.runAt(run, paths[i].x, paths[i].z, true) :: number
		shape.run = run
	end
end

function PathMoves.plan(paths: { Record }, shapes: { [number]: any }, group: { number })
	if paths[group[1]].id == RUNS then
		scales(paths, shapes, group)
		runs(paths, shapes, group)
	else
		place(paths, shapes, group)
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
	local dx, dz = into(run.frame, x, z)
	return run.z - dz + ASIDE * math.abs(dx - run.x)
end

function PathMoves.since(run: number, now: number): number
	return (now - WAVE.at - run * WAVE.pace) % WAVE.every
end

function PathMoves.isUp(run: number, now: number): boolean
	local since = PathMoves.since(run, now)
	return since < WAVE.after or since > WAVE.every - WAVE.before
end

-- The wave from under somebody's feet, at (x, z) as the model of a tile lies. It goes out from the row they are
-- on, to the front and to the back. Returns the row of the tile that rises first (from 0: the clip
-- Path_Dragon_Step<row>), and after how many seconds the clip starts.
function PathMoves.stepped(x: number, z: number): (number, number)
	local row = math.floor(HALF - z)
	local first = math.clamp(row, 0, KINDS[RUNS].rows - 1)
	return first, (math.abs(row - first) + ASIDE * math.max(math.abs(x) - HALF, 0)) * WAVE.pace
end

function PathMoves.clipTime(run: number, now: number): number
	return (now - run * WAVE.pace) % WAVE.every
end

return PathMoves
