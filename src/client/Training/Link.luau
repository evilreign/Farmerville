--!strict
-- One round's line to the server. A game steps its sim through here, so that
-- every input is recorded, auto play can press the buttons, and the server hears
-- about it often enough to pay for each step of the way (docs/TRAINING.md).
--
--   link.sim          the round (Shared/Training/Games)
--   link.press(input) the player pressed something: it goes into the next free step
--   link.clear()      forget presses that haven't been used
--   link.step()       steps the sim once
--   link.auto         auto play is on (the Controller sets it)
--   link.finish()     yields; the server's final word
--   link.Paid         Signal: (pay) each time something was earned
--   link.Broken       Signal: (message) the server has dropped the round

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Games = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Training"):WaitForChild("Games"))

local Net = require(script.Parent.Parent.Net) :: any
local Signal = require(script.Parent.Parent.Signal)

local Link = {}

local QUICK = 12 -- steps between two messages when something was earned...
local SLOW = 60 -- ...and when nothing was

export type Link = {
	sim: any,
	auto: boolean,
	press: (input: number) -> (),
	clear: () -> (),
	step: () -> (),
	finish: () -> any,
	Paid: any,
	Broken: any,
}

function Link.new(kind: string, round: { token: number, seed: number, tier: number }, auto: boolean): Link
	local rules = (Games :: any)[kind]
	local sim = rules.new(round.seed, round.tier)
	local queue: { number } = {}
	local inputs: { number } = {}
	local sentTick, sentShare = 0, 0
	local sending, broken = false, false
	local self: Link

	local function message(): { [string]: any }
		local out = { token = round.token, tick = sim.tick, inputs = inputs }
		inputs = {}
		sentTick, sentShare = sim.tick, sim.share
		return out
	end

	local function send()
		sending = true
		local reply = Net.request("TrainStep", message())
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
		Paid = Signal.new(),
		Broken = Signal.new(),
		press = function(input)
			if not self.auto and not sim.done and #queue < 3 then
				table.insert(queue, input)
			end
		end,
		clear = function()
			table.clear(queue)
		end,
		step = function()
			local input = table.remove(queue, 1) :: number?
			if self.auto then
				input = rules.auto(sim)
			end
			if input then
				table.insert(inputs, sim.tick + 1)
				table.insert(inputs, input)
			end
			sim:step(input)
			local waited = sim.tick - sentTick
			-- The last step goes with finish().
			if not sending and not broken and not sim.done and waited >= (if sim.share > sentShare then QUICK else SLOW) then
				task.spawn(send)
			end
		end,
		finish = function()
			while sending do
				task.wait()
			end
			local last = message() :: any
			last.auto = self.auto
			return Net.call("TrainResult", last)
		end,
	}
	return self
end

return Link
