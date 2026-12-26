-- The rebirth menu (the Rebirth side button or U): what the next rebirth gives for good,
-- what starts over, how far Speed and Strength are, and the button.
--   RebirthMenu.open()
--   RebirthMenu.toggle()
--
-- The rules and numbers are in Shared/Config/Levels.luau; coins after a rebirth in
-- Progression.REBIRTH_COINS.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Levels = require(Shared.Config.Levels)
local Progression = require(Shared.Config.Progression)

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local RebirthMenu = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local CENTER = Enum.TextXAlignment.Center

local WINDOW_NAME = "Rebirth"
local WIDTH, HEIGHT = 900, 560 -- as tall as a phone has room for
local EDGE = 24
local POSTER_WIDTH = 500
local TOP, CARDS_HEIGHT = 76, 268

local function times(n: number): string
	return Util.trimNumber(n, 2) .. "x"
end

local function paper(parent: Instance, name: string, position: UDim2, size: UDim2): Frame
	local _, body = C.panel({ Name = name, Position = position, Size = size, style = "paper", radius = 8, shadowStrength = 0.8, Parent = parent })
	return body
end

-- The hanging sign with the title, and the number of rebirths under it.
local function sign(board: Frame): TextLabel
	local plate = C.frame({ Name = "Sign", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, -20), Size = UDim2.fromOffset(330, 62), ZIndex = 4, Parent = board })
	Theme.shadow(plate, 14, 1, 5)
	local wood = C.frame({ Name = "Wood", Size = UDim2.fromScale(1, 1), Parent = plate })
	Theme.woodSign(wood, 14)
	for _, x in { 0, 1 } do
		local nail = C.frame({
			Name = "Nail",
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.new(x, if x == 0 then 16 else -16, 0.5, 0),
			Size = UDim2.fromOffset(9, 9),
			BackgroundTransparency = 0,
			BackgroundColor3 = Colors.woodEdge,
			Parent = wood,
		})
		Theme.corner(nail, Theme.Radius.pill)
	end
	C.label({ Name = "Title", Text = "🔄  REBIRTH", FontFace = Fonts.western, TextSize = 36, TextColor3 = Colors.woodText, TextXAlignment = CENTER, TextWrapped = false, Size = UDim2.fromScale(1, 1), Parent = wood })
	return C.label({ Name = "Count", FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodText, TextXAlignment = CENTER, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 46), Size = UDim2.fromOffset(330, 24), Parent = board })
end

-- One thing a rebirth raises: "1x > 1.8x". Returns what sets the two numbers.
local function gainRow(poster: Frame, order: number, icon: string, name: string): (string, string) -> ()
	local row = C.frame({ Name = name, Position = UDim2.fromOffset(18, 50 + (order - 1) * 70), Size = UDim2.new(1, -36, 0, 62), BackgroundTransparency = 0, BackgroundColor3 = Colors.paperInset, Parent = poster })
	Theme.corner(row, 8)
	C.label({ Name = "Icon", Text = icon, TextSize = 34, TextXAlignment = CENTER, Position = UDim2.fromOffset(8, 0), Size = UDim2.new(0, 50, 1, 0), Parent = row })
	C.label({ Name = "Name", Text = name, FontFace = Fonts.western, TextSize = 19, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(66, 0), Size = UDim2.new(1, -310, 1, 0), Parent = row })
	local now = C.label({ Name = "Now", FontFace = Fonts.numberHeavy, TextSize = 24, TextColor3 = Colors.woodTextDim, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -168, 0, 0), Size = UDim2.new(0, 84, 1, 0), Parent = row })
	C.label({ Name = "Arrow", Text = "→", FontFace = Fonts.bodyHeavy, TextSize = 28, TextColor3 = Colors.woodTextDim, TextXAlignment = CENTER, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -128, 0, 0), Size = UDim2.new(0, 36, 1, 0), Parent = row })
	local after = C.label({ Name = "After", FontFace = Fonts.numberHeavy, TextSize = 34, TextColor3 = Colors.woodGood, TextWrapped = false, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -4, 0, 0), Size = UDim2.new(0, 120, 1, 0), Parent = row })
	return function(before: string, next_: string)
		now.Text = before
		after.Text = next_
	end
