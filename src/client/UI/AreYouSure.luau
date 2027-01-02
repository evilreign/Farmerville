-- The "Are you sure?" window: a paper note and two buttons.
--   AreYouSure.ask({
--     name, subtitle,          the window's name, and the line under its title
--     warning, detail, last,   the note: a bold line, a plain one and a red one
--     noText, yesText,         the buttons, left and right
--     noIsGreen = true?,       paints the left button green in place of the right one, for a
--                              question where yes loses something
--     yesIsRed = true?,        paints the right button red, to warn before it is pressed
--     yes = fn, no = fn?,      called after the window has closed; the X calls neither
--   }) -> win
-- Opened with a gamepad from a button, it starts on the left button, B closes it, and after that
-- the gamepad is back on the button it came from.
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local PadAim = require(script.Parent.Parent.Build.PadAim)

local AreYouSure = {}

local PAD_ACTION = "FV_AreYouSure"

local Colors = Theme.Colors
local Fonts = Theme.Fonts

export type Question = {
	name: string,
	subtitle: string,
	warning: string,
	detail: string,
	last: string,
	noText: string,
	yesText: string,
	noIsGreen: boolean?,
	yesIsRed: boolean?,
	yes: () -> (),
	no: (() -> ())?,
}

function AreYouSure.ask(question: Question): any
	local from = if PadAim.isOn() then GuiService.SelectedObject else nil
	return Window.open({
		name = question.name,
		title = "Are you sure?",
		subtitle = question.subtitle,
		accent = Colors.coral,
		stall = {},
		width = 560,
		height = 390,
		build = function(win)
			local note = C.frame({ Name = "Note", Size = UDim2.new(1, 0, 1, -64), Parent = win.content })
			Theme.paper(note, 10)
			local function line(name: string, text: string, y: number, height: number, props: { [string]: any })
				props.Name = name
				props.Text = text
				props.TextXAlignment = Enum.TextXAlignment.Center
				props.Position = UDim2.fromOffset(14, y)
				props.Size = UDim2.new(1, -28, 0, height)
				props.Parent = note
				C.label(props)
			end
			line("Warning", question.warning, 8, 50, { FontFace = Fonts.bodyBold, TextSize = 20, TextColor3 = Colors.woodText })
			line("Detail", question.detail, 58, 44, { TextSize = 18, TextColor3 = Colors.woodText })
			line("Last", question.last, 106, 26, { FontFace = Fonts.bodyBold, TextSize = 18, TextColor3 = Colors.woodBad })
			local function choice(name: string, text: string, style: string, side: number, onClick: (() -> ())?): GuiObject
				return (C.button({
					Name = name,
					text = text,
					style = style,
					textSize = 20,
					AnchorPoint = Vector2.new(side, 1),
					Position = UDim2.fromScale(side, 1),
					Size = UDim2.new(0.5, -7, 0, 50),
					Parent = win.content,
					onClick = function()
						win.close()
						if onClick then
							onClick()
						end
					end,
				}))
			end
			local no = choice("No", question.noText, if question.noIsGreen then "woodOn" else "wood", 0, question.no)
			choice("Yes", question.yesText, if question.yesIsRed then "woodOff" elseif question.noIsGreen then "wood" else "woodOn", 1, question.yes)
			if from then
				GuiService.SelectedObject = no
				ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState)
					if state == Enum.UserInputState.Begin then
						win.close()
					end
					return Enum.ContextActionResult.Sink
				end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonB)
				win.maid:give(function()
					ContextActionService:UnbindAction(PAD_ACTION)
					if from.Parent then
						GuiService.SelectedObject = from
					else
						PadAim.letGo() -- so the stick walks again
					end
				end)
			end
		end,
	})
end

return AreYouSure
