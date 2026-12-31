-- What is new in the inventory and hasn't been looked at yet (Shared/NewItems.luau).
--   NewItems.has(ref) -> boolean
--   NewItems.count(belongs?) -> number   how many different things; belongs(kind, id) picks some
--   NewItems.seen(refs)                  they are on the screen now: no longer new
--   NewItems.Changed                     fires after either
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Net = require(script.Parent.Net)
local Signal = require(script.Parent.Signal)
local State = require(script.Parent.State)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Hotbar = require(Shared.Config.Hotbar)

local NewItems = {}
NewItems.Changed = Signal.new()

function NewItems.has(ref: string): boolean
	return State.current.newItems[ref] == true
end

function NewItems.count(belongs: ((string, string) -> boolean)?): number
	local n = 0
	for ref in State.current.newItems do
		local kind, id = Hotbar.split(ref)
		if kind and (not belongs or belongs(kind, id)) then
			n += 1
		end
	end
	return n
end

function NewItems.seen(refs: { string })
	if #refs == 0 then
		return
	end
	for _, ref in refs do
		State.current.newItems[ref] = nil -- until the server's next state says so too
	end
	NewItems.Changed:Fire()
	task.spawn(Net.request, "NewItemsSeen", { refs = refs })
end

State.Changed:Connect(function()
	NewItems.Changed:Fire()
end)

return NewItems
