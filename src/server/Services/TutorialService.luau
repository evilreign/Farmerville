-- TutorialService: how far each player is in the tutorial (docs/TUTORIAL.md).
-- The client sees when a step is done and says so. Nothing is paid for it, so there is
-- nothing to check but that it goes forward.
--
--   TutorialService.start()
--   TutorialService.replay(player)   from the question before it again (AdminService)
--
-- Request TutorialStep { step }: the step the player is at now, or "done".
-- Request BuildLessonDone {}: they finished or closed the lesson in build mode.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Tutorial = require(ReplicatedStorage.Shared.Config.Tutorial)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local TutorialService = {}

function TutorialService.replay(player: any)
	PlayerData.get(player).tutorial = Tutorial.at(Tutorial.ASK, true)
end

Net.register("TutorialStep", function(player, payload)
	local data = PlayerData.get(player)
	local to = Tutorial.indexOf(payload.step)
	if not to then
		return Net.fail("Bad request.")
	end
	if to > (Tutorial.indexOf(data.tutorial.step) :: number) then
		data.tutorial = Tutorial.at(payload.step, data.tutorial.replay)
	end
	return { ok = true }
end)

Net.register("BuildLessonDone", function(player)
	PlayerData.get(player).buildLesson = true
	return { ok = true }
end)

function TutorialService.start()
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		state.tutorial = table.clone(data.tutorial)
		state.buildLesson = data.buildLesson
	end)
end

return TutorialService
