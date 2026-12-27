--!strict
-- Which prompts (the "E" buttons in the world) the player can use right now.
--   Prompts.inReach() -> boolean
--   Prompts.all() -> { ProximityPrompt }
--
-- E also turns an item in build mode. With a prompt on screen, E belongs to the
-- prompt: what it says is what happens.
local ProximityPromptService = game:GetService("ProximityPromptService")

local Prompts = {}

local shown: { [ProximityPrompt]: boolean } = {}

ProximityPromptService.PromptShown:Connect(function(prompt)
	shown[prompt] = true
end)
ProximityPromptService.PromptHidden:Connect(function(prompt)
	shown[prompt] = nil
end)

function Prompts.inReach(): boolean
	for prompt in shown do
		if prompt:IsDescendantOf(workspace) then
			return true
		end
		shown[prompt] = nil -- its model went away
	end
	return false
end

function Prompts.all(): { ProximityPrompt }
	local out = {}
	for prompt in shown do
		if prompt:IsDescendantOf(workspace) then
			table.insert(out, prompt)
		end
	end
	return out
end

return Prompts
