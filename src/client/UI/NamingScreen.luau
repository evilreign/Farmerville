-- "Congratulations! Name your new animal!" shown after a catch, over a blurred
-- world. The box starts with the animal's own name, already selected, so
-- typing replaces it. Keys that were already down, such as W while walking up to the
-- gate, have to be let go first. The animal keeps that name if the player leaves it.
--   NamingScreen.open(record)     record: AnimalInfo.AnimalRecord
--   NamingScreen.rename(record)   the same box for an animal you already have,
--                                 over the open window, with a way back to its
--                                 default name and a Cancel button
--   NamingScreen.isOpen()
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local AnimalCard = require(script.Parent.AnimalCard)
local HeldKeys = require(script.Parent.HeldKeys)
local Notifications = require(script.Parent.Notifications)
local Window = require(script.Parent.Window)
local Net = require(script.Parent.Parent.Net)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Feed = require(Shared.Config.Feed)
local Finishes = require(Shared.Config.Finishes)

local NamingScreen = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local BLUR_SIZE = 28
local BLACK = Color3.new(0, 0, 0)
local LET_GO = "Let go of your keys to type a name."

local open = false

function NamingScreen.isOpen(): boolean
	return open
end

local function show(record: AnimalInfo.AnimalRecord, renaming: boolean)
	if open then
		return
	end
	open = true
	if not renaming then
		Window.close()
	end
	local default = AnimalInfo.label(record.variant, nil, record.finish)
	local finish = Finishes.get(record.finish)

	local blur = Instance.new("BlurEffect")
	blur.Name = "FV_NamingBlur"
	blur.Size = 0
	blur.Parent = Lighting
	Theme.tween(blur, 0.35, { Size = BLUR_SIZE })

	local gui, root = C.screen("FV_Naming", 40, true)
	-- Covers the screen so clicks don't reach the world or the HUD.
	local dim = C.make("TextButton", {
		Name = "Dim",
		Text = "",
		AutoButtonColor = false,
		Modal = true,
		BackgroundColor3 = BLACK,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Size = UDim2.fromScale(1, 1),
		Parent = root,
	})
	-- Darker over a window, which the blur doesn't reach.
	Theme.tween(dim, 0.35, { BackgroundTransparency = if renaming then 0.2 else 0.6 })

	local _, column = C.panel({
		Name = "Board",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.42),
		Size = UDim2.fromOffset(580, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "board",
		sign = if renaming then "Rename your pet" else "Congratulations!",
		signTextSize = 30,
		ZIndex = 2,
		Parent = root,
	})
	Theme.list(column, Enum.FillDirection.Vertical, 10, Enum.HorizontalAlignment.Center)

	-- What was caught: its rarity, then its size and its finish if they're special.
	local badges = C.frame({
		Name = "Badges",
		Size = UDim2.new(1, 0, 0, 40),
		LayoutOrder = 0,
		Parent = column,
	})
	Theme.list(badges, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	C.rarityPill(Feed.rarityOfSpecies(AnimalInfo.speciesOf(record.variant)), { textSize = 26, LayoutOrder = 1, Parent = badges })
	local class = AnimalInfo.sizeClass(record.size)
	if class then
		AnimalCard.sizeBadge(class.id, { textSize = 20, LayoutOrder = 2, Parent = badges })
	end
	if finish then
		AnimalCard.finishBadge(finish.id, { textSize = 20, LayoutOrder = 3, Parent = badges })
	end
	C.label({
		Name = "Prompt",
		Text = if renaming then AnimalInfo.label(record.variant, record.size, record.finish) else "Name your new " .. AnimalInfo.withClass(if finish then string.lower(finish.name) .. " animal" else "animal", record.size) .. "!",
		FontFace = Fonts.western,
		TextSize = 24,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		LayoutOrder = 2,
		Parent = column,
	})
	local box: TextBox = C.make("TextBox", {
		Name = "NameBox",
		Text = record.name,
		PlaceholderText = default,
		PlaceholderColor3 = Colors.woodTextDim,
		ClearTextOnFocus = false,
		MultiLine = false,
		ClipsDescendants = true,
		FontFace = Fonts.bodyBold,
		TextSize = 28,
		TextColor3 = Colors.woodText,
		BackgroundColor3 = Colors.paperInset,
		BackgroundTransparency = 0,
		BorderSizePixel = 0,
		Size = UDim2.new(1, -30, 0, 60),
		LayoutOrder = 3,
		Parent = column,
	})
	Theme.corner(box, 8)
	Theme.stroke(box, Colors.woodEdge, 2.5, 0)
	Theme.padding(box, 0, 16, 0, 16)
	local message = C.label({
		Name = "Message",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 18,
		TextColor3 = Colors.woodBad,
		TextXAlignment = Enum.TextXAlignment.Center,
		LayoutOrder = 4,
		Parent = column,
	})

	local stopWaiting: (() -> ())? = nil
	local function close()
		if stopWaiting then
			stopWaiting()
		end
		Theme.tween(blur, 0.25, { Size = 0 })
		task.delay(0.25, function()
			blur:Destroy()
		end)
		gui:Destroy()
		open = false
	end

	local busy = false
	local confirm: C.ButtonApi
	local function submit()
		if busy then
			return
		end
		local name = string.match(box.Text, "^%s*(.-)%s*$") or ""
		if name == "" or name == record.name then
			close() -- keeps the name it has
			return
		end
		busy = true
		message.Text = ""
		message.TextColor3 = Colors.woodBad
		confirm.setBusy(true)
		local result = Net.request("RenameAnimal", { uid = record.uid, name = name })
		busy = false
		if result.ok then
			close()
			Notifications.show(if renaming then record.name .. " is now called " .. result.name .. "." else "Say hello to " .. result.name .. "!", "success")
		else
			confirm.setBusy(false)
			message.Text = result.error or "Something went wrong. Please try again."
		end
	end

	local buttons = C.frame({ Name = "Buttons", Size = UDim2.new(1, 0, 0, 50), LayoutOrder = 5, Parent = column })
	Theme.list(buttons, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Center)
	local _
	_, confirm = C.button({
		Name = "Confirm",
		text = if renaming then "Save" else "Done",
		style = "gold",
		art = true,
		font = Fonts.western,
		Size = UDim2.fromOffset(if renaming then 150 else 200, 50),
		textSize = 20,
		LayoutOrder = 1,
		Parent = buttons,
		onClick = submit,
	})
	if renaming then
		if record.name ~= default then
			C.button({
				Name = "Default",
				text = "Default name",
				style = "wood",
				art = true,
				font = Fonts.western,
				Size = UDim2.fromOffset(170, 50),
				textSize = 20,
				LayoutOrder = 2,
				Parent = buttons,
				onClick = function()
					if not busy then
						box.Text = default
					end
				end,
			})
		end
		C.button({
			Name = "Cancel",
			text = "Cancel",
			style = "wood",
			art = true,
			font = Fonts.western,
			Size = UDim2.fromOffset(150, 50),
			textSize = 20,
			LayoutOrder = 3,
			Parent = buttons,
			onClick = function()
				if not busy then
					close()
				end
			end,
		})
	end

	box:GetPropertyChangedSignal("Text"):Connect(function()
		local text = box.Text
		if text == default then
			return -- always allowed, however long
		end
		local cut = utf8.offset(text, AnimalInfo.MAX_NAME_LENGTH + 1)
		if cut and cut <= #text then
			box.Text = string.sub(text, 1, cut - 1)
		end
	end)
	box.FocusLost:Connect(function(enterPressed)
		if enterPressed then
			submit()
		end
	end)
	-- On a phone taking the focus would put the keyboard over the screen straight away.
	local takesFocus = UserInputService.KeyboardEnabled and not UserInputService.TouchEnabled
	task.defer(function()
		if not box.Parent then
			return
		end
		local ready = false
		stopWaiting = HeldKeys.released(function()
			ready = true
			box.TextEditable = true
			if message.Text == LET_GO then
				message.Text = ""
				message.TextColor3 = Colors.woodBad
			end
			if takesFocus then
				box:CaptureFocus()
				box.SelectionStart = 1
				box.CursorPosition = #box.Text + 1
			end
		end)
		if not ready then
			box.TextEditable = false -- also when they click it
			message.TextColor3 = Colors.woodText
			message.Text = LET_GO
		end
	end)
end

function NamingScreen.open(record: AnimalInfo.AnimalRecord)
	show(record, false)
end

function NamingScreen.rename(record: AnimalInfo.AnimalRecord)
	show(record, true)
end

return NamingScreen
