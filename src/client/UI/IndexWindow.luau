-- The animal index: every kind of animal in the game, with a section for each
-- size, and for gold and diamond ones (Shared/AnimalIndex.luau). Kinds the player
-- has caught there are shown in colour, the rest as dark shapes. Admins can clear or max out their
-- own index from the admin panel. A red number on a tab counts what was found there since
-- they last looked, and those cards say New (NewFinds).
-- There are hundreds of cards, so each starts as an empty place. What is in it is made when it is
-- nearly scrolled into view (fill), and so is the animal (`many` in Viewport).
--   IndexWindow.open() / IndexWindow.toggle()
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local AnimalCard = require(script.Parent.AnimalCard)
local Viewport = require(script.Parent.Viewport)
local NewFinds = require(script.Parent.Parent.NewFinds)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalIndex = require(Shared.AnimalIndex)
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local OpenZones = require(Shared.OpenZones)
local Finishes = require(Shared.Config.Finishes)

local IndexWindow = {}
local WINDOW_NAME = "Index"
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local CARD = Vector2.new(174, 178)
local CARD_SMALL = Vector2.new(174, 194) -- on a phone: the name is larger, on two lines if it is long
local SMALL_SCREEN = 0.8 -- the menus' scale under which it is one
local TAB_HEIGHT = 56 -- two lines, so that six tabs fit a phone too
local TAB_GAP = 8
local SHADOW = Color3.new(0, 0, 0) -- tints an uncaught animal into a dark shape

-- How much of a card the animal fills, from the smallest section to the largest.
local SMALLEST_VIEW = 0.76
local LARGEST_VIEW = 1.16
local FINISH_VIEW = 0.92 -- gold and diamond, at any size

local NOTHING_IMPORTED = "No animals have been imported yet (see docs/ANIMALS.md)."

local AT_ONCE = 12 -- cards filled before a page first shows, so that it never opens empty
local AHEAD = 0.5 -- of the page's height: how far outside it cards are filled already
local FILL_SECONDS = 0.003 -- of a frame

type Card = { info: AnimalIndex.Card, set: (count: number, section: number, new: boolean) -> (), fill: () -> () }
-- A species on a page, and its cards that are still empty.
type Block = { frame: Frame, empty: { { place: Frame, card: Card } } }

-- The sizes share one list of cards. Gold and diamond have one each, made when first opened.
type Page = { scroll: ScrollingFrame, cards: { Card }, blocks: { Block } }

-- Returns what sets the card's count, size section and whether it is new.
local function fillCard(parent: Instance, info: AnimalIndex.Card, finishId: string?, group: string): (number, number, boolean) -> ()
	local variant = info.variant
	local finish = Finishes.get(finishId)
	local accent = if finish then finish.color else Colors.leaf
	local small = C.currentScale < SMALL_SCREEN
	local holder, body = C.panel({
		Name = "Index_" .. variant,
		Size = UDim2.fromScale(1, 1),
		style = "paper",
		radius = 10,
		shadowStrength = 0.6,
		shadowOffset = 3,
	})
	local border = body:FindFirstChildOfClass("UIStroke")
	Theme.padding(body, 7)
	Theme.list(body, Enum.FillDirection.Vertical, 3, Enum.HorizontalAlignment.Center)
	local area = C.frame({ Name = "PreviewArea", Size = UDim2.new(1, 0, 0, if small then 100 else 114), LayoutOrder = 1, ClipsDescendants = true, Parent = body })
	Theme.corner(area, Theme.Radius.medium)
	local lit = Viewport.backdrop(area, accent)
	local unlit = Viewport.backdrop(area, Colors.woodAccent)
	local preview = Viewport.create(area, function()
		return Animals.build(variant, nil, finishId)
	end, { group = group, many = true, ZIndex = 2, yaw = 55, pitch = 12, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5) })
	C.label({
		Name = "Kind",
		Text = AnimalInfo.label(variant, nil, finishId),
		FontFace = Fonts.western,
		TextColor3 = Colors.woodText,
		TextSize = 18,
		TextScaled = not small, -- as high as the label, and smaller for "Diamond Komodo Dragon"
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 8, 0, if small then 46 else 16),
		LayoutOrder = 2,
		Parent = body,
	})
	local status = C.label({
		Name = "Status",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = if small then 17 else 15,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 22),
		LayoutOrder = 3,
		Parent = body,
	})
	holder.Parent = parent

	local function set(count: number, section: number, new: boolean)
		if new then
			C.newTag(holder)
		else
			local tag = holder:FindFirstChild("NewTag")
			if tag then
				tag:Destroy()
			end
		end
		local shown = count > 0
		lit.Visible = shown
		unlit.Visible = not shown
		preview.ImageColor3 = if shown then Color3.new(1, 1, 1) else SHADOW
		preview.ImageTransparency = if shown then 0 else 0.25
		local fill = if finish then FINISH_VIEW else SMALLEST_VIEW + (LARGEST_VIEW - SMALLEST_VIEW) * (section - 1) / math.max(AnimalIndex.SIZES - 1, 1)
		preview.Size = UDim2.fromScale(fill, fill)
		status.Text = if shown then "Caught " .. Util.commas(count) else "Not caught yet"
		status.TextColor3 = if shown then Colors.woodGood else Colors.woodTextDim
		if border then
			local class = AnimalCard.CLASS_COLORS[AnimalIndex.SECTIONS[section].id]
			border.Color = if not shown then Colors.paperEdge elseif class then class[1] else accent
			border.Thickness = 2.5
			border.Transparency = 0
		end
	end
	return set
