-- ReleaseService: letting an animal in the bag go, for good.
--
--   ReleaseService.start()      after FarmAnimalService.start()
--
-- Request: ReleaseAnimal { uid, confirmed = true }   one of your animals that is in the bag
--
-- It becomes a wild animal where the player stands: anyone can chase it, and whoever wins
-- owns it. The one who let it go has to wait SHY_SECONDS, or the chase would start at once.
-- After GONE_SECONDS it is taken away, like one that ran off a farm (FarmAnimalService),
-- but never out of a chase or off a lasso.
--
-- Its food, water and growth stay with it (AnimalService.released), so letting an animal go
-- and catching it again never makes it ready sooner.
--
-- Not on somebody else's farm: it would be in their pens, and start a chase each time they
-- walk past. Check: lune run tests/release_animal/check.luau

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Trading = require(ReplicatedStorage.Shared.Config.Trading)
local Wary = require(ReplicatedStorage.Shared.Chase.Wary)

local AnimalService = require(script.Parent.AnimalService)
local ChaseService = require(script.Parent.ChaseService)
local FarmAnimalService = require(script.Parent.FarmAnimalService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local ReleaseService = {}

ReleaseService.GONE_SECONDS = FarmAnimalService.STRAY_SECONDS
ReleaseService.SHY_SECONDS = 60
ReleaseService.MOST = 10 -- of one player's, out at the same time
local AHEAD, AHEAD_PER_SIZE = 4, 3 -- studs in front of the player, further off the bigger it is
local LOOK_EVERY = 5

local out: { [number]: { [any]: boolean } } = {} -- by UserId, so that joining again doesn't start over

local function countOut(userId: number): number
	local n = 0
	for model in out[userId] or {} do
		if model.Parent and not model:GetAttribute("Caught") then
			n += 1
		else
			out[userId][model] = nil
		end
	end
	return n
end

local function busy(model: any): boolean
	return model:GetAttribute("ChasedBy") ~= nil or model:GetAttribute("LedBy") ~= nil or model:GetAttribute("Caught") ~= nil
end

local function takeAwayLater(model: any, userId: number)
	task.spawn(function()
		task.wait(ReleaseService.GONE_SECONDS)
		while model.Parent and busy(model) do
			task.wait(LOOK_EVERY)
		end
		if out[userId] then
			out[userId][model] = nil
			if next(out[userId]) == nil then
				out[userId] = nil
			end
		end
		if model.Parent then
			ChaseService.remove(model)
		end
	end)
end

local function release(player: any, payload: any): any
	local data = PlayerData.get(player)
	local rec = AnimalService.find(player, payload.uid)
	if not data or not rec then
		return Net.fail("That animal isn't yours.")
	elseif payload.confirmed ~= true then
		return Net.fail("Confirm letting it go first.")
	elseif player:GetAttribute(Trading.ATTRIBUTE) then
		return Net.fail("Finish your trade first.")
	elseif rec.placed then
		return Net.fail("Pick " .. rec.name .. " up first. You can only release animals from your inventory.")
	end
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not root or not humanoid or humanoid.Health <= 0 then
		return Net.fail("You can't do that right now.")
	end
	local spot = root.CFrame * CFrame.new(0, 0, -AHEAD - AHEAD_PER_SIZE * rec.size)
	for _, at in { root.Position, spot.Position } do
		local owner = FarmAnimalService.farmAt(at)
		if owner and owner ~= player then
			return Net.fail("You can't release animals on someone else's farm.")
		end
	end
	if countOut(player.UserId) >= ReleaseService.MOST then
		return Net.fail(string.format("%d animals that you released are still around. Wait until some are gone.", ReleaseService.MOST))
	end
	-- Out of the bag first, so that no second request can find it.
	AnimalService.remove(player, rec.uid)
	local ok, model = pcall(ChaseService.letOut, spot, rec.variant, rec.size, rec.finish)
	if not ok or not model then
		warn("[ReleaseService] couldn't let an animal out:", model)
		AnimalService.give(player, rec)
		return Net.fail("There's no room for it here. Try another spot.")
	end
	AnimalService.released[model] = { by = player.UserId, water = rec.water, food = rec.food, grow = rec.grow }
	Wary.set(model, player.UserId, ReleaseService.SHY_SECONDS)
	out[player.UserId] = out[player.UserId] or {}
	out[player.UserId][model] = true
	takeAwayLater(model, player.UserId)
	-- Saved now: after a crash it must not be back here and with whoever caught it.
	task.spawn(PlayerData.save, player)
	return { ok = true }
end

function ReleaseService.start()
	Net.register("ReleaseAnimal", release)
end

return ReleaseService
