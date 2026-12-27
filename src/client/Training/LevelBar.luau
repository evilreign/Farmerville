--!strict
-- The level of the stat you are training, live: a bar over the Auto and Leave
-- buttons that fills as each bit of XP is paid, and "LEVEL UP!" the moment it is
-- full. It is on screen from the first round until the last result card closes.
--
--   local bar = LevelBar.new(kind, stage)
--     stage.body()    the body you see yourself as now, or nil: the light of a level goes round it
--     stage.cheer()   play the clip for a level up, if this is a moment for it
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

local BullUI = require(script.Parent.BullUI)
local CardLayout = require(script.Parent.CardLayout)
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
local WORDS_TIME = 1.8 -- seconds "LEVEL UP!" stays after the last level

local WORDS = Vector2.new(340, 104)
local NARROW = 1000 -- a phone held upright has no room beside the player

export type Stage = { body: () -> BasePart?, cheer: () -> () }
export type LevelBar = { lower: () -> (), destroy: () -> () }

local function outlined(props: { [string]: any }): TextLabel
	props.FontFace = Fonts.headingHeavy
	props.TextColor3 = props.TextColor3 or Colors.white
	props.TextWrapped = false
	local label = C.label(props)
	Theme.textStroke(label, Colors.ink, 3, 0)
	return label
end

function LevelBar.new(kind: Config.Kind, stage: Stage?): LevelBar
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
	-- "LEVEL UP!" to the left of the player, clear of the words each game shows in the middle.
	-- Upright it is between the race's bar and those words, or over the bull's head.
	local words = C.frame({ Name = "LevelUp", AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(WORDS.X, WORDS.Y), Visible = false, Parent = root })
	local wordsScale = Instance.new("UIScale")
	wordsScale.Parent = words
	local full = 1 -- the scale of the words here

	local lowered, wide = false, false
	local function standBar()
		bar.Position = UDim2.new(0.5, 0, 1, if lowered or (wide and kind == "strength") then -CardLayout.BAR_UP else -102)
	end
	local function place(corners: boolean, height: number, width: number)
		wide = corners
		full = math.clamp(height / 640, 0.72, 1.1)
		if width < NARROW then
			words.Position = if kind == "strength" then UDim2.fromScale(0.5, 0.42) else UDim2.new(0.5, 0, 0, 190)
		else
			-- Beside the bull's loops, or level with the runner.
			local room = if kind == "strength" then (width - BullUI.loopsWidth(height)) / 2 else width * 0.42
			full = math.min(full, (room - 16) / WORDS.X)
			words.Position = UDim2.new(0, math.min(width * 0.21, room - 8 - WORDS.X / 2 * full), 0.45, 0)
		end
		wordsScale.Scale = full
		standBar()
	end
	TrainingUI.fit(root, place)
	Theme.corner(bar, 14)
	local edge = Theme.stroke(bar, Colors.white, 3)
	local fill = C.frame({ Name = "Fill", Size = UDim2.fromScale(0, 1), BackgroundTransparency = 0, BackgroundColor3 = look.fill, Parent = bar })
	Theme.corner(fill, 14)
	local title = outlined({ Name = "Level", Text = "", TextSize = 20, Position = UDim2.fromOffset(14, 0), Size = UDim2.new(1, -28, 1, 0), ZIndex = 3, Parent = bar })
	local count = outlined({ Name = "Count", Text = "", TextSize = 16, TextXAlignment = Enum.TextXAlignment.Right, Position = UDim2.fromOffset(14, 0), Size = UDim2.new(1, -28, 1, 0), ZIndex = 3, Parent = bar })

	outlined({ Text = "LEVEL UP!", TextSize = 52, TextColor3 = look.words, TextXAlignment = CENTER, Size = UDim2.new(1, 0, 0, 58), Parent = words })
	local newLevel = outlined({ Name = "NewLevel", Text = "", TextSize = 36, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, 58), Size = UDim2.new(1, 0, 0, 44), Parent = words })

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
			-- At the limit the bar says so for as long as you train: no XP counts any more. The same when they have outgrown their upgrades.
			count.Text = if goal.level >= goal.limit then (if canRebirth() then "Maxed out! Rebirth to go higher" else "Maxed out!") elseif goal.slow then "Very slow: upgrade!" else Util.short(goal.xp) .. "/" .. Util.short(goal.needed) .. " XP"
		end
	end

	local function levelledUp()
		shows += 1
		local this, reached = shows, level
		newLevel.Text = string.format("%s %d", look.name, reached)
		words.Visible = true
		wordsScale.Scale = full * 0.4
		Theme.tween(wordsScale, 0.3, { Scale = full }, Enum.EasingStyle.Back)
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
			if level == goal.level and stage then
				LevelUp.shine(kind, stage.body())
				stage.cheer()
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
			standBar()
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
