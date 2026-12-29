-- What the Admin menu's Spawn and Items pages are built from. A page is a frame with a vertical
-- list in it. Only for AdminSpawn and AdminItems.
--   AdminParts.line(page, order, name, height) -> Frame      an empty row
--   AdminParts.textBox(parent, props) -> TextBox
--   AdminParts.choices(page, order, name, texts, onClick(i), textSize?) -> (row, apis)   buttons side by side
--   AdminParts.between(page, order, name, left, right, onStep(-1 or 1)) -> (row, apis)
--       two small buttons with room for something in the middle
--   AdminParts.picker(list, sections, none, onPick(id), turnTo)   fills `list` with a button for
--       each row, under the titles, and a search over them. `none`: what it says when nothing fits
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)

local AdminParts = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local ROW, GAP = 32, 8
AdminParts.ROW = ROW

function AdminParts.textBox(parent: Instance, props: { [string]: any }): TextBox
	props.ClearTextOnFocus = false
	props.MultiLine = false
	props.ClipsDescendants = true
	props.FontFace = Fonts.bodyBold
	props.TextSize = 18
	props.TextColor3 = Colors.woodText
	props.PlaceholderColor3 = Colors.woodTextDim
	props.BackgroundColor3 = Colors.paperInset
	props.BackgroundTransparency = 0
	props.BorderSizePixel = 0
	props.Parent = parent
	local box = C.make("TextBox", props)
	Theme.corner(box, 8)
	Theme.stroke(box, Colors.woodEdge, 2, 0)
	return box
end

function AdminParts.line(page: Frame, order: number, name: string, height: number): Frame
	return C.frame({ Name = name, Size = UDim2.new(1, 0, 0, height), LayoutOrder = order, Parent = page })
end

function AdminParts.choices(page: Frame, order: number, name: string, texts: { string }, onClick: (number) -> (), textSize: number?): (Frame, { any })
	local row = AdminParts.line(page, order, name, ROW)
	Theme.list(row, Enum.FillDirection.Horizontal, GAP)
	local apis = {}
	for i, text in texts do
		local _, api = C.button({
			Name = text,
			text = text,
			style = "wood",
			art = true,
			textSize = textSize or 15,
			Size = UDim2.new(1 / #texts, -GAP * (#texts - 1) / #texts, 0, ROW),
			LayoutOrder = i,
			Parent = row,
			onClick = function()
				onClick(i)
			end,
		})
		apis[i] = api
	end
	return row, apis
end

function AdminParts.between(page: Frame, order: number, name: string, left: string, right: string, onStep: (number) -> ()): (Frame, { any })
	local row = AdminParts.line(page, order, name, ROW)
	local apis = {}
	for i, text in { left, right } do
		local _, api = C.button({
			Name = if i == 1 then "Less" else "More",
			text = text,
			style = "wood",
			art = true,
			textSize = 20,
			AnchorPoint = Vector2.new(i - 1, 0),
			Position = UDim2.fromScale(i - 1, 0),
			Size = UDim2.fromOffset(38, ROW),
			Parent = row,
			onClick = function()
				onStep(i * 2 - 3)
			end,
		})
		apis[i] = api
	end
	return row, apis
end

-- words: what the search looks through, when that is more than the name
export type Section = { title: string, rows: { { id: string, name: string, words: string? } } }

function AdminParts.picker(list: Frame, sections: { Section }, none: string, onPick: (string) -> (), turnTo: (boolean) -> ())
	local top = C.frame({ Name = "Top", Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 1, Parent = list })
	C.button({
		Name = "Back",
		text = "<",
		style = "wood",
		art = true,
		textSize = 20,
		Size = UDim2.fromOffset(38, ROW),
		Parent = top,
		onClick = function()
			turnTo(false)
		end,
	})
	local search = AdminParts.textBox(top, { Name = "Search", Text = "", PlaceholderText = "Search...", TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(46, 2), Size = UDim2.new(1, -48, 1, -4) })
	Theme.padding(search, 0, 10, 0, 10)
	local nothing = C.label({ Name = "None", Text = none, FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodText, TextXAlignment = Enum.TextXAlignment.Center, Visible = false, Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 2, Parent = list })
	local groups: { { title: GuiObject, rows: { { button: GuiObject, words: string } } } } = {}
	local place = 2
	for _, section in sections do
		place += 1
		local group = {
			title = C.label({ Name = "Zone", Text = section.title, FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodText, Size = UDim2.new(1, 0, 0, 24), LayoutOrder = place, Parent = list }),
			rows = {},
		}
		for _, row in section.rows do
			place += 1
			local button = C.button({
				Name = "Pick_" .. row.id,
				text = row.name,
				style = "wood",
				art = true,
				textSize = 16,
				Size = UDim2.new(1, 0, 0, ROW),
				LayoutOrder = place,
				Parent = list,
				onClick = function()
					onPick(row.id)
					turnTo(false)
				end,
			})
			table.insert(group.rows, { button = button, words = string.lower(row.words or row.name) })
		end
		table.insert(groups, group)
	end
	search:GetPropertyChangedSignal("Text"):Connect(function()
		local wanted = string.lower(string.match(search.Text, "^%s*(.-)%s*$") or "")
		local any = false
		for _, group in groups do
			local some = false
			for _, row in group.rows do
				row.button.Visible = string.find(row.words, wanted, 1, true) ~= nil
				some = some or row.button.Visible
			end
			group.title.Visible = some
			any = any or some
		end
		nothing.Visible = not any
		if list.Visible then
			turnTo(true)
		end
	end)
end

return AdminParts
