-- AdminList: who is an admin. Needs nothing else, so any service can use it.
--   AdminList.isListed(player)  true for the usernames in src/server/Admins.luau
--   AdminList.isAdmin(player)   the same, but only once that admin has turned
--                               their perks on. Every perk must check this one.
local Admins = require(script.Parent.Parent.Admins)

local AdminList = {}

-- Player attribute, true while an admin has their perks on. The server sets it
-- (AdminService). It isn't saved, so every visit starts as a regular player.
AdminList.PERKS_ON = "AdminPerksOn"

local allowed: { [string]: boolean } = {}
for _, name in Admins do
	allowed[string.lower(name)] = true
end

function AdminList.isListed(player: any): boolean
	return allowed[string.lower(player.Name)] == true
end

function AdminList.isAdmin(player: any): boolean
	return AdminList.isListed(player) and player:GetAttribute(AdminList.PERKS_ON) == true
end

return AdminList