end

local function createCard(block: Block, grid: Instance, info: AnimalIndex.Card, finishId: string?, order: number, group: string): Card
	local place = C.frame({ Name = "Place", LayoutOrder = order, Parent = grid }) -- the grid gives it its size
	local setNow: ((number, number, boolean) -> ())? = nil
	local last: { any }? = nil
	local card: Card = {
		info = info,
		set = function(count, section, new)
			last = { count, section, new }
			if setNow then
				setNow(count, section, new)
			end
		end,
		fill = function()
			local set = fillCard(place, info, finishId, group)
			setNow = set
			if last then
				set(last[1], last[2], last[3])
			end
		end,
	}
	table.insert(block.empty, { place = place, card = card })
	return card
end

local function near(inst: GuiObject, scroll: ScrollingFrame, more: number): boolean
	local top, page = inst.AbsolutePosition.Y, scroll.AbsolutePosition.Y
	return top <= page + scroll.AbsoluteSize.Y + more and top + inst.AbsoluteSize.Y >= page - more
end

-- Fills the empty cards that are on screen, then those close to it, for a part of a frame.
local function fill(page: Page)
	local stop = os.clock() + FILL_SECONDS
	for _, ahead in { 0, AHEAD } do
		local more = page.scroll.AbsoluteSize.Y * ahead
		for _, block in page.blocks do
			if #block.empty == 0 or not near(block.frame, page.scroll, more) then
				continue
			end
			local i = 1
			while i <= #block.empty do
				local one = block.empty[i]
				if near(one.place, page.scroll, more) then
					table.remove(block.empty, i)
					one.card.fill()
					if os.clock() >= stop then
						return
					end
				else
					i += 1
				end
			end
		end
	end
end

local function fillFirst(page: Page)
	local left = AT_ONCE
	for _, block in page.blocks do
		while left > 0 and #block.empty > 0 do
			table.remove(block.empty, 1).card.fill()
			left -= 1
		end
	end
end

-- "Zone 2  ·  Speed 5  ·  Strength 3  ·  Gives Feather"
local function facts(group: AnimalIndex.SpeciesGroup): string
	local stats = Animals.stats(group.species)
	local parts = {}
	if group.zone then
		table.insert(parts, OpenZones.label(group.zone))
	end
	table.insert(parts, "Speed " .. Util.round1(stats.speed))
	table.insert(parts, "Strength " .. Util.round1(stats.strength))
	local product = AnimalInfo.derive(group.species, 1).product
	if product then
		table.insert(parts, "Gives " .. product)
	end
	return table.concat(parts, "  ·  ")
end

-- A species: its name and facts, then its cards: one for each of its colours, or
-- in gold and diamond one for each of its bodies. In a narrow window the facts go under the name.
local function speciesBlock(parent: Instance, group: AnimalIndex.SpeciesGroup, section: AnimalIndex.Section, order: number, viewportGroup: string, page: Page, narrow: boolean)
	local infos = AnimalIndex.cards(group.variants, section)
	if #infos == 0 then
		return
	end
	local frame = C.frame({
		Name = "Species_" .. group.species,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = order,
		Parent = parent,
	})
	local block: Block = { frame = frame, empty = {} }
	table.insert(page.blocks, block)
	Theme.list(frame, Enum.FillDirection.Vertical, 8)
	local sign = C.frame({ Name = "Sign", Size = if narrow then UDim2.fromScale(1, 0) else UDim2.fromOffset(0, 36), AutomaticSize = if narrow then Enum.AutomaticSize.Y else Enum.AutomaticSize.X, LayoutOrder = 1, Parent = frame })
	Theme.woodSign(sign, Theme.Radius.small)
	local edge = if narrow then 6 else 0
	Theme.padding(sign, edge, 14, edge, 14)
	C.label({
		Name = "Heading",
		RichText = true,
		Text = string.format("%s%s<font size=\"15\" color=\"%s\">%s</font>", AnimalInfo.speciesName(group.species), if narrow then "\n" else "   ", Theme.hex(Colors.woodTextDim), facts(group)),
		FontFace = Fonts.western,
		TextSize = 20,
		TextColor3 = Colors.woodText,
		TextWrapped = narrow,
		AutomaticSize = if narrow then Enum.AutomaticSize.Y else Enum.AutomaticSize.X,
		Size = if narrow then UDim2.fromScale(1, 0) else UDim2.fromScale(0, 1),
		Parent = sign,
	})
	local grid = C.frame({ Name = "Cards", Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = 2, Parent = frame })
	local layout = Instance.new("UIGridLayout")
	local card = if C.currentScale < SMALL_SCREEN then CARD_SMALL else CARD
	layout.CellSize = UDim2.fromOffset(card.X, card.Y)
	layout.CellPadding = UDim2.fromOffset(12, 12)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = grid
	for i, info in infos do
		table.insert(page.cards, createCard(block, grid, info, section.finish, i, viewportGroup))
	end
