-- LiveMap.luau
-- Things in Workspace.World that an admin moved, turned, deleted or added in the game itself, without Studio
-- (docs/MAP_EDITING.md, "In the game"). AdminService checks who asks; client/Build/MapMode.luau is the screen.
--
--   LiveMap.start()                          once the world stands: puts back what was saved, and listens
--   LiveMap.move(player, thing, to)          -> Result. Everyone in this server sees it right away
--   LiveMap.delete(player, thing)            -> Result
--   LiveMap.add(player, asset, to)           -> Result: a new piece, one of shared/MapPieces.luau
--   LiveMap.reset(player, thing)             -> Result: to where the published map has it
--   LiveMap.bringBack(player, near)          -> Result: the deleted thing closest to `near`
--   LiveMap.undo(player)                     -> Result: this player's last change
--   LiveMap.save(player)                     -> Result: their changes, for every server and for good
--   LiveMap.discard(player)                  -> Result: back to what was saved
--   LiveMap.leave(player)                    they left or their perks are off: saves, so that no work is lost
--   LiveMap.intoStudio() -> string           Edit mode: what was saved in the game, done to the world in Studio
-- A Result has `unsaved`: how many changes this player still has to save.
--
-- DataStore "FarmervilleMap_v1", a key for each world: "World0", "World1", "World2" (from Studio
-- "Studio_World0" and so on, so that trying it there leaves the real map alone):
--   { rev, edits = { [key] = Edit } }
-- An edit knows its thing by its folder, its name and where the published map has it, as in MapEdits. When
-- an update puts the thing somewhere else, or takes it out, the edit does nothing; it stays in the store.
-- The edit of an added piece has its model too (`a`), and its key is "new|" and a number of its own. Each server
-- makes the piece from that; where the place file has it already (intoStudio), the attribute FV_Added is its key.
-- Updating the game doesn't touch any of this. `tidied`, `thinned`: the crates and the fenced
-- spots were thinned out there, see tidy().
--
-- After a save the other servers hear of it (MessagingService) and read the store again. Roblox doesn't
-- promise that every message arrives, so they also look by themselves every few minutes.
-- Check: lune run tests/live_map/check.luau

