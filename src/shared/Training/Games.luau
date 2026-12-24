--!strict
-- The rules of each training minigame, by the stat it trains. Both sides step
-- them. A game is a module with:
--   new(seed, tier) -> sim     sim:step(input: number?)  one step of Config.TICK
--                              sim:result() -> Config.Result
--                              fields tick, done, won, share (0 to 1, only grows)
--   auto(sim) -> number?       what auto play presses now
--   describe(result) -> title, line      for the result card

local bull = script.Parent:FindFirstChild("BullRide")

return {
	speed = require(script.Parent.RoosterRace) :: any,
	strength = if bull then (require :: any)(bull) else nil,
}
