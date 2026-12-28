-- The card of a trough: its name and rarity, how full it is, each feed in it, and what is
-- wrong when animals can't use it.
--   TroughCard.problem(model) -> Problem?     title: a few words, for the sign over the trough too
--   TroughCard.create(parent) -> { holder, show(model, mine), size(), moveTo(corner) }
--   TroughCard.spot(about, size, screen, taken) -> Vector2   its top left corner, beside `about`
--       and clear of `taken`
--   TroughCard.keeper() -> { step(about, size, screen, taken, dt) -> Vector2, reset() }
--       the same, but it stays where it is beside the trough for as long as it can
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Feed = require(Shared.Config.Feed)
local Water = require(Shared.Config.Water)

local TroughCard = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WIDTH = 280
local SMALLEST = 0.9 -- on a phone it isn't scaled down as far as the menus: its text is small already
local GAP = 10 -- pixels between the card and the trough
local EDGE = 8 -- and between it and the edge of the screen
local GLIDE = 14 -- how fast it goes to a new place beside the trough

export type Problem = { title: string, fix: string }
export type Box = { low: Vector2, high: Vector2 }

function TroughCard.problem(model: Instance): Problem?
	if model:GetAttribute("TroughActive") ~= true then
		return {
			title = "Needs a fence around it",
			fix = "Close a fence around it and your animals, or put it in the barn.",
		}
	end
	local names = model:GetAttribute("CantReach")
	if type(names) == "string" and names ~= "" then
		return {
			title = "Animals can't reach it",
			fix = names .. " can't get to it. Give it more room, away from walls and the stairs.",
		}
	end
	return nil
end

-- What lies in it, by the server's words for it: "Common 120 · Rare 40".
local function feeds(model: Instance): { { bag: Feed.Bag, amount: number } }
	local list = {}
	local mix = tostring(model:GetAttribute("FeedMix") or "")
	for _, bag in Feed.BAGS do
		local amount = tonumber(string.match(mix, "%f[%a]" .. bag.rarity .. " (%d+)"))
		if amount then
			table.insert(list, { bag = bag, amount = amount })
		end
	end
	return list
end

local function words(props: { [string]: any }): TextLabel
	props.TextColor3 = props.TextColor3 or Colors.woodText
	return C.label(props)
end

