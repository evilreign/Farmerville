--!strict
-- The lasso in the success cinematic (local, only the chasing player sees it).
-- The throw itself is the Chase_Lasso clip; this draws the rope and the loop
-- and moves the loop with the clip's markers:
--   LassoSwing  the loop circles above the right hand
--   LassoThrow  it flies in an arc to the animal's neck
--   LassoTight  it snaps tight round the neck; the rope runs hand to neck
-- After the cinematic the server's rope (LeadService) takes over.
--
--   local lasso = Lasso.new(character, animal, parent)
--   lasso:swing() / lasso:throw() / lasso:tight() / lasso:update(dt) / lasso:destroy()

local Lasso = {}

export type Lasso = {
	swing: (self: Lasso) -> (),
	throw: (self: Lasso) -> (),
	tight: (self: Lasso) -> (),
	update: (self: Lasso, dt: number) -> (),
	destroy: (self: Lasso) -> (),
}

local ROPE_COLOR = Color3.fromRGB(150, 108, 62)
local LOOP_POINTS = 10
local SWING_RATE = 11 -- rad/s
local SWING_RADIUS = 1.25
local SWING_HEIGHT = 1.1 -- above the hand
local THROW_TIME = 0.26
local THROW_ARC = 3.2
local NECK_RADIUS = 0.6

local function neckPoint(animal: Model): () -> Vector3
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
	return function()
		if bone and bone.Parent then
			return bone.TransformedWorldCFrame.Position
		end
		local cf, size = animal:GetBoundingBox()
		return cf.Position + animal:GetPivot().LookVector * size.Z * 0.35 + Vector3.yAxis * size.Y * 0.3
	end
end

local function rope(name: string, a0: Attachment, a1: Attachment, width: number, parent: Instance): Beam
	local b = Instance.new("Beam")
	b.Name = name
	b.Attachment0 = a0
	b.Attachment1 = a1
	b.Color = ColorSequence.new(ROPE_COLOR)
	b.Width0 = width
	b.Width1 = width
	b.FaceCamera = true
	b.Segments = 1
	b.LightInfluence = 1
	b.Texture = ""
	b.Transparency = NumberSequence.new(0)
	b.Parent = parent
	return b
end

function Lasso.new(character: Model, animal: Model, parent: Instance): Lasso
	local hand = character:FindFirstChild("RightHand") or character:FindFirstChild("Right Arm")
	local neck = neckPoint(animal)

	-- One invisible anchored part holds the loop points (moved every frame).
	local holder = Instance.new("Part")
	holder.Name = "ChaseLasso"
	holder.Anchored = true
	holder.CanCollide = false
	holder.CanQuery = false
	holder.CanTouch = false
	holder.Transparency = 1
	holder.Size = Vector3.one * 0.2
	holder.Parent = parent
	local grip = Instance.new("Attachment")
	grip.Name = "Grip"
	grip.Parent = holder
	local points: { Attachment } = {}
	for i = 1, LOOP_POINTS do
		local a = Instance.new("Attachment")
		a.Name = "Loop" .. i
		a.Parent = holder
		points[i] = a
	end
	local beams: { Beam } = {}
	for i = 1, LOOP_POINTS do
		table.insert(beams, rope("Loop", points[i], points[i % LOOP_POINTS + 1], 0.12, holder))
	end
	local line = rope("Line", grip, points[1], 0.12, holder)
	line.Segments = 10
	for _, b in beams do
		b.Enabled = false
	end
	line.Enabled = false

	local state = "idle" -- idle | swing | throw | tight
	local t = 0
	local angle = 0
	local throwFrom = Vector3.zero

	local function handPos(): Vector3
		if hand and hand:IsA("BasePart") and hand.Parent then
			return (hand.CFrame * CFrame.new(0, -hand.Size.Y * 0.4, 0)).Position
		end
		local root = character:FindFirstChild("HumanoidRootPart")
		return if root and root:IsA("BasePart") then root.Position else holder.Position
	end

	-- Loop of radius r round `centre`, in the plane facing `normal`.
	local function placeLoop(centre: Vector3, normal: Vector3, r: number, squash: number)
		holder.CFrame = CFrame.new(centre)
		local n = if normal.Magnitude > 1e-3 then normal.Unit else Vector3.yAxis
		local u = n:Cross(if math.abs(n.Y) > 0.9 then Vector3.xAxis else Vector3.yAxis).Unit
		local v = n:Cross(u)
		for i, a in points do
			local th = (i - 1) / LOOP_POINTS * math.pi * 2
			a.Position = (u * math.cos(th) + v * math.sin(th) * squash) * r
		end
		grip.WorldPosition = handPos()
	end

	local self = {} :: Lasso

	local function show(on: boolean)
		for _, b in beams do
			b.Enabled = on
		end
		line.Enabled = on
	end

	function self:swing()
		state, t = "swing", 0
		show(true)
	end

	function self:throw()
		throwFrom = holder.Position
		state, t = "throw", 0
		show(true)
	end

	function self:tight()
		state, t = "tight", 0
		show(true)
	end

	function self:update(dt: number)
		if not holder.Parent then
			return
		end
		t += dt
		local hp = handPos()
		if state == "swing" then
			angle += SWING_RATE * dt
			local centre = hp + Vector3.new(math.cos(angle), 0, math.sin(angle)) * SWING_RADIUS * 0.55 + Vector3.yAxis * SWING_HEIGHT
			placeLoop(centre, Vector3.new(0.15 * math.cos(angle), 1, 0.15 * math.sin(angle)), SWING_RADIUS, 1)
		elseif state == "throw" then
			local e = math.clamp(t / THROW_TIME, 0, 1)
			local target = neck()
			local mid = throwFrom:Lerp(target, 0.5) + Vector3.yAxis * THROW_ARC
			local a, b = throwFrom:Lerp(mid, e), mid:Lerp(target, e)
			local pos = a:Lerp(b, e)
			local travel = (b - a)
			placeLoop(pos, if travel.Magnitude > 1e-3 then travel else Vector3.yAxis, SWING_RADIUS + (NECK_RADIUS * 1.6 - SWING_RADIUS) * e, 0.8)
			if e >= 1 then
				state, t = "tight", 0
			end
		elseif state == "tight" then
			local target = neck()
			-- A quick cinch from slack to snug.
			local r = NECK_RADIUS * (1 + 0.6 * math.exp(-t * 9))
			placeLoop(target, (target - hp), r, 1)
		end
	end

	function self:destroy()
		holder:Destroy()
	end

	return self
end

return Lasso
