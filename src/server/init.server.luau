-- Farmerville server entry point.
--   1. Remotes first, so clients can connect straight away.
--   2. The world: skipped if the place has a baked workspace.World (see
--      WorldBuilder.luau), otherwise built now by WorldBuilder.
--   3. Services, plots (always built at runtime) and players.

local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")

local Services = script.Services
local Net = require(Services.Net)

Net.createRemotes()

-- First of all: whoever joins gets what is left after this.
do
	local t0 = os.clock()
	local ok, gone = pcall(require(script.StudioLeftovers).clear)
	if ok then
		print(string.format("[Farmerville] %d instances for Studio only taken out in %.2fs", gone, os.clock() - t0))
	else
		warn("[Farmerville] what is for Studio only stays in: " .. tostring(gone))
	end
end

-- A restart sends everyone past an empty server on their way to a new one.
local RestartService = require(Services.RestartService)
if RestartService.isStopover() then
	RestartService.runStopover()
	return
end

local function timed(label: string, fn: () -> ())
	local t0 = os.clock()
	local ok, err = pcall(fn)
	if ok then
		print(string.format("[Farmerville] %s built in %.2fs", label, os.clock() - t0))
	else
		warn(string.format("[Farmerville] %s failed after %.2fs: %s", label, os.clock() - t0, tostring(err)))
	end
	return ok
end

-------------------------------------------------------------------------------
-- World: use the baked world if the place has one (WorldBuilder.bake() in
-- Studio), otherwise build it now exactly the same way.
-------------------------------------------------------------------------------
local WorldBuilder = require(script.WorldBuilder)
-- Farmerville and each world have a place of their own (Shared/Config/Places.luau).
local Places = require(game:GetService("ReplicatedStorage").Shared.Config.Places)
local atHome = Places.holds(0) -- the market and the farms are in this one
if WorldBuilder.isBaked() then
	-- Before anything that takes time: a player who joins meanwhile must find this world's spawn, not the farm's.
	timed("The worlds of this place", WorldBuilder.keepOwnWorlds)
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME) :: Instance
	print(string.format("[Farmerville] using the baked world (baked %s)", tostring(world:GetAttribute("BakedAt"))))
	if world:GetAttribute("BakedVersion") ~= WorldBuilder.VERSION then
		warn(string.format(
			"[Farmerville] The baked world is out of date (baked with %s, code is %s). In Edit mode run: require(game.ServerScriptService.Server.Fresh).bake() and save.",
			tostring(world:GetAttribute("BakedVersion") or "an older version"),
			WorldBuilder.VERSION
		))
	end
	-- Terrain look settings (water colour, material colours, clouds) are cheap
	-- and are re-applied in case the place was saved without them.
	local atmosphere = script:FindFirstChild("World") and script.World:FindFirstChild("Atmosphere")
	if atmosphere then
		timed("Atmosphere", function()
			(require(atmosphere) :: any).build(world)
		end)
	end
	WorldBuilder.ensureWorld1()
	WorldBuilder.ensureWorld2()
else
	timed("World", function()
		WorldBuilder.build()
	end)
	timed("The worlds of this place", WorldBuilder.keepOwnWorlds)
end

-------------------------------------------------------------------------------
-- Services
-------------------------------------------------------------------------------
local PlayerData = require(Services.PlayerData)
local ShopService = require(Services.ShopService)
local PlotService = require(Services.PlotService)
local AnimalService = require(Services.AnimalService)
local GoodsService = require(Services.GoodsService)
local CrateService = require(Services.CrateService)
local HotbarService = require(Services.HotbarService)
local LevelService = require(Services.LevelService)
local OrderService = require(Services.OrderService)
local ChaseService = require(Services.ChaseService)
local LeadService = require(Services.LeadService)
local WaterService = require(Services.WaterService)
local FeedService = require(Services.FeedService)
local FarmAnimalService = require(Services.FarmAnimalService)
local ReleaseService = require(Services.ReleaseService)
local BarnGateService = require(Services.BarnGateService)
local SwingService = require(Services.SwingService)
local BenchService = require(Services.BenchService)
local AdminService = require(Services.AdminService)
local TravelService = require(Services.TravelService)
local RocketService = require(Services.RocketService)
local MineService = require(Services.MineService)
local TicketService = require(Services.TicketService)
local World1Service = require(Services.World1Service)
local UpgradeService = require(Services.UpgradeService)
local WornGearService = require(Services.WornGearService)
local TrainingService = require(Services.TrainingService)
local SuggestionService = require(Services.SuggestionService)
local TutorialService = require(Services.TutorialService)
local ChangelogService = require(Services.ChangelogService)
local NewItemsService = require(Services.NewItemsService)
local SettingsService = require(Services.SettingsService)
local TradeService = require(Services.TradeService)
local LeaderboardService = require(Services.LeaderboardService)
local HammerService = require(Services.HammerService)
local WalkService = require(Services.WalkService)

