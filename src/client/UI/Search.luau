-- The search bar of the inventory and of build mode.
--   Search.matcher(query) -> found(...)   does everything typed stand somewhere in these words?
--   Search.bar(props, onChange) -> bar, box   a strip of paper to type on. onChange(query) hears
--                                             every change, without the spaces around it
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)

local Search = {}
local MAX = 40 -- letters

export type Found = (...any) -> boolean

-- Every word typed has to be somewhere in what a card says, in any order.
function Search.matcher(query: string): Found
	local words = string.split(string.lower(query), " ")
	return function(...: any)
		local text = ""
		for i = 1, select("#", ...) do
			text ..= " " .. string.lower((select(i, ...)) or "")
		end
		if string.find(text, "gold", 1, true) then
			text ..= " golden" -- cards say "Gold", players also type "golden"
		end
		for _, word in words do
			if not string.find(text, word, 1, true) then
				return false
			end
		end
		return true
	end
end

-- While it has the focus, letters only go into it: the game's keys all leave keys alone
-- that a text box takes.
function Search.bar(props: { [string]: any }, onChange: (string) -> ()): (Frame, TextBox)
	props.Name = props.Name or "Search"
	local bar = C.frame(props)
	Theme.paper(bar, Theme.Radius.medium)
	local box: TextBox = C.make("TextBox", {
		Name = "Box",
		Text = "",
		PlaceholderText = "Search...",
		PlaceholderColor3 = Theme.Colors.woodTextDim,
		ClearTextOnFocus = false,
		MultiLine = false,
		ClipsDescendants = true,
		FontFace = Theme.Fonts.bodyBold,
		TextSize = 20,
		TextColor3 = Theme.Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Left,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Position = UDim2.fromOffset(14, 0),
		Size = UDim2.new(1, -58, 1, 0),
		Parent = bar,
	})
	local clear = C.closeButton(bar, function()
		box.Text = ""
	end, true)
	clear.Name = "Clear"
	clear.Size = UDim2.fromOffset(30, 30)
	clear.AnchorPoint = Vector2.new(1, 0.5)
	clear.Position = UDim2.new(1, -7, 0.5, 0)
	clear.Visible = false
	box:GetPropertyChangedSignal("Text"):Connect(function()
		local text = box.Text
		local cut = utf8.offset(text, MAX + 1)
		if cut and cut <= #text then
			box.Text = string.sub(text, 1, cut - 1) -- comes back here
			return
		end
		clear.Visible = text ~= ""
		onChange(string.match(text, "^%s*(.-)%s*$") or "")
	end)
	return bar, box
end

return Search
