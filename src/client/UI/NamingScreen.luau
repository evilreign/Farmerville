-- "Congratulations! Name your new animal!" shown after a catch, over a blurred
-- world. The box starts with the animal's own name, already selected, so
-- typing replaces it. The animal keeps that name if the player leaves it.
--   NamingScreen.open(record)   record: AnimalInfo.AnimalRecord
--   NamingScreen.isOpen()
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Notifications = require(script.Parent.Notifications)
local Window = require(script.Parent.Window)
local Net = require(script.Parent.Parent.Net)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)

local NamingScreen = {}
local Fonts = Theme.Fonts

local BLUR_SIZE = 28
local WHITE = Color3.new(1, 1, 1)
local BLACK = Color3.new(0, 0, 0)
local ERROR_COLOR = Color3.fromRGB(255, 176, 160)

local open = false

function NamingScreen.isOpen(): boolean
	return open
end

function NamingScreen.open(record: AnimalInfo.AnimalRecord)
	if open then
		return
	end
	open = true
	Window.close()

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
	Theme.tween(dim, 0.35, { BackgroundTransparency = 0.6 })

	local column = C.frame({
		Name = "Column",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.42),
		Size = UDim2.new(1, -40, 0, 330),
		ZIndex = 2,
		Parent = root,
	})
	Theme.list(column, Enum.FillDirection.Vertical, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)

	C.label({
		Name = "Congratulations",
		Text = "Congratulations!",
		FontFace = Fonts.headingHeavy,
		TextSize = 58,
		TextColor3 = WHITE,
		TextStrokeTransparency = 0.7,
		TextXAlignment = Enum.TextXAlignment.Center,
		LayoutOrder = 1,
		Parent = column,
	})
	C.label({
		Name = "Prompt",
		Text = "Name your new " .. AnimalInfo.withClass("animal", record.size) .. "!",
		FontFace = Fonts.heading,
		TextSize = 28,
		TextColor3 = WHITE,
		TextStrokeTransparency = 0.7,
		TextXAlignment = Enum.TextXAlignment.Center,
		LayoutOrder = 2,
		Parent = column,
	})
	local box: TextBox = C.make("TextBox", {
		Name = "NameBox",
		Text = record.name,
		PlaceholderText = AnimalInfo.label(record.variant),
		PlaceholderColor3 = Color3.fromRGB(150, 150, 150),
		ClearTextOnFocus = false,
		MultiLine = false,
		ClipsDescendants = true,
		FontFace = Fonts.bodyBold,
		TextSize = 28,
		TextColor3 = WHITE,
		BackgroundColor3 = BLACK,
		BackgroundTransparency = 0,
		BorderSizePixel = 0,
		Size = UDim2.fromOffset(460, 64),
		LayoutOrder = 3,
		Parent = column,
	})
	Theme.corner(box, Theme.Radius.medium)
	Theme.padding(box, 0, 16, 0, 16)
	local message = C.label({
		Name = "Message",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 18,
		TextColor3 = ERROR_COLOR,
		TextXAlignment = Enum.TextXAlignment.Center,
		LayoutOrder = 4,
		Parent = column,
	})

	local function close()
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
		confirm.setBusy(true)
		local result = Net.request("RenameAnimal", { uid = record.uid, name = name })
		busy = false
		if result.ok then
			close()
			Notifications.show("Say hello to " .. result.name .. "!", "success")
		else
			confirm.setBusy(false)
			message.Text = result.error or "Something went wrong. Please try again."
		end
	end

	local _
	_, confirm = C.button({
		Name = "Confirm",
		text = "Done",
		style = "primary",
		Size = UDim2.fromOffset(200, 50),
		textSize = 20,
		LayoutOrder = 5,
		Parent = column,
		onClick = submit,
	})

	box:GetPropertyChangedSignal("Text"):Connect(function()
		local text = box.Text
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
	-- On a phone this would put the keyboard over the screen straight away.
	if UserInputService.KeyboardEnabled and not UserInputService.TouchEnabled then
		task.defer(function()
			if box.Parent then
				box:CaptureFocus()
				box.SelectionStart = 1
				box.CursorPosition = #box.Text + 1
			end
		end)
	end
end

return NamingScreen
