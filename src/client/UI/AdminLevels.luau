-- The Admin menu's Levels page: your own Speed and Strength, or anybody else's, set to any level up
-- to the limit of their rebirths. Players in this server are in the list, and anyone else who has
-- played can be found by username (server AdminLevels, AdminFindLevels and AdminSetLevels). Only for AdminPanel.
--   AdminLevels.build(page, editor, turnTo, changed) -> onShow
--       page       whose levels: the players here and a box for a username
--       editor     a second frame like it, with the levels of the one that was chosen
--       turnTo     turnTo(true) shows the editor in place of the page
--       changed()  the page has another height
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local AreYouSure = require(script.Parent.AreYouSure)
local C = require(script.Parent.Components)
local Notifications = require(script.Parent.Notifications)
local Parts = require(script.Parent.AdminParts)
local Theme = require(script.Parent.Theme)
local Context = require(script.Parent.Parent.Context)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Levels = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Levels"))

local AdminLevels = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local ROW = Parts.ROW
local WHERE = {
	here = "In this server",
	elsewhere = "In another server. Changes in a moment",
	away = "Offline. Changes before they join again",
}

local function rebirths(count: number): string
	return if count == 1 then "1 rebirth" else count .. " rebirths"
end

local function title(parent: Frame, order: number, name: string, text: string): TextLabel
	return C.label({ Name = name, Text = text, FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodText, Size = UDim2.new(1, 0, 0, 26), LayoutOrder = order, Parent = parent })
end

