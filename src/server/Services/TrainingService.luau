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
--   TrainBegin  { kind, station }        -> { token, seed, tier, next }
--   TrainStep   { token, tick, inputs, auto }  -> pay
--   TrainResult { token, tick, inputs }  -> pay + { result, stars, total, levelsGained }
--                 with again = true (auto) the next round is already on, and the
--                 reply has the `next` of that one
--   TrainCancel { token }
--   TrainPause  { token, tick, on }      stops the round's clock, and starts it again: while a
--                 tip of the tutorial is up, so only for a player who is still in it
--   TrainSetTier { kind, tier }          admins only: switch to any tier, free
-- inputs is { tick, input, tick, input, ... } since the last request; tick is how
-- far the client has got. pay is { gained, level, atLimit }. next is { token, seed }
-- of the round that would follow, so auto can go on without waiting for the server.
--
--   TrainingService.Finished   BindableEvent: (player, kind, tier, result)

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Riding = require(Shared:WaitForChild("Riding"))
local Tutorial = require(Shared:WaitForChild("Config"):WaitForChild("Tutorial"))
local TrainingShared = Shared:WaitForChild("Training")
local Config = require(TrainingShared:WaitForChild("Config"))
local Games = require(TrainingShared:WaitForChild("Games"))
local RoosterRace = require(TrainingShared:WaitForChild("RoosterRace"))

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
	began: number, -- when its first step was due
	late: number, -- how far behind that the player's steps come in
	ends: number, -- when it is dropped if nobody has finished it
	pausedAt: number?,
	pauses: number, -- so far
	next: { token: number, seed: number },
	told: { pace: number, began: number }?, -- a ride: what watchers were told last
	marks: { string }, -- a ride: how its last few bucks went
	paid: number, -- share of the full XP paid so far
	total: number, -- XP, multipliers included
	levelsGained: number,
}

local RESULT_SECONDS = 4 -- how long the result shows before the level-up animation may play
local LATE_CHANGE = 0.1 -- seconds a race or ride may be off before watchers are told
-- A little more than a tip stays up by itself (client Tutorial/Tips), and more than there are tips.
local PAUSE_LIMIT, MAX_PAUSES = 70, 10
local LESSONS = { speed = "race", strength = "bull" } -- the tutorial's steps for them
local MAX_BATCH = 300 -- steps in one request (10 seconds)

local rounds: { [Player]: Round } = {}
-- Where a player's last round was, and when it ended. The round has only just put them back
-- there, and it can take the server a moment to see it.
local lastPlace: { [Player]: { station: BasePart, at: number } } = {}
local PUT_BACK_SECONDS = 3
local lastSeed: { [Player]: number } = {} -- of a race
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
	lastPlace[player] = { station = round.station, at = os.clock() }
	if round.kind == "strength" then
		round.station:SetAttribute("Rider", nil)
		round.station:SetAttribute("RidePaused", nil)
	else
		player:SetAttribute("Race", nil)
		player:SetAttribute("RaceNext", nil)
		player:SetAttribute("RacePaused", nil)
		player:SetAttribute("RaceHeat", nil)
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

-- Seeds take turns at being odd and even: that is which half of the way round Farmerville
-- a race runs (RoosterRace.half), and on auto the next one goes on where the last one ended.
local function ticket(after: number?): { token: number, seed: number }
	nextToken += 1
	local seed = seeds:NextInteger(1, 2 ^ 31 - 2)
	if after and seed % 2 == after % 2 then
		seed += 1
	end
	return { token = nextToken, seed = seed }
end

-- Tells other players' screens when a race's rooster set off (client Training/RaceWatch).
local function tellRace(player: Player, round: Round)
	player:SetAttribute("RaceBegan", workspace:GetServerTimeNow() + round.began + round.late - os.clock())
end

-- And whether they are on a hot streak, and what it pays extra.
local function tellHeat(player: Player, sim: any)
	local heat = if sim.streak >= RoosterRace.HOT then sim:bonus() else nil
	if player:GetAttribute("RaceHeat") ~= heat then
		player:SetAttribute("RaceHeat", heat)
	end
end

-- The same for everyone who sees a bull being ridden (client Training/BullLook): how fast it goes
-- now, and when it would have begun to be where it is, had it gone that fast all along.
local function tellRide(round: Round)
	local sim = round.sim
	local pace = 1 + sim:bonus()
	-- What it hears from the rider is this late, and watchers go by what it has heard.
	local began = round.began + round.late + (sim.tick - sim.pos / pace) * Config.TICK
	local told = round.told
	if told and told.pace == pace and math.abs(told.began - began) <= LATE_CHANGE then
		return
	end
	round.told = { pace = pace, began = began }
	round.station:SetAttribute("RidePace", pace)
	round.station:SetAttribute("RideBegan", workspace:GetServerTimeNow() + began - os.clock() - Config.COUNTDOWN)
