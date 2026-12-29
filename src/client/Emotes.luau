--!strict
-- Emotes: a wave and a few dances (Shared.Clips.Emotes, made by assets/animation/emotes_r15.py).
--   Emotes.LIST                      what there is, in the menu's order (UI/EmoteMenu.luau)
--   Emotes.play(id) -> string?       starts it, in place of the one before; a message if it can't be now
--   Emotes.stop()
--   Emotes.current() -> string?      the one you are doing
--   Emotes.start(player, free)       once; free(): nothing else has the player's body
--
-- The clip plays on your own character only, because Roblox shows that to everybody.
-- A dance goes on until you walk, jump, or something else needs you.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local UIArt = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("UIArt"))
local AnimationLibrary = require(script.Parent.Chase.AnimationLibrary)
local Riding = require(script.Parent.Riding)

local Emotes = {}

export type Emote = { id: string, name: string, clip: string, picture: UIArt.Picture, emoji: string }

Emotes.LIST = {
	{ id = "wave", name = "Wave", clip = "Emote_Wave", picture = UIArt.Emotes.Wave, emoji = "👋" },
	{ id = "sidestep", name = "Side Step", clip = "Emote_SideStep", picture = UIArt.Emotes.SideStep, emoji = "👏" },
	{ id = "chicken", name = "Chicken", clip = "Emote_Chicken", picture = UIArt.Emotes.Chicken, emoji = "🐔" },
	{ id = "hoedown", name = "Hoedown", clip = "Emote_Hoedown", picture = UIArt.Emotes.Hoedown, emoji = "🤠" },
	{ id = "disco", name = "Disco", clip = "Emote_Disco", picture = UIArt.Emotes.Disco, emoji = "🕺" },
} :: { Emote }

local FADE = 0.2
local OFF_THE_GROUND = {
	[Enum.HumanoidStateType.Jumping] = true,
	[Enum.HumanoidStateType.Freefall] = true,
	[Enum.HumanoidStateType.Seated] = true,
	[Enum.HumanoidStateType.Swimming] = true,
	[Enum.HumanoidStateType.Climbing] = true,
	[Enum.HumanoidStateType.PlatformStanding] = true, -- flying
	[Enum.HumanoidStateType.Dead] = true,
}

local localPlayer: Player? = nil
local isFree: () -> boolean = function()
	return true
end
local now: { id: string, track: AnimationTrack, watch: RBXScriptConnection }? = nil

function Emotes.current(): string?
	return now and now.id
end

function Emotes.stop()
	local was = now
	if not was then
		return
	end
	now = nil
	was.watch:Disconnect()
	was.track:Stop(FADE)
	task.delay(FADE + 0.1, function()
		was.track:Destroy()
	end)
end

-- Standing on your own feet, with nothing else going on.
local function standing(humanoid: Humanoid, root: BasePart): boolean
	return humanoid.Health > 0
		and root:IsDescendantOf(workspace)
		and not root.Anchored
		and not humanoid.Sit
		and not OFF_THE_GROUND[humanoid:GetState()]
		and not Riding.animal()
		and not Riding.behind()
		and isFree()
end

function Emotes.play(id: string): string?
	local emote: Emote? = nil
	for _, each in Emotes.LIST do
		if each.id == id then
			emote = each
		end
	end
	local character = localPlayer and localPlayer.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not emote or not humanoid or not root or not root:IsA("BasePart") then
		return "You can't do that right now."
	end
	if Riding.animal() or Riding.behind() then
		return "Get off the animal first."
	end
	if not standing(humanoid, root) then
		return "Stand on the ground first."
	end
	Emotes.stop()
	local track = AnimationLibrary.loadClip(humanoid, emote.clip)
	if not track then
		return "That emote isn't ready yet."
	end
	track:Play(FADE)
	local began = os.clock()
	now = {
		id = id,
		track = track,
		watch = RunService.Heartbeat:Connect(function()
			-- A clip that is still downloading isn't over yet.
			local over = not track.IsPlaying and os.clock() - began > FADE
			if over or humanoid.MoveDirection.Magnitude > 0.1 or not standing(humanoid, root) then
				Emotes.stop()
			end
		end),
	}
	return nil
end

function Emotes.start(player: Player, free: () -> boolean)
	localPlayer, isFree = player, free
end

return Emotes
