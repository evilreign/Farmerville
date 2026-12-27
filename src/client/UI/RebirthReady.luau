-- The "Time to rebirth!" screen: what the next rebirth gives, and the way to the rebirth menu.
--   RebirthReady.open()
-- RebirthGuide.luau opens it when a rebirth becomes possible.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Levels = require(Shared.Config.Levels)
local Progression = require(Shared.Config.Progression)
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Art)
local C = require(script.Parent.Components)
local RebirthMenu = require(script.Parent.RebirthMenu)
local Theme = require(script.Parent.Theme)
local Window = require(script.Parent.Window)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local RebirthReady = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local CENTER = Enum.TextXAlignment.Center

local WIDTH, HEIGHT = 780, 430
local EDGE = C.BOARD_EDGE
local TOP, TALL = 72, 250 -- the two papers
local PICTURE = 250 -- how wide the left one is
local ROW, GAP = 44, 6

local function paper(board: Frame, name: string, position: UDim2, size: UDim2): Frame
	local _, body = C.panel({ Name = name, Position = position, Size = size, style = "paper", radius = 8, shadowStrength = 0.8, Parent = board })
	if Art.back(body, UIArt.Kit.Paper, 0.4) then
		(body:FindFirstChildOfClass("UIStroke") :: UIStroke).Enabled = false
	end
	return body
end

local function build(win: any)
	local s = State.current
	local count = s.rebirth.count
	local after = Levels.rebirthPreview(count + 1)
	local board = C.board(win.content, { title = "Time to rebirth!", icon = UIArt.Icons.Rebirth, emoji = "🔄", onClose = win.close, signWidth = 540 })

	local left = paper(board, "Picture", UDim2.fromOffset(EDGE, TOP), UDim2.fromOffset(PICTURE, TALL))
	local farm = UIArt.Icons.RebirthFarm
	C.icon(C.frame({ Name = "Holder", Size = UDim2.new(1, 0, 1, -50), Position = UDim2.fromOffset(0, 8), Parent = left }), if farm.id ~= "" then farm else UIArt.Icons.Rebirth, "🔄", PICTURE / 2, 196)
	C.label({ Name = "Count", Text = "Rebirth " .. (count + 1), FontFace = Fonts.western, TextSize = 24, TextColor3 = Colors.woodText, TextXAlignment = CENTER, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 0, 1, -14), Size = UDim2.new(1, 0, 0, 32), Parent = left })

	local right = paper(board, "Gains", UDim2.fromOffset(EDGE + PICTURE + 14, TOP), UDim2.new(1, -EDGE * 2 - PICTURE - 14, 0, TALL))
	local rows: { { picture: UIArt.Picture, emoji: string, text: string } } = {
		{ picture = UIArt.Icons.Bolt, emoji = "⚡", text = Util.trimNumber(after.trainingMultiplier, 2) .. "x training XP" },
		{ picture = UIArt.Icons.Coins, emoji = "💰", text = Util.trimNumber(after.coinMultiplier, 2) .. "x the coins you earn" },
		{ picture = UIArt.Icons.Trophy, emoji = "🏆", text = string.format("Speed and Strength up to %d", after.limit) },
	}
	local land, barn = Progression.tiersAt(count + 1, s.landTier, s.barnTier)
	local grows = if land > s.landTier and barn > s.barnTier then "More land and a new barn" elseif land > s.landTier then "More land" elseif barn > s.barnTier then "A new barn" else nil
	table.insert(rows, { picture = UIArt.Icons.Farm, emoji = "🏡", text = grows or "Your farm and animals stay" })
	C.label({ Name = "Title", Text = "Start again, stronger", FontFace = Fonts.western, TextSize = 22, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, 9), Size = UDim2.new(1, 0, 0, 30), Parent = right })
	for i, r in rows do
		local row = C.frame({ Name = "Gain" .. i, Position = UDim2.fromOffset(18, 42 + (i - 1) * (ROW + GAP)), Size = UDim2.new(1, -36, 0, ROW), BackgroundTransparency = 0, BackgroundColor3 = Colors.paperInset, Parent = right })
		Theme.corner(row, 8)
		C.icon(row, r.picture, r.emoji, 30, 38)
		C.label({ Name = "Text", Text = r.text, FontFace = Fonts.bodyHeavy, TextSize = 19, TextColor3 = Colors.woodGood, TextWrapped = false, Position = UDim2.fromOffset(60, 0), Size = UDim2.new(1, -66, 1, 0), Parent = row })
	end

	local buttons = C.frame({ Name = "Buttons", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 0, 1, -34), Size = UDim2.new(1, 0, 0, 58), Parent = board })
	Theme.list(buttons, Enum.FillDirection.Horizontal, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	C.button({ Name = "Later", text = "Later", style = "wood", art = true, font = Fonts.western, textSize = 22, Size = UDim2.fromOffset(180, 56), LayoutOrder = 1, Parent = buttons, onClick = win.close })
	C.button({ Name = "Show", text = "Show me", style = "gold", art = true, font = Fonts.western, textSize = 24, Size = UDim2.fromOffset(280, 56), LayoutOrder = 2, Parent = buttons, onClick = RebirthMenu.open })
end

function RebirthReady.open()
	Window.open({ name = "RebirthReady", bare = true, clear = true, width = WIDTH, height = HEIGHT, build = build })
end

return RebirthReady
