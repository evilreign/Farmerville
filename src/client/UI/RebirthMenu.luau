-- The rebirth menu (the Rebirth side button or U): what the next rebirth gives for good,
-- what starts over, how far Speed and Strength are, and the button.
--   RebirthMenu.open()
--   RebirthMenu.toggle()
--
-- The rules and numbers are in Shared/Config/Levels.luau, and the land and barn of each
-- rebirth in Progression.luau. Where everything goes is in RebirthLayout.luau.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Levels = require(Shared.Config.Levels)
local Progression = require(Shared.Config.Progression)
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Art)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local RebirthLayout = require(script.Parent.RebirthLayout)
local Window = require(script.Parent.Window)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local RebirthMenu = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local CENTER = Enum.TextXAlignment.Center

local WINDOW_NAME = "Rebirth"

type Look = RebirthLayout.Look
type Box = RebirthLayout.Box

local function times(n: number): string
	return Util.trimNumber(n, 2) .. "x"
end

local function paperArt(frame: Frame)
	if Art.back(frame, UIArt.Kit.Paper, 0.4) then
		(frame:FindFirstChildOfClass("UIStroke") :: UIStroke).Enabled = false
	end
end

local function paper(parent: Instance, name: string, box: Box): Frame
	local _, body = C.panel({ Name = name, Position = UDim2.fromOffset(box.x, box.y), Size = UDim2.fromOffset(box.w, box.h), style = "paper", radius = 8, shadowStrength = 0.8, Parent = parent })
	paperArt(body)
	return body
end

-- A row with a picture and a name, `right` pixels of it left free for what it raises.
local function posterRow(poster: Frame, look: Look, order: number, picture: UIArt.Picture, emoji: string, name: string, right: number): Frame
	local row = C.frame({ Name = name, Position = UDim2.fromOffset(18, look.rowTop + (order - 1) * look.rowStep), Size = UDim2.new(1, -36, 0, look.rowHeight), BackgroundTransparency = 0, BackgroundColor3 = Colors.paperInset, Parent = poster })
	Theme.corner(row, 8)
	C.icon(row, picture, emoji, 34, look.rowHeight - 8)
	C.label({ Name = "Name", Text = name, FontFace = Fonts.western, TextSize = if look.rowHeight < 60 then 18 else 19, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(66, 0), Size = UDim2.new(1, -66 - right, 1, 0), Parent = row })
	return row
end

-- One thing a rebirth raises: "1x > 1.8x". Returns what sets the two numbers.
local function gainRow(poster: Frame, look: Look, order: number, picture: UIArt.Picture, emoji: string, name: string): (string, string) -> ()
	local row = posterRow(poster, look, order, picture, emoji, name, 244)
	local now = C.label({ Name = "Now", FontFace = Fonts.numberHeavy, TextSize = 24, TextColor3 = Colors.woodTextDim, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -168, 0, 0), Size = UDim2.new(0, 84, 1, 0), Parent = row })
	C.label({ Name = "Arrow", Text = "→", FontFace = Fonts.bodyHeavy, TextSize = 28, TextColor3 = Colors.woodTextDim, TextXAlignment = CENTER, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -128, 0, 0), Size = UDim2.new(0, 36, 1, 0), Parent = row })
	local after = C.label({ Name = "After", FontFace = Fonts.numberHeavy, TextSize = 34, TextColor3 = Colors.woodGood, TextWrapped = false, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -4, 0, 0), Size = UDim2.new(0, 120, 1, 0), Parent = row })
	return function(before: string, next_: string)
		now.Text = before
		after.Text = next_
	end
end

-- The farm a rebirth gives: the land on one line, the barn under it.
local function farmRow(poster: Frame, look: Look, order: number): (land: string, barn: string) -> ()
	local row = posterRow(poster, look, order, UIArt.Icons.Farm, "🏡", "Your farm", 284)
	local function line(name: string, y: number): TextLabel
		return C.label({ Name = name, FontFace = Fonts.bodyHeavy, TextSize = 17, TextColor3 = Colors.woodGood, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -12, 0, y), Size = UDim2.fromOffset(270, 20), Parent = row })
	end
	local landText, barnText = line("Land", look.rowHeight / 2 - 20), line("Barn", look.rowHeight / 2)
	return function(land, barn)
		landText.Text = land
		barnText.Text = barn
	end
