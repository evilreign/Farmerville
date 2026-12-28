--!strict
-- Which thing is in which slot of the numbered bar. No screen here, only the rules.
--   HotbarSlots.fill(saved, tools, before, limit) -> { [number]: ref }
--   HotbarSlots.drop(saved, shown, ref, to) -> saved     to nil: off the bar
--
-- saved: the slots the player filled (Shared/Config/Hotbar.luau). A tool they have that is
-- in none of those, such as the hammer or a bucket they just picked up, gets the first free
-- slot for as long as it is there. The player doesn't choose that, so it isn't saved.
local HotbarSlots = {}

type Slots = { [string]: string }
type Shown = { [number]: string }

-- tools: the things in the hand or the backpack, in the order they get a slot.
-- before: what this gave the last time, so that nothing hops about.
-- limit: how many slots this screen has room for.
function HotbarSlots.fill(saved: Slots, tools: { string }, before: Shown, limit: number): Shown
	local out: Shown, has = {}, {}
	for i = 1, limit do
		local ref = saved[tostring(i)]
		if ref then
			out[i] = ref
			has[ref] = true
		end
	end
	local loose = {}
	for _, ref in tools do
		if not has[ref] then
			has[ref] = true
			local old = nil
			for i = 1, limit do
				if before[i] == ref and not out[i] then
					old = i
				end
			end
			if old then
				out[old] = ref
			else
				table.insert(loose, ref)
			end
		end
	end
	for _, ref in loose do
		for i = 1, limit do
			if not out[i] then
				out[i] = ref
				break
			end
		end
	end
	return out
end

-- A slot dropped on another swaps the two. Something from the inventory takes the place of
-- what was there, which is still in the inventory.
function HotbarSlots.drop(saved: Slots, shown: Shown, ref: string, to: number?): Slots
	local out = table.clone(saved)
	for key, other in saved do
		if other == ref then
			out[key] = nil
		end
	end
	if not to then
		return out
	end
	local from = nil
	for i, other in shown do
		if other == ref then
			from = i
		end
	end
	local there = shown[to]
	if from and from ~= to then
		out[tostring(from)] = there
	end
	out[tostring(to)] = ref
	return out
end

return HotbarSlots
