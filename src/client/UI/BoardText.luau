-- What is written on the global leaderboards beside the spawn: the ten best, and under the
-- line your own place and score, which goes up as you play.
--   BoardText.start()   once
--
-- The server hangs the rows on each board's part Text as JSON (Services/LeaderboardService.luau). It
-- isn't pressed, only read, so it is the same on a computer, a phone and a console.
local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Context = require(script.Parent.Parent.Context)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)
local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)

local Leaderboards = require(ReplicatedStorage:WaitForChild("Shared").Config.Leaderboards)

local BoardText = {}

-- The board of leaderboards.py in pixels, 100 to one of its studs: BOARD, TOP and ROW there.
local WIDTH, HEIGHT = 770, 790
local TOP, ROW = 12, 66
local MEDAL_X = 50 -- the middle of a ribbon
local FACE = 50
local REACH = 150 -- studs from which it is still drawn
local INK = Color3.fromRGB(64, 36, 14)
local SCORE = { money = Color3.fromRGB(146, 84, 8), earned = Color3.fromRGB(38, 96, 40), level = Color3.fromRGB(28, 74, 134) }
local MINE = Color3.fromRGB(255, 224, 130)

type Line = { frame: Frame, rank: TextLabel, face: ImageLabel, name: TextLabel, score: TextLabel }
type Shown = { gui: SurfaceGui, part: Instance, id: Leaderboards.Id, lines: { Line }, you: Line, empty: TextLabel, links: { RBXScriptConnection } }
local shown: { [Instance]: Shown } = {}
local started = false

function BoardText.score(id: Leaderboards.Id, score: number): string
	return if id == "level" then "Level " .. Util.commas(Leaderboards.level(score)) else Util.short(score)
end

local function text(props: { [string]: any }): TextLabel
	props.FontFace = Theme.Fonts.western
	props.TextColor3 = props.TextColor3 or INK
	props.TextScaled = true
	props.TextWrapped = false
	local label = C.label(props)
	local limit = Instance.new("UITextSizeConstraint")
	limit.MaxTextSize = props.Size.Y.Offset
	limit.Parent = label
	return label
end

local function line(parent: Instance, y: number, height: number, id: Leaderboards.Id): Line
	local middle = height / 2
	local frame = C.make("Frame", { Name = "Row", BackgroundColor3 = MINE, BackgroundTransparency = 1, BorderSizePixel = 0, Position = UDim2.fromOffset(8, y), Size = UDim2.fromOffset(WIDTH - 16, height), Parent = parent })
	local function at(x: number): UDim2
		return UDim2.fromOffset(x - 8, middle)
	end
	local face = C.make("ImageLabel", { Name = "Face", BackgroundColor3 = Color3.fromRGB(232, 208, 164), BorderSizePixel = 0, AnchorPoint = Vector2.new(0, 0.5), Position = at(92), Size = UDim2.fromOffset(FACE, FACE), Parent = frame })
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0.5, 0)
	corner.Parent = face
	return {
		frame = frame,
		rank = text({ Name = "Rank", Text = "", TextXAlignment = Enum.TextXAlignment.Center, AnchorPoint = Vector2.new(0.5, 0.5), Position = at(MEDAL_X), Size = UDim2.fromOffset(76, 38), Parent = frame }),
		face = face,
		name = text({ Name = "Player", Text = "", TextXAlignment = Enum.TextXAlignment.Left, AnchorPoint = Vector2.new(0, 0.5), Position = at(156), Size = UDim2.fromOffset(350, 48), Parent = frame }),
		score = text({ Name = "Score", Text = "", TextColor3 = SCORE[id], TextXAlignment = Enum.TextXAlignment.Right, AnchorPoint = Vector2.new(1, 0.5), Position = at(WIDTH - 22), Size = UDim2.fromOffset(230, 50), Parent = frame }),
	}
end

local function portrait(userId: number): string
	return string.format("rbxthumb://type=AvatarHeadShot&id=%d&w=100&h=100", userId)
end

