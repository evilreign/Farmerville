--!strict
-- What the valleys of World 1 and World 2 are both made with: lights, fires, the dark of the
-- animal tunnels, signs and the invisible walls.
--   ValleyKit.lamp(part, color, range, brightness?)
--   ValleyKit.lightFires(model, flames, partName?)   sets the model's Glow part, or another, on fire
--   ValleyKit.voidEffects(tunnel, look, parent, rng) mist, sparks and blinking eyes
--   ValleyKit.blackLining(tunnels)                   no grey stone round the black of a tunnel
--   ValleyKit.label(face, part, big, small?, ink)    words on a part
--   ValleyKit.boundary(layout, parent)               walls round the hub and the valley

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Build = require(ReplicatedStorage.Shared.Util.Build)

local ValleyKit = {}

local M = Enum.Material
local TAU = math.pi * 2

export type TunnelLook = { model: string, lamp: Color3, mist: { Color3 }, motes: Color3 }

local SMOKE = "rbxasset://textures/particles/smoke_main.dds"
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local FIRE = "rbxasset://textures/particles/fire_main.dds"

function ValleyKit.lamp(part: BasePart, color: Color3, range: number, brightness: number?)
	local light = Instance.new("PointLight")
	light.Color = color
	light.Range = range
	light.Brightness = brightness or 1
	light.Shadows = false
	light.Parent = part
end

-- Fades in, holds and fades out.
local function fade(shown: number): NumberSequence
	return NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.2, shown),
		NumberSequenceKeypoint.new(0.6, shown),
		NumberSequenceKeypoint.new(1, 1),
	})
end

-- A burning fire: tongues of flame, embers and a little smoke rise from the
-- modelled flame, which the client keeps licking and flickering (tag W1_Fire,
-- client World1.luau).
function ValleyKit.lightFires(model: Model, flames: number, partName: string?)
	local glow = model:FindFirstChild(partName or "Glow", true)
	if not (glow and glow:IsA("BasePart")) then
		return
	end
	Build.decor(glow)
	-- The part's own axes, tallest-standing first: importers turn meshes round.
	local cf, size = glow.CFrame, glow.Size
	local axes = {
		{ dir = cf.RightVector, length = size.X },
		{ dir = cf.UpVector, length = size.Y },
		{ dir = cf.LookVector, length = size.Z },
	}
	table.sort(axes, function(a, b)
		return math.abs(a.dir.Y) > math.abs(b.dir.Y)
	end)
	local tall = axes[1].length
	local long, short = axes[2], axes[3]
	if long.length < short.length then
		long, short = short, long
	end
	local wide = short.length
	local bottom = glow.Position - Vector3.new(0, tall / 2, 0)
	-- Two flames stand at the two ends of the part.
	local across, out = long.dir, (long.length - wide) / 2
	for i = 1, flames do
		local side = if flames == 1 then 0 else i * 2 - 3
		local source = Build.part({
			Name = "Fire",
			Size = Vector3.new(wide * 0.45, tall * 0.2, wide * 0.45),
			CFrame = CFrame.new(bottom + across * out * side + Vector3.new(0, tall * 0.3, 0)),
			Transparency = 1,
			decor = true,
			Parent = model,
		})
		local fire = Instance.new("ParticleEmitter")
		fire.Name = "Flames"
		fire.Texture = FIRE
		fire.Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, Color3.fromRGB(255, 226, 120)),
			ColorSequenceKeypoint.new(0.5, Color3.fromRGB(255, 148, 44)),
			ColorSequenceKeypoint.new(1, Color3.fromRGB(214, 62, 24)),
		})
		fire.Transparency = fade(0.25)
		fire.Size = NumberSequence.new(wide * 0.75, wide * 0.15)
		fire.Lifetime = NumberRange.new(0.45, 0.85)
		fire.Speed = NumberRange.new(tall * 1.1, tall * 1.7)
		fire.SpreadAngle = Vector2.new(9, 9)
		fire.Rotation = NumberRange.new(-15, 15)
		fire.RotSpeed = NumberRange.new(-50, 50)
		fire.Rate = 16
		fire.LightEmission = 0.8
		fire.LightInfluence = 0
		fire.Parent = source
		local embers = Instance.new("ParticleEmitter")
		embers.Name = "Embers"
		embers.Texture = SPARKLE
		embers.Color = ColorSequence.new(Color3.fromRGB(255, 206, 110), Color3.fromRGB(255, 96, 32))
		embers.Transparency = fade(0)
		embers.Size = NumberSequence.new(0.22, 0.05)
		embers.Lifetime = NumberRange.new(1.2, 2.4)
		embers.Speed = NumberRange.new(2, 4)
		embers.SpreadAngle = Vector2.new(22, 22)
		embers.Acceleration = Vector3.new(0.4, 1, 0)
		embers.Rate = 3
		embers.LightEmission = 1
		embers.LightInfluence = 0
		embers.Parent = source
		local smoke = Instance.new("ParticleEmitter")
		smoke.Name = "Smoke"
		smoke.Texture = SMOKE
		smoke.Color = ColorSequence.new(Color3.fromRGB(120, 112, 108))
		smoke.Transparency = fade(0.86)
		smoke.Size = NumberSequence.new(wide * 0.6, wide * 1.6)
		smoke.Lifetime = NumberRange.new(1.8, 2.8)
		smoke.Speed = NumberRange.new(2.5, 3.5)
		smoke.SpreadAngle = Vector2.new(8, 8)
		smoke.RotSpeed = NumberRange.new(-25, 25)
		smoke.Rate = 2
		smoke.Parent = source
		ValleyKit.lamp(source, Color3.fromRGB(255, 160, 70), 18, 1.6)
	end
	glow:AddTag("W1_Fire")
