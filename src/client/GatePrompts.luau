--!strict
-- Who gets the E button when a gate and something else (an animal to collect from, a trough,
-- the well) are both in reach.
--   GatePrompts.start(player)
--   GatePrompts.pick(gate, rival, before) -> "gate" | "rival" | nil
--
-- Of several prompts on E, Roblox shows one by where the camera points. Beside a gate that is
-- too often the other thing, so here the gate goes first, unless the other one is clearly
-- closer. A gate that is open already (they open by themselves up close) is in nobody's way: the
-- other one goes first. The one that loses gets no reach, on this client only: the server never changes a
-- prompt's reach, but it does change Enabled.

local CollectionService = game:GetService("CollectionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local BarnGate = require(Shared:WaitForChild("BarnGate"))
local Water = require(Shared:WaitForChild("Config"):WaitForChild("Water"))

local GatePrompts = {}

GatePrompts.LEAN = 2 -- studs that a gate may be further away and still go first
local STICK = 0.5 -- studs more to change its mind, so the button doesn't flicker
local SURE = 0.5 -- studs inside its reach before one hides the other, so there is always one to see
local CHECK_SECONDS = 0.15
local PLACING = "FV_WasReach" -- Build/Placement.luau has taken the reach away and keeps it here

-- Both are how many studs the player is inside the reach of the prompt (nil: not in reach), so
-- a big animal or a long trough counts from its side, not from its middle.
function GatePrompts.pick(gate: number?, rival: number?, before: string?): string?
	if not gate or not rival then
		return nil
	end
	local lead = gate + GatePrompts.LEAN - rival
	if before == "gate" then
		lead += STICK
	elseif before == "rival" then
		lead -= STICK
	end
	if lead >= 0 then
		return if gate >= SURE then "gate" else nil
	end
	return if rival >= SURE then "rival" else nil
end

local quiet: { [ProximityPrompt]: number } = {} -- the ones without reach, and what it was

local function hush(prompt: ProximityPrompt)
	if not quiet[prompt] then
		quiet[prompt] = prompt.MaxActivationDistance
		prompt.MaxActivationDistance = 0
	end
end

local function restore(prompt: ProximityPrompt)
	local reach = quiet[prompt]
	if reach then
		quiet[prompt] = nil
		if prompt:GetAttribute(PLACING) ~= nil then
			prompt:SetAttribute(PLACING, reach) -- it comes back when the item is put down
		else
			prompt.MaxActivationDistance = reach
		end
	end
end

-- Studs that `at` is inside the prompt's reach, or nil.
local function inside(prompt: ProximityPrompt, at: Vector3): number?
	if not prompt.Enabled or prompt.KeyboardKeyCode ~= Enum.KeyCode.E or prompt:GetAttribute(PLACING) ~= nil then
		return nil
	end
	local parent = prompt.Parent
	local spot = if parent and parent:IsA("Attachment")
		then parent.WorldPosition
		elseif parent and parent:IsA("BasePart") then parent.Position
		else nil
	if not spot then
		return nil
	end
	local left = (quiet[prompt] or prompt.MaxActivationDistance) - (spot - at).Magnitude
	return if left > 0 then left else nil
end

type Found = { [ProximityPrompt]: boolean }
local function add(found: Found, best: number?, prompt: Instance?, at: Vector3): number?
	if prompt and prompt:IsA("ProximityPrompt") and prompt:IsDescendantOf(workspace) then
		local left = inside(prompt, at)
		if left then
			found[prompt] = true
			return math.max(best or 0, left)
		end
	end
	return best
end

local before: string? = nil
function GatePrompts.update(at: Vector3?)
	local gates: Found, rivals: Found = {}, {}
	local gate: number?, rival: number? = nil, nil
	if at then
		for _, model in CollectionService:GetTagged(BarnGate.TAG) do
			local prompt = model:FindFirstChildWhichIsA("ProximityPrompt", true)
			if model:GetAttribute("Open") then
				add(gates, nil, prompt, at)
			else
				gate = add(gates, gate, prompt, at)
			end
		end
		if next(gates) then
			for _, tag in { BarnGate.RIVAL_TAG, Water.PROMPT_TAG } do
				for _, prompt in CollectionService:GetTagged(tag) do
					rival = add(rivals, rival, prompt, at)
				end
			end
		end
	end
	if gate then
		before = GatePrompts.pick(gate, rival, before)
	else
		before = if rival and next(gates) and rival >= SURE then "rival" else nil
	end
	local losers: Found = if before == "gate" then rivals elseif before == "rival" then gates else {}
	for prompt in quiet do
		if not losers[prompt] then
			restore(prompt)
		end
	end
	for prompt in losers do
		hush(prompt)
	end
end

function GatePrompts.start(player: Player)
	-- Nothing changes while the button is held down: that would break off filling a trough.
	local held: ProximityPrompt? = nil
	ProximityPromptService.PromptButtonHoldBegan:Connect(function(prompt)
		held = prompt
	end)
	ProximityPromptService.PromptButtonHoldEnded:Connect(function()
		held = nil
	end)
	task.spawn(function()
		while true do
			local holding = held
			if not holding or not holding:IsDescendantOf(workspace) then
				local character = player.Character
				local root = character and character:FindFirstChild("HumanoidRootPart")
				GatePrompts.update(if root and root:IsA("BasePart") then root.Position else nil)
			end
			task.wait(CHECK_SECONDS)
		end
	end)
end

return GatePrompts
