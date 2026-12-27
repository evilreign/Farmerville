-- The suggestion board in the market: everyone can write a note, admins can also
-- read them and take them down (server/Services/SuggestionService.luau).
--   SuggestionUI.start(player)   hooks the board's prompt
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Suggestions = require(Shared.Config.Suggestions)

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Notifications = require(script.Parent.Notifications)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)

local SuggestionUI = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local WINDOW_NAME = "Suggestions"
local WRITE, READ = "Write A Note", "Read Notes"
local BUTTON_ROW = 56

-- What is being written, kept when the window closes: on a phone a tap beside the
-- keyboard easily closes it.
local draft = ""

local function writePage(parent: Frame)
	-- On a touch screen the keyboard covers the lower half, so the box stays short there.
	local boxHeight = if UserInputService.TouchEnabled then UDim.new(0, 130) else UDim.new(1, -BUTTON_ROW)
	local box: TextBox = C.make("TextBox", {
		Name = "Note",
		Text = draft,
		PlaceholderText = "What should we add, change or fix?",
		PlaceholderColor3 = Colors.woodTextDim,
		ClearTextOnFocus = false,
		MultiLine = true,
		TextWrapped = true,
		ClipsDescendants = true,
		FontFace = Fonts.bodyBold,
		TextSize = 22,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Left,
		TextYAlignment = Enum.TextYAlignment.Top,
		Size = UDim2.new(UDim.new(1, 0), boxHeight),
		Parent = parent,
	})
	Theme.paper(box, 8)
	Theme.padding(box, 12, 14, 12, 14)
	local row = C.frame({ Name = "Send", Position = UDim2.new(UDim.new(0, 0), boxHeight), Size = UDim2.new(1, 0, 0, BUTTON_ROW), Parent = parent })
	local count = C.label({ Name = "Count", FontFace = Fonts.bodyBold, TextColor3 = Colors.woodText, Size = UDim2.new(1, -190, 1, 0), Parent = row })

	local busy = false
	local send: C.ButtonApi
	local function refresh()
		count.Text = string.format("%d / %d", utf8.len(draft) or 0, Suggestions.MAX_LENGTH)
		if not busy then
			send.setEnabled(string.find(draft, "%S") ~= nil)
		end
	end
	local _
	_, send = C.button({
		Name = "SendButton",
		text = "Pin it up",
		style = "gold",
		art = true,
		font = Fonts.western,
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.fromScale(1, 1),
		Size = UDim2.fromOffset(170, 46),
		Parent = row,
		onClick = function()
			busy = true
			box.TextEditable = false
			send.setBusy(true)
			local result = Net.call("LeaveSuggestion", { text = draft })
			busy = false
			send.setBusy(false)
			box.TextEditable = true
			if result.ok then
				draft = ""
				box.Text = ""
				Notifications.show("Thanks! Your note is on the board.", "success")
			end
			refresh()
		end,
	})
	box:GetPropertyChangedSignal("Text"):Connect(function()
		local cut = utf8.offset(box.Text, Suggestions.MAX_LENGTH + 1)
		if cut and cut <= #box.Text then
			box.Text = string.sub(box.Text, 1, cut - 1) -- runs this again
			return
		end
		draft = box.Text
		refresh()
	end)
	refresh()
end

