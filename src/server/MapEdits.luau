-- MapEdits.luau
-- Keeps what was changed by hand in Workspace.World when the world is baked again: things that were
-- moved, turned, resized, recoloured, added or deleted in Studio (docs/MAP_EDITING.md).
--
--   MapEdits.capture(world) -> Summary?   compares the world with how the code built it and writes the
--        differences down. nil if this world has no list to compare it with (baked by older code)
--   MapEdits.remember(world)              writes that list, right after a bake
--   MapEdits.apply(world) -> Summary      puts the differences back, after remember
--   MapEdits.around(world, change)        runs code that changes a baked world (new models in the place
--        of old ones, WorldBuilder.swapProps), without taking its changes for handwork
--   MapEdits.adopt(world) -> number       copies of our models that were pasted into Workspace go into the world
--   MapEdits.keepAsIs(world, path) -> number   counts a thing as changed by hand, for handwork from before the list
--   MapEdits.forget() / describe(summary)
--
-- WorldBuilder.bake, clear and sortAssets call all of this by themselves.
--
-- Everything is in ServerStorage.MapEdits, so it is saved with the place:
--   Built    what the code built: a number (also the attribute FV_MapId on the thing), where, how it looks
--   Moved, Gone   the differences; Waiting: those whose thing the last bake didn't build
--   Kept     copies of what was added or changed
-- A thing is known again after a bake by its folder, its name and where the code puts it.
-- A live server doesn't need it (StudioLeftovers.luau). Check: lune run tests/map_edits/check.luau

local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")
local ServerStorage = game:GetService("ServerStorage")
local Workspace = game:GetService("Workspace")

local Shared = game:GetService("ReplicatedStorage").Shared
local Assets = require(Shared.Util.Assets)

local MapEdits = {}

MapEdits.NAME = "MapEdits"
MapEdits.BASE = "MapBase" -- on the world: which list belongs to it. Server start leaves such a world as it is
local ID = "FV_MapId"
local HAND = "FV_Hand" -- on what was added by hand
local PATH = "MapPath"
local FOR, FOR_AT = "MapFor", "MapForAt" -- on an altered copy: whose place it takes, and where the code puts that
local CHUNK = 100000 -- a StringValue holds 200,000 characters
local SAME_SPOT, SAME_HEIGHT = 0.75, 6 -- studs; the height depends on the terrain

-- The game doesn't work without these. Deleted ones are back after a bake; moved ones stay moved.
local NEEDED = {
	"Nature/Boundary", "Village/Gates", "Market/Stalls", "Market/NPCs", "Market/ShopSpots", "Market/Paving", "Portal", "TradingPost",
	"Training", "Spawn", "World1/Gate", "World1/Tunnels", "World1/Boundary", "World2/Gate", "World2/Tunnels", "World2/Boundary",
	"World2/Looks", "World2/Paths",
}
local LOOKS_ONLY = { FV_Spin = true, FV_Bob = true, NightLight = true } -- tags that only make a thing move or glow

type Look = { number }
type Row = { id: number, path: string, name: string, at: CFrame, look: Look, needed: boolean }
type Edit = { path: string, name: string, from: { number }, to: { number }?, toPath: string? }
export type Summary = { moved: number, gone: number, kept: number, waiting: number, needed: { string } }

-------------------------------------------------------------------------------
-- Small things
-------------------------------------------------------------------------------
local function record(): Folder
	local folder = ServerStorage:FindFirstChild(MapEdits.NAME)
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = MapEdits.NAME
		folder.Parent = ServerStorage
	end
	return folder :: Folder
end

