--!strict
-- What the racer hears: a shot for "GO!" and the chase tune, which hurries up on the
-- home stretch. Only on their own machine. (The files: assets/audio/make_race_*.py.)
--
--   local sound = RaceSound.new()   while the countdown runs, so both have loaded by "GO!"
--   sound.go()                      the shot, and the band right after it
--   sound.hurry(on)                 whether this is the home stretch
--   sound.warn(kind, seconds)       a surprise is coming: a bull's moo, or the wind for so long
--   sound.pause(on)                 holds the music where it is, and lets it go on
--   sound.stop()                    fades out and tidies up; calling it again does nothing

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")

local SoundIds = require(ReplicatedStorage:WaitForChild("Shared").Chase.SoundIds)
local SoundMix = require(script.Parent.Parent.SoundMix)

local RaceSound = {}

local SHOT_VOLUME, MUSIC_VOLUME = 0.7, 0.35
local BAND_WAITS = 0.35 -- seconds after the shot
local MOO_VOLUME, WIND_VOLUME = 0.6, 0.9
local HURRY = 1.1 -- how much faster (and higher) the home stretch is
local FADE = 1.2

export type RaceSound = { go: () -> (), hurry: (on: boolean) -> (), warn: (kind: string, seconds: number) -> (), pause: (on: boolean) -> (), stop: () -> () }

-- Nil until it has been uploaded.
local function make(name: string, volume: number, group: (Sound) -> ()): Sound?
	local id = SoundIds[name]
	if not id or id == 0 then
		return nil
	end
	local sound = Instance.new("Sound")
	sound.Name = name
	sound.SoundId = "rbxassetid://" .. id
	sound.Volume = volume
	group(sound)
	sound.Parent = SoundService
	return sound
end

function RaceSound.new(): RaceSound
	local shot, music = make("RaceShot", SHOT_VOLUME, SoundMix.effect), make("RaceMusic", MUSIC_VOLUME, SoundMix.music)
	local moo, wind = make("BullMooLong", MOO_VOLUME, SoundMix.effect), make("Wind", 0, SoundMix.effect)
	if wind then
		wind.Looped = true
	end
	local stopped = false
	if music then
		music.Looped = true
	end
	return {
		go = function()
			if shot then
				shot:Play()
			end
			if music then
				local band: Sound = music
				task.delay(BAND_WAITS, function()
					if not stopped then
						band:Play()
					end
				end)
			end
		end,
		hurry = function(on)
			if music and not stopped then
				TweenService:Create(music, TweenInfo.new(0.4), { PlaybackSpeed = if on then HURRY else 1 }):Play()
			end
		end,
		warn = function(kind, seconds)
			if stopped then
				return
			elseif kind == "bull" and moo then
				moo:Play()
			elseif kind == "tornado" and wind then
				local gust: Sound = wind
				gust:Play()
				TweenService:Create(gust, TweenInfo.new(seconds * 0.6), { Volume = WIND_VOLUME }):Play()
				task.delay(seconds, function()
					if not stopped then
						local fade = TweenService:Create(gust, TweenInfo.new(FADE), { Volume = 0 })
						fade.Completed:Once(function()
							gust:Stop()
						end)
						fade:Play()
					end
				end)
			end
		end,
		pause = function(on)
			if music and not stopped then
				if on then
					music:Pause()
				elseif music.TimePosition > 0 then
					music:Resume()
				end
			end
		end,
		stop = function()
			if stopped then
				return
			end
			stopped = true
			if music then
				TweenService:Create(music, TweenInfo.new(FADE), { Volume = 0 }):Play()
			end
			if wind then
				TweenService:Create(wind, TweenInfo.new(FADE), { Volume = 0 }):Play()
			end
			task.delay(FADE + 0.1, function()
				for _, sound in { shot or false, music or false, moo or false, wind or false } :: { any } do
					if sound then
						sound:Destroy()
					end
				end
			end)
		end,
	}
end

return RaceSound
