--!strict
-- The tutorial for new players: its steps in order, and what is saved about it.
-- What each step says and points at is in client/Tutorial/Steps.luau, and
-- server/Services/TutorialService.luau keeps how far a player is (docs/TUTORIAL.md).

local Tutorial = {}

export type Saved = {
	step: string, -- an id from STEPS, or ASK, BASICS or DONE
	replay: boolean?, -- an admin is going through it again: what they already have doesn't count
}

Tutorial.STEPS = { "race", "bull", "ticket", "catch", "place", "water", "collect", "sell", "market", "buy", "feed" }
-- What comes before them: whether they have played Roblox before, and if not, how to
-- (client/Tutorial/Basics.luau).
Tutorial.ASK, Tutorial.BASICS = "ask", "basics"
Tutorial.DONE = "done"

-- 1 for the first step, less for what comes before it. DONE comes after the last one.
-- nil: there is no such step.
function Tutorial.indexOf(step: any): number?
	if step == Tutorial.ASK then
		return -1
	elseif step == Tutorial.BASICS then
		return 0
	end
	return if step == Tutorial.DONE then #Tutorial.STEPS + 1 else table.find(Tutorial.STEPS, step)
end

-- Whether someone at `step` still gets the tips that go with `lesson`, the step a minigame is
-- played for: also when they play it earlier than the tutorial asks.
function Tutorial.teaches(step: any, lesson: string): boolean
	local at = Tutorial.indexOf(step)
	return at ~= nil and at <= (Tutorial.indexOf(lesson) :: number)
end

function Tutorial.after(step: string): string
	return Tutorial.STEPS[(Tutorial.indexOf(step) or #Tutorial.STEPS) + 1] or Tutorial.DONE
end

function Tutorial.at(step: string, replay: boolean?): Saved
	return { step = step, replay = if replay and step ~= Tutorial.DONE then true else nil }
end

function Tutorial.fresh(): Saved
	return Tutorial.at(Tutorial.ASK)
end

-- A clean copy of what was saved. Anything unknown ends it. `isNew`: for a save from before
-- there was a tutorial, whether its player has yet to begin.
function Tutorial.clean(raw: any, isNew: boolean?): Saved
	if raw == nil and isNew then
		return Tutorial.fresh()
	end
	if type(raw) ~= "table" or not Tutorial.indexOf(raw.step) then
		return Tutorial.at(Tutorial.DONE)
	end
	return Tutorial.at(raw.step, raw.replay == true)
end

return Tutorial
