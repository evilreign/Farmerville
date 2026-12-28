-- The words at the bottom of the screen while your crates open (client/CrateShow.luau): the item
-- the wheel is at, the buttons, and what you got.
--   CrateWords.start(handlers)           once: { skip, another, done, bottom }. bottom() is how many
--                                        pixels are taken at the bottom when you aren't watching
--   CrateWords.passing(itemId?)          the item at the top of the wheel; nil: none
--   CrateWords.won(itemId, large)        large: in the middle of it all. Else a line of its own,
--                                        for when you walked away or have several open
--   CrateWords.buttons(skip, left, done) left: how many more of that crate there are to open
--   CrateWords.clear()                   you have seen it
--   CrateWords.step(watching) -> boolean every frame; false when nothing is left to show
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local C = require(script.Parent.Components)
local CrateSpin = require(script.Parent.CrateSpin)
local Theme = require(script.Parent.Theme)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Rarity = require(Shared.Config.Rarity)

local CrateWords = {}

local WATCHING = 76 -- pixels over the bottom of the screen: clear of the numbered bar
local LINE_SECONDS = 7
local LARGE_SECONDS = CrateSpin.REVEAL + CrateSpin.HOLD + CrateSpin.LEAVE
local FADE = 0.25
-- From the top down: the lines in the order they came, then these.
local NAME, PILLS, BUTTONS = 100001, 100002, 100003

type Handlers = { skip: () -> (), another: () -> (), done: () -> (), bottom: () -> number }
type Line = { frame: Frame, gone: number }

local handlers: Handlers? = nil
local stack: Frame? = nil
local name: TextLabel? = nil
local edge: UIStroke? = nil
local row: Frame? = nil
local pills: Frame? = nil
local lines: { Line } = {}
local count = 0
local large: { itemId: string, gone: number }? = nil
local shownButtons = ""
local height = WATCHING

local function look(itemId: string): (string, any)
	local item = Catalog.get(itemId)
	return if item then item.name else itemId, Rarity.get(item and item.rarity or "Common")
end

local function build(): Frame
	if stack then
		return stack
	end
	local _, root = C.screen("FV_CrateShow", 30)
	local made = C.frame({ Name = "Stack", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -height), Size = UDim2.fromOffset(620, 420), Parent = root })
	Theme.list(made, Enum.FillDirection.Vertical, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Bottom)
	local label = C.label({
		Name = "ItemName",
		Text = "",
		FontFace = Theme.Fonts.headingHeavy,
		TextSize = 30,
		TextColor3 = Color3.new(1, 1, 1),
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		Size = UDim2.new(1, 0, 0, 40),
		LayoutOrder = NAME,
		Visible = false,
		Parent = made,
	})
	edge = Theme.textStroke(label, Theme.Colors.ink, 3, 0)
	local buttons = C.frame({ Name = "Buttons", Size = UDim2.new(1, 0, 0, 46), LayoutOrder = BUTTONS, Visible = false, Parent = made })
	Theme.list(buttons, Enum.FillDirection.Horizontal, 12, Enum.HorizontalAlignment.Center)
	stack, name, row = made, label, buttons
	return made
end

local function fade(frame: Frame)
	for _, d in frame:GetDescendants() do
		if d:IsA("TextLabel") then
			Theme.tween(d, FADE, { TextTransparency = 1, BackgroundTransparency = 1 })
		elseif d:IsA("UIStroke") then
			Theme.tween(d, FADE, { Transparency = 1 })
		elseif d:IsA("Frame") then
			Theme.tween(d, FADE, { BackgroundTransparency = 1 })
		end
	end
	task.delay(FADE, function()
		frame:Destroy()
	end)
end

