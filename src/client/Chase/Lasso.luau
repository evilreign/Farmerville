--!strict
-- The lasso in the success cinematic. The throw itself is the Chase_Lasso
-- clip (assets/animation/chase_r15.py); this draws the rope (RopeMesh) and
-- moves the noose with the clip's markers:
--   LassoSwing  the noose turns overhead WITH the right hand: every frame its
--               angle comes from where the hand is on its circle (no timer),
--               trailing it a little, high above the head, honda at the fist
--   LassoThrow  release: it leaves with the hand's whip and the loop's own
--               swing, bending onto a ballistic arc solved to land on the
--               animal's neck exactly when the clip reaches LassoTight
--   LassoTight  it cinches round the neck and the rope pulls nearly straight
-- The rope from the fist to the noose is a Verlet chain (gravity, damping,
-- length constraints) that pays out during the flight and tightens in the
-- cinch; a short rope runs from the coil in the left hand to the right hand.
-- Works for any character (the local player's or another player's): it never
-- reads the camera, the GUI or LocalPlayer. After the cinematic the walk-back
-- rope (LeadRopes) takes over.
--
--   local lasso = Lasso.new(character, animal, parent, tier?)
--   lasso:swing() / lasso:throw() / lasso:tight() / lasso:update(dt) / lasso:destroy()

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Animals = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Animals"))
local RopeMesh = require(script.Parent.RopeMesh)
local restWorld = require(script.Parent.BoneRest)
local RopeShape = require(script.Parent.RopeShape)

local Lasso = {}

export type Lasso = {
	swing: (self: Lasso) -> (),
	throw: (self: Lasso) -> (),
	tight: (self: Lasso) -> (),
	update: (self: Lasso, dt: number) -> (),
	destroy: (self: Lasso) -> (),
}

