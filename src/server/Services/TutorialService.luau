-- TutorialService: how far each player is in the tutorial (docs/TUTORIAL.md).
-- The client sees when a step is done and says so. Nothing is paid for it, so there is
-- nothing to check but that it goes forward.
--
--   TutorialService.start()
--   TutorialService.replay(player)   from the first step again (AdminService)
--
-- Request TutorialStep { step }: the step the player is at now, or "done".

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Tutorial = require(ReplicatedStorage.Shared.Config.Tutorial)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local TutorialService = {}

function TutorialService.replay(player: any)
	PlayerData.get(player).tutorial = { step = Tutorial.STEPS[1], replay = true }
end

Net.register("TutorialStep", function(player, payload)
	local data = PlayerData.get(player)
	local to = Tutorial.indexOf(payload.step)
	if not to then
		return Net.fail("Bad request.")
	end
	if to > (Tutorial.indexOf(data.tutorial.step) :: number) then
		data.tutorial = Tutorial.clean({ step = payload.step, replay = data.tutorial.replay }, false)
	end
	return { ok = true }
end)

function TutorialService.start()
	Net.addStateProvider(function(player, state)
		state.tutorial = table.clone(PlayerData.get(player).tutorial)
	end)
end

return TutorialService
