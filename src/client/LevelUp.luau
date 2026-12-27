--!strict
-- The level-up and rebirth celebration (docs/LEVELS.md): the player's clip
-- (Shared.Clips.LevelUp), a burst of light round the character and a banner.
--
--   LevelUp.start()
--   LevelUp.hold(reason, on)   while on, your own celebrations wait
--   LevelUp.shine(kind, root)  rings, a beam and sparks that go along with this body, without
--                              the clip or the banner. A racer's is the copy they see, not their own
--   LevelUp.live(kind, on)     while on, Training/LevelBar shows the levels of this kind as they come
--   LevelUp.seen(kind, level)  it has shown this one
--
-- The server tells everyone (Net.Celebration). Each client plays the clip for
-- its own character only, because that replicates through the Animator; the
-- light is made by every client near enough to see it. A celebration also waits
-- while its player's InMinigame attribute is true.
--
-- A level earned in a minigame (info.training) has none of that: it is shown once, at the
-- moment it is earned, and never again when the round is over. Training/LevelBar shows it to
-- you, and others see sparks round you. One that comes just as you leave, too late for the bar,
-- gets its banner right then, without the clip.

local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")

local Theme = require(script.Parent.UI.Theme)
local C = require(script.Parent.UI.Components)
local AnimationLibrary = require(script.Parent.Chase.AnimationLibrary)
local Net = require(script.Parent.Net) :: any

local LevelUp = {}

type Kind = "speed" | "strength" | "rebirth"
type Look = { clip: string, burstAt: number, color: Color3, title: string, line: string, size: number }

-- burstAt matches the clip's Burst marker.
local LOOKS: { [string]: Look } = {
	speed = { clip = "LevelUp_Speed", burstAt = 1.08, color = Color3.fromRGB(96, 190, 255), title = "LEVEL UP!", line = "Speed level %d", size = 1 },
	strength = { clip = "LevelUp_Strength", burstAt = 0.46, color = Color3.fromRGB(255, 132, 84), title = "LEVEL UP!", line = "Strength level %d", size = 1 },
	rebirth = { clip = "LevelUp_Strength", burstAt = 0.46, color = Color3.fromRGB(255, 212, 84), title = "REBORN!", line = "Rebirth %d", size = 1.7 },
}
local ORDER = { "rebirth", "strength", "speed" }
local SEE_DISTANCE = 250
local GAP = 2.4 -- seconds between two celebrations of one player

local localPlayer = Players.LocalPlayer
local holds: { [string]: boolean } = {}
local pending: { [number]: { [string]: number } } = {} -- userId -> kind -> newest level
local onBar: { [string]: boolean } = {} -- kinds the level bar is showing now
local earned: { [string]: number } = {} -- newest level a minigame gave you that you haven't been shown
local started = false

function LevelUp.hold(reason: string, on: boolean)
	holds[reason] = if on then true else nil
end

local function mustWait(player: Player): boolean
	if player:GetAttribute("InMinigame") == true then
		return true
	end
	return player == localPlayer and next(holds) ~= nil
end

local function tween(inst: Instance, seconds: number, goal: { [string]: any })
	TweenService:Create(inst, TweenInfo.new(seconds, Enum.EasingStyle.Quart, Enum.EasingDirection.Out), goal):Play()
end

local function lightPart(shape: Enum.PartType, color: Color3, transparency: number): Part
	local part = Instance.new("Part")
	part.Name = "FV_LevelUpLight"
	part.Shape = shape
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Transparency = transparency
	part.Anchored = true
	part.CanCollide = false
	part.CanTouch = false
	part.CanQuery = false
	part.CastShadow = false
	return part
end

-- Sparks and a glow that stay with the player. along: they keep up with someone who runs.
local function sparksRound(root: BasePart, look: Look, along: boolean?)
	local at = Instance.new("Attachment")
	at.Name = "FV_LevelUpSparks"
	at.Parent = root
	local sparks = Instance.new("ParticleEmitter")
	sparks.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparks.Color = ColorSequence.new(look.color, Color3.new(1, 1, 1))
	sparks.LightEmission = 1
	sparks.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.9 * look.size), NumberSequenceKeypoint.new(1, 0) })
	sparks.Lifetime = NumberRange.new(0.6, 1.2)
	sparks.Speed = NumberRange.new(10, 20)
	sparks.SpreadAngle = Vector2.new(180, 180)
	sparks.Acceleration = Vector3.new(0, -14, 0)
	sparks.Drag = 2
	sparks.LockedToPart = along == true
	sparks.Enabled = false
	sparks.Parent = at
	sparks:Emit(math.floor(45 * look.size))
	local glow = Instance.new("PointLight")
	glow.Color = look.color
	glow.Range = 18 * look.size
	glow.Brightness = 4
	glow.Parent = at
	tween(glow, 1, { Brightness = 0 })
	Debris:AddItem(at, 1.6)