local function readPage(parent: Frame, win: any)
	local scroll = C.scroll({ Name = "Notes", ScrollBarImageColor3 = Colors.woodEdge, ScrollBarImageTransparency = 0.1, Size = UDim2.new(1, 0, 1, -BUTTON_ROW), Parent = parent })
	Theme.padding(scroll, 4, 14, 8, 4)
	Theme.list(scroll, Enum.FillDirection.Vertical, 10)
	local row = C.frame({ Name = "Pages", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 46), Parent = parent })
	local status = C.label({ Name = "Status", FontFace = Fonts.bodyBold, TextColor3 = Colors.woodText, Size = UDim2.new(1, -330, 1, 0), Parent = row })

	local page, pages, loading = 1, 1, false
	local buttons: { [string]: C.ButtonApi } = {}
	local load: (number) -> ()

	local function noteCard(note: any, order: number)
		local card = C.frame({ Name = "Note", Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = order, Parent = scroll })
		Theme.paper(card, 8)
		Theme.padding(card, 10, 12, 12, 14)
		C.label({
			Name = "From",
			Text = string.format("%s  ·  %s", note.name, os.date("%b %d, %H:%M", note.at)),
			FontFace = Fonts.bodyBold,
			TextColor3 = Colors.woodTextDim,
			TextWrapped = false,
			TextTruncate = Enum.TextTruncate.AtEnd,
			Size = UDim2.new(1, -130, 0, 36),
			Parent = card,
		})
		C.label({
			Name = "Text",
			Text = note.text,
			TextSize = 19,
			TextColor3 = Colors.woodText,
			TextYAlignment = Enum.TextYAlignment.Top,
			Position = UDim2.fromOffset(0, 42),
			Size = UDim2.new(1, 0, 0, 0),
			AutomaticSize = Enum.AutomaticSize.Y,
			Parent = card,
		})
		-- Taking a note down can't be undone, so it takes a second press.
		local sure = false
		local api: C.ButtonApi
		local _
		_, api = C.button({
			Name = "Remove",
			text = "Remove",
			style = "wood",
			art = true,
			font = Fonts.western,
			textSize = 16,
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.fromScale(1, 0),
			Size = UDim2.fromOffset(116, 36),
			Parent = card,
			onClick = function()
				if not sure then
					sure = true
					api.setText("Sure?")
					api.setStyle("danger")
					task.delay(3, function()
						if api.enabled then
							sure = false
							api.setText("Remove")
							api.setStyle("wood")
						end
					end)
					return
				end
				api.setBusy(true)
				if Net.call("RemoveSuggestion", { id = note.id }).ok then
					card:Destroy()
					load(page)
				else
					api.setBusy(false)
				end
			end,
		})
	end

	function load(wanted: number)
		if loading or win.closed then
			return
		end
		loading = true
		for _, api in buttons do
			api.setEnabled(false)
		end
		status.Text = "Loading..."
		local result = Net.call("ReadSuggestions", { page = wanted })
		loading = false
		if win.closed then
			return
		end
		if result.ok then
			for _, child in scroll:GetChildren() do
				if child.Name == "Note" then
					child:Destroy()
				end
			end
			page, pages = result.page, result.pages
			for i, note in result.notes do
				noteCard(note, i)
			end
			scroll.CanvasPosition = Vector2.zero
			status.Text = if result.total == 0
				then "No notes yet."
				else string.format("%d %s  ·  page %d of %d", result.total, if result.total == 1 then "note" else "notes", page, pages)
		else
			status.Text = "Couldn't load the notes."
		end
		buttons.Newer.setEnabled(page > 1)
		buttons.Older.setEnabled(page < pages)
		buttons.Refresh.setEnabled(true)
	end

	for i, name in { "Newer", "Older", "Refresh" } do
		local _, api = C.button({
			Name = name,
			text = name,
			style = "wood",
			art = true,
			font = Fonts.western,
			textSize = 16,
			AnchorPoint = Vector2.new(1, 0),
			Position = UDim2.new(1, (i - 3) * 108, 0, 0),
			Size = UDim2.fromOffset(100, 46),
			Parent = row,
			onClick = function()
				load(if name == "Newer" then page - 1 elseif name == "Older" then page + 1 else page)
			end,
		})
		buttons[name] = api
	end
	task.spawn(load, 1)
end

function SuggestionUI.open(board: BasePart)
	Window.open({
		name = WINDOW_NAME,
		title = "Suggestion board",
		subtitle = "Tell us what would make Farmerville better",
		signWidth = 500,
		width = 720,
		height = 580,
		build = function(win)
			Window.closeWhenFar(win, board.Position)
			if not State.current.isAdmin then
				writePage(win.content)
				return
			end
			local page = C.frame({ Name = "Page", Position = UDim2.fromOffset(0, 50), Size = UDim2.new(1, 0, 1, -50), Parent = win.content })
			local tabs = C.tabs(win.content, { READ, WRITE }, function(name)
				page:ClearAllChildren()
				if name == READ then
					readPage(page, win)
				else
					writePage(page)
				end
			end, { wood = true })
			tabs.select(READ)
		end,
	})
end

function SuggestionUI.start(player: Player)
	ProximityPromptService.PromptTriggered:Connect(function(prompt, who)
		if who ~= player or not prompt:GetAttribute("SuggestionBoard") then
			return
		end
		-- An E typed in the note must not open the window afresh.
		if UserInputService:GetFocusedTextBox() or (Window.current and Window.current.name == WINDOW_NAME) then
			return
		end
		SuggestionUI.open(prompt.Parent :: BasePart)
	end)
end

return SuggestionUI
