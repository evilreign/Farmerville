-- The Admin menu's Spawn page: any animal in any of its looks, ordinary, gold or diamond, at
-- exactly the size you type (server AdminService, AdminSpawnExact). Only for AdminPanel.
--   AdminSpawn.build(page, list, turnTo) -> onShow
--       page      the page's frame, with a vertical list in it
--       list      a second frame like it, for choosing the animal
--       turnTo    turnTo(true) shows the list in place of the page, turnTo(false) the page.
--                 Called again after a search, when the list has another height
--       onShow    call it when the page comes up: nothing is made before the first time
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Notifications = require(script.Parent.Notifications)
local Viewport = require(script.Parent.Viewport)
local Net = require(script.Parent.Parent.Net)

local Shared = ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local FinishLook = require(Shared.FinishLook)
local OpenZones = require(Shared.OpenZones)

local AdminSpawn = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local ROW, GAP = 32, 8
local PREVIEW = 104
local GROUP = "adminSpawn"
local FINISHES = { "Ordinary", "Gold", "Diamond" }
local SIZES = { 1, 2, 4, 6, 10 } -- ordinary, Big, Huge, Gigantic and a very big one
local COUNTS = { 1, 5, 10 }
local STEP = 0.5

-- "2.5", "2,5" or "2.5x" -> 2.5, within what the server takes. Nil for anything else.
function AdminSpawn.readSize(text: string): number?
	local plain = string.gsub(string.gsub(text, ",", "."), "[%sxX]", "")
	local size = if string.match(plain, "^%d*%.?%d*$") then tonumber(plain) else nil
	return size and math.clamp(math.round(size * 100) / 100, 1, AnimalInfo.MAX_SPAWN_SIZE)
end

-- Every species that is imported, by zone, and what isn't in a zone at the end.
local function sections(): { { title: string, species: { string } } }
	local imported: { [string]: boolean } = {}
	for _, model in Animals.list() do
		imported[AnimalInfo.speciesOf(model.Name)] = true
	end
	local out = {}
	for zone, list in Animals.ZONES do
		local here = {}
		for _, species in list do
			if imported[species] then
				table.insert(here, species)
				imported[species] = nil
			end
		end
		if #here > 0 then
			table.insert(out, { title = OpenZones.label(zone), species = here })
		end
	end
	local rest = {}
	for species in imported do
		table.insert(rest, species)
	end
	table.sort(rest)
	if #rest > 0 then
		table.insert(out, { title = "Others", species = rest })
	end
	return out
end

local function variantsOf(species: string): { string }
	local names = {}
	for _, model in Animals.list(species) do
		table.insert(names, model.Name)
	end
	table.sort(names)
	return names
end

local function textBox(parent: Instance, props: { [string]: any }): TextBox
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