end

function ValleyKit.voidEffects(tunnel: { void: Vector3, inward: Vector3 }, look: TunnelLook, parent: Instance, rng: Random)
	local at = tunnel.void + Vector3.new(0, 7, 0)
	local frame = CFrame.lookAt(at, at + tunnel.inward)
	local source = Build.part({
		Name = "VoidMist",
		Size = Vector3.new(13, 12, 0.4),
		CFrame = frame,
		Transparency = 1,
		decor = true,
		Parent = parent,
	})
	local mist = Instance.new("ParticleEmitter")
	mist.Name = "Mist"
	mist.Texture = SMOKE
	mist.Color = ColorSequence.new(look.mist[1], look.mist[2])
	mist.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.3, 0.72),
		NumberSequenceKeypoint.new(1, 1),
	})
	mist.Size = NumberSequence.new(3, 6)
	mist.Lifetime = NumberRange.new(3, 5)
	mist.Speed = NumberRange.new(0.8, 2)
	mist.RotSpeed = NumberRange.new(-20, 20)
	mist.Rate = 5
	mist.LightInfluence = 0.4
	mist.EmissionDirection = Enum.NormalId.Front
	mist.Parent = source
	local motes = Instance.new("ParticleEmitter")
	motes.Name = "Motes"
	motes.Texture = SPARKLE
	motes.Color = ColorSequence.new(look.motes)
	motes.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.4, 0.25),
		NumberSequenceKeypoint.new(1, 1),
	})
	motes.Size = NumberSequence.new(0.28)
	motes.Lifetime = NumberRange.new(3, 6)
	motes.Speed = NumberRange.new(0.4, 1.4)
	motes.SpreadAngle = Vector2.new(35, 35)
	motes.Rate = 3
	motes.LightEmission = 1
	motes.EmissionDirection = Enum.NormalId.Front
	motes.Parent = source
	-- Two pairs of eyes that blink in the dark (client World1.luau).
	for _ = 1, 2 do
		local eyes = Build.model("Eyes")
		local c = frame * CFrame.new(rng:NextNumber(-4.5, 4.5), rng:NextNumber(-4.5, -1), -0.35)
		for s = -1, 1, 2 do
			Build.cylinder({
				Name = "Eye",
				Height = 0.08,
				Diameter = 0.42,
				CFrame = c * CFrame.new(s * 0.5, 0, 0) * CFrame.Angles(math.pi / 2, 0, 0),
				Material = M.Neon,
				Color = Color3.fromRGB(255, 226, 140),
				Transparency = 1,
				decor = true,
				Parent = eyes,
			})
		end
		eyes:AddTag("W1_Eyes")
		eyes.Parent = parent
	end
end

