--!strict
-- Loads the player chase clips onto a character's Animator as normal
-- AnimationTracks. The clips are KeyframeSequences built by
-- Shared.Chase.ClipBuilder from the data assets/animation/chase_r15.py makes.
--
--   local tracks = AnimationLibrary.load(humanoid)  -- { [clipName]: AnimationTrack }
--   local track = AnimationLibrary.loadClip(humanoid, name) -- one clip, also from Shared.Clips
--
-- Where each clip comes from:
--   1. Its published id in Shared.Chase.AnimationIds, if not 0 (live games).
--   2. In Studio, the KeyframeSequence registered as a temporary animation
--      (AnimationClipProvider / KeyframeSequenceProvider): your own edit from
--      the Animation Editor if ReplicatedStorage.ChaseAnimationEdits has one
--      (EditorSetup.useEdits), otherwise the clip built from the data.
-- A clip with neither is skipped with one warning; the chase still runs.
-- The clips are made for R15 characters.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local ChaseShared = ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Chase")
local AnimationIds = require(ChaseShared:WaitForChild("AnimationIds"))
local AnimationInfo = require(ChaseShared:WaitForChild("AnimationInfo"))
local ClipBuilder = require(ChaseShared:WaitForChild("ClipBuilder"))

local AnimationLibrary = {}

local contentIds: { [string]: string | false } = {}
local warned: { [string]: boolean } = {}

local function warnOnce(key: string, message: string)
	if not warned[key] then
		warned[key] = true
		warn("[Farmerville] Chase animations: " .. message)
	end
end

local function register(kfs: KeyframeSequence): string?
	local ok, id = pcall(function()
		local provider = game:GetService("AnimationClipProvider") :: any
		return provider:RegisterAnimationClip(kfs)
	end)
	if ok and type(id) == "string" and id ~= "" then
		return id
	end
	local ok2, id2 = pcall(function()
		local provider = game:GetService("KeyframeSequenceProvider") :: any
		return provider:RegisterKeyframeSequence(kfs)
	end)
	if ok2 and type(id2) == "string" and id2 ~= "" then
		return id2
	end
	return nil
end

function AnimationLibrary.contentId(name: string): string?
	local cached = contentIds[name]
	if cached ~= nil then
		return if cached then cached else nil
	end
	local id: string? = nil
	local published = AnimationIds[name]
	if published and published > 0 then
		id = "rbxassetid://" .. tostring(published)
	elseif RunService:IsStudio() then
		local edits = ReplicatedStorage:FindFirstChild("ChaseAnimationEdits")
		local edited = edits and edits:FindFirstChild(name)
		local kfs: KeyframeSequence? = if edited and edited:IsA("KeyframeSequence") then edited else ClipBuilder.build(name)
		if kfs then
			id = register(kfs)
			if not id then
				warnOnce(name, "couldn't register " .. name .. " in Studio; publish it and add its id to AnimationIds.")
			end
		else
			warnOnce(name, name .. " has no clip data (Shared.Chase.AnimationData).")
		end
	else
		warnOnce("live", "clips aren't published yet, so the chase plays without them (see docs/CHASE.md, Publishing).")
	end
	contentIds[name] = id or false
	return id
end

-- One clip by name, or nil if it can't play here (R6, or not published yet).
function AnimationLibrary.loadClip(humanoid: Humanoid, name: string): AnimationTrack?
	local info = ClipBuilder.info(name)
	local animator = humanoid:FindFirstChildOfClass("Animator")
	if not info or not animator or humanoid.RigType ~= Enum.HumanoidRigType.R15 then
		return nil
	end
	local id = AnimationLibrary.contentId(name)
	if not id then
		return nil
	end
	local anim = Instance.new("Animation")
	anim.AnimationId = id
	local ok, track = pcall(function()
		return animator:LoadAnimation(anim)
	end)
	if not ok or not track then
		return nil
	end
	track.Looped = info.loop
	track.Priority = info.priority
	return track
end

function AnimationLibrary.load(humanoid: Humanoid): { [string]: AnimationTrack }
	local tracks: { [string]: AnimationTrack } = {}
	if humanoid.RigType ~= Enum.HumanoidRigType.R15 then
		warnOnce("r6", "the chase clips are for R15 avatars; this character is R6, so it plays without them.")
		return tracks
	end
	local animator = humanoid:FindFirstChildOfClass("Animator")
	if not animator then
		animator = Instance.new("Animator")
		;(animator :: Animator).Parent = humanoid
	end
	for name, info in AnimationInfo do
		local id = AnimationLibrary.contentId(name)
		if id then
			local anim = Instance.new("Animation")
			anim.AnimationId = id
			local ok, track = pcall(function()
				return (animator :: Animator):LoadAnimation(anim)
			end)
			if ok and track then
				track.Looped = info.looped
				local p = (Enum.AnimationPriority :: any)[info.priority]
				if p then
					track.Priority = p
				end
				tracks[name] = track
			end
		end
	end
	return tracks
end

return AnimationLibrary
