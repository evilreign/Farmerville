--!strict
-- The mechanical bull's models (assets/World1/W1Pack_Bull.glb,
-- W1Pack_BullWest.glb and W1Pack_BullMore.glb, made by assets/blender/bull.py, and World 2's
-- W1Pack_BullMine.glb, W1Pack_BullDeep.glb and W1Pack_BullCore.glb, by assets/blender/bull_w2). Until a pack is imported, simple part-built shapes
-- of the same size stand in, so the minigame can be tried straight away.
--
--   BullModels.bull(tier, cframe) -> Model    the middle of its mat on cframe, facing cframe.LookVector
--   BullModels.face(tier) -> Model            only its head, at the origin, facing -Z
--   BullModels.spawn(name, cframe, scale?, parent?) -> Model    Arch, Console or Hat; base at cframe

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)

local BullModels = {}

local rgb = Color3.fromRGB
local M = Enum.Material
local RED = rgb(255, 34, 24)

export type Look = { model: string, glow: Color3, spark: Color3, steam: Color3, stacks: boolean, body: Color3, trim: Color3, glow2: Color3?, stackAt: Vector3? }
-- One for each tier, plain ranch bulls first. model: W1_Bull_<model>; the numbered ones are
-- from when there were six looks (ORDER in bull.py).
-- glow: neon trim and eyelight. glow2: the parts named Glow2..., on World 2's bulls. stacks: it has chimneys.
-- stackAt: the top of the right one, if they aren't where the old bulls have them. body, trim: the stand-in shapes.
BullModels.LOOKS = {
	{ model = "Barrel", glow = RED, spark = rgb(255, 214, 140), steam = rgb(246, 244, 238), stacks = false, body = rgb(180, 128, 78), trim = rgb(160, 114, 74) },
	{ model = "Straw", glow = RED, spark = rgb(255, 226, 140), steam = rgb(250, 240, 206), stacks = false, body = rgb(222, 184, 96), trim = rgb(120, 156, 76) },
	{ model = "1", glow = RED, spark = rgb(255, 190, 110), steam = rgb(240, 240, 240), stacks = false, body = rgb(176, 104, 64), trim = rgb(160, 168, 172) },
	{ model = "Tractor", glow = rgb(255, 226, 130), spark = rgb(255, 210, 120), steam = rgb(200, 200, 204), stacks = true, body = rgb(74, 142, 72), trim = rgb(240, 196, 60) },
	{ model = "Ranch", glow = RED, spark = rgb(255, 214, 140), steam = rgb(246, 244, 238), stacks = false, body = rgb(156, 80, 50), trim = rgb(246, 240, 228) },
	{ model = "Bison", glow = RED, spark = rgb(255, 210, 130), steam = rgb(240, 236, 228), stacks = false, body = rgb(110, 76, 54), trim = rgb(196, 150, 96) },
	{ model = "2", glow = RED, spark = rgb(255, 214, 120), steam = rgb(246, 246, 246), stacks = false, body = rgb(148, 92, 56), trim = rgb(222, 168, 80) },
	{ model = "Carousel", glow = rgb(255, 216, 120), spark = rgb(255, 226, 150), steam = rgb(255, 240, 248), stacks = false, body = rgb(244, 238, 232), trim = rgb(206, 64, 80) },
	{ model = "Rodeo", glow = RED, spark = rgb(255, 220, 130), steam = rgb(246, 246, 246), stacks = false, body = rgb(54, 50, 52), trim = rgb(60, 94, 164) },
	{ model = "Cactus", glow = RED, spark = rgb(255, 214, 120), steam = rgb(238, 232, 214), stacks = false, body = rgb(92, 150, 84), trim = rgb(236, 120, 150) },
	{ model = "3", glow = RED, spark = rgb(255, 224, 130), steam = rgb(226, 230, 236), stacks = true, body = rgb(126, 134, 148), trim = rgb(210, 162, 80) },
	{ model = "Frost", glow = rgb(130, 224, 255), spark = rgb(190, 242, 255), steam = rgb(232, 248, 255), stacks = false, body = rgb(170, 216, 242), trim = rgb(90, 150, 214) },
	{ model = "4", glow = rgb(255, 60, 170), spark = rgb(255, 120, 210), steam = rgb(226, 214, 236), stacks = false, body = rgb(60, 54, 74), trim = rgb(196, 40, 52) },
	{ model = "Bones", glow = rgb(180, 90, 255), spark = rgb(204, 140, 255), steam = rgb(206, 190, 226), stacks = false, body = rgb(226, 218, 200), trim = rgb(84, 72, 100) },
	{ model = "5", glow = rgb(255, 128, 28), spark = rgb(255, 150, 50), steam = rgb(120, 104, 100), stacks = false, body = rgb(72, 52, 54), trim = rgb(236, 98, 40) },
	{ model = "Dragon", glow = rgb(150, 255, 90), spark = rgb(190, 255, 130), steam = rgb(196, 236, 180), stacks = false, body = rgb(52, 140, 92), trim = rgb(232, 184, 72) },
	{ model = "6", glow = rgb(120, 230, 255), spark = rgb(170, 240, 255), steam = rgb(236, 248, 255), stacks = false, body = rgb(240, 242, 252), trim = rgb(236, 184, 80) },
	{ model = "Cosmic", glow = rgb(255, 214, 110), spark = rgb(255, 232, 170), steam = rgb(190, 170, 240), stacks = false, body = rgb(58, 44, 116), trim = rgb(236, 186, 90) },
	-- World 2, two for each zone
	{ model = "Maverick", glow = rgb(255, 200, 84), glow2 = rgb(255, 150, 50), spark = rgb(255, 220, 140), steam = rgb(236, 230, 220), stacks = false, body = rgb(120, 78, 52), trim = rgb(96, 100, 110) },
	{ model = "Drill", glow = rgb(255, 176, 40), glow2 = rgb(255, 84, 24), spark = rgb(255, 206, 110), steam = rgb(170, 166, 164), stacks = true, stackAt = Vector3.new(1.25, 7.5, 2.55), body = rgb(232, 166, 40), trim = rgb(72, 78, 92) },
	{ model = "Geode", glow = rgb(136, 60, 255), glow2 = rgb(255, 190, 238), spark = rgb(206, 160, 255), steam = rgb(224, 212, 240), stacks = false, body = rgb(112, 118, 132), trim = rgb(120, 66, 210) },
	{ model = "Ruby", glow = rgb(255, 74, 132), glow2 = rgb(255, 196, 90), spark = rgb(255, 150, 180), steam = rgb(255, 226, 234), stacks = false, body = rgb(196, 30, 62), trim = rgb(230, 176, 70) },
	{ model = "Amber", glow = rgb(255, 190, 58), glow2 = rgb(255, 236, 150), spark = rgb(255, 220, 130), steam = rgb(255, 240, 206), stacks = false, body = rgb(232, 146, 34), trim = rgb(92, 68, 54) },
	{ model = "Tricera", glow = rgb(255, 138, 36), glow2 = rgb(255, 214, 96), spark = rgb(255, 190, 110), steam = rgb(236, 232, 216), stacks = false, body = rgb(62, 112, 72), trim = rgb(190, 90, 48) },
	{ model = "Glowcap", glow = rgb(70, 240, 235), glow2 = rgb(164, 92, 255), spark = rgb(150, 250, 250), steam = rgb(200, 240, 240), stacks = false, body = rgb(84, 76, 100), trim = rgb(58, 150, 170) },
	{ model = "Moonmoth", glow = rgb(120, 245, 165), glow2 = rgb(255, 214, 104), spark = rgb(200, 255, 220), steam = rgb(232, 250, 240), stacks = false, body = rgb(150, 214, 190), trim = rgb(104, 40, 92) },
	{ model = "Prism", glow = rgb(130, 240, 255), glow2 = rgb(255, 70, 205), spark = rgb(230, 250, 255), steam = rgb(244, 248, 255), stacks = false, body = rgb(226, 234, 252), trim = rgb(168, 70, 236) },
	{ model = "Scorpion", glow = rgb(255, 50, 190), glow2 = rgb(60, 225, 255), spark = rgb(255, 140, 225), steam = rgb(232, 206, 240), stacks = false, body = rgb(108, 60, 170), trim = rgb(60, 40, 104) },
	{ model = "Mammoth", glow = rgb(120, 225, 255), glow2 = rgb(120, 225, 255), spark = rgb(190, 242, 255), steam = rgb(236, 248, 255), stacks = false, body = rgb(112, 62, 42), trim = rgb(150, 204, 236) },
	{ model = "Aurora", glow = rgb(40, 255, 120), glow2 = rgb(175, 70, 255), spark = rgb(170, 255, 210), steam = rgb(226, 240, 255), stacks = false, body = rgb(34, 44, 116), trim = rgb(214, 224, 246) },
	{ model = "Colossus", glow = rgb(48, 232, 214), glow2 = rgb(255, 190, 64), spark = rgb(150, 245, 235), steam = rgb(226, 206, 186), stacks = false, body = rgb(150, 76, 66), trim = rgb(214, 176, 120) },
	{ model = "Rex", glow = rgb(255, 106, 24), glow2 = rgb(255, 170, 50), spark = rgb(255, 170, 90), steam = rgb(150, 132, 124), stacks = false, body = rgb(78, 58, 52), trim = rgb(176, 54, 38) },
	{ model = "Phoenix", glow = rgb(255, 104, 16), glow2 = rgb(255, 214, 48), spark = rgb(255, 206, 90), steam = rgb(255, 214, 170), stacks = false, body = rgb(204, 54, 34), trim = rgb(244, 150, 50) },
	{ model = "Core", glow = rgb(255, 214, 104), glow2 = rgb(255, 84, 22), spark = rgb(255, 226, 150), steam = rgb(150, 130, 126), stacks = false, body = rgb(52, 48, 58), trim = rgb(255, 120, 40) },
	{ model = "Griffin", glow = rgb(255, 200, 84), glow2 = rgb(56, 226, 216), spark = rgb(255, 228, 150), steam = rgb(255, 248, 230), stacks = false, body = rgb(236, 184, 80), trim = rgb(244, 236, 216) },
	{ model = "Sun", glow = rgb(255, 204, 82), glow2 = rgb(56, 226, 216), spark = rgb(255, 236, 170), steam = rgb(255, 246, 222), stacks = false, body = rgb(240, 190, 84), trim = rgb(48, 178, 176) },
} :: { Look }

