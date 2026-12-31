-- The hanging sign shown when a fence section, a barn or a well is clicked: how many
-- Sq Ft are left and how many there are in all, kept up to date while it is open,
-- or the well's tier and the button to upgrade it. A painted name
-- board with a Bubble roped under it, both exactly as big as their words.
--   EnclosurePopup.show(fenceModel, screenPosition?)   screenPosition in viewport pixels
--   EnclosurePopup.showBarn(barnModel, screenPosition?)   the whole barn, or from inside it the floor you are on
--   EnclosurePopup.showWell(wellModel, screenPosition?, mine)   mine: the player's own
--   EnclosurePopup.hide()
-- Space shows only on your own farm (owner's request): show and showBarn do nothing on
-- someone else's, and the server doesn't answer for one. Only an admin with their perks
-- on sees the sign on anyone's fence, just to look (owner's request).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Bubble = require(script.Parent.Bubble)
local Net = require(script.Parent.Parent.Net)
local Util = require(script.Parent.Parent.Util)
local Maid = require(script.Parent.Parent.Maid)
local State = require(script.Parent.Parent.State)
local Context = require(script.Parent.Parent.Context)
local Notifications = require(script.Parent.Notifications)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Rarity = require(Shared.Config.Rarity)
local Catalog = require(Shared.Config.Catalog)
local Progression = require(Shared.Config.Progression)
local BarnPen = require(Shared.BarnPen)
local Upgrades = require(Shared.Config.Upgrades)
local Water = require(Shared.Config.Water)

local EnclosurePopup = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local screen: ScreenGui? = nil
local root: Frame? = nil
local current: { maid: any, card: Frame, uid: string }? = nil

local REFRESH = 1 -- seconds between looks at the space left
local MAX_WIDTH = 360 -- longer lines wrap
local ROPE = Color3.fromRGB(214, 180, 120)
local FENCE_YELLOW = Color3.fromRGB(255, 236, 170)
local PEN_GREEN = Color3.fromRGB(140, 230, 110)

local function ensureScreen()
	if not root then
		local gui, r = C.screen("FV_Popup", 30, true)
		screen = gui
		root = r
	end
end

local function isMine(model: Model): boolean
	local plot = State.plotModel()
	return plot ~= nil and model:IsDescendantOf(plot)
end

-- Fence sections connected end-to-end with the given one (same folder).
function EnclosurePopup.connectedSections(fence: Model): { Model }
	local folder = fence.Parent
	if not folder then
		return { fence }
	end
	local fences: { Model } = {}
	local ends: { { Vector3 } } = {}
	for _, child in folder:GetChildren() do
		local len = child:GetAttribute("FenceLength")
		if child:IsA("Model") and type(len) == "number" then
			local pivot = child:GetPivot()
			table.insert(fences, child)
			table.insert(ends, {
				(pivot * CFrame.new(len / 2, 0, 0)).Position,
				(pivot * CFrame.new(-len / 2, 0, 0)).Position,
			})
		end
	end
	local startIndex = table.find(fences, fence)
	if not startIndex then
		return { fence }
	end
	local TOL = 0.75
	local function touches(i: number, j: number): boolean
		for _, a in ends[i] do
			for _, b in ends[j] do
				local dx, dz = a.X - b.X, a.Z - b.Z
				if dx * dx + dz * dz <= TOL * TOL then
					return true
				end
			end
		end
		return false
	end
	local visited = { [startIndex] = true }
	local queue = { startIndex }
	local out = {}
	while #queue > 0 do
		local i = table.remove(queue, 1) :: number
		table.insert(out, fences[i])
		for j = 1, #fences do
			if not visited[j] and touches(i, j) then
				visited[j] = true
				table.insert(queue, j)
			end
		end
	end
	return out
end

function EnclosurePopup.hide()
	if current then
		local c = current
		current = nil
		local scale = c.card:FindFirstChildOfClass("UIScale")
		if scale then
			Theme.tween(scale, 0.12, { Scale = 0.85 })
		end
		task.delay(0.12, function()
			c.maid:clean()
		end)
	end
