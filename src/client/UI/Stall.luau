-- The look of every shop menu: a market stall. A striped awning with the shop's
-- wooden sign, the shopkeeper talking, your coins, and a plank wall behind the goods.
-- Window.luau draws it when a window is opened with
--   stall = { awning = Color3?, figure = string? }
-- `awning` is the stripe colour (the window's accent if left out). `figure` is the
-- shopkeeper's mesh in ReplicatedStorage.Assets.NPCs; without it, or until it is
-- imported, the menu simply has no portrait.
--
-- On a short screen (a phone) the shopkeeper's words are left out, and the portrait and
-- coins move up onto the awning, so the goods get the room.
--
-- Goods go on paper cards: C.panel({ style = "paper" }), with Colors.woodText and
-- woodTextDim for words and the "wood" and "woodOn" button styles.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Viewport = require(script.Parent.Viewport)
local State = require(script.Parent.Parent.State)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Assets = require(Shared.Util.Assets)

local Stall = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local OVERHANG = 12 -- how far the awning sticks out past the board
local AWNING_HEIGHT = 66 -- down to the tips of the scallops
local STRIPE = 46 -- about how wide a stripe is
local PORTRAIT = Vector2.new(96, 104)
local ROW_TOP = 78 -- the shopkeeper's words and your coins
local ROW_HEIGHT = 52

local function awning(board: Frame, color: Color3, width: number)
	-- An odd number, so both ends have the shop's colour.
	local count = math.floor(width / STRIPE / 2) * 2 + 1
	local cloth = C.frame({
		Name = "Awning",
		Position = UDim2.fromOffset(-OVERHANG, -2),
		Size = UDim2.new(1, OVERHANG * 2, 0, AWNING_HEIGHT),
		ClipsDescendants = true,
		ZIndex = 3,
		Parent = board,
	})
	for i = 1, count do
		local stripe = if i % 2 == 1 then color else Colors.paperTop
		-- Starts above the cloth, so only its bottom corners show as round.
		local strip = C.frame({
			Name = "Stripe",
			Position = UDim2.new((i - 1) / count, 0, 0, -30),
			Size = UDim2.new(1 / count, 1, 1, 28),
			BackgroundTransparency = 0,
			BackgroundColor3 = Colors.white,
			Parent = cloth,
		})
		Theme.corner(strip, 16)
		Theme.stroke(strip, Theme.shade(stripe, -0.35), 1.5, 0.45)
		Theme.gradientSeq(strip, {
			{ 0, Theme.shade(stripe, 0.22) },
			{ 0.55, stripe },
			{ 0.78, Theme.shade(stripe, -0.16) }, -- where the cloth folds over the front
			{ 0.8, Theme.shade(stripe, 0.12) },
			{ 1, Theme.shade(stripe, -0.06) },
		})
	end
	-- Its shadow on the planks.
	local shade = C.frame({
		Name = "AwningShade",
		Position = UDim2.fromOffset(0, 40),
		Size = UDim2.new(1, 0, 0, 44),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.woodEdge,
		ZIndex = 2,
		Parent = board,
	})
	local fade = Instance.new("UIGradient")
	fade.Rotation = 90
	fade.Transparency = NumberSequence.new(0.35, 1)
	fade.Parent = shade
	local pole = C.frame({
		Name = "Pole",
		Position = UDim2.fromOffset(-OVERHANG - 6, -10),
		Size = UDim2.new(1, OVERHANG * 2 + 12, 0, 14),
		ZIndex = 4,
		Parent = board,
	})
	Theme.woodSign(pole, 999)
end

local function sign(board: Frame, text: string): TextLabel
	local plate = C.frame({
		Name = "Sign",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 0),
		Size = UDim2.fromOffset(0, 52),
		AutomaticSize = Enum.AutomaticSize.X,
		ZIndex = 5,
		Parent = board,
	})
	Theme.woodSign(plate, 12)
	Theme.padding(plate, 0, 30, 0, 30)
	for _, x in { 0, 1 } do
		local nail = C.frame({
			Name = "Nail",
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.new(x, if x == 0 then -15 else 15, 0.5, 0),
			Size = UDim2.fromOffset(9, 9),
			BackgroundTransparency = 0,
			BackgroundColor3 = Colors.woodEdge,
			Parent = plate,
		})
		Theme.corner(nail, 999)
	end
	return C.label({
		Name = "Title",
		Text = text,
		FontFace = Fonts.western,
		TextSize = 28,
		TextColor3 = Colors.woodText,
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Center,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		Parent = plate,
	})