local function write(name: string, value: any)
	local folder = Instance.new("Folder")
	folder.Name = name
	local text = HttpService:JSONEncode(value)
	for i = 1, #text, CHUNK do
		local piece = Instance.new("StringValue")
		piece.Name = tostring((i - 1) // CHUNK + 1)
		piece.Value = string.sub(text, i, i + CHUNK - 1)
		piece.Parent = folder
	end
	local parent = record()
	local old = parent:FindFirstChild(name)
	if old then
		old:Destroy()
	end
	folder.Parent = parent
end

local function read(name: string): any
	local folder = record():FindFirstChild(name)
	if not folder then
		return {}
	end
	local pieces = {}
	for i = 1, #folder:GetChildren() do
		pieces[i] = (folder:FindFirstChild(tostring(i)) :: StringValue).Value
	end
	return HttpService:JSONDecode(table.concat(pieces))
end

local function round(n: number, to: number): number
	return math.round(n * to) / to
end

local function pivotOf(thing: Instance): CFrame
	return (thing :: any):GetPivot()
end

-- Every thing in the world: whatever is directly in a folder and has a place. What is inside a model belongs to it.
local function each(world: Instance, visit: (Instance, string) -> ())
	local function walk(folder: Instance, path: string)
		for _, child in folder:GetChildren() do
			if child:IsA("PVInstance") then
				visit(child, path)
			elseif child:IsA("Folder") then
				walk(child, if path == "" then child.Name else path .. "/" .. child.Name)
			end
		end
	end
	walk(world, "")
end

local function folderAt(world: Instance, path: string): Instance
	local at = world
	for name in string.gmatch(path, "[^/]+") do
		local inside: Instance? = nil
		for _, child in at:GetChildren() do
			if child.Name == name and child:IsA("Folder") then
				inside = child
				break
			end
		end
		if not inside then
			local made = Instance.new("Folder")
			made.Name = name
			made.Parent = at
			inside = made
		end
		at = inside :: Instance
	end
	return at
end

-- A few numbers that stay the same when a thing is moved or turned, and don't when it is resized,
-- painted or taken apart.
local function lookOf(thing: Instance): Look
	local pivot = pivotOf(thing).Position
	local parts, volume, reach, paint = 0, 0, 0, 0
	local function add(d: Instance)
		if d:IsA("BasePart") then
			local size, colour = d.Size, d.Color
			parts += 1
			volume += size.X * size.Y * size.Z
			reach += (d.CFrame.Position - pivot).Magnitude
			paint += colour.R + colour.G * 2 + colour.B * 3 + d.Transparency * 5 + d.Material.Value
		end
	end
	add(thing)
	local all = thing:GetDescendants()
	for _, d in all do
		add(d)
	end
	return { parts, #all, round(volume, 1000), round(reach, 1000), round(paint, 1000) }
end

local function looksSame(a: Look, b: Look): boolean
	return a[1] == b[1]
		and a[2] == b[2]
		and math.abs(a[3] - b[3]) <= 0.01 + 0.002 * math.abs(a[3])
		and math.abs(a[4] - b[4]) <= 0.02 + 0.01 * a[1]
		and math.abs(a[5] - b[5]) <= 0.01
end

local function standsSame(a: CFrame, b: CFrame): boolean
	return (a.Position - b.Position).Magnitude < 0.02
		and (a.RightVector - b.RightVector).Magnitude < 0.002
		and (a.UpVector - b.UpVector).Magnitude < 0.002
end

local function isNeeded(thing: Instance, path: string): boolean
	for _, start in NEEDED do
		if path == start or string.sub(path, 1, #start + 1) == start .. "/" then
			return true
		end
	end
	local all = thing:GetDescendants()
	table.insert(all, thing)
	for _, d in all do
		if d:IsA("ProximityPrompt") then
			return true
		end
		for _, tag in CollectionService:GetTags(d) do
			if not LOOKS_ONLY[tag] then
				return true
			end
		end
	end
	return false
end

-------------------------------------------------------------------------------
-- The list of what the code built
-------------------------------------------------------------------------------
local function readRows(): { Row }
	local saved = read("Built")
	local rows = {}
	for i, r in saved.rows or {} do
		local at = CFrame.fromMatrix(Vector3.new(r[4], r[5], r[6]), Vector3.new(r[7], r[8], r[9]), Vector3.new(r[10], r[11], r[12]))
		rows[i] = { id = r[1], path = saved.paths[r[2]], name = r[3], at = at, look = r[13], needed = r[14] == 1 }
	end
	return rows
end

local function writeRows(rows: { Row })
	local paths: { string }, number: { [string]: number } = {}, {}
	local out = {}
	for i, row in rows do
		if not number[row.path] then
			table.insert(paths, row.path)
			number[row.path] = #paths
		end
		local p, r, u = row.at.Position, row.at.RightVector, row.at.UpVector
		out[i] = {
			row.id, number[row.path], row.name, round(p.X, 1000), round(p.Y, 1000), round(p.Z, 1000), round(r.X, 1e5), round(r.Y, 1e5), round(r.Z, 1e5),
			round(u.X, 1e5), round(u.Y, 1e5), round(u.Z, 1e5), row.look, if row.needed then 1 else 0,
		}
	end
	write("Built", { paths = paths, rows = out })
end

local function rowFor(thing: Instance, path: string, id: number): Row
	thing:SetAttribute(ID, id)
	return { id = id, path = path, name = thing.Name, at = pivotOf(thing), look = lookOf(thing), needed = isNeeded(thing, path) }
end

local function hasList(world: Instance): boolean
	local base = world:GetAttribute(MapEdits.BASE)
	return base ~= nil and base == record():GetAttribute(MapEdits.BASE)
end

function MapEdits.remember(world: Instance)
	local rows = {}
	each(world, function(thing, path)
		table.insert(rows, rowFor(thing, path, #rows + 1))
	end)
	writeRows(rows)
	local base = HttpService:GenerateGUID(false)
	record():SetAttribute(MapEdits.BASE, base)
	world:SetAttribute(MapEdits.BASE, base)
end

-- Which thing is which row's, and what is left over. A copy made in Studio has the number of the
-- thing it was copied from: the one nearest to where the code put it is the original.
type Found = { thing: Instance, path: string }
local function match(world: Instance, rows: { Row }): ({ [number]: Found }, { Found })
	local byId: { [number]: Row } = {}
	for _, row in rows do
		byId[row.id] = row
	end
	local owner: { [number]: Found }, score: { [number]: number } = {}, {}
	local extra: { Found } = {}
	each(world, function(thing, path)
		local id = thing:GetAttribute(ID) :: number?
		local row = if id then byId[id] else nil
		local found = { thing = thing, path = path }
		if not (id and row) then
			table.insert(extra, found)
			return
		end
		local off = (pivotOf(thing).Position - row.at.Position).Magnitude + (if path == row.path then 0 else 1e6)
		if not owner[id] then
			owner[id], score[id] = found, off
		elseif off < score[id] then
			table.insert(extra, owner[id])
			owner[id], score[id] = found, off
		else
			table.insert(extra, found)
		end
	end)
	return owner, extra
end

-------------------------------------------------------------------------------
-- Writing the differences down
-------------------------------------------------------------------------------
local function editFrom(row: Row): Edit
	local p = row.at.Position
	return { path = row.path, name = row.name, from = { round(p.X, 1000), round(p.Y, 1000), round(p.Z, 1000) } }
end

-- A model straight from ReplicatedStorage.Assets isn't ready to stand in the world: it can fall.
local function settle(thing: Instance)
	local category = thing:GetAttribute(Assets.TEMPLATE)
	if category and not thing:GetAttribute("AssetName") and thing:IsA("Model") then
		Assets.settle(thing, category :: string)
	end
	if thing:IsA("BasePart") then
		thing.Anchored = true
	end
	for _, d in thing:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
		end
	end
end

function MapEdits.capture(world: Instance?): Summary?
	if not (world and hasList(world)) then
		return nil
	end
	local rows = readRows()
	local owner, extra = match(world, rows)
	local moved: { Edit }, gone: { Edit }, needed: { string } = {}, {}, {}
	local kept = Instance.new("Folder")
	kept.Name = "Kept"
	local function keep(found: Found, row: Row?)
		local copy = found.thing:Clone()
		if row then
			copy:SetAttribute(FOR, row.path .. "/" .. row.name)
			copy:SetAttribute(FOR_AT, row.at.Position)
		end
		copy:SetAttribute(ID, nil)
		copy:SetAttribute(HAND, true)
		copy:SetAttribute(PATH, found.path)
		copy.Parent = kept
	end
	local function isReplaced(row: Row): boolean
		for _, found in extra do
			if found.thing:GetAttribute(FOR) == row.path .. "/" .. row.name then
				local off = (found.thing:GetAttribute(FOR_AT) :: Vector3) - row.at.Position
				if Vector3.new(off.X, 0, off.Z).Magnitude < SAME_SPOT then
					return true
				end
			end
		end
		return false
	end
	for _, row in rows do
		local found = owner[row.id]
		if not found then
			-- A whole world or the market that isn't there wasn't decorating.
			local top = string.match(row.path, "^[^/]+")
			if row.needed and not isReplaced(row) then
				table.insert(needed, row.name)
			elseif not top or world:FindFirstChild(top) then
				table.insert(gone, editFrom(row))
			end
		elseif not looksSame(row.look, lookOf(found.thing)) or found.thing.Name ~= row.name then
			table.insert(gone, editFrom(row))
			keep(found, row)
		elseif found.path ~= row.path or not standsSame(row.at, pivotOf(found.thing)) then
			local edit = editFrom(row)
			edit.to = { pivotOf(found.thing):GetComponents() }
			edit.toPath = if found.path ~= row.path then found.path else nil
			table.insert(moved, edit)
		end
	end
	for _, found in extra do
		settle(found.thing)
		found.thing:SetAttribute(HAND, true)
		keep(found)
	end
	write("Moved", moved)
	write("Gone", gone)
	local folder = record()
	local old = folder:FindFirstChild("Kept")
	if old then
		old:Destroy()
	end
	kept.Parent = folder
	return { moved = #moved, gone = #gone, kept = #kept:GetChildren(), waiting = #read("Waiting"), needed = needed }
end

-------------------------------------------------------------------------------
-- Putting them back
-------------------------------------------------------------------------------
-- Does each edit to the thing it was for, if that is among `things`. Returns the edits without one.
local function redo(world: Instance, edits: { Edit }, things: { Found }): { Edit }
	local named: { [string]: { Found } } = {}
	for _, found in things do
		local key = found.path .. "|" .. found.thing.Name
		named[key] = named[key] or {}
		table.insert(named[key], found)
	end
	local left: { Edit }, seen: { [string]: boolean } = {}, {}
	local todo: { { edit: Edit, found: Found } } = {}
	for _, edit in edits do
		local spot = string.format("%s|%s|%.1f|%.1f|%.1f", edit.path, edit.name, edit.from[1], edit.from[2], edit.from[3])
		if seen[spot] then
			continue -- noted twice: the newest comes first
		end
		seen[spot] = true
		local list = named[edit.path .. "|" .. edit.name] or {}
		local best, nearest = nil, SAME_SPOT
		for i, found in list do
			local off = pivotOf(found.thing).Position - Vector3.new(edit.from[1], edit.from[2], edit.from[3])
			local flat = Vector3.new(off.X, 0, off.Z).Magnitude
			if flat < nearest and math.abs(off.Y) < SAME_HEIGHT then
				best, nearest = i, flat
			end
		end
		if best then
			table.insert(todo, { edit = edit, found = table.remove(list, best) :: Found })
		else
			table.insert(left, edit)
		end
	end
	for _, job in todo do
		local thing, to = job.found.thing, job.edit.to
		if to then
			(thing :: any):PivotTo(CFrame.new(table.unpack(to)))
			if job.edit.toPath then
				thing.Parent = folderAt(world, job.edit.toPath)
			end
		else
			thing:Destroy()
		end
	end
	return left
end

local function allEdits(): { Edit }
	local edits = read("Moved")
	for _, name in { "Gone", "Waiting" } do
		for _, edit in read(name) do
			table.insert(edits, edit)
		end
	end
	return edits
end

function MapEdits.apply(world: Instance): Summary
	local moved, gone = #read("Moved"), #read("Gone")
	local things: { Found } = {}
	each(world, function(thing, path)
		table.insert(things, { thing = thing, path = path })
	end)
	local left = redo(world, allEdits(), things)
	write("Waiting", left)
	local kept = record():FindFirstChild("Kept")
	local count = 0
	for _, copy in if kept then kept:GetChildren() else {} do
		local thing = copy:Clone()
		thing.Parent = folderAt(world, thing:GetAttribute(PATH) :: string)
		thing:SetAttribute(PATH, nil)
		count += 1
	end
	return { moved = moved, gone = gone, kept = count, waiting = #left, needed = {} }
end

-------------------------------------------------------------------------------
-- Changes by code in a world that is baked already
-------------------------------------------------------------------------------
function MapEdits.around(world: Instance, change: () -> any): any
	if not MapEdits.capture(world) then
		local result = change()
		MapEdits.remember(world) -- the first time: from here on everything counts
		return result
	end
	local rows = readRows()
	local owner = match(world, rows)
	local before: { [number]: { at: CFrame, same: boolean } } = {}
	for _, row in rows do
		local found = owner[row.id]
		if found then
			before[row.id] = { at = pivotOf(found.thing), same = looksSame(row.look, lookOf(found.thing)) }
		end
	end

	local result = change()

	local extra
	owner, extra = match(world, rows)
	local after: { Row } = {}
	local last = 0
	for _, row in rows do
		last = math.max(last, row.id)
		local was, found = before[row.id], owner[row.id]
		if was and not found then
			continue -- the code took it away
		elseif was and found then
			-- What the code did to it, done to where the code had it: what was moved by hand stays moved.
			row.at = row.at * (was.at:Inverse() * pivotOf(found.thing))
			if was.same then
				row.look = lookOf(found.thing)
			end
		end
		table.insert(after, row)
	end
	local new: { Found } = {}
	for _, found in extra do
		if not found.thing:GetAttribute(HAND) then
			table.insert(new, found)
		end
	end
	-- Something that was deleted by hand and is put up again goes again.
	local edits = read("Gone")
	for _, edit in read("Waiting") do
		table.insert(edits, edit)
	end
	redo(world, edits, new)
	for _, found in new do
		if found.thing.Parent then
			last += 1
			table.insert(after, rowFor(found.thing, found.path, last))
		end
	end
	writeRows(after)
	return result
end

-------------------------------------------------------------------------------
-- The rest
-------------------------------------------------------------------------------
-- Ctrl+V puts a copy in Workspace, where sortAssets would take it for a new import of that model.
function MapEdits.adopt(world: Instance, worldAt: (Vector3) -> number): number
	local count = 0
	for _, thing in Workspace:GetChildren() do
		if thing:IsA("PVInstance") and (thing:GetAttribute("AssetName") or thing:GetAttribute(Assets.TEMPLATE)) then
			local id = worldAt(pivotOf(thing).Position)
			settle(thing)
			thing.Parent = folderAt(world, if id == 0 then "Village/Props" else "World" .. id .. "/Props")
			thing:SetAttribute(ID, nil)
			thing:SetAttribute(HAND, true)
			count += 1
		end
	end
	return count
end

-- "Market/Decor/Fountain": a bake puts back exactly what stands there now. How many things have that name.
function MapEdits.keepAsIs(world: Instance, path: string): number
	assert(hasList(world), "This world has no list of what the code built: run sortAssets() first.")
	local rows = readRows()
	local count = 0
	for _, row in rows do
		if row.path .. "/" .. row.name == path then
			row.look = { -1, -1, -1, -1, -1 } -- like nothing that can stand there
			count += 1
		end
	end
	writeRows(rows)
	return count
end

-- The next bake gives the map as the code has it. The world as it stands stays until then.
function MapEdits.forget()
	local folder = ServerStorage:FindFirstChild(MapEdits.NAME)
	if folder then
		folder:Destroy()
	end
end

function MapEdits.describe(s: Summary): string
	local text = string.format("Changed by hand: %d moved, %d deleted, %d added or altered", s.moved, s.gone, s.kept)
	if s.waiting > 0 then
		text ..= string.format(". %d changes are for things the code doesn't build now; they wait until it does", s.waiting)
	end
	if #s.needed > 0 then
		text ..= ". The game needs these, so a bake puts them back: " .. table.concat(s.needed, ", ")
	end
	return text
end

return MapEdits