local HttpService = game:GetService("HttpService")
local DataStoreService = game:GetService("DataStoreService")
local MessagingService = game:GetService("MessagingService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = game:GetService("ReplicatedStorage").Shared
local MapPieces = require(Shared.MapPieces)
local MapThings = require(Shared.MapThings)
local Places = require(Shared.Config.Places)
local Worlds = require(Shared.Config.Worlds)
local WorldBuilder = require(script.Parent.WorldBuilder)

local LiveMap = {}

LiveMap.STORE_NAME = "FarmervilleMap_v1"
local TOPIC = "MapChanged"
local LOOK_AGAIN = 300 -- seconds
local TRIES = 4
local MAX_UNDO = 200
local ADDED = "FV_Added"
local MOST_ADDED = 300 -- in one world, for the phones
local LOWEST, HIGHEST = -300, 1500 -- studs; further down Roblox destroys things

-- p, n, f: the thing's folder, name and place in the published map. t: where it goes. g: it is deleted.
-- a: the model of a piece that was added; p is where it is kept then, and f where it was put first
type Edit = { p: string, n: string, f: { number }, t: { number }?, g: boolean?, a: string? }
type Entry = {
	key: string,
	world: number,
	path: string,
	name: string,
	home: CFrame, -- where the published map has it
	folder: Instance,
	thing: Instance,
	edit: Edit?, -- how it is now
	saved: Edit?, -- how the store has it
	by: number?, -- who changed it since
	added: string?, -- its model. Without an edit it isn't in the world
}
type Saved = { rev: number, edits: { [string]: Edit }, tidied: boolean?, thinned: boolean? }

local entries: { [string]: Entry } = {}
local entryOf: { [Instance]: Entry } = {}
local revs: { [number]: number } = {} -- of each world, as far as this server knows
local undos: { [number]: { { entry: Entry, before: Edit?, by: number? } } } = {}
local saving = 0

-- Alex found these too many (January 2, 2027). Most of them go, once: open boxes of fruit and vegetables, and
-- the fences with hay, a cart or a trough inside (two of the scenes in World/Village.luau).
local TOO_MANY = { ["Village/Props"] = { Crate = true }, ["Market/Decor"] = { Crate_A = true, Crate_Stack = true, ProduceCrates = true, Basket_Produce = true } }
local FENCES, INSIDE = "Village/Fences", "Village/Props"
local IN_FENCE = { HayBale = true, Cart = true, Trough = true, MilkChurn = true }
local CLOSE, LEAST, WHOLE = 14, 3, 23 -- studs from its middle: this many of those make it one, and this far out they are part of it
local KEEP = 0.25 -- of those that nobody touched
local TOGETHER = 12 -- studs from something an admin put down: that one belongs to it

local function fail(message: string): any
	return { ok = false, error = message }
end

-------------------------------------------------------------------------------
-- Things
-------------------------------------------------------------------------------
local function round(n: number, to: number): number
	return math.round(n * to) / to
end

local function numbers(cf: CFrame): { number }
	local all = { cf:GetComponents() }
	for i, n in all do
		all[i] = round(n, if i <= 3 then 1000 else 1e6)
	end
	return all
end

local function worldOf(path: string, at: Vector3): number
	return tonumber(string.match(path, "^World(%d+)")) or WorldBuilder.worldAt(at)
end

local function newEntry(thing: Instance, path: string): Entry
	local home = (thing :: any):GetPivot() :: CFrame
	local p = home.Position
	local spot = string.format("%s|%s|%.2f|%.2f|%.2f", path, thing.Name, p.X, p.Y, p.Z)
	local key, n = spot, 1
	while entries[key] do -- two of the same on one spot
		n += 1
		key = spot .. "|" .. n
	end
	local entry: Entry = {
		key = key,
		world = worldOf(path, p),
		path = path,
		name = thing.Name,
		home = home,
		folder = thing.Parent :: Instance,
		thing = thing,
	}
	entries[key], entryOf[thing] = entry, entry
	return entry
end

local function blank(entry: Entry): Edit
	local p = entry.home.Position
	return { p = entry.path, n = entry.name, f = { round(p.X, 1000), round(p.Y, 1000), round(p.Z, 1000) }, a = entry.added }
end

-- Makes the thing in the world be as `edit` says; nil is how the published map has it.
-- A moved thing is a new copy: what players' own code remembers about the old one (where a fan turns, a
-- flame burns, or from how far a phone shows a bush) goes with the old one.
local function put(entry: Entry, edit: Edit?)
	entry.edit = edit
	local old = entry.thing
	if (edit and edit.g) or (entry.added and not edit) then
		old.Parent = nil
		return
	end
	local to = if edit and edit.t then CFrame.new(table.unpack(edit.t)) else entry.home
	local new: any = old:Clone()
	new:PivotTo(to)
	entry.thing = new
	entryOf[old], entryOf[new] = nil, entry
	new.Parent = entry.folder
	old:Destroy()
end

local function folderAt(path: string): Instance?
	local at: Instance? = Workspace:FindFirstChild(MapThings.WORLD)
	for name in string.gmatch(path, "[^/]+") do
		local inside: Instance? = nil
		for _, child in if at then at:GetChildren() else {} do
			if child.Name == name and child:IsA("Folder") then
				inside = child
				break
			end
		end
		at = inside
	end
	return at
end

-- The thing a saved edit is for. Nil: this map doesn't have it (any more), or it has to stay put.
local function find(edit: Edit): Entry?
	local folder = folderAt(edit.p)
	local standing: { Instance } = {}
	for _, child in if folder then folder:GetChildren() else {} do
		if child.Name == edit.n and child:IsA("PVInstance") then
			local known = entryOf[child]
			if not known or not (known.edit or known.saved) then
				table.insert(standing, child)
			end
		end
	end
	local i = MapThings.nearest(standing, Vector3.new(edit.f[1], edit.f[2], edit.f[3]))
	local thing = if i then standing[i] else nil
	if not thing or MapThings.isNeeded(thing, edit.p) then
		return nil
	end
	return entryOf[thing] or newEntry(thing, edit.p)
end

-- A piece that was added, not in the world yet: put() does that. Nil: this game doesn't have the model (yet),
-- or not that part of the world.
local function newPiece(key: string, asset: string, path: string, at: CFrame): Entry?
	local folder = folderAt(path)
	local thing = if folder then MapPieces.build(asset) else nil
	if not folder or not thing then
		return nil
	end
	thing:SetAttribute(ADDED, key)
	local entry: Entry = { key = key, world = worldOf(path, at.Position), path = path, name = thing.Name, home = at, folder = folder, thing = thing, added = asset }
	entries[key], entryOf[thing] = entry, entry
	return entry
