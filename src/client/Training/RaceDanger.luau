--!strict
-- The road signs that float over what is coming on the chicken run, in place of words.
--
--   local danger = RaceDanger.new("bull" | "tornado" | "hole", parent, small?)
--   danger.place(position)   every frame: where the danger is, or comes from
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
local SIZE, ON_PHONE = 84, 68 -- pixels
local ROOM = 1.2 -- round it, so that it can swell

export type Danger = { place: (position: Vector3) -> (), destroy: () -> () }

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
	local size = (if small then ON_PHONE else SIZE) * ROOM
	gui.Size = UDim2.fromOffset(size, size)
	gui.Parent = spot
	local middle = Vector2.new(0.5, 0.5)
	local pictures = UIArt.Danger :: any
	if not Art.icon(gui, pictures[PICTURE[kind]], { AnchorPoint = middle, Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1 / ROOM, 1 / ROOM) }) then
		local plain = Instance.new("TextLabel")
		plain.AnchorPoint, plain.Position, plain.Size = middle, UDim2.fromScale(0.5, 0.5), UDim2.fromScale(0.6, 0.6)
		plain.BackgroundColor3, plain.TextColor3 = Color3.fromRGB(255, 194, 31), Color3.fromRGB(43, 26, 18)
		plain.Text, plain.TextScaled, plain.Font = "!", true, Enum.Font.GothamBlack
		plain.Parent = gui
	end
	-- It pops up, and then swells a little now and then.
	local scale = Instance.new("UIScale")
	scale.Scale = 0.5
	scale.Parent = gui
	local beat = TweenService:Create(scale, TweenInfo.new(0.3, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Scale = 1.12 })
	beat:Play()
	return {
		place = function(position)
			spot.CFrame = CFrame.new(position)
			if not spot.Parent then
				spot.Parent = parent
			end
		end,
		destroy = function()
			beat:Cancel()
			spot:Destroy()
		end,
	}
end

return RaceDanger
