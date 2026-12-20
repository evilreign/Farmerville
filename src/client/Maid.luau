-- Collects connections, instances and cleanup functions and releases them together.
local Maid = {}
Maid.__index = Maid

function Maid.new()
	return setmetatable({ _tasks = {} }, Maid)
end

function Maid:give<T>(item: T): T
	table.insert(self._tasks, item)
	return item
end

function Maid:clean()
	local tasks = self._tasks
	self._tasks = {}
	for i = #tasks, 1, -1 do
		local t = tasks[i]
		local kind = typeof(t)
		if kind == "function" then
			local ok, err = pcall(t)
			if not ok then
				warn("[Maid] cleanup error:", err)
			end
		elseif kind == "RBXScriptConnection" then
			t:Disconnect()
		elseif kind == "Instance" then
			t:Destroy()
		elseif kind == "table" then
			if type(t.Disconnect) == "function" then
				t:Disconnect()
			elseif type(t.Destroy) == "function" then
				t:Destroy()
			elseif type(t.clean) == "function" then
				t:clean()
			end
		end
	end
end

Maid.Destroy = Maid.clean

return Maid
