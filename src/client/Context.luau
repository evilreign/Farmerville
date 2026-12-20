-- Holds the local player and PlayerGui once the client has started.
-- Modules read Context instead of Players.LocalPlayer so that requiring them
-- never yields or errors (useful for offline tests).
local Context = {
	player = nil :: Player?,
	playerGui = nil :: Instance?,
}

return Context
