--!strict
-- The inside of a crate that opens (client/CrateShow.luau): wood that fades to black further down, with golden light coming out.
--   CrateInside.dress(model) -> { open: () -> (), close: () -> () }
-- Dress it as it is built, at the origin and not in the world yet: what goes in hangs on CrateBody and moves
-- with it. A little light falls out while the lid rattles; open() lets it all out, close() takes it back.
--
-- An imported crate has a bright sheet just under its lid (CrateGlow), which shows as a line of light while
-- the crate is shut. Here it is lowered and turned black, and hides where the items of the wheel change.
local PhoneMode = require(script.Parent.PhoneMode)
local CrateSpin = require(script.Parent.UI.CrateSpin)
local Theme = require(script.Parent.UI.Theme)

local CrateInside = {}

local GOLD = Color3.fromRGB(255, 200, 84)
local BLACK = Color3.fromRGB(9, 7, 6)
local HALF = 1.38 -- studs from the middle to the shades: in front of the posts and irons in the corners
local SHADE = NumberSequence.new({
	NumberSequenceKeypoint.new(0, 1),
	NumberSequenceKeypoint.new(0.3, 0.9),
	NumberSequenceKeypoint.new(0.6, 0.4),
	NumberSequenceKeypoint.new(0.82, 0),
	NumberSequenceKeypoint.new(1, 0),
})
local PEEK, FULL = 0.7, 2.2 -- brightness: rattling, and open
local OPENS, CLOSES = 0.5, 0.35 -- seconds

local function nothing() end

local function spotOn(body: BasePart, at: Vector3): Attachment
	local spot = Instance.new("Attachment")
	spot.Name = "Inside"
	spot.CFrame = body.CFrame:ToObjectSpace(CFrame.new(at))
	spot.Parent = body
	return spot
end

local function hang(part: BasePart, body: BasePart, at: CFrame)
	part.CFrame = at
	local weld = part:FindFirstChildOfClass("Weld") or Instance.new("Weld")
	weld.Part0, weld.Part1 = body, part
	weld.C0, weld.C1 = body.CFrame:ToObjectSpace(at), CFrame.identity
	weld.Parent = part
end

function CrateInside.dress(model: Model): { open: () -> (), close: () -> () }
	local body = model:FindFirstChild("CrateBody")
	local sheet = model:FindFirstChild("CrateGlow")
	if not (body and body:IsA("BasePart") and sheet and sheet:IsA("BasePart")) then
		return { open = nothing, close = nothing } -- not imported
	end

	sheet.Color = BLACK
	sheet.Material = Enum.Material.SmoothPlastic
	hang(sheet, body, sheet.CFrame + Vector3.new(0, CrateSpin.DARK - sheet.CFrame.Y, 0))
	-- The crate's own wood shows at the top; in front of it hangs a shade that gets black further down.
	local top, low = CrateSpin.MOUTH - 0.02, CrateSpin.DARK - 0.1
	local shades: { Frame } = {}
	for i = 0, 3 do
		local wall = Instance.new("Part")
		wall.Name = "InsideShade"
		wall.Size = Vector3.new(2 * HALF, top - low, 0.05)
		wall.Transparency = 1
		wall.CanCollide, wall.CanTouch, wall.CanQuery, wall.CastShadow, wall.Massless = false, false, false, false, true
		hang(wall, body, CFrame.Angles(0, i * math.pi / 2, 0) * CFrame.new(0, (top + low) / 2, HALF + 0.025))
		local gui = Instance.new("SurfaceGui")
		gui.Face = Enum.NormalId.Front -- to the middle
		gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		gui.PixelsPerStud = 50
		gui.LightInfluence = 0
		local shade = Instance.new("Frame")
		shade.Size = UDim2.fromScale(1, 1)
		shade.BackgroundColor3 = BLACK
		shade.BorderSizePixel = 0
		local fade = Instance.new("UIGradient")
		fade.Rotation = 90 -- from the top down
		fade.Transparency = SHADE
		fade.Parent = shade
		shade.Parent = gui
		gui.Parent = wall
		wall.Parent = model
		table.insert(shades, shade)
	end

	local slow = PhoneMode.level() >= 2
	local light = Instance.new("PointLight")
	light.Color = GOLD
	light.Range = 11
	light.Brightness = PEEK
	light.Shadows = false
	light.Parent = spotOn(body, Vector3.new(0, CrateSpin.MOUTH + 0.2, 0))

	-- Rays that fan out behind the items, so that they don't veil them.
	local rays: { [Beam]: { number } } = {}
	local side = if slow then 1 else 2
	for i = -side, side do
		local x = i * 2 / side
		local ray = Instance.new("Beam")
		ray.Attachment0 = spotOn(body, Vector3.new(x * 0.5, CrateSpin.MOUTH - 0.4, 1.2))
		ray.Attachment1 = spotOn(body, Vector3.new(x * 1.5, 7.4 - math.abs(x) * 0.7, 1.2))
		ray.Color = ColorSequence.new(GOLD)
		ray.LightEmission, ray.LightInfluence = 1, 0
		ray.FaceCamera = true
		ray.Segments = 1
		ray.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1), -- it is black down there
			NumberSequenceKeypoint.new(0.3, 0.6),
			NumberSequenceKeypoint.new(0.6, 0.78),
			NumberSequenceKeypoint.new(1, 1),
		})
		ray.Width0, ray.Width1 = 0, 0
		ray.Enabled = false
		ray.Parent = body
		rays[ray] = { 0.2, 1 }
	end

	local motes: ParticleEmitter? = nil
	if not slow then
		local emitter = Instance.new("ParticleEmitter")
		emitter.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		emitter.Color = ColorSequence.new(GOLD)
		emitter.LightEmission, emitter.LightInfluence = 1, 0
		emitter.Rate = 9
		emitter.Lifetime = NumberRange.new(1, 1.8)
		emitter.Speed = NumberRange.new(1.4, 3)
		emitter.SpreadAngle = Vector2.new(38, 38)
		emitter.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.3), NumberSequenceKeypoint.new(1, 0) })
		emitter.Enabled = false
		emitter.Parent = spotOn(body, Vector3.new(0, CrateSpin.DARK + 0.2, 0))
		motes = emitter
	end

	return {
		open = function()
			Theme.tween(light, OPENS, { Brightness = FULL })
			for ray, wide in rays do
				ray.Enabled = true
				Theme.tween(ray, OPENS, { Width0 = wide[1], Width1 = wide[2] })
			end
			if motes then
				motes.Enabled = true
			end
		end,
		close = function()
			Theme.tween(light, CLOSES, { Brightness = 0 })
			for ray in rays do
				Theme.tween(ray, CLOSES, { Width0 = 0, Width1 = 0 })
			end
			for _, shade in shades do
				Theme.tween(shade, CLOSES, { BackgroundTransparency = 1 })
			end
			if motes then
				motes.Enabled = false
			end
		end,
	}
end

return CrateInside
