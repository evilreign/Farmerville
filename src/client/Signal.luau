-- Tiny signal class (keeps tables intact, unlike BindableEvent which copies them).
local Signal = {}
Signal.__index = Signal

export type Connection = { Disconnect: (any) -> (), Connected: boolean }

function Signal.new()
	return setmetatable({ _handlers = {} }, Signal)
end

function Signal:Connect(fn: (...any) -> ()): Connection
	local handlers = self._handlers
	local handler = { fn = fn, connected = true }
	table.insert(handlers, handler)
	local connection = { Connected = true }
	function connection.Disconnect(_self)
		if handler.connected then
			handler.connected = false
			connection.Connected = false
			local index = table.find(handlers, handler)
			if index then
				table.remove(handlers, index)
			end
		end
	end
	return connection
end

function Signal:Once(fn: (...any) -> ()): Connection
	local connection
	connection = self:Connect(function(...)
		connection:Disconnect()
		fn(...)
	end)
	return connection
end

function Signal:Fire(...)
	for _, handler in table.clone(self._handlers) do
		if handler.connected then
			task.spawn(handler.fn, ...)
		end
	end
end

return Signal