local function drawYou(board: Shown)
	local me = Players.LocalPlayer
	local scores = State.current.boards
	local score = if scores then scores[board.id] else nil
	local place = me:GetAttribute(Leaderboards.RANK .. board.id)
	local you = board.you
	you.frame.Visible = State.received
	you.score.Visible = score ~= nil
	if score then
		you.rank.Text = if place then "#" .. place else "-"
		you.name.Text = "You"
		you.score.Text = BoardText.score(board.id, score)
	else
		you.rank.Text = "-"
		you.name.Text = "Admins aren't ranked"
	end
end

local function drawRows(board: Shown)
	local ok, rows = pcall(function()
		return HttpService:JSONDecode(board.part:GetAttribute("Rows") or "[]")
	end)
	rows = if ok and type(rows) == "table" then rows else {}
	for i, one in board.lines do
		local row = rows[i]
		one.face.Visible, one.name.Visible, one.score.Visible = row ~= nil, row ~= nil, row ~= nil
		local mine = row ~= nil and row.userId == Players.LocalPlayer.UserId
		one.frame.BackgroundTransparency = if mine then 0.35 elseif i % 2 == 0 then 0.94 else 1
		one.frame.BackgroundColor3 = if mine then MINE else INK
		if row then
			one.face.Image = portrait(row.userId)
			one.name.Text = row.name
			one.score.Text = BoardText.score(board.id, row.score)
		end
	end
	board.empty.Visible = #rows == 0
	board.empty.Text = if board.part:GetAttribute("Read") then "Nobody yet.\nBe the first!" else "Counting..."
end

local function remove(part: Instance)
	local board = shown[part]
	if board then
		shown[part] = nil
		for _, link in board.links do
			link:Disconnect()
		end
		board.gui:Destroy()
	end
end

local function add(part: Instance)
	local id = part:GetAttribute("Board")
	if shown[part] or not part:IsA("BasePart") or not SCORE[id] or not Context.playerGui then
		return
	end
	local gui = Instance.new("SurfaceGui")
	gui.Name = "FV_Leaderboard_" .. id
	gui.Adornee = part
	gui.Face = Enum.NormalId.Front
	gui.SizingMode = Enum.SurfaceGuiSizingMode.FixedSize
	gui.CanvasSize = Vector2.new(WIDTH, HEIGHT)
	gui.LightInfluence = 0.5
	gui.MaxDistance = REACH
	gui.ResetOnSpawn = false
	gui.Active = false -- a tap goes through it
	local lines = {}
	for i = 1, Leaderboards.ROWS do
		lines[i] = line(gui, TOP + (i - 1) * ROW, ROW, id)
		lines[i].rank.Text = tostring(i)
	end
	local under = TOP + Leaderboards.ROWS * ROW + 10
	local you = line(gui, under, HEIGHT - under - 8, id)
	you.frame.BackgroundTransparency = 0.35
	you.face.Image = portrait(Players.LocalPlayer.UserId)
	local empty = text({ Name = "Empty", Text = "", TextWrapped = true, TextXAlignment = Enum.TextXAlignment.Center, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(WIDTH / 2 + 30, HEIGHT * 0.42), Size = UDim2.fromOffset(460, 130), Parent = gui });
	(empty:FindFirstChildOfClass("UITextSizeConstraint") :: UITextSizeConstraint).MaxTextSize = 48
	local board: Shown = { gui = gui, part = part, id = id, lines = lines, you = you, empty = empty, links = {} }
	shown[part] = board
	for _, name in { "Rows", "Read" } do
		table.insert(board.links, part:GetAttributeChangedSignal(name):Connect(function()
			drawRows(board)
		end))
	end
	table.insert(board.links, Players.LocalPlayer:GetAttributeChangedSignal(Leaderboards.RANK .. id):Connect(function()
		drawYou(board)
	end))
	drawRows(board)
	drawYou(board)
	gui.Parent = Context.playerGui
end

function BoardText.start()
	if started then
		return
	end
	started = true
	CollectionService:GetInstanceAddedSignal(Leaderboards.TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(Leaderboards.TAG):Connect(remove)
	for _, part in CollectionService:GetTagged(Leaderboards.TAG) do
		add(part)
	end
	State.Changed:Connect(function(new, old)
		local a, b = new.boards or {}, (old and old.boards) or {}
		for _, board in shown do
			if a[board.id] ~= b[board.id] or not board.you.frame.Visible then
				drawYou(board)
			end
		end
	end)
end

return BoardText
