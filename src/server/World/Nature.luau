-- Everything that grows in the meadow around the village: trees (oak, birch,
-- pine, willow), bushes and berry bushes, hedgerows along the country lanes,
-- wildflower patches, tall grass, ferns, reeds, cattails and lily pads, mushrooms,
-- fallen logs, stumps, mossy boulders, old dry-stone walls with a stile, a few
-- cheap ambient particle effects, and the invisible world boundary.
--
-- Nothing is placed inside the village square or on the country lanes
-- (WorldLayout.isReserved). Every object sits on Terrain.groundHeightAt.
-- Small detail is decor (no collision, raycast or shadow); big trunks, boulders,
-- logs, hedge cores and wall stones collide. Tree canopies cast shadows from
-- their largest leaf balls only, which gives dappled shade without the cost of
-- every ball casting.
--
-- Deterministic: the same seed always grows the same meadow.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Build = require(ReplicatedStorage.Shared.Util.Build)
local WorldLayout = require(ReplicatedStorage.Shared.Config.WorldLayout)
local Terrain = require(script.Parent:FindFirstChild("Terrain") or script.Parent:WaitForChild("Terrain"))

local Nature = {}

local SEED = 90217
local M = Enum.Material
local rgb = Color3.fromRGB
local V3 = Vector3.new
local UP = Vector3.yAxis
local abs, max, min, sqrt, rad, pi = math.abs, math.max, math.min, math.sqrt, math.rad, math.pi
local WORLD_HALF = WorldLayout.WORLD_HALF
local VILLAGE_EDGE = WorldLayout.VILLAGE_HALF + WorldLayout.PATH_WIDTH / 2 -- 653

-------------------------------------------------------------------------------
-- Palette (docs/ART_STYLE.md, varied per part)
-------------------------------------------------------------------------------
local C = {
	oakBark = rgb(86, 62, 44),
	oakBarkLight = rgb(112, 86, 62),
	birchBark = rgb(224, 218, 204),
	birchBand = rgb(58, 54, 50),
	pineBark = rgb(98, 66, 48),
	willowBark = rgb(92, 78, 60),
	leafDeep = rgb(62, 102, 46),
	leafMid = rgb(88, 130, 54),
	leafLight = rgb(124, 162, 72),
	leafSun = rgb(146, 174, 78),
	birchLeaf = rgb(132, 168, 74),
	willowLeaf = rgb(128, 158, 72),
	pineDeep = rgb(44, 74, 46),
	pineMid = rgb(58, 92, 52),
	autumnGold = rgb(186, 148, 56),
	autumnRust = rgb(178, 98, 48),
	stem = rgb(84, 118, 48),
	grassBlade = rgb(98, 136, 56),
	grassDry = rgb(170, 160, 96),
	fern = rgb(70, 112, 48),
	reed = rgb(108, 130, 66),
	reedDry = rgb(156, 148, 90),
	cattail = rgb(96, 62, 40),
	lily = rgb(72, 110, 48),
	stone = rgb(150, 144, 132),
	stoneDark = rgb(112, 108, 100),
	slate = rgb(96, 100, 104),
	moss = rgb(84, 110, 50),
	deadWood = rgb(104, 84, 64),
	cutWood = rgb(176, 140, 98),
	plank = rgb(139, 104, 72),
}

-------------------------------------------------------------------------------
-- Helpers
-------------------------------------------------------------------------------
local rng = Random.new(SEED)

local function vary(color: Color3, h: number?, s: number?, v: number?): Color3
	return Build.vary(color, rng, h, s, v)
end

local function lerpColor(a: Color3, b: Color3, t: number): Color3
	return a:Lerp(b, t)
end

local function smoothstep(e0: number, e1: number, x: number): number
	local t = math.clamp((x - e0) / (e1 - e0), 0, 1)
	return t * t * (3 - 2 * t)
end

local function tilt(deg: number): CFrame
	local r = rad(deg)
	return CFrame.Angles(rng:NextNumber(-r, r), 0, rng:NextNumber(-r, r))
end

local function yaw(a: number): CFrame
	return CFrame.Angles(0, a, 0)
end

local function randYaw(): CFrame
	return CFrame.Angles(0, rng:NextNumber(0, 2 * pi), 0)
end

local function ground(x: number, z: number): number
	return Terrain.groundHeightAt(x, z)
end

local function groundPoint(x: number, z: number): Vector3
	return V3(x, ground(x, z), z)
end

-- Inside the playable world, off the village and lanes, and (by default) dry.
local function free(x: number, z: number, margin: number, waterMargin: number?): boolean
	if abs(x) > WORLD_HALF - 4 or abs(z) > WORLD_HALF - 4 then
		return false
	end
	if WorldLayout.isReserved(x, z, margin) then
		return false
	end
	if Terrain.distanceToWater(x, z) < (waterMargin or 3) then
		return false
	end
	return true
end

local function leafBall(parent: Instance, pos: Vector3, d: number, color: Color3, shadow: boolean?): Part
	local b = Build.ball({
		Name = "Leaves",
		Diameter = d,
		CFrame = CFrame.new(pos) * CFrame.Angles(rng:NextNumber(0, 6.28), rng:NextNumber(0, 6.28), 0),
		Material = if rng:NextNumber() < 0.8 then M.LeafyGrass else M.Grass,
		Color = color,
		decor = true,
		Parent = parent,
	})
	if shadow then
		b.CastShadow = true
	end
	return b
end

-- A tapered bark limb from a to b, overlapping its start a little so joints close.
local function limb(parent: Instance, a: Vector3, b: Vector3, d: number, color: Color3, collide: boolean?): Part
	if abs(b.X - a.X) + abs(b.Z - a.Z) < 0.01 then
		b += V3(0.02, 0, 0.01) -- avoid an exactly vertical lookAt
	end
	local dir = (b - a).Unit
	local p = Build.cylinderBetween(a - dir * (d * 0.3), b, d, {
		Name = if collide then "Trunk" else "Branch",
		Material = M.Wood,
		Color = color,
		decor = not collide,
		Parent = parent,
	})
	if collide then
		p.CanQuery = false
	end
	return p
end

-- A tent (two wedges back to back) with its base centred on cf.
-- A WedgePart's full-height face is at local +Z and its slope faces -Z.
local function tent(parent: Instance, cf: CFrame, w: number, h: number, d: number, color: Color3, material: Enum.Material, shadow: boolean?)
	local a = Build.wedge({
		Name = "Needles",
		Size = V3(w, h, d / 2),
		CFrame = cf * CFrame.new(0, h / 2, -d / 4),
		Material = material,
		Color = color,
		decor = true,
		Parent = parent,
	})
	local b = Build.wedge({
		Name = "Needles",
		Size = V3(w, h, d / 2),
		CFrame = cf * CFrame.new(0, h / 2, d / 4) * yaw(pi),
		Material = material,
		Color = vary(color, 0.01, 0.04, 0.05),
		decor = true,
		Parent = parent,
	})
	if shadow then
		a.CastShadow = true
		b.CastShadow = true
	end
end

local function canopyColor(base: Color3, autumn: boolean): Color3
	if autumn then
		return vary(if rng:NextNumber() < 0.5 then C.autumnGold else C.autumnRust, 0.02, 0.08, 0.08)
	end
	return vary(base, 0.02, 0.08, 0.08)
end

