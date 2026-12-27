--!strict
-- The tutorial: its steps in order, and what is saved about it. Everyone goes through it
-- once for each ROUND.
-- What each step says and points at is in client/Tutorial/Steps.luau, and
-- server/Services/TutorialService.luau keeps how far a player is (docs/TUTORIAL.md).

local Tutorial = {}

export type Saved = {
	step: string, -- an id from STEPS, or DONE
	replay: boolean?, -- they have been through it before, or played before there was one (Steps.isDone)
	round: number?, -- the ROUND it was for
}

Tutorial.STEPS = { "race", "bull", "ticket", "catch", "place", "water", "collect", "sell", "market", "buy", "feed" }
Tutorial.DONE = "done"
-- Raise it to give every player the tutorial once more, from its first step.
Tutorial.ROUND = 2

-- 1 for the first step. DONE comes after the last one. nil: there is no such step.
function Tutorial.indexOf(step: any): number?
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
	return { step = step, replay = if replay and step ~= Tutorial.DONE then true else nil, round = Tutorial.ROUND }
end

function Tutorial.fresh(): Saved
	return Tutorial.at(Tutorial.STEPS[1])
end

-- A clean copy of how far someone is in this round. Anything unknown ends it.
function Tutorial.clean(raw: any): Saved
	if type(raw) ~= "table" or not Tutorial.indexOf(raw.step) then
		return Tutorial.at(Tutorial.DONE)
	end
	return Tutorial.at(raw.step, raw.replay == true)
end

-- The same for a save. One from before this round begins again. `isNew`: whether its player
-- has yet to do anything, for a save from before there was a tutorial.
function Tutorial.load(raw: any, isNew: boolean): Saved
	if type(raw) == "table" and raw.round == Tutorial.ROUND then
		return Tutorial.clean(raw)
	end
	-- Someone who was half way only gets the steps they haven't done yet.
	local halfWay = type(raw) == "table" and raw.step ~= Tutorial.DONE and Tutorial.indexOf(raw.step) ~= nil
	return Tutorial.at(Tutorial.STEPS[1], not halfWay and not (raw == nil and isNew))
end

return Tutorial