end

-- A card with a title and a few lines.
local function listCard(board: Frame, title: string, color: Color3, y: number, height: number): (lines: { string }) -> ()
	local body = paper(board, title, UDim2.fromOffset(EDGE + POSTER_WIDTH + 14, y), UDim2.new(1, -EDGE * 2 - POSTER_WIDTH - 14, 0, height))
	C.label({ Name = "Title", Text = title, FontFace = Fonts.western, TextSize = 20, TextColor3 = color, Position = UDim2.fromOffset(16, 10), Size = UDim2.new(1, -32, 0, 26), Parent = body })
	local list = C.label({ Name = "List", FontFace = Fonts.bodyBold, TextSize = 17, TextColor3 = Colors.woodText, LineHeight = 1.1, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(16, 40), Size = UDim2.new(1, -28, 1, -46), Parent = body })
	return function(lines)
		list.Text = "• " .. table.concat(lines, "\n• ")
	end
end

-- How far a stat is on the way to the limit.
local function goalBar(board: Frame, stat: Levels.Stat, icon: string, color: Color3, x: UDim): (level: number, limit: number) -> ()
	local body = C.frame({ Name = stat, Position = UDim2.new(x, UDim.new(0, TOP + CARDS_HEIGHT + 12)), Size = UDim2.new(0.5, -EDGE - 7, 0, 66), Parent = board })
	Theme.paper(body, 8)
	C.label({ Name = "Icon", Text = icon, TextSize = 28, TextXAlignment = CENTER, Position = UDim2.fromOffset(8, 0), Size = UDim2.new(0, 40, 1, 0), Parent = body })
	C.label({ Name = "Name", Text = Levels.NAMES[stat], FontFace = Fonts.western, TextSize = 18, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(56, 6), Size = UDim2.fromOffset(120, 26), Parent = body })
	local count = C.label({ Name = "Count", FontFace = Fonts.bodyHeavy, TextSize = 17, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, Position = UDim2.fromOffset(176, 6), Size = UDim2.new(1, -192, 0, 26), Parent = body })
	local track = C.frame({ Name = "Track", Position = UDim2.fromOffset(56, 36), Size = UDim2.new(1, -72, 0, 16), BackgroundTransparency = 0, BackgroundColor3 = Colors.woodGroove, Parent = body })
	Theme.corner(track, Theme.Radius.pill)
	Theme.stroke(track, Colors.woodEdge, 2, 0)
	local fill = C.frame({ Name = "Fill", BackgroundTransparency = 0, Parent = track })
	Theme.corner(fill, Theme.Radius.pill)
	return function(level, limit)
		local done = level >= limit
		fill.Size = UDim2.fromScale(math.clamp(level / limit, 0, 1), 1)
		fill.BackgroundColor3 = if done then Colors.leaf else color
		count.Text = if done then string.format("Level %d, ready!", level) else string.format("Level %d of %d", level, limit)
		count.TextColor3 = if done then Colors.woodGood else Colors.woodText
	end
end

