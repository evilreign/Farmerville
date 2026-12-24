--!strict
-- The training minigames, server side (docs/TRAINING.md).
--
-- A round is a seed picked here and the tier the player has bought. The client
-- plays it and sends only what was pressed and when, a second or so at a time. The
-- server plays the same round along from that (Shared/Training/RoosterRace and
-- BullRide), pays the XP for each step of the way as it is earned, and so has no
-- score to be faked. Whatever has been paid stays paid if a round is cut short.
--
-- Requests:
--   TrainBegin  { kind, station }        -> { token, seed, tier }
--   TrainStep   { token, tick, inputs }  -> pay
--   TrainResult { token, tick, inputs }  -> pay + { result, stars, total, totalStat, levelsGained }
--   TrainCancel { token }
--   TrainSetTier { kind, tier }          admins only: switch to any tier, free
-- inputs is { tick, input, tick, input, ... } since the last request; tick is how
-- far the client has got. pay is { gained, statGained, level, atLimit }.
--
--   TrainingService.Finished   BindableEvent: (player, kind, tier, result)

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local TrainingShared = Shared:WaitForChild("Training")
local Config = require(TrainingShared:WaitForChild("Config"))
local Games = require(TrainingShared:WaitForChild("Games"))

local AdminList = require(script.Parent.AdminList)
local LevelService = require(script.Parent.LevelService) :: any
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local TrainingService = {}

TrainingService.Finished = Instance.new("BindableEvent")

type Round = {
	token: number,
	kind: Config.Kind,
	station: BasePart,
	tier: number,
	sim: any,
	began: number,
	paid: number, -- share of the full XP paid so far
	total: number, -- XP, multipliers included
	totalStat: number,
	levelsGained: number,
}

local RESULT_SECONDS = 4 -- how long the result shows before the level-up animation may play
local MAX_BATCH = 300 -- steps in one request (10 seconds)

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
	if round.kind == "strength" then
		round.station:SetAttribute("Rider", nil)
	end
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
	local rules = if type(kind) == "string" then (Games :: any)[kind] else nil
	local index = Net.check.int(payload.station, 1, 100)
	local station = rules and index and findStation(kind, index)
	if not rules or not station then
		return Net.fail("That training doesn't exist.")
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
	-- Everyone can race at once, but a bull takes one rider at a time.
	if kind == "strength" then
		for other, round in rounds do
			if other ~= player and round.station == station then
				return Net.fail("Someone is riding this one. Try the next bull.")
			end
		end
	end
	stop(player, 0)
	local tier = PlayerData.get(player).upgrades[Config.LINES[kind :: Config.Kind].id]
	local seed = seeds:NextInteger(1, 2 ^ 31 - 1)
	nextToken += 1
	local round: Round = {
		token = nextToken,
		kind = kind,
		station = station,
		tier = tier,
		sim = rules.new(seed, tier),
		began = os.clock(),
		paid = 0,
		total = 0,
		totalStat = 0,
		levelsGained = 0,
	}
	rounds[player] = round
	player:SetAttribute(Config.BUSY_ATTRIBUTE, true)
	if kind == "strength" then
		-- Everyone else's screen makes the bull buck from these.
		station:SetAttribute("RideSeed", seed)
		station:SetAttribute("RideTier", tier)
		station:SetAttribute("RideBegan", workspace:GetServerTimeNow())
		station:SetAttribute("Rider", player.UserId)
	end
	task.delay(Config.ROUND_LIMIT, function()
		if rounds[player] == round then
			stop(player, 0)
		end
	end)
	return { ok = true, noStateChange = true, token = round.token, seed = seed, tier = tier }
end

-- Plays the round on to `tick` with what was pressed. False if that can't be
-- what happened.
local function advance(round: Round, tick: any, inputs: any): boolean
	local sim = round.sim
	local to = Net.check.int(tick, sim.tick, sim.tick + MAX_BATCH)
	if not to or type(inputs) ~= "table" or #inputs % 2 ~= 0 or #inputs > MAX_BATCH * 2 then
		return false
	end
	local played = os.clock() - round.began - Config.COUNTDOWN - to * Config.TICK
	if played < -Config.EARLY_SLACK or played > Config.LATE_SLACK then
		return false
	end
	local last = sim.tick
	for i = 1, #inputs, 2 do
		local at = Net.check.int(inputs[i], last + 1, to)
		if not at or not Net.check.int(inputs[i + 1], 0, 9) then
			return false
		end
		last = at
	end
	local i = 1
	while sim.tick < to and not sim.done do
		local input: number? = nil
		if inputs[i] == sim.tick + 1 then
			input = inputs[i + 1]
			i += 2
		end
		sim:step(input)
	end
	return true
end

-- Pays for what has been earned since the last time.
local function pay(player: Player, round: Round): any
	local share = round.sim.share
	local award = LevelService.award(player, round.kind, Config.fullXp(round.kind, round.tier) * math.max(0, share - round.paid))
	round.paid = share
	round.total += award.gained or 0
	round.totalStat += award.statGained or 0
	round.levelsGained += award.levelsGained or 0
	return {
		ok = true,
		noStateChange = true, -- award has already pushed it
		gained = award.gained or 0,
		statGained = award.statGained,
		level = award.level,
		atLimit = award.atLimit == true,
	}
end

local function step(player: Player, payload: any): any
	local round = rounds[player]
	if not round or payload.token ~= round.token then
		return Net.fail("That round is already over.")
	end
	if not advance(round, payload.tick, payload.inputs) then
		stop(player, 0)
		return Net.fail("That round couldn't be followed, so it stopped here.")
	end
	return pay(player, round)
end

local function finish(player: Player, payload: any): any
	local reply = step(player, payload)
	local round = rounds[player]
	if not reply.ok or not round then
		return reply
	end
	if not round.sim.done then
		stop(player, 0)
		return Net.fail("That round stopped early. You keep what you earned.")
	end
	local result = round.sim:result()
	-- A level-up may play as soon as an auto round is over: no card is in its way.
	stop(player, if payload.auto == true then 0 else RESULT_SECONDS)
	TrainingService.Finished:Fire(player, round.kind, round.tier, result)
	reply.result = result
	reply.stars = Config.stars(result)
	reply.total = round.total
	reply.totalStat = if reply.statGained then round.totalStat else nil
	reply.levelsGained = round.levelsGained
	return reply
end

local function cancel(player: Player, payload: any): any
	local round = rounds[player]
	if round and payload.token == round.token then
		stop(player, 0)
	end
	return { ok = true, noStateChange = true }
end

local function setTier(player: Player, payload: any): any
	if not AdminList.isAdmin(player) then
		return Net.fail("Only admins can do that.")
	end
	local line = if type(payload.kind) == "string" then (Config.LINES :: any)[payload.kind] else nil
	local tier = line and Net.check.int(payload.tier, 1, #line.tiers)
	if not tier then
		return Net.fail("That tier doesn't exist.")
	end
	PlayerData.get(player).upgrades[line.id] = tier
	return { ok = true, tier = tier }
end

function TrainingService.start()
	Net.register("TrainSetTier", setTier)
	Net.register("TrainBegin", begin)
	Net.register("TrainStep", step)
	Net.register("TrainResult", finish)
	Net.register("TrainCancel", cancel)
	Players.PlayerRemoving:Connect(function(player)
		stop(player, 0)
		lastEnd[player] = nil
	end)
end

return TrainingService