end

-- And how its last few bucks went, which shows over the rider (client Training/WatchArrows):
-- "7:p1,g-4,m8" is seven judged so far, the last of them a miss. The letter is the first one of
-- BullRide's event (perfect, good, early, wrong, missed), the number how far past the buck the
-- press was, in ticks at normal speed.
local LAST_MARKS = 8 -- a combo has up to five, and all of them can come at once
local function tellMarks(round: Round)
	round.station:SetAttribute("RideStreak", round.sim.streak) -- bucks in a row, those of the rides before on Auto too
	round.station:SetAttribute("RideMarks", (round.sim.at - 1) .. ":" .. table.concat(round.marks, ","))
end

-- `began` is when its first step is due, by os.clock().
local function start(player: Player, kind: Config.Kind, station: BasePart, tier: number, this: { token: number, seed: number }, sim: any, began: number, again: boolean, late: number): Round
	local round: Round = {
		token = this.token,
		kind = kind,
		station = station,
		tier = tier,
		sim = sim,
		began = began,
		late = late,
		ends = os.clock() + Config.ROUND_LIMIT,
		pausedAt = nil,
		pauses = 0,
		told = nil,
		marks = {},
		next = ticket(this.seed),
		paid = 0,
		total = 0,
		levelsGained = 0,
	}
	rounds[player] = round
	player:SetAttribute(Config.BUSY_ATTRIBUTE, true)
	if kind == "strength" then
		-- Everyone else's screen makes the bull buck from these. A new RideBegan with a new
		-- RideSeed is a new ride, so it comes after what describes it.
		station:SetAttribute("RideMarks", "")
		station:SetAttribute("RideStreak", sim.streak)
		station:SetAttribute("RideAgain", again) -- it carries on from the last one (auto)
		station:SetAttribute("RideSeed", this.seed)
		station:SetAttribute("RideTier", tier)
		tellRide(round)
		station:SetAttribute("Rider", player.UserId)
	else
		lastSeed[player] = this.seed
		player:SetAttribute("RaceTier", tier)
		player:SetAttribute("RaceSeed", this.seed)
		player:SetAttribute("RaceNext", if again then round.next.seed else nil)
		player:SetAttribute("RaceRolling", again) -- it carries on from the last one (auto)
		tellRace(player, round)
		player:SetAttribute("Race", this.token) -- last: a new number is a new race
	end
	task.spawn(function()
		while rounds[player] == round do
			local left = round.ends - os.clock()
			if left <= 0 then
				stop(player, 0)
			else
				task.wait(left)
			end
		end
	end)
	return round
end

local function isUp(player: Player): boolean
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	return humanoid ~= nil and humanoid.Health > 0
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
	if player:GetAttribute(Riding.RIDING) or player:GetAttribute(Riding.WITH) then
		return Net.fail("Get off your animal first.")
	end
	-- A round that is still on ends below: word that they left it can come after this.
	local current, last = rounds[player], lastPlace[player]
	local putBack = (current ~= nil and current.station == station) or (last ~= nil and last.station == station and os.clock() - last.at < PUT_BACK_SECONDS)
	if not putBack and (root.Position - station.Position).Magnitude > Config.REACH then
		return Net.fail("Walk up to it first.")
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
	local this = ticket(if kind == "speed" then lastSeed[player] else nil)
	local round = start(player, kind :: Config.Kind, station, tier, this, rules.new(this.seed, tier), os.clock() + Config.COUNTDOWN, false, 0)
	return { ok = true, noStateChange = true, token = this.token, seed = this.seed, tier = tier, next = round.next }
end

