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
-- over Idle at Action priority and held on its last frame. Without the clip
-- it doesn't squint.

local RunService = game:GetService("RunService")

local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)

local Squint = {}

local CLOSE_TIME = 1.8 -- slow, so the close-up (2.4 s) watches the eyes narrow, then holds them
-- The animal's close-up (3.2 s) holds its eyes wide for OPEN_HOLD, then the
-- lids narrow over ANIMAL_CLOSE (while the camera pushes in on an eye) and
-- hold: a clear open-then-narrow, not a creep.
local OPEN_HOLD = 0.45
local ANIMAL_CLOSE = 1.0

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
	-- Lids wide (frame 0) at first, so the narrowing is seen.
	track:Play(0.1, 1, 0)
	local started = os.clock()
	local paced = false
	local hold = RunService.RenderStepped:Connect(function()
		-- After OPEN_HOLD, narrow the lids over ANIMAL_CLOSE. The clip narrows
		-- them over its first 30 of 48 frames (ANIMAL_SPEC), then holds the
		-- squint, never fully shut.
		if not paced and track.Length > 0 and os.clock() - started >= OPEN_HOLD then
			paced = true
			track:AdjustSpeed(track.Length * (30 / 48) / ANIMAL_CLOSE)
		end
		if paced and track.IsPlaying and track.Length > 0 and track.TimePosition >= track.Length - 0.06 and track.Speed ~= 0 then
			track:AdjustSpeed(0)
		end
	end)
	return function()
		hold:Disconnect()
		track:Stop(0.3)
	end
end

function Squint.animal(model: Model): () -> ()
	-- Only the animal's own clip: no stand-in lids (the parts used to float
	-- beside the head when the eye offsets didn't match the rig).
	return squintClip(model) or function() end
end

return Squint
