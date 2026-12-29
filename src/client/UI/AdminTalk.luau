-- The Admin menu's Talk page: type a message and send it to everybody in this server, or, after
-- a question, to everybody in every server (server AnnounceService). Only for AdminPanel.
--   AdminTalk.build(page)
local Announcements = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Announcements"))
local AdminParts = require(script.Parent.AdminParts)
local AreYouSure = require(script.Parent.AreYouSure)
local C = require(script.Parent.Components)
local Notifications = require(script.Parent.Notifications)
local Theme = require(script.Parent.Theme)
local Net = require(script.Parent.Parent.Net)

local AdminTalk = {}

local PREVIEW = 90 -- characters of the message in the question, which has two lines for it

function AdminTalk.build(page: Frame)
	C.label({ Name = "Title", Text = "Say something to everyone", FontFace = Theme.Fonts.western, TextSize = 17, TextColor3 = Theme.Colors.woodText, Size = UDim2.new(1, 0, 0, 26), LayoutOrder = 1, Parent = page })
	local box = AdminParts.textBox(AdminParts.line(page, 2, "Message", 118), {
		Name = "Box",
		Text = "",
		PlaceholderText = "Type your message...",
		TextWrapped = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		TextYAlignment = Enum.TextYAlignment.Top,
		Position = UDim2.fromOffset(2, 2),
		Size = UDim2.new(1, -4, 1, -4),
	})
	box.MultiLine = true
	Theme.padding(box, 8, 10, 8, 10)
	local count = C.label({ Name = "Count", Text = "", FontFace = Theme.Fonts.bodyBold, TextSize = 15, TextColor3 = Theme.Colors.woodTextDim, TextXAlignment = Enum.TextXAlignment.Right, Size = UDim2.new(1, -4, 0, 20), LayoutOrder = 3, Parent = page })

	local busy = false
	local apis: { any } = {}
	local function refresh()
		count.Text = string.format("%d / %d", utf8.len(box.Text) or 0, Announcements.MAX_LENGTH)
		for _, api in apis do
			api.setEnabled(not busy and string.find(box.Text, "%S") ~= nil)
		end
	end
	local function send(text: string, everywhere: boolean)
		if busy then
			return
		end
		busy = true
		box.TextEditable = false
		refresh()
		local result = Net.call("AdminAnnounce", { text = text, everywhere = everywhere })
		busy = false
		box.TextEditable = true
		if result.ok then
			box.Text = ""
			Notifications.show(if everywhere then "Sent to all servers." else "Sent to this server.", "success")
		end
		refresh()
	end
	local _
	_, apis = AdminParts.choices(page, 4, "Send", { "This server", "All servers" }, function(i)
		local text = box.Text
		if i == 1 then
			send(text, false)
			return
		end
		local cut = utf8.offset(text, PREVIEW + 1)
		AreYouSure.ask({
			name = "Announce",
			subtitle = "Send to all servers",
			warning = "Everyone in every server sees this message:",
			detail = string.gsub(if cut and cut <= #text then string.sub(text, 1, cut - 1) .. "..." else text, "%s+", " ") :: string,
			last = "You can't take it back.",
			noText = "Cancel",
			yesText = "Send to all",
			yes = function()
				send(text, true)
			end,
		})
	end)
	box:GetPropertyChangedSignal("Text"):Connect(function()
		local cut = utf8.offset(box.Text, Announcements.MAX_LENGTH + 1)
		if cut and cut <= #box.Text then
			box.Text = string.sub(box.Text, 1, cut - 1) -- runs this again
			return
		end
		refresh()
	end)
	refresh()
end

return AdminTalk
