--!strict
-- Background music, on each player's own machine: one tune for the farm world, one theme
-- for World 1 in three arrangements, for its meadow, jungle and savannah. It is quiet
-- while a chase, training or the rocket's launch is on screen, which have sounds of their own.
-- (The files: assets/audio/make_world_music.py.)
--   Music.start(player)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Layout = require(Shared.Config.World1Layout)
local SoundIds = require(Shared.Chase.SoundIds)
local Chase = require(script.Parent.Chase.Controller)
local SoundMix = require(script.Parent.SoundMix)
local Training = require(script.Parent.Training.Controller)

local Music = {}

local VOLUME = 0.25
local FADE_IN, FADE_OUT, FADE_TO_QUIET = 3, 2.5, 0.8 -- seconds
local SETTLE = 1.5 -- seconds in a new place before its music starts, so that a gate doesn't flicker
local REAL = 0.7 -- seconds a chase must last to count: one the server turns down is over sooner

local FARM = "MusicFarm"
local THEMES = { meadow = "MusicMeadow", jungle = "MusicJungle", savannah = "MusicSavannah" }

local sounds: { [string]: Sound } = {}

-- Made when first needed. Nil until it has been uploaded.
local function get(name: string): Sound?
	local id = SoundIds[name]
	if not id or id == 0 then
		return nil
	end
	local sound = sounds[name]
	if not sound then
		sound = Instance.new("Sound")
		sound.Name = name
		sound.SoundId = "rbxassetid://" .. id
		sound.Volume = 0
		sound.Looped = true
		SoundMix.music(sound)
		sound.Parent = SoundService
		sounds[name] = sound
	end
	return sound
end

-- The music for where the player is, or nil while there is no character.
local function placeOf(player: Player): string?
	local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
	if not (root and root:IsA("BasePart")) then
		return nil
	end
	local zone = Layout.zoneAt(root.Position)
	if not zone then
		return FARM
	end
	return THEMES[Layout.ZONES[math.max(zone, 1)].theme] -- the hub, 0, belongs to the meadow
end

function Music.start(player: Player)
	local playing: string? = nil
	local place: string? = nil -- where the player has settled
	local entering: string?, enteredAt = nil, 0
	local calmAt = os.clock() -- when no chase was on, last

	local function fade(name: string, volume: number, seconds: number)
		local sound = sounds[name]
		local tween = TweenService:Create(sound, TweenInfo.new(seconds), { Volume = volume })
		tween.Completed:Once(function(state)
			if state == Enum.PlaybackState.Completed and playing ~= name then
				sound:Pause() -- it goes on from here next time
			end
		end)
		tween:Play()
	end

	local function play(name: string)
		local sound = get(name)
		if not sound or not sound.IsLoaded then
			return -- the old music plays on until this one can start
		end
		local old = playing
		playing = name
		if old then
			-- The arrangements of World 1 are the same length: the theme carries on in the new one.
			if old ~= FARM and name ~= FARM then
				sound.TimePosition = sounds[old].TimePosition
			end
			fade(old, 0, FADE_OUT)
		end
		if not sound.IsPlaying then
			sound:Resume()
		end
		fade(name, VOLUME, FADE_IN)
	end

	task.spawn(function()
		while true do
			local here = placeOf(player)
			if here and here ~= entering then
				entering, enteredAt = here, os.clock()
			end
			if entering and (not place or os.clock() - enteredAt >= SETTLE) then
				place = entering
			end
			local now, wanted = playing, place
			if not Chase.isBusy() then
				calmAt = os.clock()
			end
			if Training.isPlaying() or player:GetAttribute("InRocket") or os.clock() - calmAt >= REAL then
				if now then
					playing = nil
					fade(now, 0, FADE_TO_QUIET)
				end
			elseif wanted and wanted ~= now then
				play(wanted)
			end
			task.wait(0.25)
		end
	end)
end

return Music
