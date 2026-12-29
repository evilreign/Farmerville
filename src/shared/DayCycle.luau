--!strict
-- The time of day. Only numbers: everything follows from the server's clock, so every player
-- on every server sees the same sky, and nothing has to be sent or saved.
--
--   DayCycle.now() -> number                     seconds since this day's sunrise, 0 up to LENGTH
--   DayCycle.clock(seconds) -> number            Lighting.ClockTime then: sunrise at 6, sunset at 18
--   DayCycle.sky(clock) -> (number, number)      how much night it is, and how much sunrise or sunset: 0 to 1
--
-- What it looks like: client/DayNight.luau. Check: lune run tests/day_cycle/check.luau
local DayCycle = {}

DayCycle.DAY = 10 * 60 -- seconds from sunrise to sunset
DayCycle.NIGHT = DayCycle.DAY / 2
DayCycle.LENGTH = DayCycle.DAY + DayCycle.NIGHT

local SUNRISE, SUNSET = 6, 18
-- The sun's height (1 at noon, -1 at midnight) where it starts to get dark, and where it is night.
local DUSK_FROM, NIGHT_FROM = 0.3, -0.15
local GLOW_AT, GLOW_WIDTH = 0.04, 0.24 -- the height with the most orange, and how far up and down that goes

local function smooth(x: number): number
	local t = math.clamp(x, 0, 1)
	return t * t * (3 - 2 * t)
end

function DayCycle.now(): number
	return workspace:GetServerTimeNow() % DayCycle.LENGTH
end

function DayCycle.clock(seconds: number): number
	local at = seconds % DayCycle.LENGTH
	if at < DayCycle.DAY then
		return SUNRISE + (SUNSET - SUNRISE) * at / DayCycle.DAY
	end
	return (SUNSET + (24 - SUNSET + SUNRISE) * (at - DayCycle.DAY) / DayCycle.NIGHT) % 24
end

function DayCycle.sky(clock: number): (number, number)
	local height = math.sin((clock - SUNRISE) / 12 * math.pi)
	local night = smooth((DUSK_FROM - height) / (DUSK_FROM - NIGHT_FROM))
	local glow = smooth(1 - math.abs(height - GLOW_AT) / GLOW_WIDTH)
	return night, glow
end

return DayCycle