-------------------------------------------------------------------------------
-- Trees
-------------------------------------------------------------------------------
local function buildOak(parent: Instance, pos: Vector3, s: number, near: boolean, autumn: boolean)
	local m = Build.model("Oak", parent)
	local bark = vary(C.oakBark, 0.01, 0.06, 0.08)
	local lean = V3(rng:NextNumber(-1, 1), 0, rng:NextNumber(-1, 1)) * 0.12
	local function jit(a: number): Vector3
		return V3(rng:NextNumber(-a, a), 0, rng:NextNumber(-a, a))
	end
	local p0 = pos - UP * (1.4 * s)
	local p1 = p0 + UP * (6 * s) + lean * (5 * s)
	local p2 = p1 + UP * (4.6 * s) + lean * (6 * s) + jit(0.6 * s)
	local p3 = p2 + UP * (3.4 * s) + jit(0.8 * s)
	local branchCount, extraBalls
	if near then
		limb(m, p0, p1, 3.4 * s, bark, true)
		limb(m, p1, p2, 2.6 * s, vary(bark, 0.01, 0.04, 0.05), true)
		limb(m, p2, p3, 1.9 * s, vary(bark, 0.01, 0.04, 0.05))
		-- Root flares
		local a0 = rng:NextNumber(0, 2 * pi)
		for i = 0, 2 do
			local a = a0 + i * 2.09 + rng:NextNumber(-0.3, 0.3)
			local dir = V3(math.cos(a), 0, math.sin(a))
			limb(m, pos + UP * (1.6 * s) + dir * (0.5 * s), pos - UP * (0.4 * s) + dir * (2.9 * s), 1.25 * s, vary(C.oakBark, 0.01, 0.05, 0.1))
		end
		branchCount, extraBalls = 4, 3
	else
		limb(m, p0, p1, 3.2 * s, bark, true)
		limb(m, p1, p3, 2.2 * s, vary(bark, 0.01, 0.04, 0.05))
		branchCount, extraBalls = 2, 2
	end
	-- Crown: central mass + a ball at the end of each branch + a few sunlit tops.
	local top = p3 + UP * (2.2 * s)
	leafBall(m, top, 12.5 * s, canopyColor(C.leafMid, autumn), true)
	local a0 = rng:NextNumber(0, 2 * pi)
	for i = 1, branchCount do
		local a = a0 + i * (2 * pi / branchCount) + rng:NextNumber(-0.4, 0.4)
		local dir = V3(math.cos(a), 0, math.sin(a))
		local from = p1:Lerp(p2, rng:NextNumber(0.5, 1))
		local to = from + dir * (rng:NextNumber(5, 7) * s) + UP * (rng:NextNumber(3, 5) * s)
		limb(m, from, to, 1.0 * s, vary(bark, 0.01, 0.04, 0.06))
		local shade = if i % 2 == 0 then C.leafDeep else C.leafMid
		leafBall(m, to + UP * (1.2 * s), rng:NextNumber(8, 10) * s, canopyColor(shade, autumn), near and i == 1)
	end
	for _ = 1, extraBalls do
		local a = rng:NextNumber(0, 2 * pi)
		local off = V3(math.cos(a), 0, math.sin(a)) * (rng:NextNumber(2.5, 5) * s) + UP * (rng:NextNumber(2.5, 4.5) * s)
		leafBall(m, top + off, rng:NextNumber(6.5, 8.5) * s, canopyColor(C.leafLight, autumn))
	end
	if near then
		-- Shaded underside mass (darker) so the crown reads as volume.
		leafBall(m, top - UP * (3.2 * s) + V3(rng:NextNumber(-2, 2), 0, rng:NextNumber(-2, 2)) * s, 8 * s, canopyColor(C.leafDeep, autumn):Lerp(rgb(40, 60, 32), 0.25))
	end
	return m
end

local function buildBirch(parent: Instance, pos: Vector3, s: number, near: boolean, autumn: boolean)
	local m = Build.model("Birch", parent)
	local bark = vary(C.birchBark, 0.01, 0.03, 0.04)
	local lean = V3(rng:NextNumber(-1, 1), 0, rng:NextNumber(-1, 1)) * 0.1
	local p0 = pos - UP * (1 * s)
	local p1 = p0 + UP * (8 * s) + lean * (8 * s)
	local p2 = p1 + UP * (7.5 * s) + lean * (6 * s) + V3(rng:NextNumber(-0.5, 0.5), 0, rng:NextNumber(-0.5, 0.5)) * s
	local bands
	if near then
		limb(m, p0, p1, 1.5 * s, bark, true)
		limb(m, p1, p2, 1.1 * s, vary(bark, 0.01, 0.03, 0.04))
		bands = 3
	else
		limb(m, p0, p2, 1.35 * s, bark, true)
		bands = 1
	end
	-- Dark bark bands (thin rings slightly wider than the trunk).
	for _ = 1, bands do
		local a, b, d
		local t = rng:NextNumber(0.15, 0.9)
		if near and t > 0.5 then
			a, b, d = p1, p2, 1.1 * s
			t = (t - 0.5) * 2
		elseif near then
			a, b, d = p0, p1, 1.5 * s
			t = t * 2
		else
			a, b, d = p0, p2, 1.35 * s
		end
		local c = a:Lerp(b, t)
		local dir = (b - a).Unit
		Build.cylinderBetween(c - dir * (0.18 * s), c + dir * (0.18 * s), d + 0.1, {
			Name = "BarkBand",
			Material = M.Wood,
			Color = vary(C.birchBand, 0.01, 0.04, 0.08),
			decor = true,
			Parent = m,
		})
	end
	local ballCount = if near then 6 else 4
	if near then
		for i = 1, 2 do
			local a = rng:NextNumber(0, 2 * pi)
			local from = p1:Lerp(p2, rng:NextNumber(0.3, 0.8))
			local to = from + V3(math.cos(a), 0, math.sin(a)) * (3.5 * s) + UP * (3 * s)
			limb(m, from, to, 0.5 * s, vary(bark, 0.01, 0.03, 0.05))
			if i == 1 then
				leafBall(m, to, 5.5 * s, canopyColor(C.birchLeaf, autumn))
				ballCount -= 1
			end
		end
	end
	-- Light airy crown: smaller balls stacked in a tall oval.
	for i = 1, ballCount do
		local t = (i - 1) / max(1, ballCount - 1)
		local a = rng:NextNumber(0, 2 * pi)
		local r = (1 - abs(t - 0.4)) * 2.6 * s
		local p = p2 + UP * ((t * 7 - 2.5) * s) + V3(math.cos(a), 0, math.sin(a)) * r
		local light = lerpColor(C.birchLeaf, C.leafSun, t * 0.6)
		leafBall(m, p, rng:NextNumber(5, 6.8) * s * (1 - t * 0.25), canopyColor(light, autumn), i == 2)
	end
	return m
end

local function buildPine(parent: Instance, pos: Vector3, s: number, near: boolean)
	local m = Build.model("Pine", parent)
	local height = 27 * s
	local base = pos - UP * (1.2 * s)
	limb(m, base, base + UP * height, 1.9 * s, vary(C.pineBark, 0.01, 0.05, 0.07), true)
	local tiers = if near then 4 else 3
	local y0 = 6 * s
	local yawBase = rng:NextNumber(0, pi)
	local cf0 = CFrame.new(base) * tilt(1.5)
	for k = 0, tiers - 1 do
		local t = k / tiers
		local w = (14 - t * 10) * s
		local h = (9.5 - t * 2.5) * s
		local y = y0 + t * (height - y0 - 6 * s)
		local color = lerpColor(C.pineDeep, C.pineMid, t + rng:NextNumber(-0.15, 0.15))
		color = vary(color, 0.01, 0.06, 0.07)
		local cf = cf0 * CFrame.new(0, y, 0) * yaw(yawBase + k * rad(37))
		local material = M.LeafyGrass
		tent(m, cf, w, h, w, color, material, k == 0)
		if near then
			tent(m, cf * yaw(pi / 2), w, h, w, vary(color, 0.01, 0.04, 0.05), material)
		end
		-- Far pines use one tent per tier; the 37 degree twist per tier fills the silhouette.
	end
	if near then
		-- Root collar
		Build.cylinder({
			Name = "Collar",
			Height = 1.2 * s,
			Diameter = 3.0 * s,
			CFrame = CFrame.new(pos + UP * (0.1 * s)),
			Material = M.Wood,
			Color = vary(C.pineBark, 0.01, 0.05, 0.1),
			decor = true,
			Parent = m,
		})
	end
	return m
end

local function buildWillow(parent: Instance, pos: Vector3, s: number)
	local m = Build.model("Willow", parent)
	local bark = vary(C.willowBark, 0.01, 0.05, 0.08)
	local lean = V3(rng:NextNumber(-1, 1), 0, rng:NextNumber(-1, 1)) * 0.18
	local p0 = pos - UP * (1.2 * s)
	local p1 = p0 + UP * (4.5 * s) + lean * (4 * s)
	local p2 = p1 + UP * (3.5 * s) + lean * (4 * s)
	limb(m, p0, p1, 3.6 * s, bark, true)
	limb(m, p1, p2, 2.6 * s, vary(bark, 0.01, 0.04, 0.05), true)
	local crown = {}
	local a0 = rng:NextNumber(0, 2 * pi)
	for i = 1, 3 do
		local a = a0 + i * 2.09 + rng:NextNumber(-0.3, 0.3)
		local dir = V3(math.cos(a), 0, math.sin(a))
		local to = p2 + dir * (5.5 * s) + UP * (4 * s)
		limb(m, p2, to, 1.1 * s, vary(bark, 0.01, 0.04, 0.05))
		local c = to + UP * (0.5 * s)
		leafBall(m, c, 9 * s, canopyColor(C.willowLeaf, false), i == 1)
		table.insert(crown, c)
	end
	local top = p2 + UP * (6 * s)
	leafBall(m, top, 10 * s, canopyColor(C.willowLeaf, false):Lerp(C.leafSun, 0.2), true)
	-- Hanging curtains of leaves around the crown.
	for i = 1, 9 do
		local a = a0 + i * (2 * pi / 9) + rng:NextNumber(-0.15, 0.15)
		local dir = V3(math.cos(a), 0, math.sin(a))
		local r = rng:NextNumber(6, 8.5) * s
		local hangTop = top + dir * r - UP * (1.5 * s)
		local len = min(rng:NextNumber(8, 11) * s, hangTop.Y - pos.Y - 1.5)
		if len > 2 then
			local cf = CFrame.lookAt(hangTop, hangTop + dir) -- facing outward
				* CFrame.Angles(rad(rng:NextNumber(6, 12)), 0, 0) -- skirt flares outward at the bottom
				* CFrame.new(0, -len / 2, 0)
			Build.part({
				Name = "Curtain",
				Size = V3(rng:NextNumber(2.2, 3.4) * s, len, 0.35),
				CFrame = cf,
				Material = M.LeafyGrass,
				Color = vary(lerpColor(C.willowLeaf, C.leafSun, rng:NextNumber(0, 0.4)), 0.02, 0.06, 0.08),
				decor = true,
				Parent = m,
			})
		end
	end
	return m
