--!strict
-- Keeps the player walking for as long as they hold the keys. Roblox's own controls can lose
-- a key that is still down: they only listen for the press, so one from before they were
-- switched off (a chase) or cancelled counts for nothing until it is pressed again.
--   KeepWalking.start(player, taken)   once; taken(): a minigame has the walking keys now
--   KeepWalking.vector() -> Vector3    where the player wants to go this frame, as Roblox's
--                                      controls count it (-Z ahead of the camera), lost keys included
--
-- It also tells the server when something stops a walk (WalkStopped), so that a player's "it
-- stops at random" can be looked up:
--   Lost     the controls had lost the key. This walks on for them
--   Focus    the game's window lost the keyboard to another program
--   Paused   Roblox stopped the game until the land around them had loaded
--   Frozen   the character was anchored, or had no walk speed

local GuiService = game:GetService("GuiService")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Net = require(script.Parent.Net)

local KeepWalking = {}

local GRACE = 0.1 -- seconds before a key counts as lost: Roblox may hear it a moment after us
local FROZEN = 0.5
local AFTER_MINIGAME = 1 -- a key lost this soon after one is no news
local REPORT_EVERY = 60 -- seconds between two reports of the same thing

-- As in Roblox's Keyboard module, where the left and right arrows turn the camera.
local WAYS: { [Enum.KeyCode]: Vector3 } = {
	[Enum.KeyCode.W] = Vector3.new(0, 0, -1),
	[Enum.KeyCode.Up] = Vector3.new(0, 0, -1),
	[Enum.KeyCode.S] = Vector3.new(0, 0, 1),
	[Enum.KeyCode.Down] = Vector3.new(0, 0, 1),
	[Enum.KeyCode.A] = Vector3.new(-1, 0, 0),
	[Enum.KeyCode.D] = Vector3.new(1, 0, 0),
}

local mending: Vector3? = nil -- what this walks on with, while the controls have lost a key
local controlsOf: (() -> any)? = nil

function KeepWalking.vector(): Vector3
	local controls = if controlsOf then controlsOf() else nil
	return mending or (if controls then controls:GetMoveVector() else Vector3.zero)
end

-- Where the keys that are down lead, as Roblox's controls count it.
function KeepWalking.wanted(held: { [Enum.KeyCode]: boolean }): Vector3
	local sum = Vector3.zero
	for key in held do
		sum += WAYS[key]
	end
	return Vector3.new(math.sign(sum.X), 0, math.sign(sum.Z))
end

-- What the controls make of it, with the directions they lost put back. nil: they lost none.
function KeepWalking.mend(wanted: Vector3, have: Vector3): Vector3?
	local x, z = have.X, have.Z
	if x == 0 then
		x = wanted.X
	end
	if z == 0 then
		z = wanted.Z
	end
	return if x == have.X and z == have.Z then nil else Vector3.new(x, 0, z)
end

function KeepWalking.start(player: Player, taken: () -> boolean)
	local held: { [Enum.KeyCode]: boolean } = {}
	local reported: { [string]: number } = {}
	local lostFor, frozenFor, takenAt = 0, 0, -math.huge
	local controls: any = nil

	local function report(what: string)
		local now = os.clock()
		if now - (reported[what] or -math.huge) < REPORT_EVERY then
			return
		end
		reported[what] = now
		warn("[Farmerville] Walking stopped:", what)
		task.spawn(Net.request, "WalkStopped", { what = what })
	end

	local function getControls(): any
		if not controls then
			pcall(function()
				local scripts = player:FindFirstChildOfClass("PlayerScripts")
				local module = scripts and scripts:FindFirstChild("PlayerModule")
				controls = if module then (require :: any)(module):GetControls() else nil
			end)
		end
		return controls
	end
	controlsOf = getControls

	UserInputService.InputBegan:Connect(function(input)
		-- A key pressed in a minigame or a text box is not for walking, also not afterwards.
		if WAYS[input.KeyCode] and not taken() and not UserInputService:GetFocusedTextBox() then
			held[input.KeyCode] = true
		end
	end)
	UserInputService.InputEnded:Connect(function(input)
		held[input.KeyCode] = nil
	end)
	-- From here on letting go may never be heard, and nobody should walk off by themselves.
	local function forget()
		table.clear(held)
	end
	UserInputService.WindowFocusReleased:Connect(function()
		if next(held) and not taken() then
			report("Focus")
		end
		forget()
	end)
	UserInputService.WindowFocused:Connect(forget)
	UserInputService.TextBoxFocused:Connect(forget)
	GuiService.MenuOpened:Connect(forget)
	player:GetPropertyChangedSignal("GameplayPaused"):Connect(function()
		if player.GameplayPaused and next(held) and not taken() then
			report("Paused")
		end
	end)

	local function step(dt: number)
		mending = nil
		if taken() then
			takenAt = os.clock()
			lostFor, frozenFor = 0, 0
			return
		end
		for key in held do
			if not UserInputService:IsKeyDown(key) then
				held[key] = nil
			end
		end
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		local root = character and character:FindFirstChild("HumanoidRootPart")
		local wanted = KeepWalking.wanted(held)
		if
			wanted == Vector3.zero
			or not humanoid
			or not root
			or not root:IsA("BasePart")
			or humanoid.Health <= 0
			or humanoid.PlatformStand -- flying
			or humanoid.Sit
			or player.GameplayPaused
			or GuiService.SelectedObject
		then
			lostFor, frozenFor = 0, 0
			return
		end
		frozenFor = if root.Anchored or humanoid.WalkSpeed <= 0 then frozenFor + dt else 0
		if frozenFor >= FROZEN then
			report("Frozen")
		end
		local c = getControls()
		local mended = if c then KeepWalking.mend(wanted, c:GetMoveVector()) else nil
		if not mended then
			lostFor = 0
			return
		end
		lostFor += dt
		if lostFor >= GRACE then
			if os.clock() - takenAt > AFTER_MINIGAME then
				report("Lost")
			end
			mending = mended
			player:Move(mended, true)
		end
	end
	local broken = false
	-- Just after Roblox's controls, which tell the character where to go every frame.
	RunService:BindToRenderStep("FV_KeepWalking", Enum.RenderPriority.Input.Value + 1, function(dt)
		local ok, err = pcall(step, dt)
		if not ok and not broken then
			broken = true
			warn("[Farmerville] KeepWalking:", err)
		end
	end)
end

return KeepWalking
