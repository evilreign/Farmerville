-- Net: the remotes, the Request dispatcher and the PlayerState push.
-- Contract: docs/NETWORK_API.md.
--
--   Net.createRemotes()                    -- call first thing on server start
--   Net.register(action, handler)          -- handler(player, payload) -> Result
--   Net.dispatch(player, action, payload)  -- what Request.OnServerInvoke runs
--   Net.addStateProvider(fn)               -- fn(player, state) fills fields
--   Net.pushState(player) / Net.notify(player, msg, kind) / Net.fireCrate(player, info)
--   Net.check.*                            -- payload validators (never trust the client)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local PlayerData = require(script.Parent.PlayerData)

local Net = {}

Net.RATE_CAPACITY = 20 -- burst
Net.RATE_REFILL = 12 -- requests per second sustained
Net.MAX_COORD = 1e5

local remotes: any = nil
local handlers: { [string]: (any, any) -> any } = {}
local providers: { (any, any) -> () } = {}
local buckets: { [any]: { tokens: number, last: number } } = {}

-- Tests set Net.testHook = function(kind, player, ...) to capture what would
-- be sent; real Players get the RemoteEvents.
Net.testHook = nil :: ((string, any, ...any) -> ())?

function Net.createRemotes()
	local folder = ReplicatedStorage:FindFirstChild("Remotes")
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "Remotes"
	end
	local function ensure(className: string, name: string)
		local r = folder:FindFirstChild(name)
		if not r then
			r = Instance.new(className)
			r.Name = name
			r.Parent = folder
		end
		return r
	end
	remotes = {
		Request = ensure("RemoteFunction", "Request"),
		StateChanged = ensure("RemoteEvent", "StateChanged"),
		Notify = ensure("RemoteEvent", "Notify"),
		CrateOpened = ensure("RemoteEvent", "CrateOpened"),
		AnimalClaimed = ensure("RemoteEvent", "AnimalClaimed"),
		Celebration = ensure("RemoteEvent", "Celebration"),
		Trade = ensure("RemoteEvent", "Trade"),
		RocketLaunch = ensure("RemoteEvent", "RocketLaunch"),
		Announcement = ensure("RemoteEvent", "Announcement"),
		-- The chaser's client streams where its animal is (ChaseService), so
		-- everyone watching sees the chase as the chaser does.
		ChaseSync = ensure("UnreliableRemoteEvent", "ChaseSync"),
	}
	folder.Parent = ReplicatedStorage
	local ok, err = pcall(function()
		remotes.Request.OnServerInvoke = function(player, action, payload)
			return Net.dispatch(player, action, payload)
		end
	end)
	if not ok then
		warn("[Net] could not bind Request.OnServerInvoke:", err) -- only happens outside Roblox
	end
	return remotes
end

local function isRealPlayer(player: any): boolean
	return typeof(player) == "Instance" and player:IsA("Player") and player.Parent ~= nil
end

local function fire(kind: string, player: any, ...)
	if Net.testHook then
		Net.testHook(kind, player, ...)
	end
	if remotes and isRealPlayer(player) then
		local remote = remotes[kind]
		if remote then
			local args = table.pack(...)
			pcall(function()
				remote:FireClient(player, table.unpack(args, 1, args.n))
			end)
		end
	end
end

-------------------------------------------------------------------------------
-- Validation helpers. Each returns the cleaned value or nil.
-------------------------------------------------------------------------------
local check = {}
Net.check = check

-- One of the remotes made by createRemotes (nil before it ran).
function Net.remote(name: string): Instance?
	return remotes and remotes[name]
end

function check.finite(n: any): boolean
	return type(n) == "number" and n == n and n ~= math.huge and n ~= -math.huge
end

function check.string(v: any, maxLen: number?): string?
	if type(v) ~= "string" or #v == 0 or #v > (maxLen or 64) then
		return nil
	end
	return v
end

function check.int(v: any, min: number, max: number): number?
	if not check.finite(v) or v % 1 ~= 0 or v < min or v > max then
		return nil
	end
	return v
end

function check.vector3(v: any): Vector3?
	if typeof(v) ~= "Vector3" then
		return nil
	end
	if not (check.finite(v.X) and check.finite(v.Y) and check.finite(v.Z)) then
		return nil
	end
	if math.abs(v.X) > Net.MAX_COORD or math.abs(v.Y) > Net.MAX_COORD or math.abs(v.Z) > Net.MAX_COORD then
		return nil
	end
	return v
end

function check.cframe(v: any): CFrame?
	if typeof(v) ~= "CFrame" then
		return nil
	end
	local comps = { v:GetComponents() }
	for i, c in comps do
		if not check.finite(c) then
			return nil
		end
		if i <= 3 and math.abs(c) > Net.MAX_COORD then
			return nil
		end
	end
	return v
