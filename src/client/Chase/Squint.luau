--!strict
-- The menacing squint for the standoff close-ups (local only, undone after).
--
--   local undo = Squint.player(character)   -- then undo()
--   local undo = Squint.animal(model)
--
-- Player: an animated face (Head has FaceControls) narrows its eyes and lowers
-- its brows. A classic face gets two lids that slide down over the eyes and
-- two brows angled in, as thin parts on the face.
-- Animal: its own "Squint" clip (real eyelid bones, made in Blender), played
-- over Idle at Action priority and held on its last frame. Animals without
-- the clip yet get lids over the eyes as parts, if the species lists its eye
-- positions (Animals.SPECIES[species].eyes = { left, right, radius } in
-- Head-bone space).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Animals = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Animals"))
local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)

local Squint = {}

local CLOSE_TIME = 1.1 -- slow, so the close-up can watch the eyes narrow

local FACE_SQUINT: { [string]: number } = {
	LeftEyeClosed = 0.45,
	RightEyeClosed = 0.45,
	LeftLidTightener = 0.9,
	RightLidTightener = 0.9,
	LeftBrowLowerer = 0.85,
	RightBrowLowerer = 0.85,
	LeftCheekRaiser = 0.4,
	RightCheekRaiser = 0.4,
}

local function lidPart(color: Color3, size: Vector3, parent: Instance): Part
	local p = Instance.new("Part")
	p.Name = "SquintLid"
	p.Anchored = false
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.Massless = true
	p.CastShadow = false
	p.Material = Enum.Material.SmoothPlastic
	p.Color = color
	p.Size = size
	p.Parent = parent
	return p
end

-- Eases a 0..1 value in over CLOSE_TIME, calling fn(k) each frame.
local function animate(fn: (number) -> ()): () -> ()
	local t = 0
	local conn: RBXScriptConnection
	conn = RunService.RenderStepped:Connect(function(dt)
		t += dt
		local k = math.clamp(t / CLOSE_TIME, 0, 1)
		k = k * k * (3 - 2 * k)
		fn(k)
		if k >= 1 then
			conn:Disconnect()
		end
	end)
	return function()
		conn:Disconnect()
	end
end

function Squint.player(character: Model): () -> ()
	local head = character:FindFirstChild("Head")
	if not head or not head:IsA("BasePart") then
		return function() end
	end
	local face = head:FindFirstChildOfClass("FaceControls")
	if face then
		local before: { [string]: number } = {}
		for prop in FACE_SQUINT do
			local ok, v = pcall(function()
				return (face :: any)[prop]
			end)
			if ok and type(v) == "number" then
				before[prop] = v
			end
		end
		local stop = animate(function(k)
			for prop, from in before do
				pcall(function()
					(face :: any)[prop] = from + ((FACE_SQUINT :: any)[prop] - from) * k
				end)
			end
		end)
		return function()
			stop()
			for prop, from in before do
				pcall(function()
					(face :: any)[prop] = from
				end)
			end
		end
	end

	-- Classic face: lids in the skin colour and dark brows, welded to the head.
	local folder = Instance.new("Folder")
	folder.Name = "ChaseSquint"
	folder.Parent = character
	-- An R6 / classic head draws bigger than its part through a SpecialMesh.
	local s = head.Size
	local mesh = head:FindFirstChildOfClass("SpecialMesh")
	if mesh then
		s = Vector3.new(s.Y, s.Y, s.Z) * mesh.Scale
	end
	local front = -s.Z * 0.5 - 0.02
	local eyeY = s.Y * 0.08
	local eyeX = s.X * 0.15
	local lidSize = Vector3.new(s.X * 0.2, s.Y * 0.14, 0.03)
	local parts: { { part: Part, weld: Weld, from: CFrame, to: CFrame } } = {}
	for _, sideX in { -1, 1 } do
		local lid = lidPart(head.Color, lidSize, folder)
		local brow = lidPart(Color3.fromRGB(35, 25, 20), Vector3.new(s.X * 0.22, s.Y * 0.035, 0.035), folder)
		local lidFrom = CFrame.new(sideX * eyeX, eyeY + lidSize.Y * 1.1, front)
		local lidTo = CFrame.new(sideX * eyeX, eyeY + lidSize.Y * 0.35, front)
		local browFrom = CFrame.new(sideX * eyeX, eyeY + lidSize.Y * 1.25, front - 0.01)
		local browTo = CFrame.new(sideX * eyeX * 0.95, eyeY + lidSize.Y * 0.75, front - 0.01) * CFrame.Angles(0, 0, math.rad(-18 * sideX))
		local function attach(part: Part, from: CFrame, to: CFrame)
			local w = Instance.new("Weld")
			w.Part0 = head :: BasePart
			w.Part1 = part
			w.C0 = from
			w.Parent = part
			table.insert(parts, { part = part, weld = w, from = from, to = to })
		end
		attach(lid, lidFrom, lidTo)
		attach(brow, browFrom, browTo)
	end
	for _, e in parts do
		e.part.Transparency = 1
	end
	local stop = animate(function(k)
		for _, e in parts do
			e.part.Transparency = 1 - math.min(1, k * 3)
			e.weld.C0 = e.from:Lerp(e.to, k)
		end
	end)
	return function()
		stop()
		folder:Destroy()
	end