PlayerData.start()
ShopService.init()
if atHome then
	timed("Farm gates", require(script.World.PlotSign).swap) -- before the plots write their names on them
end
timed("Plots", PlotService.init)
ShopService.start()
HammerService.start()
WalkService.start()
WaterService.start()
FeedService.start()
AnimalService.start()
GoodsService.start()
CrateService.start()
HotbarService.start()
NewItemsService.start()
LevelService.start()
OrderService.start()
ChaseService.start()
FarmAnimalService.start()
ReleaseService.start()
BarnGateService.start()
SwingService.start()
AdminService.start()
TravelService.start()
RocketService.start()
MineService.start()
TicketService.start()
UpgradeService.start()
SuggestionService.start()
TutorialService.start()
ChangelogService.start()
SettingsService.start()
TradeService.start()
local boards: { [string]: BasePart } = {} -- what the global leaderboards are written on
timed("Portals", require(script.World.Portal).ensure)
if atHome then
	timed("Fountain", require(script.World.Fountain).ensure)
	timed("Stall goods", require(script.World.StallGoods).ensure)
	timed("Trading post", require(script.World.TradingPost).ensure)
	timed("Training grounds", require(script.World.Training).ensure)
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	if not (world and world:GetAttribute("MapBase")) then
		-- For an older bake. In a newer one sortAssets does this, and a sign that is missing was deleted by hand.
		timed("Village props", require(script.World.VillageProps).swap)
		timed("Signs to the portal", require(script.World.PortalSign).ensure)
	end
	timed("Suggestion board", require(script.World.SuggestionBoard).ensure)
	timed("Leaderboards", function()
		boards = require(script.World.Leaderboards).ensure()
	end)
end
require(script.LiveMap).start() -- the world is complete: what admins moved in the game goes back to its place
timed("Benches to sit on", BenchService.start)
LeaderboardService.start(boards)
TrainingService.start()
timed("World 1 animals", World1Service.start)

-------------------------------------------------------------------------------
-- Players (including anyone who joined while the world was building)
-------------------------------------------------------------------------------
local handled: { [Player]: boolean } = {}

local function onPlayerAdded(player: Player)
	if handled[player] then
		return
	end
	handled[player] = true
	PlayerData.load(player, function()
		return player.Parent == Players
	end)
	if player.Parent ~= Players then
		-- Left while loading.
		PlayerData.release(player)
		handled[player] = nil
		return
	end
	LevelService.load(player)
	WornGearService.load(player)
	GoodsService.load(player)
	CrateService.load(player)
	OrderService.load(player)
	PlotService.claim(player)
	FarmAnimalService.load(player)
	if atHome then
		LeadService.welcome(player)
	end
	TicketService.load(player)
	TradeService.load(player)
	LeaderboardService.load(player)
	TravelService.arrive(player)
	if player.Parent ~= Players then
		return -- left meanwhile, and onPlayerRemoving did the rest
	end
	Net.pushState(player)
	if PlayerData.isUnsaved(player) then
		Net.notify(player, "We couldn't load your farm, so nothing you do now is saved. Your real farm is safe. Please leave and join again!", "error")
	end
end

local function onPlayerRemoving(player: Player)
	TradeService.release(player)
	LeadService.bringHome(player) -- the animal on their lasso, while their farm and data are still here
	FarmAnimalService.release(player)
	PlotService.release(player)
	TravelService.release(player)
	RocketService.release(player)
	TicketService.release(player)
	LeaderboardService.release(player)
	PlayerData.release(player)
	Net.forget(player)
	handled[player] = nil
end

Players.PlayerAdded:Connect(onPlayerAdded)
Players.PlayerRemoving:Connect(onPlayerRemoving)
RestartService.start()
require(Services.AnnounceService).start()
require(Services.AdminLevels).start()
for _, player in Players:GetPlayers() do
	task.spawn(onPlayerAdded, player)
end

print("[Farmerville] server ready")
