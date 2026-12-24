-- The animal index: every kind of animal in the game, with a section for each
-- size (Shared/AnimalIndex.luau). Kinds the player has caught at that size are
-- shown in colour, the rest as dark shapes. Admins see all of it filled in.
--   IndexWindow.open() / IndexWindow.toggle()
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local AnimalCard = require(script.Parent.AnimalCard)
local Viewport = require(script.Parent.Viewport)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalIndex = require(Shared.AnimalIndex)
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)

local IndexWindow = {}
local WINDOW_NAME = "Index"
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local CARD = Vector2.new(174, 178)
local TAB_HEIGHT = 46
local SHADOW = Color3.new(0, 0, 0) -- tints an uncaught animal into a dark shape

-- How much of a card the animal fills, from the smallest section to the largest.
local SMALLEST_VIEW = 0.76
local LARGEST_VIEW = 1.16

local NOTHING_IMPORTED = "No animals have been imported yet (see docs/ANIMALS.md)."

type Card = { set: (count: number, section: number) -> () }

local function createCard(parent: Instance, variant: string, order: number, group: string): Card
	local holder, body = C.panel({
		Name = "Index_" .. variant,
		Size = UDim2.fromOffset(CARD.X, CARD.Y),
		style = "card",
		radius = Theme.Radius.medium,
		shadowStrength = 0.6,
		shadowOffset = 3,
		LayoutOrder = order,
	})
	local border = body:FindFirstChildOfClass("UIStroke")
	Theme.padding(body, 7)
	Theme.list(body, Enum.FillDirection.Vertical, 3, Enum.HorizontalAlignment.Center)
	local area = C.frame({ Name = "PreviewArea", Size = UDim2.new(1, 0, 0, 114), LayoutOrder = 1, ClipsDescendants = true, Parent = body })
	Theme.corner(area, Theme.Radius.medium)
	local lit = Viewport.backdrop(area, Colors.leaf)
	local unlit = Viewport.backdrop(area, Colors.textFaint)
	local preview = Viewport.create(area, function()
		return Animals.build(variant)
	end, { group = group, ZIndex = 2, yaw = 55, pitch = 12, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5) })
	C.label({
		Name = "Kind",
		Text = AnimalInfo.label(variant),
		FontFace = Fonts.heading,
		TextSize = 15,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 20),
		LayoutOrder = 2,
		Parent = body,
	})
	local status = C.label({
		Name = "Status",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 15,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 18),
		LayoutOrder = 3,
		Parent = body,
	})
	holder.Parent = parent

	local function set(count: number, section: number)
		local shown = count > 0 or State.current.isAdmin
		lit.Visible = shown
		unlit.Visible = not shown
		preview.ImageColor3 = if shown then Color3.new(1, 1, 1) else SHADOW
		preview.ImageTransparency = if shown then 0 else 0.25
		local fill = SMALLEST_VIEW + (LARGEST_VIEW - SMALLEST_VIEW) * (section - 1) / math.max(#AnimalIndex.SECTIONS - 1, 1)
		preview.Size = UDim2.fromScale(fill, fill)
		status.Text = if count > 0 then "Caught " .. Util.commas(count) elseif shown then "Admin view" else "Not caught yet"
		status.TextColor3 = if shown then Colors.leafDeep else Colors.textDim
		if border then
			local class = AnimalCard.CLASS_COLORS[AnimalIndex.SECTIONS[section].id]
			border.Color = if not shown then Colors.lineStrong elseif class then class[1] else Colors.leaf
			border.Thickness = 2.5
			border.Transparency = 0
		end
	end
	return { set = set }
end

-- "Zone 2  ·  Speed 5  ·  Strength 3  ·  Gives Feather"
local function facts(group: AnimalIndex.SpeciesGroup): string
	local stats = Animals.stats(group.species)
	local parts = {}
	if group.zone then
		table.insert(parts, "Zone " .. group.zone)
	end
	table.insert(parts, "Speed " .. Util.round1(stats.speed))
	table.insert(parts, "Strength " .. Util.round1(stats.strength))
	local product = AnimalInfo.derive(group.species, 1).product
	if product ~= AnimalInfo.PRODUCT_WIP then
		table.insert(parts, "Gives " .. product)
	end
	return table.concat(parts, "  ·  ")
end

-- A species: its name and facts, then a card for each of its colours.
local function speciesBlock(parent: Instance, group: AnimalIndex.SpeciesGroup, order: number, viewportGroup: string, cards: { [string]: Card })
	local block = C.frame({
		Name = "Species_" .. group.species,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = order,
		Parent = parent,
	})
	Theme.list(block, Enum.FillDirection.Vertical, 8)
	local sign = C.frame({ Name = "Sign", Size = UDim2.fromOffset(0, 36), AutomaticSize = Enum.AutomaticSize.X, LayoutOrder = 1, Parent = block })
	Theme.woodSign(sign, Theme.Radius.small)
	Theme.padding(sign, 0, 14, 0, 14)
	C.label({
		Name = "Heading",
		RichText = true,
		Text = string.format("%s   <font size=\"15\" color=\"%s\">%s</font>", group.species, Theme.hex(Colors.woodTextDim), facts(group)),
		FontFace = Fonts.western,
		TextSize = 20,
		TextColor3 = Colors.woodText,
		TextWrapped = false,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		Parent = sign,
	})
	local grid = C.frame({ Name = "Cards", Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = 2, Parent = block })
	local layout = Instance.new("UIGridLayout")
	layout.CellSize = UDim2.fromOffset(CARD.X, CARD.Y)
	layout.CellPadding = UDim2.fromOffset(12, 12)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = grid
	for i, variant in group.variants do
		cards[variant] = createCard(grid, variant, i, viewportGroup)
	end
end

-- "Over 3x size. About 1 in 260 wild animals are at least this big."
local function describe(section: AnimalIndex.Section): string
	if not section.above then
		return "Ordinary sizes, from 1x up to " .. AnimalInfo.sizeText(AnimalIndex.SECTIONS[2].above :: number) .. "."
	end
	local oneIn = 1 / AnimalInfo.chanceOfAtLeast(section.above)
	local step = 10 ^ math.max(math.floor(math.log10(oneIn)) - 1, 0) -- two figures are plenty
	return string.format(
		"Over %s size. About 1 in %s wild animals are at least this big.",
		AnimalInfo.sizeText(section.above),
		Util.commas(math.round(oneIn / step) * step)
	)
end

local lastSection = 1

function IndexWindow.open()
	local variants = {}
	for _, model in Animals.list() do
		table.insert(variants, model.Name)
	end
	Window.open({
		name = WINDOW_NAME,
		title = "Animal Index",
		subtitle = "Every animal in the game",
		accent = Colors.woodAccent,
		build = function(win)
			local cards: { [string]: Card } = {}
			local tabs = {}
			local selected = lastSection

			local row = C.frame({ Name = "Sections", Size = UDim2.new(1, 0, 0, TAB_HEIGHT), Parent = win.content })
			Theme.list(row, Enum.FillDirection.Horizontal, 10)
			local note = C.label({
				Name = "Note",
				Text = "",
				FontFace = Fonts.bodyBold,
				TextColor3 = Colors.textDim,
				Position = UDim2.fromOffset(2, TAB_HEIGHT + 6),
				Size = UDim2.new(1, -4, 0, 22),
				Parent = win.content,
			})
			local top = TAB_HEIGHT + 34
			local scroll = C.scroll({ Name = "Animals", Position = UDim2.fromOffset(0, top), Size = UDim2.new(1, 0, 1, -top), Parent = win.content })
			Theme.padding(scroll, 6, 12, 14, 6)
			Theme.list(scroll, Enum.FillDirection.Vertical, 20)

			local function refresh()
				local caught = State.current.index
				for i, section in AnimalIndex.SECTIONS do
					local found = 0
					for _, variant in variants do
						if State.current.isAdmin or AnimalIndex.count(caught, variant, section.id) > 0 then
							found += 1
						end
					end
					tabs[i].setText(string.format("%s  %d/%d", section.name, found, #variants))
					tabs[i].setStyle(if i == selected then "woodOn" else "wood")
				end
				local section = AnimalIndex.SECTIONS[selected]
				note.Text = if #variants == 0 then NOTHING_IMPORTED else describe(section)
				for variant, card in cards do
					card.set(AnimalIndex.count(caught, variant, section.id), selected)
				end
			end

			local n = #AnimalIndex.SECTIONS
			for i, section in AnimalIndex.SECTIONS do
				local _, api = C.button({
					Name = "Section_" .. section.id,
					style = "wood",
					font = Fonts.western,
					textSize = 17,
					Size = UDim2.new(1 / n, -10 * (n - 1) / n, 1, 0),
					LayoutOrder = i,
					Parent = row,
					onClick = function()
						selected = i
						lastSection = i
						scroll.CanvasPosition = Vector2.zero
						refresh()
					end,
				})
				tabs[i] = api
			end
			for i, group in AnimalIndex.group(variants, Animals.ZONES) do
				speciesBlock(scroll, group, i, win.group, cards)
			end
			refresh()
			win.maid:give(State.Changed:Connect(refresh))
		end,
	})
end

function IndexWindow.toggle()
	if Window.current and Window.current.name == WINDOW_NAME then
		Window.close()
	else
		IndexWindow.open()
	end
end

return IndexWindow