-- Plays the round on to `tick` with what was pressed. False if that can't be
-- what happened.
local function advance(player: Player, round: Round, tick: any, inputs: any): boolean
	local sim = round.sim
	local to = Net.check.int(tick, sim.tick, sim.tick + MAX_BATCH)
	if not to or type(inputs) ~= "table" or #inputs % 2 ~= 0 or #inputs > MAX_BATCH * 2 then
		return false
	end
	local played = (round.pausedAt or os.clock()) - round.began - to * Config.TICK
	if played < -Config.EARLY_SLACK or played > Config.LATE_SLACK then
		return false
	end
	local late = math.max(0, played)
	if math.abs(late - round.late) > LATE_CHANGE then
		round.late = late
		if round.kind == "speed" then
			tellRace(player, round)
		end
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
	local judged = false
	while sim.tick < to and not sim.done do
		local input: number? = nil
		if inputs[i] == sim.tick + 1 then
			input = inputs[i + 1]
			i += 2
		end
		sim:step(input)
		if round.kind == "strength" then
			for _, event in sim.events do
				if event.buck then
					judged = true
					table.insert(round.marks, string.sub(event.kind, 1, 1) .. math.round(sim.pos - event.buck.tick))
					if #round.marks > LAST_MARKS then
						table.remove(round.marks, 1)
					end
				end
			end
		end
	end
	if round.kind == "strength" then
		if judged then
			tellMarks(round)
		end
		if not sim.done then
			tellRide(round) -- a streak or a mistake has changed its speed
		end
	end
	if round.kind == "speed" then
		tellHeat(player, sim)
	end
	return true
end

-- Pays for what has been earned since the last time.
local function pay(player: Player, round: Round): any
	local share = round.sim.share
	local award = LevelService.award(player, round.kind, Config.fullXp(round.kind, round.tier) * math.max(0, share - round.paid))
	round.paid = share
	round.total += award.gained or 0
	round.levelsGained += award.levelsGained or 0
	return {
		ok = true,
		noStateChange = true, -- award has already pushed it
		gained = award.gained or 0,
		level = award.level,
		atLimit = award.atLimit == true,
	}
end

local function step(player: Player, payload: any): any
	local round = rounds[player]
	if not round or payload.token ~= round.token then
		return Net.fail("That round is already over.")
	end
	if not advance(player, round, payload.tick, payload.inputs) then
		stop(player, 0)
		return Net.fail("That round couldn't be followed, so it stopped here.")
	end
	if round.kind == "speed" then
		-- Watchers put up the next course before this race is over (client Training/RaceWatch).
		local following = if payload.auto == true then round.next.seed else nil
		if player:GetAttribute("RaceNext") ~= following then
			player:SetAttribute("RaceNext", following)
		end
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
	if payload.again == true and isUp(player) and (round.kind ~= "strength" or round.sim.won) then
		-- Auto: the player is already in the next round. It was due the moment this one
		-- ended, not when word of that got here.
		local now = os.clock()
		local began = math.clamp(round.began + round.sim.tick * Config.TICK, now - Config.JITTER, now)
		local sim = (Games :: any).follow(round.kind, round.sim, round.next.seed, round.tier)
		reply.next = start(player, round.kind, round.station, round.tier, round.next, sim, began, true, round.late).next
	else
		-- An auto round has no result card to wait for.
		stop(player, if payload.auto == true then 0 else RESULT_SECONDS)
	end
	TrainingService.Finished:Fire(player, round.kind, round.tier, result)
	reply.result = result
	reply.stars = Config.stars(result)
	reply.total = round.total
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

local function pause(player: Player, payload: any): any
	local round = rounds[player]
	if not round or payload.token ~= round.token then
		return Net.fail("That round is already over.")
	end
	local now = os.clock()
	local since = round.pausedAt
	if payload.on == true then
		if since then
			return { ok = true, noStateChange = true }
		end
		if round.pauses >= MAX_PAUSES or not Tutorial.teaches(PlayerData.get(player).tutorial.step, LESSONS[round.kind]) then
			return Net.fail("You can't pause now.")
		end
		round.pauses += 1
		round.pausedAt = now
		round.ends += PAUSE_LIMIT
		local shown = workspace:GetServerTimeNow()
		if round.kind == "strength" then
			round.station:SetAttribute("RidePaused", shown)
		else
			player:SetAttribute("RacePaused", shown)
		end
	elseif since then
		local tick = Net.check.int(payload.tick, round.sim.tick, round.sim.tick + MAX_BATCH)
		if not tick then
			return Net.fail("Bad request.")
		end
		local passed = math.min(now - since, PAUSE_LIMIT)
		round.pausedAt = nil
		round.ends += passed - PAUSE_LIMIT
		-- The next step is due now, whatever the two messages took to get here. Before the first
		-- one the countdown goes on where it was.
		round.began = if tick > 0 then now - tick * Config.TICK else round.began + passed
		if round.kind == "strength" then
			tellRide(round)
			round.station:SetAttribute("RidePaused", nil)
		else
			tellRace(player, round)
			player:SetAttribute("RacePaused", nil)
		end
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
	Net.register("TrainPause", pause)
	Players.PlayerRemoving:Connect(function(player)
		stop(player, 0)
		lastSeed[player] = nil
		lastPlace[player] = nil
	end)
end

return TrainingService
