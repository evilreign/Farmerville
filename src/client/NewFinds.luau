-- What was found for the animal index and hasn't been looked at yet (Shared/AnimalIndex.luau),
-- as NewItems is for the inventory.
--   NewFinds.count(section?) -> number   how many cards; only those on that section's page
--   NewFinds.of(card, section) -> ref?   the one that makes this card new
--   NewFinds.seen(refs)                  they are on the screen now: no longer new
--   NewFinds.Changed                     fires after either
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Net = require(script.Parent.Net)
local Signal = require(script.Parent.Signal)
local State = require(script.Parent.State)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalIndex = require(Shared.AnimalIndex)
local Animals = require(Shared.Animals)
local OpenZones = require(Shared.OpenZones)

local NewFinds = {}
NewFinds.Changed = Signal.new()

local sections: { [string]: AnimalIndex.Section } = {}
for _, section in AnimalIndex.SECTIONS do
	sections[section.id] = section
end

-- The zones whose animals this player's index shows. Admins can already walk into the
-- worlds that are still closed.
function NewFinds.zones(): { { string } }
	return if State.current.isAdmin then Animals.ZONES else OpenZones.of(Animals.ZONES)
end

-- Only what has a card in their index, so that the number always goes away by looking.
function NewFinds.count(only: string?): number
	local n = 0
	local zones: { { string } }? = nil
	for ref in State.current.newIndex do
		local id, variant = AnimalIndex.split(ref)
		local section = id and sections[id]
		if not section or (only and only ~= id) or AnimalIndex.count(State.current.index, variant, section.id) == 0 then
			continue
		end
		zones = zones or NewFinds.zones()
		if #AnimalIndex.cards(AnimalIndex.inZones({ variant }, zones :: { { string } }), section) > 0 then
			n += 1
		end
	end
	return n
end

function NewFinds.of(card: AnimalIndex.Card, section: string): string?
	for _, variant in card.variants do
		local ref = section .. "/" .. variant
		if State.current.newIndex[ref] and AnimalIndex.count(State.current.index, variant, section) > 0 then
			return ref
		end
	end
	return nil
end

function NewFinds.seen(refs: { string })
	if #refs == 0 then
		return
	end
	for _, ref in refs do
		State.current.newIndex[ref] = nil -- until the server's next state says so too
	end
	NewFinds.Changed:Fire()
	task.spawn(Net.request, "IndexSeen", { refs = refs })
end

State.Changed:Connect(function()
	NewFinds.Changed:Fire()
end)

return NewFinds
