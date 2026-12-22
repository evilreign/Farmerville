--!strict
-- The training minigames, client side (docs/TRAINING.md). Walk up to a stump
-- or the race sign-up, choose how hard, play, and see what you earned.
--
--   Controller.start()     once, from App
--   Controller.isActive()  a card or a round is on screen
--   Controller.isPlaying()  a round is on screen

local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Training.Config)

local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local Flight = require(script.Parent.Parent.Flight)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local Window = require(script.Parent.Parent.UI.Window)
local Notifications = require(script.Parent.Parent.UI.Notifications)
local Cutscenes = require(script.Parent.Cutscenes)
local RaceGame = require(script.Parent.RaceGame)
local Session = require(script.Parent.Session)
local StumpGame = require(script.Parent.StumpGame)
local TrainingUI = require(script.Parent.TrainingUI)

local Controller = {}

local player = Players.LocalPlayer
local playing = false
local closeCard: (() -> ())? = nil
local started = false
local WALK_AWAY = 16 -- studs from the station before its card closes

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

local function play(part: BasePart, kind: Config.Kind, station: number, tier: number)
	local character, humanoid, root = body()
	if playing or not character or not humanoid or not root then
		return
	end
	if Flight.isFlying() or humanoid.SeatPart then
		Notifications.show("Land and stand up first.", "info")
		return
	end
	playing = true
	setCard(nil)
	local round = Net.call("TrainBegin", { kind = kind, station = station, tier = tier })
	if not round.ok then
		playing = false
		return
	end
	ProximityPromptService.Enabled = false
	local session = Session.new(character, humanoid, root)
	local function finish()
		session:cleanup()
		ProximityPromptService.Enabled = not BuildMode.active
		playing = false
	end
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
		local inputs, won
		if kind == "strength" then
			inputs, won = StumpGame.run(session, round.seed, tier, station)
		else
			inputs, won = RaceGame.run(session, round.seed, tier)
		end
		if not inputs then
			task.spawn(Net.request, "TrainCancel", { token = round.token })
			finish()
			return
		end
		local result = Net.call("TrainResult", { token = round.token, inputs = inputs })
		scene.won = won
		Cutscenes.play("outro", scene)
		finish()
		if result.ok then
			setCard(TrainingUI.result(kind, Config.tiers(kind)[tier].name, result, function()
				openSignUp(part)
			end, function()
				setCard(nil)
			end))
		end
	end)
	if not ok then
		warn("[Farmerville] Training failed:", err)
		task.spawn(Net.request, "TrainCancel", { token = round.token })
		if playing then
			finish()
		end
	end
end

openSignUp = function(part: BasePart)
	local kind = part:GetAttribute("Kind") :: Config.Kind
	local station = part:GetAttribute("Station") :: number
	if playing or BuildMode.active then
		return
	end
	Window.close()
	local info = (State.current.levels :: any)[kind]
	setCard(TrainingUI.signUp(kind, info.level, info.limit, function(tier)
		play(part, kind, station, tier)
	end, function()
		setCard(nil)
	end))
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
end

return Controller
