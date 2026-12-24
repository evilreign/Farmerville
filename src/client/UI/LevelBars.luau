-- The HUD's Speed and Strength pills: the stat, its level, XP towards the next one, and a
-- star with the number of rebirths once there is one (docs/LEVELS.md).
--   LevelBars.mount(parent, layoutOrder)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Levels = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared").Config.Levels)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local LevelBars = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WIDTH, HEIGHT = 226, 44
local GAIN_SHOWN = 1.4 -- seconds "+12 XP" stands in for the count

-- "Lv 5  12/62"
local function progress(info: State.LevelInfo): string
	local xp = if info.level >= info.limit then "Max" else Util.commas(info.xp) .. "/" .. Util.commas(info.needed)
	return "Lv " .. info.level .. "  " .. xp
end

local function pill(parent: Instance, icon: string, name: string, color: Color3, order: number)
	local body = C.frame({
		Name = name,
		Size = UDim2.fromOffset(WIDTH, HEIGHT),
		LayoutOrder = order,
		BackgroundColor3 = Colors.panel,
		BackgroundTransparency = 0.08,
		Parent = parent,
	})
	Theme.corner(body, Theme.Radius.medium)
	Theme.stroke(body, Colors.line, 1, 0)
	C.label({
		Name = "Icon",
		Text = icon,
		TextSize = 20,
		TextXAlignment = Enum.TextXAlignment.Center,
		Position = UDim2.fromOffset(6, 0),
		Size = UDim2.new(0, 26, 1, 0),
		Parent = body,
	})
	local title = C.label({
		Name = "Title",
		Text = "",
		FontFace = Fonts.bodyHeavy,
		TextSize = 15,
		TextColor3 = Colors.text,
		TextWrapped = false,
		Position = UDim2.fromOffset(36, 5),
		Size = UDim2.new(1, -46, 0, 20),
		Parent = body,
	})
	local count = C.label({
		Name = "Count",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 14,
		TextColor3 = Colors.textDim,
		TextXAlignment = Enum.TextXAlignment.Right,
		TextWrapped = false,
		Position = UDim2.fromOffset(36, 5),
		Size = UDim2.new(1, -46, 0, 20),
		Parent = body,
	})
	local track = C.frame({
		Name = "Track",
		Position = UDim2.new(0, 36, 1, -14),
		Size = UDim2.new(1, -46, 0, 7),
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.insetDeep,
		Parent = body,
	})
	Theme.corner(track, Theme.Radius.pill)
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
	return function(info: State.LevelInfo, old: State.LevelInfo?)
		local full = info.level >= info.limit
		title.Text = name .. " " .. Util.commas(info.stat)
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
			count.TextColor3 = Colors.leafDeep
			task.delay(GAIN_SHOWN, function()
				if token == mine then
					token = 0
					shown = 0
					local now = State.current.levels[string.lower(name)]
					count.Text = progress(now)
					count.TextColor3 = Colors.textDim
				end
			end)
		elseif token == 0 or (old and info.level < old.level) then
			token = 0
			shown = 0
			count.Text = plain
			count.TextColor3 = Colors.textDim
		end
	end
end

function LevelBars.mount(parent: Instance, layoutOrder: number)
	local row = C.frame({ Name = "Levels", Size = UDim2.new(1, 0, 0, HEIGHT), LayoutOrder = layoutOrder, Parent = parent })
	Theme.list(row, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	local setSpeed = pill(row, "👟", "Speed", Colors.sky, 1)
	local setStrength = pill(row, "💪", "Strength", Colors.coral, 2)
	local star = C.pill("", Colors.goldSoft, Colors.goldDeep, { textSize = 15, LayoutOrder = 3 })
	star.Visible = false
	star.Parent = row
	local starText = star:FindFirstChildWhichIsA("TextLabel", true) :: TextLabel

	local seen = false
	local function refresh(state: State.PlayerState, old: State.PlayerState?)
		-- The first real state fills the bars without a "+XP".
		local before = if seen and old then old.levels else nil
		seen = State.received
		setSpeed(state.levels.speed, if before then before.speed else nil)
		setStrength(state.levels.strength, if before then before.strength else nil)
		star.Visible = state.rebirth.count > 0
		starText.Text = "★ " .. state.rebirth.count
	end
	State.Changed:Connect(refresh)
	refresh(State.current, nil)
end

return LevelBars
