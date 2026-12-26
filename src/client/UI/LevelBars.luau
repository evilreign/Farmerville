-- The HUD's Speed and Strength pills: the level and the XP towards the next
-- one, and a star with the number of rebirths once there is one (docs/LEVELS.md).
--   LevelBars.mount(parent, layoutOrder) -> setBeside(x?)
--       setBeside(x) makes the bars lower and moves them x to the right, next to the
--       dock of a phone; setBeside(nil) puts them back
--   LevelBars.star(parent, layoutOrder)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Levels = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared").Config.Levels)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local LevelBars = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WIDTH, HEIGHT = 340, 58
local LOW_HEIGHT = 44 -- next to the dock: clear of the "Ready!" beside the Rebirth button
local GAP = 7
LevelBars.HEIGHT = HEIGHT * 2 + GAP -- one above the other, clear of the messages at the top centre
local GAIN_SHOWN = 1.4 -- seconds "+12 XP" stands in for the count

-- "12/62 XP"
local function progress(info: State.LevelInfo): string
	return if info.level >= info.limit then "Max" else Util.commas(info.xp) .. "/" .. Util.commas(info.needed) .. " XP"
end

-- Returns the function that fills it in, and one that makes it lower.
local function pill(parent: Instance, icon: string, name: string, color: Color3, order: number)
	local body = C.frame({
		Name = name,
		Size = UDim2.fromOffset(WIDTH, HEIGHT),
		LayoutOrder = order,
		Parent = parent,
	})
	Theme.woodSign(body, Theme.Radius.medium)
	C.label({
		Name = "Icon",
		Text = icon,
		TextSize = 30,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = UDim2.fromOffset(8, 0),
		Size = UDim2.new(0, 38, 1, 0),
		Parent = body,
	})
	local title = C.label({
		Name = "Title",
		Text = "",
		FontFace = Fonts.western,
		TextSize = 21,
		TextColor3 = Colors.woodText,
		TextWrapped = false,
		Position = UDim2.fromOffset(52, 4),
		Size = UDim2.new(1, -66, 0, 26),
		Parent = body,
	})
	local count = C.label({
		Name = "Count",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 17,
		TextColor3 = Colors.woodTextDim,
		TextXAlignment = Enum.TextXAlignment.Right,
		TextWrapped = false,
		Position = UDim2.fromOffset(52, 4),
		Size = UDim2.new(1, -66, 0, 26),
		Parent = body,
	})
	local track = C.frame({
		Name = "Track",
		Position = UDim2.new(0, 52, 1, -24),
		Size = UDim2.new(1, -66, 0, 15),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.woodGroove,
		Parent = body,
	})
	Theme.corner(track, Theme.Radius.pill)
	Theme.stroke(track, Colors.woodEdge, 2, 0)
	local fill = C.frame({
		Name = "Fill",
		Size = UDim2.fromScale(0, 1),
		BackgroundTransparency = 0,
		BackgroundColor3 = color,
		Parent = track,
	})
	Theme.corner(fill, Theme.Radius.pill)

	local token = 0
	local shown = 0 -- XP in the "+12 XP" on show; a minigame pays in small parts, so they add up
	local function set(info: State.LevelInfo, old: State.LevelInfo?)
		local full = info.level >= info.limit
		title.Text = name .. " " .. info.level
		local plain = progress(info)
		local share = if full then 1 else math.clamp(info.xp / math.max(info.needed, 1), 0, 1)
		Theme.tween(fill, 0.4, { Size = UDim2.fromScale(share, 1) }, Enum.EasingStyle.Quart)
		local gained = 0
		if old and info.level >= old.level then
			gained = info.xp - old.xp
			for level = old.level, info.level - 1 do
				gained += Levels.needed(level)
			end
		end
		if gained > 0 then
			shown += gained
			token += 1
			local mine = token
			count.Text = "+" .. Util.commas(shown) .. " XP"
			count.TextColor3 = Colors.woodGood
			task.delay(GAIN_SHOWN, function()
				if token == mine then
					token = 0
					shown = 0
					local now = State.current.levels[string.lower(name)]
					count.Text = progress(now)
					count.TextColor3 = Colors.woodTextDim
				end
			end)
		elseif token == 0 or (old and info.level < old.level) then
			token = 0
			shown = 0
			count.Text = plain
			count.TextColor3 = Colors.woodTextDim
		end
	end
	local function setLow(low: boolean)
		body.Size = UDim2.fromOffset(WIDTH, if low then LOW_HEIGHT else HEIGHT)
		local textTop = if low then 1 else 4
		title.Position = UDim2.fromOffset(52, textTop)
		count.Position = UDim2.fromOffset(52, textTop)
		track.Position = UDim2.new(0, 52, 1, if low then -16 else -24)
		track.Size = UDim2.new(1, -66, 0, if low then 10 else 15)
	end
	return set, setLow
end

function LevelBars.mount(parent: Instance, layoutOrder: number): (x: number?) -> ()
	local column = C.frame({ Name = "Levels", Size = UDim2.fromOffset(WIDTH, LevelBars.HEIGHT), LayoutOrder = layoutOrder, Parent = parent })
	Theme.list(column, Enum.FillDirection.Vertical, GAP)
	local indent = Theme.padding(column, 0)
	local setSpeed, setSpeedLow = pill(column, "👟", "Speed", Colors.sky, 1)
	local setStrength, setStrengthLow = pill(column, "💪", "Strength", Colors.coral, 2)

	local seen = false
	local function refresh(state: State.PlayerState, old: State.PlayerState?)
		-- The first real state fills the bars without a "+XP".
		local before = if seen and old then old.levels else nil
		seen = State.received
		setSpeed(state.levels.speed, if before then before.speed else nil)
		setStrength(state.levels.strength, if before then before.strength else nil)
	end
	State.Changed:Connect(refresh)
	refresh(State.current, nil)

	return function(x: number?)
		indent.PaddingLeft = UDim.new(0, x or 0)
		setSpeedLow(x ~= nil)
		setStrengthLow(x ~= nil)
	end
end

-- "★ 2", the number of rebirths, once there is one.
function LevelBars.star(parent: Instance, layoutOrder: number)
	local star = C.woodPill("", { Name = "Rebirths", textSize = 18, LayoutOrder = layoutOrder })
	star.Parent = parent
	local text = star:FindFirstChildWhichIsA("TextLabel", true) :: TextLabel
	local function refresh()
		local count = State.current.rebirth.count
		star.Visible = count > 0
		text.Text = "★ " .. count
	end
	State.Changed:Connect(refresh)
	refresh()
end

return LevelBars
