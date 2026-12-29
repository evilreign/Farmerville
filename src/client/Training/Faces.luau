--!strict
-- The face of each bull and rooster in a small frame, for the card before a round. It is the
-- model itself, seen close up, so a new look needs no picture: only a line in FRAMES if its
-- horns or its hat don't fit.
--   Faces.portrait(parent, kind, tier, props) -> Frame   props: of the frame
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)
local Viewport = require(script.Parent.Parent.UI.Viewport)
local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local BullModels = require(Shared:WaitForChild("Training"):WaitForChild("BullModels"))
local Config = require(Shared:WaitForChild("Training"):WaitForChild("Config"))
local Themes = require(Shared:WaitForChild("Training"):WaitForChild("RaceThemes"))

local Faces = {}

-- What the frame shows, in studs of the model at size 1: how high it is, and how far its middle
-- is above the eyes and to the animal's right.
type Shot = { height: number, up: number, side: number }
local function shot(height: number, up: number, side: number): Shot
	return { height = height, up = up, side = side }
end

local BULL = { yaw = 24, pitch = 8, usual = shot(3.3, 0.1, 0.3) }
local ROOSTER = { yaw = 35, pitch = 6, usual = shot(0.72, 0.04, -0.03) }
local FRAMES: { [string]: Shot } = { -- by BullModels.LOOKS' model and RaceThemes' chicken
	["1"] = shot(3.7, 0.45, 0.3),
	Carousel = shot(4.2, 0.8, 0.3),
	Cactus = shot(3.9, 0.5, 0.3),
	["4"] = shot(3.6, -0.05, 0.3),
	["5"] = shot(4, 0.6, 0.3),
	Dragon = shot(3.6, 0.35, 0.3),
	["6"] = shot(4, 0.65, 0.3),
	Cosmic = shot(3.9, 0.5, 0.3),
	Maverick = shot(4.3, 0.45, 0.3),
	Drill = shot(4.3, 0.3, 0.3),
	Geode = shot(4.2, 0.45, 0.3),
	Ruby = shot(4.3, 0.5, 0.3),
	Amber = shot(4.4, 0.65, 0.3),
	Tricera = shot(4.4, 0.4, 0.3),
	Glowcap = shot(4.4, 0.3, 0.3),
	Moonmoth = shot(4.3, 0.6, 0.3),
	Prism = shot(4.4, 0.5, 0.3),
	Scorpion = shot(3.9, 0.2, 0.3),
	Mammoth = shot(4.4, 0, 0.3),
	Aurora = shot(4.4, 0.5, 0.3),
	Colossus = shot(4.4, 0.3, 0.3),
	Rex = shot(4.2, -0.2, 0.3),
	Phoenix = shot(4.4, 0.5, 0.3),
	Core = shot(4.4, 0.55, 0.3),
	Griffin = shot(4.3, 0.45, 0.3),
	Sun = shot(4.4, 0.6, 0.3),
	Chicken_White = shot(0.56, 0.01, -0.03),
	RaceChicken_Pippin = shot(0.86, 0.12, -0.02),
	RaceChicken_Idol = shot(0.92, 0.15, -0.02),
	RaceChicken_Moss = shot(0.9, 0.14, 0),
	RaceChicken_Boo = shot(0.96, 0.2, -0.02),
	RaceChicken_Frost = shot(0.86, 0.14, -0.02),
	RaceChicken_Captain = shot(0.84, 0.07, -0.04),
	RaceChicken_Magma = shot(0.88, 0.12, -0.03),
	RaceChicken_Cog = shot(0.84, 0.12, -0.02),
	RaceChicken_Hydra = shot(0.8, 0.05, -0.1),
	RaceChicken_Zephyr = shot(0.84, 0.12, -0.02),
	RaceChicken_Cosmos = shot(0.94, 0.17, -0.02),
	RaceChicken_Prism = shot(0.76, 0.08, -0.03),
	RaceChicken_Drillbeak = shot(1.16, 0.31, 0.04),
	RaceChicken_Batwick = shot(1.1, 0.19, -0.02),
	RaceChicken_Geodine = shot(0.98, 0.16, -0.02),
	RaceChicken_Magnus = shot(0.98, 0.17, -0.02),
	RaceChicken_Triceracluck = shot(1.12, 0.12, -0.02),
	RaceChicken_Ugg = shot(1.04, 0.13, -0.02),
	RaceChicken_Luna = shot(1, 0.16, -0.02),
	RaceChicken_Snapcluck = shot(1.12, 0.14, -0.02),
	RaceChicken_Chime = shot(1.02, 0.17, -0.02),
	RaceChicken_Krakenpeck = shot(0.98, 0.14, -0.02),
	RaceChicken_Ragnar = shot(0.98, 0.12, -0.02),
	RaceChicken_Aurora = shot(1.04, 0.2, -0.02),
	RaceChicken_Tyrannocluck = shot(1.02, 0.12, 0),
	RaceChicken_Pharaoh = shot(1, 0.06, -0.02),
	RaceChicken_Forgewing = shot(1.12, 0.22, -0.06),
	RaceChicken_Ember = shot(1.08, 0.24, -0.04),
	RaceChicken_Vimana = shot(1.04, 0.235, -0.03),
	RaceChicken_Solarius = shot(1.3, 0.2, -0.02),
}

-- Between the eyes of a model that stands at the origin, facing -Z. nil: it has none.
local function bullEyes(model: Model): Vector3?
	local left, right = model:FindFirstChild("EyeL", true), model:FindFirstChild("EyeR", true)
	if left and right and left:IsA("BasePart") and right:IsA("BasePart") then
		return (left.CFrame.Position + right.CFrame.Position) / 2
	end
	return nil
end

local function roosterEyes(model: Model): Vector3?
	local head = model:FindFirstChild("Head", true)
	local eyes = Animals.SPECIES.Chicken.eyes
	if head and head:IsA("Bone") and eyes then
		return head.WorldPosition + (eyes.restLeft + eyes.restRight) / 2 * Animals.modelScale(model)
	end
	return nil
end

local function rooster(tier: number): (Model?, string)
	local name = Themes[tier].chicken
	local folder = Animals.folder()
	if not (folder and folder:FindFirstChild(name)) then
		name = Themes[1].chicken -- not imported yet
	end
	return Animals.build(name), name
end

function Faces.portrait(parent: Instance, kind: Config.Kind, tier: number, props: { [string]: any }): Frame
	props.Name = "Face"
	props.BackgroundTransparency = 0
	props.BackgroundColor3 = Theme.Colors.paperInset
	props.Parent = parent
	local frame = C.frame(props)
	Theme.corner(frame, 6)
	Theme.stroke(frame, Theme.Colors.woodEdge, 2.5)

	local bull = kind == "strength"
	local look = if bull then BULL else ROOSTER
	local name = ""
	Viewport.create(frame, function()
		local model: Model?
		if bull then
			model, name = BullModels.face(tier), BullModels.LOOKS[tier].model
		else
			model, name = rooster(tier)
		end
		return model
	end, {
		spin = false,
		yaw = look.yaw,
		pitch = look.pitch,
		-- Its corners stay inside the round ones of the frame.
		Position = UDim2.fromOffset(2, 2),
		Size = UDim2.new(1, -4, 1, -4),
		aim = function(model: Model): (Vector3?, number)
			local at = FRAMES[name] or look.usual
			local scale = if bull then 1 else Animals.modelScale(model)
			local eyes = if bull then bullEyes(model) else roosterEyes(model)
			return if eyes then eyes + Vector3.new(at.side, at.up, 0) * scale else nil, at.height * scale
		end,
	})
	return frame
end

return Faces
