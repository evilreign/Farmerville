--!strict
-- One round's line to the server. A game steps its sim through here, so that
-- every input is recorded, and the server hears about it often enough to pay for
-- each step of the way (docs/TRAINING.md).
--
--   link.sim          the round (Shared/Training/Games)
--   link.press(input) the player pressed something: it goes into the next free step
--   link.clear()      forget presses that haven't been used
--   link.step()       steps the sim once
--   link.auto         another round starts when this one ends (the Controller sets it)
--   link.finish()     yields; the server's final word
--   link.again()      auto: when the sim is done, goes straight on. If it returns true,
--                     link.sim is the next round and its first step is due now, with no
--                     countdown; the last one is paid in the background. If false,
--                     end the round as usual.
--   link.nextSeed     the seed of the round that would follow (nil until it is known)
--   link.pause(on)    stops the round's clock on the server, and starts it again
--   link.settled()    whether the server has answered every pause (or has had long enough to)
--   link.refused      the server wouldn't pause it
--   link.cancel()     drops the round
--   link.Finished     Signal: (reply) a round that again() left behind has been paid
--   link.Paid         Signal: (pay) each time something was earned
--   link.Broken       Signal: (message) the server has dropped the round

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Games = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Training"):WaitForChild("Games"))

local Net = require(script.Parent.Parent.Net) :: any
local Signal = require(script.Parent.Parent.Signal)

local Link = {}

local QUICK = 12 -- steps between two messages when something was earned...
local SLOW = 60 -- ...and when nothing was. How a buck of the bull went is sent at once: others watch it
local ANSWER_SECONDS = 6 -- for a pause. After that the game goes on without the answer

export type Link = {
	sim: any,
	auto: boolean,
	nextSeed: number?,
	press: (input: number) -> (),
	clear: () -> (),
	step: () -> (),
	finish: () -> any,
	again: () -> boolean,
	pause: (on: boolean) -> (),
	settled: () -> boolean,
	refused: boolean,
	cancel: () -> (),
	Paid: any,
	Finished: any,
	Broken: any,
}

function Link.new(kind: string, round: { token: number, seed: number, tier: number, next: { token: number, seed: number }? }, auto: boolean): Link
	local sim = (Games :: any)[kind].new(round.seed, round.tier)
	local queue: { number } = {}
	local inputs: { number } = {}
	local sentTick, sentShare = 0, 0
	local sentAt: number? = sim.at -- a ride: the next buck to judge, when the server last heard
	local sending, broken = false, false
	-- Pauses, in and out. They go one at a time and in order, and no steps go meanwhile.
	local asked, answered = 0, 0
	local settling = false -- the round before this one isn't paid yet: nothing about this one may be sent
	local token, coming = round.token, round.next
	local self: Link

	local function message(): { [string]: any }
		local out = { token = token, tick = sim.tick, inputs = inputs }
		inputs = {}
		sentTick, sentShare, sentAt = sim.tick, sim.share, sim.at
		return out
	end

	local function send()
		sending = true
		local steps = message() :: any
		steps.auto = self.auto -- for those who watch
		local reply = Net.request("TrainStep", steps)
		sending = false
		if not reply.ok then
			broken = true
			self.Broken:Fire(reply.error)
		elseif reply.gained > 0 then
			self.Paid:Fire(reply)
		end
	end

	self = {
		sim = sim,
		auto = auto,
		nextSeed = if coming then coming.seed else nil,
		Paid = Signal.new(),
		Finished = Signal.new(),
		Broken = Signal.new(),
		press = function(input)
			if not sim.done and #queue < 3 then
				table.insert(queue, input)
			end
		end,
		clear = function()
			table.clear(queue)
		end,
		step = function()
			local input = table.remove(queue, 1) :: number?
			if input then
				table.insert(inputs, sim.tick + 1)
				table.insert(inputs, input)
			end
			sim:step(input)
			local waited = sim.tick - sentTick
			-- The last step goes with finish().
			if not sending and not settling and answered == asked and not broken and not sim.done and (sim.at ~= sentAt or waited >= (if sim.share > sentShare then QUICK else SLOW)) then
				task.spawn(send)
			end
		end,
		finish = function()
			while sending or settling or answered < asked do
				task.wait()
			end
			local last = message() :: any
			last.auto = self.auto
			return Net.call("TrainResult", last)
		end,
		again = function()
			local following = coming
			-- Bucked off the bull: that ends Auto (Controller).
			if not (self.auto and sim.done and following) or broken or (kind == "strength" and not sim.won) then
				return false
			end
			settling = true
			local last = message() :: any
			last.auto, last.again = true, true
			token, coming = following.token, nil
			sim = (Games :: any).follow(kind, sim, following.seed, round.tier)
			sentTick, sentShare, sentAt = 0, 0, sim.at
			self.sim, self.nextSeed = sim, nil
			task.spawn(function()
				while sending or answered < asked do
					task.wait()
				end
				local reply = Net.request("TrainResult", last)
				coming = if reply.ok then reply.next else nil
				self.nextSeed = if coming then coming.seed else nil
				settling = false
				if reply.ok and reply.gained > 0 then
					self.Paid:Fire(reply)
				end
				if reply.ok then
					self.Finished:Fire(reply)
				end
				if not coming then
					broken = true
					self.Broken:Fire(reply.error or "That round stopped early. You keep what you earned.")
				end
			end)
			return true
		end,
		refused = false,
		pause = function(on)
			local tick = sim.tick
			local turn = asked
			asked += 1
			task.spawn(function()
				while sending or settling or answered < turn do
					task.wait()
				end
				local waiting = true
				local function done()
					if waiting then
						waiting = false
						answered += 1
					end
				end
				task.delay(ANSWER_SECONDS, done) -- an answer that never comes holds nothing up
				local ok, reply = pcall(Net.request, "TrainPause", { token = token, tick = tick, on = on })
				done()
				if on and ok and not reply.ok then
					self.refused = true
				end
			end)
		end,
		settled = function()
			return answered == asked
		end,
		cancel = function()
			task.spawn(function()
				while sending or settling or answered < asked do
					task.wait() -- so that it reaches the server last
				end
				Net.request("TrainCancel", { token = token })
			end)
		end,
	}
	return self
end

return Link
