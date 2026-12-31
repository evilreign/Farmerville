--!strict
-- The level of the stat you are training, live: a bar over the Auto and Leave
-- buttons that fills as each bit of XP is paid, and "LEVEL UP!" the moment it is
-- full. It is on screen from the first round until the last result card closes.
--
--   local bar = LevelBar.new(kind, stage)
--     stage.body()    the body you see yourself as now, or nil: the light of a level goes round it
--     stage.cheer()   play the clip for a level up, if this is a moment for it
-- Once the stat is maxed out no XP counts, so training on is a waste of time. The bar is then red
-- and says what to do, and every NAG_EVERY seconds a red plate at the top says it in full.
--
--   bar.lower()     Auto and Leave are gone: to the bottom, to leave room for the result card
--   bar.destroy()
--
-- The numbers come with the player's state, which the server sends with every
-- payment (LevelService.award), so the bar always agrees with the one in the HUD.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local C = require(script.Parent.Parent.UI.Components)
local DockLayout = require(script.Parent.Parent.UI.DockLayout)
local Theme = require(script.Parent.Parent.UI.Theme)
local LevelUp = require(script.Parent.Parent.LevelUp)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Training"):WaitForChild("Config"))

local Levels = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Levels"))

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
local NAG_EVERY = 20 -- seconds from one "NO XP!" to the next
local NAG_TIME = 5 -- and how long each stays
local NAG = Vector2.new(600, 72)
local LOW = 640 -- a screen lower than this has the sign by the Rebirth button level with it
local RED = Colors.coralDark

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
	Theme.corner(bar, 14)
	local edge = Theme.stroke(bar, Colors.white, 3)
	local fill = C.frame({ Name = "Fill", Size = UDim2.fromScale(0, 1), BackgroundTransparency = 0, BackgroundColor3 = look.fill, Parent = bar })
	Theme.corner(fill, 14)
	local title = outlined({ Name = "Level", Text = "", TextSize = 20, Position = UDim2.fromOffset(14, 0), Size = UDim2.new(1, -28, 1, 0), ZIndex = 3, Parent = bar })
	local count = outlined({ Name = "Count", Text = "", TextSize = 16, TextXAlignment = Enum.TextXAlignment.Right, Position = UDim2.fromOffset(14, 0), Size = UDim2.new(1, -28, 1, 0), ZIndex = 3, Parent = bar })

	outlined({ Text = "LEVEL UP!", TextSize = 52, TextColor3 = look.words, TextXAlignment = CENTER, Size = UDim2.new(1, 0, 0, 58), Parent = words })
	local newLevel = outlined({ Name = "NewLevel", Text = "", TextSize = 36, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, 58), Size = UDim2.new(1, 0, 0, 44), Parent = words })

	-- "NO XP!", under the bar and the words at the top of either game.
	local nag = C.frame({ Name = "NoXp", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 128), Size = UDim2.fromOffset(NAG.X, NAG.Y), BackgroundTransparency = 0.05, BackgroundColor3 = RED, Visible = false, Parent = root })
	Theme.corner(nag, 16)
	Theme.stroke(nag, Colors.white, 3)
	local nagScale = Instance.new("UIScale")
	nagScale.Parent = nag
	local nagFull = 1 -- its scale here
	TrainingUI.fit(root, function(corners, height, width)
		place(corners, height, width)
		nagFull = math.min(1, (width - 24) / NAG.X)
		local middle = width / 2
		if height < LOW and width > height then
			nagFull = math.min(nagFull, 0.85)
			local sign = width - DockLayout.RIGHT_CLEAR - DockLayout.SIGN_WIDTH * DockLayout.rebirthSignScale(width, height) * 1.1
			middle = math.min(middle, sign - 8 - NAG.X / 2 * nagFull)
		end
		nag.Position = UDim2.fromOffset(middle, 128)
		nagScale.Scale = nagFull
	end)
	outlined({ Name = "Title", Text = string.format("NO XP! %s is maxed out", look.name), TextSize = 30, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, 4), Size = UDim2.new(1, 0, 0, 36), Parent = nag })
	local nagLine = outlined({ Name = "Line", Text = "", TextSize = 19, TextColor3 = Colors.goldBright, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, 40), Size = UDim2.new(1, 0, 0, 26), Parent = nag })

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

	local function maxed(): boolean
		return level == goal.level and goal.level >= goal.limit
	end

	-- What to do about being maxed out may change while you train: State.Changed ends up here.
	local function label()
		local wasted = maxed()
		fill.BackgroundColor3 = if wasted then RED else look.fill
		nagLine.Text = if canRebirth() then "You're wasting time here. Rebirth to go higher!" else Levels.trainFirst(Levels.OTHER[kind], goal.limit)
		title.Text = string.format("%s %d", look.name, level)
		if level == goal.level then
			count.Text = if goal.level >= goal.limit then (if canRebirth() then "NO XP! Rebirth to go higher" else string.format("NO XP! Get %s to %d", Levels.NAMES[Levels.OTHER[kind]], goal.limit)) else Util.short(goal.xp) .. "/" .. Util.short(goal.needed) .. " XP"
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
		Theme.tween(fill, 0.8, { BackgroundColor3 = if maxed() then RED else look.fill })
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

	task.spawn(function()
		local since = NAG_EVERY
		while alive and not lowered do
			local show = maxed() and not words.Visible -- after "LEVEL UP!", which can be in its place
			if not show then
				nag.Visible = false
			elseif since >= NAG_EVERY then
				since = 0
				nag.Visible = true
				nagScale.Scale = nagFull * 0.4
				Theme.tween(nagScale, 0.3, { Scale = nagFull }, Enum.EasingStyle.Back)
			elseif since >= NAG_TIME then
				nag.Visible = false
			end
			task.wait(0.25)
			since += 0.25
		end
	end)

	return {
		lower = function()
			lowered = true
			nag.Visible = false -- the result card says it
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
