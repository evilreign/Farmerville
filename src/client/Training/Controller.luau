--!strict
-- The training minigames, client side (docs/TRAINING.md). Walk up to a bull
-- or the race sign-up, buy an upgrade, play, and see what you earned.
--
--
-- What is different per game is in GAMES: run() plays a round, and look.apply(tier,
-- animate) dresses the place up for the tier you own, on your screen only.
--
--   Controller.start()     once, from App
--   Controller.isActive()  a card or a round is on screen
--   Controller.isPlaying()  a round is on screen

local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Training.Config)
local Games = require(Shared.Training.Games)

local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Flight = require(script.Parent.Parent.Flight)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local Window = require(script.Parent.Parent.UI.Window)
local Notifications = require(script.Parent.Parent.UI.Notifications)
local Cutscenes = require(script.Parent.Cutscenes)
local Link = require(script.Parent.Link)
local Session = require(script.Parent.Session)
local TrainingUI = require(script.Parent.TrainingUI)

local Controller = {}

local player = Players.LocalPlayer
local playing = false
local closeCard: (() -> ())? = nil
local started = false
local WALK_AWAY = 16 -- studs from the station before its card closes
local LOOK_SECONDS = 4.6 -- the change of look after an upgrade, before the card comes back
local AUTO_GAP = 1.6 -- between two auto rounds...
local AUTO_GAP_LEVEL = 4.5 -- ...and when there is a level-up to watch

type Game = {
	-- Yields. True when the round was played to the end.
	run: (session: Session.Session, seed: number, tier: number, station: number, link: Link.Link) -> boolean,
	look: { apply: (tier: number, animate: boolean) -> () },
}
local GAMES = {} :: { [Config.Kind]: Game }
do
	local function game_(kind: Config.Kind, runner: string, look: string)
		local a, b = script.Parent:FindFirstChild(runner), script.Parent:FindFirstChild(look)
		if a and b then
			GAMES[kind] = { run = ((require :: any)(a)).run, look = (require :: any)(b) }
		end
	end
	game_("speed", "RaceGame", "RaceLook")
	game_("strength", "BullGame", "BullLook")
end

-- Auto play stays the way you left it until you leave the game.
local auto: { [Config.Kind]: boolean } = { speed = false, strength = false }

function Controller.isActive(): boolean
	return playing or closeCard ~= nil
end

-- A round is on: nothing else may move the player or open a window.
function Controller.isPlaying(): boolean
	return playing
end

local function setCard(close: (() -> ())?)
	local old = closeCard
	closeCard = nil
	if old then
		old()
	end
	closeCard = close
end

local function body(): (Model?, Humanoid?, BasePart?)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if character and humanoid and humanoid.Health > 0 and root and root:IsA("BasePart") then
		return character, humanoid, root
	end
	return nil, nil, nil
end

local openSignUp: (part: BasePart) -> ()

-- One round. Returns the server's answer, or nil if it was cut short.
local function round(kind: Config.Kind, station: number): any
	local character, humanoid, root = body()
	if not character or not humanoid or not root then
		return nil
	end
	local begun = Net.call("TrainBegin", { kind = kind, station = station })
	if not begun.ok then
		return nil
	end
	local tier = begun.tier
	local home = root.CFrame
	local session = Session.new(character, humanoid, root)
	local link = Link.new(kind, begun, auto[kind])
	local total, totalStat = 0, 0
	local overlay = TrainingUI.overlay(kind, auto[kind], function(on)
		auto[kind] = on
		link.auto = on
		link.clear()
	end, function()
		auto[kind] = false
		session.alive = false
	end)
	session.maid:give(overlay.destroy)
	link.Paid:Connect(function(pay)
		total += pay.gained
		totalStat += pay.statGained or 0
		if session.alive then
			overlay.gained(TrainingUI.gainText(kind, pay.statGained, pay.gained), TrainingUI.gainText(kind, if pay.statGained then totalStat else nil, total))
		end
	end)
	link.Broken:Connect(function(message)
		Notifications.show(message, "error")
		session.alive = false
	end)
	local reply: any = nil
	local ok, err = pcall(function()
		local scene: Cutscenes.Scene = {
			kind = kind,
			character = character,
			root = root,
			humanoid = humanoid,
			camera = session.camera,
			station = station,
			tier = tier,
			won = nil,
		}
		Cutscenes.play("intro", scene)
		if GAMES[kind].run(session, begun.seed, tier, station, link) then
			reply = link.finish()
			scene.won = link.sim.won
			Cutscenes.play("outro", scene)
		else
			task.spawn(Net.request, "TrainCancel", { token = begun.token })
		end
	end)
	if not ok then
		warn("[Farmerville] Training failed:", err)
		task.spawn(Net.request, "TrainCancel", { token = begun.token })
	end
	-- Back to where you signed up, so another round can start from there.
	if root.Parent and humanoid.Health > 0 then
		root.CFrame = home
	end
	session:cleanup()
	return if reply and reply.ok then reply else nil
