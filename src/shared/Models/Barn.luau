-- Barn builder: one function builds any of the 11 barn tiers from
-- Progression.BARN_TIERS. Every tier shares the same helpers (walls, windows,
-- doors, roof, fences) so the whole progression reads as one consistent,
-- hand-built style that simply grows grander with each upgrade.
--
-- Coordinate contract (Models.buildBarn relies on it):
--   * built around the origin, ground at Y = 0, front faces -Z
--   * total footprint F = width + penDepth (X) by depth (Z), centred on the origin
--   * barn building: X in [-F/2, -F/2 + width], pen: X in [-F/2 + width, F/2]
--   * placeable floors are Parts named "Floor" with attribute BuildSurface = true
--     (and FloorLevel = "Ground" | "Upper" | "Pen")
--
-- Tier themes:
--   1-3   gable roof, board-and-batten timber, rustic post-and-rail paddock
--   4-5   + fieldstone plinth, pen lean-to, loft hay door with hoist beam
--   6-8   gambrel roof, slate, cupola + weathervane, rows of windows,
--         X-braced doors, white paddock fence, full-length pen awning
--   9-11  fieldstone ground storey with quoins, timber upper storey, recessed
--         entry porch with pediment, lanterns, flower boxes, clerestory
--         ribbon windows, 2-3 cupolas with copper roofs, estate fence with stone
--         pillars; tier 11 gets a gilded weathervane and brass accents.

local Build = require(script.Parent.Parent.Util.Build)

local Barn = {}

local MAT = Enum.Material
local V3 = Vector3.new
local CF = CFrame.new

local PAL = {
	oak = Color3.fromRGB(139, 104, 72),
	oakLight = Color3.fromRGB(168, 132, 94),
	timber = Color3.fromRGB(86, 62, 44),
	red = Color3.fromRGB(142, 52, 40),
	cream = Color3.fromRGB(236, 226, 204),
	stone = Color3.fromRGB(150, 144, 132),
	limestone = Color3.fromRGB(198, 190, 172),
	slate = Color3.fromRGB(74, 80, 88),
	shingle = Color3.fromRGB(112, 78, 58),
	iron = Color3.fromRGB(46, 46, 50),
	gold = Color3.fromRGB(212, 168, 78),
	copper = Color3.fromRGB(92, 138, 120),
	leaf = Color3.fromRGB(62, 102, 46),
	leafLight = Color3.fromRGB(124, 162, 72),
	lamp = Color3.fromRGB(255, 196, 128),
	straw = Color3.fromRGB(198, 170, 102),
	earth = Color3.fromRGB(132, 108, 78),
	mud = Color3.fromRGB(96, 78, 58),
	glass = Color3.fromRGB(178, 198, 206),
	water = Color3.fromRGB(62, 102, 100),
	plaster = Color3.fromRGB(226, 216, 194),
	shutter = Color3.fromRGB(72, 90, 66),
}

local FLOWER_COLORS = {
	Color3.fromRGB(214, 96, 110),
	Color3.fromRGB(236, 196, 92),
	Color3.fromRGB(176, 120, 196),
	Color3.fromRGB(240, 232, 220),
	Color3.fromRGB(226, 128, 76),
}

-- Current build state (builds are synchronous, so module upvalues are safe).
local M: Model = nil :: any
local R: Random = nil :: any
local S: any = nil -- style
local K: any = nil -- geometry

local DECOR = { decor = true }

local function vary(c: Color3, v: number?): Color3
	return Build.vary(c, R, 0.012, 0.05, v or 0.06)
end

local function applyOpt(props: any, opt: any)
	if opt then
		props.decor = opt.decor
		props.Name = opt.name
		props.Transparency = opt.tr
		props.Reflectance = opt.refl
		props.CanQuery = opt.query
		props.CanCollide = opt.collide
		props.noShadow = opt.noShadow
	end
end

local function blk(size: Vector3, cf: CFrame, mat: Enum.Material, color: Color3, opt: any?): Part
	local props: any = { Size = size, CFrame = cf, Material = mat, Color = color, Parent = M }
	applyOpt(props, opt)
	return Build.part(props)
end

-- Right-triangle wedge: P = right-angle corner, H = vector to the low tip,
-- V = vector to the high tip (perpendicular to H), thick = extrusion depth.
local function tri(P: Vector3, H: Vector3, V: Vector3, thick: number, mat: Enum.Material, color: Color3, opt: any?): WedgePart
	local z = -H.Unit
	local y = V.Unit
	local x = y:Cross(z)
	local props: any = {
		Size = V3(thick, V.Magnitude, H.Magnitude),
		CFrame = CFrame.fromMatrix(P + H * 0.5 + V * 0.5, x, y, z),
		Material = mat,
		Color = color,
		Parent = M,
	}
	applyOpt(props, opt)
	return Build.wedge(props)
end

-- Block whose X axis is xDir and Y axis is yDir (orthonormal).
local function slab(center: Vector3, xDir: Vector3, yDir: Vector3, size: Vector3, mat: Enum.Material, color: Color3, opt: any?): Part
	return blk(size, CFrame.fromMatrix(center, xDir, yDir, xDir:Cross(yDir)), mat, color, opt)
end

-- Square-section bar from a to b.
local function bar(a: Vector3, b: Vector3, w: number, th: number, mat: Enum.Material, color: Color3, opt: any?, up: Vector3?): Part
	local props: any = { Width = w, Thickness = th, Material = mat, Color = color, Parent = M }
	applyOpt(props, opt)
	return Build.beam(a, b, props, up)
end

local function cyl(cf: CFrame, h: number, d: number, mat: Enum.Material, color: Color3, opt: any?): Part
	local props: any = { CFrame = cf, Height = h, Diameter = d, Material = mat, Color = color, Parent = M }
	applyOpt(props, opt)
	return Build.cylinder(props)
end

local function ball(pos: Vector3, d: number, mat: Enum.Material, color: Color3, opt: any?): Part
	local props: any = { CFrame = CF(pos), Diameter = d, Material = mat, Color = color, Parent = M }
	applyOpt(props, opt)
	return Build.ball(props)
end

local function floorPart(name: string, size: Vector3, pos: Vector3, mat: Enum.Material, color: Color3, level: string): Part
	local p = Build.part({
		Name = name,
		Size = size,
		CFrame = CF(pos),
		Material = mat,
		Color = color,
		CanCollide = true,
		CanQuery = true,
	})
	p:SetAttribute("BuildSurface", true)
	p:SetAttribute("FloorLevel", level)
	p.Parent = M
	return p
end

local function rad(d: number): number
	return math.rad(d)
end

local function jitter(deg: number): number
	return rad((R:NextNumber() * 2 - 1) * deg)
end

---------------------------------------------------------------------------
-- Style per tier
---------------------------------------------------------------------------
local function makeStyle(t: number, W: number)
	local s: any = { t = t }
	s.gambrel = t >= 6
	s.stoneStorey = t >= 9
	s.plinthH = (t >= 4 and t <= 8) and 2.6 or 0
	-- Low tiers are a weathered, sun-faded red; high tiers crisp and deep.
	s.red = PAL.red:Lerp(PAL.oak, math.max(0, 0.3 - (t - 1) * 0.03))
	s.cream = t >= 9 and PAL.cream or PAL.cream:Lerp(PAL.oakLight, 0.12 - t * 0.01)
	s.roofMat = t >= 6 and MAT.Slate or MAT.RoofShingles
	if t >= 9 then
		s.roofColor = Color3.fromRGB(66, 72, 84)
	elseif t >= 6 then
		s.roofColor = PAL.slate
	elseif t >= 4 then
		s.roofColor = Color3.fromRGB(100, 70, 54)
	else
		s.roofColor = PAL.shingle
	end
	s.ridgeMat = t >= 9 and MAT.Metal or (t >= 6 and MAT.Metal or MAT.Wood)
	s.ridgeColor = t >= 9 and PAL.copper or (t >= 6 and Color3.fromRGB(84, 88, 94) or PAL.timber)
	s.shutters = t >= 2
	s.upperShutters = t == 7 or t == 8
	-- rows of upper windows on the long walls for tiers 4-8; tiers 9+ get
	-- clerestory ribbons instead, tiers 1-3 a dim hay loft
	s.upperSideWindows = t >= 4 and t <= 8
	s.gableVent = t >= 2
	s.hayDoor = t >= 4
	s.leanTo = t == 4 or t == 5
	s.awning = t >= 6
	s.cupolas = t >= 10 and 3 or (t == 9 and 2 or (t >= 6 and 1 or 0))
	s.xBrace = t >= 6
	s.porch = t >= 9
	s.doorLanterns = t >= 9
	s.flowerBoxes = t >= 9
	s.clerestory = t >= 9
	s.gilded = t == 11
	s.quoins = t >= 9
	s.fence = t <= 3 and "rustic" or (t <= 8 and "timber" or "estate")
	s.posts = W >= 36
	s.stepStones = t >= 6
	s.stoneTrough = t >= 9
	s.secondSideDoor = t >= 8
	s.rafterSp = 5
	s.ww = t <= 3 and 3 or (t <= 8 and 3.4 or 3.6)
	s.wh = t <= 5 and 4 or 4.6
	s.sp = t <= 3 and 9 or (t <= 5 and 11 or (t <= 8 and 13 or 14))
	s.battenSp = t <= 3 and 3.8 or (t <= 5 and 3.6 or (t <= 8 and 4.0 or 5.0))
	s.metal = s.gilded and PAL.gold or PAL.iron
	s.metalMat = s.gilded and MAT.Metal or MAT.CorrodedMetal
	return s
end

---------------------------------------------------------------------------
-- Walls
-- A wall frame is a CFrame whose X runs along the wall, Y up, and whose -Z
-- points outward. The outer face lies on local z = 0; the wall is 1 stud
-- thick (0.55 outer boards + 0.45 inner lining).
---------------------------------------------------------------------------
local WALL_T = 1

