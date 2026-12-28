-- The Admin menu's Players page: everybody else in the server, each with a button that takes you
-- to them (server AdminService, AdminVisit). Only for AdminPanel.
--   AdminPlayers.build(page, visit, changed) -> onShow
--       visit(other)   goes there (App)
--       changed()      the page has another height
local Players = game:GetService("Players")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Context = require(script.Parent.Parent.Context)

local AdminPlayers = {}

local ROW = 44

function AdminPlayers.build(page: Frame, visit: (any) -> (), changed: () -> ()): () -> ()
	C.label({ Name = "Title", Text = "Teleport to", FontFace = Theme.Fonts.western, TextSize = 19, TextColor3 = Theme.Colors.woodText, Size = UDim2.new(1, 0, 0, 26), LayoutOrder = 1, Parent = page })
	local nobody = C.label({ Name = "Nobody", Text = "Nobody else is in this server.", FontFace = Theme.Fonts.bodyBold, TextSize = 16, TextColor3 = Theme.Colors.woodText, Size = UDim2.new(1, 0, 0, 40), LayoutOrder = 2, Parent = page })
	local rows: { [any]: GuiObject } = {}

	local function add(other: any)
		local button = C.button({
			Name = "Visit_" .. other.Name,
			text = "",
			style = "wood",
			art = true,
			Size = UDim2.new(1, 0, 0, ROW),
			Parent = page,
			onClick = function()
				visit(other)
			end,
		})
		local function words(name: string, text: string, y: number, height: number, font: Font, color: Color3)
			C.label({ Name = name, Text = text, FontFace = font, TextSize = height - 3, TextColor3 = color, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Position = UDim2.fromOffset(50, y), Size = UDim2.new(1, -60, 0, height), ZIndex = 3, Parent = button })
		end
		local face = C.make("ImageLabel", { Name = "Face", Image = string.format("rbxthumb://type=AvatarHeadShot&id=%d&w=48&h=48", other.UserId), BackgroundColor3 = Theme.Colors.paperInset, BorderSizePixel = 0, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 10, 0.5, 0), Size = UDim2.fromOffset(32, 32), ZIndex = 3, Parent = button })
		Theme.corner(face, 8)
		words("Display", other.DisplayName, 4, 20, Theme.Fonts.bodyHeavy, Theme.Colors.woodText)
		words("Account", "@" .. other.Name, 23, 16, Theme.Fonts.bodyBold, Theme.Colors.woodTextDim)
		rows[other] = button
	end

	local function refresh(leaving: any?)
		local here: { any } = {}
		for _, other: any in Players:GetPlayers() do
			if other ~= Context.player and other ~= leaving then
				table.insert(here, other)
			end
		end
		table.sort(here, function(a, b)
			return string.lower(a.DisplayName) < string.lower(b.DisplayName)
		end)
		local keep: { [any]: boolean } = {}
		for i, other in here do
			keep[other] = true
			if not rows[other] then
				add(other)
			end
			rows[other].LayoutOrder = i + 2
		end
		for other, button in table.clone(rows) do
			if not keep[other] then
				rows[other] = nil
				button:Destroy()
			end
		end
		nobody.Visible = #here == 0
		changed()
	end

	Players.PlayerAdded:Connect(function()
		refresh()
	end)
	Players.PlayerRemoving:Connect(function(other)
		refresh(other) -- still among GetPlayers while it leaves
	end)
	refresh()
	return function()
		refresh()
	end
end

return AdminPlayers