end

function EnclosurePopup.isOpen(): boolean
	return current ~= nil
end

-- Fence and tier names go into rich text.
local function plain(text: string): string
	return (string.gsub(string.gsub(string.gsub(text, "&", "&amp;"), "<", "&lt;"), ">", "&gt;"))
end

local function sized(text: string, size: number, color: Color3?): string
	return string.format("<font size=\"%d\" color=\"%s\">%s</font>", size, Theme.hex(color or Colors.woodText), text)
end

-- "126 Sq Ft", large.
local function bigArea(units: number): string
	local number, unit = string.match(Util.sqFt(units), "^(%S+) (.+)$")
	return sized(number :: string, 42) .. sized(" " .. (unit :: string), 24)
end

-- What is left of a pen's or a barn floor's space. A farm from before an update
-- can hold more than fits: then nothing is left.
local function left(units: number, used: number): number
	return math.max(0, units - used)
end

-- "80 Sq Ft" large, then "left of 126 Sq Ft".
local function spaceLeft(units: number, used: number): string
	return bigArea(left(units, used)) .. sized("\nleft of " .. Util.sqFt(units), 19)
end

-- For a pen joined to the barn: what each of them adds.
local function sharedSpace(barnUnits: number, yardUnits: number): string
	return string.format("\nBarn %s + pen %s", Util.sqFt(barnUnits), Util.sqFt(yardUnits))
end

-- Top of the usable screen in the popup's (full-screen, UI-scaled) space:
-- keeps the card clear of the Roblox top bar.
local function safeTop(scale: number): number
	local inset = Vector2.new(0, 58)
	pcall(function()
		inset = game:GetService("GuiService"):GetGuiInset()
	end)
	return inset.Y / math.max(scale, 0.01) + 10
end

type Sign = { maid: any, holder: Frame, setTitle: (text: string, style: string) -> (), setText: (string) -> () }