end

-- Flat rings racing outwards, a column of light and sparks, from the feet.
local function burst(root: BasePart, humanoid: Humanoid, look: Look)
	local feet = root.Position - Vector3.new(0, root.Size.Y / 2 + humanoid.HipHeight - 0.1, 0)
	local onSide = CFrame.Angles(0, 0, math.rad(90)) -- a cylinder's length is its X axis
	for i = 1, 2 do
		task.delay((i - 1) * 0.12, function()
			local ring = lightPart(Enum.PartType.Cylinder, look.color, 0.35)
			ring.Size = Vector3.new(0.12, 2, 2)
			ring.CFrame = CFrame.new(feet) * onSide
			ring.Parent = workspace
			local width = (12 + i * 5) * look.size
			tween(ring, 0.7, { Size = Vector3.new(0.05, width, width), Transparency = 1 })
			Debris:AddItem(ring, 0.8)
		end)
	end
	local height = 16 * look.size
	local column = lightPart(Enum.PartType.Cylinder, look.color, 0.55)
	column.Size = Vector3.new(height, 5, 5)
	column.CFrame = CFrame.new(feet + Vector3.new(0, height / 2, 0)) * onSide
	column.Parent = workspace
	tween(column, 0.9, { Size = Vector3.new(height, 0.3, 0.3), Transparency = 1 })
	Debris:AddItem(column, 1)
	sparksRound(root, look)
end

-- burst() for someone on the move. It is fixed to them, flat on the ground they run over and
-- with a beam thin enough to see the way ahead.
local function burstAlong(root: BasePart, humanoid: Humanoid, look: Look)
	local feet = root.Size.Y / 2 + (if humanoid.RigType == Enum.HumanoidRigType.R6 then 2 else humanoid.HipHeight)
	local function fixed(size: Vector3, transparency: number, up: number): Part
		local part = lightPart(Enum.PartType.Cylinder, look.color, transparency)
		part.Anchored = false
		part.Massless = true
		part.Size = size
		local weld = Instance.new("Weld")
		weld.Part0, weld.Part1 = root, part
		weld.C0 = CFrame.new(0, up - feet, 0) * CFrame.Angles(0, 0, math.rad(90))
		weld.Parent = part
		part.Parent = workspace
		return part
	end
	for i = 1, 3 do
		task.delay((i - 1) * 0.18, function()
			if not root.Parent then
				return
			end
			local ring = fixed(Vector3.new(0.12, 2, 2), 0.25, 0.15)
			tween(ring, 0.8, { Size = Vector3.new(0.05, 9 + i * 3, 9 + i * 3), Transparency = 1 })
			Debris:AddItem(ring, 0.9)
		end)
	end
	local height = 14
	local beam = fixed(Vector3.new(height, 3, 3), 0.6, height / 2)
	tween(beam, 0.8, { Size = Vector3.new(height, 0.2, 0.2), Transparency = 1 })
	Debris:AddItem(beam, 0.9)
	sparksRound(root, look, true)
end

-- Your own big words, over the middle of the screen, never in the way of a click.
local function banner(look: Look, level: number)
	local gui, root = C.screen("FV_LevelUp", 30)
	local group = Instance.new("CanvasGroup")
	group.Name = "Banner"
	group.BackgroundTransparency = 1
	group.AnchorPoint = Vector2.new(0.5, 0.5)
	group.Position = UDim2.fromScale(0.5, 0.26)
	group.Size = UDim2.fromOffset(620, 170)
	group.Parent = root
	local scale = Instance.new("UIScale")
	scale.Scale = 0.4
	scale.Parent = group
	local function words(text: string, size: number, y: number, color: Color3)
		local label = C.label({
			Text = text,
			FontFace = Theme.Fonts.headingHeavy,
			TextSize = size,
			TextColor3 = color,
			TextXAlignment = Enum.TextXAlignment.Center,
			TextWrapped = false,
			Position = UDim2.fromOffset(0, y),
			Size = UDim2.new(1, 0, 0, size + 14),
			Parent = group,
		})
		Theme.textStroke(label, Theme.Colors.ink, 4, 0)
	end
	words(look.title, 72, 4, look.color)
	words(string.format(look.line, level), 40, 96, Color3.new(1, 1, 1))
	Theme.tween(scale, 0.4, { Scale = 1 }, Enum.EasingStyle.Back)
	task.delay(1.7, function()
		Theme.tween(group, 0.35, { GroupTransparency = 1 })
	end)
	Debris:AddItem(gui, 2.2)
