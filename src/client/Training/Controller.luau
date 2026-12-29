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
--   Controller.training()   the stat of the round on screen, or nil
--   Controller.hasCard()    the card before a round, or the one with its result, is open
--   Controller.leave()     as if you pressed Leave, and closes the card; yields until it's over

local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Training.Config)
local Games = require(Shared.Training.Games)
local Models = require(Shared.Training.Models)
local Levels = require(Shared.Config.Levels)
local Upgrades = require(Shared.Config.Upgrades)

local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Flight = require(script.Parent.Parent.Flight)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local Building = require(script.Parent.Parent.Build.Building)
local Window = require(script.Parent.Parent.UI.Window)
local Notifications = require(script.Parent.Parent.UI.Notifications)
local HotbarShown = require(script.Parent.Parent.UI.HotbarShown)
local Cutscenes = require(script.Parent.Cutscenes)
local LevelBar = require(script.Parent.LevelBar)
local Link = require(script.Parent.Link)
local RaceWatch = require(script.Parent.RaceWatch)
local Session = require(script.Parent.Session)
local TrainingUI = require(script.Parent.TrainingUI)

local Controller = {}

local player = Players.LocalPlayer
local playing = false
local current: Config.Kind? = nil -- while playing: which game
local closeCard: (() -> ())? = nil
local leaveRound: (() -> ())? = nil -- while playing: what the Leave button does
local started = false
local WALK_AWAY = 16 -- studs from the station before its card closes
local CHEER = "LevelUp_Run" -- a level up during a round: only the arms, so it breaks no stride
local LOOK_SECONDS = 4.6 -- the change of look after an upgrade, before the card comes back
-- On auto a game runs from round to round by itself (Link.again). This is for one that
-- couldn't: until the server has seen them back at the start, or it says no.
local AUTO_GAP = 0.4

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

-- Auto starts the next round when one ends. You still play it yourself. It stays the
-- way you left it until you press Leave.
local auto: { [Config.Kind]: boolean } = { speed = false, strength = false }

function Controller.isActive(): boolean
	return playing or closeCard ~= nil
end

-- A round is on: nothing else may move the player or open a window.
function Controller.isPlaying(): boolean
	return playing
end

function Controller.training(): Config.Kind?
	return if playing then current else nil
end

function Controller.hasCard(): boolean
	return closeCard ~= nil
end

local function setCard(close: (() -> ())?)
	local old = closeCard
	closeCard = nil
	if old then
		old()
	end
	closeCard = close
end

function Controller.leave()
	while playing do
		if leaveRound then
			leaveRound()
		end
		task.wait()
	end
	setCard(nil)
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

local function maxedAdvice(kind: Config.Kind): string?
	local levels = (State.current :: any).levels
	return Levels.maxedAdvice(levels, State.current.rebirth.count, kind)
end

local openSignUp: (part: BasePart) -> ()
local quiet = false -- an admin is leafing through the tiers: no show for each

-- The buttons that stay up from the first round to the last, and what they act on.
type Stay = { overlay: TrainingUI.Overlay, left: boolean, session: Session.Session?, link: Link.Link? }

-- One round, or on auto one after another without a break. Returns the server's
-- answer to the last one, or nil if it was cut short.
local function round(kind: Config.Kind, station: number, stay: Stay): any
	local character, humanoid, root = body()
	if not character or not humanoid or not root then
		return nil
	end
	local begun = Net.call("TrainBegin", { kind = kind, station = station })
	if not begun.ok then
		return nil
	end
	local tier = begun.tier
	if kind == "speed" then
		Models.preload(tier)
	end
	local home = root.CFrame
	local session = Session.new(character, humanoid, root)
	local link = Link.new(kind, begun, auto[kind])
	local overlay = stay.overlay
	stay.session, stay.link = session, link
	session:track(CHEER) -- so that it has downloaded by then
	if stay.left then
		session.alive = false
	end
	link.Paid:Connect(function(pay)
		if session.alive then
			overlay.gained(TrainingUI.gainText(pay.gained)) -- LevelBar shows the rest
		end
	end)
	-- Auto: that one is done and the next is already running.
	link.Finished:Connect(function(reply)
		if reply.total <= 0 then
			return -- maxed out: the level bar says so, and a message every round would be too much
		end
		Notifications.show(string.format("%s: %s", Config.LINES[kind].title, TrainingUI.gainText(reply.total)), "success")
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
			link.cancel()
		end
	end)
	if not ok then
		warn("[Farmerville] Training failed:", err)
		link.cancel()
	end
	-- Back to where you signed up, so another round can start from there.
	if root.Parent and humanoid.Health > 0 then
		root.CFrame = home
	end
	session:cleanup()
	stay.session, stay.link = nil, nil
	return if reply and reply.ok then reply else nil
end

