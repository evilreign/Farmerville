-- WalkService: counts what stops players while they hold a walking key (client KeepWalking),
-- as custom events on the Creator Dashboard: WalkStopped_Lost, _Focus, _Paused and _Frozen.

local AnalyticsService = game:GetService("AnalyticsService")

local Net = require(script.Parent.Net)

local WalkService = {}

local KINDS = { Lost = true, Focus = true, Paused = true, Frozen = true }
local EVERY = 30 -- seconds between two of the same kind from one player

local last: { [any]: { [string]: number } } = setmetatable({}, { __mode = "k" }) :: any

local function stopped(player: any, payload: any)
	local what = Net.check.string(payload.what, 16)
	if not what or not KINDS[what] then
		return Net.fail("Bad request.")
	end
	local mine = last[player] or {}
	last[player] = mine
	local now = os.clock()
	if now - (mine[what] or -math.huge) >= EVERY then
		mine[what] = now
		print("[WalkService]", player.Name, what)
		pcall(function()
			AnalyticsService:LogCustomEvent(player, "WalkStopped_" .. what)
		end)
	end
	return { ok = true, noStateChange = true }
end

function WalkService.start()
	Net.register("WalkStopped", stopped)
end

return WalkService