function TroughCard.create(parent: Instance)
	local holder, body = C.panel({
		Name = "TroughCard",
		style = "paper",
		radius = 9,
		shadowStrength = 0.7,
		shadowOffset = 3,
		active = false, -- clicks are for the trough
		Size = UDim2.fromOffset(WIDTH, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = parent,
	})
	holder.Visible = false
	local border = body:FindFirstChildOfClass("UIStroke")
	if border then
		border.Color = Colors.woodEdge
		border.Thickness = 2.5
	end
	Theme.padding(body, 7, 10, 9, 10)
	Theme.list(body, Enum.FillDirection.Vertical, 5, Enum.HorizontalAlignment.Center)
	local scale = Instance.new("UIScale")
	scale.Parent = holder

	local api = { holder = holder }
	local made: { Instance } = {}
	-- What is on the card. It is only made again when that changes: while animals eat or
	-- somebody pours, just the numbers and the bar move.
	local shown = ""
	local fill: Frame, amountText: TextLabel
	local feedTexts: { [string]: TextLabel } = {}

	local function row(name: string, height: number, order: number): Frame
		local frame = C.frame({ Name = name, Size = UDim2.new(1, 0, 0, height), LayoutOrder = order, Parent = body })
		table.insert(made, frame)
		return frame
	end

	local function meter(isFeed: boolean)
		local track = row("Meter", 9, 3)
		track.BackgroundTransparency = 0
		track.BackgroundColor3 = Colors.paperInset
		Theme.corner(track, 999)
		Theme.stroke(track, Colors.woodEdge, 1.5, 0)
		fill = C.frame({ Name = "Fill", BackgroundTransparency = 0, BackgroundColor3 = if isFeed then Colors.gold else Colors.sky, Size = UDim2.fromScale(0, 1), Parent = track })
		Theme.corner(fill, 999)
	end

	local function feedRow(bag: Feed.Bag, order: number)
		local line = row("Feed_" .. bag.rarity, 17, order)
		local left = C.frame({ Name = "Left", Size = UDim2.new(1, -38, 1, 0), Parent = line })
		Theme.list(left, Enum.FillDirection.Horizontal, 6, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
		words({ Name = "FeedName", Text = bag.name, FontFace = Fonts.bodyBold, TextSize = 14, TextWrapped = false, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromScale(0, 1), LayoutOrder = 1, Parent = left })
		words({ Name = "Rarity", Text = bag.rarity, FontFace = Fonts.bodyHeavy, TextSize = 14, TextColor3 = C.rarityTextColor(bag.rarity, Colors.paperBottom), TextWrapped = false, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromScale(0, 1), LayoutOrder = 2, Parent = left })
		feedTexts[bag.id] = words({ Name = "Amount", Text = "", FontFace = Fonts.number, TextSize = 14, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Size = UDim2.new(0, 38, 1, 0), Parent = line })
	end

	local function warning(problem: Problem)
		local box = C.frame({ Name = "Problem", Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, BackgroundTransparency = 0, BackgroundColor3 = Color3.fromRGB(250, 204, 182), LayoutOrder = 10, Parent = body })
		table.insert(made, box)
		Theme.corner(box, 6)
		Theme.stroke(box, Colors.coralDark, 1.5, 0)
		Theme.padding(box, 4, 7, 6, 7)
		Theme.list(box, Enum.FillDirection.Vertical, 1)
		words({ Name = "What", Text = problem.title, FontFace = Fonts.western, TextSize = 14, TextColor3 = Colors.woodBad, TextWrapped = false, Size = UDim2.new(1, 0, 0, 18), LayoutOrder = 1, Parent = box })
		words({ Name = "Fix", Text = problem.fix, FontFace = Fonts.bodyBold, TextSize = 14, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = 2, Parent = box })
	end

	-- mine: only its owner hears what is wrong with it.
	function api.show(model: Instance, mine: boolean)
		local id = tostring(model:GetAttribute("ItemId"))
		local info = Water.TROUGHS_BY_ID[id] or Feed.TROUGHS_BY_ID[id]
		if not info then
			holder.Visible = false
			return
		end
		local isFeed = Feed.TROUGHS_BY_ID[id] ~= nil
		local problem = if mine then TroughCard.problem(model) else nil
		local inside = if isFeed then feeds(model) else {}
		scale.Scale = math.max(SMALLEST / C.currentScale, 1)
		holder.Visible = true

		local says = id .. "|" .. (if problem then problem.fix else "")
		for _, feed in inside do
			says ..= "|" .. feed.bag.id
		end
		if says ~= shown then
			shown = says
			for _, old in made do
				old:Destroy()
			end
			table.clear(made)
			table.clear(feedTexts)
			local head = row("Head", 22, 1)
			words({ Name = "Title", Text = info.name, FontFace = Fonts.western, TextScaled = true, TextXAlignment = Enum.TextXAlignment.Center, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0, 0.5), Size = UDim2.new(1, 0, 0, 20), Parent = head })
			local line = row("Line", 20, 2)
			C.rarityPill(info.rarity, { textSize = 14, tight = true, Parent = line })
			amountText = words({ Name = "Holds", Text = "", FontFace = Fonts.bodyHeavy, TextSize = 14, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Size = UDim2.fromScale(0.6, 1), Parent = line })
			meter(isFeed)
			for _, feed in inside do
				feedRow(feed.bag, 3 + feed.bag.tier)
			end
			if problem then
				warning(problem)
			end
		end

		local amount = tonumber(model:GetAttribute(if isFeed then "Feed" else "Water")) or 0
		amountText.Text = if amount < 0.5 then "Empty" else string.format("%s / %s %s", Util.commas(math.floor(amount + 0.5)), Util.commas(info.capacity), if isFeed then "feed" else "water")
		local share = if amount < 0.5 then 0 else math.clamp(amount / info.capacity, 0, 1)
		fill.Size = UDim2.fromScale(share, 1)
		fill.Visible = share > 0
		for _, feed in inside do
			feedTexts[feed.bag.id].Text = Util.commas(feed.amount)
		end
	end

	-- In pixels of the screen.
	function api.size(): Vector2
		return holder.AbsoluteSize
	end

	-- corner: in pixels of the screen.
	function api.moveTo(corner: Vector2)
		local at = corner / C.currentScale
		holder.Position = UDim2.fromOffset(at.X, at.Y)
	end

	return api
end

local function overlaps(low: Vector2, high: Vector2, box: Box): boolean
	return low.X < box.high.X and high.X > box.low.X and low.Y < box.high.Y and high.Y > box.low.Y
end

local function onScreen(corner: Vector2, size: Vector2, screen: Vector2): Vector2
	return Vector2.new(
		math.clamp(corner.X, EDGE, math.max(screen.X - size.X - EDGE, EDGE)),
		math.clamp(corner.Y, EDGE, math.max(screen.Y - size.Y - EDGE, EDGE))
	)
end

local function fits(corner: Vector2, size: Vector2, screen: Vector2, taken: { Box }): boolean
	if (onScreen(corner, size, screen) - corner).Magnitude > 0.5 then
		return false
	end
	for _, box in taken do
		if overlaps(corner, corner + size, box) then
			return false
		end
	end
	return true
end

-- Over `about`, else under it or beside it: the first place that is on the screen and leaves
-- free what is in `taken`, such as the "Sell" sign of an animal at the trough. With no such
-- place it goes over it, as far as the screen allows.
function TroughCard.spot(about: Box, size: Vector2, screen: Vector2, taken: { Box }): Vector2
	local middle = (about.low + about.high) / 2 - size / 2
	local over = onScreen(Vector2.new(middle.X, about.low.Y - GAP - size.Y), size, screen)
	for _, way in { Vector2.new(0, -1), Vector2.new(0, 1), Vector2.new(1, 0), Vector2.new(-1, 0) } do
		local corner = onScreen(middle, size, screen)
		-- Past the box, this way.
		local function past(box: Box, gap: number)
			corner = Vector2.new(
				if way.X > 0 then box.high.X + gap elseif way.X < 0 then box.low.X - gap - size.X else corner.X,
				if way.Y > 0 then box.high.Y + gap elseif way.Y < 0 then box.low.Y - gap - size.Y else corner.Y
			)
		end
		past(about, GAP)
		for _ = 1, #taken do
			for _, box in taken do
				if overlaps(corner, corner + size, box) then
					past(box, EDGE)
				end
			end
		end
		if fits(corner, size, screen, taken) then
			return corner
		end
	end
	return over
end

-- Prompts come and go, and the "Sell" one walks along with its animal. So the card only
-- looks for another place when it can't stay in the one it has, and then it glides there.
function TroughCard.keeper()
	local at: Vector2?, goal, lastSize = nil, Vector2.zero, Vector2.zero -- from the top middle of the trough
	local api = {}
	function api.reset()
		at = nil
	end
	function api.step(about: Box, size: Vector2, screen: Vector2, taken: { Box }, dt: number): Vector2
		local from = Vector2.new((about.low.X + about.high.X) / 2, about.low.Y)
		local now = at
		local jump = now == nil or size ~= lastSize -- new, or its text changed
		if jump or not fits(from + goal, size, screen, taken) then
			goal = TroughCard.spot(about, size, screen, taken) - from
		end
		lastSize = size
		local here = if jump or not now then goal else now:Lerp(goal, 1 - math.exp(-GLIDE * dt))
		at = here
		return onScreen(from + here, size, screen)
	end
	return api
end

return TroughCard
