-- The card of a trough: its name and rarity, how full it is, each feed in it, and what is
-- wrong when animals can't use it.
--   TroughCard.problem(model) -> Problem?     title: a few words, for the sign over the trough too
--   TroughCard.create(parent) -> { holder, show(model, mine), size() }
--   TroughCard.spot(point, size, screen, taken) -> Vector2   its top left corner, clear of `taken`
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

local WIDTH = 384
local SMALLEST = 0.8 -- on a phone it isn't scaled down as far as the menus: there is little on it
local GAP = 16 -- pixels between the card and what it is about
local EDGE = 8 -- and between it and the edge of the screen

export type Problem = { title: string, fix: string }
export type Box = { low: Vector2, high: Vector2 }

function TroughCard.problem(model: Instance): Problem?
	if model:GetAttribute("TroughActive") ~= true then
		return {
			title = "Needs a fence around it",
			fix = "Animals only use a trough in a closed pen or in the barn. Build a fence all the way around it, with your animals inside.",
		}
	end
	local names = model:GetAttribute("CantReach")
	if type(names) == "string" and names ~= "" then
		return {
			title = "Animals can't reach it",
			fix = names .. " can't get to this trough. Give it more room, away from walls and the stairs.",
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
	local holder, body, title = C.panel({
		Name = "TroughCard",
		style = "board",
		sign = "Trough",
		signTextSize = 22,
		active = false, -- clicks are for the trough
		Size = UDim2.fromOffset(WIDTH, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = parent,
	})
	holder.Visible = false
	-- There is no close button beside the sign, so the long names get its room.
	local plate = holder:FindFirstChild("Sign") :: Frame
	plate.Size = UDim2.new(1, -24, 0, plate.Size.Y.Offset)
	Theme.list(body, Enum.FillDirection.Vertical, 8, Enum.HorizontalAlignment.Center)
	local scale = Instance.new("UIScale")
	scale.Parent = holder

	local api = { holder = holder }
	local made: { Instance } = {}
	local shown = "" -- what the card says now, so that it is only made again when that changes

	local function row(name: string, height: number, order: number): Frame
		local frame = C.frame({ Name = name, Size = UDim2.new(1, 0, 0, height), LayoutOrder = order, Parent = body })
		table.insert(made, frame)
		return frame
	end

	local function meter(amount: number, capacity: number, isFeed: boolean)
		local track = row("Meter", 24, 3)
		track.BackgroundTransparency = 0
		track.BackgroundColor3 = Colors.paperInset
		Theme.corner(track, 999)
		Theme.stroke(track, Colors.woodEdge, 2, 0)
		local share = math.clamp(amount / math.max(capacity, 1), 0, 1)
		if share > 0 then
			local fill = C.frame({ Name = "Fill", BackgroundTransparency = 0, BackgroundColor3 = if isFeed then Colors.gold else Colors.sky, Size = UDim2.fromScale(share, 1), Parent = track })
			Theme.corner(fill, 999)
		end
		words({
			Name = "Amount",
			Text = if amount < 0.5 then "Empty" else string.format("%s / %s %s", Util.commas(math.floor(amount + 0.5)), Util.commas(capacity), if isFeed then "feed" else "water"),
			FontFace = Fonts.bodyHeavy,
			TextSize = 16,
			TextXAlignment = Enum.TextXAlignment.Center,
			Size = UDim2.fromScale(1, 1),
			ZIndex = 2,
			Parent = track,
		})
	end

	local function feedRow(bag: Feed.Bag, amount: number, order: number)
		local line = row("Feed_" .. bag.rarity, 24, order)
		words({ Name = "FeedName", Text = bag.name, FontFace = Fonts.bodyBold, TextSize = 16, TextWrapped = false, Size = UDim2.fromScale(0.6, 1), Parent = line })
		local right = C.frame({ Name = "Right", AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Size = UDim2.fromScale(0.5, 1), Parent = line })
		Theme.list(right, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Right, Enum.VerticalAlignment.Center)
		C.rarityPill(bag.rarity, { textSize = 14, tight = true, LayoutOrder = 1, Parent = right })
		words({ Name = "Amount", Text = Util.commas(amount), FontFace = Fonts.number, TextSize = 15, TextXAlignment = Enum.TextXAlignment.Right, TextWrapped = false, Size = UDim2.new(0, 44, 1, 0), LayoutOrder = 2, Parent = right })
	end

	local function warning(problem: Problem)
		local box = C.frame({ Name = "Problem", Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, BackgroundTransparency = 0, BackgroundColor3 = Color3.fromRGB(250, 204, 182), LayoutOrder = 2, Parent = body })
		table.insert(made, box)
		Theme.corner(box, 8)
		Theme.stroke(box, Colors.coralDark, 2, 0)
		Theme.padding(box, 9, 10, 10, 46)
		Theme.list(box, Enum.FillDirection.Vertical, 2)
		-- The mark stands in the margin of the title, which has the box's layout around it.
		local head = words({ Name = "What", Text = problem.title, FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodBad, TextWrapped = false, Size = UDim2.new(1, 0, 0, 22), LayoutOrder = 1, Parent = box })
		local mark = C.frame({ Name = "Mark", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromOffset(-23, 1), Size = UDim2.fromOffset(28, 28), BackgroundTransparency = 0, BackgroundColor3 = Colors.coralDark, Parent = head })
		Theme.corner(mark, 999)
		C.label({ Name = "Sign", Text = "!", FontFace = Fonts.headingHeavy, TextSize = 20, TextColor3 = Colors.white, TextXAlignment = Enum.TextXAlignment.Center, Size = UDim2.fromScale(1, 1), Parent = mark })
		words({ Name = "Fix", Text = problem.fix, FontFace = Fonts.bodyBold, TextSize = 16, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = 2, Parent = box })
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
		local amount = tonumber(model:GetAttribute(if isFeed then "Feed" else "Water")) or 0
		local problem = if mine then TroughCard.problem(model) else nil
		scale.Scale = math.max(SMALLEST / C.currentScale, 1)
		holder.Visible = true

		local says = table.concat({ id, math.floor(amount + 0.5), tostring(model:GetAttribute("FeedMix")), if problem then problem.fix else "" }, "|")
		if says == shown then
			return
		end
		shown = says
		for _, old in made do
			old:Destroy()
		end
		table.clear(made)
		if title then
			title.Text = info.name
		end
		local badges = row("Badges", 24, 1)
		Theme.list(badges, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
		C.rarityPill(info.rarity, { textSize = 14, Parent = badges })
		if problem then
			warning(problem)
		end
		meter(amount, info.capacity, isFeed)
		for _, feed in if isFeed then feeds(model) else {} do
			feedRow(feed.bag, feed.amount, 3 + feed.bag.tier)
		end
	end

	-- In pixels of the screen, with the sign that sticks out over the top.
	function api.size(): Vector2
		return holder.AbsoluteSize + Vector2.new(0, C.PANEL_SIGN * C.currentScale * scale.Scale)
	end

	-- corner: where size() begins, in pixels of the screen.
	function api.moveTo(corner: Vector2)
		local at = corner / C.currentScale
		holder.Position = UDim2.fromOffset(at.X, at.Y + C.PANEL_SIGN * scale.Scale)
	end

	return api
end

local function overlaps(low: Vector2, high: Vector2, box: Box): boolean
	return low.X < box.high.X and high.X > box.low.X and low.Y < box.high.Y and high.Y > box.low.Y
end

-- Over `point`, else under it or beside it: the first place that is on the screen and leaves
-- free what is in `taken`, such as the "Sell" sign of an animal at the trough.
function TroughCard.spot(point: Vector2, size: Vector2, screen: Vector2, taken: { Box }): Vector2
	local function onScreen(corner: Vector2): Vector2
		return Vector2.new(
			math.clamp(corner.X, EDGE, math.max(screen.X - size.X - EDGE, EDGE)),
			math.clamp(corner.Y, EDGE, math.max(screen.Y - size.Y - EDGE, EDGE))
		)
	end
	local first = onScreen(point - Vector2.new(size.X / 2, size.Y + GAP))
	for _, way in { Vector2.new(0, -1), Vector2.new(0, 1), Vector2.new(1, 0), Vector2.new(-1, 0) } do
		-- Its middle, this way from the point, and then on past everything that is there.
		local corner = point + way * (size / 2 + Vector2.one * GAP) - size / 2
		if way.Y == 0 then
			corner = Vector2.new(corner.X, onScreen(corner).Y)
		else
			corner = Vector2.new(onScreen(corner).X, corner.Y)
		end
		for _ = 1, #taken do
			for _, box in taken do
				if overlaps(corner, corner + size, box) then
					if way.Y < 0 then
						corner = Vector2.new(corner.X, box.low.Y - size.Y - EDGE)
					elseif way.Y > 0 then
						corner = Vector2.new(corner.X, box.high.Y + EDGE)
					elseif way.X > 0 then
						corner = Vector2.new(box.high.X + EDGE, corner.Y)
					else
						corner = Vector2.new(box.low.X - size.X - EDGE, corner.Y)
					end
				end
			end
		end
		if (onScreen(corner) - corner).Magnitude < 0.5 then
			return corner
		end
	end
	return first
end

return TroughCard
