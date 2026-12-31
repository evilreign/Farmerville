--!strict
-- What the racer hears: a shot for "GO!", the chase tune, which hurries up on the home stretch,
-- and everything they meet on the way. Only on their own machine, and not from a place: the camera
-- is always right behind them. (The files: assets/audio/make_race_*.py. Config/RaceSounds says
-- where the short ones are in theirs.)
--
--   local sound = RaceSound.new()   while the countdown runs, so all have loaded by "GO!"
--   sound.go()                      the shot, and the band right after it
--   sound.hurry(on)                 whether this is the home stretch
--   sound.play(name, volume?, pitch?)   a short one: "jump", "corn", "crack" (Config/RaceSounds)
--   sound.near(name, share)         "tornado" or "hooves", every frame: 0 far off, 1 right here
--   sound.warn(kind)                a surprise is coming: "bull" or "tornado"
--   sound.pause(on)                 holds it all where it is, and lets it go on
--   sound.stop()                    fades out and tidies up; calling it again does nothing

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Places = require(Shared.Config.RaceSounds)
local SoundIds = require(Shared.Chase.SoundIds)
local SoundMix = require(script.Parent.Parent.SoundMix)

local RaceSound = {}

local SHOT_VOLUME, MUSIC_VOLUME = 0.7, 0.35
local MOO_VOLUME = 0.6
local LOOPS = { tornado = { file = "RaceTornado", volume = 0.9 }, hooves = { file = "RaceHooves", volume = 0.8 } }
local QUIET = 0.35 -- of the music at most, while the tornado is right here
local EFFECT_VOLUME = 0.8
local VOICES = 6 -- short ones at a time. When all are busy, the oldest makes way
local BAND_WAITS = 0.35 -- seconds after the shot
local HURRY = 1.1 -- how much faster (and higher) the home stretch is
local FADE = 1.2
local LAST = 3.2 -- seconds after the race for the crow or the cheers to end

export type RaceSound = {
	go: () -> (),
	hurry: (on: boolean) -> (),
	play: (name: string, volume: number?, pitch: number?) -> (),
	near: (name: string, share: number) -> (),
	warn: (kind: string) -> (),
	pause: (on: boolean) -> (),
	stop: () -> (),
}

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
	local moo = make("BullMooLong", MOO_VOLUME, SoundMix.effect)
	local all: { Sound } = {}
	for _, sound in { shot or false, music or false, moo or false } :: { any } do
		if sound then
			table.insert(all, sound)
		end
	end
	local loops: { [string]: Sound } = {}
	for name, loop in LOOPS do
		local sound = make(loop.file, 0, SoundMix.effect)
		if sound then
			sound.Looped = true
			loops[name] = sound
			table.insert(all, sound)
		end
	end
	local voices: { Sound } = {}
	for _ = 1, VOICES do
		local sound = make("RaceEffects", EFFECT_VOLUME, SoundMix.effect)
		if sound then
			sound.PlaybackRegionsEnabled = true
			table.insert(voices, sound)
			table.insert(all, sound)
		end
	end
	local stopped, paused = false, false
	local held: { Sound } = {} -- what was playing when it was paused
	local last: { [string]: number } = {} -- which take of each was played last
	if music then
		music.Looped = true
	end

	local function play(name: string, volume: number?, pitch: number?)
		local takes = Places[name]
		local voice = voices[1]
		if stopped or not takes or not voice or not voice.IsLoaded then
			return -- one that is still on its way would come too late
		end
		-- One that is free, or else the one that has played longest: they are in that order.
		local pick = 1
		for i, v in voices do
			if not v.IsPlaying then
				pick = i
				break
			end
		end
		voice = table.remove(voices, pick) :: Sound
		table.insert(voices, voice)
		local take = (last[name] or math.random(#takes)) % #takes + 1 -- not the same one twice running
		last[name] = take
		voice:Stop()
		voice.PlaybackRegion = NumberRange.new(takes[take][1], takes[take][2])
		voice.PlaybackSpeed = pitch or 1
		voice.Volume = EFFECT_VOLUME * (volume or 1)
		voice:Play()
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
		play = play,
		near = function(name, share)
			local sound = loops[name]
			if not sound or stopped or paused then
				return
			end
			sound.Volume = LOOPS[name].volume * share * share
			if share > 0 and not sound.IsPlaying then
				sound:Play()
			elseif share <= 0 and sound.IsPlaying then
				sound:Stop()
			end
			if music and name == "tornado" then
				music.Volume = MUSIC_VOLUME * (1 - (1 - QUIET) * share * share)
			end
		end,
		warn = function(kind)
			play("warn")
			if kind == "bull" and moo and not stopped then
				moo:Play()
			end
		end,
		pause = function(on)
			if stopped or on == paused then
				return
			end
			paused = on
			if on then
				held = {}
				for _, sound in all do
					if sound.IsPlaying then
						sound:Pause()
						table.insert(held, sound)
					end
				end
			else
				for _, sound in held do
					sound:Resume()
				end
				held = {}
			end
		end,
		stop = function()
			if stopped then
				return
			end
			stopped = true
			for _, sound in { music or false, loops.tornado or false, loops.hooves or false } :: { any } do
				if sound then
					TweenService:Create(sound, TweenInfo.new(FADE), { Volume = 0 }):Play()
				end
			end
			task.delay(LAST, function()
				for _, sound in all do
					sound:Destroy()
				end
			end)
		end,
	}
end

return RaceSound