end

-- The same for a saved edit.
local function findAdded(key: string, edit: Edit): Entry?
	local folder = folderAt(edit.p)
	for _, child in if folder then folder:GetChildren() else {} do
		if child:GetAttribute(ADDED) ~= key then
			continue
		end
		-- The place file has it. Moved by hand in Studio since, it stays there.
		local at = (child :: any):GetPivot() :: CFrame
		for _, known in { edit.f, edit.t or edit.f } do
			if (at.Position - Vector3.new(known[1], known[2], known[3])).Magnitude < 0.1 then
				local entry: Entry = { key = key, world = worldOf(edit.p, at.Position), path = edit.p, name = child.Name, home = at, folder = folder :: Instance, thing = child, added = edit.a }
				entries[key], entryOf[child] = entry, entry
				return entry
			end
		end
		return nil
	end
	return newPiece(key, edit.a :: string, edit.p, CFrame.new(edit.f[1], edit.f[2], edit.f[3]))
end

-------------------------------------------------------------------------------
-- The store
-------------------------------------------------------------------------------
local function store(): DataStore
	return DataStoreService:GetDataStore(LiveMap.STORE_NAME)
end

local function keyFor(world: number, real: boolean?): string
	return (if RunService:IsStudio() and not real then "Studio_World" else "World") .. world
end

local function ownWorlds(): { number }
	local own = { Worlds.HOME }
	for _, info in Worlds.LIST do
		if info.id ~= Worlds.HOME then
			table.insert(own, info.id)
		end
	end
	for i = #own, 1, -1 do
		if not Places.holds(own[i]) then
			table.remove(own, i)
		end
	end
	return own
end

local function readStore(world: number, real: boolean?): (boolean, Saved?)
	local ok, saved = pcall(function()
		local options = Instance.new("DataStoreGetOptions")
		options.UseCache = false -- other servers save too
		return (store():GetAsync(keyFor(world, real), options))
	end)
	if not ok then
		warn("[LiveMap] reading the saved map failed:", saved)
		return false, nil
	end
	return true, saved
end

local function tell(world: number, rev: number)
	if RunService:IsStudio() then
		return
	end
	local ok, err = pcall(function()
		MessagingService:PublishAsync(TOPIC, { world = world, rev = rev })
	end)
	if not ok then
		warn("[LiveMap] the other servers didn't hear of it, and will look by themselves:", err)
	end
end

-- What the store has for a world, done to this server's. Changes that somebody here hasn't saved stay.
local function take(world: number, saved: Saved): (number, number)
	if revs[world] and saved.rev < revs[world] then
		return 0, 0 -- an old answer
	end
	revs[world] = saved.rev
	local function set(entry: Entry, edit: Edit?)
		local unsaved = entry.edit ~= entry.saved
		entry.saved = edit
		if not unsaved then
			put(entry, edit)
		end
	end
	for key, entry in entries do
		if entry.world == world and entry.saved and not saved.edits[key] then
			set(entry, nil)
		end
	end
	local done, waiting = 0, 0
	for key, edit in saved.edits do
		local entry = entries[key]
		if not entry then
			entry = (if edit.a then findAdded(key, edit) else find(edit)) :: any
			if entry and entry.key ~= key then
				-- It stands a little differently since the update. From now on it goes by its old key.
				entries[entry.key] = nil
				entry.key = key
				entries[key] = entry
			end
		end
		if not entry then
			waiting += 1
			continue
		end
		done += 1
		local now = entry.saved
		local same = now ~= nil and now.g == edit.g and table.concat(now.t or {}, " ") == table.concat(edit.t or {}, " ")
		if not same then
			set(entry, edit)
		end
	end
	return done, waiting
end

type Group = { at: Vector3, near: number, things: { { thing: Instance, path: string } } } -- what goes or stays together

local function crates(): { Group }
	local groups = {}
	for path, names in TOO_MANY do
		local folder = folderAt(path)
		for _, thing in if folder then folder:GetChildren() else {} do
			if names[thing.Name] and thing:IsA("PVInstance") then
				table.insert(groups, { at = (thing :: any):GetPivot().Position, near = TOGETHER, things = { { thing = thing :: Instance, path = path } } })
			end
		end
	end
	return groups
end

