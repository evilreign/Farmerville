-- Flight for the local character. Only admins can fly: AdminPanel calls
-- setAllowed from PlayerState.isAdmin, and the server (AdminService) puts
-- anyone else who flies back on the ground.
--   Flight.init(player)        once, from App.start
--   Flight.toggle()            F key, the admin menu, the mobile button
--   Flight.setAllowed(on)      false also lands
--   Flight.setEnabled(on)
--   Flight.isFlying()          boolean
--   Flight.setFast(on) / Flight.toggleFast()   V key (40 <-> 100 studs/s)
--   Flight.setVertical(dir)    -1 / 0 / 1 (mobile up / down buttons)
--   Flight.Changed             Signal(flying: boolean, fast: boolean)
--
-- Controls while flying: move with WASD / thumbstick (camera-relative; look
-- up or down to climb or dive), Space (or the jump button) up, LeftControl
-- down, V toggles fast, F lands. Space/Ctrl are used because build mode owns
-- Q / E (rotate) and Shift (free fence angle).
--
-- How it works: an Attachment on the HumanoidRootPart drives a LinearVelocity
-- (world-space velocity, smooth acceleration) and an AlignOrientation (keeps
-- the body upright facing the camera, with a slight lean into the motion).
-- The Humanoid is PlatformStanding so it does not fight the constraints; the
-- character's own idle animation keeps playing so it hovers naturally. On
-- landing the humanoid is put back into Freefall and lands normally. Death,
-- respawn, sitting and removal all switch flight off cleanly.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Signal = require(script.Parent.Signal)
local Context = require(script.Parent.Context)

local Flight = {}

Flight.SPEED = 40
Flight.FAST_SPEED = 100
Flight.VERTICAL_SPEED = 32
Flight.ACCELERATION = 6 -- response rate (1/s): higher = snappier
Flight.LEAN_DEGREES = 12

Flight.Changed = Signal.new()

type Rig = {
	character: Model,
	humanoid: Humanoid,
	root: BasePart,
	attachment: Attachment,
	velocity: LinearVelocity,
	align: AlignOrientation,
	conns: { RBXScriptConnection },
	idleTrack: AnimationTrack?,
	current: Vector3,
	wasAutoRotate: boolean,
}

local rig: Rig? = nil
local allowed = false
local fast = false
local verticalInput = 0 -- from mobile buttons
local player: Player? = nil
local initialised = false
local controls: any = nil
local controlsLookedUp = false

local function getCharacterParts(): (Model?, Humanoid?, BasePart?)
	local p = player or Context.player
	local character = p and p.Character
	if not character then
		return nil, nil, nil
	end
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local root = character:FindFirstChild("HumanoidRootPart")
	if not humanoid or not root or not root:IsA("BasePart") then
		return character, nil, nil
	end
	return character, humanoid, root
end

-- The default PlayerModule's controls give a camera-local move vector that
-- keeps working while the humanoid is PlatformStanding. Found lazily and
-- never waited on; Humanoid.MoveDirection is the fallback.
local function getControls(): any
	if controlsLookedUp then
		return controls
	end
	controlsLookedUp = true
	pcall(function()
		local p = player or Context.player
		local scripts = p and p:FindFirstChildOfClass("PlayerScripts")
		local module = scripts and scripts:FindFirstChild("PlayerModule")
		if module and module:IsA("ModuleScript") then
			local playerModule = (require :: any)(module)
			controls = playerModule:GetControls()
		end
	end)
	return controls
end

local function textBoxFocused(): boolean
	local ok, box = pcall(function()
		return UserInputService:GetFocusedTextBox()
	end)
	return ok and box ~= nil
end

local function keyDown(key: Enum.KeyCode): boolean
	local ok, down = pcall(function()
		return UserInputService:IsKeyDown(key)
	end)
	return ok and down == true
end

-- World-space direction the player wants to move in (length 0..1).
local function moveDirection(humanoid: Humanoid): Vector3
	local camera = Workspace.CurrentCamera
	local c = getControls()
	if c and camera then
		local ok, mv = pcall(function()
			return c:GetMoveVector()
		end)
		if ok and typeof(mv) == "Vector3" and mv.Magnitude > 0.01 then
			-- camera-local: X right, -Z forward. Use the full camera look so
			-- looking up while moving forward climbs.
			local cf = camera.CFrame
			local dir = cf.RightVector * mv.X + cf.LookVector * -mv.Z
			if dir.Magnitude > 1 then
				dir = dir.Unit
			end
			return dir
		end
	end
	local md = humanoid.MoveDirection
	if md.Magnitude > 1 then
		md = md.Unit
	end
	return md
