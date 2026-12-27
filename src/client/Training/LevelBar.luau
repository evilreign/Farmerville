--!strict
-- The level of the stat you are training, live: a bar over the Auto and Leave
-- buttons that fills as each bit of XP is paid, and "LEVEL UP!" the moment it is
-- full. It is on screen from the first round until the last result card closes.
--
--   local bar = LevelBar.new(kind)
--   bar.lower()     Auto and Leave are gone: to the bottom, to leave room for the result card
--   bar.destroy()
--
-- The numbers come with the player's state, which the server sends with every
-- payment (LevelService.award), so the bar always agrees with the one in the HUD.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)
local LevelUp = require(script.Parent.Parent.LevelUp)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Training"):WaitForChild("Config"))

local ResultLayout = require(script.Parent.ResultLayout)
local TrainingUI = require(script.Parent.TrainingUI)

local LevelBar = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local CENTER = Enum.TextXAlignment.Center

local LOOKS = {
	speed = { name = "Speed", fill = Colors.sky, words = Color3.fromRGB(120, 205, 255) },
	strength = { name = "Strength", fill = Colors.coral, words = Color3.fromRGB(255, 160, 120) },
}
local FILL_TIME = 0.35 -- seconds the bar takes to reach its new place
local RUSH_TIME = 0.12 -- and to fill up when several levels came at once
local WORDS_TIME = 1.5 -- seconds "LEVEL UP!" stays after the last level

export type LevelBar = { lower: () -> (), destroy: () -> () }

local function outlined(props: { [string]: any }): TextLabel
	props.FontFace = Fonts.headingHeavy
	props.TextColor3 = props.TextColor3 or Colors.white
	props.TextWrapped = false
	local label = C.label(props)
	Theme.textStroke(label, Colors.ink, 3, 0)
	return label
end

function LevelBar.new(kind: Config.Kind): LevelBar
	local look = LOOKS[kind]
	local gui, root = C.screen("TrainingLevel", 46)

	-- Right above the Auto and Leave buttons (up to 96). On the bull those are in the corners,
	-- and it is at the very bottom, under the loops (from 48).
	local bar = C.frame({
		Name = "LevelBar",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -102),
		Size = UDim2.fromOffset(440, 28),
		BackgroundTransparency = 0.1,
		BackgroundColor3 = Colors.ink,
		Parent = root,
	})
	local lowered = false
	local function place(corners: boolean)
		bar.Position = UDim2.new(0.5, 0, 1, if lowered or (corners and kind == "strength") then -ResultLayout.BAR_UP else -102)
	end
	TrainingUI.fit(root, place)
	Theme.corner(bar, 14)
	local edge = Theme.stroke(bar, Colors.white, 3)
	local fill = C.frame({ Name = "Fill", Size = UDim2.fromScale(0, 1), BackgroundTransparency = 0, BackgroundColor3 = look.fill, Parent = bar })
	Theme.corner(fill, 14)
	local title = outlined({ Name = "Level", Text = "", TextSize = 20, Position = UDim2.fromOffset(14, 0), Size = UDim2.new(1, -28, 1, 0), ZIndex = 3, Parent = bar })
	local count = outlined({ Name = "Count", Text = "", TextSize = 16, TextXAlignment = Enum.TextXAlignment.Right, Position = UDim2.fromOffset(14, 0), Size = UDim2.new(1, -28, 1, 0), ZIndex = 3, Parent = bar })

	-- "LEVEL UP!" to the left of the player, clear of the words each game shows in the middle.
	local words = C.frame({ Name = "LevelUp", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.21, 0.42), Size = UDim2.fromOffset(280, 96), Visible = false, Parent = root })
	local wordsScale = Instance.new("UIScale")
	wordsScale.Parent = words
	outlined({ Text = "LEVEL UP!", TextSize = 42, TextColor3 = look.words, TextXAlignment = CENTER, Size = UDim2.new(1, 0, 0, 50), Parent = words })
	local newLevel = outlined({ Name = "NewLevel", Text = "", TextSize = 30, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, 52), Size = UDim2.new(1, 0, 0, 38), Parent = words })

	local function shareOf(info: any): number
		return if info.level >= info.limit then 1 else math.clamp(info.xp / math.max(info.needed, 1), 0, 1)
	end

	local alive = true
	local goal: any = (State.current :: any).levels[kind]
	local level: number = goal.level
	local moving = false
	local shows = 0

	local filling: Tween? = nil
	local function put(share: number, seconds: number)
		filling = Theme.tween(fill, seconds, { Size = UDim2.fromScale(share, 1) }, Enum.EasingStyle.Quad)
	end

	local function canRebirth(): boolean
		return (State.current :: any).rebirth.ready
	end

	local function label()
		title.Text = string.format("%s %d", look.name, level)
		if level == goal.level then
			-- At the limit the bar says so for as long as you train: no XP counts any more.
			count.Text = if goal.level >= goal.limit then (if canRebirth() then "Maxed out! Rebirth to go higher" else "Maxed out!") else Util.commas(goal.xp) .. "/" .. Util.commas(goal.needed) .. " XP"
		end
	end

	local function levelledUp()
		shows += 1
		local this, reached = shows, level
		newLevel.Text = string.format("%s %d", look.name, reached)
		words.Visible = true
		wordsScale.Scale = 0.5
		Theme.tween(wordsScale, 0.3, { Scale = 1 }, Enum.EasingStyle.Back)
		edge.Color = Colors.goldBright
		fill.BackgroundColor3 = Colors.goldBright
		Theme.tween(edge, 0.8, { Color = Colors.white })
		Theme.tween(fill, 0.8, { BackgroundColor3 = look.fill })
		LevelUp.seen(kind, reached)
		task.delay(WORDS_TIME, function()
			if alive and this == shows then
				words.Visible = false
			end
		end)
	end

	-- One level at a time, each filling the bar to the end, until it shows where you are.
	local function catchUp()
		moving = true
		while alive and level < goal.level do
			local seconds = if goal.level - level > 1 then RUSH_TIME else FILL_TIME * 0.7
			put(1, seconds)
			task.wait(seconds)
			if not alive or level >= goal.level then
				break
			end
			level += 1
			local last = filling
			if last then
				last:Cancel() -- or its last frame fills the bar again
			end
			fill.Size = UDim2.fromScale(0, 1)
			label()
			levelledUp()
			if level == goal.level then
				LevelUp.sparkle(kind)
			end
		end
		moving = false
		if alive then
			level = goal.level -- it can only be lower after a rebirth
			label()
			put(shareOf(goal), FILL_TIME)
		end
	end

	LevelUp.live(kind, true)
	label()
	fill.Size = UDim2.fromScale(shareOf(goal), 1)
	local changed = (State.Changed :: any):Connect(function(state: any)
		goal = state.levels[kind]
		if not moving then
			task.spawn(catchUp)
		end
	end)

	return {
		lower = function()
			lowered = true
			place(false)
		end,
		destroy = function()
			if alive then
				alive = false
				changed:Disconnect()
				gui:Destroy()
				LevelUp.live(kind, false) -- shows a level that the bar was still filling up to
			end
		end,
	}
end

return LevelBar