local play: (part: BasePart, kind: Config.Kind, station: number) -> ()
play = function(part, kind, station)
	local _, humanoid = body()
	if playing or not humanoid then
		return
	end
	if Flight.isFlying() or humanoid.SeatPart then
		Notifications.show("Land and stand up first.", "info")
		return
	end
	setCard(nil)
	Building.stop()
	playing, current = true, kind
	ProximityPromptService.Enabled = false
	-- The tool bar sits where Auto and Leave go.
	local tools = HotbarShown.get()
	HotbarShown.set(false)
	local stay = { left = false } :: any
	local function onStage(): Session.Session?
		local session = stay.session
		return if session and session.alive then session else nil
	end
	local levelBar = LevelBar.new(kind, {
		body = function()
			local session, _, _, root = onStage(), body()
			return if session then session:body() else root
		end,
		-- Not over the clip that ends a round, or before the first step of one.
		cheer = function()
			local session, link = onStage(), stay.link
			if session and link and link.sim.tick > 0 and not link.sim.done then
				session:overlay(CHEER, 0.1)
			end
		end,
	})
	local function leave()
		auto[kind] = false
		stay.left = true
		if stay.session then
			stay.session.alive = false
		end
	end
	leaveRound = leave
	stay.overlay = TrainingUI.overlay(kind, auto[kind], function(on)
		auto[kind] = on
		if stay.link then
			stay.link.auto = on
		end
	end, leave)
	local reply: any
	local thrown = false
	while true do
		local _, _, before = body()
		local home = if before then before.CFrame else CFrame.identity
		reply = round(kind, station, stay)
		if not reply or not auto[kind] then
			break
		end
		if kind == "strength" and not reply.result.won then
			thrown = true -- bucked off: that ends Auto, and they have to walk up and start again
			auto[kind] = false
			break
		end
		-- Auto: straight into the next one.
		if reply.total > 0 then
			Notifications.show(string.format("%s: %s", Config.LINES[kind].title, TrainingUI.gainText(reply.total)), "success")
		end
		local until_ = os.clock() + AUTO_GAP
		while os.clock() < until_ and auto[kind] and body() do
			task.wait()
		end
		local _, _, root = body()
		if not auto[kind] or not root then
			break
		end
		-- Keys held from the last round may have walked you off.
		if (root.Position - home.Position).Magnitude > 8 then
			root.CFrame = home
			task.wait(0.4) -- until the server has seen it
		end
	end
	stay.overlay.destroy()
	ProximityPromptService.Enabled = true
	leaveRound = nil
	playing = false
	if thrown then
		levelBar.destroy()
		HotbarShown.set(tools)
		Notifications.show(if reply.total > 0 then string.format("Bucked off! Auto is off. %s", TrainingUI.gainText(reply.total)) else "Bucked off! Auto is off.", "info")
	elseif reply then
		local title, line = (Games :: any)[kind].describe(reply.result)
		levelBar.lower()
		-- The bar stays with the card: the last XP comes in just before it opens.
		reply.maxed = maxedAdvice(kind)
		local close = TrainingUI.result(kind, title, line, reply, function()
			play(part, kind, station) -- straight into the next round
		end, function()
			setCard(nil)
		end)
		setCard(function()
			close()
			levelBar.destroy()
			HotbarShown.set(tools) -- the bar and the card had its place
		end)
	else
		levelBar.destroy()
		HotbarShown.set(tools)
		-- It didn't start, or broke off: the card is back at once for another try.
		if not stay.left and body() then
			openSignUp(part)
		end
	end
end

openSignUp = function(part: BasePart)
	local kind = part:GetAttribute("Kind") :: Config.Kind
	local station = part:GetAttribute("Station") :: number
	if playing or not GAMES[kind] then
		return
	end
	Building.stop()
	Window.close()
	local line = Config.LINES[kind]
	local state = State.current :: any
	if kind == "speed" then
		Models.preload(state.upgrades[line.id]) -- they are likely to start: also after an upgrade
	end
	setCard(TrainingUI.signUp(kind, {
		tier = state.upgrades[line.id],
		coins = state.coins,
		boost = state.trainingBoost[kind],
		maxed = maxedAdvice(kind),
		auto = auto[kind],
		onStart = function()
			play(part, kind, station)
		end,
		onUpgrade = function()
			local bought = Net.call("BuyUpgrade", { id = line.id, tier = state.upgrades[line.id] + 1 })
			if bought.ok then
				-- State.Changed starts the change of look; the card would hide it.
				setCard(nil)
				Notifications.show(string.format("%s is yours! %s.", line.tiers[bought.tier].name, Upgrades.xpStep(line, bought.tier) or ""), "success")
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
		onCycle = if state.isAdmin
			then function(step)
				local count = #line.tiers
				local next_ = ((State.current :: any).upgrades[line.id] - 1 + step) % count + 1
				quiet = true
				local done = Net.call("TrainSetTier", { kind = kind, tier = next_ })
				task.wait(0.1) -- the new tier arrives with the state
				quiet = false
				if done.ok and closeCard and not playing then
					openSignUp(part)
				end
			end
			else nil,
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
			task.spawn(g.look.apply, tier, before ~= nil and not quiet)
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
	-- The result card has the tool bar hidden, which build mode puts back as it found it.
	BuildMode.onStart = function()
		setCard(nil)
	end
	RaceWatch.start()
	local changed: any = State.Changed
	changed:Connect(dress)
	dress()
end

return Controller