end

local function verticalAmount(humanoid: Humanoid): number
	if textBoxFocused() then
		return verticalInput
	end
	local v = verticalInput
	if keyDown(Enum.KeyCode.Space) or humanoid.Jump then
		v += 1
	end
	if keyDown(Enum.KeyCode.LeftControl) or keyDown(Enum.KeyCode.RightControl) then
		v -= 1
	end
	return math.clamp(v, -1, 1)
end

-- Plays the character's own idle animation while hovering (the default
-- Animate script stops its tracks while PlatformStanding).
local function playIdle(r: Rig)
	pcall(function()
		local animate = r.character:FindFirstChild("Animate")
		local idleFolder = animate and animate:FindFirstChild("idle")
		local anim = idleFolder and idleFolder:FindFirstChildOfClass("Animation")
		local animator = r.humanoid:FindFirstChildOfClass("Animator")
		if anim and animator then
			local track = animator:LoadAnimation(anim)
			track.Priority = Enum.AnimationPriority.Movement
			track.Looped = true
			track:Play(0.25)
			r.idleTrack = track
		end
	end)
end

local function step(dt: number)
	local r = rig
	if not r then
		return
	end
	if not r.root.Parent or not r.humanoid.Parent or r.humanoid.Health <= 0 then
		Flight.setEnabled(false)
		return
	end
	local speed = if fast then Flight.FAST_SPEED else Flight.SPEED
	local dir = moveDirection(r.humanoid)
	local vertical = verticalAmount(r.humanoid)
	local target = dir * speed + Vector3.new(0, vertical * (if fast then Flight.VERTICAL_SPEED * 1.8 else Flight.VERTICAL_SPEED), 0)
	-- smooth acceleration / braking (frame-rate independent)
	local alpha = 1 - math.exp(-Flight.ACCELERATION * math.max(dt, 0))
	r.current = r.current:Lerp(target, alpha)
	if r.current.Magnitude < 0.05 and target.Magnitude == 0 then
		r.current = Vector3.zero
	end
	r.velocity.VectorVelocity = r.current

	-- face the camera's heading, leaning gently into the motion
	local camera = Workspace.CurrentCamera
	local look = if camera then camera.CFrame.LookVector else r.root.CFrame.LookVector
	local flatLook = Vector3.new(look.X, 0, look.Z)
	if flatLook.Magnitude < 1e-3 then
		flatLook = Vector3.new(r.root.CFrame.LookVector.X, 0, r.root.CFrame.LookVector.Z)
	end
	if flatLook.Magnitude < 1e-3 then
		flatLook = Vector3.new(0, 0, -1)
	end
	local facing = CFrame.lookAt(Vector3.zero, flatLook.Unit)
	local localVel = facing:VectorToObjectSpace(r.current) / math.max(speed, 1)
	local pitch = math.rad(Flight.LEAN_DEGREES) * math.clamp(localVel.Z, -1, 1) -- forward (-Z) leans nose down
	local roll = math.rad(Flight.LEAN_DEGREES * 0.6) * math.clamp(-localVel.X, -1, 1)
	r.align.CFrame = facing * CFrame.Angles(pitch, 0, roll)
end

local function teardown(r: Rig, land: boolean)
	for _, c in r.conns do
		c:Disconnect()
	end
	r.conns = {}
	if r.idleTrack then
		pcall(function()
			(r.idleTrack :: AnimationTrack):Stop(0.2)
		end)
	end
	r.velocity:Destroy()
	r.align:Destroy()
	r.attachment:Destroy()
	if r.humanoid.Parent then
		r.humanoid.PlatformStand = false
		r.humanoid.AutoRotate = r.wasAutoRotate
		if land and r.humanoid.Health > 0 then
			-- fall the rest of the way and land with the normal animations
			pcall(function()
				r.humanoid:ChangeState(Enum.HumanoidStateType.Freefall)
			end)
		end
	end
	if r.root.Parent then
		-- keep a little of the flight momentum, but never fling the character
		local v = r.current
		r.root.AssemblyLinearVelocity = Vector3.new(v.X * 0.3, math.min(v.Y, 0) * 0.3, v.Z * 0.3)
	end
end

function Flight.isFlying(): boolean
	return rig ~= nil
end

function Flight.isFast(): boolean
	return fast
end

