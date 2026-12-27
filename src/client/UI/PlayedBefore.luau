--!strict
-- The one question for a new player, before the tutorial: have they played Roblox before?
--   PlayedBefore.ask(answered)   answered(yes: boolean), once
--   PlayedBefore.close()
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)

local PlayedBefore = {}

local open: ScreenGui? = nil

function PlayedBefore.close()
	if open then
		open:Destroy()
		open = nil
	end
end

function PlayedBefore.ask(answered: (yes: boolean) -> ())
	if open then
		return
	end
	-- Over every window and message.
	local gui, root = C.screen("FV_PlayedBefore", 60)
	open = gui
	C.freeMouse(root)
	local note = C.frame({ Name = "Note", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(620, 330), Active = true, Parent = root })
	Theme.paper(note, 22)
	Theme.padding(note, 24, 24, 24, 24)
	local rim = note:FindFirstChildOfClass("UIStroke") :: UIStroke
	rim.Color = Theme.Colors.gold
	rim.Thickness = 7
	C.label({
		Name = "Question",
		Text = "Have you played Roblox before?",
		FontFace = Theme.Fonts.western,
		TextSize = 44,
		TextColor3 = Theme.Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 1, -130),
		Parent = note,
	})
	local function choice(name: string, text: string, style: string, side: number, yes: boolean): TextButton
		local button = C.button({
			Name = name,
			text = text,
			style = style,
			textSize = 34,
			radius = 18,
			AnchorPoint = Vector2.new(side, 1),
			Position = UDim2.fromScale(side, 1),
			Size = UDim2.new(0.5, -10, 0, 110),
			Parent = note,
			onClick = function()
				if open == gui then
					PlayedBefore.close()
					answered(yes)
				end
			end,
		})
		return button
	end
	local yes = choice("Yes", "Yes", "woodOn", 0, true)
	choice("No", "No, teach me", "wood", 1, false)
	if string.find(UserInputService:GetLastInputType().Name, "^Gamepad") then
		GuiService.SelectedObject = yes
	end
end

return PlayedBefore
