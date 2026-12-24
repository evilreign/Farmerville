-- Pop-up card shown when a fence section or a barn is clicked: how much space it gives.
--   EnclosurePopup.show(fenceModel, screenPosition?)   screenPosition in viewport pixels
--   EnclosurePopup.showBarn(barnModel, screenPosition?)
--   EnclosurePopup.hide()
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Net = require(script.Parent.Parent.Net)
local Util = require(script.Parent.Parent.Util)
local Maid = require(script.Parent.Parent.Maid)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Rarity = require(Shared.Config.Rarity)
local Catalog = require(Shared.Config.Catalog)
local Progression = require(Shared.Config.Progression)
local BarnPen = require(Shared.BarnPen)

local EnclosurePopup = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local screen: ScreenGui? = nil
local root: Frame? = nil
local current: { maid: any, card: Frame, uid: string }? = nil
local requestSerial = 0

local CARD_W = 320
local PEN_GREEN = Color3.fromRGB(140, 230, 110)

local function ensureScreen()
	if not root then
		local gui, r = C.screen("FV_Popup", 30, true)
		screen = gui
		root = r
	end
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

local function line(parent: Instance, text: string, opts: { [string]: any }): TextLabel
	return C.label({
		Name = opts.Name or "Line",
		Text = text,
		FontFace = opts.font or Fonts.bodyBold,
		TextSize = opts.size or 16,
		TextColor3 = opts.color or Colors.text,
		TextXAlignment = opts.align or Enum.TextXAlignment.Left,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		RichText = opts.rich == true,
		LayoutOrder = opts.order or 0,
		Parent = parent,
	})
end

local function hex(c: Color3): string
	return Theme.hex(c)
end

-- Status pill colours: soft tint background, dark readable text.
local STATUS = {
	measuring = { bg = Colors.inset, fg = Colors.textDim, stroke = Colors.line },
	error = { bg = Colors.coralSoft, fg = Colors.coralDeep, stroke = Colors.coral },
	enclosed = { bg = Colors.leafSoft, fg = Colors.leafDeep, stroke = Colors.leaf },
	open = { bg = Colors.skySoft, fg = Colors.skyDeep, stroke = Colors.sky },
}

local function paintStatus(pill: Frame, kind: string, text: string)
	local st = STATUS[kind] or STATUS.measuring
	pill.BackgroundColor3 = st.bg
	local stroke = pill:FindFirstChildOfClass("UIStroke")
	if stroke then
		stroke.Color = st.stroke
	end
	local label = pill:FindFirstChild("Text") :: TextLabel?
	if label then
		label.Text = text
		label.TextColor3 = st.fg
	end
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

