--!strict
-- The training minigames, server side (docs/TRAINING.md).
--
-- A round is a seed and a tier picked here. The client plays it and sends back
-- only what was pressed and when. The server plays the same round again from
-- that (Shared/Training/StumpPull and RoosterRace) and works out the score and
-- the XP itself, so there is no score to fake.
--
-- Requests:
--   TrainBegin  { kind, station, tier } -> { token, seed, tier }
--   TrainResult { token, inputs }       -> { won, stars, score, detail, gained, level, levelsGained, atLimit, limit }
--   TrainCancel { token }
--
--   TrainingService.Finished   BindableEvent: (player, kind, tier, result)

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local TrainingShared = Shared:WaitForChild("Training")
local Config = require(TrainingShared:WaitForChild("Config"))
local StumpPull = require(TrainingShared:WaitForChild("StumpPull"))
local RoosterRace = require(TrainingShared:WaitForChild("RoosterRace"))

local LevelService = require(script.Parent.LevelService)
local Net = require(script.Parent.Net)

local TrainingService = {}

TrainingService.Finished = Instance.new("BindableEvent")

type Round = { token: number, kind: Config.Kind, station: number, tier: number, seed: number, began: number }

local RESULT_SECONDS = 4 -- how long the result shows before the level-up animation may play

local rounds: { [Player]: Round } = {}
local lastEnd: { [Player]: number } = {}
local nextToken = 0
local seeds = Random.new()

local function findStation(kind: string, index: number): BasePart?
	for _, part in CollectionService:GetTagged("FV_TrainingStation") do
		if part:IsA("BasePart") and part:GetAttribute("Kind") == kind and part:GetAttribute("Station") == index then
			return part
		end
	end
	return nil
end

local function stop(player: Player, busyFor: number)
	local round = rounds[player]
	if not round then
		return
	end
	rounds[player] = nil
	lastEnd[player] = os.clock()
	local function free()
		if not rounds[player] then
			player:SetAttribute(Config.BUSY_ATTRIBUTE, nil)
		end
	end
	if busyFor > 0 then
		task.delay(busyFor, free)
	else
		free()
	end
end

local function begin(player: Player, payload: any): any
	local kind = payload.kind
	if kind ~= "strength" and kind ~= "speed" then
		return Net.fail("That training doesn't exist.")
	end
	local index = Net.check.int(payload.station, 1, 100)
	local station = index and findStation(kind, index)
	local tierIndex = Net.check.int(payload.tier, 1, #Config.tiers(kind))
	if not index or not station or not tierIndex then
		return Net.fail("That training doesn't exist.")
	end
	local info = LevelService.info(player, kind)
	local tier = Config.tiers(kind)[tierIndex]
	if not info or info.level < tier.level then
		return Net.fail(string.format("%s needs %s level %d.", tier.name, kind, tier.level))
	end
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not (root and root:IsA("BasePart") and humanoid and humanoid.Health > 0) then
		return Net.fail("You can't train right now.")
	end
	if (root.Position - station.Position).Magnitude > Config.REACH then
		return Net.fail("Walk up to it first.")
	end
	if os.clock() - (lastEnd[player] or 0) < Config.COOLDOWN then
		return Net.fail("Catch your breath first.")
	end
	-- Everyone can race at once, but a stump takes one person at a time.
	if kind == "strength" then
		for other, round in rounds do
			if other ~= player and round.kind == "strength" and round.station == index and os.clock() - round.began < Config.ROUND_LIMIT then
				return Net.fail("Someone is pulling this one. Try the next stump.")
			end
		end
	end
	nextToken += 1
	local round: Round = {
		token = nextToken,
		kind = kind,
		station = index,
		tier = tierIndex,
		seed = seeds:NextInteger(1, 2 ^ 31 - 1),
		began = os.clock(),
	}
	rounds[player] = round
	player:SetAttribute(Config.BUSY_ATTRIBUTE, true)
	task.delay(Config.ROUND_LIMIT, function()
		if rounds[player] == round then
			stop(player, 0)
		end
	end)
	return { ok = true, noStateChange = true, token = round.token, seed = round.seed, tier = tierIndex }
end

local function finish(player: Player, payload: any): any
	local round = rounds[player]
	if not round or payload.token ~= round.token then
		return Net.fail("That round is already over.")
	end
	if type(payload.inputs) ~= "table" then
		stop(player, 0)
		return Net.fail("That round couldn't be checked, so it doesn't count.")
	end
	local replay: any = if round.kind == "strength" then StumpPull.replay else RoosterRace.replay
	local result = replay(round.seed, round.tier, payload.inputs)
	local elapsed = os.clock() - round.began
	local length = if result then result.ticks * Config.TICK + Config.COUNTDOWN else 0
	if not result or elapsed < length - Config.EARLY_SLACK or elapsed > length + Config.LATE_SLACK then
		stop(player, 0)
		return Net.fail("That round couldn't be checked, so it doesn't count.")
	end
	local award = LevelService.award(player, round.kind, Config.baseXp(round.kind, round.tier, result))
	stop(player, RESULT_SECONDS)
	TrainingService.Finished:Fire(player, round.kind, round.tier, result)
	return {
		ok = true,
		noStateChange = true, -- award has already pushed it
		won = result.won,
		stars = Config.stars(result),
		score = result.score,
		detail = result.detail,
		gained = award.gained or 0,
		level = award.level,
		limit = award.limit,
		levelsGained = award.levelsGained or 0,
		atLimit = award.atLimit == true,
	}
end

local function cancel(player: Player, payload: any): any
	local round = rounds[player]
	if round and payload.token == round.token then
		stop(player, 0)
	end
	return { ok = true, noStateChange = true }
end

function TrainingService.start()
	Net.register("TrainBegin", begin)
	Net.register("TrainResult", finish)
	Net.register("TrainCancel", cancel)
	Players.PlayerRemoving:Connect(function(player)
		rounds[player] = nil
		lastEnd[player] = nil
	end)
end

return TrainingService