end

-- "Over 3.5x size. About 1 in 63 wild animals are at least this big."
local function describe(section: AnimalIndex.Section): string
	local finish = Finishes.get(section.finish)
	if finish then
		-- Short, because an upright phone has it on one line.
		return string.format("1 in %s wild animals. Half their items sell for %sx.", Util.commas(math.round(1 / finish.chance)), tostring(finish.times))
	elseif not section.above then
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

local lastSection = AnimalIndex.NORMAL

function IndexWindow.open()
	local variants = {}
	for _, model in Animals.list() do
		table.insert(variants, model.Name)
	end
	variants = AnimalIndex.inZones(variants, NewFinds.zones())
	Window.open({
		name = WINDOW_NAME,
		title = "Animal Index",
		signWidth = 460,
		build = function(win)
			local sections = AnimalIndex.shown(State.current.index)
			local groups = AnimalIndex.group(variants, Animals.ZONES)
			local pages: { [string]: Page } = {}
			local tabs = {}
			local setNew: { (number) -> () } = {}
			local new: { [AnimalIndex.Card]: boolean } = {} -- says "New" until they go to another tab or close the index
			local selected = 1
			for i, section in sections do
				if section.id == lastSection then
					selected = i
				end
			end

			local row = C.frame({ Name = "Sections", Size = UDim2.new(1, 0, 0, TAB_HEIGHT), Parent = win.content })
			local gap = if win.narrow then 4 else TAB_GAP
			Theme.list(row, Enum.FillDirection.Horizontal, gap)
			local top = TAB_HEIGHT + 8
			local function pageFor(section: AnimalIndex.Section): Page
				local id = section.finish or "Sizes"
				if not pages[id] then
					local scroll = C.scroll({ Name = "Animals" .. id, ScrollBarImageColor3 = Colors.woodEdge, ScrollBarImageTransparency = 0.1, Position = UDim2.fromOffset(0, top), Size = UDim2.new(1, 0, 1, -top), Parent = win.content })
					Theme.padding(scroll, 6, 12, 14, 6)
					Theme.list(scroll, Enum.FillDirection.Vertical, 20)
					local page: Page = { scroll = scroll, cards = {}, blocks = {} }
					pages[id] = page
					for i, group in groups do
						speciesBlock(scroll, group, section, i, win.group, page, win.narrow)
					end
					fillFirst(page)
				end
				return pages[id]
			end

			local cardsOf: { { AnimalIndex.Card } } = {} -- for the numbers on the tabs
			for i, section in sections do
				cardsOf[i] = AnimalIndex.cards(variants, section)
			end
			local function refresh()
				local caught = State.current.index
				for i, section in sections do
					local found = 0
					for _, card in cardsOf[i] do
						if AnimalIndex.countCard(caught, card, section.id) > 0 then
							found += 1
						end
					end
					tabs[i].setText(string.format("%s\n%d/%d", section.name, found, #cardsOf[i]))
					tabs[i].setStyle(if i == selected then "gold" else "wood")
				end
				local section = sections[selected]
				win.subtitle.Text = if #variants == 0 then NOTHING_IMPORTED else describe(section)
				local shown = pageFor(section)
				for _, page in pages do
					page.scroll.Visible = page == shown
				end
				-- What is on the page has been seen, but its card says New for as long as they look.
				local looked = {}
				for _, card in shown.cards do
					local ref = NewFinds.of(card.info, section.id)
					if ref then
						new[card.info] = true
						table.insert(looked, ref)
					end
					card.set(AnimalIndex.countCard(caught, card.info, section.id), selected, new[card.info] == true)
				end
				NewFinds.seen(looked)
			end

			local n = #sections
			for i, section in sections do
				local button, api = C.button({
					Name = "Section_" .. section.id,
					style = "wood",
					art = true,
					font = Fonts.western,
					textSize = if win.narrow then 14 else 17,
					Size = UDim2.new(1 / n, -gap * (n - 1) / n, 1, 0),
					LayoutOrder = i,
					Parent = row,
					onClick = function()
						table.clear(new)
						selected = i
						lastSection = section.id
						pageFor(section).scroll.CanvasPosition = Vector2.zero
						refresh()
					end,
				})
				tabs[i] = api
				setNew[i] = C.countBadge(button, { Position = UDim2.new(1, -8, 0, 4), textSize = if win.narrow then 14 else 16 })
			end
			local function showNew()
				for i, section in sections do
					setNew[i](NewFinds.count(section.id))
				end
			end
			win.maid:give(NewFinds.Changed:Connect(showNew))
			showNew()
			refresh()
			win.maid:give(State.Changed:Connect(refresh))
			win.maid:give(RunService.Heartbeat:Connect(function()
				fill(pageFor(sections[selected]))
			end))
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
