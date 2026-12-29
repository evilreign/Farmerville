-- A message from an admin to everybody (server AnnounceService): a board at the top of the screen,
-- above the other messages there. It goes by itself after a while, or with its X.
--   Announcement.start(isBusy)   isBusy(): a chase, a race or the rocket has the screen
-- During those it waits until they are over. After LONGEST_WAIT it comes up anyway, as a small
-- bubble like any other message: with Auto on, races go on without end.
local LoadingScreen = require(game:GetService("ReplicatedStorage").Shared.LoadingScreen)
local C = require(script.Parent.Components)
local Notifications = require(script.Parent.Notifications)
local Theme = require(script.Parent.Theme)
local Net = require(script.Parent.Parent.Net)

local Announcement = {}

local WIDTH = 500
local LONGEST_WAIT = 90
local AT_LEAST = 5 -- seconds on the screen, also when the next one is waiting

type Message = { from: string, text: string, at: number }

local waiting: { Message } = {}
local running = false
local started = false

-- Time to notice it and read it: 200 characters stay for 20 seconds.
local function secondsFor(text: string): number
	return 8 + (utf8.len(text) or #text) * 0.06
end

local function board(message: Message): (Frame, () -> boolean)
	local closed = false
	-- The sign sticks out over the board, so the list gets a holder with room for it.
	local holder = C.frame({ Name = "Announcement", Size = UDim2.fromOffset(WIDTH, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = -2 })
	Theme.padding(holder, C.PANEL_SIGN, 0, 0, 0)
	local _, body = C.panel({
		Name = "Board",
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "board",
		sign = "Message from " .. message.from,
		onClose = function()
			closed = true
		end,
		Parent = holder,
	})
	C.label({
		Name = "Text",
		Text = message.text,
		FontFace = Theme.Fonts.bodyBold,
		TextSize = 22,
		TextColor3 = Theme.Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = body,
	})
	return holder, function()
		return closed
	end
end

local function showNext(isBusy: () -> boolean)
	local message = waiting[1]
	while LoadingScreen.isShown() or (isBusy() and os.clock() - message.at < LONGEST_WAIT) do
		task.wait(0.25)
	end
	table.remove(waiting, 1)
	local shownAt = os.clock()
	local time = secondsFor(message.text)
	local function over(): boolean
		local shown = os.clock() - shownAt
		return shown >= time or (#waiting > 0 and shown >= AT_LEAST)
	end
	if isBusy() then
		local small = Notifications.pin(message.from .. ": " .. message.text, "info")
		while not over() do
			task.wait(0.1)
		end
		small.remove()
		return
	end
	local holder, isClosed = board(message)
	Notifications.place(holder)
	-- A chase or race that starts meanwhile gets the screen to itself.
	while not over() and not isClosed() and not isBusy() do
		task.wait(0.1)
	end
	holder:Destroy()
end

function Announcement.start(isBusy: () -> boolean)
	if started then
		return
	end
	started = true
	Net.Announcement:Connect(function(info)
		if type(info.from) ~= "string" or type(info.text) ~= "string" then
			return
		end
		table.insert(waiting, { from = info.from, text = info.text, at = os.clock() })
		if running then
			return
		end
		running = true
		task.spawn(function()
			while #waiting > 0 do
				showNext(isBusy)
			end
			running = false
		end)
	end)
end

return Announcement
