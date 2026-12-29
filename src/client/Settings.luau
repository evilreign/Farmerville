--!strict
-- The player's settings on this machine: does what they say, and has the server keep them.
-- The list of them, and how to add one: Shared/Config/Settings.luau.
--   Settings.start()          once
--   Settings.get(id) -> value
--   Settings.set(id, value)   works at once, and is saved a moment later
--   Settings.Changed          Signal (id)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Settings"))
local Net = require(script.Parent.Net)
local PhoneMode = require(script.Parent.PhoneMode)
local Signal = require(script.Parent.Signal)
local SoundMix = require(script.Parent.SoundMix)
local State = require(script.Parent.State)
local SunShadows = require(script.Parent.SunShadows)
local Motion = require(script.Parent.Training.Motion)

local Settings = {}

Settings.Changed = Signal.new()

local SAVE_AFTER = 1 -- seconds without another change

local values = Config.fresh()
local touched: { [string]: boolean } = {} -- changed here: what the server says comes too late for these
local loaded, started = false, false
local changes = 0

local function volumes()
	SoundMix.set(values.music / 100, values.sounds / 100)
end
local DOES: { [string]: () -> () } = {
	music = volumes,
	sounds = volumes,
	calm = function()
		Motion.set(values.calm)
	end,
	shadows = function()
		SunShadows.want(values.shadows)
	end,
	low = function()
		PhoneMode.setLow(values.low)
	end,
}

local function put(id: string, value: any)
	if values[id] ~= value then
		values[id] = value
		DOES[id]()
		Settings.Changed:Fire(id)
	end
end

function Settings.get(id: string): any
	return values[id]
end

-- Waits for the player's save first, or this would write the starting values over it.
local function save()
	changes += 1
	local mine = changes
	task.delay(SAVE_AFTER, function()
		while not loaded do
			task.wait(0.25)
		end
		if mine == changes then
			Net.request("SaveSettings", { settings = table.clone(values) })
		end
	end)
end

function Settings.set(id: string, value: any)
	local new = Config.clean({ [id] = value })[id]
	if new ~= values[id] then
		touched[id] = true
		put(id, new)
		save()
	end
end

function Settings.start()
	if started then
		return
	end
	started = true
	SoundMix.start()
	local function read()
		if loaded or not State.received then
			return
		end
		loaded = true
		for id, value in State.current.settings do
			if not touched[id] then
				put(id, value)
			end
		end
	end
	State.Changed:Connect(read)
	read()
end

return Settings