-- Everything worth tuning against a playtest recording. Lengths are studs for
-- a standard-size R15 body (they scale with the character's torso).
local TUNING = {
	-- The swing (LassoSwing to LassoThrow)
	SWING_RADIUS = 1.3, -- noose radius overhead (keep <= RopeMesh.LOOP_MAX_RADIUS, 1.44, or it becomes a rope ring)
	SWING_LIFT = 1.4, -- the noose centre is at least this far above the top of the head
	SWING_TILT = 25, -- degrees: least tilt of the loop, honda side down towards the fist
	SWING_MAX_TILT = 55, -- degrees: most tilt (when the lift needs it)
	SPOKE = 0.2, -- rope between the fist and the honda's tail, outward from the hand
	LOOP_LAG = 0.035, -- s: how far the loop's angle trails the hand's angle
	MAX_SPIN = 40, -- rad/s: fastest the loop may turn round (catches jumps)
	HUB_FOLLOW = 0.3, -- s: low-pass that finds the centre of the hand's circle (torso space)
	OPEN_TIME = 0.18, -- s: the noose opens from OPEN_FROM x radius as the swing starts
	OPEN_FROM = 0.55,
	IDLE_SPIN = 12, -- rad/s: turned by a timer only when the hand isn't circling (no clip: R6)
	-- The throw (LassoThrow to LassoTight)
	THROW_TIME = 0.46, -- s: fallback flight time; normally LassoTight - LassoThrow from AnimationInfo
	GRAVITY = 70, -- studs/s^2 of the flight arc (Roblox's 196 would loop it 5 studs up)
	HAND_GAIN = 0.9, -- share of the fist's velocity at release the noose keeps
	LOOP_GAIN = 0.3, -- share of the loop's own swing velocity it keeps
	MAX_KICK = 22, -- studs/s: most the launch may differ from the solved arc
	LAND_ABOVE = 1.5, -- lands this many neck radii up the neck (round the head), then the cinch pulls it back
	NOOSE_OPEN = 1.6, -- noose radius on landing, in neck radii
	-- The cinch (LassoTight on, through the tug)
	CINCH_SLIDE = 12, -- 1/s: slides back onto the neck
	CINCH_CLOSE = 9, -- 1/s: closes from NOOSE_OPEN to snug
	MAX_THICK = 0.2, -- thickest rope (studs), on any animal at any size; RopeMesh's lead rope is 0.2
	MIN_NOOSE = 0.3, -- smallest noose radius, so a chicken's loop still shows round its neck
	-- The rope (Verlet chain, fist to noose)
	ROPE_POINTS = 20,
	ROPE_GRAVITY = 55, -- studs/s^2
	ROPE_DAMP = 0.985, -- velocity kept per 1/120 s step
	ROPE_ITER = 10, -- constraint passes per step
	ROPE_STEP = 1 / 120, -- s: largest simulation step
	SWING_SLACK = 1.06, -- rope length / fist-to-honda distance while it swings
	FLIGHT_SLACK = 1.1, -- extra rope that pays out behind the flying noose
	PAYOUT_MAX = 1.25, -- most rope paid out, times the release-to-neck distance
	TIGHT_TIME = 0.12, -- s: the slack is hauled in this fast after the cinch
	TIGHT_SAG = 0.012, -- sag left in the tight rope (share of its length)
	-- How much the drawn rope is the smooth hanging curve rather than the chain
	-- (the chain alone sags too much when it is nearly taut)
	SWING_TAUT = 0.6, -- the spoke is pulled straight by the loop
	FLIGHT_TAUT = 0.1,
	TIGHT_TAUT_TIME = 0.18, -- s: the rope settles onto the tight curve
	-- The coil (left hand) to the right hand
	COIL_SAG = 0.4, -- droop of that rope, share of its length
	COIL_POINTS = 8,
	COIL_GRIP_DROP = 0.05, -- the coil model's pivot: this share of the hand's height below the LeftHand centre
	-- The animal's body, for the rope to lie over (not pass through its rump):
	-- an ellipsoid in its bounding box, these shares of the half-size, its
	-- centre BODY_DROP of the height below the box's.
	BODY_WIDTH = 0.9,
	BODY_HEIGHT = 0.65,
	BODY_LENGTH = 0.85,
	BODY_DROP = 0.1,
	BODY_FREE = 2, -- the last this many rope points (by the noose) are left alone
	BODY_FADE = 8, -- and the next this many only partly lifted (RopeShape)
	ROPE_SMOOTH = 12, -- smoothing passes after the rope is pushed out of the body and head
	BODY_CLEAR = 0.6, -- the rope lies this many rope thicknesses over the back
}

local AnimationInfo = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Chase"):WaitForChild("AnimationInfo"))

-- Flight time: the clip's LassoTight minus LassoThrow, so the noose lands as
-- the hands yank the rope (falls back to TUNING.THROW_TIME).
local THROW_TIME = (function(): number
	local info: any = (AnimationInfo :: any).Chase_Lasso
	local tThrow, tTight = nil, nil
	if type(info) == "table" and type(info.markers) == "table" then
		for _, m in info.markers do
			if type(m) == "table" and type(m.time) == "number" then
				if m.name == "LassoThrow" then
					tThrow = m.time
				elseif m.name == "LassoTight" then
					tTight = m.time
				end
			end
		end
	end
	if type(tThrow) == "number" and type(tTight) == "number" and tTight - tThrow > 0.15 and tTight - tThrow < 1.5 then
		return tTight - tThrow
	end
	return TUNING.THROW_TIME
end)()

local UP = Vector3.yAxis

local function finite(v: Vector3): boolean
	return v.X == v.X and v.Y == v.Y and v.Z == v.Z and math.abs(v.X) + math.abs(v.Y) + math.abs(v.Z) < 1e7
end

local function smoothstep(x: number): number
	local u = math.clamp(x, 0, 1)
	return u * u * (3 - 2 * u)
end

-- Exponential follow factor for a time constant.
local function follow(dt: number, tau: number): number
	return if tau > 1e-4 then 1 - math.exp(-dt / tau) else 1
end

-- Where the noose sits on the animal: a function giving the centre and the
-- neck's axis (ring normal) right now, and the ring radius. Everything grows
-- with the animal's Size attribute, so giants get a giant noose.
--   * Measured: Animals.neck(variant) = { centre, axis, radius, noose? } in
--     the Head bone's frame at size 1 (noose: the rope's radius, a little
--     over the fur). The noose follows the head bone as it moves.
--   * Otherwise estimated: the Head bone is the throat latch, where neck
--     meets head; the noose goes a quarter of the way back from it towards the
--     last neck bone (the first "Neck" bone starts inside the shoulders), with
--     a share of the body's width as its radius.
--   * Base (measured.base, Alex 26 Dec: the loop sat "too high up on its
--     neck"): the base of the neck by the shoulders, following that neck bone
--     only, so the head tossing in the tug doesn't move it. The third return
--     is the loop's width over its height there (an upright oval on a
--     horse), and the function's third result the neck's "up" in the loop's
--     plane, for drawing the oval.
function Lasso.neckOf(animal: Model): (() -> (Vector3, Vector3, Vector3?), number, number, number)
	local head: Bone? = nil
	local bones: { [string]: Bone } = {}
	for _, d in animal:GetDescendants() do
		if d:IsA("Bone") then
			if d.Name == "Head" and not head then
				head = d
			end
			bones[d.Name] = bones[d.Name] or d
		end
	end
	local scale = Animals.modelScale(animal)
	-- Animals.neck(variantOrSpecies) knows the variants with their own neck
	-- (the bull, the hog); older Animals modules only have the species entry.
	local variant = animal:GetAttribute("Variant")
	local species = animal:GetAttribute("Species")
	local name = if type(variant) == "string" then variant elseif type(species) == "string" then species else animal.Name
	local animalsAny: any = Animals
	local neckFn = animalsAny.neck :: ((string) -> any)?
	local measured: any = nil
	if neckFn then
		measured = neckFn(name)
	else
		local spec = (Animals.SPECIES :: any)[Animals.speciesOf(name)]
		measured = spec and spec.neck
	end
	local base = if type(measured) == "table" then measured.base else nil
	local baseBone: Bone? = if type(base) == "table" and type(base.bone) == "string" then bones[base.bone] else nil
	if baseBone and typeof(base.restCentre) == "Vector3" and typeof(base.restAxis) == "Vector3" and type(base.noose) == "number" then
		local bb = baseBone :: Bone
		local rest = restWorld(bb)
		local model = animal:GetPivot()
		local worldAt = rest.Position + model:VectorToWorldSpace((base.restCentre :: Vector3) * scale)
		local worldAxis = model:VectorToWorldSpace((base.restAxis :: Vector3).Unit)
		local worldUp = model.UpVector - worldAxis * model.UpVector:Dot(worldAxis)
		worldUp = if worldUp.Magnitude > 1e-3 then worldUp.Unit else model.LookVector
		local lCentre = rest:PointToObjectSpace(worldAt)
		local lAxis = rest:VectorToObjectSpace(worldAxis)
		if base.across == true then
			-- The longer axis runs side to side (the emu's neck there).
			worldUp = worldAxis:Cross(worldUp).Unit
		end
		local lUp = rest:VectorToObjectSpace(worldUp)
		local wide = if type(base.wide) == "number" then math.clamp(base.wide, 0.3, 1) else 1
		-- Nearly round (the emu's 0.89, the birds, the llama): round, so it
		-- keeps the loop piece with its knot instead of a plain rope ring.
		if wide >= 0.85 then
			wide = 1
		end
		-- How far up the neck the open loop lands: clear of the face.
		local land = if type(base.land) == "number" then base.land else TUNING.LAND_ABOVE
		return function(): (Vector3, Vector3, Vector3?)
			local cf = bb.TransformedWorldCFrame
			local at: Vector3 = cf:PointToWorldSpace(lCentre)
			local dir: Vector3 = cf:VectorToWorldSpace(lAxis)
			local up: Vector3 = cf:VectorToWorldSpace(lUp)
			return at, dir, up
		end, math.max((base.noose :: number) * scale, TUNING.MIN_NOOSE), wide, land
	end
	if head and type(measured) == "table" and typeof(measured.centre) == "Vector3" and typeof(measured.axis) == "Vector3" and type(measured.radius) == "number" then
		local centre = measured.centre :: Vector3
		local axis = (measured.axis :: Vector3).Unit
		local r = (if type(measured.noose) == "number" then measured.noose else measured.radius * 1.1) :: number
		local hb = head :: Bone
		-- Prefer the rest-pose offsets (from the Head bone's position, in the
		-- model's own axes): they don't depend on which way the importer
		-- turned the bone, so they hold for every import of the animal. Turn
		-- them into the bone's frame once, from its rest pose.
		local nb: Bone? = if hb.Parent and hb.Parent:IsA("Bone") then hb.Parent :: Bone else nil
		local nCentre, nAxis, nUp = Vector3.zero, Vector3.yAxis, Vector3.zAxis
		-- An oval throat (measured.wide: the frogs, whose body runs straight
		-- into a wide flat head, the crocodile, the cheetah's narrow neck):
		-- its longer half-axis is the noose, up and down unless `across`.
		local wide = if type(measured.wide) == "number" then math.clamp(measured.wide, 0.3, 1) else 1
		if wide >= 0.85 then
			wide = 1
		end
		local hUp: Vector3? = nil
		if typeof(measured.restCentre) == "Vector3" and typeof(measured.restAxis) == "Vector3" then
			local rest = restWorld(hb)
			local model = animal:GetPivot()
			local worldAt = rest.Position + model:VectorToWorldSpace(measured.restCentre * scale)
			local worldAxis = model:VectorToWorldSpace((measured.restAxis :: Vector3).Unit)
			centre = rest:PointToObjectSpace(worldAt) / scale
			axis = rest:VectorToObjectSpace(worldAxis)
			local worldUp = model.UpVector - worldAxis * model.UpVector:Dot(worldAxis)
			worldUp = if worldUp.Magnitude > 1e-3 then worldUp.Unit else model.LookVector
			if measured.across == true then
				worldUp = worldAxis:Cross(worldUp).Unit
			end
			if wide < 1 then
				hUp = rest:VectorToObjectSpace(worldUp)
			end
			if nb then
				local nRest = restWorld(nb)
				nCentre = nRest:PointToObjectSpace(worldAt)
				nAxis = nRest:VectorToObjectSpace(worldAxis)
				nUp = nRest:VectorToObjectSpace(worldUp)
			end
		else
			nb = nil
			wide = 1
		end
		local lUp = hUp
		-- The head's share (Animals Neck.follow); the neck bone has the rest.
		local hw = if type(measured.follow) == "number" then math.clamp(measured.follow, 0, 1) else 0.5
		return function(): (Vector3, Vector3, Vector3?)
			local cf = hb.TransformedWorldCFrame
			local at: Vector3 = cf:PointToWorldSpace(centre * scale)
			local dir: Vector3 = cf:VectorToWorldSpace(axis)
			local up: Vector3? = if lUp then cf:VectorToWorldSpace(lUp) else nil
			local n = nb
			if n and n.Parent then
				-- The noose sits where the neck meets the head: halfway between
				-- following the head and following the neck, so a head pitched
				-- down (the tug's Struggle) doesn't swing it off the neck.
				local ncf = n.TransformedWorldCFrame
				at = at:Lerp(ncf:PointToWorldSpace(nCentre), 1 - hw)
				dir = (dir * hw + ncf:VectorToWorldSpace(nAxis) * (1 - hw)).Unit
				if up then
					up = (up * hw + ncf:VectorToWorldSpace(nUp) * (1 - hw)).Unit
				end
			end
			return at, dir, up
		end, math.max(r * scale, TUNING.MIN_NOOSE), wide, TUNING.LAND_ABOVE
	end
	local neck: Bone? = if head and head.Parent and head.Parent:IsA("Bone") then head.Parent :: Bone else nil
	local size = animal:GetExtentsSize()
	local neckLen = if head and neck then (head.WorldPosition - neck.WorldPosition).Magnitude else size.Y * 0.3
	-- No stored neck thickness: a share of the body's width, capped by the
	-- neck's length, with no upper limit (both grow with the animal).
	local radius = math.max(0.22, math.min(math.min(size.X, size.Z) * 0.24, neckLen * 0.65)) * 1.1 + 0.06
	return function(): (Vector3, Vector3, Vector3?)
		if head and head.Parent and neck and neck.Parent then
			local h = head.TransformedWorldCFrame.Position
			local n = neck.TransformedWorldCFrame.Position
			local axis = h - n
			return h:Lerp(n, 0.25), if axis.Magnitude > 1e-3 then axis.Unit else Vector3.yAxis, nil
		end
		local cf, s = animal:GetBoundingBox()
		local look = animal:GetPivot().LookVector
		return cf.Position + look * s.Z * 0.35 + Vector3.yAxis * s.Y * 0.3, (look + Vector3.yAxis).Unit, nil
	end, radius, 1, TUNING.LAND_ABOVE
end

-- The animal's head as a ball the rope keeps out of (measured neck.base.head),
-- or nil: the centre now and the radius. A head hung low in Exhausted sits
-- right where the rope leaves the base of the neck.
function Lasso.headOf(animal: Model): (() -> (Vector3, number))?
	local head: Bone? = nil
	for _, d in animal:GetDescendants() do
		if d:IsA("Bone") and d.Name == "Head" then
			head = d
			break
		end
	end
	local variant = animal:GetAttribute("Variant")
	local name = if type(variant) == "string" then variant else animal.Name
	local animalsAny: any = Animals
	local neckFn = animalsAny.neck :: ((string) -> any)?
	local measured: any = if neckFn then neckFn(name) else nil
	local base = if type(measured) == "table" then measured.base else nil
	if not head or type(base) ~= "table" or typeof(base.head) ~= "Vector3" or type(base.headRadius) ~= "number" then
		return nil
	end
	local hb = head :: Bone
	local scale = Animals.modelScale(animal)
	local rest = restWorld(hb)
	local worldAt = rest.Position + animal:GetPivot():VectorToWorldSpace((base.head :: Vector3) * scale)
	local l = rest:PointToObjectSpace(worldAt)
	local r = (base.headRadius :: number) * scale
	return function(): (Vector3, number)
		local at: Vector3 = hb.TransformedWorldCFrame:PointToWorldSpace(l)
		return at, r
	end
end

-- Where a character holds the rope.
function Lasso.handOf(character: Model): () -> Vector3?
	local hand = character:FindFirstChild("RightHand") or character:FindFirstChild("Right Arm")
	return function()
		if hand and hand:IsA("BasePart") and hand.Parent then
			-- Through the fist, not off the fingertips.
			return (hand.CFrame * CFrame.new(0, -hand.Size.Y * 0.05, 0)).Position
		end
		local root = character:FindFirstChild("HumanoidRootPart")
		return if root and root:IsA("BasePart") then root.Position else nil
	end
end

function Lasso.new(character: Model, animal: Model, parent: Instance, tier: number?): Lasso
	local folder = Instance.new("Folder")
	folder.Name = "ChaseLasso"
	folder.Parent = parent
	-- RopeMesh.rope/loop may take a rope tier (the upgrade's rope); older
	-- versions ignore the extra argument.
	local ropeMesh: any = RopeMesh
	local line = ropeMesh.rope(folder, tier) :: RopeMesh.Rope
	local coilLine = ropeMesh.rope(folder, tier) :: RopeMesh.Rope
	local loop = ropeMesh.loop(folder, tier) :: RopeMesh.Loop
	line:setVisible(false)
	coilLine:setVisible(false)
	loop:setVisible(false)
	local neck, neckRadius, neckWide, landAbove = Lasso.neckOf(animal)
	local headBall = Lasso.headOf(animal)
	local hand = Lasso.handOf(character)

	local function part(name: string, alt: string?): BasePart?
		local p = character:FindFirstChild(name) or (if alt then character:FindFirstChild(alt) else nil)
		return if p and p:IsA("BasePart") then p else nil
	end
	local torso = part("UpperTorso", "Torso")
	local head = part("Head")
	local leftHand = part("LeftHand", "Left Arm")
	local root = part("HumanoidRootPart")
	-- Body size: lengths in TUNING are for a standard R15 (UpperTorso 1.6 tall).
	local scale = 1
	if torso then
		scale = math.clamp(torso.Size.Y / (if torso.Name == "Torso" then 2 else 1.6), 0.5, 2.5)
	end

	-- Thin on a chicken (its noose reads as a loop), up to the lead rope's
	-- 0.2 studs by a horse's neck, and no thicker on bigger animals: only the
	-- noose grows to fit (Alex, 27 Dec: on a huge hippo the rope was "super
	-- thick" from the swing to after the fight, at up to 1 stud).
	local thick = math.clamp(0.06 + neckRadius * 0.1, 0.08, TUNING.MAX_THICK)
	-- Snug: the noose (Animals: on the neck's surface) out by half the rope,
	-- so the rope's inside lies on the neck at any size (Alex, 27 Dec: it
	-- floated round a big zebra's neck). tests/noose_gap checks it.
	local snugR = neckRadius + thick * 0.5
	local snugWide = (neckRadius * neckWide + thick * 0.5) / snugR
	line:setThickness(thick)
	coilLine:setThickness(thick)
	loop:setThickness(thick)
	-- Too big a noose for the loop mesh at its slackest: a rope ring from the
	-- start, so it doesn't swap from mesh to ring mid-throw.
	-- An oval neck (a horse's base of the neck) needs the rope ring too: the
	-- mesh only scales round.
	local ringOnly = neckRadius * TUNING.NOOSE_OPEN > RopeMesh.LOOP_MAX_RADIUS or neckWide < 0.9
	loop:setRingOnly(ringOnly)
	-- The neck axis pointing to the head (the measured axis has no set sign).
	local function headward(axis: Vector3): Vector3
		local look = animal:GetPivot().LookVector + UP
		return if axis:Dot(look) < 0 then -axis else axis
	end

	local function rootPos(): Vector3
		return if root and root.Parent then root.Position else character:GetPivot().Position
	end
	local lastHand = hand() or rootPos()
	if not finite(lastHand) then
		lastHand = Vector3.zero
	end

	-- Build every rope piece now, hidden, so nothing is created mid-throw:
	-- the longest rope this throw can pay out and the biggest noose.
	do
		local neckAt = neck()
		local far = if finite(neckAt) then (neckAt - lastHand).Magnitude else 20
		local len = math.min(far * TUNING.PAYOUT_MAX + 6, 400)
		line:setPath({ lastHand, lastHand + UP * len })
		coilLine:setPath({ lastHand, lastHand + UP * 4 })
		loop:place(lastHand, UP, lastHand + Vector3.xAxis, math.max(neckRadius * TUNING.NOOSE_OPEN, TUNING.SWING_RADIUS * scale))
	end

	-- The coil in the left hand (RopeMesh.coil, when this RopeMesh has it): a
	-- massless model welded to the fist at its pivot.
	local coilModel: Model? = nil
	local coilFn = ropeMesh.coil
	if type(coilFn) == "function" and leftHand then
		local ok, made = pcall(coilFn, tier)
		if ok and typeof(made) == "Instance" and made:IsA("Model") then
			local grip = leftHand.CFrame * CFrame.new(0, -leftHand.Size.Y * TUNING.COIL_GRIP_DROP, 0)
			made:PivotTo(grip)
			for _, d in made:GetDescendants() do
				if d:IsA("BasePart") then
					d.Anchored = false
					d.CanCollide = false
					d.CanQuery = false
					d.CanTouch = false
					d.Massless = true
					local weld = Instance.new("WeldConstraint")
					weld.Part0 = leftHand
					weld.Part1 = d
					weld.Parent = d
				end
			end
			made.Parent = folder
			coilModel = made
		elseif made ~= nil and typeof(made) == "Instance" then
			made:Destroy()
		end
	end

	local function coilGrip(): Vector3?
		local m = coilModel
		if m and m.Parent then
			return m:GetPivot().Position
		end
		local lh = leftHand
		if lh and lh.Parent then
			return (lh.CFrame * CFrame.new(0, -lh.Size.Y * TUNING.COIL_GRIP_DROP, 0)).Position
		end
		return nil
	end

	-- The frame the hand's circle is measured in (moves with the body).
	local function bodyFrame(): CFrame
		if torso and torso.Parent then
			return torso.CFrame
		elseif root and root.Parent then
			return root.CFrame
		end
		return CFrame.new(lastHand)
	end

	local function headTop(): number
		if head and head.Parent then
			return head.Position.Y + head.Size.Y * 0.5
		end
		return bodyFrame().Position.Y + 1.6 * scale
	end

	local state = "idle" -- idle | swing | throw | tight
	local t = 0

	-- Swing: the hand's angle round its circle, and the loop's (trailing).
	local hub = Vector3.zero -- centre of the hand's circle, body space
	local hubReady = false
	local lastRaw = 0
	local rawReady = false
	local handAngle = 0 -- unwrapped, + = counter-clockwise seen from above
	local loopAngle = 0
	local spinRate = 0
	local reachK = 1 -- honda tail tip distance from the noose centre / radius (measured)
	local reachMeasured = false

	-- The noose as last drawn.
	local loopPos = lastHand
	local loopNormal = UP
	local loopRadius = TUNING.SWING_RADIUS * scale
	local loopReady = false

	-- Velocities (smoothed) for the release.
	local handVel = Vector3.zero
	local loopVel = Vector3.zero
	local prevLoop = lastHand

	-- Flight.
	local throwFrom = lastHand
	local kick = Vector3.zero
	local flightR0 = loopRadius
	local flightN0 = UP
	local payCap = 10
	local payFrom = 1
	local paid = 0

	-- The rope chain, fist (1) to honda (N).
	local N = math.max(4, TUNING.ROPE_POINTS)
	local xs: { Vector3 } = table.create(N, lastHand)
	local ps: { Vector3 } = table.create(N, lastHand)
	local drawn: { Vector3 } = table.create(N, lastHand)
	local coilPts: { Vector3 } = table.create(TUNING.COIL_POINTS + 1, lastHand)
	local ropeLen = 0.5
	local pinA, pinB = lastHand, lastHand

	-- The body the rope must go over, in the animal's own frame.
	local bodyLocal = CFrame.identity
	local bodyRadii = Vector3.one
	do
		local okBox, boxCF, boxSize = pcall(function()
			return animal:GetBoundingBox()
		end)
		if okBox then
			bodyLocal = animal:GetPivot():ToObjectSpace((boxCF :: CFrame) * CFrame.new(0, -(boxSize :: Vector3).Y * TUNING.BODY_DROP, 0))
			local half = (boxSize :: Vector3) * 0.5
			bodyRadii = Vector3.new(half.X * TUNING.BODY_WIDTH, half.Y * TUNING.BODY_HEIGHT, half.Z * TUNING.BODY_LENGTH)
		end
	end
	-- How the rope keeps out of the animal this frame (RopeShape): over its
	-- back, round its head, and nothing ahead of the loop counts as the back.
	local function headNow(): (Vector3?, number)
		if headBall then
			local c, r = headBall()
			if finite(c) then
				return c, r + thick
			end
		end
		return nil, 0
	end
	local headSide: Vector3? = nil -- which side of the head the rope goes round (RopeShape)
	local function shape(points: { Vector3 }, clear: number, smooth: number)
		local body = animal:GetPivot() * bodyLocal
		local hc, hr = headNow()
		local front: number? = nil
		if state == "tight" and finite(loopPos) then
			front = body:PointToObjectSpace(loopPos).Z
		end
		local o: RopeShape.Opts = {
			body = body,
			radii = bodyRadii,
			clear = clear,
			free = TUNING.BODY_FREE,
			fade = TUNING.BODY_FADE,
			front = front,
			head = hc,
			headR = hr,
			smooth = smooth,
			side = headSide,
		}
		RopeShape.constrain(points, o)
		headSide = o.side
	end

	local function resetChain(a: Vector3, b: Vector3)
		for i = 1, N do
			local p = a:Lerp(b, (i - 1) / (N - 1))
			xs[i] = p
			ps[i] = p
		end
		pinA, pinB = a, b
	end

	-- Verlet: pins slide from where they were to a and b over the substeps;
	-- the rope only resists stretching (it can go slack).
	local function simulate(dt: number, a: Vector3, b: Vector3)
		if dt <= 0 then
			-- Paused (or the first frame): only the ends move.
			xs[1], ps[1] = a, a
			xs[N], ps[N] = b, b
			pinA, pinB = a, b
			return
		end
		local steps = math.clamp(math.ceil(dt / TUNING.ROPE_STEP), 1, 6)
		local h = dt / steps
		local damp = TUNING.ROPE_DAMP ^ (h * 120)
		local g = UP * (-TUNING.ROPE_GRAVITY * h * h)
		local rest = ropeLen / (N - 1)
		local maxMove = math.max(ropeLen, 1) -- per step: a runaway point is clamped
		local a0, b0 = pinA, pinB
		for s = 1, steps do
			local k = s / steps
			local pa, pb = a0:Lerp(a, k), b0:Lerp(b, k)
			for i = 2, N - 1 do
				local x = xs[i]
				local v = (x - ps[i]) * damp
				if v.Magnitude > maxMove then
					v = v.Unit * maxMove
				end
				ps[i] = x
				xs[i] = x + v + g
			end
			xs[1], ps[1] = pa, pa
			xs[N], ps[N] = pb, pb
			for _ = 1, TUNING.ROPE_ITER do
				for i = 1, N - 1 do
					local p, q = xs[i], xs[i + 1]
					local d = q - p
					local m = d.Magnitude
					if m > rest and m > 1e-6 then
						local corr = d * ((m - rest) / m)
						if i == 1 then
							xs[2] = q - corr
						elseif i + 1 == N then
							xs[i] = p + corr
						else
							xs[i] = p + corr * 0.5
							xs[i + 1] = q - corr * 0.5
						end
					end
				end
			end
		end
		pinA, pinB = a, b
		shape(xs, 0.1, 0)
		for i = 1, N do
			if not finite(xs[i]) then
				resetChain(a, b)
				return
			end
		end
	end

	-- Draw the chain, `taut` of the way to a hanging curve with `sag` droop.
	local function drawRope(a: Vector3, b: Vector3, sag: number, taut: number)
		local w = math.clamp(taut, 0, 1)
		for i = 1, N do
			local u = (i - 1) / (N - 1)
			local curve = a:Lerp(b, u) - UP * (sag * 4 * u * (1 - u))
			drawn[i] = xs[i]:Lerp(curve, w)
		end
		drawn[1], drawn[N] = a, b
		shape(drawn, thick * TUNING.BODY_CLEAR, TUNING.ROPE_SMOOTH)
		line:setPath(drawn)
	end

	local function drawCoil(hp: Vector3)
		local lg = coilGrip()
		if not lg or not finite(lg) then
			coilLine:setVisible(false)
			return
		end
		local d = (hp - lg).Magnitude
		local share = TUNING.COIL_SAG * (if state == "tight" then 0.6 elseif state == "throw" then 1 - 0.6 * paid else 1)
		local sag = d * share
		local n = TUNING.COIL_POINTS
		for i = 0, n do
			local u = i / n
			coilPts[i + 1] = lg:Lerp(hp, u) - UP * (sag * 4 * u * (1 - u))
		end
		coilLine:setVisible(true)
		coilLine:setPath(coilPts)
	end

	-- The noose overhead for this frame, locked to the hand: returns the tip.
	local function swingNoose(hp: Vector3, dt: number): Vector3
		local cf = bodyFrame()
		local hl = cf:PointToObjectSpace(hp)
		if not hubReady then
			-- Seed: over the right shoulder's inner half (where the clip's hand
			-- circles); the low-pass finds the real centre within a turn.
			local width = if torso then torso.Size.X else 2 * scale
			hub = Vector3.new(width * 0.25, hl.Y, 0.1 * scale)
			hubReady = true
		end
		hub = hub:Lerp(hl, follow(dt, TUNING.HUB_FOLLOW))
		local rx, rz = hl.X - hub.X, hl.Z - hub.Z
		if rx * rx + rz * rz > (0.12 * scale) ^ 2 then
			local raw = math.atan2(-rz, rx) -- 0 = right, pi/2 = front: + is counter-clockwise from above
			if rawReady then
				local d = (raw - lastRaw + math.pi) % (2 * math.pi) - math.pi
				if math.abs(d) > 2.2 then
					-- A jump (the hand crossed the hub): carry on the way it spins.
					d = if spinRate >= 0 then d % (2 * math.pi) else -((-d) % (2 * math.pi))
				end
				handAngle += d
				if dt > 1e-4 then
					spinRate += (d / dt - spinRate) * follow(dt, 0.08)
				end
			else
				handAngle = raw
				loopAngle = raw
			end
			lastRaw = raw
			rawReady = true
		end
		-- No clip turning the hand (R6, or the clip failed to load): turn it.
		if t > 0.25 and math.abs(spinRate) < 3 then
			handAngle += TUNING.IDLE_SPIN * dt * (if spinRate < 0 then -1 else 1)
		end
		local step = (handAngle - loopAngle) * follow(dt, TUNING.LOOP_LAG)
		local cap = TUNING.MAX_SPIN * dt
		loopAngle += math.clamp(step, -cap, cap)
		if not rawReady then
			loopAngle = handAngle
		end

		local wl = Vector3.new(math.cos(loopAngle), 0, -math.sin(loopAngle))
		local w = cf:VectorToWorldSpace(wl)
		w = Vector3.new(w.X, 0, w.Z)
		if w.Magnitude < 1e-3 then
			w = Vector3.new(cf.RightVector.X, 0, cf.RightVector.Z)
		end
		w = if w.Magnitude > 1e-3 then w.Unit else Vector3.xAxis

		local open = TUNING.OPEN_FROM + (1 - TUNING.OPEN_FROM) * smoothstep(t / TUNING.OPEN_TIME)
		local r = TUNING.SWING_RADIUS * scale
		if not ringOnly then
			r = math.min(r, RopeMesh.LOOP_MAX_RADIUS * 0.98)
		end
		r *= open
		local tip = hp
		-- Until the tail's length is measured (first frame), place twice.
		for _ = 1, (if reachMeasured then 1 else 2) do
			-- The honda's tail sits SPOKE out from the fist; the loop rises from
			-- it, tilted, to its centre high over the head.
			local reach = reachK * r
			local sinMin = math.sin(math.rad(TUNING.SWING_TILT))
			local sinMax = math.sin(math.rad(TUNING.SWING_MAX_TILT))
			local lift = math.clamp(headTop() + TUNING.SWING_LIFT * scale - hp.Y, reach * sinMin, reach * sinMax)
			local sa = lift / reach
			local ca = math.sqrt(math.max(0, 1 - sa * sa))
			local centre = hp + UP * lift + w * (reach * ca + TUNING.SPOKE * scale)
			local normal = UP * ca - w * sa
			if not finite(centre) then
				centre = hp + UP * (TUNING.SWING_LIFT * scale)
				normal = UP
			end
			tip = loop:place(centre, normal, hp, r)
			loopPos, loopNormal, loopRadius = centre, normal, r
			local k = (tip - centre).Magnitude / r
			if k == k and k > 0.5 and k < 2.5 then
				reachK = k
				reachMeasured = true
			end
		end
		return tip
	end

	local self = {} :: Lasso

	function self:swing()
		if state ~= "idle" then
			return
		end
		state, t = "swing", 0
		line:setVisible(true)
		loop:setVisible(true)
		-- Place it now: a marker fires after this frame's update, and the
		-- loop would show a frame wherever it was made.
		self:update(0)
	end

	function self:throw()
		if state == "throw" or state == "tight" then
			return
		end
		local hp = hand() or lastHand
		if not finite(hp) then
			hp = lastHand
		end
		local from = if state == "swing" and loopReady then loopPos else hp + UP * (TUNING.SWING_LIFT * scale)
		local neckAt, axis = neck()
		axis = headward(axis)
		local target = neckAt + axis * neckRadius * landAbove
		if not finite(target) then
			target = from + Vector3.new(0, 0, -8)
		end
		local T = THROW_TIME
		local solved = (target - from) / T + UP * (0.5 * TUNING.GRAVITY * T)
		local v0 = handVel * TUNING.HAND_GAIN + loopVel * TUNING.LOOP_GAIN
		local k = v0 - solved
		if not finite(k) then
			k = Vector3.zero
		elseif k.Magnitude > TUNING.MAX_KICK then
			k = k.Unit * TUNING.MAX_KICK
		end
		kick = k
		throwFrom = from
		flightR0 = if loopReady then loopRadius else TUNING.SWING_RADIUS * scale
		flightN0 = if loopReady then loopNormal else UP
		local far = (target - hp).Magnitude
		payCap = math.max(far * TUNING.PAYOUT_MAX, 1)
		if state ~= "swing" or not loopReady then
			resetChain(hp, from)
			ropeLen = math.max((from - hp).Magnitude, 0.2)
		end
		payFrom = ropeLen
		paid = 0
		state, t = "throw", 0
		line:setVisible(true)
		loop:setVisible(true)
	end

	function self:tight()
		-- The throw lands on its own; the clip's LassoTight marker (or the
		-- Controller's safety net) mustn't restart the cinch.
		if state == "tight" then
			return
		end
		if state == "idle" then
			local hp = hand() or lastHand
			resetChain(hp, hp)
		end
		state, t = "tight", 0
		line:setVisible(true)
		loop:setVisible(true)
	end

	function self:update(dt: number)
		if not folder.Parent or state == "idle" then
			return
		end
		if dt ~= dt or dt < 0 then
			dt = 0
		end
		t += dt
		local simDt = math.min(dt, 0.1)
		local hp = hand() or lastHand
		if not finite(hp) then
			hp = lastHand
		end
		if dt > 1e-4 then
			local v = (hp - lastHand) / dt
			if finite(v) then
				handVel = handVel:Lerp(v, follow(dt, 0.03))
			end
		end
		lastHand = hp

		local tip: Vector3
		if state == "swing" then
			tip = swingNoose(hp, simDt)
			if dt > 1e-4 and loopReady then
				local v = (loopPos - prevLoop) / dt
				if finite(v) then
					loopVel = loopVel:Lerp(v, follow(dt, 0.03))
				end
			end
			prevLoop = loopPos
			if not loopReady then
				resetChain(hp, tip)
				loopReady = true
			end
			local dist = (tip - hp).Magnitude
			ropeLen = math.max(dist * TUNING.SWING_SLACK, 0.05)
			simulate(simDt, hp, tip)
			drawRope(hp, tip, dist * 0.05, TUNING.SWING_TAUT)
		elseif state == "throw" then
			local T = THROW_TIME
			local e = math.clamp(t / T, 0, 1)
			local tt = e * T
			local neckAt, axis = neck()
			axis = headward(axis)
			-- It lands round the head, flat, then tilts onto the neck's axis;
			-- the cinch pulls it back onto the neck (no ring through the neck).
			local target = neckAt + axis * neckRadius * landAbove
			if not finite(target) then
				target = throwFrom
			end
			-- The arc is re-solved every frame for where the neck is now, so it
			-- lands on a running animal; the release kick fades out by landing.
			local solved = (target - throwFrom) / T + UP * (0.5 * TUNING.GRAVITY * T)
			local s = 1 - e
			local pos = throwFrom + solved * tt - UP * (0.5 * TUNING.GRAVITY * tt * tt) + kick * (tt * s * s)
			if not finite(pos) then
				pos = throwFrom:Lerp(target, e)
			end
			loopPos = pos
			local r = flightR0 + (neckRadius * TUNING.NOOSE_OPEN - flightR0) * smoothstep(e)
			local n = flightN0:Lerp(axis, e * e)
			n = if n.Magnitude > 1e-3 then n.Unit else UP
			-- The honda faces the rope trailing behind it.
			local behind = xs[math.max(1, N - 3)]
			local toward = if (behind - pos).Magnitude > 0.2 then behind else hp
			tip = loop:place(pos, n, toward, r)
			if not finite(tip) then
				tip = pos
			end
			local dist = (tip - hp).Magnitude
			-- Rope pays out of the coil as the noose pulls it.
			ropeLen = math.max(ropeLen, math.min(dist * TUNING.FLIGHT_SLACK, payCap), dist)
			paid = math.clamp((ropeLen - payFrom) / math.max(payCap - payFrom, 0.1), 0, 1)
			simulate(simDt, hp, tip)
			drawRope(hp, tip, dist * 0.07, TUNING.FLIGHT_TAUT)
			if e >= 1 then
				state, t = "tight", 0
			end
		else
			local target, axis, neckUp = neck()
			axis = headward(axis)
			if not finite(target) then
				target = loopPos
			end
			-- Slides back off the head onto the neck, cinching from slack to
			-- snug, then the rope pulls nearly straight.
			loopPos = target + axis * neckRadius * landAbove * math.exp(-t * TUNING.CINCH_SLIDE)
			local open = math.exp(-t * TUNING.CINCH_CLOSE)
			local r = snugR * (1 + (TUNING.NOOSE_OPEN - 1) * open)
			-- Round while it is open, closing onto the neck's oval as it cinches.
			local minor = r * (snugWide + (1 - snugWide) * open)
			tip = loop:place(loopPos, axis, hp, r, minor, neckUp)
			if not finite(tip) then
				tip = loopPos
			end
			local dist = (tip - hp).Magnitude
			ropeLen = math.max(dist, ropeLen + (dist * 1.01 - ropeLen) * follow(simDt, TUNING.TIGHT_TIME))
			local sag = dist * (TUNING.TIGHT_SAG + 0.058 * math.exp(-t * 8))
			local taut = 1 - (1 - TUNING.FLIGHT_TAUT) * math.exp(-t / TUNING.TIGHT_TAUT_TIME)
			if taut > 0.995 then
				-- Settled: the hanging curve alone (no simulation needed).
				for i = 1, N do
					local u = (i - 1) / (N - 1)
					local p = hp:Lerp(tip, u) - UP * (sag * 4 * u * (1 - u))
					xs[i], ps[i] = p, p
				end
				pinA, pinB = hp, tip
			else
				simulate(simDt, hp, tip)
			end
			drawRope(hp, tip, sag, taut)
		end
		drawCoil(hp)
	end

	function self:destroy()
		state = "idle"
		line:destroy()
		coilLine:destroy()
		loop:destroy()
		folder:Destroy()
	end

	return self
end

return Lasso