-------------------------------------------------------------------------------
-- Stand-ins
-------------------------------------------------------------------------------
local function maker(name: string): (Model, (string, Vector3, Vector3, Color3, CFrame?) -> Part, (string, number, number, Vector3, Color3) -> Part)
	local model = Instance.new("Model")
	model.Name = "W1_Bull_" .. name
	return model, function(part, size, at, color, turn)
		return Build.part({ Name = part, Size = size, CFrame = CFrame.new(at) * (turn or CFrame.identity), Color = color, Material = M.SmoothPlastic, Parent = model })
	end, function(part, diameter, height, at, color)
		return Build.cylinder({ Name = part, Height = height, Diameter = diameter, CFrame = CFrame.new(at), Color = color, Parent = model })
	end
end

local function plainBull(tier: number): Model
	local look = BullModels.LOOKS[tier]
	local model, box, disc = maker(tostring(tier))
	disc("Pad", 13, 0.5, Vector3.new(0, 0.25, 0), look.trim)
	disc("Turn", 3.6, 0.5, Vector3.new(0, 0.75, 0), rgb(70, 72, 84))
	disc("Piston", 0.9, 1.8, Vector3.new(0, 1.6, 0), rgb(200, 206, 214))
	box("Body", Vector3.new(2.3, 2.1, 5.2), Vector3.new(0, 3.5, 0.2), look.body)
	box("Body", Vector3.new(2.5, 0.5, 1.7), Vector3.new(0, 4.4, 0.35), look.trim)
	box("Body", Vector3.new(0.9, 0.24, 0.24), Vector3.new(0, 5, -0.72), rgb(70, 72, 84))
	box("Head", Vector3.new(1.6, 1.5, 2), Vector3.new(0, 4.4, -3), look.body)
	box("Head", Vector3.new(1.15, 0.8, 1.1), Vector3.new(0, 4.05, -4.4), look.trim)
	for _, x in { -1, 1 } do
		box("Head", Vector3.new(0.35, 1.2, 0.35), Vector3.new(x * 1.2, 5.4, -3), rgb(244, 234, 210), CFrame.Angles(0, 0, -x * 0.5))
		box(if x < 0 then "EyeL" else "EyeR", Vector3.new(0.36, 0.36, 0.2), Vector3.new(x * 0.5, 4.62, -4.1), RED)
	end
	box("Jaw", Vector3.new(0.9, 0.3, 1.6), Vector3.new(0, 3.55, -4.1), look.body)
	box("Tail", Vector3.new(0.25, 1.8, 0.25), Vector3.new(0, 3.2, 3), look.body)
	for i = -3, 3 do
		local a = math.pi / 2 + i * 0.6
		disc("Ring", 0.5, 2.4, Vector3.new(math.cos(a) * 6.75, 1.2, math.sin(a) * 6.75), rgb(130, 96, 70))
	end
	return model