end

local function play(part: BasePart, kind: Config.Kind, station: number)
	local _, humanoid = body()
	if playing or not humanoid then
		return
	end
	if Flight.isFlying() or humanoid.SeatPart then
		Notifications.show("Land and stand up first.", "info")
		return
	end
	setCard(nil)
	playing = true
	ProximityPromptService.Enabled = false
	local reply: any
	while true do
		reply = round(kind, station)
		if not reply or not auto[kind] then
			break
		end
		-- Auto: straight into the next one, unless you walk off.
		Notifications.show(string.format("%s: %s", Config.LINES[kind].title, TrainingUI.gainText(kind, reply.totalStat, reply.total)), "success")
		local until_ = os.clock() + (if reply.levelsGained > 0 then AUTO_GAP_LEVEL else AUTO_GAP)
		while os.clock() < until_ do
			local _, h = body()
			if not h or h.MoveDirection.Magnitude > 0.1 then
				auto[kind] = false
				break
			end
			task.wait()
		end
		if not auto[kind] then
			break
		end
	end
	ProximityPromptService.Enabled = not BuildMode.active
	playing = false
	if reply then
		local title, line = (Games :: any)[kind].describe(reply.result)
		setCard(TrainingUI.result(kind, title, line, reply, function()
			openSignUp(part)
		end, function()
			setCard(nil)
		end))
	end
end

openSignUp = function(part: BasePart)
	local kind = part:GetAttribute("Kind") :: Config.Kind
	local station = part:GetAttribute("Station") :: number
	if playing or BuildMode.active or not GAMES[kind] then
		return
	end
	Window.close()
	local line = Config.LINES[kind]
	local state = State.current :: any
	local info = state.levels[kind]
	setCard(TrainingUI.signUp(kind, {
		tier = state.upgrades[line.id],
		coins = state.coins,
		atLimit = info.level >= info.limit,
		auto = auto[kind],
		onStart = function()
			play(part, kind, station)
		end,
		onUpgrade = function()
			local bought = Net.call("BuyUpgrade", { id = line.id, tier = state.upgrades[line.id] + 1 })
			if bought.ok then
				-- State.Changed starts the change of look; the card would hide it.
				setCard(nil)
				Notifications.show(line.tiers[bought.tier].name .. " is yours!", "success")
				task.delay(LOOK_SECONDS, function()
					local _, _, root = body()
					if root and closeCard == nil and part.Parent and (root.Position - part.Position).Magnitude <= WALK_AWAY then
						openSignUp(part)
					end
				end)
			end
		end,
		onAuto = function(on)
			auto[kind] = on
		end,
		onClose = function()
			setCard(nil)
		end,
	}))
	-- Walking off closes it.
	local mine = closeCard
	task.spawn(function()
		while closeCard == mine and not playing do
			local _, _, root = body()
			if not root or not part.Parent or (root.Position - part.Position).Magnitude > WALK_AWAY then
				setCard(nil)
				break
			end
			task.wait(0.3)
		end
	end)
end

-- Each game's place looks the way its tier does: at once when your data arrives,
-- with a show when you upgrade.
local shownTier: { [string]: number } = {}
local function dress()
	if not State.received then
		return
	end
	for kind, g in GAMES do
		local tier = (State.current :: any).upgrades[Config.LINES[kind].id]
		local before = shownTier[kind]
		if tier ~= before then
			shownTier[kind] = tier
			task.spawn(g.look.apply, tier, before ~= nil)
		end
	end
end

function Controller.start()
	if started then
		return
	end
	started = true
	ProximityPromptService.PromptTriggered:Connect(function(prompt, who)
		if who == player and prompt.Name == "TrainingPrompt" and prompt.Parent and prompt.Parent:IsA("BasePart") then
			openSignUp(prompt.Parent)
		end
	end)
	local changed: any = State.Changed
	changed:Connect(dress)
	dress()
end

return Controller