end

-- The animal's Squint clip, held once its lids have closed. Nil without one.
local function squintClip(model: Model): (() -> ())?
	local ok, t = pcall(AnimalAnimator.track, model, "Squint")
	if not ok or not t then
		return nil
	end
	local track = t :: AnimationTrack
	track.Looped = false
	track.Priority = Enum.AnimationPriority.Action
	track:Play(0.25, 1, 1)
	local hold = RunService.RenderStepped:Connect(function()
		if track.IsPlaying and track.Length > 0 and track.TimePosition >= track.Length - 0.06 and track.Speed ~= 0 then
			track:AdjustSpeed(0)
		end
	end)
	return function()
		hold:Disconnect()
		track:Stop(0.3)
	end
end

function Squint.animal(model: Model): () -> ()
	local clip = squintClip(model)
	if clip then
		return clip
	end
	local species = model:GetAttribute("Species")
	local spec = type(species) == "string" and (Animals.SPECIES :: any)[species] or nil
	local eyes = spec and spec.eyes
	local head: Bone? = nil
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") and d.Name == "Head" then
			head = d
			break
		end
	end
	if not eyes or not head or typeof(eyes.left) ~= "Vector3" or typeof(eyes.right) ~= "Vector3" then
		return function() end
	end
	local folder = Instance.new("Folder")
	folder.Name = "ChaseSquint"
	folder.Parent = model
	-- The offsets are for size 1; the rig is scaled with the animal.
	local scale = Animals.sizeOf(model)
	local r = ((eyes.radius :: number?) or 0.1) * scale
	local lids: { { part: Part, eye: Vector3 } } = {}
	for _, eye in { eyes.left :: Vector3, eyes.right :: Vector3 } do
		local lid = lidPart(Color3.fromRGB(60, 45, 35), Vector3.new(r * 2.6, r * 1.2, r * 2.6), folder)
		lid.Anchored = true
		lid.Shape = Enum.PartType.Cylinder
		table.insert(lids, { part = lid, eye = eye })
	end
	local k = 0
	local stopAnim = animate(function(v)
		k = v
	end)
	-- Follow the head bone every frame (it moves with the animal's clips).
	local follow = RunService.RenderStepped:Connect(function()
		local hb = head :: Bone
		if not hb.Parent then
			return
		end
		local cf = hb.TransformedWorldCFrame
		for _, l in lids do
			local at = cf * CFrame.new(l.eye * scale + Vector3.new(0, r * (1.1 - 0.75 * k), 0))
			-- A flat disc over the top of the eye: cylinder axis along the eye's outward side.
			l.part.CFrame = at * CFrame.Angles(0, 0, math.rad(90))
			l.part.Transparency = 1 - math.min(1, k * 3)
		end
	end)
	return function()
		stopAnim()
		follow:Disconnect()
		folder:Destroy()
	end
end

return Squint
