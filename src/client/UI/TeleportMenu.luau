-- Travel menu: jump to any farmers-market stall, the market square or home.
--   TeleportMenu.setHomeHandler(fn)   App's TeleportHome flow (used by "My Plot")
--   TeleportMenu.open() / TeleportMenu.toggle() / TeleportMenu.isOpen()
--   TeleportMenu.travel(shopId)      calls Net "TeleportToShop" { shopId }
--                                    (shopId "square" = the market centre)
-- Opened from the HUD "Market" button or the K key.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Notifications = require(script.Parent.Notifications)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Shops = require(Shared.Config.Shops)

local TeleportMenu = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local TITLE = "Travel"
TeleportMenu.SQUARE_ID = "square"

local homeHandler: (() -> ())? = nil
local busy = false

function TeleportMenu.setHomeHandler(fn: () -> ())
	homeHandler = fn
end

function TeleportMenu.isOpen(): boolean
	return Window.current ~= nil and Window.current.title ~= nil and Window.current.title.Text == TITLE
end

local function shopById(id: string): Shops.Shop?
	for _, shop in Shops do
		if shop.id == id then
			return shop
		end
	end
	return nil
end

-- Shops in stall order (stall 1 first). Every entry in Shops.luau is a stall
-- in the farmers market (5 of them).
function TeleportMenu.destinations(): { Shops.Shop }
	local list = table.clone(Shops)
	table.sort(list, function(a, b)
		return a.stall < b.stall
	end)
	return list
end

function TeleportMenu.travel(shopId: string): boolean
	if busy then
		return false
	end
	busy = true
	local result = Net.call("TeleportToShop", { shopId = shopId })
	busy = false
	if result.ok then
		Window.close()
		if shopId == TeleportMenu.SQUARE_ID then
			Notifications.show("Welcome to the farmers market!", "success")
		else
			local shop = shopById(shopId)
			if shop then
				if shop.open then
					Notifications.show(string.format("Welcome to %s! Talk to %s to browse.", shop.title, shop.npcName), "success")
				else
					Notifications.show(string.format("%s is opening soon.", shop.title), "info")
				end
			end
		end
		return true
	end
	return false
end

-- One clickable destination row.
local function row(parent: Instance, opts: { [string]: any })
	local accent: Color3 = opts.accent
	-- the row and its Go button both travel; ignore a second click in the same instant
	local rawClick = opts.onClick
	local lastClick = -1
	opts.onClick = function()
		local now = os.clock()
		if now - lastClick < 0.4 then
			return
		end
		lastClick = now
		rawClick()
	end
	local holder = C.make("TextButton", {
		Name = "Row_" .. opts.id,
		Text = "",
		AutoButtonColor = false,
		BackgroundColor3 = Colors.card,
		BackgroundTransparency = 0,
		BorderSizePixel = 0,
		Size = UDim2.new(1, 0, 0, 68),
		LayoutOrder = opts.order,
		Parent = parent,
	})
	Theme.corner(holder, Theme.Radius.medium)
	local stroke = Theme.stroke(holder, Colors.line, 1.5, 0)
	-- accent dot with a soft halo
	local halo = C.frame({
		Name = "Halo",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 14, 0.5, 0),
		Size = UDim2.fromOffset(40, 40),
		BackgroundColor3 = Theme.tint(accent, 0.75),
		BackgroundTransparency = 0,
		Parent = holder,
	})
	Theme.corner(halo, 999)
	local dot = C.frame({
		Name = "Dot",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(18, 18),
		BackgroundColor3 = accent,
		BackgroundTransparency = 0,
		Parent = halo,
	})
	Theme.corner(dot, 999)
	Theme.stroke(dot, Colors.white, 2, 0)
	if opts.icon then
		dot.Visible = false
		C.label({
			Name = "Icon",
			Text = opts.icon,
			TextSize = 22,
			TextXAlignment = Enum.TextXAlignment.Center,
			Size = UDim2.fromScale(1, 1),
			Parent = halo,
		})
	end
	local textBlock = C.frame({
		Name = "Text",
		Position = UDim2.fromOffset(68, 0),
		Size = UDim2.new(1, -68 - 210, 1, 0),
		Parent = holder,
	})
	Theme.list(textBlock, Enum.FillDirection.Vertical, 0, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	C.label({
		Name = "Title",
		Text = opts.title,
		FontFace = Fonts.heading,
		TextSize = 17,
		TextColor3 = Colors.text,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, 0, 0, 22),
		LayoutOrder = 1,
		Parent = textBlock,
	})
	C.label({
		Name = "Subtitle",
		Text = opts.subtitle,
		FontFace = Fonts.bodyBold,
		TextSize = 15,
		TextColor3 = Colors.textDim,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		Size = UDim2.new(1, 0, 0, 20),
		LayoutOrder = 2,
		Parent = textBlock,
	})
	local right = C.frame({
		Name = "Right",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -12, 0.5, 0),
		Size = UDim2.fromOffset(200, 44),
		Parent = holder,
	})
	Theme.list(right, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Right, Enum.VerticalAlignment.Center)
	if opts.tag then
		C.pill(opts.tag, Colors.inset, Colors.textDim, { textSize = 14, stroke = Colors.line, LayoutOrder = 1, Parent = right })
	end
	local _, goApi = C.button({
		Name = "Go",
		text = opts.goText or "Go",
		style = opts.goStyle or "primary",
		Size = UDim2.fromOffset(76, 40),
		textSize = 16,
		LayoutOrder = 2,
		Parent = right,
		onClick = opts.onClick,
	})
	holder.Activated:Connect(function()
		if goApi.enabled then
			opts.onClick()
		end
	end)
	holder.MouseEnter:Connect(function()
		Theme.tween(stroke, 0.12, { Color = accent })
		Theme.tween(holder, 0.12, { BackgroundColor3 = Theme.tint(accent, 0.93) })
	end)
	holder.MouseLeave:Connect(function()
		Theme.tween(stroke, 0.15, { Color = Colors.line })
		Theme.tween(holder, 0.15, { BackgroundColor3 = Colors.card })
	end)
	return holder, goApi
