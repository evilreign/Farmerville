-- AnnounceService: an admin's typed message, on the screen of everybody in this server or in
-- every server. The client shows it (UI/Announcement.luau).
--
--   AnnounceService.start()                             hears the other servers
--   AnnounceService.ask(player, text, everywhere) -> Result
--       AdminService, after checking that it is an admin
--
-- Roblox's text filter needs the writer to be in the same server, so the text is filtered where
-- it is written, for everybody (GetNonChatStringForBroadcastAsync), and only then sent on. A text
-- the filter would change isn't sent at all. Messages between servers usually take a second or
-- two, and Roblox doesn't promise that each one arrives.

local HttpService = game:GetService("HttpService")
local MessagingService = game:GetService("MessagingService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TextService = game:GetService("TextService")

local Announcements = require(ReplicatedStorage.Shared.Config.Announcements)
local Net = require(script.Parent.Net)
local SuggestionService = require(script.Parent.SuggestionService)

local AnnounceService = {}

local TOPIC = "Announcements"
local MAX_BYTES = 1000 -- of a message between servers

local own: { [string]: boolean } = {} -- sent from here: they come back to this server too

local function show(from: string, text: string)
	for _, player in Players:GetPlayers() do
		Net.fireAnnouncement(player, { from = from, text = text })
	end
end

function AnnounceService.ask(player: any, raw: any, everywhere: any): any
	if type(everywhere) ~= "boolean" then
		return Net.fail("Bad request.")
	end
	local text = SuggestionService.cleanText(raw, Announcements.MAX_LENGTH)
	if not text then
		return Net.fail(string.format("Messages need 1 to %d characters.", Announcements.MAX_LENGTH))
	end
	if everywhere and RunService:IsStudio() then
		return Net.fail("Studio can't reach the other servers. This works in the published game.")
	end
	local ok, filtered = pcall(function()
		return TextService:FilterStringAsync(text, player.UserId):GetNonChatStringForBroadcastAsync()
	end)
	if not ok then
		warn("[AnnounceService] text filter failed:", filtered)
		return Net.fail("Roblox couldn't check your message, so it wasn't sent. Please try again.")
	end
	if filtered ~= text then
		return Net.fail("Roblox's text filter blocked part of that, so it wasn't sent. Try wording it another way.")
	end
	local from = player.DisplayName
	if everywhere then
		local message = { id = HttpService:GenerateGUID(false), from = from, text = text }
		if #HttpService:JSONEncode(message) > MAX_BYTES then
			return Net.fail("That is too long to send to all servers. Make it a bit shorter, or use fewer emojis.")
		end
		own[message.id] = true
		local sent, err = pcall(function()
			MessagingService:PublishAsync(TOPIC, message)
		end)
		if not sent then
			own[message.id] = nil
			warn("[AnnounceService] publishing failed:", err)
			return Net.fail("The other servers couldn't be reached, so nothing was sent. Please try again.")
		end
	end
	show(from, text)
	return { ok = true, noStateChange = true }
end

local function hear(message: any)
	local data = message.Data
	if type(data) ~= "table" or type(data.id) ~= "string" or type(data.from) ~= "string" or type(data.text) ~= "string" then
		return
	end
	if own[data.id] then
		own[data.id] = nil
		return
	end
	show(data.from, data.text)
end

function AnnounceService.start()
	if RunService:IsStudio() then
		return
	end
	task.spawn(function()
		for try = 1, 6 do
			local ok, err = pcall(function()
				MessagingService:SubscribeAsync(TOPIC, hear)
			end)
			if ok then
				return
			end
			warn("[AnnounceService] can't hear the other servers yet:", err)
			task.wait(10 * try)
		end
	end)
end

return AnnounceService
