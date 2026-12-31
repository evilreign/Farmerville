--!strict
-- The sign that pops up while you train and no XP counts any more (RebirthGuide.luau). It says
-- "Time to rebirth!", or with `other` that this stat is maxed out and to train that one. It
-- gives a hop every few seconds.
--   local sign = RebirthSign.show(onGo, other?)
--   sign.hide()
--
-- It stands to the left of the Rebirth button: clear of the race's and the bull's buttons
-- and of what each game shows in the middle.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Levels = require(Shared.Config.Levels)
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Art)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local Theme = require(script.Parent.Theme)

local RebirthSign = {}

local CENTER = Enum.TextXAlignment.Center
local HOP_EVERY = 2.5 -- seconds

export type Sign = { hide: () -> () }

function RebirthSign.show(onGo: () -> (), other: Levels.Stat?): Sign
	local gui, root = C.screen("FV_RebirthSign", 47) -- over the training screens, under their result card
	-- All of it takes the tap: on a phone the gold button alone is too small for a thumb.
	local sign = C.make("TextButton", {
		Name = "Sign",
		Text = "",
		AutoButtonColor = false,
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -DockLayout.RIGHT_CLEAR, DockLayout.REBIRTH_AT, 0), -- fit() puts it beside the button
		Size = UDim2.fromOffset(DockLayout.SIGN_WIDTH, DockLayout.SIGN_HEIGHT),
		Parent = root,
	})
	sign.Activated:Connect(onGo)
	local scale = Instance.new("UIScale")
	scale.Scale = 0.3
	scale.Parent = sign
	local wood = C.frame({ Name = "Wood", Size = UDim2.fromScale(1, 1), Parent = sign })
	if not Art.back(wood, UIArt.Kit.Sign, 0.3) then
		Theme.woodSign(wood, 14)
	end
	C.icon(C.frame({ Name = "Picture", Size = UDim2.new(0, 90, 1, 0), ZIndex = 2, Parent = sign }), if other == "speed" then UIArt.Icons.Boot elseif other then UIArt.Icons.Dumbbell else UIArt.Icons.Rebirth, if other then "⚡" else "🔄", 64, 60)
	C.label({ Name = "Title", Text = if other then Levels.NAMES[Levels.OTHER[other]] .. " is maxed!" else "Time to rebirth!", FontFace = Theme.Fonts.western, TextSize = 19, TextColor3 = Theme.Colors.woodText, TextXAlignment = CENTER, TextWrapped = false, Position = UDim2.fromOffset(92, 13), Size = UDim2.new(1, -122, 0, 28), ZIndex = 2, Parent = sign })
	C.button({
		Name = "Go",
		text = if other then "Train " .. Levels.NAMES[other] else "Let's go",
		style = "gold",
		art = true,
		font = Theme.Fonts.western,
		textSize = if other then 17 else 19,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 31, 0, 45),
		Size = UDim2.fromOffset(if other then 158 else 150, 42),
		ZIndex = 3,
		Parent = sign,
		onClick = onGo,
	})

	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled -- as the HUD does
	local function fit(): number
		local screen = root.AbsoluteSize / C.currentScale
		if screen.X < 1 then
			screen = workspace.CurrentCamera.ViewportSize / C.currentScale -- not laid out yet
		end
		sign.Position = UDim2.new(1, -DockLayout.RIGHT_CLEAR, 0, DockLayout.rebirthSignAt(touch, screen.X, screen.Y, C.currentScale))
		return DockLayout.rebirthSignScale(screen.X, screen.Y)
	end
	Theme.tween(scale, 0.4, { Scale = fit() }, Enum.EasingStyle.Back)
	root:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		Theme.tween(scale, 0.1, { Scale = fit() })
	end)

	local shown = true
	task.spawn(function()
		while shown do
			task.wait(HOP_EVERY)
			if shown then
				Theme.tween(scale, 0.16, { Scale = fit() * 1.1 })
				task.wait(0.16)
			end
			if shown then
				Theme.tween(scale, 0.4, { Scale = fit() }, Enum.EasingStyle.Bounce)
			end
		end
	end)
	return {
		hide = function()
			if not shown then
				return
			end
			shown = false
			gui:Destroy()
		end,
	}
end

return RebirthSign
