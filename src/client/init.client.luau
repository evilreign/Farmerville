-- Farmerville client entry point (StarterPlayerScripts.Client).
-- All the work happens in the App module and its siblings.
-- A server that players only pass on their way to a new one (server RestartService).
if workspace:GetAttribute("Stopover") then
	require(game:GetService("ReplicatedStorage").Shared.LoadingScreen).hold("Moving you to a new server...", 0)
	return
end

local App = require(script:WaitForChild("App"))
App.start()
