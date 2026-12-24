--!strict
-- What both minigames share while a round is on screen: the player's controls
-- are off, the camera is ours, clips play through the character's Animator,
-- and everything goes back to normal in cleanup(), however the round ended.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local AnimationLibrary = require(script.Parent.Parent.Chase.AnimationLibrary)
local Maid = require(script.Parent.Parent.Maid)

local Session = {}
Session.__index = Session
Session.active = 0 -- rounds on screen; anything else keeps off the camera meanwhile

local RENDER_NAME = "FV_TrainingStep"
local player = Players.LocalPlayer

export type Session = typeof(setmetatable(
	{} :: {
		character: Model,
		humanoid: Humanoid,
		root: BasePart,
		camera: Camera,
		folder: Folder, -- things only this round needs; destroyed at the end
		maid: any,
		tracks: { [string]: AnimationTrack | false },
		playing: AnimationTrack?,
		feet: number, -- root height above the ground
		alive: boolean,
		cameraGoal: CFrame?,
	},
	Session
))

local function controls(): any
	local ok, c = pcall(function()
		local scripts = player:FindFirstChildOfClass("PlayerScripts")
		local module = scripts and scripts:FindFirstChild("PlayerModule")
		return if module then ((require :: any)(module)):GetControls() else nil
	end)
	return if ok then c else nil
end

function Session.new(character: Model, humanoid: Humanoid, root: BasePart): Session
	local maid: any = Maid.new()
	Session.active += 1
	maid:give(function()
		Session.active -= 1
	end)
	local folder: Folder = Instance.new("Folder")
	folder.Name = "TrainingFX"
	folder.Parent = workspace
	maid:give(folder)
	local camera = workspace.CurrentCamera
	local self = setmetatable({
		character = character,
		humanoid = humanoid,
		root = root,
		camera = camera,
		folder = folder,
		maid = maid,
		tracks = {},
		playing = nil :: AnimationTrack?,
		feet = (if humanoid.RigType == Enum.HumanoidRigType.R6 then 2 else humanoid.HipHeight) + root.Size.Y / 2,
		alive = true,
		cameraGoal = nil :: CFrame?,
	}, Session) :: any

	local ctl = controls()
	if ctl then
		pcall(function()
			ctl:Disable()
		end)
	end
	local autoRotate, touch = humanoid.AutoRotate, GuiService.TouchControlsEnabled
	local cameraType, fov = camera.CameraType, camera.FieldOfView
	humanoid.AutoRotate = false
	pcall(function()
		GuiService.TouchControlsEnabled = false
	end)
	camera.CameraType = Enum.CameraType.Scriptable
	maid:give(function()
		for _, track in self.tracks do
			if track then
				track:Stop(0.25)
				task.delay(0.4, function()
					track:Destroy()
				end)
			end
		end
		camera.CameraType = if cameraType == Enum.CameraType.Scriptable then Enum.CameraType.Custom else cameraType
		camera.FieldOfView = fov
		if humanoid.Parent then
			humanoid.AutoRotate = autoRotate
			camera.CameraSubject = humanoid
		end
		if root.Parent then
			root.AssemblyLinearVelocity = Vector3.zero
		end
		pcall(function()
			GuiService.TouchControlsEnabled = touch
		end)
		if ctl then
			pcall(function()
				ctl:Enable()
			end)
		end
	end)
	maid:give(humanoid.Died:Connect(function()
		self.alive = false
	end))
	return self
end

-- Calls fn(dt) every frame, just after the default camera, until it returns
-- true. Yields. Returns false if the round had to be dropped (the character
-- died or went away, or fn failed).
function Session.run(self: Session, fn: (dt: number) -> boolean?): boolean
	local thread = coroutine.running()
	local finished = false
	local function stop(ok: boolean)
		if finished then
			return
		end
		finished = true
		RunService:UnbindFromRenderStep(RENDER_NAME)
		task.defer(thread, ok)
	end
	RunService:BindToRenderStep(RENDER_NAME, Enum.RenderPriority.Camera.Value + 1, function(dt)
		if finished then
			return
		end
		if not self.alive or not self.root:IsDescendantOf(workspace) then
			self.alive = false
			stop(false)
			return
		end
		local ok, result = pcall(fn, math.min(dt, 0.1))
		if not ok then
			warn("[Farmerville] Training stopped by an error:", result)
			self.alive = false
			stop(false)
		elseif result == true then
			stop(true)
		end
	end)
	return coroutine.yield()
end

-- The clip by name, loaded on first use; nil if it can't play here.
function Session.track(self: Session, name: string): AnimationTrack?
	local t = self.tracks[name]
	if t == nil then
		t = AnimationLibrary.loadClip(self.humanoid, name) or false
		self.tracks[name] = t :: any
	end
	return if t then t :: AnimationTrack else nil
end

-- Switches the main clip. The old one fades out.
function Session.play(self: Session, name: string, fade: number?, speed: number?)
	local t = self:track(name)
	local old = self.playing
	if t and old == t and t.IsPlaying then
		t:AdjustSpeed(speed or 1)
		return
	end
	if old then
		old:Stop(fade or 0.2)
	end
	if t then
		t:Play(fade or 0.2, 1, speed or 1)
	end
	self.playing = t
end

-- Plays a one-shot over the main clip.
function Session.overlay(self: Session, name: string, fade: number?)
	local t = self:track(name)
	if t then
		t:Play(fade or 0.08)
	end
end

-- Stands the character on `ground` (its position is the feet), moving at `velocity`.
function Session.stand(self: Session, ground: CFrame, velocity: Vector3?)
	self.root.CFrame = ground * CFrame.new(0, self.feet, 0)
	self.root.AssemblyLinearVelocity = velocity or Vector3.zero
	self.root.AssemblyAngularVelocity = Vector3.zero
end

-- Eases the camera to `goal`; quick = how many times a second it halves the gap or so.
function Session.look(self: Session, goal: CFrame, dt: number, quick: number)
	local from = self.camera.CFrame
	self.camera.CFrame = from:Lerp(goal, 1 - math.exp(-quick * dt))
	self.camera.Focus = CFrame.new(self.root.Position)
end

-- A quick puff of dirt.
function Session.puff(self: Session, at: Vector3, count: number, size: number, color: Color3?)
	local part = Instance.new("Part")
	part.Anchored, part.CanCollide, part.CanQuery, part.CanTouch = true, false, false, false
	part.Transparency = 1
	part.Size = Vector3.new(size, 0.2, size)
	part.CFrame = CFrame.new(at)
	part.Parent = self.folder
	local e = Instance.new("ParticleEmitter")
	e.Texture = "rbxasset://textures/particles/smoke_main.dds"
	e.Color = ColorSequence.new(color or Color3.fromRGB(150, 112, 80))
	e.Size = NumberSequence.new(size * 0.35, size * 0.9)
	e.Transparency = NumberSequence.new(0.3, 1)
	e.Lifetime = NumberRange.new(0.5, 1)
	e.Speed = NumberRange.new(size * 1.5, size * 4)
	e.SpreadAngle = Vector2.new(70, 70)
	e.Acceleration = Vector3.new(0, -size * 3, 0)
	e.Enabled = false
	e.Parent = part
	e:Emit(count)
	task.delay(1.5, function()
		part:Destroy()
	end)
end

function Session.cleanup(self: Session)
	self.alive = false
	self.maid:clean()
end

return Session