local function build(win: any)
	local board = C.frame({ Name = "Board", Size = UDim2.fromScale(1, 1), Parent = win.content })
	Theme.woodWall(board, Theme.Radius.large)
	local close = C.closeButton(board, win.close, true)
	close.AnchorPoint = Vector2.new(1, 0)
	close.Position = UDim2.new(1, -18, 0, 16)
	close.ZIndex = 5
	local countText = sign(board)

	local poster = paper(board, "Poster", UDim2.fromOffset(EDGE, TOP), UDim2.fromOffset(POSTER_WIDTH, CARDS_HEIGHT))
	C.label({ Name = "Title", Text = "YOURS FOR GOOD", FontFace = Fonts.western, TextSize = 26, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, 9), Size = UDim2.new(1, 0, 0, 34), Parent = poster })
	local setTraining = gainRow(poster, 1, "⚡", "Training XP")
	local setCoins = gainRow(poster, 2, "💰", "Coins you earn")
	local setLimit = gainRow(poster, 3, "🏆", "Highest Speed and Strength")

	local setLost = listCard(board, "You start over with", Colors.coralDeep, TOP, 114)
	local setKept = listCard(board, "You keep", Colors.leafDeep, TOP + 126, CARDS_HEIGHT - 126)

	local setSpeed = goalBar(board, "speed", "👟", Colors.sky, UDim.new(0, EDGE))
	local setStrength = goalBar(board, "strength", "💪", Colors.coral, UDim.new(0.5, 7))

	local status = C.label({ Name = "Status", FontFace = Fonts.western, TextSize = 18, TextXAlignment = CENTER, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, EDGE, 1, -84), Size = UDim2.new(1, -EDGE * 2, 0, 38), Parent = board })

	local confirming, sending = false, false
	local refresh: () -> ()
	local row = C.frame({ Name = "Buttons", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 0, 1, -18), Size = UDim2.new(1, 0, 0, 62), Parent = board })
	Theme.list(row, Enum.FillDirection.Horizontal, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local cancelButton = C.button({
		Name = "Cancel",
		text = "Not yet",
		style = "wood",
		font = Fonts.western,
		textSize = 22,
		Size = UDim2.fromOffset(190, 58),
		LayoutOrder = 1,
		Parent = row,
		onClick = function()
			confirming = false
			refresh()
		end,
	})
	local _, go = C.button({
		Name = "Rebirth",
		style = "gold",
		font = Fonts.western,
		textSize = 26,
		Size = UDim2.fromOffset(320, 58),
		LayoutOrder = 2,
		Parent = row,
		onClick = function()
			if sending or not State.current.rebirth.ready then
				return
			end
			if not confirming then
				confirming = true
				refresh()
				return
			end
			sending = true
			refresh()
			local result = Net.call("Rebirth", { confirmed = true })
			sending, confirming = false, false
			if win.closed then
				return
			end
			if result.ok then
				win.close() -- LevelUp.luau plays the celebration
			else
				refresh()
			end
		end,
	})

	function refresh()
		local s = State.current
		local rebirths = s.rebirth.count
		local now, after = Levels.rebirthPreview(rebirths), Levels.rebirthPreview(rebirths + 1)
		countText.Text = if rebirths == 0 then "Your first one" elseif rebirths == 1 then "★ 1 rebirth so far" else string.format("★ %d rebirths so far", rebirths)
		setTraining(times(now.trainingMultiplier), times(after.trainingMultiplier))
		setCoins(times(now.coinMultiplier), times(after.coinMultiplier))
		setLimit(tostring(now.limit), tostring(after.limit))

		local reset = Progression.REBIRTH_COINS
		local lost = { "Speed and Strength at level 1", "Your first running speed" }
		local kept = { "Your land, barn and buildings", string.format("Your animals (%d), bag and tickets", #s.animals), "Every upgrade you bought" }
		if reset then
			table.insert(lost, string.format("%s coins", Util.commas(reset)))
		else
			table.insert(kept, 1, "Your coins")
		end
		setLost(lost)
		setKept(kept)
		setSpeed(s.levels.speed.level, now.limit)
		setStrength(s.levels.strength.level, now.limit)

		if not s.rebirth.ready then
			confirming = false
		end
		status.TextColor3 = if confirming then Colors.woodBad else Colors.woodText
		status.Text = if confirming
			then "This can't be undone. Are you sure?"
			elseif not s.rebirth.ready then s.rebirth.reason or "You can't rebirth yet."
			elseif reset and s.coins > reset then "You're ready! Spend your coins first: whatever you buy, you keep."
			else "You're ready to start again, stronger."
		cancelButton.Visible = confirming and not sending
		go.setText(if sending then "Starting over..." elseif confirming then "Yes, rebirth" else "Rebirth")
		go.setStyle(if confirming then "danger" else "gold")
		go.setEnabled(s.rebirth.ready and not sending)
	end
	refresh()
	win.maid:give(State.Changed:Connect(refresh))
end

function RebirthMenu.open()
	Window.open({ name = WINDOW_NAME, bare = true, width = WIDTH, height = HEIGHT, build = build })
end

function RebirthMenu.toggle()
	if Window.current and Window.current.name == WINDOW_NAME then
		Window.close()
	else
		RebirthMenu.open()
	end
end

return RebirthMenu
