--!strict
-- The tutorial for new players: its steps in order, and what is saved about it.
-- What each step says and points at is in client/Tutorial/Steps.luau, and
-- server/Services/TutorialService.luau keeps how far a player is (docs/TUTORIAL.md).

local Tutorial = {}

export type Saved = {
	step: string, -- an id from STEPS, or DONE
	replay: boolean?, -- an admin is going through it again: what they already have doesn't count
}

Tutorial.STEPS = { "race", "bull", "ticket", "catch", "place", "water", "collect", "sell", "market", "buy", "feed" }
Tutorial.DONE = "done" -- finished or skipped

-- 1 for the first step. DONE comes after the last one. nil: there is no such step.
function Tutorial.indexOf(step: any): number?
	return if step == Tutorial.DONE then #Tutorial.STEPS + 1 else table.find(Tutorial.STEPS, step)
end

function Tutorial.after(step: string): string
	return Tutorial.STEPS[(Tutorial.indexOf(step) or #Tutorial.STEPS) + 1] or Tutorial.DONE
end

function Tutorial.fresh(): Saved
	return { step = Tutorial.STEPS[1] }
end

-- A clean copy of what was saved. `isNew`: for a save from before there was a
-- tutorial, whether its player has yet to begin.
function Tutorial.clean(raw: any, isNew: boolean): Saved
	if type(raw) ~= "table" then
		return if isNew then Tutorial.fresh() else { step = Tutorial.DONE }
	end
	if not Tutorial.indexOf(raw.step) then
		return { step = Tutorial.DONE }
	end
	return { step = raw.step, replay = if raw.replay == true and raw.step ~= Tutorial.DONE then true else nil }
end

return Tutorial