end

-------------------------------------------------------------------------------
-- Dispatch
-------------------------------------------------------------------------------
function Net.register(action: string, handler: (any, any) -> any)
	handlers[action] = handler
end

function Net.fail(message: string)
	return { ok = false, error = message }
end

-- 1850 -> "1,850"
function Net.commas(n: number): string
	local grouped = string.reverse((string.gsub(string.reverse(string.format("%d", n)), "(%d%d%d)", "%1,")))
	return (string.gsub(grouped, "^,", ""))
end

function Net.needCoins(missing: number)
	return Net.fail("You need " .. Net.commas(missing) .. " more coins.")
end

local function takeToken(player: any): boolean
	local now = os.clock()
	local b = buckets[player]
	if not b then
		b = { tokens = Net.RATE_CAPACITY, last = now }
		buckets[player] = b
	end
	b.tokens = math.min(Net.RATE_CAPACITY, b.tokens + (now - b.last) * Net.RATE_REFILL)
	b.last = now
	if b.tokens < 1 then
		return false
	end
	b.tokens -= 1
	return true
end

function Net.dispatch(player: any, action: any, payload: any)
	if type(action) ~= "string" or #action > 32 then
		return Net.fail("Unknown request.")
	end
	if not takeToken(player) then
		return Net.fail("Slow down a little!")
	end
	local handler = handlers[action]
	if not handler then
		return Net.fail("Unknown request.")
	end
	if payload == nil then
		payload = {}
	elseif type(payload) ~= "table" then
		return Net.fail("Bad request.")
	end
	if not PlayerData.get(player) then
		return Net.fail("Your farm is still loading. Try again in a moment.")
	end
	local ok, result = pcall(handler, player, payload)
	if not ok then
		warn("[Net] " .. action .. " failed: " .. tostring(result))
		return Net.fail("Something went wrong. Please try again.")
	end
	if type(result) ~= "table" or type(result.ok) ~= "boolean" then
		return Net.fail("Something went wrong. Please try again.")
	end
	-- Read-only actions (GetEnclosure, TeleportHome, TeleportToShop) set noStateChange.
	if result.ok and not result.noStateChange then
		PlayerData.markDirty(player)
		Net.pushState(player)
	end
	result.noStateChange = nil
	return result
end

-------------------------------------------------------------------------------
-- State
-------------------------------------------------------------------------------
function Net.addStateProvider(fn: (any, any) -> ())
	table.insert(providers, fn)
end

function Net.buildState(player: any)
	local data = PlayerData.get(player)
	if not data then
		return nil
	end
	local inv = {}
	for id, count in data.inventory do
		if count > 0 then
			inv[id] = count
		end
	end
	local state = {
		coins = data.coins,
		inventory = inv,
		feedOpen = data.feedOpen,
		plotId = nil,
		landTier = data.landTier,
		barnTier = data.barnTier,
		crateShop = { endsAt = 0, stock = {} },
		isStudio = RunService:IsStudio(),
	}
	for _, fn in providers do
		fn(player, state)
	end
	return state
end

function Net.pushState(player: any)
	local state = Net.buildState(player)
	if state then
		fire("StateChanged", player, state)
	end
end

function Net.notify(player: any, message: string, kind: string?)
	fire("Notify", player, message, kind or "info")
end

function Net.fireCrate(player: any, info: any)
	fire("CrateOpened", player, info)
end

-- A new animal went into the bag (the lasso claim): the client opens the naming screen.
function Net.fireClaimed(player: any, record: any)
	fire("AnimalClaimed", player, record)
end

-- Someone levelled up or was reborn: { userId, kind = "speed" | "strength" | "rebirth", level }.
function Net.fireCelebration(player: any, info: any)
	fire("Celebration", player, info)
end

-- What the trade screens show (TradeService).
function Net.fireTrade(player: any, info: any)
	fire("Trade", player, info)
end

-- Someone goes aboard the rocket (RocketService): { userId, trip }.
function Net.fireRocket(player: any, info: any)
	fire("RocketLaunch", player, info)
end

-- An admin's message to everybody (AnnounceService): { from, text }.
function Net.fireAnnouncement(player: any, info: any)
	fire("Announcement", player, info)
end

function Net.forget(player: any)
	buckets[player] = nil
end

-- Studio-only dev tool.
Net.register("DevAddCoins", function(player)
	if not RunService:IsStudio() then
		return Net.fail("Dev tools are only available in Studio.")
	end
	local data = PlayerData.get(player)
	data.coins += 100000
	return { ok = true }
end)

return Net