end

-- The shopkeeper, from the chest up, in a wooden frame. False if there is no mesh.
local function portrait(board: Frame, figure: string?, color: Color3, group: string, short: boolean): boolean
	local template = figure and Assets.get("NPCs", figure)
	if not template then
		return false
	end
	local k = if short then 0.72 else 1
	local top = if short then 2 else ROW_TOP + ROW_HEIGHT - PORTRAIT.Y
	local frame = C.frame({ Name = "Shopkeeper", Position = UDim2.fromOffset(22, top), Size = UDim2.fromOffset(PORTRAIT.X * k, PORTRAIT.Y * k), ZIndex = 6, Parent = board })
	local view = C.frame({ Name = "View", Size = UDim2.fromScale(1, 1), ClipsDescendants = true, Parent = frame })
	Theme.corner(view, 10)
	Viewport.backdrop(view, color)
	-- The preview fits the whole figure, so it is drawn larger than the frame and
	-- moved until the head is in the middle.
	Viewport.create(view, function()
		return Assets.spawn(template, CFrame.new(), 1, nil)
	end, {
		group = group,
		spin = false,
		-- Same rule as server/World/Market.luau: ones marked FrontFixed face +Z, the rest -Z.
		yaw = if template:GetAttribute("FrontFixed") then 194 else 14,
		pitch = 4,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, -10 * k),
		Size = UDim2.fromOffset(216 * k, 216 * k),
	})
	local rim = C.frame({ Name = "Rim", Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = frame })
	Theme.corner(rim, 10)
	Theme.stroke(rim, Colors.woodEdge, 4, 0)
	return true
end

local function coinCounter(board: Frame, maid: any, short: boolean)
	local pill = C.frame({
		Name = "Coins",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = if short then UDim2.new(1, -66, 0, 28) else UDim2.new(1, -22, 0, ROW_TOP + ROW_HEIGHT / 2), -- short: beside the close button
		Size = UDim2.fromOffset(0, 40),
		AutomaticSize = Enum.AutomaticSize.X,
		ZIndex = 5,
		Parent = board,
	})
	Theme.woodSign(pill, 999)
	Theme.padding(pill, 0, 16, 0, 12)
	local _, price = C.price(State.current.coins, { textSize = 20, compactFrom = 1e10, color = Colors.woodText, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0, 0.5), Parent = pill })
	maid:give(State.Changed:Connect(function()
		price.set(State.current.coins)
	end))
end

-- Draws the stall on a window's empty `board`. `def` is what Window.open was given.
-- `short`: there is little height, see the top of this file.
-- Returns the title label, the subtitle label and where the content starts.
function Stall.dress(board: Frame, def: { [string]: any }, group: string, maid: any, width: number, short: boolean): (TextLabel, TextLabel?, number)
	local color: Color3 = def.stall.awning or def.accent or Colors.leaf
	Theme.woodWall(board, Theme.Radius.large)
	awning(board, color, width)
	local title = sign(board, def.title or "")
	if not def.subtitle then
		return title, nil, AWNING_HEIGHT + 18
	end

	if short then
		portrait(board, def.stall.figure, color, group, true)
		coinCounter(board, maid, true)
		return title, nil, AWNING_HEIGHT + 18
	end

	local left = if portrait(board, def.stall.figure, color, group, false) then 22 + PORTRAIT.X + 20 else 22
	local speech = C.frame({ Name = "Speech", Position = UDim2.fromOffset(left, ROW_TOP), Size = UDim2.new(1, -left - 226, 0, ROW_HEIGHT), ZIndex = 3, Parent = board })
	Theme.paper(speech, 12)
	if left > 22 then
		-- the bubble's tail, pointing at the shopkeeper
		local tail = C.frame({ Name = "Tail", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0, 0.5), Size = UDim2.fromOffset(13, 13), Rotation = 45, BackgroundTransparency = 0, BackgroundColor3 = Colors.paperTop:Lerp(Colors.paperBottom, 0.5), Parent = speech })
		Theme.corner(tail, 2)
	end
	local words = C.label({
		Name = "Subtitle",
		Text = def.subtitle,
		FontFace = Fonts.bodyBold,
		TextSize = 17,
		TextColor3 = Colors.woodText,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Position = UDim2.fromOffset(16, 0),
		Size = UDim2.new(1, -28, 1, 0),
		ZIndex = 2,
		Parent = speech,
	})
	coinCounter(board, maid, false)
	return title, words, ROW_TOP + ROW_HEIGHT + 14
end

return Stall
