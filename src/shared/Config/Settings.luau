--!strict
-- What a player can set in the settings menu (client UI/SettingsMenu.luau), in the order it shows.
-- The server keeps it with their save (Services/SettingsService.luau).
--
-- TO ADD ONE: a line in LIST here, and what it does in client/Settings.luau. The menu, the
-- save and the checks follow from the line.
--   kind   "level": 0 to 100, in steps of STEP. "switch": on or off
--   start  what it is until the player changes it
--
--   Settings.fresh() -> Values
--   Settings.clean(raw) -> Values     every setting, with anything odd back at its start
--   Settings.toSave(values) -> Values only what was changed, so that a new start still reaches the rest
-- Check: lune run tests/settings/check.luau
export type Setting = { id: string, kind: "level" | "switch", start: any, name: string, note: string }
export type Values = { [string]: any }

local Settings = {}

Settings.STEP = 10

Settings.LIST = {
	{ id = "music", kind = "level", start = 100, name = "Music", note = "Background and race music" },
	{ id = "sounds", kind = "level", start = 100, name = "Sounds", note = "Everything else you hear" },
	{ id = "calm", kind = "switch", start = false, name = "Reduce motion", note = "Calms the bull ride, and the race's start" },
	{ id = "shadows", kind = "switch", start = true, name = "Shadows", note = "Off can make the game run smoother" },
	{ id = "low", kind = "switch", start = false, name = "Lower graphics", note = "Less grass and glow, for a smoother game" },
} :: { Setting }

local function good(setting: Setting, value: any): any
	if setting.kind == "switch" then
		return if type(value) == "boolean" then value else setting.start
	elseif type(value) ~= "number" or value ~= value then
		return setting.start
	end
	return math.clamp(math.round(value / Settings.STEP) * Settings.STEP, 0, 100)
end

function Settings.clean(raw: any): Values
	local values = {}
	for _, setting in Settings.LIST do
		values[setting.id] = good(setting, if type(raw) == "table" then raw[setting.id] else nil)
	end
	return values
end

function Settings.fresh(): Values
	return Settings.clean(nil)
end

function Settings.toSave(values: any): Values
	local out = Settings.clean(values)
	for _, setting in Settings.LIST do
		if out[setting.id] == setting.start then
			out[setting.id] = nil
		end
	end
	return out
end

return Settings