end

local PLAIN: { [string]: () -> Model } = {
	Arch = function()
		local model, box = maker("Arch")
		for _, x in { -7.5, 7.5 } do
			box("Body", Vector3.new(1.3, 12.8, 1.3), Vector3.new(x, 6.4, 0), rgb(130, 90, 62))
		end
		box("Body", Vector3.new(18, 1, 1), Vector3.new(0, 12, 0), rgb(130, 90, 62))
		box("Sign", Vector3.new(10.4, 2.4, 0.3), Vector3.new(0, 9.9, -0.55), rgb(190, 146, 98))
		return model
	end,
	Console = function()
		local model, box = maker("Console")
		box("Body", Vector3.new(2, 3, 1.3), Vector3.new(0, 1.5, 0), rgb(76, 146, 142))
		box("GlowLamp", Vector3.new(0.4, 0.4, 0.4), Vector3.new(0, 3.2, 0), RED)
		return model
	end,
	Hat = function()
		local model, _, disc = maker("Hat")
		disc("Body", 2.5, 0.16, Vector3.new(0, 0.2, 0), rgb(172, 120, 76))
		disc("Body", 1.35, 0.85, Vector3.new(0, 0.62, 0), rgb(172, 120, 76))
		return model
	end,
}

-------------------------------------------------------------------------------
-- Real ones
-------------------------------------------------------------------------------
-- Lamps, eyes and trim that shine: plain neon instead of the texture.
local function light(model: Model, color: Color3, second: Color3?)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			local eye = string.sub(d.Name, 1, 3) == "Eye" or d.Name == "GlowEyes" or d.Name == "GlowLamp"
			if eye or string.sub(d.Name, 1, 4) == "Glow" then
				local appearance = d:FindFirstChildOfClass("SurfaceAppearance")
				if appearance then
					appearance:Destroy()
				end
				if d:IsA("MeshPart") then
					d.TextureID = ""
				end
				d.Material = M.Neon
				d.Color = if eye then RED elseif second and string.sub(d.Name, 1, 5) == "Glow2" then second else color
				d.CastShadow = false
			end
		end
	end