end

-------------------------------------------------------------------------------
-- Shrubs and hedges
-------------------------------------------------------------------------------
local BERRY_COLORS = { rgb(178, 34, 40), rgb(64, 62, 140), rgb(122, 28, 64) }

local function buildBush(parent: Instance, pos: Vector3, s: number, berries: boolean, balls: number?)
	local m = Build.model(if berries then "BerryBush" else "Bush", parent)
	local n = balls or rng:NextInteger(3, 5)
	local base = vary(if rng:NextNumber() < 0.5 then C.leafDeep else C.leafMid, 0.02, 0.08, 0.08)
	local surface = {}
	for i = 1, n do
		local a = rng:NextNumber(0, 2 * pi)
		local r = if i == 1 then 0 else rng:NextNumber(1.2, 2.2) * s
		local d = (if i == 1 then rng:NextNumber(4.6, 5.6) else rng:NextNumber(3, 4.4)) * s
		local p = pos + V3(math.cos(a) * r, d * 0.28 + (if i == 1 then 0.3 * s else 0), math.sin(a) * r)
		local color = if i == 1 then base else vary(base, 0.02, 0.06, 0.1)
		leafBall(m, p, d, color, i == 1)
		table.insert(surface, { p = p, r = d / 2 })
	end
	if berries then
		local berry = BERRY_COLORS[rng:NextInteger(1, #BERRY_COLORS)]
		for _ = 1, rng:NextInteger(5, 8) do
			local b = surface[rng:NextInteger(1, #surface)]
			local dir = V3(rng:NextNumber(-1, 1), rng:NextNumber(0.1, 1), rng:NextNumber(-1, 1)).Unit
			Build.ball({
				Name = "Berry",
				Diameter = rng:NextNumber(0.32, 0.45),
				CFrame = CFrame.new(b.p + dir * (b.r * 0.97)),
				Material = M.SmoothPlastic,
				Color = vary(berry, 0.01, 0.05, 0.08),
				decor = true,
				Parent = m,
			})
		end
	end
	return m
end

-- A hedgerow from a to b (ground points): a dense core block per segment with
-- lumpy leaf balls on top.
local function buildHedge(parent: Instance, a: Vector3, b: Vector3)
	local m = Build.model("Hedgerow", parent)
	local len = (b - a).Magnitude
	local dir = (b - a).Unit
	local segs = math.max(1, math.floor(len / 11))
	local segLen = len / segs
	local base = vary(C.leafDeep, 0.02, 0.06, 0.06)
	for i = 0, segs - 1 do
		local c = a + dir * (segLen * (i + 0.5))
		local gy = ground(c.X, c.Z)
		local h = rng:NextNumber(4.2, 5.2)
		local cf = CFrame.lookAt(V3(c.X, gy + h / 2 - 0.4, c.Z), V3(c.X, gy + h / 2 - 0.4, c.Z) + dir) * tilt(1.5)
		local core = Build.part({
			Name = "HedgeCore",
			Size = V3(3.6, h, segLen + 1.2),
			CFrame = cf,
			Material = M.LeafyGrass,
			Color = vary(base, 0.015, 0.05, 0.07),
			Parent = m,
		})
		core.CanQuery = false
		for k = 0, 1 do
			local p = cf * CFrame.new(rng:NextNumber(-0.5, 0.5), h / 2 - 0.4, (k - 0.5) * segLen * 0.55)
			leafBall(m, p.Position, rng:NextNumber(4, 5), vary(if k == 0 then C.leafMid else C.leafDeep, 0.02, 0.06, 0.08))
		end
	end
	return m
end

-------------------------------------------------------------------------------
-- Flowers and small growth
-------------------------------------------------------------------------------
local FLOWER_KINDS = { "poppy", "daisy", "cornflower", "lupin", "buttercup" }
local LUPIN_COLORS = { rgb(128, 90, 180), rgb(204, 122, 172), rgb(226, 214, 232), rgb(96, 104, 196) }

local function stemPart(parent: Instance, base: Vector3, h: number): CFrame
	local cf = CFrame.new(base) * tilt(9) * CFrame.new(0, h / 2, 0)
	Build.part({
		Name = "Stem",
		Size = V3(0.1, h, 0.1),
		CFrame = cf,
		Color = vary(C.stem, 0.02, 0.08, 0.1),
		decor = true,
		Parent = parent,
	})
	return cf * CFrame.new(0, h / 2, 0)
end

local function buildFlower(parent: Instance, x: number, z: number, kind: string)
	local base = V3(x, ground(x, z) - 0.15, z)
	if kind == "poppy" then
		local top = stemPart(parent, base, rng:NextNumber(1.3, 2))
		Build.cylinder({
			Name = "Petals",
			Height = 0.14,
			Diameter = rng:NextNumber(0.6, 0.85),
			CFrame = top * tilt(15),
			Color = vary(rgb(200, 46, 34), 0.012, 0.08, 0.08),
			decor = true,
			Parent = parent,
		})
	elseif kind == "daisy" then
		local top = stemPart(parent, base, rng:NextNumber(0.9, 1.5))
		local cf = top * tilt(18)
		Build.cylinder({
			Name = "Petals",
			Height = 0.1,
			Diameter = rng:NextNumber(0.6, 0.8),
			CFrame = cf,
			Color = vary(rgb(238, 232, 216), 0.01, 0.04, 0.03),
			decor = true,
			Parent = parent,
		})
		Build.cylinder({
			Name = "Centre",
			Height = 0.18,
			Diameter = 0.26,
			CFrame = cf * CFrame.new(0, 0.05, 0),
			Color = vary(rgb(230, 176, 40), 0.01, 0.06, 0.06),
			decor = true,
			Parent = parent,
		})
	elseif kind == "cornflower" then
		local top = stemPart(parent, base, rng:NextNumber(1.2, 1.9))
		Build.ball({
			Name = "Head",
			Diameter = rng:NextNumber(0.42, 0.55),
			CFrame = top,
			Color = vary(rgb(70, 104, 204), 0.015, 0.08, 0.08),
			decor = true,
			Parent = parent,
		})
	elseif kind == "lupin" then
		local top = stemPart(parent, base, rng:NextNumber(1.4, 2.2))
		local spike = rng:NextNumber(0.9, 1.4)
		Build.cylinder({
			Name = "Spike",
			Height = spike,
			Diameter = rng:NextNumber(0.38, 0.5),
			CFrame = top * CFrame.new(0, spike / 2 - 0.1, 0),
			Color = vary(LUPIN_COLORS[rng:NextInteger(1, #LUPIN_COLORS)], 0.012, 0.06, 0.07),
			decor = true,
			Parent = parent,
		})
	else -- buttercup
		local top = stemPart(parent, base, rng:NextNumber(0.8, 1.3))
		Build.ball({
			Name = "Head",
			Diameter = rng:NextNumber(0.3, 0.4),
			CFrame = top,
			Color = vary(rgb(242, 198, 46), 0.01, 0.05, 0.05),
			decor = true,
			Parent = parent,
		})
	end
end

local function buildFlowerPatch(parent: Instance, cx: number, cz: number, radius: number, count: number)
	local m = Build.model("Wildflowers", parent)
	local main = FLOWER_KINDS[rng:NextInteger(1, #FLOWER_KINDS)]
	local second = FLOWER_KINDS[rng:NextInteger(1, #FLOWER_KINDS)]
	local placed = 0
	for _ = 1, count * 2 do
		if placed >= count then
			break
		end
		-- Gaussian-ish clustering toward the centre.
		local a = rng:NextNumber(0, 2 * pi)
		local r = radius * (rng:NextNumber() + rng:NextNumber()) / 2
		local x, z = cx + math.cos(a) * r, cz + math.sin(a) * r
		if free(x, z, 1, 1.5) then
			local roll = rng:NextNumber()
			local kind = if roll < 0.6 then main elseif roll < 0.9 then second else FLOWER_KINDS[rng:NextInteger(1, #FLOWER_KINDS)]
			buildFlower(m, x, z, kind)
			placed += 1
		end
	end
	return m
end

-- Tall grass tuft: three thin blades fanned around.
local function buildTuft(parent: Instance, x: number, z: number, s: number?)
	local scale = s or 1
	local base = V3(x, ground(x, z) - 0.2, z)
	local dry = rng:NextNumber() < 0.35
	local color = if dry then C.grassDry else C.grassBlade
	local a0 = rng:NextNumber(0, 2 * pi)
	for i = 0, 2 do
		local h = rng:NextNumber(1.8, 3) * scale
		local cf = CFrame.new(base) * yaw(a0 + i * 2.1) * CFrame.Angles(rad(rng:NextNumber(8, 22)), 0, 0) * CFrame.new(0, h / 2, 0)
		Build.wedge({
			Name = "Blade",
			Size = V3(0.12, h, rng:NextNumber(0.6, 0.9) * scale),
			CFrame = cf,
			Material = M.Grass,
			Color = vary(color, 0.02, 0.08, 0.1),
			decor = true,
			Parent = parent,
		})
	end
end

local function buildFern(parent: Instance, x: number, z: number, s: number)
	local m = Build.model("Fern", parent)
	local base = V3(x, ground(x, z) - 0.1, z)
	local a0 = rng:NextNumber(0, 2 * pi)
	local n = 5
	local color = vary(C.fern, 0.02, 0.08, 0.08)
	for i = 1, n do
		local len = rng:NextNumber(2.6, 3.6) * s
		local cf = CFrame.new(base)
			* yaw(a0 + i * (2 * pi / n) + rng:NextNumber(-0.2, 0.2))
			* CFrame.Angles(rad(rng:NextNumber(30, 50)), 0, 0) -- tip rises up and out along -Z
			* CFrame.new(0, 0, -len / 2)
		-- Wedge turned on its side so the triangle lies flat: full width at the
		-- base (+Z), tapering to the tip (-Z).
		Build.wedge({
			Name = "Frond",
			Size = V3(0.08, rng:NextNumber(0.9, 1.2) * s, len),
			CFrame = cf * CFrame.Angles(0, 0, pi / 2),
			Material = M.LeafyGrass,
			Color = vary(color, 0.015, 0.05, 0.08),
			decor = true,
			Parent = m,
		})
	end
	return m
end

local function buildReeds(parent: Instance, base: Vector3)
	local m = Build.model("Reeds", parent)
	local blades = rng:NextInteger(4, 6)
	for i = 1, blades do
		local h = rng:NextNumber(3.5, 6.2)
		local off = V3(rng:NextNumber(-1.2, 1.2), 0, rng:NextNumber(-1.2, 1.2))
		local cf = CFrame.new(base + off - UP * 0.4) * tilt(10) * CFrame.new(0, h / 2, 0)
		Build.part({
			Name = "Reed",
			Size = V3(0.18, h, 0.22),
			CFrame = cf,
			Material = M.Grass,
			Color = vary(if rng:NextNumber() < 0.3 then C.reedDry else C.reed, 0.02, 0.08, 0.08),
			decor = true,
			Parent = m,
		})
		if i <= 2 and rng:NextNumber() < 0.8 then
			Build.cylinder({
				Name = "Cattail",
				Height = rng:NextNumber(1.0, 1.4),
				Diameter = 0.42,
				CFrame = cf * CFrame.new(0, h / 2 - 1.1, 0),
				Material = M.Fabric,
				Color = vary(C.cattail, 0.01, 0.06, 0.08),
				decor = true,
				Parent = m,
			})
		end
	end
	return m
end

local function buildLily(parent: Instance, x: number, z: number, level: number)
	local d = rng:NextNumber(1.4, 2.6)
	Build.cylinder({
		Name = "LilyPad",
		Height = 0.1,
		Diameter = d,
		CFrame = CFrame.new(x, level + 0.06, z) * tilt(2),
		Material = M.LeafyGrass,
		Color = vary(C.lily, 0.02, 0.08, 0.08),
		decor = true,
		Parent = parent,
	})
	if rng:NextNumber() < 0.18 then
		Build.ball({
			Name = "LilyFlower",
			Diameter = 0.55,
			CFrame = CFrame.new(x + rng:NextNumber(-0.3, 0.3), level + 0.25, z + rng:NextNumber(-0.3, 0.3)),
			Material = M.SmoothPlastic,
			Color = if rng:NextNumber() < 0.5 then rgb(236, 186, 204) else rgb(240, 234, 222),
			decor = true,
			Parent = parent,
		})
	end
end

local MUSHROOM_CAPS = { rgb(146, 98, 62), rgb(172, 54, 40), rgb(196, 170, 128), rgb(120, 80, 54) }

local function buildMushrooms(parent: Instance, x: number, z: number)
	local m = Build.model("Mushrooms", parent)
	local cap = MUSHROOM_CAPS[rng:NextInteger(1, #MUSHROOM_CAPS)]
	for _ = 1, rng:NextInteger(2, 4) do
		local px, pz = x + rng:NextNumber(-1.2, 1.2), z + rng:NextNumber(-1.2, 1.2)
		local s = rng:NextNumber(0.6, 1.2)
		local base = V3(px, ground(px, pz) - 0.1, pz)
		local h = 0.8 * s
		local cf = CFrame.new(base) * tilt(10)
		Build.cylinder({
			Name = "Stalk",
			Height = h,
			Diameter = 0.3 * s,
			CFrame = cf * CFrame.new(0, h / 2, 0),
			Material = M.SmoothPlastic,
			Color = vary(rgb(226, 214, 190), 0.01, 0.04, 0.04),
			decor = true,
			Parent = m,
		})
		Build.cylinder({
			Name = "Cap",
			Height = 0.3 * s,
			Diameter = 0.95 * s,
			CFrame = cf * CFrame.new(0, h, 0),
			Material = M.SmoothPlastic,
			Color = vary(cap, 0.01, 0.06, 0.08),
			decor = true,
			Parent = m,
		})
	end
	return m
end

-------------------------------------------------------------------------------
-- Logs, stumps, rocks, walls
-------------------------------------------------------------------------------
local function buildLog(parent: Instance, x: number, z: number, s: number)
	local m = Build.model("FallenLog", parent)
	local len = rng:NextNumber(10, 17) * s
	local d = rng:NextNumber(2, 2.8) * s
	local a = rng:NextNumber(0, 2 * pi)
	local dir = V3(math.cos(a), 0, math.sin(a))
	local pa, pb = x - dir.X * len / 2, z - dir.Z * len / 2
	local qa, qb = x + dir.X * len / 2, z + dir.Z * len / 2
	local A = V3(pa, ground(pa, pb) + d * 0.32, pb)
	local B = V3(qa, ground(qa, qb) + d * 0.32, qb)
	local bark = vary(C.deadWood, 0.01, 0.06, 0.08)
	local log = Build.cylinderBetween(A, B, d, { Name = "Log", Material = M.Wood, Color = bark, Parent = m })
	log.CanQuery = false
	local axis = (B - A).Unit
	for _, e in { { A, -1 }, { B, 1 } } do
		Build.cylinderBetween(e[1] + axis * (e[2] * 0.02), e[1] + axis * (e[2] * 0.14), d * 0.86, {
			Name = "CutFace",
			Material = M.Wood,
			Color = vary(C.cutWood, 0.01, 0.06, 0.08),
			decor = true,
			Parent = m,
		})
	end
	-- Moss along the top and a broken branch stub.
	local mid = (A + B) / 2
	local mossCf = CFrame.lookAt(mid + UP * (d * 0.42), mid + UP * (d * 0.42) + axis)
	Build.part({
		Name = "Moss",
		Size = V3(d * 0.6, 0.25, len * rng:NextNumber(0.4, 0.7)),
		CFrame = mossCf * CFrame.new(0, 0, rng:NextNumber(-len * 0.15, len * 0.15)),
		Material = M.LeafyGrass,
		Color = vary(C.moss, 0.02, 0.06, 0.08),
		decor = true,
		Parent = m,
	})
	local stubBase = A:Lerp(B, rng:NextNumber(0.25, 0.75))
	local side = axis:Cross(UP).Unit * (if rng:NextNumber() < 0.5 then 1 else -1)
	limb(m, stubBase, stubBase + side * (d * 0.9) + UP * (d * 0.9), d * 0.32, vary(bark, 0.01, 0.04, 0.06))
	return m
end

local function buildStump(parent: Instance, x: number, z: number, s: number)
	local m = Build.model("Stump", parent)
	local d = rng:NextNumber(2.6, 3.6) * s
	local h = rng:NextNumber(1.6, 2.6) * s
	local gy = ground(x, z)
	local cf = CFrame.new(x, gy - 0.4, z) * tilt(3)
	local stump = Build.cylinder({
		Name = "Stump",
		Height = h + 0.4,
		Diameter = d,
		CFrame = cf * CFrame.new(0, (h + 0.4) / 2, 0),
		Material = M.Wood,
		Color = vary(C.oakBark, 0.01, 0.06, 0.08),
		Parent = m,
	})
	stump.CanQuery = false
	Build.cylinder({
		Name = "CutFace",
		Height = 0.12,
		Diameter = d * 0.84,
		CFrame = cf * CFrame.new(0, h + 0.42, 0),
		Material = M.Wood,
		Color = vary(C.cutWood, 0.01, 0.06, 0.1),
		decor = true,
		Parent = m,
	})
	local a0 = rng:NextNumber(0, 2 * pi)
	for i = 0, 2 do
		local a = a0 + i * 2.09
		local dir = V3(math.cos(a), 0, math.sin(a))
		local base = V3(x, gy, z)
		limb(m, base + UP * (h * 0.7) + dir * (d * 0.3), base - UP * 0.3 + dir * (d * 0.95), d * 0.34, vary(C.oakBark, 0.01, 0.05, 0.1))
	end
	if rng:NextNumber() < 0.6 then
		Build.ball({
			Name = "Moss",
			Diameter = d * 0.55,
			CFrame = cf * CFrame.new(d * 0.32, h * 0.35, 0),
			Material = M.LeafyGrass,
			Color = vary(C.moss, 0.02, 0.06, 0.08),
			decor = true,
			Parent = m,
		})
	end
	return m
end

local function rockColor(): Color3
	local r = rng:NextNumber()
	if r < 0.5 then
		return vary(C.stone, 0.01, 0.04, 0.08)
	elseif r < 0.8 then
		return vary(C.stoneDark, 0.01, 0.04, 0.08)
	end
	return vary(C.slate, 0.01, 0.04, 0.06)
end

local ROCK_MATERIALS = { M.Rock, M.Rock, M.Slate, M.Basalt, M.Limestone }

-- Mossy boulder: two or three interlocking rotated blocks with a moss cap.
local function buildBoulder(parent: Instance, x: number, z: number, s: number, mossy: boolean)
	local m = Build.model("Boulder", parent)
	local gy = ground(x, z)
	local material = ROCK_MATERIALS[rng:NextInteger(1, #ROCK_MATERIALS)]
	local color = rockColor()
	local topY = gy
	for i = 1, rng:NextInteger(2, 3) do
		local size = V3(rng:NextNumber(3.5, 6.5), rng:NextNumber(2.5, 4.5), rng:NextNumber(3.5, 6)) * s
		local off = if i == 1 then Vector3.zero else V3(rng:NextNumber(-1.8, 1.8), rng:NextNumber(-0.6, 0.4), rng:NextNumber(-1.8, 1.8)) * s
		local cf = CFrame.new(V3(x, gy + size.Y * 0.25, z) + off)
			* CFrame.Angles(rng:NextNumber(-0.5, 0.5), rng:NextNumber(0, 2 * pi), rng:NextNumber(-0.5, 0.5))
		local p = Build.part({
			Name = "Rock",
			Size = size,
			CFrame = cf,
			Material = material,
			Color = vary(color, 0.01, 0.03, 0.06),
			Parent = m,
		})
		p.CanQuery = false
		if i > 1 then
			p.CastShadow = false
		end
		topY = max(topY, gy + size.Y * 0.25 + off.Y + size.Y * 0.4)
	end
	if mossy then
		local d = rng:NextNumber(2.4, 3.8) * s
		Build.ball({
			Name = "Moss",
			Diameter = d,
			CFrame = CFrame.new(x + rng:NextNumber(-0.8, 0.8) * s, topY - d * 0.3, z + rng:NextNumber(-0.8, 0.8) * s),
			Material = M.LeafyGrass,
			Color = vary(C.moss, 0.02, 0.06, 0.08),
			decor = true,
			Parent = m,
		})
	end
	return m
end

local function buildStoneCluster(parent: Instance, x: number, z: number)
	local m = Build.model("Stones", parent)
	for _ = 1, rng:NextInteger(3, 5) do
		local px, pz = x + rng:NextNumber(-2.5, 2.5), z + rng:NextNumber(-2.5, 2.5)
		local size = V3(rng:NextNumber(0.8, 2), rng:NextNumber(0.5, 1.2), rng:NextNumber(0.8, 1.8))
		Build.part({
			Name = "Stone",
			Size = size,
			CFrame = CFrame.new(px, ground(px, pz) + size.Y * 0.2, pz) * CFrame.Angles(rng:NextNumber(-0.4, 0.4), rng:NextNumber(0, 6.28), rng:NextNumber(-0.4, 0.4)),
			Material = ROCK_MATERIALS[rng:NextInteger(1, #ROCK_MATERIALS)],
			Color = rockColor(),
			decor = true,
			Parent = m,
		})
	end
	return m
end

-- An old dry-stone wall following points (ground XZ), with an optional gap.
local function buildWall(parent: Instance, pts: { Vector3 }, gapAt: number?)
	local m = Build.model("StoneWall", parent)
	local total = 0
	local lengths = {}
	for i = 1, #pts - 1 do
		lengths[i] = (pts[i + 1] - pts[i]).Magnitude
		total += lengths[i]
	end
	local function at(d: number): (Vector3, Vector3)
		for i = 1, #pts - 1 do
			if d <= lengths[i] or i == #pts - 1 then
				local t = math.clamp(d / lengths[i], 0, 1)
				return pts[i]:Lerp(pts[i + 1], t), (pts[i + 1] - pts[i]).Unit
			end
			d -= lengths[i]
		end
		return pts[#pts], (pts[#pts] - pts[#pts - 1]).Unit
	end
	local step = 3.1
	local d = 0
	local gapFrom = if gapAt then gapAt * total - 3 else -1
	local gapTo = if gapAt then gapAt * total + 3 else -1
	while d < total do
		if not (d > gapFrom and d < gapTo) then
			local p, dir = at(d)
			local gy = ground(p.X, p.Z)
			local base = CFrame.lookAt(V3(p.X, gy, p.Z), V3(p.X, gy, p.Z) + dir)
			-- Bottom course (large stones)
			local s1 = V3(2.4 + rng:NextNumber(0, 0.4), 1.4, step + rng:NextNumber(0.1, 0.5))
			local b = Build.part({
				Name = "WallStone",
				Size = s1,
				CFrame = base * CFrame.new(rng:NextNumber(-0.1, 0.1), 0.45, 0) * tilt(3),
				Material = if rng:NextNumber() < 0.7 then M.Rock else M.Slate,
				Color = rockColor(),
				Parent = m,
			})
			b.CanQuery = false
			-- Second course, offset half a stone
			local s2 = V3(2.1, 1.15, step * rng:NextNumber(0.9, 1.1))
			local mid = Build.part({
				Name = "WallStone",
				Size = s2,
				CFrame = base * CFrame.new(rng:NextNumber(-0.12, 0.12), 1.65, step / 2) * tilt(3),
				Material = M.Rock,
				Color = rockColor(),
				Parent = m,
			})
			mid.CanQuery = false
			-- Coping stones on edge
			Build.part({
				Name = "Coping",
				Size = V3(2.3, 0.75, step * 0.95),
				CFrame = base * CFrame.new(0, 2.55, rng:NextNumber(-0.2, 0.2)) * CFrame.Angles(rng:NextNumber(-0.12, 0.12), 0, rng:NextNumber(-0.08, 0.08)),
				Material = if rng:NextNumber() < 0.5 then M.Slate else M.Rock,
				Color = rockColor(),
				decor = true,
				Parent = m,
			})
			if rng:NextNumber() < 0.14 then
				Build.part({
					Name = "Moss",
					Size = V3(1.8, 0.2, rng:NextNumber(1.2, 2.6)),
					CFrame = base * CFrame.new(0, 3.0, 0) * tilt(4),
					Material = M.LeafyGrass,
					Color = vary(C.moss, 0.02, 0.06, 0.08),
					decor = true,
					Parent = m,
				})
			end
		end
		d += step
	end
	-- A wooden stile over the gap.
	if gapAt then
		local p, dir = at(gapAt * total)
		local gy = ground(p.X, p.Z)
		local base = CFrame.lookAt(V3(p.X, gy, p.Z), V3(p.X, gy, p.Z) + dir)
		for _, side in { -2.6, 2.6 } do
			Build.part({
				Name = "StilePost",
				Size = V3(0.6, 4.6, 0.6),
				CFrame = base * CFrame.new(0, 1.9, side) * tilt(2),
				Material = M.Wood,
				Color = vary(C.plank, 0.01, 0.06, 0.1),
				Parent = m,
			})
		end
		Build.part({
			Name = "StileRail",
			Size = V3(0.4, 0.4, 6.0),
			CFrame = base * CFrame.new(0, 3.9, 0),
			Material = M.Wood,
			Color = vary(lerpColor(C.plank, rgb(176, 150, 118), 0.4), 0.01, 0.04, 0.06),
			decor = true,
			Parent = m,
		})
		for _, side in { -1, 1 } do
			for k = 1, 2 do
				local step = Build.part({
					Name = "StileStep",
					Size = V3(1.1, 0.3, 4.6),
					CFrame = base * CFrame.new(side * (2.4 - k * 0.8), 0.7 * k, 0) * tilt(1.5),
					Material = M.WoodPlanks,
					Color = vary(C.plank, 0.01, 0.06, 0.1),
					Parent = m,
				})
				step.CanQuery = false
			end
		end
	end
	return m
end

-------------------------------------------------------------------------------
-- Ambient particles (built-in textures, low rates)
-------------------------------------------------------------------------------
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"

local function emitterPart(parent: Instance, name: string, cf: CFrame, size: Vector3): Part
	return Build.part({
		Name = name,
		Size = size,
		CFrame = cf,
		Transparency = 1,
		decor = true,
		Parent = parent,
	})
end

local function addButterflies(parent: Instance, pos: Vector3)
	local p = emitterPart(parent, "Butterflies", CFrame.new(pos + UP * 2.5), V3(24, 3, 24))
	local e = Instance.new("ParticleEmitter")
	e.Name = "Butterflies"
	e.Texture = SPARKLE
	e.Shape = Enum.ParticleEmitterShape.Box
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	e.Rate = 1.5
	e.Lifetime = NumberRange.new(4, 7)
	e.Speed = NumberRange.new(0.8, 2)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Acceleration = V3(0, 0.15, 0)
	e.Drag = 0.6
	e.RotSpeed = NumberRange.new(-120, 120)
	e.Rotation = NumberRange.new(0, 360)
	e.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.22),
		NumberSequenceKeypoint.new(0.5, 0.32),
		NumberSequenceKeypoint.new(1, 0.22),
	})
	e.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.15, 0.1),
		NumberSequenceKeypoint.new(0.85, 0.1),
		NumberSequenceKeypoint.new(1, 1),
	})
	e.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, rgb(255, 236, 170)),
		ColorSequenceKeypoint.new(0.5, rgb(255, 196, 120)),
		ColorSequenceKeypoint.new(1, rgb(250, 250, 236)),
	})
	e.LightInfluence = 1
	e.LightEmission = 0.1
	e.Parent = p
end

local function addFireflies(parent: Instance, pos: Vector3, size: Vector3)
	local p = emitterPart(parent, "Fireflies", CFrame.new(pos + UP * 3), size)
	local e = Instance.new("ParticleEmitter")
	e.Name = "Fireflies"
	e.Texture = SPARKLE
	e.Shape = Enum.ParticleEmitterShape.Box
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	e.Rate = 3
	e.Lifetime = NumberRange.new(3, 6)
	e.Speed = NumberRange.new(0.3, 1)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Drag = 1
	e.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.1),
		NumberSequenceKeypoint.new(0.5, 0.28),
		NumberSequenceKeypoint.new(1, 0.1),
	})
	e.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.3, 0.2),
		NumberSequenceKeypoint.new(0.7, 0.2),
		NumberSequenceKeypoint.new(1, 1),
	})
	e.Color = ColorSequence.new(rgb(255, 214, 120))
	e.LightEmission = 1
	e.LightInfluence = 0
	e.Parent = p
end

local function addLeafFall(parent: Instance, pos: Vector3)
	local p = emitterPart(parent, "LeafFall", CFrame.new(pos), V3(50, 2, 50))
	local e = Instance.new("ParticleEmitter")
	e.Name = "LeafFall"
	e.Texture = SPARKLE
	e.Shape = Enum.ParticleEmitterShape.Box
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	e.Rate = 2
	e.Lifetime = NumberRange.new(7, 11)
	e.Speed = NumberRange.new(0.5, 1.5)
	e.SpreadAngle = Vector2.new(60, 60)
	e.EmissionDirection = Enum.NormalId.Bottom
	e.Acceleration = V3(0.6, -1.2, 0.3)
	e.Drag = 0.8
	e.RotSpeed = NumberRange.new(-90, 90)
	e.Rotation = NumberRange.new(0, 360)
	e.Size = NumberSequence.new(0.35)
	e.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.1, 0.15),
		NumberSequenceKeypoint.new(0.85, 0.15),
		NumberSequenceKeypoint.new(1, 1),
	})
	e.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, rgb(196, 160, 64)),
		ColorSequenceKeypoint.new(0.5, rgb(184, 112, 52)),
		ColorSequenceKeypoint.new(1, rgb(132, 150, 64)),
	})
	e.LightInfluence = 1
	e.Parent = p
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
function Nature.build(parent: Instance)
	rng = Random.new(SEED)
	local root = Build.model("Nature", parent)
	local F = {
		trees = Build.folder("Trees", root),
		bushes = Build.folder("Bushes", root),
		hedges = Build.folder("Hedgerows", root),
		flowers = Build.folder("Flowers", root),
		grass = Build.folder("TallGrass", root),
		forestFloor = Build.folder("ForestFloor", root),
		water = Build.folder("WaterPlants", root),
		rocks = Build.folder("Rocks", root),
		walls = Build.folder("StoneWalls", root),
		wood = Build.folder("DeadWood", root),
		ambient = Build.folder("Ambient", root),
		boundary = Build.folder("Boundary", root),
	}

	local treeSpots = {} -- for undergrowth around trees
	local function chooseSpecies(x: number, z: number, dR: number, h: number): string
		local dw = Terrain.distanceToWater(x, z)
		if dw < 26 and rng:NextNumber() < 0.7 then
			return "willow"
		end
		local pineBias = smoothstep(880, 1150, dR) * 0.55 + (if h > 40 then 0.25 else 0)
		local r = rng:NextNumber()
		if r < 0.12 + pineBias then
			return "pine"
		elseif r < 0.12 + pineBias + 0.26 then
			return "birch"
		end
		return "oak"
	end

	local function plantTree(species: string, x: number, z: number, s: number, near: boolean)
		local pos = groundPoint(x, z)
		local autumn = rng:NextNumber() < 0.05
		if species == "pine" then
			buildPine(F.trees, pos, s, near)
		elseif species == "birch" then
			buildBirch(F.trees, pos, s, near, autumn)
		elseif species == "willow" then
			buildWillow(F.trees, pos, s)
		else
			buildOak(F.trees, pos, s, near, autumn)
		end
		table.insert(treeSpots, { x = x, z = z, s = s, near = near, species = species })
		Build.throttle(60)
	end

	---------------------------------------------------------------------------
	-- 1. Forest ring (jittered grid, thickening outward, with clearings)
	---------------------------------------------------------------------------
	local SP = 54
	for gx = -WORLD_HALF, WORLD_HALF - SP, SP do
		for gz = -WORLD_HALF, WORLD_HALF - SP, SP do
			local x = gx + rng:NextNumber(4, SP - 4)
			local z = gz + rng:NextNumber(4, SP - 4)
			local dR = Terrain.roundedDistance(x, z)
			local dSq = max(abs(x), abs(z))
			local density = smoothstep(735, 900, dR)
			if Terrain.noise(x / 160 + 50, z / 160 - 20, 2) > 0.5 then
				density *= 0.3 -- forest glades
			end
			local roll = rng:NextNumber()
			if dSq > 700 and roll < density * 0.97 and free(x, z, 22, 9) and Terrain.laneDistance(x, z) > 16 and Terrain.slopeAt(x, z) < 0.9 then
				local h = ground(x, z)
				local species = chooseSpecies(x, z, dR, h)
				local near = dR < 905
				local s = rng:NextNumber(0.95, 1.5)
				plantTree(species, x, z, s, near)
			end
		end
	end

	---------------------------------------------------------------------------
	-- 2. Meadow tree clusters near the village
	---------------------------------------------------------------------------
	local clusters = 0
	local tries = 0
	local clusterCenters = {}
	while clusters < 26 and tries < 2000 do
		tries += 1
		local x = rng:NextNumber(-900, 900)
		local z = rng:NextNumber(-900, 900)
		local dR = Terrain.roundedDistance(x, z)
		local dSq = max(abs(x), abs(z))
		if dSq > 700 and dR < 880 and free(x, z, 40, 14) and Terrain.laneDistance(x, z) > 30 then
			clusters += 1
			table.insert(clusterCenters, V3(x, 0, z))
			local n = rng:NextInteger(1, 5)
			for k = 1, n do
				local a = rng:NextNumber(0, 2 * pi)
				local r = if k == 1 then 0 else rng:NextNumber(12, 26)
				local tx, tz = x + math.cos(a) * r, z + math.sin(a) * r
				if free(tx, tz, 26, 9) and Terrain.laneDistance(tx, tz) > 16 then
					local sr = rng:NextNumber()
					local species = if sr < 0.55 then "oak" elseif sr < 0.85 then "birch" else "pine"
					if Terrain.distanceToWater(tx, tz) < 26 then
						species = "willow"
					end
					local s = if k == 1 then rng:NextNumber(1.15, 1.55) else rng:NextNumber(0.75, 1.2)
					plantTree(species, tx, tz, s, true)
				end
			end
		end
	end

	-- Willows along the main pond and the stream.
	for _, pond in Terrain.PONDS do
		for i = 1, 5 do
			local a = i * (2 * pi / 5) + rng:NextNumber(-0.4, 0.4)
			local r = pond.outer + rng:NextNumber(8, 18)
			local x, z = pond.x + math.cos(a) * r, pond.z + math.sin(a) * r
			if free(x, z, 22, 8) then
				plantTree("willow", x, z, rng:NextNumber(1, 1.35), true)
			end
		end
	end
	for i = 20, #Terrain.STREAM, 34 do
		local s = Terrain.STREAM[i]
		local side = if (i // 34) % 2 == 0 then 1 else -1
		local x, z = s.x + side * rng:NextNumber(14, 20), s.z + rng:NextNumber(-6, 6)
		if free(x, z, 22, 8) then
			plantTree(if rng:NextNumber() < 0.6 then "willow" else "birch", x, z, rng:NextNumber(0.9, 1.25), true)
		end
	end

	---------------------------------------------------------------------------
	-- 3. Bushes: under meadow trees, along the forest edge, in the forest
	---------------------------------------------------------------------------
	for _, t in treeSpots do
		if t.near and rng:NextNumber() < 0.45 then
			for _ = 1, rng:NextInteger(1, 2) do
				local a = rng:NextNumber(0, 2 * pi)
				local r = rng:NextNumber(5, 9) * t.s
				local x, z = t.x + math.cos(a) * r, t.z + math.sin(a) * r
				if free(x, z, 6, 3) then
					buildBush(F.bushes, groundPoint(x, z), rng:NextNumber(0.8, 1.3), rng:NextNumber() < 0.25)
				end
			end
		end
	end
	local placed = 0
	tries = 0
	while placed < 110 and tries < 3000 do
		tries += 1
		local x, z = rng:NextNumber(-WORLD_HALF, WORLD_HALF), rng:NextNumber(-WORLD_HALF, WORLD_HALF)
		local dR = Terrain.roundedDistance(x, z)
		if dR > 715 and dR < 1000 and max(abs(x), abs(z)) > 690 and free(x, z, 12, 4) then
			placed += 1
			local inForest = dR > 900
			buildBush(F.bushes, groundPoint(x, z), rng:NextNumber(0.8, 1.4), rng:NextNumber() < 0.3, if inForest then 3 else nil)
			Build.throttle(80)
		end
	end

	---------------------------------------------------------------------------
	-- 4. Hedgerows along the country lanes (with field gates left as gaps)
	---------------------------------------------------------------------------
	local H = WorldLayout.VILLAGE_HALF
	for _, lane in WorldLayout.PATHS do
		local outside = max(abs(lane.b.X), abs(lane.b.Z)) > H + 1
		if outside then
			local dir = (lane.b - lane.a).Unit
			local side = V3(-dir.Z, 0, dir.X)
			for _, sgn in { -1, 1 } do
				local off = side * (sgn * (lane.width / 2 + 20))
				local d = 50
				while d < 250 do
					local len = rng:NextNumber(36, 62)
					local a = lane.a + dir * d + off
					local b = lane.a + dir * min(d + len, 252) + off
					local mid = (a + b) / 2
					if free(a.X, a.Z, 4, 6) and free(b.X, b.Z, 4, 6) and free(mid.X, mid.Z, 4, 6) then
						buildHedge(F.hedges, a, b)
					end
					d += len + rng:NextNumber(10, 18) -- gap for a field gate
				end
			end
		end
	end

	---------------------------------------------------------------------------
	-- 5. Wildflowers: village-edge belt, lane sides, meadow, pond shores
	---------------------------------------------------------------------------
	local patchCenters = {}
	local function tryPatch(x: number, z: number, radius: number, count: number)
		if free(x, z, 2, 3) and Terrain.slopeAt(x, z) < 0.5 then
			buildFlowerPatch(F.flowers, x, z, radius, count)
			table.insert(patchCenters, groundPoint(x, z))
			Build.throttle(10)
			return true
		end
		return false
	end
	-- Belt around the village square (the first thing players see over the edge).
	placed, tries = 0, 0
	while placed < 46 and tries < 2000 do
		tries += 1
		local edge = VILLAGE_EDGE + rng:NextNumber(10, 110)
		local along = rng:NextNumber(-edge, edge)
		local sideIdx = rng:NextInteger(1, 4)
		local x, z
		if sideIdx == 1 then
			x, z = along, -edge
		elseif sideIdx == 2 then
			x, z = along, edge
		elseif sideIdx == 3 then
			x, z = -edge, along
		else
			x, z = edge, along
		end
		if tryPatch(x, z, rng:NextNumber(4, 8), rng:NextInteger(8, 14)) then
			placed += 1
		end
	end
	-- Along both sides of each lane.
	for _, lane in WorldLayout.PATHS do
		local outside = max(abs(lane.b.X), abs(lane.b.Z)) > H + 1
		if outside then
			local dir = (lane.b - lane.a).Unit
			local side = V3(-dir.Z, 0, dir.X)
			for _ = 1, 7 do
				local p = lane.a + dir * rng:NextNumber(20, 250) + side * ((if rng:NextNumber() < 0.5 then -1 else 1) * rng:NextNumber(13, 17))
				tryPatch(p.X, p.Z, rng:NextNumber(3, 5), rng:NextInteger(6, 10))
			end
		end
	end
	-- Scattered meadow patches and forest-glade patches.
	placed, tries = 0, 0
	while placed < 26 and tries < 2000 do
		tries += 1
		local x, z = rng:NextNumber(-1000, 1000), rng:NextNumber(-1000, 1000)
		if Terrain.roundedDistance(x, z) < 1000 and tryPatch(x, z, rng:NextNumber(4, 9), rng:NextInteger(8, 14)) then
			placed += 1
		end
	end
	-- Pond shores
	for _, pond in Terrain.PONDS do
		for i = 1, 4 do
			local a = i * (pi / 2) + rng:NextNumber(-0.5, 0.5)
			local r = pond.outer + rng:NextNumber(4, 12)
			tryPatch(pond.x + math.cos(a) * r, pond.z + math.sin(a) * r, 4, 9)
		end
	end

	---------------------------------------------------------------------------
	-- 6. Tall grass tufts
	---------------------------------------------------------------------------
	placed, tries = 0, 0
	while placed < 120 and tries < 3000 do
		tries += 1
		local edge = VILLAGE_EDGE + rng:NextNumber(4, 140)
		local along = rng:NextNumber(-edge, edge)
		local k = rng:NextInteger(1, 4)
		local x = if k == 1 then along elseif k == 2 then along elseif k == 3 then -edge else edge
		local z = if k == 1 then -edge elseif k == 2 then edge else along
		if free(x, z, 1, 2) then
			buildTuft(F.grass, x, z)
			placed += 1
		end
	end
	for _, t in treeSpots do
		if t.near and rng:NextNumber() < 0.4 then
			local a = rng:NextNumber(0, 2 * pi)
			local r = rng:NextNumber(2.5, 4) * t.s
			local x, z = t.x + math.cos(a) * r, t.z + math.sin(a) * r
			if free(x, z, 1, 2) then
				buildTuft(F.grass, x, z, 1.1)
			end
		end
	end

	---------------------------------------------------------------------------
	-- 7. Forest floor: ferns, mushrooms, logs, stumps
	---------------------------------------------------------------------------
	placed, tries = 0, 0
	while placed < 85 and tries < 4000 do
		tries += 1
		local x, z = rng:NextNumber(-WORLD_HALF, WORLD_HALF), rng:NextNumber(-WORLD_HALF, WORLD_HALF)
		local dR = Terrain.roundedDistance(x, z)
		if dR > 800 and dR < 1120 and free(x, z, 14, 4) and Terrain.slopeAt(x, z) < 0.7 then
			placed += 1
			buildFern(F.forestFloor, x, z, rng:NextNumber(0.8, 1.3))
			if rng:NextNumber() < 0.5 then
				buildFern(F.forestFloor, x + rng:NextNumber(-4, 4), z + rng:NextNumber(-4, 4), rng:NextNumber(0.7, 1.1))
			end
			Build.throttle(40)
		end
	end
	placed, tries = 0, 0
	while placed < 34 and tries < 3000 do
		tries += 1
		local x, z = rng:NextNumber(-WORLD_HALF, WORLD_HALF), rng:NextNumber(-WORLD_HALF, WORLD_HALF)
		local dR = Terrain.roundedDistance(x, z)
		if dR > 760 and dR < 1100 and free(x, z, 10, 6) and Terrain.slopeAt(x, z) < 0.35 then
			placed += 1
			if rng:NextNumber() < 0.55 then
				buildLog(F.wood, x, z, rng:NextNumber(0.85, 1.3))
			else
				buildStump(F.wood, x, z, rng:NextNumber(0.8, 1.3))
			end
			if rng:NextNumber() < 0.7 then
				buildMushrooms(F.forestFloor, x + rng:NextNumber(-4, 4), z + rng:NextNumber(-4, 4))
			end
		end
	end
	placed, tries = 0, 0
	while placed < 26 and tries < 3000 do
		tries += 1
		local x, z = rng:NextNumber(-WORLD_HALF, WORLD_HALF), rng:NextNumber(-WORLD_HALF, WORLD_HALF)
		local dR = Terrain.roundedDistance(x, z)
		if dR > 820 and dR < 1150 and free(x, z, 10, 4) then
			placed += 1
			buildMushrooms(F.forestFloor, x, z)
		end
	end

	---------------------------------------------------------------------------
	-- 8. Rocks: mossy boulders and stone clusters
	---------------------------------------------------------------------------
	placed, tries = 0, 0
	while placed < 90 and tries < 4000 do
		tries += 1
		local x, z = rng:NextNumber(-WORLD_HALF, WORLD_HALF), rng:NextNumber(-WORLD_HALF, WORLD_HALF)
		local dR = Terrain.roundedDistance(x, z)
		if dR > 720 and free(x, z, 14, 5) then
			placed += 1
			local s = if dR > 950 then rng:NextNumber(1, 2.2) else rng:NextNumber(0.6, 1.3)
			buildBoulder(F.rocks, x, z, s, rng:NextNumber() < 0.7)
			if rng:NextNumber() < 0.5 then
				buildStoneCluster(F.rocks, x + rng:NextNumber(-6, 6), z + rng:NextNumber(-6, 6))
			end
			if dR < 950 and rng:NextNumber() < 0.6 then
				buildTuft(F.grass, x + rng:NextNumber(-3, 3), z + rng:NextNumber(-3, 3))
			end
		end
	end
	-- Rocks around outcrops on the hills
	for i, o in Terrain.OUTCROPS do
		if i % 5 == 0 then
			local x, z = o.x + rng:NextNumber(-o.r - 4, o.r + 4), o.z + rng:NextNumber(-o.r - 4, o.r + 4)
			if free(x, z, 10, 4) then
				buildStoneCluster(F.rocks, x, z)
			end
		end
	end

	---------------------------------------------------------------------------
	-- 9. Old dry-stone walls with a stile, out in the meadow
	---------------------------------------------------------------------------
	local walls = 0
	tries = 0
	while walls < 6 and tries < 600 do
		tries += 1
		local x, z = rng:NextNumber(-960, 960), rng:NextNumber(-960, 960)
		local dR = Terrain.roundedDistance(x, z)
		if dR > 720 and dR < 960 and max(abs(x), abs(z)) > 700 then
			-- Run roughly tangential to the village so it reads as an old field boundary.
			local radial = V3(x, 0, z).Unit
			local tangent = V3(-radial.Z, 0, radial.X)
			local len = rng:NextNumber(55, 110)
			local pts = {}
			local ok = true
			local n = 5
			for k = 0, n do
				local t = k / n - 0.5
				local bend = math.sin(k * 1.3 + rng:NextNumber(0, 0.6)) * 4
				local p = V3(x, 0, z) + tangent * (t * len) + radial * bend
				if not free(p.X, p.Z, 8, 6) or Terrain.slopeAt(p.X, p.Z) > 0.35 then
					ok = false
					break
				end
				table.insert(pts, p)
			end
			if ok then
				walls += 1
				buildWall(F.walls, pts, if walls % 2 == 1 then rng:NextNumber(0.35, 0.65) else nil)
				-- Ground contact: grass tufts and a flower clump along the wall.
				for _ = 1, 4 do
					local p = pts[rng:NextInteger(1, #pts)]
					buildTuft(F.grass, p.X + rng:NextNumber(-2.5, 2.5), p.Z + rng:NextNumber(-2.5, 2.5))
				end
			end
		end
	end

	---------------------------------------------------------------------------
	-- 10. Water plants: reeds and cattails at the edges, lily pads on ponds
	---------------------------------------------------------------------------
	for _, pond in Terrain.PONDS do
		for _, lobe in pond.lobes do
			local steps = math.floor(lobe.wr * 2 * pi / 7)
			for k = 1, steps do
				local a = k * (2 * pi / steps) + rng:NextNumber(-0.1, 0.1)
				local r = lobe.wr + rng:NextNumber(-0.5, 1.5)
				local x, z = lobe.x + math.cos(a) * r, lobe.z + math.sin(a) * r
				-- Only on the true outer edge (not inside a neighbouring lobe's water).
				if not Terrain.isWater(x + math.cos(a) * 1.5, z + math.sin(a) * 1.5) and rng:NextNumber() < 0.55 then
					buildReeds(F.water, V3(x, pond.level, z))
				end
			end
		end
		local lilies = 0
		tries = 0
		while lilies < 26 and tries < 400 do
			tries += 1
			local lobe = pond.lobes[rng:NextInteger(1, #pond.lobes)]
			local a = rng:NextNumber(0, 2 * pi)
			local r = rng:NextNumber(0.3, 0.92) * lobe.wr
			local x, z = lobe.x + math.cos(a) * r, lobe.z + math.sin(a) * r
			if Terrain.isWater(x, z) and Terrain.distanceToWater(x, z) < -2 then
				lilies += 1
				buildLily(F.water, x, z, pond.level)
				-- small clusters
				if rng:NextNumber() < 0.5 then
					buildLily(F.water, x + rng:NextNumber(-2.5, 2.5), z + rng:NextNumber(-2.5, 2.5), pond.level)
				end
			end
		end
		addFireflies(F.ambient, V3(pond.x, pond.level, pond.z), V3(pond.outer * 1.6, 4, pond.outer * 1.6))
	end
	-- Stream banks
	local stream = Terrain.STREAM
	for i = 3, #stream - 3, 5 do
		local s = stream[i]
		local nxt = stream[i + 1]
		local dir = V3(nxt.x - s.x, 0, nxt.z - s.z)
		if dir.Magnitude > 0.01 then
			dir = dir.Unit
			local side = V3(-dir.Z, 0, dir.X)
			local sgn = if rng:NextNumber() < 0.5 then 1 else -1
			local wr = s.r * 0.866
			local p = V3(s.x, 0, s.z) + side * (sgn * (wr + rng:NextNumber(-0.3, 1.2)))
			if rng:NextNumber() < 0.6 then
				buildReeds(F.water, V3(p.X, s.level, p.Z))
			end
			if rng:NextNumber() < 0.2 then
				local q = V3(s.x, 0, s.z) + side * (sgn * (wr + rng:NextNumber(4, 7)))
				if free(q.X, q.Z, 2, 2) then
					buildFlowerPatch(F.flowers, q.X, q.Z, 3, 6)
				end
			end
			if rng:NextNumber() < 0.15 then
				local q = V3(s.x, 0, s.z) + side * (-sgn * (wr + rng:NextNumber(2, 4)))
				if free(q.X, q.Z, 2, 1) then
					buildBoulder(F.rocks, q.X, q.Z, rng:NextNumber(0.4, 0.7), true)
				end
			end
		end
	end

	---------------------------------------------------------------------------
	-- 11. Ambient life
	---------------------------------------------------------------------------
	for i, p in patchCenters do
		if i % 7 == 1 then
			addButterflies(F.ambient, p)
		end
	end
	local leafSpots = 0
	for i, t in treeSpots do
		if leafSpots < 10 and i % 37 == 0 and t.species ~= "pine" then
			leafSpots += 1
			addLeafFall(F.ambient, groundPoint(t.x, t.z) + UP * (16 * t.s))
		end
	end

	---------------------------------------------------------------------------
	-- 12. Invisible boundary walls
	---------------------------------------------------------------------------
	local B = WorldLayout.BOUNDARY_HALF
	local wallHeight = 700
	local halfLen = B + 4
	for _, axis in { "x", "z" } do
		for _, sgn in { -1, 1 } do
			for _, part in { -1, 1 } do
				-- Two halves per side (a part may be at most 2048 studs long).
				local along = part * halfLen / 2
				local cf, size
				if axis == "x" then
					cf = CFrame.new(sgn * (B + 2), wallHeight / 2 - 100, along)
					size = V3(4, wallHeight, halfLen)
				else
					cf = CFrame.new(along, wallHeight / 2 - 100, sgn * (B + 2))
					size = V3(halfLen, wallHeight, 4)
				end
				Build.part({
					Name = "BoundaryWall",
					Size = size,
					CFrame = cf,
					Transparency = 1,
					CanCollide = true,
					CanQuery = false,
					CastShadow = false,
					Parent = F.boundary,
				})
			end
		end
	end

	return root
end

return Nature
