--!strict
-- The lasso in the success cinematic (local, only the chasing player sees it).
-- The throw itself is the Chase_Lasso clip; this draws the rope (RopeMesh,
-- from the Blender rope pieces) and moves the noose with the clip's markers:
--   LassoSwing  the noose circles above the right hand
--   LassoThrow  it flies in an arc to the animal's neck, paying out rope
--   LassoTight  it cinches round the neck; the rope runs hand to neck
-- After the cinematic the walk-back rope (LeadRopes) takes over.
--
--   local lasso = Lasso.new(character, animal, parent)
--   lasso:swing() / lasso:throw() / lasso:tight() / lasso:update(dt) / lasso:destroy()

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Animals = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Animals"))
local RopeMesh = require(script.Parent.RopeMesh)
local restWorld = require(script.Parent.BoneRest)

local Lasso = {}

export type Lasso = {
	swing: (self: Lasso) -> (),
	throw: (self: Lasso) -> (),
	tight: (self: Lasso) -> (),
	update: (self: Lasso, dt: number) -> (),
	destroy: (self: Lasso) -> (),
}

local SWING_RATE = 11 -- rad/s
local SWING_RADIUS = 1.1
local SWING_HEIGHT = 1.0 -- above the hand
local THROW_TIME = 0.42 -- release to cinch: the clip's LassoThrow (1.22) to LassoTight (1.66)
local THROW_ARC = 3.2
local MIN_NOOSE = 0.3 -- smallest noose radius, so a chicken's loop shows round its neck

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
function Lasso.neckOf(animal: Model): (() -> (Vector3, Vector3), number)
	local head: Bone? = nil
	for _, d in animal:GetDescendants() do
		if d:IsA("Bone") and d.Name == "Head" then
			head = d
			break
		end
	end
	local scale = Animals.sizeOf(animal)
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
		local nCentre, nAxis = Vector3.zero, Vector3.yAxis
		if typeof(measured.restCentre) == "Vector3" and typeof(measured.restAxis) == "Vector3" then
			local rest = restWorld(hb)
			local model = animal:GetPivot()
			local worldAt = rest.Position + model:VectorToWorldSpace(measured.restCentre * scale)
			local worldAxis = model:VectorToWorldSpace((measured.restAxis :: Vector3).Unit)
			centre = rest:PointToObjectSpace(worldAt) / scale
			axis = rest:VectorToObjectSpace(worldAxis)
			if nb then
				local nRest = restWorld(nb)
				nCentre = nRest:PointToObjectSpace(worldAt)
				nAxis = nRest:VectorToObjectSpace(worldAxis)
			end
		else
			nb = nil
		end
		return function(): (Vector3, Vector3)
			local cf = hb.TransformedWorldCFrame
			local at: Vector3 = cf:PointToWorldSpace(centre * scale)
			local dir: Vector3 = cf:VectorToWorldSpace(axis)
			local n = nb
			if n and n.Parent then
				-- The noose sits where the neck meets the head: halfway between
				-- following the head and following the neck, so a head pitched
				-- down (the tug's Struggle) doesn't swing it off the neck.
				local ncf = n.TransformedWorldCFrame
				at = at:Lerp(ncf:PointToWorldSpace(nCentre), 0.5)
				dir = (dir + ncf:VectorToWorldSpace(nAxis)).Unit
			end
			return at, dir
		end, math.max(r * scale, MIN_NOOSE)
	end
	local neck: Bone? = if head and head.Parent and head.Parent:IsA("Bone") then head.Parent :: Bone else nil
	local size = animal:GetExtentsSize()
	local neckLen = if head and neck then (head.WorldPosition - neck.WorldPosition).Magnitude else size.Y * 0.3
	-- No stored neck thickness: a share of the body's width, capped by the
	-- neck's length, with no upper limit (both grow with the animal).
	local radius = math.max(0.22, math.min(math.min(size.X, size.Z) * 0.24, neckLen * 0.65)) * 1.1 + 0.06
	return function()
		if head and head.Parent and neck and neck.Parent then
			local h = head.TransformedWorldCFrame.Position
			local n = neck.TransformedWorldCFrame.Position
			local axis = h - n
			return h:Lerp(n, 0.25), if axis.Magnitude > 1e-3 then axis.Unit else Vector3.yAxis
		end
		local cf, s = animal:GetBoundingBox()
		local look = animal:GetPivot().LookVector
		return cf.Position + look * s.Z * 0.35 + Vector3.yAxis * s.Y * 0.3, (look + Vector3.yAxis).Unit
	end, radius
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

function Lasso.new(character: Model, animal: Model, parent: Instance): Lasso
	local folder = Instance.new("Folder")
	folder.Name = "ChaseLasso"
	folder.Parent = parent
	local line = RopeMesh.rope(folder)
	local loop = RopeMesh.loop(folder)
	line:setVisible(false)
	loop:setVisible(false)
	local neck, neckRadius = Lasso.neckOf(animal)
	local hand = Lasso.handOf(character)
	-- The rope grows with the animal: thin on a chicken (its noose reads as a
	-- loop), thick on a giant (not a hairline).
	local thick = math.clamp(0.06 + neckRadius * 0.1, 0.08, 1.0)
	line:setThickness(thick)
	loop:setThickness(thick)
	-- Too big a noose for the loop mesh at its slackest: a rope ring from the
	-- start, so it doesn't swap from mesh to ring mid-throw.
	loop:setRingOnly(neckRadius * 1.6 > RopeMesh.LOOP_MAX_RADIUS)
	-- The neck axis pointing to the head (the measured axis has no set sign).
	local function headward(axis: Vector3): Vector3
		local look = animal:GetPivot().LookVector + Vector3.yAxis
		return if axis:Dot(look) < 0 then -axis else axis
	end

	local state = "idle" -- idle | swing | throw | tight
	local t = 0
	local angle = 0
	local throwFrom = Vector3.zero
	local loopPos = Vector3.zero
	local lastHand = Vector3.zero

	local self = {} :: Lasso

	function self:swing()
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
		throwFrom = if state == "swing" then loopPos else (hand() or lastHand) + Vector3.yAxis * SWING_HEIGHT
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
		state, t = "tight", 0
		line:setVisible(true)
		loop:setVisible(true)
	end

	function self:update(dt: number)
		if not folder.Parent or state == "idle" then
			return
		end
		t += dt
		local hp = hand() or lastHand
		lastHand = hp
		local tip: Vector3
		if state == "swing" then
			angle += SWING_RATE * dt
			local round = Vector3.new(math.cos(angle), 0, math.sin(angle))
			loopPos = hp + round * SWING_RADIUS * 0.55 + Vector3.yAxis * SWING_HEIGHT
			-- The noose spins flat overhead, honda towards the hand.
			tip = loop:place(loopPos, Vector3.new(0.15 * round.X, 1, 0.15 * round.Z), hp, SWING_RADIUS)
			line:setPath({ hp, hp:Lerp(tip, 0.5) + Vector3.yAxis * 0.1, tip })
		elseif state == "throw" then
			local e = math.clamp(t / THROW_TIME, 0, 1)
			local neckAt, neckAxis = neck()
			neckAxis = headward(neckAxis)
			-- It lands round the head, flat, then tilts onto the neck's axis;
			-- the cinch pulls it back onto the neck (no ring through the neck).
			local target = neckAt + neckAxis * neckRadius * 1.5
			local mid = throwFrom:Lerp(target, 0.5) + Vector3.yAxis * THROW_ARC
			local a, b = throwFrom:Lerp(mid, e), mid:Lerp(target, e)
			loopPos = a:Lerp(b, e)
			local r = SWING_RADIUS + (neckRadius * 1.6 - SWING_RADIUS) * e
			tip = loop:place(loopPos, Vector3.yAxis:Lerp(neckAxis, e * e), hp, r)
			-- Rope paying out behind it, slack in the air (more on a long throw), as slack as the cinch starts.
			line:setPath(RopeMesh.sag(hp, tip, (hp - tip).Magnitude * (0.05 * (1 - e) + 0.07), 12))
			if e >= 1 then
				state, t = "tight", 0
			end
		else
			local target, axis = neck()
			axis = headward(axis)
			-- Slides back off the head onto the neck, cinching from slack to
			-- snug, then the rope pulls nearly straight.
			loopPos = target + axis * neckRadius * 1.5 * math.exp(-t * 12)
			local r = neckRadius * (1 + 0.6 * math.exp(-t * 9))
			tip = loop:place(loopPos, axis, hp, r)
			local sag = (hp - tip).Magnitude * (0.012 + 0.058 * math.exp(-t * 8))
			line:setPath(RopeMesh.sag(hp, tip, sag, 12))
		end
	end

	function self:destroy()
		line:destroy()
		loop:destroy()
		folder:Destroy()
	end

	return self
end

return Lasso