end

local function sectionLabel(parent: Instance, text: string, order: number)
	C.label({
		Name = "Section_" .. order,
		Text = text,
		FontFace = Fonts.bodyHeavy,
		TextSize = 14,
		TextColor3 = Colors.textFaint,
		Size = UDim2.new(1, 0, 0, 22),
		LayoutOrder = order,
		Parent = parent,
	})
end

function TeleportMenu.open()
	Window.open({
		title = TITLE,
		subtitle = "Hop straight to any stall in the farmers market, or head home.",
		accent = Colors.leaf,
		width = 680,
		height = 680,
		build = function(win)
			local scroll = C.scroll({ Name = "List", Size = UDim2.fromScale(1, 1), Parent = win.content })
			Theme.padding(scroll, 4, 14, 12, 4)
			Theme.list(scroll, Enum.FillDirection.Vertical, 8)

			sectionLabel(scroll, "QUICK TRAVEL", 1)
			row(scroll, {
				id = TeleportMenu.SQUARE_ID,
				order = 2,
				icon = "🧺",
				accent = Colors.leaf,
				title = "Market Square",
				subtitle = "The heart of the farmers market",
				onClick = function()
					TeleportMenu.travel(TeleportMenu.SQUARE_ID)
				end,
			})
			local plotId = State.current.plotId
			row(scroll, {
				id = "home",
				order = 3,
				icon = "🏡",
				accent = Colors.sky,
				title = "My Plot",
				subtitle = if plotId then string.format("Your farm on Plot %d", plotId) else "No free plot right now",
				goStyle = "secondary",
				onClick = function()
					if homeHandler then
						homeHandler()
					end
				end,
			})

			sectionLabel(scroll, "MARKET STALLS", 4)
			for i, shop in TeleportMenu.destinations() do
				row(scroll, {
					id = shop.id,
					order = 4 + i,
					accent = shop.accent,
					title = shop.title,
					subtitle = if shop.open then string.format("%s · %s", shop.npcName, shop.tagline) else shop.tagline,
					tag = if shop.open then nil else "Coming soon",
					onClick = function()
						TeleportMenu.travel(shop.id)
					end,
				})
			end
		end,
	})
end

function TeleportMenu.toggle()
	if TeleportMenu.isOpen() then
		Window.close()
	else
		TeleportMenu.open()
	end
end

return TeleportMenu