function Flight.setEnabled(on: boolean)
	if on == (rig ~= nil) then
		return
	end
	if not on then
		local r = rig :: Rig
		rig = nil
		verticalInput = 0
		teardown(r, true)
		Flight.Changed:Fire(false, fast)
		return
	end
	if not allowed or Players.LocalPlayer:GetAttribute("InMinigame") or Players.LocalPlayer:GetAttribute("Riding") then
		return
	end
	local character, humanoid, root = getCharacterParts()
	if not character or not humanoid or not root or humanoid.Health <= 0 then
		return
	end
	if humanoid.Sit then
		humanoid.Sit = false
	end

	local attachment = Instance.new("Attachment")
	attachment.Name = "FV_FlightAttachment"
	attachment.Parent = root

	local velocity = Instance.new("LinearVelocity")
	velocity.Name = "FV_FlightVelocity"
	velocity.Attachment0 = attachment
	velocity.RelativeTo = Enum.ActuatorRelativeTo.World
	velocity.VelocityConstraintMode = Enum.VelocityConstraintMode.Vector
	velocity.MaxForce = math.huge
	velocity.VectorVelocity = Vector3.zero
	velocity.Parent = root

	local align = Instance.new("AlignOrientation")
	align.Name = "FV_FlightAlign"
	align.Mode = Enum.OrientationAlignmentMode.OneAttachment
	align.Attachment0 = attachment
	align.RigidityEnabled = false
	align.Responsiveness = 18
	align.MaxTorque = math.huge
	align.MaxAngularVelocity = math.huge
	local look = root.CFrame.LookVector
	local flatLook = Vector3.new(look.X, 0, look.Z)
	align.CFrame = if flatLook.Magnitude > 1e-3 then CFrame.lookAt(Vector3.zero, flatLook.Unit) else CFrame.new()
	align.Parent = root

	local r: Rig = {
		character = character,
		humanoid = humanoid,
		root = root,
		attachment = attachment,
		velocity = velocity,
		align = align,
		conns = {},
		idleTrack = nil,
		-- start from the current motion so take-off is smooth (and a small lift)
		current = Vector3.new(root.AssemblyLinearVelocity.X, math.max(root.AssemblyLinearVelocity.Y, 6), root.AssemblyLinearVelocity.Z),
		wasAutoRotate = humanoid.AutoRotate,
	}
	humanoid.AutoRotate = false
	humanoid.PlatformStand = true
	rig = r
	playIdle(r)

	table.insert(r.conns, RunService.RenderStepped:Connect(function(dt)
		local ok, err = pcall(step, dt)
		if not ok then
			warn("[Flight] step error:", err)
		end
	end))
	table.insert(r.conns, humanoid.Died:Connect(function()
		if rig == r then
			Flight.setEnabled(false)
		end
	end))
	table.insert(r.conns, humanoid:GetPropertyChangedSignal("Sit"):Connect(function()
		if humanoid.Sit and rig == r then
			Flight.setEnabled(false)
		end
	end))
	table.insert(r.conns, character.AncestryChanged:Connect(function(_, parent)
		if parent == nil and rig == r then
			Flight.setEnabled(false)
		end
	end))
	Flight.Changed:Fire(true, fast)
end

function Flight.setAllowed(on: boolean)
	allowed = on
	if not on then
		Flight.setEnabled(false)
	end
end

function Flight.toggle()
	Flight.setEnabled(rig == nil)
end

function Flight.setFast(on: boolean)
	if fast == on then
		return
	end
	fast = on
	if rig then
		Flight.Changed:Fire(true, fast)
	end
end

function Flight.toggleFast()
	Flight.setFast(not fast)
end

function Flight.setVertical(dir: number)
	verticalInput = math.clamp(dir, -1, 1)
end

function Flight.init(p: Player?)
	if initialised then
		return
	end
	initialised = true
	player = p or Context.player
	local pl = player
	if pl then
		-- a new character always starts on its feet
		pl.CharacterAdded:Connect(function()
			if rig then
				local r = rig :: Rig
				rig = nil
				verticalInput = 0
				teardown(r, false)
				Flight.Changed:Fire(false, fast)
			end
		end)
		pcall(function()
			pl.CharacterRemoving:Connect(function()
				if rig then
					Flight.setEnabled(false)
				end
			end)
		end)
	end
	UserInputService.InputBegan:Connect(function(input, processed)
		if processed or input.UserInputType ~= Enum.UserInputType.Keyboard then
			return
		end
		if input.KeyCode == Enum.KeyCode.F then
			Flight.toggle()
		elseif input.KeyCode == Enum.KeyCode.V and rig then
			Flight.toggleFast()
		end
	end)
end

-- For tests.
Flight._step = step
function Flight._rig()
	return rig
end

return Flight