local function wallPieces(cf: CFrame, len: number, y0: number, y1: number, ops: { any }, spec: any)
	local xs = { 0, len }
	local live = {}
	for _, o in ops do
		if o.hi > y0 + 0.01 and o.lo < y1 - 0.01 and o.b > 0 and o.a < len then
			table.insert(live, o)
			table.insert(xs, math.clamp(o.a, 0, len))
			table.insert(xs, math.clamp(o.b, 0, len))
		end
	end
	table.sort(xs)
	local function piece(xa: number, xb: number, ya: number, yb: number, battens: boolean)
		local w, h = xb - xa, yb - ya
		if w < 0.02 or h < 0.02 then
			return
		end
		local mx, my = (xa + xb) / 2, (ya + yb) / 2
		blk(V3(w, h, WALL_T), cf * CF(mx, my, WALL_T / 2), spec.mat, vary(spec.outer, 0.035), { name = "Wall" })
		if battens and spec.battens then
			-- vertical battens only on full-height strips (no opening in the strip)
			local bs = S.battenSp
			local p = bs / 2
			while p < len do
				if p > xa + 0.5 and p < xb - 0.5 and p > 1.0 and p < len - 1.0 then
					blk(V3(0.32, h, 0.28), cf * CF(p, my, -0.14), MAT.Wood, vary(spec.outer, 0.07), DECOR)
				end
				p += bs
			end
		end
	end
	for i = 1, #xs - 1 do
		local xa, xb = xs[i], xs[i + 1]
		if xb - xa > 0.02 then
			local mid = (xa + xb) / 2
			local gaps = {}
			for _, o in live do
				if o.a < mid and o.b > mid then
					table.insert(gaps, { math.max(o.lo, y0), math.min(o.hi, y1) })
				end
			end
			table.sort(gaps, function(g1, g2)
				return g1[1] < g2[1]
			end)
			local y = y0
			local clear = #gaps == 0
			for _, g in gaps do
				if g[1] > y + 0.01 then
					-- long openings (clerestory ribbons) still get battens below them
					piece(xa, xb, y, g[1], (xb - xa) >= 6 and (g[1] - y) >= 3)
				end
				y = math.max(y, g[2])
			end
			if y1 > y + 0.01 then
				piece(xa, xb, y, y1, clear)
			end
		end
	end
end

-- Intervals of [0, len] not covered by an opening at height y.
local function solidSpans(len: number, ops: { any }, y: number): { { number } }
	local cuts = {}
	for _, o in ops do
		if o.lo <= y and o.hi >= y then
			table.insert(cuts, { o.a, o.b })
		end
	end
	table.sort(cuts, function(a, b)
		return a[1] < b[1]
	end)
	local spans = {}
	local x = 0
	for _, c in cuts do
		if c[1] > x + 0.05 then
			table.insert(spans, { x, c[1] })
		end
		x = math.max(x, c[2])
	end
	if len > x + 0.05 then
		table.insert(spans, { x, len })
	end
	return spans
end

-- A horizontal trim band along a wall's outer face, broken at openings.
local function band(cf: CFrame, len: number, ops: { any }, y: number, h: number, depth: number, mat: Enum.Material, color: Color3, opt: any?)
	for _, sp in solidSpans(len, ops, y) do
		local w = sp[2] - sp[1]
		if w > 0.1 then
			blk(V3(w, h, depth), cf * CF((sp[1] + sp[2]) / 2, y, -depth / 2 + 0.02), mat, vary(color, 0.04), opt or DECOR)
		end
	end
end