local function addLine(itemId: string, seconds: number)
	local text, rarity = look(itemId)
	count += 1
	local frame = C.frame({ Name = "Got", Size = UDim2.new(1, 0, 0, 34), LayoutOrder = count, Parent = build() })
	Theme.list(frame, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local function word(what: string, size: number, color: Color3, order: number)
		local label = C.label({
			Name = "Word",
			Text = what,
			FontFace = Theme.Fonts.headingHeavy,
			TextSize = size,
			TextColor3 = color,
			TextWrapped = false,
			Size = UDim2.fromOffset(0, 34),
			AutomaticSize = Enum.AutomaticSize.X,
			LayoutOrder = order,
			Parent = frame,
		})
		Theme.textStroke(label, Theme.Colors.ink, 2.5, 0)
	end
	word("You got:", 20, Color3.new(1, 1, 1), 1)
	word(text, 26, Theme.tint(rarity.color, 0.25), 2)
	C.rarityPill(rarity.name, { textSize = 15, LayoutOrder = 3, Parent = frame })
	table.insert(lines, { frame = frame, gone = os.clock() + seconds })
end

local function dropLarge()
	large = nil
	if pills then
		pills:Destroy()
		pills = nil
	end
	if name then
		name.Visible = false
	end
end

function CrateWords.start(what: Handlers)
	handlers = what
end

function CrateWords.passing(itemId: string?)
	if not itemId then
		if name and not large then
			name.Visible = false
		end
		return
	end
	build()
	if large then
		-- The next crate needs the place; what came out of the last one stays readable.
		local was = large
		dropLarge()
		addLine(was.itemId, math.max(was.gone - os.clock(), 0) + LINE_SECONDS / 2)
	end
	local label = name :: TextLabel
	local text, rarity = look(itemId)
	label.Text = text
	label.TextColor3 = Theme.tint(rarity.color, 0.25)
	label.TextSize = 30
	label.Size = UDim2.new(1, 0, 0, 40)
	label.Visible = true
	if edge then
		edge.Color = Theme.Colors.ink
	end
end

function CrateWords.won(itemId: string, isLarge: boolean)
	local parent = build()
	if not isLarge then
		addLine(itemId, LINE_SECONDS)
		return
	end
	dropLarge()
	large = { itemId = itemId, gone = os.clock() + LARGE_SECONDS }
	local text, rarity = look(itemId)
	local label = name :: TextLabel
	label.Text = text
	label.TextColor3 = Color3.new(1, 1, 1)
	if edge then
		edge.Color = rarity.darkColor
	end
	label.TextSize = 30
	label.Size = UDim2.new(1, 0, 0, 50)
	label.Visible = true
	Theme.tween(label, 0.35, { TextSize = 42 }, Enum.EasingStyle.Back)
	local under = C.frame({ Name = "Pills", Size = UDim2.new(1, 0, 0, 30), LayoutOrder = PILLS, Parent = parent })
	Theme.list(under, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	C.rarityPill(rarity.name, { textSize = 17, LayoutOrder = 1, Parent = under })
	C.woodPill("Added to your inventory", { Name = "Added", textSize = 16, LayoutOrder = 2, Parent = under })
	pills = under
end

function CrateWords.buttons(skip: boolean, left: number, done: boolean)
	local key = string.format("%s %d %s", tostring(skip), left, tostring(done))
	if key == shownButtons then
		return
	end
	shownButtons = key
	build()
	local parent = row :: Frame
	for _, child in parent:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	local calls = handlers :: Handlers
	local function button(text: string, style: string, width: number, order: number, onClick: () -> ())
		C.button({ Name = "Button", text = text, style = style, art = true, font = Theme.Fonts.western, textSize = 18, Size = UDim2.fromOffset(width, 46), LayoutOrder = order, Parent = parent, onClick = onClick })
	end
	if left > 0 then
		button(string.format("Open another (%d left)", left), "gold", 250, 1, calls.another)
	end
	if skip then
		button("Skip", "wood", 110, 2, calls.skip)
	elseif done then
		button("Done", "wood", 110, 2, calls.done)
	end
	parent.Visible = left > 0 or skip or done
end

function CrateWords.clear()
	dropLarge()
	for _, line in lines do
		fade(line.frame)
	end
	table.clear(lines)
end

function CrateWords.step(watching: boolean): boolean
	local now = os.clock()
	if large and now >= large.gone then
		dropLarge()
	end
	for i = #lines, 1, -1 do
		if now >= lines[i].gone then
			fade(lines[i].frame)
			table.remove(lines, i)
		end
	end
	local goal = if watching then WATCHING else (handlers :: Handlers).bottom()
	height += (goal - height) * 0.2
	if stack then
		stack.Position = UDim2.new(0.5, 0, 1, -math.round(height))
	end
	return large ~= nil or #lines > 0
end

return CrateWords
