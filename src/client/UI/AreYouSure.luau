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
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)

local AreYouSure = {}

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
			local function choice(name: string, text: string, style: string, side: number, onClick: (() -> ())?)
				C.button({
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
				})
			end
			choice("No", question.noText, if question.noIsGreen then "woodOn" else "wood", 0, question.no)
			choice("Yes", question.yesText, if question.yesIsRed then "woodOff" elseif question.noIsGreen then "wood" else "woodOn", 1, question.yes)
		end,
	})
end

return AreYouSure