end

-- A card with a title and a few lines.
local function listCard(board: Frame, look: Look, title: string, color: Color3, box: Box): (lines: { string }) -> ()
	local body = paper(board, title, box)
	local y = look.listTop
	C.label({ Name = "Title", Text = title, FontFace = Fonts.western, TextSize = 20, TextColor3 = color, Position = UDim2.fromOffset(28, y), Size = UDim2.new(1, -56, 0, 26), Parent = body })
	local list = C.label({ Name = "List", FontFace = Fonts.bodyBold, TextSize = 17, TextColor3 = Colors.woodText, LineHeight = 1.1, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(28, y + look.listLines), Size = UDim2.new(1, -36, 1, -y - look.listLines - 2), Parent = body })
	return function(lines)
		list.Text = "• " .. table.concat(lines, "\n• ")
	end
end

-- How far a stat is on the way to the level a rebirth needs.
local function goalBar(board: Frame, look: Look, stat: Levels.Stat, picture: UIArt.Picture, emoji: string, color: Color3, box: Box): (level: number, needed: number) -> ()
	local body = C.frame({ Name = stat, Position = UDim2.fromOffset(box.x, box.y), Size = UDim2.fromOffset(box.w, box.h), Parent = board })
	Theme.paper(body, 8)
	paperArt(body)
	C.icon(body, picture, emoji, 42, math.min(50, box.h - 6))
	C.label({ Name = "Name", Text = Levels.NAMES[stat], FontFace = Fonts.western, TextSize = 18, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(76, look.barText), Size = UDim2.fromOffset(110, 26), Parent = body })
	local count = C.label({ Name = "Count", FontFace = Fonts.bodyHeavy, TextSize = 17, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, Position = UDim2.fromOffset(186, look.barText), Size = UDim2.new(1, -212, 0, 26), Parent = body })
	local track = C.frame({ Name = "Track", Position = UDim2.fromOffset(76, look.barTrack), Size = UDim2.new(1, -102, 0, look.barThick), BackgroundTransparency = 0, BackgroundColor3 = Colors.woodGroove, Parent = body })
	Theme.corner(track, Theme.Radius.pill)
	Theme.stroke(track, Colors.woodEdge, 2, 0)
	local fill = C.frame({ Name = "Fill", BackgroundTransparency = 0, Parent = track })
	Theme.corner(fill, Theme.Radius.pill)
	return function(level, needed)
		local done = level >= needed
		fill.Size = UDim2.fromScale(math.clamp(level / needed, 0, 1), 1)
		fill.BackgroundColor3 = if done then Colors.leaf else color
		count.Text = if done then string.format("Level %d, ready!", level) else string.format("Level %d of %d", level, needed)
		count.TextColor3 = if done then Colors.woodGood else Colors.woodText
	end
end