local function flat(a: Vector3, b: Vector3): number
	return Vector3.new(a.X - b.X, 0, a.Z - b.Z).Magnitude
end

-- The fences that have something inside, each with all of that. A fence along a path isn't one.
local function fencedSpots(): { Group }
	local groups = {}
	local fences, props = folderAt(FENCES), folderAt(INSIDE)
	if not fences or not props then
		return groups
	end
	for _, fence in fences:GetChildren() do
		local lo, hi = Vector3.one * math.huge, Vector3.one * -math.huge
		for _, d in fence:GetDescendants() do
			if d:IsA("BasePart") then
				lo, hi = lo:Min(d.CFrame.Position), hi:Max(d.CFrame.Position)
			end
		end
		if not fence:IsA("PVInstance") or lo.X > hi.X then
			continue
		end
		local group: Group = { at = (lo + hi) / 2, near = WHOLE, things = { { thing = fence :: Instance, path = FENCES } } }
		local close = 0
		for _, thing in props:GetChildren() do
			local off = if IN_FENCE[thing.Name] and thing:IsA("PVInstance") then flat((thing :: any):GetPivot().Position, group.at) else math.huge
			if off < WHOLE then
				table.insert(group.things, { thing = thing, path = INSIDE })
				close += if off < CLOSE then 1 else 0
			end
		end
		if close >= LEAST then
			table.insert(groups, group)
		end
	end
	return groups
end