function AdminSpawn.build(page: Frame, list: Frame, turnTo: (boolean) -> ()): () -> ()
	local order = 0
	local function line(name: string, height: number): Frame
		order += 1
		return C.frame({ Name = name, Size = UDim2.new(1, 0, 0, height), LayoutOrder = order, Parent = page })
	end
	-- Buttons side by side, as wide as each other. Returns their apis.
	local function choices(name: string, texts: { string }, onClick: (number) -> ()): { any }
		local row = line(name, ROW)
		Theme.list(row, Enum.FillDirection.Horizontal, GAP)
		local apis = {}
		for i, text in texts do
			local _, api = C.button({
				Name = text,
				text = text,
				style = "wood",
				art = true,
				textSize = 15,
				Size = UDim2.new(1 / #texts, -GAP * (#texts - 1) / #texts, 0, ROW),
				LayoutOrder = i,
				Parent = row,
				onClick = function()
					onClick(i)
				end,
			})
			apis[i] = api
		end
		return apis
	end
	-- What is in the middle between two small buttons.
	local function between(name: string, left: string, right: string, onStep: (number) -> ()): (Frame, { any })
		local row = line(name, ROW)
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

	local variants: { string } = {}
	local at, finish, size, count = 1, 1, 1, 1
	local shownModel: string? = nil -- in the preview
	local refresh: () -> ()

	local preview = line("PreviewArea", PREVIEW)
	preview.ClipsDescendants = true
	Theme.corner(preview, Theme.Radius.medium)
	Viewport.backdrop(preview, Colors.leaf)

	local _, animalApi = C.button({
		Name = "Animal",
		text = "",
		style = "wood",
		art = true,
		textSize = 17,
		Size = UDim2.new(1, 0, 0, ROW),
		LayoutOrder = 2,
		Parent = page,
		onClick = function()
			turnTo(true)
		end,
	})
	order = 2

	-- The next look before or after this one. A gold or diamond animal has lost its colour, so
	-- then only one with a body of its own, such as the Bull, looks any different.
	local function nextLook(by: number): number
		for step = 1, #variants - 1 do
			local i = (at - 1 + by * step) % #variants + 1
			if finish == 1 or AnimalInfo.bodyOf(variants[i]) ~= AnimalInfo.bodyOf(variants[at]) then
				return i
			end
		end
		return at
	end
	local lookRow, lookArrows = between("Look", "<", ">", function(by)
		at = nextLook(by)
		refresh()
	end)
	local lookName = C.label({ Name = "LookName", Text = "", FontFace = Fonts.bodyBold, TextScaled = true, TextColor3 = Colors.woodText, TextXAlignment = Enum.TextXAlignment.Center, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 42, 0.5, 0), Size = UDim2.new(1, -84, 0, 18), Parent = lookRow })

	local finishes = choices("Finishes", FINISHES, function(i)
		finish = i
		refresh()
	end)

	local sizeRow = between("Size", "-", "+", function(by)
		size = math.clamp(size + by * STEP, 1, AnimalInfo.MAX_SPAWN_SIZE)
		refresh()
	end)
	local box = textBox(sizeRow, { Name = "SizeBox", Text = "", PlaceholderText = string.format("1 to %d", AnimalInfo.MAX_SPAWN_SIZE), TextXAlignment = Enum.TextXAlignment.Center, Position = UDim2.fromOffset(46, 2), Size = UDim2.new(1, -92, 1, -4) })
	box.FocusLost:Connect(function()
		size = AdminSpawn.readSize(box.Text) or size
		refresh()
	end)
	local sizeTexts, countTexts = {}, {}
	for i, one in SIZES do
		sizeTexts[i] = AnimalInfo.sizeText(one)
	end
	for i, one in COUNTS do
		countTexts[i] = if one == 1 then "Just 1" else tostring(one)
	end
	local sizes = choices("Sizes", sizeTexts, function(i)
		size = SIZES[i]
		refresh()
	end)
	local counts = choices("Counts", countTexts, function(i)
		count = COUNTS[i]
		refresh()
	end)

	local spawnApi: any
	_, spawnApi = C.button({
		Name = "Spawn",
		text = "Spawn",
		style = "gold",
		art = true,
		font = Fonts.western,
		textSize = 19,
		Size = UDim2.new(1, 0, 0, ROW + 6),
		LayoutOrder = order + 1,
		Parent = page,
		onClick = function()
			-- A click here can come before the box has let go of what was typed.
			size = AdminSpawn.readSize(box.Text) or size
			refresh()
			local asked = count
			spawnApi.setBusy(true)
			local result = Net.call("AdminSpawnExact", { variant = variants[at], size = size, finish = if finish > 1 then FINISHES[finish] else nil, count = asked })
			spawnApi.setBusy(false)
			if result.ok then
				local many = if result.count > 1 then result.count .. " x " else ""
				local short = if result.count < asked then string.format(" There was only room for %d.", result.count) else ""
				Notifications.show(string.format("%s%s (%s), %d studs away.%s", many, result.label, AnimalInfo.sizeText(result.size), result.distance, short), "success")
			end
		end,
	})

	function refresh()
		local variant = variants[at]
		if not variant then
			animalApi.setText("No animals imported yet")
			animalApi.setEnabled(false)
			spawnApi.setEnabled(false)
			return
		end
		for i, api in finishes do
			local has = i == 1 or FinishLook.has(variant, FINISHES[i])
			if not has and finish == i then
				finish = 1
			end
			api.setEnabled(has)
		end
		local finishId = if finish > 1 then FINISHES[finish] else nil
		for i, api in finishes do
			api.setStyle(if i == finish then "gold" else "wood")
		end
		for i, api in sizes do
			api.setStyle(if SIZES[i] == size then "gold" else "wood")
		end
		for i, api in counts do
			api.setStyle(if COUNTS[i] == count then "gold" else "wood")
		end
		for _, arrow in lookArrows do
			arrow.setEnabled(nextLook(1) ~= at)
		end
		animalApi.setText(AnimalInfo.speciesName(AnimalInfo.speciesOf(variant)) .. " (change)")
		lookName.Text = AnimalInfo.label(variant, nil, finishId)
		box.Text = AnimalInfo.sizeText(size)

		local wanted = variant .. (finishId or "")
		if wanted ~= shownModel then
			shownModel = wanted
			local old = preview:FindFirstChildOfClass("ViewportFrame")
			if old then
				old:Destroy()
			end
			Viewport.create(preview, function()
				return Animals.build(variant, nil, finishId)
			end, { group = GROUP, ZIndex = 2, yaw = 55, pitch = 12 })
			Viewport.setGroupActive(GROUP, true)
		end
	end

	local function choose(species: string)
		variants, at = variantsOf(species), 1
		refresh()
	end

	-- The list of animals
	local listed = false
	local function fillList()
		listed = true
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
		local search = textBox(top, { Name = "Search", Text = "", PlaceholderText = "Search...", TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(46, 2), Size = UDim2.new(1, -48, 1, -4) })
		Theme.padding(search, 0, 10, 0, 10)
		local none = C.label({ Name = "None", Text = "No animal with that name.", FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodText, TextXAlignment = Enum.TextXAlignment.Center, Visible = false, Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = 2, Parent = list })
		local groups: { { title: GuiObject, rows: { { button: GuiObject, words: string } } } } = {}
		local place = 2
		for _, section in sections() do
			place += 1
			local group = {
				title = C.label({ Name = "Zone", Text = section.title, FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodText, Size = UDim2.new(1, 0, 0, 24), LayoutOrder = place, Parent = list }),
				rows = {},
			}
			for _, species in section.species do
				place += 1
				-- "silver" finds the Red Fox too, by the names of its looks.
				local words = { AnimalInfo.speciesName(species) }
				for _, variant in variantsOf(species) do
					table.insert(words, AnimalInfo.label(variant))
				end
				local button = C.button({
					Name = "Pick_" .. species,
					text = AnimalInfo.speciesName(species),
					style = "wood",
					art = true,
					textSize = 16,
					Size = UDim2.new(1, 0, 0, ROW),
					LayoutOrder = place,
					Parent = list,
					onClick = function()
						choose(species)
						turnTo(false)
					end,
				})
				table.insert(group.rows, { button = button, words = string.lower(table.concat(words, "\n")) })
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
			none.Visible = not any
			if list.Visible then
				turnTo(true)
			end
		end)
	end

	return function()
		if #variants == 0 then
			local first = sections()[1]
			if first then
				choose(first.species[1])
			else
				refresh()
			end
		end
		if not listed and #variants > 0 then
			fillList()
		end
	end
end

return AdminSpawn
