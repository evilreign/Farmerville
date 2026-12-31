--!strict
-- The road signs that float over what is coming on the chicken run, in place of words.
--
--   local danger = RaceDanger.new("bull" | "tornado" | "hole", parent, small?)
--   danger.place(position, turn?)   every frame. turn: where its arrow points, in degrees clockwise
--                                   from straight down (90 is left, -90 is right); without it, no arrow
--   danger.destroy()
--
-- They keep their size on the screen however far off the danger is, and show through everything.
-- The pictures are Danger in Shared/Config/UIArt.luau (assets/blender/ui_kit.py). Until they
-- are uploaded there is a plain "!" instead.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Parent.UI.Art)

local RaceDanger = {}

local PICTURE = { bull = "Bull", tornado = "Tornado", hole = "Boards" } :: { [string]: string }
local BOARD = 150 -- pixels, with room for the arrow on every side
local SIGN, ARROW = 0.48, 0.24 -- of that
local AWAY = 0.36 -- from the middle of the sign to the middle of the arrow, of that
local ON_PHONE = 0.8

export type Danger = { place: (position: Vector3, turn: number?) -> (), destroy: () -> () }

function RaceDanger.new(kind: string, parent: Instance, small: boolean?): Danger
	local spot = Instance.new("Part")
	spot.Name = "Danger"
	spot.Anchored = true
	spot.CanCollide, spot.CanTouch, spot.CanQuery, spot.CastShadow = false, false, false, false
	spot.Transparency = 1
	spot.Size = Vector3.one * 0.2
	local gui = Instance.new("BillboardGui")
	gui.Adornee = spot
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.Size = UDim2.fromOffset(BOARD * (if small then ON_PHONE else 1), BOARD * (if small then ON_PHONE else 1))
	gui.Parent = spot
	local middle = Vector2.new(0.5, 0.5)
	local pictures = UIArt.Danger :: any
	if not Art.icon(gui, pictures[PICTURE[kind]], { AnchorPoint = middle, Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(SIGN, SIGN) }) then
		local plain = Instance.new("TextLabel")
		plain.AnchorPoint, plain.Position, plain.Size = middle, UDim2.fromScale(0.5, 0.5), UDim2.fromScale(SIGN * 0.7, SIGN * 0.7)
		plain.BackgroundColor3, plain.TextColor3 = Color3.fromRGB(255, 194, 31), Color3.fromRGB(43, 26, 18)
		plain.Text, plain.TextScaled, plain.Font = "!", true, Enum.Font.GothamBlack
		plain.Parent = gui
	end
	local arrow = Art.icon(gui, pictures.Arrow, { AnchorPoint = middle, Size = UDim2.fromScale(ARROW, ARROW), Visible = false })
	-- It pops up, and then swells a little now and then.
	local scale = Instance.new("UIScale")
	scale.Scale = 0.5
	scale.Parent = gui
	local beat = TweenService:Create(scale, TweenInfo.new(0.3, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Scale = 1.12 })
	beat:Play()
	return {
		place = function(position, turn)
			spot.CFrame = CFrame.new(position)
			if not spot.Parent then
				spot.Parent = parent
			end
			if arrow then
				arrow.Visible = turn ~= nil
				if turn then
					local a = math.rad(turn)
					arrow.Rotation = turn
					arrow.Position = UDim2.fromScale(0.5 - math.sin(a) * AWAY, 0.5 + math.cos(a) * AWAY)
				end
			end
		end,
		destroy = function()
			beat:Cancel()
			spot:Destroy()
		end,
	}
end

return RaceDanger
