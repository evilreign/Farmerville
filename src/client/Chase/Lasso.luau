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

local RopeMesh = require(script.Parent.RopeMesh)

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
local THROW_TIME = 0.26
local THROW_ARC = 3.2

-- The neck bone (or head) of the animal, and a noose size for it.
function Lasso.neckOf(animal: Model): (() -> Vector3, number)
	local bone: Bone? = nil
	for _, d in animal:GetDescendants() do
		if d:IsA("Bone") then
			local n = string.lower(d.Name)
			if string.find(n, "neck") then
				bone = d
				break
			elseif not bone and string.find(n, "head") then
				bone = d
			end
		end
	end
	local size = animal:GetExtentsSize()
	local radius = math.clamp(math.min(size.X, size.Z, size.Y) * 0.16, 0.3, 1.2)
	return function()
		if bone and bone.Parent then
			return bone.TransformedWorldCFrame.Position
		end
		local cf, s = animal:GetBoundingBox()
		return cf.Position + animal:GetPivot().LookVector * s.Z * 0.35 + Vector3.yAxis * s.Y * 0.3
	end, radius
end

-- Where a character holds the rope.
function Lasso.handOf(character: Model): () -> Vector3?
	local hand = character:FindFirstChild("RightHand") or character:FindFirstChild("Right Arm")
	return function()
		if hand and hand:IsA("BasePart") and hand.Parent then
			return (hand.CFrame * CFrame.new(0, -hand.Size.Y * 0.4, 0)).Position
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
	end

	function self:throw()
		throwFrom = loopPos
		state, t = "throw", 0
		line:setVisible(true)
		loop:setVisible(true)
	end

	function self:tight()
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
			local target = neck()
			local mid = throwFrom:Lerp(target, 0.5) + Vector3.yAxis * THROW_ARC
			local a, b = throwFrom:Lerp(mid, e), mid:Lerp(target, e)
			loopPos = a:Lerp(b, e)
			local travel = b - a
			local r = SWING_RADIUS + (neckRadius * 1.5 - SWING_RADIUS) * e
			tip = loop:place(loopPos, if travel.Magnitude > 1e-3 then travel else Vector3.yAxis, hp, r)
			-- Rope paying out behind it, slack in the air.
			line:setPath(RopeMesh.sag(hp, tip, 0.6 * (1 - e) + 0.3, 12))
			if e >= 1 then
				state, t = "tight", 0
			end
		else
			local target = neck()
			loopPos = target
			-- A quick cinch from slack to snug, then the rope pulls nearly straight.
			local r = neckRadius * (1 + 0.6 * math.exp(-t * 9))
			tip = loop:place(target, animal:GetPivot().LookVector + Vector3.yAxis * 0.5, hp, r)
			local sag = 0.12 + 0.5 * math.exp(-t * 6)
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