function AdminLevels.build(page: Frame, editor: Frame, turnTo: (boolean) -> (), changed: () -> ()): () -> ()
	local me = Context.player

	-- The levels of the one that was chosen
	local chosen: any = nil -- what AdminFindLevels answered
	local wanted: { [string]: number } = {}
	local busy = false
	local card = Parts.line(editor, 1, "Who", Parts.PERSON)
	local info = C.label({ Name = "Info", Text = "", FontFace = Fonts.bodyBold, TextSize = 15, TextColor3 = Colors.woodText, TextWrapped = true, TextXAlignment = Enum.TextXAlignment.Center, Size = UDim2.new(1, 0, 0, 40), LayoutOrder = 2, Parent = editor })
	local boxes: { [string]: TextBox } = {}
	local names: { [string]: TextLabel } = {}
	local _, setApi: any = nil, nil

	local function show()
		for _, stat in Levels.STATS do
			boxes[stat].Text = Util.commas(wanted[stat])
			names[stat].Text = string.format("%s (now %s)", Levels.NAMES[stat], Util.commas(chosen[stat]))
		end
	end
	-- What is typed counts when it is a number. Too high: the limit, and it says why.
	local function read()
		for _, stat in Levels.STATS do
			local typed = Util.parseNumber(boxes[stat].Text)
			if typed and typed > chosen.limit then
				Notifications.show(string.format("%s is the highest level with %s.", Util.commas(chosen.limit), rebirths(chosen.rebirths)), "error")
			end
			wanted[stat] = if typed then math.clamp(math.floor(typed), 1, chosen.limit) else wanted[stat]
		end
		show()
	end
	for i, stat in Levels.STATS do
		names[stat] = title(editor, i * 2 + 1, "Title_" .. stat, "")
		local line = Parts.between(editor, i * 2 + 2, "Level_" .. stat, "-", "+", function(by)
			read()
			wanted[stat] = math.clamp(wanted[stat] + by, 1, chosen.limit)
			show()
		end)
		boxes[stat] = Parts.textBox(line, { Name = "Box", Text = "", PlaceholderText = "Level", TextXAlignment = Enum.TextXAlignment.Center, Position = UDim2.fromOffset(46, 2), Size = UDim2.new(1, -92, 1, -4) })
		boxes[stat].FocusLost:Connect(function()
			if chosen then
				read()
			end
		end)
	end

	local function choose(found: any)
		chosen = found
		for _, stat in Levels.STATS do
			wanted[stat] = found[stat]
		end
		card:ClearAllChildren()
		local who = Parts.person(card, "Person", { UserId = found.userId, DisplayName = found.displayName, Name = found.name }, function() end)
		who.Active, who.Selectable = false, false
		info.Text = string.format("%s.\nWith %s, levels go up to %s.", if found.userId == me.UserId then "You" else (WHERE :: any)[found.where], rebirths(found.rebirths), Util.commas(found.limit))
		show()
		turnTo(true)
	end

	local function send()
		if busy then
			return
		end
		busy = true
		setApi.setBusy(true)
		local to = chosen
		local result = Net.call("AdminSetLevels", { userId = to.userId, speed = wanted.speed, strength = wanted.strength })
		setApi.setBusy(false)
		busy = false
		if result.ok then
			to.speed, to.strength = result.speed, result.strength
			local text = string.format("%s: Speed %s, Strength %s.", if to.userId == me.UserId then "You" else to.displayName, Util.commas(result.speed), Util.commas(result.strength))
			Notifications.show(if result.where == "elsewhere" then text .. " It changes in their server in a moment." else text, "success")
			if chosen == to then
				show()
			end
		end
	end
	C.button({
		Name = "Max",
		text = "Both to the limit",
		style = "wood",
		art = true,
		textSize = 16,
		Size = UDim2.new(1, 0, 0, ROW),
		LayoutOrder = 7,
		Parent = editor,
		onClick = function()
			for _, stat in Levels.STATS do
				wanted[stat] = chosen.limit
			end
			show()
		end,
	})
	_, setApi = C.button({
		Name = "Set",
		text = "Set levels",
		style = "gold",
		art = true,
		font = Fonts.western,
		textSize = 19,
		Size = UDim2.new(1, 0, 0, ROW + 6),
		LayoutOrder = 8,
		Parent = editor,
		onClick = function()
			read() -- a click here can come before the box has let go of what was typed
			if chosen.userId == me.UserId then
				send()
				return
			end
			AreYouSure.ask({
				name = "SetLevels",
				subtitle = "Change @" .. chosen.name .. "'s levels",
				warning = string.format("Speed %s and Strength %s.", Util.commas(wanted.speed), Util.commas(wanted.strength)),
				detail = string.format("They have Speed %s and Strength %s now.", Util.commas(chosen.speed), Util.commas(chosen.strength)),
				last = "XP towards their next level starts again.",
				noText = "Cancel",
				yesText = "Set levels",
				yes = send,
			})
		end,
	})

	-- Whose
	title(page, 1, "Title", "Whose levels?")
	local looking = false
	local findApi: any
	local function look(payload: any)
		if looking then
			return
		end
		looking = true
		findApi.setBusy(true)
		local found = Net.call("AdminFindLevels", payload)
		findApi.setBusy(false)
		looking = false
		if found.ok and page.Visible then -- they may have gone to another page meanwhile
			choose(found)
		end
	end
	local people = C.frame({ Name = "People", Size = UDim2.new(1, 0, 0, 0), LayoutOrder = 2, Parent = page })
	Theme.list(people, Enum.FillDirection.Vertical, 4)
	title(page, 3, "OthersTitle", "Somebody who isn't here")
	local nameRow = Parts.line(page, 4, "NameRow", ROW)
	local nameBox = Parts.textBox(nameRow, { Name = "NameBox", Text = "", PlaceholderText = "Their username", TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(2, 2), Size = UDim2.new(1, -92, 1, -4) })
	Theme.padding(nameBox, 0, 10, 0, 10)
	local function find()
		if string.find(nameBox.Text, "%S") then
			look({ name = string.sub(nameBox.Text, 1, 64) })
		else
			Notifications.show("Type their username first.", "error")
		end
	end
	_, findApi = C.button({
		Name = "Find",
		text = "Find",
		style = "wood",
		art = true,
		textSize = 16,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromOffset(82, ROW),
		Parent = nameRow,
		onClick = find,
	})
	nameBox.FocusLost:Connect(function(enter)
		if enter then
			find()
		end
	end)
	local upApi: any
	_, upApi = C.button({
		Name = "LevelUp",
		text = "One level up for me",
		style = "wood",
		art = true,
		textSize = 16,
		Size = UDim2.new(1, 0, 0, ROW),
		LayoutOrder = 5,
		Parent = page,
		onClick = function()
			upApi.setBusy(true)
			local result = Net.call("AdminLevelUp", {})
			upApi.setBusy(false)
			if result.ok then
				Notifications.show(string.format("Speed %d, Strength %d", result.speed, result.strength), "success")
			end
		end,
	})

	local rows: { [any]: GuiObject } = {}
	local function refresh(leaving: any?)
		local here: { any } = {}
		for _, other: any in Players:GetPlayers() do
			if other ~= me and other ~= leaving then
				table.insert(here, other)
			end
		end
		table.sort(here, function(a, b)
			return string.lower(a.DisplayName) < string.lower(b.DisplayName)
		end)
		table.insert(here, 1, me)
		local keep: { [any]: boolean } = {}
		for i, other in here do
			keep[other] = true
			rows[other] = rows[other]
				or Parts.person(people, "Level_" .. other.Name, { UserId = other.UserId, Name = other.Name, DisplayName = if other == me then "Me" else other.DisplayName }, function()
					look({ userId = other.UserId })
				end)
			rows[other].LayoutOrder = i
		end
		for other, button in table.clone(rows) do
			if not keep[other] then
				rows[other] = nil
				button:Destroy()
			end
		end
		people.Size = UDim2.new(1, 0, 0, #here * (Parts.PERSON + 4) - 4)
		changed()
	end
	Players.PlayerAdded:Connect(function()
		refresh()
	end)
	Players.PlayerRemoving:Connect(function(other)
		refresh(other) -- still among GetPlayers while it leaves
	end)
	refresh()
	return function()
		refresh()
	end
end

return AdminLevels