end

function BullModels.spawn(name: string, cframe: CFrame, scale: number?, parent: Instance?): Model
	local template = Assets.get("World1", "W1_Bull_" .. name)
	local model: Model
	if template then
		-- Models from a pack have their front at +Z.
		model = Assets.spawn(template, cframe * CFrame.Angles(0, math.pi, 0), scale, nil)
	else
		model = PLAIN[name]()
		model.WorldPivot = CFrame.identity
		if scale and scale ~= 1 then
			model:ScaleTo(scale)
		end
		model:PivotTo(cframe)
	end
	light(model, RED)
	model.Parent = parent
	return model
end

function BullModels.bull(tier: number, cframe: CFrame): Model
	local template = Assets.get("World1", "W1_Bull_" .. BullModels.LOOKS[tier].model)
	local model: Model
	if template then
		local turned = cframe * CFrame.Angles(0, math.pi, 0)
		model = Assets.spawn(template, turned, nil, nil)
		-- That puts the middle of everything on the spot, fence and horns too. The mat
		-- is what is centred on the bull, so move that there instead.
		local pad = model:FindFirstChild("Pad", true)
		if pad and pad:IsA("BasePart") then
			local off = cframe:PointToObjectSpace(pad.Position)
			model:PivotTo(cframe * CFrame.new(-off.X, 0, -off.Z) * cframe:ToObjectSpace(model:GetPivot()))
		end
	else
		model = plainBull(tier)
		model.WorldPivot = CFrame.identity
		model:PivotTo(cframe)
	end
	light(model, BullModels.LOOKS[tier].glow, BullModels.LOOKS[tier].glow2)
	return model
end

local FACE = { Head = true, GlowHead = true, Glow2Head = true, Jaw = true, EyeL = true, EyeR = true }

function BullModels.face(tier: number): Model
	local bull = BullModels.bull(tier, CFrame.identity)
	local face = Instance.new("Model")
	face.Name = bull.Name
	for _, d in bull:GetDescendants() do
		if d:IsA("BasePart") and FACE[d.Name] then
			d.Parent = face
		end
	end
	bull:Destroy()
	face.WorldPivot = CFrame.identity
	return face
end

return BullModels