end

local function playClip(humanoid: Humanoid, root: BasePart, name: string)
	if root.Anchored or humanoid.SeatPart then
		return
	end
	local track = AnimationLibrary.loadClip(humanoid, name)
	if not track then
		return
	end
	track:Play(0.12)
	-- Walking off cuts it short, so nobody slides about in a pose.
	local conn: RBXScriptConnection? = nil
	task.delay(0.3, function()
		if not track.IsPlaying then
			return
		end
		if humanoid.MoveDirection.Magnitude > 0.1 then
			track:Stop(0.2)
			return
		end
		conn = humanoid:GetPropertyChangedSignal("MoveDirection"):Connect(function()
			if humanoid.MoveDirection.Magnitude > 0.1 then
				track:Stop(0.2)
			end
		end)
	end)
	track.Ended:Once(function()
		if conn then
			conn:Disconnect()
		end
		track:Destroy()
	end)
end

local function play(player: Player, kind: string, level: number)
	local look = LOOKS[kind]
	local mine = player == localPlayer
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local alive = humanoid and humanoid.Health > 0 and root and root:IsA("BasePart")
	if mine and alive then
		playClip(humanoid :: Humanoid, root :: BasePart, look.clip)
	end
	task.wait(look.burstAt)
	if mine then
		banner(look, level)
	end
	local camera = workspace.CurrentCamera
	if alive and (root :: BasePart).Parent and camera then
		local part = root :: BasePart
		if (camera.CFrame.Position - part.Position).Magnitude < SEE_DISTANCE then
			burst(part, humanoid :: Humanoid, look)
		end
	end
end

local function run(player: Player)
	local queue = pending[player.UserId]
	while next(queue) and player.Parent do
		if mustWait(player) then
			task.wait(0.15)
			continue
		end
		for _, kind in ORDER do
			local level = queue[kind]
			if level then
				queue[kind] = nil
				local ok, err = pcall(play, player, kind, level)
				if not ok then
					warn("[Farmerville] Level-up celebration:", err)
				end
				break
			end
		end
		task.wait(GAP - 0.8)
	end
	pending[player.UserId] = nil
end

local function sparkle(player: Player, kind: string)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local camera = workspace.CurrentCamera
	if root and root:IsA("BasePart") and camera and (camera.CFrame.Position - root.Position).Magnitude < SEE_DISTANCE then
		sparksRound(root, LOOKS[kind])
	end
end

function LevelUp.shine(kind: string, root: BasePart?)
	local character = root and root.Parent
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if root and humanoid then
		burstAlong(root, humanoid, LOOKS[kind])
	end
end

local lastSeen: { [string]: number } = {}

-- What the bar was too late for.
local function showEarned(kind: string)
	local level = earned[kind]
	if level and not onBar[kind] then
		earned[kind] = nil
		lastSeen[kind] = level
		banner(LOOKS[kind], level)
		sparkle(localPlayer, kind)
	end
end

function LevelUp.seen(kind: string, level: number)
	lastSeen[kind] = level
	if earned[kind] and earned[kind] <= level then
		earned[kind] = nil
	end
end

function LevelUp.live(kind: string, on: boolean)
	onBar[kind] = on
	showEarned(kind)
end

function LevelUp.start()
	if started then
		return
	end
	started = true
	Net.Celebration:Connect(function(info: any)
		local player = Players:GetPlayerByUserId(tonumber(info.userId) or 0)
		local level = tonumber(info.level)
		if not player or not level or not LOOKS[info.kind] then
			return
		end
		if info.training then
			if player ~= localPlayer then
				sparkle(player, info.kind)
			elseif level > (lastSeen[info.kind] or 0) then -- the bar may have been first
				earned[info.kind] = level
				showEarned(info.kind)
			end
			return
		end
		if player == localPlayer and info.kind == "rebirth" then
			table.clear(lastSeen) -- back at level 1
			table.clear(earned)
		end
		local queue = pending[player.UserId]
		if queue then
			queue[info.kind] = level
			return
		end
		pending[player.UserId] = { [info.kind] = level }
		task.spawn(run, player)
	end)
end

return LevelUp