-- A sign near the click. It closes on its X or a click anywhere else.
local function openSign(uid: string, screenPosition: Vector2?, title: string, style: string, text: string): Sign
	ensureScreen()
	EnclosurePopup.hide()
	local maid = Maid.new()

	local holder = C.frame({
		Name = "EnclosureCard",
		AutomaticSize = Enum.AutomaticSize.XY,
		Size = UDim2.new(),
		Active = true,
		Parent = root,
	})
	maid:give(holder)
	Theme.list(holder, Enum.FillDirection.Vertical, 0, Enum.HorizontalAlignment.Center)
	local scale = Instance.new("UIScale")
	scale.Scale = 0.85
	scale.Parent = holder
	Theme.tween(scale, 0.22, { Scale = 1 }, Enum.EasingStyle.Back)

	-- the name board, with a nail at each end
	local board = C.frame({ Name = "Board", AutomaticSize = Enum.AutomaticSize.XY, Size = UDim2.new(), LayoutOrder = 1, Parent = holder })
	Theme.woodSign(board, 10, style)
	Theme.padding(board, 6, 10, 6, 10)
	Theme.list(board, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	for _, order in { 1, 3 } do
		local nail = C.frame({ Name = "Nail", Size = UDim2.fromOffset(6, 6), BackgroundTransparency = 0, BackgroundColor3 = Colors.woodEdge, LayoutOrder = order, Parent = board })
		Theme.corner(nail, 999)
	end
	local titleLabel = C.label({
		Name = "Title",
		Text = title,
		FontFace = Fonts.western,
		TextSize = 19,
		TextColor3 = Colors.woodText,
		TextWrapped = false,
		AutomaticSize = Enum.AutomaticSize.XY,
		Size = UDim2.new(),
		LayoutOrder = 2,
		Parent = board,
	})

	-- two ropes down to the lower board
	local ropes = C.frame({ Name = "Ropes", Size = UDim2.fromOffset(84, 14), LayoutOrder = 2, Parent = holder })
	for _, x in { 0, 1 } do
		local rope = C.frame({ Name = "Rope", AnchorPoint = Vector2.new(x, 0), Position = UDim2.fromScale(x, 0), Size = UDim2.new(0, 5, 1, 0), BackgroundTransparency = 0, BackgroundColor3 = ROPE, Parent = ropes })
		Theme.stroke(rope, Colors.woodEdge, 1.5, 0)
	end

	-- The X hangs on the lower board's corner. Its spot in the row has no width,
	-- so the boards stay centred and the size stays that of the words.
	local row = C.frame({ Name = "Row", AutomaticSize = Enum.AutomaticSize.XY, Size = UDim2.new(), LayoutOrder = 3, Parent = holder })
	Theme.list(row, Enum.FillDirection.Horizontal, 0)
	local bubble = Bubble.create({ Name = "Words", text = text, richText = true, maxWidth = MAX_WIDTH, align = Enum.TextXAlignment.Center, LayoutOrder = 1, Parent = row })
	local corner = C.frame({ Name = "Corner", Size = UDim2.new(), LayoutOrder = 2, ZIndex = 2, Parent = row })
	local close = C.closeButton(corner, function()
		EnclosurePopup.hide()
	end, true)
	close.Size = UDim2.fromOffset(28, 28)
	close.AnchorPoint = Vector2.new(0.5, 0.5)
	close.Position = UDim2.fromOffset(2, 0)

	-- Next to the click, and kept on the screen whatever size the words make it.
	local function place()
		local s = C.currentScale
		local camera = workspace.CurrentCamera
		local viewport = if camera then camera.ViewportSize else Vector2.new(1280, 760)
		local area = viewport / s
		local at = (screenPosition or viewport / 2) / s
		local size = holder.AbsoluteSize / s
		local top = safeTop(s)
		holder.Position = UDim2.fromOffset(
			math.clamp(at.X + 24, 12, math.max(12, area.X - size.X - 28)),
			math.clamp(at.Y - 60, top, math.max(top, area.Y - size.Y - 12))
		)
	end
	maid:give(holder:GetPropertyChangedSignal("AbsoluteSize"):Connect(place))
	place()

	current = { maid = maid, card = holder, uid = uid }

	-- clicking anywhere else closes the card
	maid:give(UserInputService.InputBegan:Connect(function(input)
		local t = input.UserInputType
		if t ~= Enum.UserInputType.MouseButton1 and t ~= Enum.UserInputType.Touch then
			return
		end
		local p = Vector2.new(input.Position.X, input.Position.Y)
		local ap, as = holder.AbsolutePosition, holder.AbsoluteSize
		-- input positions for the mouse exclude the top bar inset; the popup screen ignores it
		local guiInset = Vector2.zero
		pcall(function()
			guiInset = game:GetService("GuiService"):GetGuiInset()
		end)
		local q = p + guiInset
		local inside = (q.X >= ap.X and q.X <= ap.X + as.X and q.Y >= ap.Y and q.Y <= ap.Y + as.Y)
			or (p.X >= ap.X and p.X <= ap.X + as.X and p.Y >= ap.Y and p.Y <= ap.Y + as.Y)
		if not inside then
			EnclosurePopup.hide()
		end
	end))

	return {
		maid = maid,
		holder = holder,
		setTitle = function(newTitle: string, newStyle: string)
			titleLabel.Text = newTitle
			Theme.paintSign(board, newStyle)
		end,
		setText = bubble.setText,
	}
end

-- Asks the server now and then again while the sign is open.
local function keepAsking(sign: Sign, action: string, payload: { [string]: any }, show: (result: any) -> ())
	local function isOpen(): boolean
		return current ~= nil and current.maid == sign.maid
	end
	task.spawn(function()
		local first = true
		while isOpen() do
			local result = Net.request(action, payload)
			if not isOpen() then
				return
			end
			-- A later miss keeps the last words up.
			if first or result.ok then
				show(result)
			end
			first = false
			task.wait(REFRESH)
		end
	end)
end

local function outline(maid: any, model: PVInstance, color: Color3): SelectionBox
	local box = Instance.new("SelectionBox")
	box.Adornee = model
	box.Color3 = color
	box.LineThickness = 0.06
	box.SurfaceTransparency = 0.85
	box.SurfaceColor3 = color
	box.Parent = screen
	maid:give(box)
	return box
end

-- An invisible box in the barn's own space, to put an outline round.
local function invisibleBox(pivot: CFrame, lo: Vector3, hi: Vector3): BasePart
	local shell = Instance.new("Part")
	shell.Name = "BarnOutline"
	shell.Anchored = true
	shell.CanCollide = false
	shell.CanQuery = false
	shell.CanTouch = false
	shell.CastShadow = false
	shell.Transparency = 1
	shell.Size = hi - lo
	shell.CFrame = pivot * CFrame.new((lo + hi) / 2)
	shell.Parent = workspace.CurrentCamera
	return shell
end

-- An invisible box round just the barn building (walls and roof), for the
-- outline: the model also holds the grass strip beside it with the well, and
-- gates that swing out, which made the box far too big.
local function barnShell(barn: Model, tier: any): BasePart
	local pivot = barn:GetPivot()
	local footprint = Progression.barnFootprint(tier)
	local edge = -footprint.X / 2 + tier.width + 1.5 -- the building's right side, plus eaves
	local lo, hi = Vector3.new(math.huge, math.huge, math.huge), Vector3.new(-math.huge, -math.huge, -math.huge)
	local well = barn:FindFirstChild("Well")
	for _, d in barn:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency < 1 and not (well and d:IsDescendantOf(well)) and not d:FindFirstAncestor("BarnGate") then
			local rel = pivot:ToObjectSpace(d.CFrame)
			local r, u, l, half = rel.RightVector, rel.UpVector, rel.LookVector, d.Size / 2
			local ext = Vector3.new(
				math.abs(r.X) * half.X + math.abs(u.X) * half.Y + math.abs(l.X) * half.Z,
				math.abs(r.Y) * half.X + math.abs(u.Y) * half.Y + math.abs(l.Y) * half.Z,
				math.abs(r.Z) * half.X + math.abs(u.Z) * half.Y + math.abs(l.Z) * half.Z
			)
			if rel.X <= edge and rel.Y + ext.Y > 0 then
				lo = lo:Min(rel.Position - ext)
				hi = hi:Max(rel.Position + ext)
			end
		end
	end
	if lo.X > hi.X then -- nothing measured: the building's own size
		lo = Vector3.new(-footprint.X / 2, 0, -tier.depth / 2)
		hi = Vector3.new(-footprint.X / 2 + tier.width, tier.groundHeight + tier.upperHeight, tier.depth / 2)
	end
	lo = Vector3.new(lo.X, math.max(lo.Y, 0), lo.Z) -- not the foundation under the ground
	return invisibleBox(pivot, lo, hi)
end

-- The same round one floor's room.
local function barnRoom(barn: Model, tier: any, up: boolean): BasePart
	local x = -Progression.barnFootprint(tier).X / 2
	local bottom = if up then tier.groundHeight else 0
	local top = if up then tier.groundHeight + tier.upperHeight else tier.groundHeight - 1
	return invisibleBox(barn:GetPivot(), Vector3.new(x + 1, bottom, 1 - tier.depth / 2), Vector3.new(x + tier.width - 1, top, tier.depth / 2 - 1))
end

-- The floor of this barn the player stands on. Nil when they are outside it.
local function floorOf(barn: Model, tier: any): ("Ground" | "Upper")?
	local character = Context.player and Context.player.Character
	local body = character and character:FindFirstChild("HumanoidRootPart")
	if not body or not body:IsA("BasePart") then
		return nil
	end
	local p = barn:GetPivot():PointToObjectSpace(body.Position)
	-- Above the eaves they stand on the roof.
	if p.Y < 0 or p.Y > tier.groundHeight + tier.upperHeight + 2 or not BarnPen.contains({ x = 0, z = 0, yaw = 0 }, tier, p.X, p.Z, p.Y > tier.groundHeight + 1) then
		return nil
	end
	return if p.Y > tier.groundHeight + 1 then "Upper" else "Ground"
end

function EnclosurePopup.showBarn(barn: Model, screenPosition: Vector2?)
	local tier = Progression.BARN_TIERS[barn:GetAttribute("BarnTier")]
	if not tier or not isMine(barn) then
		return
	end
	local name = string.format("\n%s (Tier %d)", plain(tier.name), tier.tier)
	local floor = floorOf(barn, tier)
	local up = floor == "Upper"
	local title = if not floor then "Barn" elseif up then "Barn Loft" else "Barn Ground Floor"
	local sign = openSign(BarnPen.KEY, screenPosition, title, "woodOn", "Measuring the barn...")
	outline(sign.maid, sign.maid:give(if floor then barnRoom(barn, tier, up) else barnShell(barn, tier)), PEN_GREEN)

	keepAsking(sign, "GetBarn", {}, function(result)
		if not result.ok then
			sign.setText(plain(result.error or "Couldn't measure this barn."))
			return
		end
		local each, ground, loft = result.floorUnits, result.groundUsed, result.loftUsed
		-- Room on one floor can't be used on the other, so each has its own line.
		local function line(floorName: string, used: number): string
			local free = string.gsub(Util.sqFt(left(each, used)), " .*", "")
			return string.format("\n%s: %s of %s left", floorName, free, Util.sqFt(each))
		end
		local yard = tonumber(result.yardUnits) or 0
		if yard > 0 then
			sign.setTitle("Barn and Pen", "woodOn")
			sign.setText(spaceLeft(each * 2 + yard, ground + loft) .. sharedSpace(each * 2, yard) .. name)
			return
		end
		sign.setTitle(title, "woodOn")
		local groundLine, loftLine = line("Ground floor", ground), line("Loft", loft)
		if not floor then
			local free = left(each, ground) + left(each, loft)
			sign.setText(spaceLeft(each * 2, each * 2 - free) .. groundLine .. loftLine .. name)
		elseif up then
			sign.setText(spaceLeft(each, loft) .. groundLine .. name)
		else
			sign.setText(spaceLeft(each, ground) .. loftLine .. name)
		end
	end)
end

-- The price and Upgrade button hung under a sign's words.
local function wellOffer(sign: Sign, line: Upgrades.Line): () -> ()
	local offer = C.frame({ Name = "Offer", AutomaticSize = Enum.AutomaticSize.XY, Size = UDim2.new(), LayoutOrder = 4, Parent = sign.holder })
	Theme.woodSign(offer, 12)
	Theme.padding(offer, 8, 12, 8, 12)
	Theme.list(offer, Enum.FillDirection.Horizontal, 14, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	local _, price = C.price(0, { textSize = 22, compactFrom = 1e7, color = Colors.woodText, LayoutOrder = 1, Parent = offer })
	local buying = false
	local refresh: () -> ()
	local _, buy = C.button({
		Name = "Upgrade",
		style = "gold",
		art = true,
		font = Fonts.western,
		textSize = 18,
		Size = UDim2.fromOffset(170, 44),
		LayoutOrder = 2,
		Parent = offer,
		onClick = function()
			local tier = State.current.upgrades[line.id] + 1
			local info = line.tiers[tier]
			if buying or not info or State.current.coins < info.cost then
				return
			end
			buying = true
			refresh()
			local result = Net.call("BuyUpgrade", { id = line.id, tier = tier })
			buying = false
			if result.ok then
				Notifications.show(string.format("%s built! %s.", info.name, Upgrades.describe(line, tier)), "success")
			end
			if sign.holder.Parent then
				refresh()
			end
		end,
	})
	function refresh()
		local info = line.tiers[State.current.upgrades[line.id] + 1]
		offer.Visible = info ~= nil
		if info then
			local afford = State.current.coins >= info.cost
			price.set(info.cost)
			buy.setText(if buying then "Building..." elseif afford then "Upgrade" else "Not enough coins")
			buy.setEnabled(afford and not buying)
		end
	end
	return refresh
end

function EnclosurePopup.showWell(well: Model, screenPosition: Vector2?, mine: boolean)
	local barn = well.Parent :: Instance
	local line = Upgrades.BY_ID.well

	local function words(): string
		local tier = if mine then State.current.upgrades.well else well:GetAttribute("WellTier")
		local info = Water.WELLS[tier] or Water.WELLS[1]
		local text = sized(string.format("Tier %d", info.tier), 42)
			.. string.format("\n%s\n%s", plain(info.name), Upgrades.describe(line, info.tier))
		if not mine then
			return text
		end
		local bucket = Water.BUCKETS[State.current.upgrades.bucket]
		local seconds = bucket.capacity / (bucket.fillRate * info.draw)
		text ..= string.format("\nFills your bucket in %s seconds", Util.trimNumber(seconds, 1))
		local nextTier = line.tiers[info.tier + 1]
		return text
			.. "\n"
			.. sized(
				if nextTier
					then string.format("Next: %s, %s", plain(nextTier.name), Upgrades.describe(line, info.tier + 1))
					else "The best well there is!",
				15,
				Colors.woodGood
			)
	end

	local sign = openSign("well", screenPosition, "Well", "woodOn", words())
	local box = outline(sign.maid, well, PEN_GREEN)
	if not mine then
		return
	end
	local refreshOffer = wellOffer(sign, line)
	local function refresh()
		sign.setText(words())
		refreshOffer()
	end
	refresh()
	sign.maid:give(State.Changed:Connect(refresh))
	-- an upgrade puts up a new model
	sign.maid:give(barn.ChildAdded:Connect(function(child)
		if child.Name == "Well" then
			box.Adornee = child
		end
	end))
end

function EnclosurePopup.show(fence: Model, screenPosition: Vector2?)
	local uid = fence:GetAttribute("Uid")
	local mine = isMine(fence)
	if type(uid) ~= "string" or not (mine or State.current.isAdmin) then
		return
	end
	local item = Catalog.get(tostring(fence:GetAttribute("ItemId") or ""))
	local sign = openSign(uid, screenPosition, if item then item.name else "Fence", "wood", "Measuring the pen...")
	local maid = sign.maid

	local sections = EnclosurePopup.connectedSections(fence)
	local boxes = {}
	for _, section in sections do
		table.insert(boxes, outline(maid, section, FENCE_YELLOW))
	end

	local function paint(color: Color3)
		for _, box in boxes do
			box.Color3 = color
			box.SurfaceColor3 = color
		end
	end

	keepAsking(sign, "GetEnclosure", { uid = uid }, function(result)
		if not result.ok then
			sign.setTitle("Fence", "woodOff")
			sign.setText(plain(result.error or "Couldn't measure this fence."))
			return
		end
		local fenceName = if type(result.fenceName) == "string" then result.fenceName elseif item then item.name else "Fence"
		local supports = if type(result.supportsRarity) == "string" then result.supportsRarity else "Common"
		local rarityName = Rarity.get(supports).name

		if result.enclosed then
			-- Only the pen's space, what is left of it and what it can hold (owner's request).
			local units, yard = tonumber(result.units) or 0, tonumber(result.yardUnits) or 0
			sign.setTitle(if yard > 0 then "Pen and Barn" else "Enclosed Pen", "woodOn")
			local color = C.rarityTextColor(rarityName, Theme.ButtonStyles.wood.bottom)
			sign.setText(
				spaceLeft(units, tonumber(result.used) or 0)
					.. (if yard > 0 then sharedSpace(units - yard, yard) else "")
					.. string.format("\nHolds up to <font color=\"%s\">%s</font>", Theme.hex(color), rarityName)
			)
			paint(PEN_GREEN)
		else
			sign.setTitle("Open Fence", "wood")
			local sectionCount = string.format("%d piece%s joined so far. In build mode, fence ends snap together when you get close.", #sections, if #sections == 1 then "" else "s")
			sign.setText(
				sized(plain(fenceName), 19)
					.. "\nNot a closed pen yet."
					.. (if mine then " Join the ends to close it.\n" .. sized(sectionCount, 14, Colors.woodTextDim) else "")
			)
			paint(FENCE_YELLOW)
		end
	end)
end

return EnclosurePopup
