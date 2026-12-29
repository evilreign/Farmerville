-- The Admin menu's Saves page: a row for each of the admin's saves, with what is in it. A click on
-- another one asks first, and then the player joins again in that save (server AdminService,
-- AdminListSaves and AdminUseSave). Every save but the first can be started over. Only for AdminPanel.
--   AdminSaves.build(page, changed) -> onShow
--       changed()   the page has another height
local AreYouSure = require(script.Parent.AreYouSure)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Net = require(script.Parent.Parent.Net)
local Util = require(script.Parent.Parent.Util)

local AdminSaves = {}

local ROW = 44
local OVER = 60 -- how wide "Start over" is

local function inside(save: any): string
	if not save.used then
		return "Empty: starts a new farm"
	end
	local text = string.format("%s coins, %d %s", Util.compact(save.coins), save.animals, if save.animals == 1 then "animal" else "animals")
	return if save.rebirths > 0 then string.format("%s, rebirth %d", text, save.rebirths) else text
end

function AdminSaves.build(page: Frame, changed: () -> ()): () -> ()
	local title = C.label({ Name = "Title", Text = "", FontFace = Theme.Fonts.western, TextSize = 17, TextColor3 = Theme.Colors.woodText, Size = UDim2.new(1, 0, 0, 26), LayoutOrder = 0, Parent = page })
	local list = C.frame({ Name = "Saves", Size = UDim2.new(1, 0, 0, 0), LayoutOrder = 1, Parent = page })
	Theme.list(list, Enum.FillDirection.Vertical, 4)
	local current = 0
	local busy = false

	local function use(slot: number, fresh: boolean?)
		if busy then
			return
		end
		busy = true
		title.Text = "Opening save " .. slot .. "..."
		if not Net.call("AdminUseSave", { slot = slot, fresh = fresh }).ok then
			title.Text = "Which save to play?"
		end
		busy = false
	end

	local function askUse(slot: number, used: boolean)
		AreYouSure.ask({
			name = "UseSave",
			subtitle = if used then "Play save " .. slot else "Start save " .. slot,
			warning = if used then string.format("Save %d opens just as you left it.", slot) else string.format("Save %d starts as a brand new player.", slot),
			detail = string.format("Save %d stays as it is now, and nothing happens on that farm until you come back to it.", current),
			last = "You leave and join again. Admin perks are off then.",
			noText = "Cancel",
			yesText = if used then "Play" else "Start",
			yes = function()
				use(slot)
			end,
		})
	end

	local function askOver(slot: number)
		AreYouSure.ask({
			name = "StartOver",
			subtitle = "Start save " .. slot .. " over",
			warning = string.format("Save %d starts again as a brand new player.", slot),
			detail = "Your other saves stay as they are. You leave and join again, with admin perks off.",
			last = string.format("Everything in save %d is gone for good.", slot),
			noText = "Cancel",
			yesText = "Start over",
			noIsGreen = true,
			yes = function()
				use(slot, true)
			end,
		})
	end

	local function add(slot: number, save: any)
		local playing = slot == current
		local over = slot > 1 and save.used
		local row = C.frame({ Name = "Save" .. slot, Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = slot, Parent = list })
		local button = C.button({
			Name = "Play",
			text = "",
			style = if playing then "gold" else "wood",
			art = true,
			Size = UDim2.new(1, if over then -OVER - 6 else 0, 1, 0),
			Parent = row,
			onClick = function()
				if not playing and not busy then
					askUse(slot, save.used)
				end
			end,
		})
		local function words(name: string, text: string, y: number, height: number, font: Font)
			C.label({ Name = name, Text = text, FontFace = font, TextSize = height - 3, TextColor3 = Theme.Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(12, y), Size = UDim2.new(1, -20, 0, height), ZIndex = 3, Parent = button })
		end
		words("Number", string.format("Save %d%s", slot, if playing then " (playing)" else ""), 4, 20, Theme.Fonts.bodyHeavy)
		words("Inside", inside(save), 23, 16, Theme.Fonts.bodyBold)
		if over then
			C.button({
				Name = "Over",
				text = "Start\nover",
				style = "wood",
				art = true,
				textSize = 14,
				AnchorPoint = Vector2.new(1, 0),
				Position = UDim2.fromScale(1, 0),
				Size = UDim2.new(0, OVER, 1, 0),
				Parent = row,
				onClick = function()
					if not busy then
						askOver(slot)
					end
				end,
			})
		end
	end

	local asking = false
	return function()
		if asking or busy then
			return
		end
		asking = true
		title.Text = "Looking up your saves..."
		task.spawn(function()
			local result = Net.request("AdminListSaves", {})
			asking = false
			for _, row in list:GetChildren() do
				if row:IsA("GuiObject") then
					row:Destroy()
				end
			end
			local count = 0
			if result.ok then
				title.Text = "Which save to play?"
				current = result.current
				for slot, save in result.saves do
					add(slot, save)
					count += 1
				end
			else
				title.Text = result.error or "Your saves couldn't be read."
			end
			title.Size = UDim2.new(1, 0, 0, if result.ok then 26 else 44)
			list.Size = UDim2.new(1, 0, 0, math.max(0, count * (ROW + 4) - 4))
			changed()
		end)
	end
end

return AdminSaves