-- Height of the roof profile (left half points) at distance u from the wall face.
local function profileHeight(prof: { { number } }, u: number): number
	for i = 1, #prof - 1 do
		local a, b = prof[i], prof[i + 1]
		if u <= b[1] then
			local f = (u - a[1]) / math.max(b[1] - a[1], 1e-6)
			return a[2] + (b[2] - a[2]) * math.clamp(f, 0, 1)
		end
	end
	return prof[#prof][2]
end

-- Gable-end infill above the eave line E, following the roof profile.
local function gableInfill(cf: CFrame, len: number, E: number, prof: { { number } }, spec: any)
	for i = 1, #prof - 1 do
		local xa, ya, xb, yb = prof[i][1], prof[i][2], prof[i + 1][1], prof[i + 1][2]
		for side = 1, 2 do
			local mirror = side == 2
			local sgn = mirror and -1 or 1
			local cornerX = mirror and (len - xb) or xb
			local hvec = cf:VectorToWorldSpace(V3(-sgn * (xb - xa), 0, 0))
			local vvec = cf:VectorToWorldSpace(V3(0, yb - ya, 0))
			tri(cf:PointToWorldSpace(V3(cornerX, E + ya, WALL_T / 2)), hvec, vvec, WALL_T, spec.mat, vary(spec.outer, 0.035), { name = "Wall" })
			if ya > 0.02 then
				local cx = mirror and (len - (xa + xb) / 2) or (xa + xb) / 2
				blk(V3(xb - xa, ya, WALL_T), cf * CF(cx, E + ya / 2, WALL_T / 2), spec.mat, vary(spec.outer, 0.035), { name = "Wall" })
			end
		end
	end
	if spec.battens then
		local bs = S.battenSp
		local p = bs / 2
		while p < len do
			local u = math.min(p, len - p)
			if u > 1.0 then
				local h = profileHeight(prof, math.max(u - 0.4, 0)) - 0.45
				if h > 0.8 then
					blk(V3(0.32, h, 0.28), cf * CF(p, E + h / 2, -0.14), MAT.Wood, vary(spec.outer, 0.07), DECOR)
				end
			end
			p += bs
		end
	end
end

---------------------------------------------------------------------------
-- Openings: windows, doors
---------------------------------------------------------------------------
local function addWindows(ops: { any }, reserved: { any }, len: number, lo: number, hi: number, ww: number, sp: number, margin: number, info: any)
	local usable = len - 2 * margin
	if usable < ww then
		return
	end
	local n = math.max(1, math.floor(usable / sp) + 1)
	local pad = info.pad or 1
	for k = 0, n - 1 do
		local c = (n == 1) and len / 2 or (margin + usable * k / (n - 1))
		local a, b = c - ww / 2, c + ww / 2
		local clear = true
		for _, r in reserved do
			if a - pad < r[2] and b + pad > r[1] and lo < r[4] and hi > r[3] then
				clear = false
				break
			end
		end
		if clear then
			table.insert(ops, { a = a, b = b, lo = lo, hi = hi, kind = "window", shutters = info.shutters, box = info.box })
			table.insert(reserved, { a - pad, b + pad, lo, hi })
		end
	end
end

local function windowDecor(cf: CFrame, o: any)
	local w, h = o.b - o.a, o.hi - o.lo
	local cx, cy = (o.a + o.b) / 2, (o.lo + o.hi) / 2
	local cream = S.cream
	blk(V3(w, h, 0.18), cf * CF(cx, cy, 0.5), MAT.Glass, PAL.glass, { name = "Window", tr = 0.45, refl = 0.12 })
	blk(V3(0.5, h + 0.5, 0.42), cf * CF(o.a - 0.12, cy, -0.12), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(0.5, h + 0.5, 0.42), cf * CF(o.b + 0.12, cy, -0.12), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(w + 1.3, 0.5, 0.55), cf * CF(cx, o.hi + 0.2, -0.17), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(w + 1.5, 0.32, 0.85), cf * CF(cx, o.lo - 0.1, -0.3), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(0.2, h, 0.3), cf * CF(cx, cy, 0.42), MAT.Wood, cream, DECOR)
	if o.shutters then
		local sw = w / 2 + 0.15
		for side = -1, 1, 2 do
			local x = side < 0 and (o.a - 0.45 - sw / 2) or (o.b + 0.45 + sw / 2)
			blk(V3(sw, h + 0.3, 0.18), cf * CF(x, cy, -0.12), MAT.WoodPlanks, vary(PAL.shutter, 0.05), DECOR)
		end
	end
	if o.box then
		local bz = -0.55
		blk(V3(w + 0.8, 0.75, 0.8), cf * CF(cx, o.lo - 0.7, bz), MAT.WoodPlanks, vary(PAL.timber, 0.05), DECOR)
		blk(V3(w + 0.55, 0.35, 0.6), cf * CF(cx, o.lo - 0.22, bz), MAT.LeafyGrass, vary(PAL.leaf, 0.06), DECOR)
		for f = 0, 2 do
			local fx = o.a - 0.1 + (w + 0.2) * (f + 0.5) / 3
			ball(cf:PointToWorldSpace(V3(fx, o.lo + 0.05, bz + (R:NextNumber() - 0.5) * 0.3)), 0.45, MAT.SmoothPlastic, FLOWER_COLORS[R:NextInteger(1, #FLOWER_COLORS)], DECOR)
		end
	end
end

-- Long clerestory band of glass with closely spaced mullions.
local function ribbonDecor(cf: CFrame, o: any)
	local w, h = o.b - o.a, o.hi - o.lo
	local cx, cy = (o.a + o.b) / 2, (o.lo + o.hi) / 2
	blk(V3(w, h, 0.18), cf * CF(cx, cy, 0.5), MAT.Glass, PAL.glass, { name = "Window", tr = 0.45, refl = 0.12 })
	blk(V3(w + 1.0, 0.45, 0.5), cf * CF(cx, o.hi + 0.18, -0.15), MAT.Wood, vary(S.cream, 0.03), DECOR)
	blk(V3(w + 1.2, 0.32, 0.75), cf * CF(cx, o.lo - 0.1, -0.25), MAT.Wood, vary(S.cream, 0.03), DECOR)
	local n = math.max(2, math.floor(w / 8))
	for i = 0, n do
		local x = o.a + w * i / n
		blk(V3(0.32, h, 0.4), cf * CF(x, cy, 0.1), MAT.Wood, vary(S.cream, 0.03), DECOR)
	end
end

-- One door leaf in a wall frame: board panel, painted frame, Z or X braces.
local function doorLeaf(lcf: CFrame, lw: number, lh: number, xbrace: boolean)
	local cream = S.cream
	blk(V3(lw, lh, 0.35), lcf, MAT.WoodPlanks, vary(S.red, 0.05), { name = "Door" })
	local fz = -0.24
	blk(V3(0.55, lh, 0.14), lcf * CF(-(lw / 2 - 0.275), 0, fz), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(0.55, lh, 0.14), lcf * CF(lw / 2 - 0.275, 0, fz), MAT.Wood, vary(cream, 0.03), DECOR)
	local iw = lw - 1.1
	blk(V3(iw, 0.55, 0.14), lcf * CF(0, lh / 2 - 0.275, fz), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(iw, 0.55, 0.14), lcf * CF(0, -(lh / 2 - 0.275), fz), MAT.Wood, vary(cream, 0.03), DECOR)
	-- X brace across the whole leaf, or a mid rail with Z braces
	local halves = 1
	if lh > 11.5 and not xbrace then
		blk(V3(iw, 0.5, 0.14), lcf * CF(0, 0, fz), MAT.Wood, vary(cream, 0.03), DECOR)
		halves = 2
	end
	local ih = (lh - 1.1 - (halves - 1) * 0.5) / halves
	local outward = lcf.LookVector
	for hIdx = 1, halves do
		local cy = halves == 1 and 0 or (hIdx == 1 and -(ih / 2 + 0.25) or (ih / 2 + 0.25))
		local d = V3(iw, ih, 0)
		local len = d.Magnitude - 0.35
		local center = lcf:PointToWorldSpace(V3(0, cy, fz))
		local diagA = lcf:VectorToWorldSpace(d.Unit)
		slab(center, diagA, outward, V3(len, 0.14, 0.5), MAT.Wood, vary(cream, 0.03), DECOR)
		if xbrace then
			local diagB = lcf:VectorToWorldSpace(V3(-iw, ih, 0).Unit)
			slab(center, diagB, outward, V3(len, 0.13, 0.48), MAT.Wood, vary(cream, 0.03), DECOR)
		end
	end
end

-- Hangers and a strap of iron along the top of a sliding leaf.
local function leafHangers(cf: CFrame, cx: number, lw: number, topY: number)
	for side = -1, 1, 2 do
		blk(V3(0.28, 0.9, 0.12), cf * CF(cx + side * (lw / 2 - 0.8), topY + 0.3, -0.75), MAT.Metal, S.metal, DECOR)
	end
end

-- Big double sliding doors, slid fully open on an exterior track.
local function bigDoorDecor(cf: CFrame, o: any)
	local w, h = o.b - o.a, o.hi
	local cx = (o.a + o.b) / 2
	local cream = S.cream
	blk(V3(0.7, h + 0.7, 0.5), cf * CF(o.a - 0.2, (h + 0.7) / 2, -0.15), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(0.7, h + 0.7, 0.5), cf * CF(o.b + 0.2, (h + 0.7) / 2, -0.15), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(w + 1.8, 0.9, 0.6), cf * CF(cx, h + 0.45, -0.2), MAT.Wood, vary(cream, 0.03), DECOR)
	local lw = w / 2 + 0.25
	local lh = h + 0.2
	local leftC = o.a - lw / 2 - 0.15
	local rightC = o.b + lw / 2 + 0.15
	doorLeaf(cf * CF(leftC, lh / 2 + 0.05, -0.55), lw, lh, S.xBrace)
	doorLeaf(cf * CF(rightC, lh / 2 + 0.05, -0.55), lw, lh, S.xBrace)
	blk(V3(w * 2 + 1.4, 0.32, 0.26), cf * CF(cx, lh + 0.85, -0.6), MAT.Metal, S.metal, DECOR)
	if S.t >= 3 then
		leafHangers(cf, leftC, lw, lh + 0.05)
		leafHangers(cf, rightC, lw, lh + 0.05)
	end
end

-- A single sliding door slid open toward the wall's low X side.
local function smallDoorDecor(cf: CFrame, o: any)
	local w, h = o.b - o.a, o.hi
	local cx = (o.a + o.b) / 2
	local cream = S.cream
	blk(V3(0.6, h + 0.6, 0.45), cf * CF(o.a - 0.15, (h + 0.6) / 2, -0.13), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(0.6, h + 0.6, 0.45), cf * CF(o.b + 0.15, (h + 0.6) / 2, -0.13), MAT.Wood, vary(cream, 0.03), DECOR)
	blk(V3(w + 1.4, 0.7, 0.55), cf * CF(cx, h + 0.35, -0.18), MAT.Wood, vary(cream, 0.03), DECOR)
	local lw = w + 0.4
	local lh = h + 0.2
	local lc = o.a - lw / 2 - 0.15
	doorLeaf(cf * CF(lc, lh / 2 + 0.05, -0.55), lw, lh, S.xBrace)
	blk(V3(w * 2 + 1.2, 0.3, 0.24), cf * CF(o.a - lw / 2 + w / 2, lh + 0.75, -0.6), MAT.Metal, S.metal, DECOR)
	leafHangers(cf, lc, lw, lh + 0.05)
end

-- Wall-mounted lantern with an iron bracket and a warm light.
local function wallLantern(cf: CFrame, x: number, y: number, rangeStuds: number)
	local metal = S.gilded and PAL.gold or PAL.iron
	local mat = S.gilded and MAT.Metal or MAT.Metal
	blk(V3(0.5, 0.9, 0.18), cf * CF(x, y + 0.75, -0.09), mat, metal, DECOR)
	blk(V3(0.16, 0.16, 0.8), cf * CF(x, y + 1.05, -0.5), mat, metal, DECOR)
	blk(V3(0.75, 0.22, 0.75), cf * CF(x, y + 0.62, -0.62), mat, metal, DECOR)
	blk(V3(0.6, 0.85, 0.6), cf * CF(x, y + 0.1, -0.62), MAT.Glass, Color3.fromRGB(255, 226, 170), { decor = true, tr = 0.35 })
	blk(V3(0.7, 0.18, 0.7), cf * CF(x, y - 0.4, -0.62), mat, metal, DECOR)
	local bulb = ball(cf:PointToWorldSpace(V3(x, y + 0.1, -0.62)), 0.3, MAT.Neon, PAL.lamp, DECOR)
	Build.light(bulb, "Point", { Range = rangeStuds, Brightness = 1.3, Color = PAL.lamp, Shadows = false })
end

-- Lantern hanging on a chain from `top` (world point on a beam underside).
local function hangingLantern(top: Vector3, chain: number)
	local metal = S.gilded and PAL.gold or PAL.iron
	blk(V3(0.12, chain, 0.12), CF(top - V3(0, chain / 2, 0)), MAT.Metal, PAL.iron, DECOR)
	local c = top - V3(0, chain + 0.6, 0)
	blk(V3(0.95, 0.25, 0.95), CF(c + V3(0, 0.58, 0)), MAT.Metal, metal, DECOR)
	blk(V3(0.75, 0.95, 0.75), CF(c), MAT.Glass, Color3.fromRGB(255, 226, 170), { decor = true, tr = 0.35 })
	blk(V3(0.85, 0.2, 0.85), CF(c - V3(0, 0.55, 0)), MAT.Metal, metal, DECOR)
	local bulb = ball(c, 0.34, MAT.Neon, PAL.lamp, DECOR)
	Build.light(bulb, "Point", { Range = 18, Brightness = 1.5, Color = PAL.lamp, Shadows = false })
end

---------------------------------------------------------------------------
-- Roof
-- prof: left-half profile points {u, v} measured from the outer wall face at
-- the eave (u = 0, v = 0) to the ridge (u = W/2, v = R).
---------------------------------------------------------------------------
local ROOF_T = 0.8
local OH_Z = 1.1

local function roof(prof: { { number } })
	local x0, x1, E, D = K.x0, K.x1, K.E, K.D
	local zLen = D + 2 * OH_Z
	local roofColor = S.roofColor
	local lastN = {}
	local kneeNormals = {}
	for i = 1, #prof - 1 do
		local ua, va, ub, vb = prof[i][1], prof[i][2], prof[i + 1][1], prof[i + 1][2]
		for side = -1, 1, 2 do
			local pa = V3(side < 0 and (x0 + ua) or (x1 - ua), E + va, 0)
			local pb = V3(side < 0 and (x0 + ub) or (x1 - ub), E + vb, 0)
			local dir = (pb - pa).Unit
			local n = side < 0 and V3(-dir.Y, dir.X, 0) or V3(dir.Y, -dir.X, 0)
			local pa0 = pa
			local ohLen = 0
			if i == 1 then
				ohLen = math.max(0.3, (1.25 - math.abs(n.X) * (ROOF_T + 0.5)) / math.max(math.abs(dir.X), 0.2))
				pa = pa - dir * ohLen
			end
			local len = (pb - pa).Magnitude
			-- Sheathing (collidable, clickable)
			slab((pa + pb) / 2 + n * (ROOF_T / 2), dir, n, V3(len, ROOF_T, zLen), S.roofMat, vary(roofColor, 0.04), { name = "Roof" })
			-- Interior boarding under the rafters
			local len0 = (pb - pa0).Magnitude
			slab((pa0 + pb) / 2 - n * 0.08, dir, n, V3(len0, 0.14, D - 1.6), MAT.WoodPlanks, vary(PAL.oak, 0.05), DECOR)
			-- Stepped shingle / slate rows, each slightly tilted and tinted
			local rows = math.max(2, math.floor(len / (S.t >= 9 and 2.5 or 2.1)))
			local sp = len / rows
			local a = rad(3.5)
			local ca, sa = math.cos(a), math.sin(a)
			local rowDir = dir * ca - n * sa
			local rowN = n * ca + dir * sa
			for k = 0, rows - 1 do
				local sLow = k * sp - (k == 0 and 0.15 or 0)
				local rowW = sp + 0.5
				local lowEdge = pa + dir * sLow + n * (ROOF_T + 0.1 + rowW * sa)
				slab(lowEdge + rowDir * (rowW / 2), rowDir, rowN, V3(rowW, 0.2, zLen + 0.1), S.roofMat, vary(roofColor, 0.075), DECOR)
			end
			-- Rake boards on both gable ends
			for zE = -1, 1, 2 do
				slab((pa + pb) / 2 + n * (ROOF_T / 2 + 0.05) + V3(0, 0, zE * (D / 2 + OH_Z + 0.15)), dir, n, V3(len, ROOF_T + 0.55, 0.3), MAT.Wood, vary(S.cream, 0.03), DECOR)
			end
			if i == 1 and not S.gambrel then
				-- Eave fascia and rafter tails
				slab(pa + dir * 0.15 + n * (ROOF_T / 2 - 0.05), dir, n, V3(0.3, ROOF_T + 0.6, zLen + 0.2), MAT.Wood, vary(S.cream, 0.03), DECOR)
				local z = -D / 2 + 1.2
				while z <= D / 2 - 1.2 do
					slab((pa + pa0) / 2 - n * 0.36 + V3(0, 0, z), dir, n, V3(ohLen + 0.3, 0.65, 0.45), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
					z += S.rafterSp
				end
				-- Wall plate along the top of the side wall
				blk(V3(1.1, 0.9, D - 0.2), CF(side < 0 and (x0 + 0.55) or (x1 - 0.55), E + 0.2, 0), MAT.Wood, vary(PAL.timber, 0.04), DECOR)
			end
			if i < #prof - 1 then
				kneeNormals[side] = { pb, n }
			elseif i > 1 and kneeNormals[side] then
				local kp, n1 = kneeNormals[side][1], kneeNormals[side][2]
				local nAvg = (n1 + n).Unit
				local tdir = V3(nAvg.Y, -nAvg.X, 0) * (side < 0 and -1 or 1)
				slab(kp + nAvg * (ROOF_T + 0.12), tdir, nAvg, V3(1.3, 0.5, zLen + 0.15), S.ridgeMat, vary(S.ridgeColor, 0.03), DECOR)
			end
			if i == #prof - 1 then
				lastN[side] = { pb, n, dir }
			end
		end
	end
	-- Ridge: boards on each side + capping roll
	local ridgeY = E + prof[#prof][2]
	for side = -1, 1, 2 do
		local info = lastN[side]
		if info then
			local pb, n, dir = info[1], info[2], info[3]
			slab(pb - dir * 0.6 + n * (ROOF_T + 0.15), dir, n, V3(1.4, 0.3, zLen + 0.15), S.ridgeMat, vary(S.ridgeColor, 0.03), DECOR)
		end
	end
	local topN = lastN[-1][2]
	blk(V3(0.7, 0.7, zLen + 0.25), CF(K.bx, ridgeY + topN.Y * ROOF_T + 0.15, 0), S.ridgeMat, vary(S.ridgeColor, 0.03), { name = "Roof" })
end

---------------------------------------------------------------------------
-- Cupola and weathervane
---------------------------------------------------------------------------
local function weathervane(base: Vector3)
	local gilded = S.gilded
	local mat = MAT.Metal
	local col = gilded and PAL.gold or PAL.iron
	local refl = gilded and 0.25 or nil
	local o = { decor = true, refl = refl }
	cyl(CF(base + V3(0, 1.9, 0)), 3.8, 0.16, mat, col, o)
	ball(base + V3(0, 1.0, 0), 0.55, mat, col, o)
	blk(V3(2.6, 0.1, 0.1), CF(base + V3(0, 1.8, 0)), mat, col, o)
	blk(V3(0.1, 0.1, 2.6), CF(base + V3(0, 1.8, 0)), mat, col, o)
	local ay = base + V3(0, 2.9, 0)
	blk(V3(3.2, 0.12, 0.12), CF(ay), mat, col, o)
	blk(V3(0.5, 0.5, 0.08), CF(ay + V3(1.65, 0, 0)) * CFrame.Angles(0, 0, rad(45)), mat, col, o)
	blk(V3(0.8, 0.6, 0.07), CF(ay + V3(-1.45, 0.05, 0)) * CFrame.Angles(0, 0, rad(-12)), mat, col, o)
	-- rooster
	local ry = base + V3(0, 3.55, 0)
	ball(ry, 0.95, mat, col, o)
	ball(ry + V3(0.5, 0.48, 0), 0.5, mat, col, o)
	blk(V3(0.32, 1.1, 0.08), CF(ry + V3(-0.55, 0.35, 0)) * CFrame.Angles(0, 0, rad(25)), mat, col, o)
	blk(V3(0.3, 0.22, 0.07), CF(ry + V3(0.52, 0.82, 0)), MAT.Metal, gilded and PAL.gold or Color3.fromRGB(150, 48, 40), o)
end

local function cupola(cx: number, cz: number, cw: number, ridgeY: number, tanU: number, grand: boolean)
	local red = S.red
	local cream = S.cream
	local sink = cw / 2 * tanU + ROOF_T + 0.4
	local visible = cw * 0.85
	local hb = sink + visible
	local yb = ridgeY - sink + 0.6
	local top = yb + hb
	blk(V3(cw, hb, cw), CF(cx, yb + hb / 2, cz), MAT.WoodPlanks, vary(red, 0.04), { name = "Cupola" })
	-- louvred vents on each side
	local vy = top - visible / 2 - 0.1
	local vh = visible * 0.62
	for f = 1, 4 do
		local ang = (f - 1) * math.pi / 2
		local fcf = CF(cx, vy, cz) * CFrame.Angles(0, ang, 0) * CF(0, 0, -cw / 2)
		blk(V3(cw * 0.62, vh, 0.12), fcf * CF(0, 0, -0.04), MAT.Wood, vary(PAL.timber, 0.04), DECOR)
		blk(V3(cw * 0.62, 0.16, 0.3), fcf * CF(0, 0, -0.1) * CFrame.Angles(rad(-20), 0, 0), MAT.Wood, vary(cream, 0.03), DECOR)
	end
	-- corner boards
	for _, s in (grand and cw > 4.2) and { { -1, -1 }, { 1, -1 }, { -1, 1 }, { 1, 1 } } or {} do
		blk(V3(0.4, visible + 0.2, 0.4), CF(cx + s[1] * (cw / 2 - 0.1), top - visible / 2, cz + s[2] * (cw / 2 - 0.1)), MAT.Wood, vary(cream, 0.03), DECOR)
	end
	-- cornice
	blk(V3(cw + 0.8, 0.4, cw + 0.8), CF(cx, top + 0.2, cz), MAT.Wood, vary(cream, 0.03), DECOR)
	-- gable cap: two wedges back to back running along Z
	local rr = cw * 0.55
	local half = cw / 2 + 0.55
	local capMat = grand and MAT.Metal or S.roofMat
	local capCol = grand and PAL.copper or S.roofColor
	local yc = top + 0.4
	local depth = cw + 1.1
	tri(V3(cx, yc, cz), V3(-half, 0, 0), V3(0, rr, 0), depth, capMat, vary(capCol, 0.03), DECOR)
	tri(V3(cx, yc, cz), V3(half, 0, 0), V3(0, rr, 0), depth, capMat, vary(capCol, 0.03), DECOR)
	blk(V3(0.35, 0.35, depth + 0.1), CF(cx, yc + rr, cz), MAT.Metal, S.gilded and PAL.gold or vary(capCol, 0.03), DECOR)
	return V3(cx, yc + rr, cz)
end

---------------------------------------------------------------------------
-- Fences (pen)
---------------------------------------------------------------------------
local function fenceRails(a: Vector3, b: Vector3, style: string)
	local ys
	local col
	if style == "rustic" then
		ys = { 1.6, 3.3 }
		col = PAL.oak
	elseif style == "timber" then
		ys = { 1.3, 2.6, 3.9 }
		col = S.t >= 6 and S.cream or PAL.oakLight
	else
		ys = { 1.3, 2.6, 3.9 }
		col = S.cream
	end
	for _, y in ys do
		bar(V3(a.X, y, a.Z), V3(b.X, y, b.Z), 0.32, 0.55, MAT.Wood, vary(col, 0.05), { name = "Fence" })
	end
end

local function fencePost(p: Vector3, style: string, pillar: boolean)
	if style == "rustic" then
		local cf = CF(p.X, 2.2, p.Z) * CFrame.Angles(jitter(2.5), 0, jitter(2.5))
		cyl(cf, 4.4, 0.8, MAT.Wood, vary(PAL.timber:Lerp(PAL.oak, 0.5), 0.07), { name = "Fence" })
	elseif style == "timber" or not pillar then
		local col = (S.t >= 6) and S.cream or PAL.oak
		local h = 4.8
		blk(V3(0.8, h, 0.8), CF(p.X, h / 2, p.Z) * CFrame.Angles(0, jitter(2), 0), MAT.Wood, vary(col, 0.05), { name = "Fence" })
		blk(V3(1.0, 0.25, 1.0), CF(p.X, h + 0.12, p.Z), MAT.Wood, vary(col, 0.04), DECOR)
	else
		blk(V3(1.8, 5.6, 1.8), CF(p.X, 2.8, p.Z), MAT.Cobblestone, vary(PAL.stone, 0.05), { name = "Fence" })
		blk(V3(2.2, 0.45, 2.2), CF(p.X, 5.82, p.Z), MAT.Limestone, vary(PAL.limestone, 0.04), DECOR)
		ball(V3(p.X, 6.45, p.Z), 0.8, MAT.Metal, S.metal, { decor = true, refl = S.gilded and 0.25 or nil })
	end
end

-- Straight run of posts and continuous rails from a to b (Y ignored).
local function fenceRun(a: Vector3, b: Vector3, style: string, skipStart: boolean, skipEnd: boolean, pillarEnds: boolean)
	local len = (b - a).Magnitude
	local n = math.max(1, math.floor(len / (style == "rustic" and 7 or (style == "timber" and 8 or 10)) + 0.5))
	for i = 0, n do
		if not ((i == 0 and skipStart) or (i == n and skipEnd)) then
			local p = a:Lerp(b, i / n)
			fencePost(p, style, pillarEnds and (i == 0 or i == n))
		end
	end
	fenceRails(a, b, style)
end

local function gate(hinge: Vector3, width: number, style: string)
	local col = style == "rustic" and PAL.oak or ((S.t >= 6) and S.cream or PAL.oakLight)
	local lcf = CF(hinge.X, 0, hinge.Z) * CFrame.Angles(0, rad(-72), 0)
	local h = style == "rustic" and 3.8 or 4.2
	blk(V3(0.4, h, 0.4), lcf * CF(0.35, h / 2 + 0.3, 0), MAT.Wood, vary(col, 0.04), { name = "Gate" })
	blk(V3(0.4, h, 0.4), lcf * CF(width - 0.35, h / 2 + 0.3, 0), MAT.Wood, vary(col, 0.04), { name = "Gate" })
	for _, y in { 0.9, 2.4, h } do
		blk(V3(width - 0.4, 0.4, 0.3), lcf * CF(width / 2, y, 0), MAT.Wood, vary(col, 0.04), { name = "Gate" })
	end
	local d = V3(width - 1.0, h - 0.9, 0)
	local c = lcf:PointToWorldSpace(V3(width / 2, (0.9 + h) / 2, 0))
	slab(c, lcf:VectorToWorldSpace(d.Unit), lcf:VectorToWorldSpace(V3(0, 0, 1)), V3(d.Magnitude, 0.25, 0.35), MAT.Wood, vary(col, 0.04), DECOR)
	if S.t >= 6 then
		for _, y in { 0.9, h } do
			blk(V3(1.1, 0.18, 0.36), lcf * CF(0.75, y, 0), MAT.Metal, S.metal, DECOR)
		end
	end
end

---------------------------------------------------------------------------
-- Pen furniture
---------------------------------------------------------------------------
local function trough(pos: Vector3)
	local L, Wd, H = 5.2, 2.2, 1.9
	local stone = S.stoneTrough
	local mat = stone and MAT.Granite or MAT.WoodPlanks
	local col = stone and PAL.stone or PAL.oak
	blk(V3(Wd, H - 0.55, L), CF(pos + V3(0, (H - 0.55) / 2 + 0.25, 0)), mat, vary(col, 0.05), { name = "Trough" })
	local rimY = H - 0.27
	blk(V3(0.35, 0.55, L), CF(pos + V3(-Wd / 2 + 0.175, rimY, 0)), mat, vary(col, 0.05), DECOR)
	blk(V3(0.35, 0.55, L), CF(pos + V3(Wd / 2 - 0.175, rimY, 0)), mat, vary(col, 0.05), DECOR)
	blk(V3(Wd - 0.7, 0.55, 0.35), CF(pos + V3(0, rimY, -L / 2 + 0.175)), mat, vary(col, 0.05), DECOR)
	blk(V3(Wd - 0.7, 0.55, 0.35), CF(pos + V3(0, rimY, L / 2 - 0.175)), mat, vary(col, 0.05), DECOR)
	blk(V3(Wd - 0.7, 0.1, L - 0.7), CF(pos + V3(0, H - 0.3, 0)), MAT.Glass, PAL.water, { decor = true, tr = 0.25, refl = 0.2 })
	if stone then
		blk(V3(Wd + 0.3, 0.3, L + 0.3), CF(pos + V3(0, 0.15, 0)), MAT.Slate, vary(PAL.slate, 0.05), DECOR)
	else
		for s = -1, 1, 2 do
			blk(V3(Wd + 0.4, 0.4, 0.5), CF(pos + V3(0, 0.2, s * (L / 2 - 0.6))), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
		end
		for s = -1, 1, 2 do
			blk(V3(Wd + 0.1, 0.16, 0.18), CF(pos + V3(0, H - 0.7, s * (L / 2 - 1.2))), MAT.Metal, PAL.iron, DECOR)
		end
	end
	blk(V3(4.2, 0.08, 7.0), CF(pos + V3(-0.4, 0.33, 0.2)) * CFrame.Angles(0, jitter(8), 0), MAT.Mud, vary(PAL.mud, 0.05), DECOR)
end

local function hayFeeder(pos: Vector3)
	local w, d, h = 3.0, 4.2, 3.6
	local wood = PAL.timber:Lerp(PAL.oak, 0.4)
	for _, s in { { -1, -1 }, { 1, -1 }, { -1, 1 }, { 1, 1 } } do
		blk(V3(0.45, h, 0.45), CF(pos + V3(s[1] * w / 2, h / 2, s[2] * d / 2)), MAT.Wood, vary(wood, 0.05), { name = "Feeder" })
	end
	for s = -1, 1, 2 do
		blk(V3(0.3, 0.35, d + 0.4), CF(pos + V3(s * w / 2, h - 0.2, 0)), MAT.Wood, vary(wood, 0.05), DECOR)
		-- slatted V-rack sides
		local c = pos + V3(s * w * 0.28, h * 0.62, 0)
		local dir = V3(-s * 0.45, 1, 0).Unit
		local nrm = V3(dir.Y, -dir.X, 0) * s
		slab(c, dir, nrm, V3(2.2, 0.18, d - 0.2), MAT.WoodPlanks, vary(wood, 0.05), DECOR)
	end
	blk(V3(w - 0.4, 0.4, d - 0.2), CF(pos + V3(0, 0.6, 0)), MAT.WoodPlanks, vary(wood, 0.05), DECOR)
	blk(V3(w - 0.6, 1.3, d - 0.6), CF(pos + V3(0, 1.4, 0)) * CFrame.Angles(0, 0, jitter(3)), MAT.Grass, vary(PAL.straw, 0.06), DECOR)
	if S.t >= 4 then
		-- little shed roof over the rack
		local dir = V3(1, -0.35, 0).Unit
		slab(pos + V3(0, h + 0.55, 0), dir, V3(-dir.Y, dir.X, 0), V3(w + 1.4, 0.3, d + 1.0), S.roofMat, vary(S.roofColor, 0.05), DECOR)
	end
	-- a spare bale with twine bands
	local bp = pos + V3(-w / 2 - 1.8, 0.75, -d / 2 + 0.6)
	local bcf = CF(bp) * CFrame.Angles(0, jitter(12), 0)
	blk(V3(2.2, 1.4, 1.5), bcf, MAT.Grass, vary(PAL.straw, 0.06), { name = "HayBale" })
	blk(V3(0.12, 1.45, 1.55), bcf * CF(-0.5, 0, 0), MAT.Fabric, PAL.timber, DECOR)
	blk(V3(0.12, 1.45, 1.55), bcf * CF(0.5, 0, 0), MAT.Fabric, PAL.timber, DECOR)
	blk(V3(1.6, 0.3, 1.2), CF(pos + V3(w / 2 + 0.6, 0.38, d / 2 - 0.2)) * CFrame.Angles(0, jitter(30), jitter(5)), MAT.Grass, vary(PAL.straw, 0.08), DECOR)
end

-- Open shelter roof off the barn's pen wall: lean-to (tiers 4-5) or awning (6+).
local function penShelter(z0: number, z1: number, depth: number, yHigh: number, drop: number)
	local x1 = K.x1
	local yLow = yHigh - drop
	local xo = x1 + depth
	local zc, zl = (z0 + z1) / 2, z1 - z0
	local timber = PAL.timber
	blk(V3(0.6, 0.8, zl + 0.6), CF(x1 + 0.3, yHigh - 0.55, zc), MAT.Wood, vary(timber, 0.04), DECOR)
	local n = math.max(1, math.floor(zl / 12 + 0.5))
	local postTop = yLow - 0.9
	for i = 0, n do
		local z = z0 + zl * i / n
		local px = xo - 0.5
		if S.t >= 9 then
			blk(V3(1.5, 1.6, 1.5), CF(px, 0.8, z), MAT.Cobblestone, vary(PAL.stone, 0.05), { name = "ShelterPost" })
			blk(V3(0.9, postTop - 1.6, 0.9), CF(px, 1.6 + (postTop - 1.6) / 2, z), MAT.Wood, vary(timber, 0.05), { name = "ShelterPost" })
		else
			blk(V3(0.9, postTop, 0.9), CF(px, postTop / 2, z) * CFrame.Angles(0, jitter(2), 0), MAT.Wood, vary(timber, 0.05), { name = "ShelterPost" })
			blk(V3(1.4, 0.4, 1.4), CF(px, 0.2, z), MAT.Cobblestone, vary(PAL.stone, 0.05), DECOR)
		end
		-- knee braces to the beam
		for s = -1, 1, 2 do
			if (i == 0 and s > 0) or (i == n and s < 0) or (i > 0 and i < n and s > 0) then
				bar(V3(px, postTop - 2.2, z), V3(px, postTop - 0.3, z + s * 1.9), 0.35, 0.35, MAT.Wood, vary(timber, 0.05), DECOR)
			end
		end
	end
	blk(V3(0.9, 0.9, zl + 1.0), CF(xo - 0.5, postTop + 0.45, zc), MAT.Wood, vary(timber, 0.04), DECOR)
	-- roof
	local pa = V3(x1, yHigh, 0)
	local pb = V3(xo + 0.6, yLow - 0.2, 0)
	local dir = (pb - pa).Unit
	local nrm = V3(-dir.Y, dir.X, 0)
	local len = (pb - pa).Magnitude
	local rl = zl + 1.6
	local rs = slab(V3(0, 0, zc) + (pa + pb) / 2 + nrm * 0.25, dir, nrm, V3(len, 0.5, rl), S.roofMat, vary(S.roofColor, 0.04), { name = "ShelterRoof", query = false })
	rs.CastShadow = true
	slab(V3(0, 0, zc) + (pa + pb) / 2 - nrm * 0.06, dir, nrm, V3(len - 0.4, 0.12, rl - 0.4), MAT.WoodPlanks, vary(PAL.oak, 0.05), DECOR)
	local rows = math.max(2, math.floor(len / 1.75))
	local sp = len / rows
	local a = rad(3.5)
	local up = -dir
	local ca, sa = math.cos(a), math.sin(a)
	local rowDir = up * ca - nrm * sa
	local rowN = nrm * ca + up * sa
	-- rows laid from the low (outer) edge upward toward the wall
	for k = 0, rows - 1 do
		local rowW = sp + 0.45
		local lowEdge = pb + up * (k * sp - (k == 0 and 0.1 or 0)) + nrm * (0.5 + 0.08 + rowW * sa)
		slab(V3(0, 0, zc) + lowEdge + rowDir * (rowW / 2), rowDir, rowN, V3(rowW, 0.18, rl + 0.05), S.roofMat, vary(S.roofColor, 0.075), DECOR)
	end
	slab(V3(0, 0, zc) + pb + nrm * 0.15, dir, nrm, V3(0.3, 0.9, rl + 0.1), MAT.Wood, vary(S.cream, 0.03), DECOR)
end

---------------------------------------------------------------------------
-- Main build
---------------------------------------------------------------------------
function Barn.build(model: Model, tier: any, rng: Random)
	M = model
	R = rng
	local t = tier.tier
	local W, D, G, U, P = tier.width, tier.depth, tier.groundHeight, tier.upperHeight, tier.penDepth
	local F = W + P
	local x0 = -F / 2
	local x1 = x0 + W
	local bx = x0 + W / 2
	local E = G + U
	local yF = 0.4 -- ground deck top
	S = makeStyle(t, W)
	K = { W = W, D = D, G = G, U = U, P = P, F = F, x0 = x0, x1 = x1, bx = bx, E = E }

	local xi0, xi1 = x0 + WALL_T, x1 - WALL_T
	local zi0, zi1 = -D / 2 + WALL_T, D / 2 - WALL_T
	local iw, id = xi1 - xi0, zi1 - zi0

	-- Roof profile
	local prof
	local tanU
	if S.gambrel then
		prof = { { 0, 0 }, { W * 0.15, W * 0.30 }, { W / 2, W * 0.45 } }
		tanU = (W * 0.15) / (W * 0.35)
	else
		prof = { { 0, 0 }, { W / 2, W * 0.42 } }
		tanU = (W * 0.42) / (W / 2)
	end
	local Rh = prof[#prof][2]
	local ridgeY = E + Rh

	-- Wall frames (local X along the wall, -Z outward, outer face on z = 0)
	local frames = {
		front = CF(x0, 0, -D / 2),
		back = CF(x1, 0, D / 2) * CFrame.Angles(0, math.pi, 0),
		left = CF(x0, 0, D / 2) * CFrame.Angles(0, math.pi / 2, 0),
		right = CF(x1, 0, -D / 2) * CFrame.Angles(0, -math.pi / 2, 0),
	}
	local lens = { front = W, back = W, left = D, right = D }
	local ops = { front = {}, back = {}, left = {}, right = {} }
	local reserved = { front = {}, back = {}, left = {}, right = {} }

	local dw = math.clamp(math.floor(W * 0.34 + 0.5), 9, 16)
	local dh = G - 3
	local lowLo = 4.2
	local lowHi = lowLo + S.wh
	local upLo = G + 2
	local upHi = G + 2 + math.min(U - 4.5, S.wh + 1)
	local ww = S.ww
	local shPad = S.shutters and (ww / 2 + 1.2) or 1

	-- FRONT ---------------------------------------------------------------
	local pw, pd = 0, 0
	local frontDoorCenter
	if S.porch then
		pw = dw * 2 + 3
		pd = 5
		local a, b = W / 2 - pw / 2, W / 2 + pw / 2
		table.insert(ops.front, { a = a, b = b, lo = 0, hi = G - 1.2, kind = "bay" })
		table.insert(reserved.front, { a - 2.5, b + 2.5, 0, G })
		frontDoorCenter = V3(bx, yF, -D / 2 + pd)
	else
		table.insert(ops.front, { a = W / 2 - dw / 2, b = W / 2 + dw / 2, lo = 0, hi = dh, kind = "bigdoor" })
		table.insert(reserved.front, { W / 2 - dw - 0.8, W / 2 + dw + 0.8, 0, G })
		frontDoorCenter = V3(bx, yF, -D / 2)
	end
	local hayW = math.clamp(W * 0.2, 5, 9)
	local hayLo = S.porch and G + 4 or G + 1.5
	local hayHi = E - 1.4
	if S.hayDoor then
		table.insert(reserved.front, { W / 2 - hayW / 2 - 1.2, W / 2 + hayW / 2 + 1.2, G, E })
	else
		local lw = 4
		table.insert(ops.front, { a = W / 2 - lw / 2, b = W / 2 + lw / 2, lo = G + 1.5, hi = E - 2, kind = "window", shutters = S.shutters })
		table.insert(reserved.front, { W / 2 - lw / 2 - shPad, W / 2 + lw / 2 + shPad, G, E })
	end
	addWindows(ops.front, reserved.front, W, lowLo, lowHi, ww, S.sp, 3.5, { shutters = S.shutters, box = S.flowerBoxes, pad = shPad })
	if t >= 6 then
		addWindows(ops.front, reserved.front, W, upLo, upHi, ww, S.sp * 0.75, 4, { shutters = S.upperShutters, pad = S.upperShutters and shPad or 1 })
	end

	-- BACK ----------------------------------------------------------------
	local bw = t <= 5 and 6 or (t <= 8 and 7 or 8)
	local bh = t <= 5 and 9 or (t <= 8 and 10 or 11)
	do
		local a, b = W / 2 - bw / 2, W / 2 + bw / 2
		table.insert(ops.back, { a = a, b = b, lo = 0, hi = bh, kind = "door" })
		table.insert(reserved.back, { a - bw - 1.2, b + 1, 0, bh + 1.5 })
		addWindows(ops.back, reserved.back, W, lowLo, lowHi, ww, S.sp, 3.5, { shutters = S.shutters, box = S.flowerBoxes, pad = shPad })
		local cw = t >= 6 and 4 or 3.5
		table.insert(ops.back, { a = W / 2 - cw / 2, b = W / 2 + cw / 2, lo = upLo, hi = upHi + 0.5, kind = "window", shutters = S.upperShutters })
		table.insert(reserved.back, { W / 2 - cw / 2 - 1.5, W / 2 + cw / 2 + 1.5, G, E })
		if t >= 4 then
			addWindows(ops.back, reserved.back, W, upLo, upHi, ww, S.sp * 0.8, 4, { shutters = S.upperShutters, pad = S.upperShutters and shPad or 1 })
		end
	end
	local backDoorCenter = V3(bx, yF, D / 2)

	-- RIGHT (pen side) -------------------------------------------------------
	local sdw = t <= 5 and 6 or (t <= 8 and 7 or 8)
	local sdh = t <= 5 and 9 or (t <= 8 and 10 or 11)
	local sideDoors = { D * 0.3 }
	if S.secondSideDoor then
		table.insert(sideDoors, D * 0.74)
	end
	local sideDoorCenters = {}
	for _, c in sideDoors do
		local a, b = c - sdw / 2, c + sdw / 2
		table.insert(ops.right, { a = a, b = b, lo = 0, hi = sdh, kind = "door" })
		table.insert(reserved.right, { a - sdw - 1.2, b + 1, 0, sdh + 1.5 })
		table.insert(sideDoorCenters, V3(x1, yF, -D / 2 + c))
	end
	-- (lean-to / awning attaches just under the belt; keep windows below it)
	addWindows(ops.right, reserved.right, D, lowLo, lowHi, ww, S.sp, 4, { shutters = S.shutters, pad = shPad })
	if S.upperSideWindows then
		addWindows(ops.right, reserved.right, D, upLo, upHi, ww, S.sp, 4, { shutters = S.upperShutters, pad = S.upperShutters and shPad or 1 })
	end

	-- LEFT (stair side) -----------------------------------------------------
	addWindows(ops.left, reserved.left, D, lowLo, lowHi, ww, S.sp, 4, { shutters = S.shutters, pad = shPad })
	if S.upperSideWindows then
		addWindows(ops.left, reserved.left, D, upLo, upHi, ww, S.sp, 4, { shutters = S.upperShutters, pad = S.upperShutters and shPad or 1 })
	end

	if S.clerestory then
		for _, side in { "left", "right" } do
			table.insert(ops[side], { a = 5, b = D - 5, lo = E - 3.3, hi = E - 1.4, kind = "ribbon" })
		end
	end

	-- Build the walls ------------------------------------------------------
	local timberSpec = { mat = MAT.WoodPlanks, outer = S.red, innerMat = MAT.WoodPlanks, inner = PAL.oak, battens = true }
	local stoneSpec = { mat = MAT.Cobblestone, outer = PAL.stone, innerMat = MAT.Plaster, inner = PAL.plaster, battens = false }
	for name, cf in frames do
		local len = lens[name]
		local o = ops[name]
		if S.stoneStorey then
			wallPieces(cf, len, 0, G, o, stoneSpec)
			wallPieces(cf, len, G, E, o, timberSpec)
		elseif S.plinthH > 0 then
			wallPieces(cf, len, 0, S.plinthH, o, stoneSpec)
			wallPieces(cf, len, S.plinthH, E, o, timberSpec)
		else
			wallPieces(cf, len, 0, E, o, timberSpec)
		end
		-- trims
		if S.stoneStorey then
			band(cf, len, o, G + 0.1, 0.9, 0.5, MAT.Wood, PAL.timber, DECOR) -- timber sill over the stone
			band(cf, len, o, 0.35, 0.7, 0.32, MAT.Slate, PAL.slate, DECOR) -- stone base course
		elseif S.plinthH > 0 then
			band(cf, len, o, S.plinthH + 0.12, 0.35, 0.55, MAT.Slate, Color3.fromRGB(120, 118, 112), DECOR)
			band(cf, len, o, G, 0.6, 0.4, MAT.Wood, S.cream, DECOR)
		else
			band(cf, len, o, 0.45, 0.9, 0.34, MAT.Wood, Color3.fromRGB(70, 52, 38), DECOR) -- rot-dark base board
			band(cf, len, o, G, 0.6, 0.4, MAT.Wood, S.cream, DECOR)
		end
		if t >= 9 then
			band(cf, len, o, E - 0.55, 0.5, 0.4, MAT.Wood, S.cream, DECOR) -- frieze under the eaves
		end
		-- openings
		for _, op in o do
			if op.kind == "window" then
				windowDecor(cf, op)
			elseif op.kind == "ribbon" then
				ribbonDecor(cf, op)
			elseif op.kind == "bigdoor" then
				bigDoorDecor(cf, op)
			elseif op.kind == "door" then
				smallDoorDecor(cf, op)
			end
		end
	end
	-- gable ends
	gableInfill(frames.front, W, E, prof, timberSpec)
	gableInfill(frames.back, W, E, prof, timberSpec)

	-- corner boards / quoins
	local corners = { { x0, -D / 2, 1, 1 }, { x1, -D / 2, -1, 1 }, { x0, D / 2, 1, -1 }, { x1, D / 2, -1, -1 } }
	local cbBottom = S.stoneStorey and G or S.plinthH
	for _, c in corners do
		local cx, cz = c[1] + c[3] * 0.2, c[2] + c[4] * 0.2
		blk(V3(1.0, E - cbBottom, 1.0), CF(cx, cbBottom + (E - cbBottom) / 2, cz), MAT.Wood, vary(S.cream, 0.03), DECOR)
		if S.quoins then
			local courses = math.floor(G / 2.6)
			for k = 0, courses - 1 do
				local y = 1.2 + k * 2.6
				local long = k % 2 == 0
				local sx = long and 2.4 or 1.2
				local sz = long and 1.2 or 2.4
				blk(V3(sx, 2.3, sz), CF(c[1] + c[3] * (sx / 2 - 0.12), y, c[2] + c[4] * (sz / 2 - 0.12)) * CFrame.Angles(0, jitter(1), 0), MAT.Limestone, vary(PAL.limestone, 0.05), DECOR)
			end
		end
	end

	-- Front details: hay door + hoist, gable vent ---------------------------
	local front = frames.front
	if S.hayDoor then
		local cx = W / 2
		local hw2 = hayW
		local hh = hayHi - hayLo
		local cy = (hayLo + hayHi) / 2
		blk(V3(0.5, hh + 0.5, 0.36), front * CF(cx - hw2 / 2 - 0.25, cy, -0.18), MAT.Wood, vary(S.cream, 0.03), DECOR)
		blk(V3(0.5, hh + 0.5, 0.36), front * CF(cx + hw2 / 2 + 0.25, cy, -0.18), MAT.Wood, vary(S.cream, 0.03), DECOR)
		blk(V3(hw2 + 1.5, 0.5, 0.45), front * CF(cx, hayHi + 0.25, -0.22), MAT.Wood, vary(S.cream, 0.03), DECOR)
		blk(V3(hw2 + 1.5, 0.35, 0.7), front * CF(cx, hayLo - 0.1, -0.35), MAT.Wood, vary(S.cream, 0.03), DECOR)
		for s = -1, 1, 2 do
			-- simpler leaves for the loft door: boards + brace
			local lw = hw2 / 2 - 0.05
			local lcf = front * CF(cx + s * hw2 / 4, cy, -0.42)
			blk(V3(lw, hh, 0.3), lcf, MAT.WoodPlanks, vary(S.red, 0.05), DECOR)
			local d = V3(lw - 0.6, hh - 0.6, 0)
			local outward = lcf.LookVector
			slab(lcf:PointToWorldSpace(V3(0, 0, -0.2)), lcf:VectorToWorldSpace(V3(d.X * s, d.Y, 0).Unit), outward, V3(d.Magnitude, 0.12, 0.45), MAT.Wood, vary(S.cream, 0.03), DECOR)
			if S.xBrace then
				slab(lcf:PointToWorldSpace(V3(0, 0, -0.2)), lcf:VectorToWorldSpace(V3(-d.X * s, d.Y, 0).Unit), outward, V3(d.Magnitude, 0.11, 0.43), MAT.Wood, vary(S.cream, 0.03), DECOR)
			end
		end
		blk(V3(0.3, hh, 0.14), front * CF(cx, cy, -0.6), MAT.Wood, vary(S.cream, 0.03), DECOR)
		-- hoist beam with pulley and rope
		local hy = hayHi + 1.5
		blk(V3(0.8, 0.9, 2.6), CF(bx, hy, -D / 2 - 0.2), MAT.Wood, vary(PAL.timber, 0.04), { name = "HoistBeam" })
		cyl(CF(bx, hy - 0.8, -D / 2 - 1.1) * CFrame.Angles(0, 0, math.pi / 2), 0.3, 0.75, MAT.Metal, PAL.iron, DECOR)
		blk(V3(0.2, 0.6, 0.2), CF(bx, hy - 0.5, -D / 2 - 1.1), MAT.Metal, PAL.iron, DECOR)
		blk(V3(0.1, 4.2, 0.1), CF(bx + 0.3, hy - 3.0, -D / 2 - 1.1), MAT.Fabric, vary(PAL.straw, 0.05), DECOR)
		blk(V3(0.3, 0.5, 0.16), CF(bx + 0.3, hy - 5.3, -D / 2 - 1.1), MAT.Metal, PAL.iron, DECOR)
	end
	if S.gableVent then
		for _, cfName in { "front", "back" } do
			local gcf = frames[cfName]
			local vy = E + Rh * (S.gambrel and 0.62 or 0.5)
			if cfName == "front" and S.hayDoor then
				vy = math.max(vy, hayHi + 4.4)
			end
			local vs = math.clamp(W / 34, 1, 1.8) -- louvre grows with the gable
			if vy + 1.4 * vs < ridgeY - 1.6 then
				blk(V3(2.9 * vs, 2.6 * vs, 0.2), gcf * CF(W / 2, vy, -0.1), MAT.Wood, vary(S.cream, 0.03), DECOR)
				blk(V3(2.3 * vs, 2.0 * vs, 0.12), gcf * CF(W / 2, vy, -0.22), MAT.Wood, vary(PAL.timber, 0.04), DECOR)
				for k = -1, 1 do
					blk(V3(2.3 * vs, 0.2 * vs, 0.32), gcf * CF(W / 2, vy + k * 0.6 * vs, -0.3) * CFrame.Angles(rad(-25), 0, 0), MAT.Wood, vary(S.cream, 0.03), DECOR)
				end
			end
		end
	end

	-- Porch (tiers 9+) -------------------------------------------------------
	if S.porch then
		local a, b = W / 2 - pw / 2, W / 2 + pw / 2
		local recess = CF(x0 + a, 0, -D / 2 + pd)
		local rOps = { { a = pw / 2 - dw / 2, b = pw / 2 + dw / 2, lo = 0, hi = dh, kind = "bigdoor" } }
		local rTop = G - 0.6
		wallPieces(recess, pw, 0, rTop, rOps, stoneSpec)
		band(recess, pw, rOps, 0.35, 0.7, 0.32, MAT.Slate, PAL.slate, DECOR)
		bigDoorDecor(recess, rOps[1])
		local retL = CF(x0 + a, 0, -D / 2 + WALL_T) * CFrame.Angles(0, -math.pi / 2, 0)
		local retR = CF(x0 + b, 0, -D / 2 + pd) * CFrame.Angles(0, math.pi / 2, 0)
		wallPieces(retL, pd - WALL_T, 0, rTop, {}, stoneSpec)
		wallPieces(retR, pd - WALL_T, 0, rTop, {}, stoneSpec)
		-- lintel, columns, braces
		blk(V3(pw + 0.6, 1.1, 0.6), front * CF(W / 2, G - 0.65, -0.3), MAT.Wood, vary(PAL.timber, 0.04), DECOR)
		local colH = G - 1.2
		for s = -1, 1, 2 do
			local cxw = x0 + W / 2 + s * pw * 0.3
			local cz = -D / 2 + 0.75
			blk(V3(1.8, 1.4, 1.8), CF(cxw, 0.7, cz), MAT.Cobblestone, vary(PAL.stone, 0.05), { name = "PorchColumn" })
			blk(V3(2.1, 0.3, 2.1), CF(cxw, 1.55, cz), MAT.Limestone, vary(PAL.limestone, 0.04), DECOR)
			blk(V3(1.15, colH - 1.7, 1.15), CF(cxw, 1.7 + (colH - 1.7) / 2, cz), MAT.Wood, vary(PAL.timber, 0.04), { name = "PorchColumn" })
			for k = -1, 1, 2 do
				bar(V3(cxw + k * 0.4, colH - 2.4, cz), V3(cxw + k * 2.2, colH - 0.5, cz), 0.45, 0.45, MAT.Wood, vary(PAL.timber, 0.04), DECOR)
			end
		end
		-- flagstone porch floor
		blk(V3(pw - 0.4, 0.1, pd - 0.2), CF(bx, yF + 0.05, -D / 2 + pd / 2), MAT.Slate, vary(PAL.stone, 0.05), DECOR)
		-- pediment hood over the porch
		local hy = G + 0.3
		local half = pw / 2 + 0.8
		local rise = math.min(3.2, hayLo - hy - 0.4)
		local hz = -D / 2 - 0.62
		tri(V3(bx, hy, hz), V3(-half, 0, 0), V3(0, rise, 0), 1.24, S.roofMat, vary(S.roofColor, 0.04), DECOR)
		tri(V3(bx, hy, hz), V3(half, 0, 0), V3(0, rise, 0), 1.24, S.roofMat, vary(S.roofColor, 0.04), DECOR)
		blk(V3(pw + 1.8, 0.4, 1.3), CF(bx, hy - 0.2, hz), MAT.Wood, vary(S.cream, 0.03), DECOR)
		-- lanterns flanking the entrance
		wallLantern(front, a - 1.6, 7.5, 12)
		wallLantern(front, b + 1.6, 7.5, 12)
	end

	-- Door steps (stone thresholds just outside each doorway) ---------------
	local stepCol = PAL.stone
	if S.porch then
		blk(V3(pw + 0.6, 0.3, 0.9), CF(bx, 0.15, -D / 2 - 0.45), MAT.Slate, vary(stepCol, 0.05), DECOR)
	else
		blk(V3(dw + 1.2, 0.3, 0.9), CF(bx, 0.15, -D / 2 - 0.45), MAT.Slate, vary(stepCol, 0.05), DECOR)
	end
	blk(V3(bw + 1, 0.3, 0.9), CF(bx, 0.15, D / 2 + 0.45), MAT.Slate, vary(stepCol, 0.05), DECOR)

	-- Ground floor --------------------------------------------------------------
	floorPart("Floor", V3(iw, yF, id), V3(bx, yF / 2, 0), MAT.WoodPlanks, vary(PAL.oak, 0.03), "Ground")
	do
		local n = math.clamp(math.floor(iw / 7 + 0.5), 4, 7)
		local sw = iw / n
		for i = 0, n - 1 do
			blk(V3(sw - 0.06, 0.04, id - 0.2), CF(xi0 + sw * (i + 0.5), yF + 0.01, 0), MAT.WoodPlanks, vary(PAL.oak:Lerp(PAL.timber, 0.25), 0.08), DECOR)
		end
	end

	-- Staircase against the left wall, rising toward the back -----------------
	local sw = t <= 5 and 4.6 or 5.6
	local rise = G - yF
	local N = math.ceil(rise / 1.05)
	local r = rise / N
	local Lr = rise * 1.4
	local tl = Lr / N
	local zTop = zi1 - 4
	local zBot = zTop - Lr
	local sxa, sxb = xi0, xi0 + sw
	local sxc = (sxa + sxb) / 2
	local zo1 = zBot + Lr * 0.3
	for i = 1, N do
		local yTop = yF + i * r
		local zc = zBot + (i - 0.5) * tl
		blk(V3(sw - 0.9, 0.42, tl + 0.12), CF(sxc + 0.05, yTop - 0.21, zc), MAT.WoodPlanks, vary(PAL.oak, 0.06), { name = "Stair" })
	end
	-- stringers
	for _, sx in { sxa + 0.3, sxb - 0.3 } do
		bar(V3(sx, yF + r * 0.2, zBot + 0.1), V3(sx, G - r * 0.6, zTop), 0.45, 1.3, MAT.Wood, vary(PAL.timber, 0.04), DECOR)
	end
	-- invisible ramp so walking up is smooth
	local ramp = tri(V3(sxc, yF, zTop - tl / 2), V3(0, 0, -Lr), V3(0, rise, 0), sw - 0.6, MAT.SmoothPlastic, PAL.oak, { name = "StairRamp", tr = 1, query = false })
	ramp.CastShadow = false
	-- handrail on the open side
	local railX = sxb - 0.25
	local hrA = V3(railX, yF + r + 3.0, zBot + tl * 0.5)
	local hrB = V3(railX, G + 3.0, zTop - tl * 0.5)
	bar(hrA, hrB, 0.3, 0.3, MAT.Wood, vary(PAL.oakLight, 0.04), DECOR)
	for f = 0, 3 do
		local zz = zBot + tl * 0.5 + (zTop - zBot - tl) * f / 3
		local stepY = yF + math.clamp(math.ceil((zz - zBot) / tl), 1, N) * r
		local railY = hrA.Y + (hrB.Y - hrA.Y) * f / 3
		blk(V3(0.32, railY - stepY, 0.32), CF(railX, (railY + stepY) / 2, zz), MAT.Wood, vary(PAL.timber, 0.04), DECOR)
	end

	-- Upper floor deck (three Floor parts around the stair opening) -----------
	local deckT = 0.6
	local deckY = G - deckT / 2
	local deckCol = vary(PAL.oak, 0.03)
	floorPart("Floor", V3(xi1 - sxb, deckT, id), V3((sxb + xi1) / 2, deckY, 0), MAT.WoodPlanks, deckCol, "Upper")
	floorPart("Floor", V3(sw, deckT, zo1 - zi0), V3(sxc, deckY, (zi0 + zo1) / 2), MAT.WoodPlanks, deckCol, "Upper")
	floorPart("Floor", V3(sw, deckT, zi1 - zTop), V3(sxc, deckY, (zTop + zi1) / 2), MAT.WoodPlanks, deckCol, "Upper")
	do
		local wA = xi1 - sxb
		local n = math.clamp(math.floor(wA / 7 + 0.5), 3, 6)
		local s2 = wA / n
		for i = 0, n - 1 do
			blk(V3(s2 - 0.06, 0.04, id - 0.2), CF(sxb + s2 * (i + 0.5), G + 0.01, 0), MAT.WoodPlanks, vary(PAL.oak:Lerp(PAL.timber, 0.2), 0.08), DECOR)
		end
	end
	-- railing around the stair opening
	local rc = PAL.oakLight
	local railTop, railMid = G + 3.3, G + 1.7
	for _, zz in { zo1 + 0.2, (zo1 + zTop) / 2, zTop - 0.2 } do
		blk(V3(0.45, 3.5, 0.45), CF(sxb + 0.22, G + 1.75, zz), MAT.Wood, vary(PAL.timber, 0.04), { name = "Railing" })
	end
	blk(V3(0.45, 3.5, 0.45), CF(sxa + 0.25, G + 1.75, zo1 + 0.2), MAT.Wood, vary(PAL.timber, 0.04), { name = "Railing" })
	blk(V3(0.4, 0.35, zTop - zo1), CF(sxb + 0.22, railTop, (zo1 + zTop) / 2), MAT.Wood, vary(rc, 0.04), { name = "Railing" })
	blk(V3(0.3, 0.3, zTop - zo1), CF(sxb + 0.22, railMid, (zo1 + zTop) / 2), MAT.Wood, vary(rc, 0.04), { name = "Railing" })
	blk(V3(sw, 0.35, 0.4), CF(sxc, railTop, zo1 + 0.2), MAT.Wood, vary(rc, 0.04), { name = "Railing" })
	blk(V3(sw, 0.3, 0.3), CF(sxc, railMid, zo1 + 0.2), MAT.Wood, vary(rc, 0.04), { name = "Railing" })

	-- Frame: bents, joists, girders, posts -------------------------------------
	local nb = math.max(2, math.floor(D / 15 + 0.5))
	local bents = {}
	for k = 1, nb - 1 do
		table.insert(bents, -D / 2 + D * k / nb)
	end
	local joistY = G - deckT - 0.4
	local jsp = t <= 5 and 4.5 or (t <= 8 and 6 or 7)
	do
		local z = zi0 + jsp / 2
		while z < zi1 do
			local xa = xi0
			if z > zo1 - 0.3 and z < zTop + 0.3 then
				xa = sxb
			end
			blk(V3(xi1 - xa, 0.8, 0.5), CF((xa + xi1) / 2, joistY, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
			z += jsp
		end
		-- trimmer beams framing the stair opening
		blk(V3(0.6, 0.8, zTop - zo1), CF(sxb + 0.3, joistY, (zo1 + zTop) / 2), MAT.Wood, vary(PAL.timber, 0.04), DECOR)
	end
	local girderY = joistY - 0.4 - 0.45
	if S.posts then
		for _, gx in { x0 + W / 4, x1 - W / 4 } do
			blk(V3(1.0, 0.9, id), CF(gx, girderY, 0), MAT.Wood, vary(PAL.timber, 0.04), DECOR)
			for _, z in bents do
				local ph = girderY - 0.45 - yF
				blk(V3(1.0, ph, 1.0), CF(gx, yF + ph / 2, z) * CFrame.Angles(0, jitter(1), 0), MAT.Wood, vary(PAL.timber, 0.05), { name = "Post" })
				if t >= 6 then
					for s = -1, 1, 2 do
						bar(V3(gx, girderY - 2.6, z), V3(gx, girderY - 0.4, z + s * 2.2), 0.4, 0.4, MAT.Wood, vary(PAL.timber, 0.05), DECOR)
					end
				end
			end
		end
	end
	-- wall posts at each bent on both storeys, and roof trusses above
	for _, z in bents do
		local onStairs = z > zBot - 0.6 and z < zTop + 0.6
		local overOpening = z > zo1 - 0.6 and z < zTop + 0.6
		if not S.stoneStorey then
			if not onStairs then
				blk(V3(0.7, joistY - yF, 0.9), CF(xi0 + 0.35, yF + (joistY - yF) / 2, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
			end
			blk(V3(0.7, joistY - yF, 0.9), CF(xi1 - 0.35, yF + (joistY - yF) / 2, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
		end
		if not overOpening then
			blk(V3(0.7, U, 0.9), CF(xi0 + 0.35, G + U / 2, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
		end
		blk(V3(0.7, U, 0.9), CF(xi1 - 0.35, G + U / 2, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
		-- tie beam at the eaves
		blk(V3(iw, 0.8, 0.7), CF(bx, E - 0.1, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
		if S.gambrel then
			local ka, kb = prof[2][1], prof[2][2]
			for s = -1, 1, 2 do
				local kx = s < 0 and (x0 + ka + 0.6) or (x1 - ka - 0.6)
				blk(V3(0.6, kb - 0.6, 0.6), CF(kx, E + (kb - 0.6) / 2, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
			end
			blk(V3(W - 2 * ka - 0.6, 0.7, 0.6), CF(bx, E + kb - 0.8, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
			local kpH = Rh - kb - 0.6
			blk(V3(0.6, kpH, 0.6), CF(bx, E + kb - 0.45 + kpH / 2, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
		else
			local kpH = Rh - 1.2
			blk(V3(0.6, kpH, 0.6), CF(bx, E + kpH / 2, z), MAT.Wood, vary(PAL.timber, 0.05), DECOR)
			for s = -1, 1, 2 do
				bar(V3(bx, E + 0.6, z), V3(bx + s * W * 0.25, E + Rh * 0.5 - 0.9, z), 0.5, 0.5, MAT.Wood, vary(PAL.timber, 0.05), DECOR)
			end
		end
	end
	-- ridge beam inside
	blk(V3(0.7, 0.8, id), CF(bx, ridgeY - 1.1, 0), MAT.Wood, vary(PAL.timber, 0.04), DECOR)

	-- Lights -----------------------------------------------------------------------
	local lanternX = bx + iw * 0.12
	if t >= 6 then
		hangingLantern(V3(lanternX, G - deckT, -D / 4 + 1), 2.2)
		hangingLantern(V3(lanternX, G - deckT, D / 4 - 1), 2.2)
	else
		hangingLantern(V3(lanternX, G - deckT, 0), 2.2)
	end
	local upperZ = bents[math.max(1, math.floor(#bents / 2))] or 0
	hangingLantern(V3(bx, E - 0.5, upperZ), 1.2)

	-- Roof -----------------------------------------------------------------------------
	roof(prof)

	-- Cupolas + weathervane ---------------------------------------------------
	if S.cupolas > 0 then
		local zs
		if S.cupolas == 1 then
			zs = { 0 }
		elseif S.cupolas == 2 then
			zs = { -D / 4, D / 4 }
		else
			zs = { 0, -D / 3, D / 3 }
		end
		for i, cz in zs do
			local main = i == 1
			local cw = (3 + t * 0.2) * (main and 1 or 0.78)
			local top = cupola(bx, cz, cw, ridgeY, tanU, t >= 9)
			if main then
				weathervane(top + V3(0, 0.2, 0))
			else
				cyl(CF(top + V3(0, 0.9, 0)), 1.8, 0.14, MAT.Metal, S.metal, DECOR)
				ball(top + V3(0, 1.9, 0), 0.45, MAT.Metal, S.metal, { decor = true, refl = S.gilded and 0.25 or nil })
			end
		end
	end

	-- PEN ---------------------------------------------------------------------------
	local px0, px1 = x1, F / 2
	floorPart("Floor", V3(P, 0.3, D), V3((px0 + px1) / 2, 0.15, 0), MAT.Ground, vary(PAL.earth:Lerp(PAL.straw, 0.25), 0.03), "Pen")
	-- straw scatter
	for _ = 1, 3 + math.floor(t / 3) do
		local sx = R:NextNumber(px0 + 2, px1 - 2)
		local sz = R:NextNumber(-D / 2 + 3, D / 2 - 3)
		blk(V3(R:NextNumber(2.5, 5), 0.06, R:NextNumber(1.8, 3.5)), CF(sx, 0.32, sz) * CFrame.Angles(0, R:NextNumber() * math.pi, 0), MAT.Grass, vary(PAL.straw, 0.08), DECOR)
	end
	-- fence
	local fy = 0
	local inset = 0.6
	local fl, fr = px0 + 0.5, px1 - inset
	local ff, fb = -D / 2 + inset, D / 2 - inset
	local gw = 6
	local gx = px0 + P / 2
	local style = S.fence
	local pillars = style == "estate"
	-- front run, split by the gate
	fenceRun(V3(fl, fy, ff), V3(gx - gw / 2, fy, ff), style, false, false, pillars)
	fenceRun(V3(gx + gw / 2, fy, ff), V3(fr, fy, ff), style, false, true, pillars)
	fenceRun(V3(fr, fy, ff), V3(fr, fy, fb), style, false, true, pillars)
	fenceRun(V3(fr, fy, fb), V3(fl, fy, fb), style, false, false, pillars)
	if style ~= "estate" then
		-- heavier gate posts
		for s = -1, 1, 2 do
			blk(V3(1.1, 5.4, 1.1), CF(gx + s * (gw / 2 + 0.1), 2.7, ff), MAT.Wood, vary(PAL.timber, 0.05), { name = "Fence" })
		end
	end
	gate(V3(gx - gw / 2 + 0.6, 0, ff), gw - 1.2, style)
	local gateCenter = V3(gx, 0.3, -D / 2)

	-- shelter
	if S.leanTo then
		local depth = math.min(P * 0.6, 13)
		penShelter(D * 0.02, D / 2 - 3, depth, G - 0.6, depth * 0.38)
	elseif S.awning then
		local depth = math.min(P * 0.42, 13)
		penShelter(-D / 2 + 4, D / 2 - 4, depth, G - 0.6, depth * 0.3)
	end
	trough(V3(px1 - 2.6, 0, -D / 2 + 6.5))
	hayFeeder(V3(px1 - 3.0, 0.3, D / 2 - 4.2))
	-- stepping stones from the side door to the gate
	if S.stepStones then
		local from = V3(px0 + 1.8, 0, -D / 2 + D * 0.3)
		local to = V3(gx, 0, -D / 2 + 2.5)
		local n = math.max(4, math.floor((to - from).Magnitude / 2.4))
		for i = 0, n do
			local p = from:Lerp(to, i / n) + V3(R:NextNumber(-0.3, 0.3), 0, R:NextNumber(-0.3, 0.3))
			blk(V3(R:NextNumber(1.4, 1.9), 0.14, R:NextNumber(1.2, 1.6)), CF(p.X, 0.34, p.Z) * CFrame.Angles(0, R:NextNumber() * math.pi, 0), MAT.Slate, vary(PAL.stone, 0.07), DECOR)
		end
	end

	-- Metadata for the integrator ------------------------------------------------
	model:SetAttribute("FrontDoor", frontDoorCenter)
	model:SetAttribute("BackDoor", backDoorCenter)
	model:SetAttribute("SideDoor", sideDoorCenters[1])
	model:SetAttribute("PenGate", gateCenter)
	model:SetAttribute("StairBottom", V3(sxc, yF, zBot))
	model:SetAttribute("StairTop", V3(sxc, G, zTop))
	model:SetAttribute("BarnName", tier.name)

	M = nil :: any
	R = nil :: any
	S = nil
	K = nil
end

return Barn
