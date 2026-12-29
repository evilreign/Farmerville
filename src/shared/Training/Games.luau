--!strict
-- The rules of each training minigame, by the stat it trains. Both sides step
-- them. A game is a module with:
--   new(seed, tier) -> sim     sim:step(input: number?)  one step of Config.TICK
--                              sim:result() -> Config.Result
--                              fields tick, done, won, share (of the full XP; only grows; 0 to 1,
--                              on the bull up to 1.5 with a streak)
--   carryOn(old, seed) -> sim   optional: the next round on auto, started from how the
--                              last one ended (otherwise new(seed, tier))
--   describe(result) -> title, line      for the result card

local bull = script.Parent:FindFirstChild("BullRide")

local Games: { [string]: any } = {
	speed = require(script.Parent.RoosterRace) :: any,
	strength = if bull then (require :: any)(bull) else nil,
}

-- The round that follows `old` with no break. The server and the client both call
-- this with the same two sims, so they agree.
local function follow(kind: string, old: any, seed: number, tier: number): any
	local rules: any = Games[kind]
	local carryOn: any = rules.carryOn
	if carryOn then
		return (carryOn :: any)(old, seed, tier)
	end
	return rules.new(seed, tier)
end

return { speed = Games.speed, strength = Games.strength, follow = follow }
