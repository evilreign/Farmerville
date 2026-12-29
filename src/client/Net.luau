-- Wraps ReplicatedStorage.Remotes (see docs/NETWORK_API.md).
--   Net.init()                      starts waiting for the remotes (non-blocking)
--   Net.request(action, payload)    -> Result (never errors; { ok = false, error } on failure)
--   Net.call(action, payload)       -> Result, and shows the error as a toast
--   Net.StateChanged / Net.Notify / Net.CrateOpened / Net.AnimalClaimed / Net.Celebration / Net.Trade / Net.RocketLaunch / Net.Announcement   Signals
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Signal = require(script.Parent.Signal)

local Net = {}

Net.StateChanged = Signal.new()
Net.Notify = Signal.new()
Net.CrateOpened = Signal.new()
Net.AnimalClaimed = Signal.new()
Net.Celebration = Signal.new()
Net.Trade = Signal.new()
Net.RocketLaunch = Signal.new()
Net.Announcement = Signal.new()
Net.Ready = Signal.new()

local requestRemote: RemoteFunction? = nil
local started = false

export type Result = { ok: boolean, error: string?, [string]: any }

local function hook(remotes: Instance)
	task.spawn(function()
		local stateChanged = (remotes:FindFirstChild("StateChanged") or remotes:WaitForChild("StateChanged", 60))
		if stateChanged and stateChanged:IsA("RemoteEvent") then
			stateChanged.OnClientEvent:Connect(function(state)
				Net.StateChanged:Fire(state)
			end)
		else
			warn("[Net] StateChanged remote missing")
		end
	end)
	task.spawn(function()
		local notify = (remotes:FindFirstChild("Notify") or remotes:WaitForChild("Notify", 60))
		if notify and notify:IsA("RemoteEvent") then
			notify.OnClientEvent:Connect(function(message, kind)
				Net.Notify:Fire(tostring(message), if type(kind) == "string" then kind else "info")
			end)
		end
	end)
	task.spawn(function()
		local crateOpened = (remotes:FindFirstChild("CrateOpened") or remotes:WaitForChild("CrateOpened", 60))
		if crateOpened and crateOpened:IsA("RemoteEvent") then
			crateOpened.OnClientEvent:Connect(function(info)
				if type(info) == "table" then
					Net.CrateOpened:Fire(info)
				end
			end)
		end
	end)
	task.spawn(function()
		local claimed = (remotes:FindFirstChild("AnimalClaimed") or remotes:WaitForChild("AnimalClaimed", 60))
		if claimed and claimed:IsA("RemoteEvent") then
			claimed.OnClientEvent:Connect(function(record)
				if type(record) == "table" then
					Net.AnimalClaimed:Fire(record)
				end
			end)
		end
	end)
	task.spawn(function()
		local celebration = (remotes:FindFirstChild("Celebration") or remotes:WaitForChild("Celebration", 60))
		if celebration and celebration:IsA("RemoteEvent") then
			celebration.OnClientEvent:Connect(function(info)
				if type(info) == "table" then
					Net.Celebration:Fire(info)
				end
			end)
		end
	end)
	task.spawn(function()
		local trade = (remotes:FindFirstChild("Trade") or remotes:WaitForChild("Trade", 60))
		if trade and trade:IsA("RemoteEvent") then
			trade.OnClientEvent:Connect(function(info)
				if type(info) == "table" then
					Net.Trade:Fire(info)
				end
			end)
		end
	end)
	task.spawn(function()
		local launch = (remotes:FindFirstChild("RocketLaunch") or remotes:WaitForChild("RocketLaunch", 60))
		if launch and launch:IsA("RemoteEvent") then
			launch.OnClientEvent:Connect(function(info)
				if type(info) == "table" then
					Net.RocketLaunch:Fire(info)
				end
			end)
		end
	end)
	task.spawn(function()
		local announcement = (remotes:FindFirstChild("Announcement") or remotes:WaitForChild("Announcement", 60))
		if announcement and announcement:IsA("RemoteEvent") then
			announcement.OnClientEvent:Connect(function(info)
				if type(info) == "table" then
					Net.Announcement:Fire(info)
				end
			end)
		end
	end)
	task.spawn(function()
		local request = (remotes:FindFirstChild("Request") or remotes:WaitForChild("Request", 60))
		if request and request:IsA("RemoteFunction") then
			requestRemote = request
			Net.Ready:Fire()
		else
			warn("[Net] Request remote missing")
		end
	end)
end

function Net.init()
	if started then
		return
	end
	started = true
	task.spawn(function()
		local remotes = ReplicatedStorage:FindFirstChild("Remotes") or ReplicatedStorage:WaitForChild("Remotes", 30)
		while not remotes do
			warn("[Net] still waiting for ReplicatedStorage.Remotes")
			remotes = ReplicatedStorage:WaitForChild("Remotes", 30)
		end
		hook(remotes)
	end)
end

function Net.isReady(): boolean
	return requestRemote ~= nil
end

function Net.request(action: string, payload: { [string]: any }?): Result
	if not requestRemote then
		-- Give a freshly joined client a moment to find the remotes.
		local deadline = os.clock() + 5
		while not requestRemote and os.clock() < deadline do
			task.wait(0.1)
		end
	end
	local remote = requestRemote
	if not remote then
		return { ok = false, error = "Still connecting to the server. Try again in a moment." }
	end
	local ok, result = pcall(function()
		return remote:InvokeServer(action, payload or {})
	end)
	if not ok then
		warn("[Net] request failed", action, result)
		return { ok = false, error = "Couldn't reach the server. Please try again." }
	end
	if type(result) ~= "table" then
		return { ok = false, error = "The server sent an unexpected reply." }
	end
	if result.ok ~= true then
		result.ok = false
		if type(result.error) ~= "string" or result.error == "" then
			result.error = "That didn't work."
		end
	end
	return result
end

local notifier: ((string, string) -> ())? = nil
function Net.setErrorHandler(fn: (string, string) -> ())
	notifier = fn
end

-- Like request, but shows a toast when it fails.
function Net.call(action: string, payload: { [string]: any }?): Result
	local result = Net.request(action, payload)
	if not result.ok and notifier then
		notifier(result.error or "That didn't work.", "error")
	end
	return result
end

return Net