local function build(win: any, look: Look)
	local canvas = C.frame({ Name = "Canvas", Size = UDim2.fromScale(1 / look.scale, 1 / look.scale), Parent = win.content })
	local scale = Instance.new("UIScale")
	scale.Scale = look.scale
	scale.Parent = canvas
	local board, countText = C.board(canvas, { title = "Rebirth", icon = UIArt.Icons.Rebirth, emoji = "🔄", onClose = win.close })

	local poster = paper(board, "Poster", look.poster)
	C.label({ Name = "Title", Text = "YOURS FOR GOOD", FontFace = Fonts.western, TextSize = 26, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, look.posterTitle), Size = UDim2.new(1, 0, 0, 34), Parent = poster })
	local setTraining = gainRow(poster, look, 1, UIArt.Icons.Bolt, "⚡", "Training XP")
	local setCoins = gainRow(poster, look, 2, UIArt.Icons.Coins, "💰", "Coins you earn")
	local setLimit = gainRow(poster, look, 3, UIArt.Icons.Trophy, "🏆", "Highest Speed and Strength")
	local setFarm = if Progression.BY_REBIRTH then farmRow(poster, look, 4) else nil

	local setLost = listCard(board, look, "You start over with", Colors.coralDeep, look.lost)
	local setKept = listCard(board, look, "You keep", Colors.leafDeep, look.kept)

	local setSpeed = goalBar(board, look, "speed", UIArt.Icons.Boot, "👟", Colors.sky, look.speed)
	local setStrength = goalBar(board, look, "strength", UIArt.Icons.Dumbbell, "💪", Colors.coral, look.strength)

	local statusRow = C.frame({ Name = "StatusRow", Position = UDim2.fromOffset(look.status.x, look.status.y), Size = UDim2.fromOffset(look.status.w, look.status.h), Parent = board })
	if look.statusPaper then
		Theme.paper(statusRow, 8)
		paperArt(statusRow)
	end
	local status = C.label({ Name = "Status", FontFace = Fonts.western, TextSize = 18, TextXAlignment = CENTER, Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = statusRow })

	local confirming, sending = false, false
	local refresh: () -> ()
	local row = C.frame({ Name = "Buttons", Position = UDim2.fromOffset(look.buttons.x, look.buttons.y), Size = UDim2.fromOffset(look.buttons.w, look.buttons.h), Parent = board })
	Theme.list(row, Enum.FillDirection.Horizontal, 14, look.buttonsAt, Enum.VerticalAlignment.Center)
	local cancelButton = C.button({
		Name = "Cancel",
		text = "Not yet",
		style = "wood",
		art = true,
		font = Fonts.western,
		textSize = 22,
		Size = UDim2.fromOffset(look.cancelWidth, look.buttonHeight),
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
		art = true,
		font = Fonts.western,
		textSize = 26,
		Size = UDim2.fromOffset(look.goWidth, look.buttonHeight),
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
		if setFarm then
			local landTier, barnTier = Progression.tiersAt(rebirths + 1, s.landTier, s.barnTier)
			local size, nextSize = Progression.LAND_TIERS[s.landTier].size, Progression.LAND_TIERS[landTier].size
			local barn = Progression.BARN_TIERS[barnTier].name
			setFarm(
				if landTier > s.landTier then string.format("%s → %s land", string.gsub(Util.feet(size, size), " Ft$", ""), Util.feet(nextSize, nextSize)) else Util.feet(size, size) .. " land, as now",
				if barnTier > s.barnTier then "New barn: " .. barn else barn .. ", as now"
			)
		end

		setLost({ "Speed and Strength at level 1", "Your first running speed" })
		setKept({ "All your coins", "Your land, barn and buildings", string.format("Your animals (%d), bag and tickets", #s.animals), "Every upgrade you bought" })
		setSpeed(s.levels.speed.level, now.limit)
		setStrength(s.levels.strength.level, now.limit)

		if not s.rebirth.ready then
			confirming = false
		end
		status.TextColor3 = if confirming then Colors.woodBad else Colors.woodText
		status.Text = if confirming
			then "This can't be undone. Are you sure?"
			elseif not s.rebirth.ready then s.rebirth.reason or "You can't rebirth yet."
			else "You're ready to start again, stronger."
		cancelButton.Visible = confirming and not sending
		statusRow.Size = UDim2.fromOffset(if cancelButton.Visible then look.statusAsking else look.status.w, look.status.h)
		go.setText(if sending then "Starting over..." elseif confirming then "Yes, rebirth" else "Rebirth")
		go.setStyle(if confirming then "danger" else "gold")
		go.setEnabled(s.rebirth.ready and not sending)
	end
	refresh()
	win.maid:give(State.Changed:Connect(refresh))
	-- A phone turned over needs the other layout.
	win.maid:give(win.holder.Parent:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		local room = Window.room()
		local other = RebirthLayout.of(room.X, room.Y)
		if not win.closed and not sending and (other.name ~= look.name or other.height ~= look.height or other.width ~= look.width) then
			RebirthMenu.open()
		end
	end))
end

function RebirthMenu.open()
	local room = Window.room()
	local look = RebirthLayout.of(room.X, room.Y)
	Window.open({
		name = WINDOW_NAME,
		bare = true,
		clear = true,
		width = look.width,
		height = look.height,
		build = function(win)
			build(win, look)
		end,
	})
end

function RebirthMenu.toggle()
	if Window.current and Window.current.name == WINDOW_NAME then
		Window.close()
	else
		RebirthMenu.open()
	end
end

return RebirthMenu