-- An empty card near the click. It closes on its X or a click anywhere else.
local function openCard(uid: string, screenPosition: Vector2?): (any, Frame, Frame)
	ensureScreen()
	EnclosurePopup.hide()
	requestSerial += 1
	local maid = Maid.new()

	-- position near the cursor, kept on screen
	local s = C.currentScale
	local viewport = Vector2.new(1280, 760)
	pcall(function()
		local camera = workspace.CurrentCamera
		if camera then
			viewport = camera.ViewportSize
		end
	end)
	local virtualSize = viewport / s
	local pos = (screenPosition or viewport / 2) / s
	local top = safeTop(s)
	local x = math.clamp(pos.X + 24, 12, math.max(12, virtualSize.X - CARD_W - 12))
	local y = math.clamp(pos.Y - 60, top, math.max(top, virtualSize.Y - 350))

	local holder, body = C.panel({
		Name = "EnclosureCard",
		Position = UDim2.fromOffset(x, y),
		Size = UDim2.fromOffset(CARD_W, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "card",
		shadowStrength = 1.3,
		Parent = root,
	})
	maid:give(holder)
	local scale = Instance.new("UIScale")
	scale.Scale = 0.85
	scale.Parent = holder
	Theme.tween(scale, 0.22, { Scale = 1 }, Enum.EasingStyle.Back)
	Theme.padding(body, 14, 16, 16, 16)
	Theme.list(body, Enum.FillDirection.Vertical, 6)

	local header = C.frame({ Name = "Header", Size = UDim2.new(1, 0, 0, 28), LayoutOrder = 1, Parent = body })
	local statusPill = C.pill("MEASURING...", Colors.inset, Colors.textDim, { textSize = 14, stroke = Colors.line, Parent = header })
	local close = C.closeButton(header, function()
		EnclosurePopup.hide()
	end)
	close.Size = UDim2.fromOffset(30, 30)
	close.TextSize = 18
	close.AnchorPoint = Vector2.new(1, 0)
	close.Position = UDim2.new(1, 0, 0, -2)

	local content = C.frame({
		Name = "Content",
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 2,
		Parent = body,
	})
	Theme.list(content, Enum.FillDirection.Vertical, 6)

	current = { maid = maid, card = holder, uid = uid }

	-- clicking anywhere else closes the card
	maid:give(UserInputService.InputBegan:Connect(function(input)
		local t = input.UserInputType
		if t ~= Enum.UserInputType.MouseButton1 and t ~= Enum.UserInputType.Touch then
			return
		end
		local p = Vector2.new(input.Position.X, input.Position.Y)
		local ap, as = body.AbsolutePosition, body.AbsoluteSize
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

	return maid, content, statusPill
end

local function outline(maid: any, model: Model, color: Color3): SelectionBox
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

-- "126 space", large.
local function bigSpace(content: Frame, units: number)
	local big = C.frame({ Name = "Big", Size = UDim2.new(1, 0, 0, 62), LayoutOrder = 1, Parent = content })
	Theme.list(big, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Bottom)
	C.label({
		Name = "Units",
		Text = Util.round1(units),
		FontFace = Fonts.numberHeavy,
		TextSize = 56,
		TextColor3 = Colors.text,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, 62),
		TextWrapped = false,
		LayoutOrder = 1,
		Parent = big,
	})
	C.label({
		Name = "UnitsLabel",
		Text = "space",
		FontFace = Fonts.heading,
		TextSize = 24,
		TextColor3 = Colors.textDim,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromOffset(0, 46),
		TextWrapped = false,
		LayoutOrder = 2,
		Parent = big,
	})
end

function EnclosurePopup.showBarn(barn: Model, screenPosition: Vector2?)
	local tier = Progression.BARN_TIERS[barn:GetAttribute("BarnTier")]
	if not tier then
		return
	end
	local maid, content, statusPill = openCard(BarnPen.KEY, screenPosition)
	outline(maid, barn, PEN_GREEN)
	paintStatus(statusPill, "enclosed", "BARN")
	bigSpace(content, Progression.areaToUnits(BarnPen.area(tier)))
	line(content, string.format("%s (tier %d)", tier.name, tier.tier), { size = 17, order = 2 })
end

function EnclosurePopup.show(fence: Model, screenPosition: Vector2?)
	local uid = fence:GetAttribute("Uid")
	if type(uid) ~= "string" then
		return
	end
	local maid, content, statusPill = openCard(uid, screenPosition)
	local mySerial = requestSerial
	local item = Catalog.get(tostring(fence:GetAttribute("ItemId") or ""))
	line(content, if item then item.name else "Fence", { font = Fonts.heading, size = 18, order = 1 })
	line(content, "Measuring the pen...", { color = Colors.textDim, order = 2 })

	local sections = EnclosurePopup.connectedSections(fence)
	local boxes = {}
	for _, section in sections do
		table.insert(boxes, outline(maid, section, Color3.fromRGB(255, 236, 170)))
	end

	task.spawn(function()
		local result = Net.request("GetEnclosure", { uid = uid })
		if mySerial ~= requestSerial or not current or current.maid ~= maid then
			return
		end
		for _, child in content:GetChildren() do
			if child:IsA("GuiObject") then
				child:Destroy()
			end
		end
		if not result.ok then
			paintStatus(statusPill, "error", "ERROR")
			line(content, result.error or "Couldn't measure this fence.", { color = Colors.coralDeep, order = 1 })
			return
		end
		local fenceName = if type(result.fenceName) == "string" then result.fenceName elseif item then item.name else "Fence"
		local supports = if type(result.supportsRarity) == "string" then result.supportsRarity else "Common"
		local rarityInfo = Rarity.get(supports)

		if result.enclosed then
			paintStatus(statusPill, "enclosed", "ENCLOSED PEN")
			bigSpace(content, tonumber(result.units) or 0)
			-- Only the pen's space and what it can hold (owner's request).
			line(content, string.format("Holds up to <font color=\"%s\"><b>%s</b></font>", hex(C.rarityTextColor(rarityInfo.name, Colors.card)), rarityInfo.name), { rich = true, size = 17, order = 2 })
			for _, box in boxes do
				box.Color3 = PEN_GREEN
				box.SurfaceColor3 = PEN_GREEN
			end
		else
			paintStatus(statusPill, "open", "OPEN FENCE")
			line(content, fenceName, { font = Fonts.heading, size = 18, order = 1 })
			line(content, "Not a closed pen yet - connect the ends to enclose an area.", { order = 2 })
			line(content, string.format("This run has %d section%s. Tip: in build mode, fence ends snap together when you get close.", #sections, if #sections == 1 then "" else "s"), {
				font = Fonts.body,
				size = 14,
				color = Colors.textDim,
				order = 3,
			})
		end
	end)
end

return EnclosurePopup
