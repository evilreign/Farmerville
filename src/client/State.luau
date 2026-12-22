-- The latest PlayerState from the server plus a Changed signal.
--   State.current            the newest state table (always has every field)
--   State.Changed:Connect(fn) fn(newState, oldState)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Progression = require(Shared.Config.Progression)
local WorldLayout = require(Shared.Config.WorldLayout)
local AnimalInfo = require(Shared.AnimalInfo)
local Signal = require(script.Parent.Signal)

export type PlayerState = {
	coins: number,
	inventory: { [string]: number },
	plotId: number?,
	landTier: number,
	barnTier: number,
	shopRotation: { endsAt: number, items: { string } },
	animals: { AnimalInfo.AnimalRecord }, -- every owned animal, placed or in the bag
	tickets: { [string]: number }, -- zone tickets by Worlds.ticketKey
	ticketsOnSale: { [string]: boolean }, -- by Worlds.ticketKey: the zone is open and built
	worlds: { [string]: boolean }, -- world id (as a string) -> the portal can go there
	isStudio: boolean,
	isAdmin: boolean, -- may use the admin panel and fly
}

local State = {}

State.received = false -- true once the server has sent a state
State.current = {
	coins = 0,
	inventory = {},
	plotId = nil,
	landTier = 1,
	barnTier = 1,
	shopRotation = { endsAt = 0, items = {} },
	animals = {},
	tickets = {},
	ticketsOnSale = {},
	worlds = {},
	isStudio = false,
	isAdmin = false,
} :: PlayerState

State.Changed = Signal.new()

local function sanitize(raw: any): PlayerState
	local s = if type(raw) == "table" then raw else {}
	local rotation = if type(s.shopRotation) == "table" then s.shopRotation else {}
	local plotId = tonumber(s.plotId)
	if plotId and not WorldLayout.PLOTS[plotId] then
		plotId = nil
	end
	return {
		coins = tonumber(s.coins) or 0,
		inventory = if type(s.inventory) == "table" then s.inventory else {},
		plotId = plotId,
		landTier = math.clamp(tonumber(s.landTier) or 1, 1, #Progression.LAND_TIERS),
		barnTier = math.clamp(tonumber(s.barnTier) or 1, 1, #Progression.BARN_TIERS),
		shopRotation = {
			endsAt = tonumber(rotation.endsAt) or 0,
			items = if type(rotation.items) == "table" then rotation.items else {},
		},
		animals = if type(s.animals) == "table" then s.animals else {},
		tickets = if type(s.tickets) == "table" then s.tickets else {},
		ticketsOnSale = if type(s.ticketsOnSale) == "table" then s.ticketsOnSale else {},
		worlds = if type(s.worlds) == "table" then s.worlds else {},
		isStudio = s.isStudio == true,
		isAdmin = s.isAdmin == true,
	}
end

function State.set(raw: any)
	local old = State.current
	State.current = sanitize(raw)
	State.received = true
	State.Changed:Fire(State.current, old)
end

function State.count(itemId: string): number
	return tonumber(State.current.inventory[itemId]) or 0
end

function State.plotInfo(): WorldLayout.PlotInfo?
	local id = State.current.plotId
	return if id then WorldLayout.PLOTS[id] else nil
end

-- The player's plot model, or nil if there is none or it has not streamed in.
function State.plotModel(): Model?
	local id = State.current.plotId
	if not id then
		return nil
	end
	local plots = workspace:FindFirstChild("Plots")
	local plot = plots and plots:FindFirstChild("Plot_" .. id)
	return plot :: Model?
end

-- Side length of the unlocked land square in studs.
function State.landSize(): number
	local plot = State.plotModel()
	local attr = plot and plot:GetAttribute("LandSize")
	local fromTier = Progression.LAND_TIERS[State.current.landTier].size
	if type(attr) == "number" and attr > 0 then
		-- Trust whichever is newer: the state arrives before the plot attribute replicates.
		return math.max(attr, fromTier)
	end
	return fromTier
end

function State.landTierInfo(): Progression.LandTier
	return Progression.LAND_TIERS[State.current.landTier]
end

function State.barnTierInfo(): Progression.BarnTier
	return Progression.BARN_TIERS[State.current.barnTier]
end

return State
