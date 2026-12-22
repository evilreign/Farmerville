-- AdminList: who is an admin. Needs nothing else, so any service can use it.
--   AdminList.isAdmin(player)   true for the usernames in src/server/Admins.luau
local Admins = require(script.Parent.Parent.Admins)

local AdminList = {}

local allowed: { [string]: boolean } = {}
for _, name in Admins do
	allowed[string.lower(name)] = true
end

function AdminList.isAdmin(player: any): boolean
	return allowed[string.lower(player.Name)] == true
end

return AdminList
