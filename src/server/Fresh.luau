--!strict
-- Command-bar runner that always uses the code currently synced into Studio.
--
-- Studio's Command Bar caches every ModuleScript it has required, so after a
-- `git pull` + Rojo sync, `require(...WorldBuilder).bake()` can silently run
-- the OLD code until Studio is restarted. This runner sidesteps the cache:
-- it swaps fresh copies of ServerScriptService.Server and
-- ReplicatedStorage.Shared into place, requires WorldBuilder from the copies
-- (brand-new instances, so nothing is cached), runs the command, then puts the
-- originals back and deletes the copies.
--
-- Usage (Command Bar, Edit mode):
--   require(game.ServerScriptService.Server.Fresh).bake()
--   require(game.ServerScriptService.Server.Fresh).sortAssets()
--   require(game.ServerScriptService.Server.Fresh).snapToGround()

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")

local Fresh = {}

local function run(command: string, ...: any): any
	local server = ServerScriptService:FindFirstChild("Server")
	local shared = ReplicatedStorage:FindFirstChild("Shared")
	assert(server and shared, "Server or Shared folder is missing: is Rojo connected?")

	local serverCopy = server:Clone()
	local sharedCopy = shared:Clone()
	local args = table.pack(...)
	local ok, result
	-- Swap the copies in so absolute paths (game.ReplicatedStorage.Shared...)
	-- resolve to the fresh modules too.
	server.Parent = nil
	shared.Parent = nil
	serverCopy.Parent = ServerScriptService
	sharedCopy.Parent = ReplicatedStorage
	ok, result = pcall(function()
		local WorldBuilder = require(serverCopy:FindFirstChild("WorldBuilder") :: ModuleScript) :: any
		print(string.format("[Farmerville] Running %s with WorldBuilder version %s", command, tostring(WorldBuilder.VERSION)))
		return WorldBuilder[command](table.unpack(args, 1, args.n))
	end)
	-- Always restore the originals, even if the command failed.
	serverCopy:Destroy()
	sharedCopy:Destroy()
	server.Parent = ServerScriptService
	shared.Parent = ReplicatedStorage
	if not ok then
		error(result, 0)
	end
	return result
end

function Fresh.bake()
	return run("bake")
end

function Fresh.sortAssets()
	return run("sortAssets")
end

function Fresh.snapToGround()
	return run("snapToGround")
end

function Fresh.clear()
	return run("clear", true)
end

return Fresh