-- Takes most of these out of the map, one time for all servers, as changes like those an admin makes: "Bring
-- back deleted" works on them. What an admin moved stays, and so does what stands beside it.
-- mark: what in the store says that it was done
local function tidy(world: number, mark: string, find: () -> { Group })
	local ok, saved = readStore(world)
	if not ok or (saved and (saved :: any)[mark]) then
		return
	end
	local put: { Vector3 } = {}
	for _, entry in entries do
		if entry.edit and not entry.edit.g then
			table.insert(put, (entry.thing :: any):GetPivot().Position)
		end
	end
	local function room(at: Vector3, others: { Vector3 }): number
		local least = math.huge
		for _, other in others do
			least = math.min(least, flat(at, other))
		end
		return least
	end
	local stay: { Vector3 }, left: { Group } = {}, {}
	for _, group in find() do
		local touched = room(group.at, put) < group.near
		for _, one in group.things do
			local entry = entryOf[one.thing]
			touched = touched or (entry ~= nil and (entry.edit or entry.saved) ~= nil)
		end
		if touched then
			table.insert(stay, group.at)
		else
			table.insert(left, group)
		end
	end
	-- The ones that stay are spread out: each time the one that is furthest from those so far.
	for _ = 1, math.round(#left * KEEP) do
		local best, most = 1, -1
		for i, one in left do
			local free = math.min(room(one.at, stay), 1e6)
			if free > most then
				best, most = i, free
			end
		end
		table.insert(stay, (table.remove(left, best) :: any).at)
	end
	if #left == 0 then
		return
	end
	local out: { [string]: Edit } = {}
	for _, group in left do
		for _, one in group.things do
			local entry = entryOf[one.thing] or newEntry(one.thing, one.path)
			local edit = blank(entry)
			edit.g = true
			out[entry.key] = edit
		end
	end
	local done, now = pcall(function()
		return (store():UpdateAsync(keyFor(world), function(old: any)
			local new: any = if type(old) == "table" and type(old.edits) == "table" then old else { rev = 0, edits = {} }
			if new[mark] then
				return nil -- another server was first
			end
			new.rev += 1
			new[mark] = true
			for key, edit in out do
				new.edits[key] = new.edits[key] or edit
			end
			return new
		end))
	end)
	if not done then
		warn("[LiveMap] the map is thinned out when the next server starts:", now)
	elseif now then
		take(world, now :: any)
		tell(world, (now :: any).rev)
		print(string.format("[LiveMap] %s: %d taken off the map, %d stay", mark, #left, #stay))
	end
end

local function refresh(world: number, real: boolean?): (boolean, number, number)
	local ok, saved = readStore(world, real)
	if not ok then
		return false, 0, 0
	elseif not saved then
		return true, 0, 0
	end
	return true, take(world, saved)
end

-------------------------------------------------------------------------------
-- Changing things
-------------------------------------------------------------------------------
local function unsavedOf(userId: number): { Entry }
	local list = {}
	for _, entry in entries do
		if entry.by == userId and entry.edit ~= entry.saved then
			table.insert(list, entry)
		end
	end
	return list
end

local function done(player: any, entry: Entry?): any
	return { ok = true, noStateChange = true, name = if entry then entry.name else nil, unsaved = #unsavedOf(player.UserId) }
end

local function change(player: any, entry: Entry, edit: Edit?): any
	local list = undos[player.UserId] or {}
	undos[player.UserId] = list
	table.insert(list, { entry = entry, before = entry.edit, by = entry.by })
	if #list > MAX_UNDO then
		table.remove(list, 1)
	end
	entry.by = player.UserId
	put(entry, edit)
	return done(player, entry)
end

-- The entry of what the client clicked, or why that can't be changed.
local function asked(thing: any): (Entry?, string?)
	if typeof(thing) ~= "Instance" then
		return nil, "That isn't there any more. Try again."
	end
	local whole, path = MapThings.of(thing)
	if not whole then
		return nil, "Only pieces of the map can be moved."
	elseif MapThings.isNeeded(whole, path) then
		return nil, "The game needs that where it is."
	end
	return entryOf[whole] or newEntry(whole, path), nil
end

function LiveMap.move(player: any, thing: any, to: CFrame): any
	local entry, why = asked(thing)
	if not entry then
		return fail(why :: string)
	end
	local p = to.Position
	if p.Y < LOWEST or p.Y > HIGHEST or worldOf("", p) ~= worldOf("", entry.home.Position) then
		return fail("That's too far away.")
	end
	local edit = blank(entry)
	edit.t = numbers(to:Orthonormalize())
	return change(player, entry, edit)
end

function LiveMap.delete(player: any, thing: any): any
	local entry, why = asked(thing)
	if not entry then
		return fail(why :: string)
	end
	local edit = blank(entry)
	edit.t = if entry.edit then entry.edit.t else nil -- for when it comes back
	edit.g = true
	return change(player, entry, edit)
end

function LiveMap.add(player: any, asset: any, to: CFrame): any
	if not MapPieces.nameOf(asset) then
		return fail("That piece can't be added.")
	end
	local p = to.Position
	if p.Y < LOWEST or p.Y > HIGHEST then
		return fail("That's too far away.")
	end
	local world = worldOf("", p)
	local count = 0
	for _, entry in entries do
		if entry.added and entry.world == world and entry.edit and not entry.edit.g then
			count += 1
		end
	end
	if count >= MOST_ADDED then
		return fail(string.format("There are %d added pieces here, and that's the most. Delete one first.", count))
	end
	local path = if world == Worlds.HOME then "Village/Props" else "World" .. world .. "/Props"
	local entry = newPiece("new|" .. HttpService:GenerateGUID(false), asset, path, to)
	if not entry then
		return fail("That piece isn't in this version of the game yet.")
	end
	local edit = blank(entry)
	edit.t = numbers(to:Orthonormalize())
	return change(player, entry, edit)
end

function LiveMap.reset(player: any, thing: any): any
	local entry, why = asked(thing)
	if not entry then
		return fail(why :: string)
	elseif entry.added then
		return fail("You added that one, so it has no first place. Delete takes it away.")
	elseif not entry.edit then
		return fail("It's already where it was.")
	end
	return change(player, entry, nil)
end

function LiveMap.bringBack(player: any, near: Vector3): any
	local best: Entry?, nearest = nil, math.huge
	for _, entry in entries do
		local edit = entry.edit
		if edit and edit.g then
			local at = if edit.t then Vector3.new(edit.t[1], edit.t[2], edit.t[3]) else entry.home.Position
			local off = (at - near).Magnitude
			if off < nearest then
				best, nearest = entry, off
			end
		end
	end
	if not best then
		return fail("Nothing is deleted here.")
	end
	local edit = blank(best)
	edit.t = (best.edit :: Edit).t
	local result = change(player, best, if edit.t then edit else nil)
	result.distance = math.round(nearest)
	return result
end

function LiveMap.undo(player: any): any
	local list = undos[player.UserId]
	local last = list and table.remove(list)
	if not last then
		return fail("There's nothing to undo.")
	end
	put(last.entry, last.before)
	-- What was saved meanwhile is changed by this, so it has to be saved again.
	last.entry.by = if last.before == last.entry.saved then last.by else player.UserId
	return done(player, last.entry)
end

function LiveMap.discard(player: any): any
	for _, entry in unsavedOf(player.UserId) do
		put(entry, entry.saved)
	end
	undos[player.UserId] = nil
	return done(player)
end

-------------------------------------------------------------------------------
-- Saving
-------------------------------------------------------------------------------
local function saveWorld(world: number, list: { Entry }): boolean
	local wanted: { [string]: Edit | false } = {}
	for _, entry in list do
		wanted[entry.key] = entry.edit or false
	end
	for try = 1, TRIES do
		local ok, saved = pcall(function()
			return (store():UpdateAsync(keyFor(world), function(old: any)
				local new: Saved = if type(old) == "table" and type(old.edits) == "table" then old else { rev = 0, edits = {} }
				new.rev += 1
				for key, edit in wanted do
					new.edits[key] = if edit then edit else nil
				end
				return new
			end))
		end)
		if ok and saved then
			for _, entry in list do
				-- As it was sent: they may have moved it again since.
				local sent = wanted[entry.key]
				entry.saved = if sent then sent else nil
			end
			take(world, saved :: any)
			tell(world, (saved :: any).rev)
			return true
		end
		warn("[LiveMap] saving the map failed:", saved)
		if try < TRIES then
			task.wait(try)
		end
	end
	return false
end

function LiveMap.save(player: any): any
	local byWorld: { [number]: { Entry } } = {}
	local count = 0
	for _, entry in unsavedOf(player.UserId) do
		byWorld[entry.world] = byWorld[entry.world] or {}
		table.insert(byWorld[entry.world], entry)
		count += 1
	end
	saving += 1
	local ok = true
	for world, list in byWorld do
		ok = saveWorld(world, list) and ok
	end
	saving -= 1
	if not ok then
		return fail("Roblox couldn't save the map just now. Your changes are still here: try again in a moment.")
	end
	local result = done(player)
	result.count = count
	return result
end

function LiveMap.leave(player: any)
	if #unsavedOf(player.UserId) > 0 then
		LiveMap.save(player)
	end
	undos[player.UserId] = nil
end

-------------------------------------------------------------------------------
-- Starting
-------------------------------------------------------------------------------
function LiveMap.start()
	for _, world in ownWorlds() do
		task.spawn(function()
			for try = 1, 6 do
				local ok, count, waiting = refresh(world)
				if ok then
					if count + waiting > 0 then
						print(string.format("[LiveMap] %d changes made in the game are back in world %d, %d are for things this map doesn't have", count, world, waiting))
					end
					if world == Worlds.HOME then
						tidy(world, "tidied", crates)
						tidy(world, "thinned", fencedSpots)
					end
					break
				elseif RunService:IsStudio() then
					return -- no access to the store
				end
				task.wait(5 * try)
			end
			while not RunService:IsStudio() do
				task.wait(LOOK_AGAIN)
				refresh(world)
			end
		end)
	end
	Players.PlayerRemoving:Connect(LiveMap.leave)
	game:BindToClose(function()
		for _, player in Players:GetPlayers() do
			task.spawn(LiveMap.leave, player)
		end
		local waited = 0
		while saving > 0 and waited < 25 do
			waited += task.wait(0.1)
		end
	end)
	if RunService:IsStudio() then
		return
	end
	task.spawn(function()
		for try = 1, 6 do
			local ok, err = pcall(function()
				MessagingService:SubscribeAsync(TOPIC, function(message: any)
					local data = message.Data
					if type(data) ~= "table" or type(data.world) ~= "number" or type(data.rev) ~= "number" then
						return
					end
					if Places.holds(data.world) and data.rev > (revs[data.world] or 0) then
						refresh(data.world)
					end
				end)
			end)
			if ok then
				return
			end
			warn("[LiveMap] can't hear the other servers yet:", err)
			task.wait(10 * try)
		end
	end)
end

function LiveMap.intoStudio(): string
	assert(RunService:IsStudio() and not RunService:IsRunning(), "Only in Studio, with the game stopped.")
	local count, waiting = 0, 0
	for _, world in ownWorlds() do
		local ok, now, later = refresh(world, true)
		assert(ok, "Studio can't read the saved map. Turn on Game Settings > Security > Enable Studio Access to API Services.")
		count += now
		waiting += later
	end
	return string.format("%d changes made in the game are in this map now, %d were in it already or are for things it doesn't have. Save the place to keep them.", count, waiting)
end

return LiveMap