-- The models' lining ("Throat") is painted as grey stone at the front, which showed as a frame round
-- the black and as a grey floor before it. Here it is as black as the dark behind it.
function ValleyKit.blackLining(tunnels: Instance)
	for _, d in tunnels:GetDescendants() do
		if d:IsA("MeshPart") and d.Name == "Throat" then
			for _, picture in d:GetChildren() do
				if picture:IsA("SurfaceAppearance") then
					picture:Destroy()
				end
			end
			d.TextureID = ""
			d.Material, d.Color = M.Neon, Color3.new()
			d:SetAttribute("FV_Styled", true) -- Style would make it lighter
		end
	end
end

function ValleyKit.label(face: Enum.NormalId, parent: BasePart, big: string, small: string?, ink: Color3)
	local gui = Instance.new("SurfaceGui")
	gui.Name = "Sign_" .. face.Name
	gui.Face = face
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 25
	gui.LightInfluence = 0
	local function line(name: string, text: string, y: number, h: number)
		local t = Instance.new("TextLabel")
		t.Name = name
		t.BackgroundTransparency = 1
		t.Position = UDim2.fromScale(0.03, y)
		t.Size = UDim2.fromScale(0.94, h)
		t.Font = Enum.Font.FredokaOne
		t.Text = text
		t.TextScaled = true
		t.TextColor3 = ink
		t.Parent = gui
	end
	line("Title", big, if small then 0.06 else 0.1, if small then 0.56 else 0.8)
	if small then
		line("Subtitle", small, 0.64, 0.28)
	end
	gui.Parent = parent
end

-------------------------------------------------------------------------------
-- Invisible walls: nobody climbs out, and nobody walks into a tunnel. The
-- animals coming out are moved by the server, so walls don't stop them.
-------------------------------------------------------------------------------
-- With an ENTRY in the layout, a bay in the hub's south wall lets players into that tunnel.
function ValleyKit.boundary(Layout: any, parent: Instance)
	local HEIGHT, OUT = 120, 1.5
	local points: { Vector2 } = {}
	local half = Layout.BARRIER_WIDTH / 2
	-- Clockwise from the barrier's west post, round the hub to the east post,
	-- then down the east side of the valley and back up the west side.
	table.insert(points, Vector2.new(-half, Layout.BARRIER_Z))
	local a0 = math.asin((half + 6) / (Layout.HUB_RADIUS + OUT))
	for i = 0, 24 do
		local a = a0 + (TAU - 2 * a0) * i / 24 -- from north-west round by the south
		local entry = Layout.ENTRY
		if entry and i == 12 then -- due south
			local w = entry.halfWidth
			for _, p in { { -w, entry.mouth }, { -w, entry.last }, { w, entry.last }, { w, entry.mouth } } do
				table.insert(points, Vector2.new(p[1], p[2]))
			end
		else
			table.insert(points, Vector2.new(-math.sin(a), -math.cos(a)) * (Layout.HUB_RADIUS + OUT))
		end
	end
	table.insert(points, Vector2.new(half, Layout.BARRIER_Z))
	local steps = math.ceil((Layout.BARRIER_Z - Layout.VALLEY_END_Z) / 13)
	for i = 1, steps do
		local z = Layout.BARRIER_Z + (Layout.VALLEY_END_Z - Layout.BARRIER_Z) * i / steps
		table.insert(points, Vector2.new(Layout.halfWidth(z, 1) + OUT, z - (if i == steps then OUT else 0)))
	end
	for i = steps, 1, -1 do
		local z = Layout.BARRIER_Z + (Layout.VALLEY_END_Z - Layout.BARRIER_Z) * i / steps
		table.insert(points, Vector2.new(-Layout.halfWidth(z, -1) - OUT, z - (if i == steps then OUT else 0)))
	end
	for i, a in points do
		local b = points[i % #points + 1]
		local mid = (a + b) / 2
		local along = b - a
		local at = Layout.toWorld(mid.X, HEIGHT / 2 - 4, mid.Y)
		Build.part({
			Name = "Wall",
			Size = Vector3.new(1, HEIGHT, along.Magnitude + 1),
			CFrame = CFrame.lookAt(at, at + Vector3.new(along.X, 0, along.Y)),
			Transparency = 1,
			noShadow = true,
			Parent = parent,
		})
	end
end

return ValleyKit
