--!strict
-- A hot streak on screen, the same for the bull ride and the rooster race: how many in a row with a
-- flame beside it, the extra XP that pays, and the flames themselves.
--
--   Streak.new(parent, countAt, extraAt, size) -> show(count, hotFrom, bonus, most) -> color when it is hot
--       countAt: the middle of the top of the count, extraAt: the middle of the extra XP. size: of the count, 1 is as on the bull
--   Streak.flames(parent, places) -> { ParticleEmitter }     they are off until heat() turns them on
--   Streak.heels(feet) -> places             at the heels of someone who runs
--   Streak.heat(flames, bonus, hot)                          bonus: 0.25 is 25% more XP

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UIArt = require(ReplicatedStorage:WaitForChild("Shared").Config.UIArt)

local Art = require(script.Parent.Parent.UI.Art)
local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)

local Streak = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local HOT, HOTTEST = Color3.fromRGB(255, 160, 50), Color3.fromRGB(255, 98, 48) -- a hot streak, and one that pays the most

local function shout(props: { [string]: any }): (TextLabel, UIScale)
	props.FontFace = Fonts.headingHeavy
	props.TextXAlignment = Enum.TextXAlignment.Center
	props.TextColor3 = Colors.white
	props.TextWrapped = false
	props.AnchorPoint = Vector2.new(0.5, 0.5)
	local label = C.label(props)
	Theme.textStroke(label, Colors.ink, 3, 0)
	local scale = Instance.new("UIScale")
	scale.Parent = label
	return label, scale
end

export type Show = (count: number, hotFrom: number, bonus: number, most: number) -> Color3?

function Streak.new(parent: Frame, countAt: UDim2, extraAt: UDim2, size: number?): Show
	local row = C.frame({ Name = "Streak", AnchorPoint = Vector2.new(0.5, 0), Position = countAt, Size = UDim2.fromOffset(178, 62), Parent = parent })
	local rowScale = Instance.new("UIScale")
	rowScale.Scale = size or 1
	rowScale.Parent = row
	local flame = Art.icon(row, UIArt.Ride.Flame, { Name = "Flame", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(23, 30), Size = UDim2.fromOffset(56, 56), Visible = false })
	local number, numberScale = shout({ Name = "Count", Text = "0", TextSize = 42, Position = UDim2.fromOffset(112, 21), Size = UDim2.fromOffset(132, 40), ZIndex = 2, Parent = row })
	local caption = shout({ Name = "Caption", Text = "IN A ROW", TextSize = 17, Position = UDim2.fromOffset(112, 51), Size = UDim2.fromOffset(132, 18), Parent = row })
	local extra, extraScale = shout({ Name = "ExtraXp", Text = "", TextSize = 22, Position = extraAt, Size = UDim2.fromOffset(150, 44), Visible = false, Parent = parent })
	local shown = 0
	local color: Color3? = nil
	return function(count, hotFrom, bonus, most)
		if count == shown then
			return color
		end
		-- Two at once can step over the first hot one.
		local turnedHot = count >= hotFrom and shown < hotFrom
		shown = count
		color = if count < hotFrom then nil elseif bonus >= most then HOTTEST else HOT
		number.Text = tostring(count)
		caption.Text = if color then "HOT STREAK" else "IN A ROW"
		caption.TextColor3 = color or Colors.white
		if flame then
			flame.Visible = color ~= nil
		end
		extra.Visible = bonus > 0
		extra.Text = string.format("+%d%% XP", math.round(bonus * 100))
		extra.TextColor3 = color or Colors.white
		-- Both jump with every one.
		if count > 0 then
			for _, scale in { numberScale, extraScale } do
				scale.Scale = if turnedHot then 1.5 else 1.25
				Theme.tween(scale, 0.2, { Scale = 1 })
			end
		end
		return color
	end
end

-- Where a runner's flames are, from the middle of their root part. feet: how high that is over the ground.
function Streak.heels(feet: number): { Vector3 }
	return { Vector3.new(-0.55, 0.6 - feet, 0.5), Vector3.new(0.55, 0.6 - feet, 0.5) }
end

function Streak.flames(parent: Instance, places: { Vector3 }): { ParticleEmitter }
	local out: { ParticleEmitter } = {}
	for _, at in places do
		local a = Instance.new("Attachment")
		a.Name = "StreakFlame"
		a.Position = at
		a.Parent = parent
		local e = Instance.new("ParticleEmitter")
		e.Texture = "rbxasset://textures/particles/fire_main.dds"
		e.Enabled = false
		e.Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, Color3.fromRGB(255, 214, 110)), ColorSequenceKeypoint.new(0.5, Color3.fromRGB(255, 128, 32)), ColorSequenceKeypoint.new(1, Color3.fromRGB(200, 40, 20)) })
		e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.9), NumberSequenceKeypoint.new(1, 0.2) })
		e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(1, 1) })
		e.Lifetime = NumberRange.new(0.35, 0.6)
		e.Speed = NumberRange.new(2, 4)
		e.SpreadAngle = Vector2.new(25, 25)
		e.Rotation = NumberRange.new(0, 360)
		e.LightEmission = 0.8
		e.Parent = a
		table.insert(out, e)
	end
	return out
end

function Streak.heat(flames: { ParticleEmitter }, bonus: number, hot: boolean)
	for _, e in flames do
		e.Enabled = hot
		e.Rate = 10 + 50 * bonus
	end
end

return Streak
