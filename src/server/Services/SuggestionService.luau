-- SuggestionService: the notes players leave on the suggestion board in the market.
--
-- DataStore "FarmervilleSuggestions_v1", key "notes", shared by every server:
--   { { id, userId, name, text, at } }   oldest first; at is os.time()
--
-- Requests:
--   LeaveSuggestion { text }     anyone
--   ReadSuggestions { page }     admins only: newest first -> notes, page, pages, total
--   RemoveSuggestion { id }      admins only, takes a note down for good
--
-- Only text that passed Roblox's filter is saved. Filters change, so a note goes
-- through it again when an admin reads it. The writer may be offline by then, and
-- the filter needs someone who is online, so that time it runs as the reader.

local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TextService = game:GetService("TextService")

local Suggestions = require(ReplicatedStorage.Shared.Config.Suggestions)
local AdminList = require(script.Parent.AdminList)
local Net = require(script.Parent.Net)

local SuggestionService = {}

SuggestionService.STORE_NAME = "FarmervilleSuggestions_v1"
SuggestionService.KEY = "notes"
-- All notes share one key, which holds 4 MB. Full, they take at most about 1.5 MB.
SuggestionService.MAX_NOTES = 1000
SuggestionService.MAX_PER_PLAYER = 25 -- so nobody can fill the board alone
SuggestionService.COOLDOWN = 15 -- seconds between a player's notes

type Note = { id: string, userId: number, name: string, text: string, at: number }

local UNREACHABLE = "The board can't be reached right now. Please try again in a moment."

local sending: { [any]: boolean } = {}
local lastSent: { [any]: number } = setmetatable({}, { __mode = "k" }) :: any

local function store(): DataStore
	return DataStoreService:GetDataStore(SuggestionService.STORE_NAME)
end

-- Trims, and joins line breaks and runs of spaces. Nil if nothing is left or it is longer than
-- `most` characters (a note's, if left out).
function SuggestionService.cleanText(raw: any, most: number?): string?
	local max = most or Suggestions.MAX_LENGTH
	local text = Net.check.string(raw, max * 4) -- up to 4 bytes a character
	if not text or not utf8.len(text) then
		return nil
	end
	text = string.gsub(text, "[%c%s]+", " ")
	text = string.match(text, "^%s*(.-)%s*$") or ""
	local length = utf8.len(text) or 0
	if length == 0 or length > max then
		return nil
	end
	return text
end

-- Changes the saved notes. `change` gets the list and returns an error message, or
-- nil to save it. It can run more than once.
local function update(change: ({ Note }) -> string?): string?
	local problem: string? = nil
	local ok, err = pcall(function()
		store():UpdateAsync(SuggestionService.KEY, function(saved: any)
			local notes = if saved == nil then {} else saved
			problem = change(notes)
			if problem then
				return nil -- leaves what is saved alone
			end
			return notes
		end)
	end)
	if not ok then
		warn("[SuggestionService] saving failed:", err)
		return UNREACHABLE
	end
	return problem
end

local function post(player: any, text: string): string?
	local ok, filtered = pcall(function()
		return TextService:FilterStringAsync(text, player.UserId):GetNonChatStringForBroadcastAsync()
	end)
	if not ok then
		warn("[SuggestionService] text filter failed:", filtered)
		return "Couldn't check your note. Please try again."
	end
	if filtered ~= text then
		return "Roblox's text filter blocked part of that. Try wording it another way."
	end
	local note: Note = { id = HttpService:GenerateGUID(false), userId = player.UserId, name = player.Name, text = text, at = os.time() }
	return update(function(notes)
		if #notes >= SuggestionService.MAX_NOTES then
			return "The board is full right now. Please try again later."
		end
		local mine = 0
		for _, other in notes do
			if other.id == note.id then
				return nil -- a retry of a save that went through
			end
			if other.userId == note.userId then
				mine += 1
			end
		end
		if mine >= SuggestionService.MAX_PER_PLAYER then
			return "You have a lot of notes up already. Give us some time to read them!"
		end
		table.insert(notes, note)
		return nil
	end)
end

local function leave(player: any, payload: any)
	local text = SuggestionService.cleanText(payload.text)
	if not text then
		return Net.fail(string.format("Notes need 1 to %d characters.", Suggestions.MAX_LENGTH))
	end
	if sending[player] then
		return Net.fail("Your last note is still being pinned up.")
	end
	local wait = SuggestionService.COOLDOWN - (os.clock() - (lastSent[player] or -math.huge))
	if wait > 0 then
		return Net.fail(string.format("You can leave another note in %d seconds.", math.ceil(wait)))
	end
	sending[player] = true
	local ran, problem = pcall(post, player, text)
	sending[player] = nil
	if not ran then
		error(problem)
	end
	if problem then
		return Net.fail(problem)
	end
	lastSent[player] = os.clock()
	return { ok = true, noStateChange = true }
end

-- The note as this admin may see it.
local function shown(note: Note, reader: any): string
	local ok, text = pcall(function()
		return TextService:FilterStringAsync(note.text, reader.UserId):GetNonChatStringForUserAsync(reader.UserId)
	end)
	if not ok then
		warn("[SuggestionService] text filter failed:", text)
		return "(This note couldn't be checked by Roblox's text filter. Refresh to try again.)"
	end
	return text
end

local function read(player: any, payload: any)
	local ok, saved = pcall(function()
		local options = Instance.new("DataStoreGetOptions")
		options.UseCache = false -- other servers add notes too
		return (store():GetAsync(SuggestionService.KEY, options))
	end)
	if not ok then
		warn("[SuggestionService] loading failed:", saved)
		return Net.fail(UNREACHABLE)
	end
	local notes: { Note } = saved or {}
	local pages = math.max(1, math.ceil(#notes / Suggestions.PAGE_SIZE))
	local page = math.min(Net.check.int(payload.page, 1, 1e6) or 1, pages)
	local newest = #notes - (page - 1) * Suggestions.PAGE_SIZE
	local result, waiting = {}, 0
	for i = newest, math.max(1, newest - Suggestions.PAGE_SIZE + 1), -1 do
		local note = notes[i]
		local entry = { id = note.id, name = note.name, at = note.at, text = "" }
		table.insert(result, entry)
		waiting += 1
		task.spawn(function()
			entry.text = shown(note, player)
			waiting -= 1
		end)
	end
	while waiting > 0 do
		task.wait()
	end
	return { ok = true, noStateChange = true, notes = result, page = page, pages = pages, total = #notes }
end

local function remove(_player: any, payload: any)
	local id = Net.check.string(payload.id, 64)
	if not id then
		return Net.fail("Bad request.")
	end
	local problem = update(function(notes)
		for i, note in notes do
			if note.id == id then
				table.remove(notes, i)
				break
			end
		end
		return nil -- another admin may have taken it down already
	end)
	if problem then
		return Net.fail(problem)
	end
	return { ok = true, noStateChange = true }
end

local function forAdmins(handler: (any, any) -> any): (any, any) -> any
	return function(player, payload)
		if not AdminList.isAdmin(player) then
			return Net.fail("Admins only.")
		end
		return handler(player, payload)
	end
end

function SuggestionService.start()
	Net.register("LeaveSuggestion", leave)
	Net.register("ReadSuggestions", forAdmins(read))
	Net.register("RemoveSuggestion", forAdmins(remove))
end

return SuggestionService
