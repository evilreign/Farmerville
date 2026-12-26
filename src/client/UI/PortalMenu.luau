-- The world portal's menu: a stone portal for every other world, with a look at that
-- world through it. Closed worlds are chained up. Tapping a portal or its button goes there.
--   PortalMenu.open(portal)
--
-- The pictures are made in Blender (assets/blender/portal_menu.py) and named in
-- Shared/Config/UIArt.luau. While they have no ids the portals are drawn in code instead.
-- Worlds and their words come from Shared/Config/Worlds.luau.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)
local Worlds = require(Shared.Config.Worlds)

local Art = require(script.Parent.Art)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local LeaveWarning = require(script.Parent.LeaveWarning)
local Notifications = require(script.Parent.Notifications)
local Window = require(script.Parent.Window)
local Building = require(script.Parent.Parent.Build.Building)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)

local PortalMenu = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local CENTER = Enum.TextXAlignment.Center
local ART = UIArt.Portal

local WIDTH, HEIGHT = 1020, 600
local EDGE, GAP = C.BOARD_EDGE, 14
local TOP, BOTTOM = 80, 34 -- on the board, above the portals and under the papers
local CARD = 196 -- how tall the paper under a portal is
local STEPS = 24 -- how far a portal's steps stand on the paper
-- The hole in the picture of the arch, in parts of the picture (portal_menu.py prints them).
local HOLE_X, HOLE_Y, HOLE = 0.506, 0.5396, 0.648
local BEHIND = 1.04 -- what is seen through the hole goes on a little behind the stones
local ASLEEP = Color3.fromRGB(150, 150, 165)

-- Turns for as long as the window is open.
local function spin(win: any, what: Instance, seconds: number)
	local turn = TweenService:Create(what, TweenInfo.new(seconds, Enum.EasingStyle.Linear, Enum.EasingDirection.In, -1), { Rotation = 360 })
	turn:Play()
	win.maid:give(function()
		turn:Cancel()
	end)
end

-- Without the pictures: a turning swirl in the world's colour in a stone ring.
local function drawnPortal(holder: Frame, color: Color3, win: any)
	for i, size in { 1, 0.78, 0.55, 0.3 } do
		local ring = C.frame({
			Name = "Ring" .. i,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(HOLE_X, HOLE_Y),
			Size = UDim2.fromScale(size * 0.78, size * 0.78),
			BackgroundTransparency = 0,
			BackgroundColor3 = Color3.new(1, 1, 1),
			Parent = holder,
		})
		Theme.corner(ring, Theme.Radius.pill)
		if i == 1 then
			Theme.stroke(ring, Color3.fromRGB(140, 140, 166), 16)
		end
		spin(win, Theme.gradient(ring, Theme.shade(color, 0.15 + i * 0.15), Theme.shade(color, -0.5 + i * 0.1), 0), 9 - i * 1.7)
	end
end

local function portalPicture(holder: Frame, world: Worlds.World, open: boolean, win: any)
	local function through(size: number, zIndex: number): { [string]: any }
		return { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(HOLE_X, HOLE_Y), Size = UDim2.fromScale(HOLE * size, HOLE * size), ZIndex = zIndex }
	end
	local arch = if open then ART.Arch else ART.ArchOff
	local look = ART["World_" .. world.id]
	if arch.id == "" or not look or look.id == "" then
		drawnPortal(holder, if open then world.color else ASLEEP, win)
		return
	end
	Art.icon(holder, look, through(BEHIND, 1))
	if open then
		local rim = Art.icon(holder, ART.SwirlRim, through(BEHIND, 2))
		if rim then
			spin(win, rim, 9)
		end
	else
		Art.icon(holder, ART.Lock, through(0.98, 2))
	end
	Art.icon(holder, arch, { ZIndex = 3 })
end

-- How many tickets you carry, at the top right of the world they are for.
local function ticketTag(card: Frame, win: any)
	local tag = C.frame({ Name = "Tickets", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, 0, 0, 6), Size = UDim2.fromOffset(0, 40), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 5, Parent = card })
	Theme.woodSign(tag, Theme.Radius.pill)
	Theme.padding(tag, 0, 14, 0, 8)
	Theme.list(tag, Enum.FillDirection.Horizontal, 6, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	C.icon(C.frame({ Name = "IconHolder", Size = UDim2.new(0, 36, 1, 0), LayoutOrder = 1, Parent = tag }), ART.Ticket, "🎟️", 18, 36)
	local count = C.label({ Name = "Count", FontFace = Fonts.western, TextSize = 18, TextColor3 = Colors.woodText, TextWrapped = false, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromScale(0, 1), LayoutOrder = 2, Parent = tag })
	local function refresh()
		count.Text = if State.current.isAdmin then "Unlimited" else string.format("%d of %d", Worlds.ticketTotal(State.current.tickets), Worlds.MAX_TICKETS)
	end
	refresh()
	win.maid:give(State.Changed:Connect(refresh))
end

---------------------------------------------------------------------------
-- Travelling: the swirl grows over the screen, and lets go in the other world
---------------------------------------------------------------------------
local cover: { flash: Frame, swirl: ImageLabel? }? = nil
local travelling = false

local function covered(): { flash: Frame, swirl: ImageLabel? }
	if cover then
		return cover
	end
	local _, root = C.screen("FV_PortalFlash", 60, true)
	local flash = C.frame({ Name = "Flash", Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(1, 1, 1), Parent = root })
	Theme.gradientSeq(flash, { { 0, Color3.fromRGB(190, 232, 255) }, { 0.5, Color3.fromRGB(70, 150, 240) }, { 1, Color3.fromRGB(190, 232, 255) } }, 35)
	local swirl = Art.icon(root, ART.Swirl, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0, 0), ZIndex = 2 })
	if swirl then
		swirl.SizeConstraint = Enum.SizeConstraint.RelativeXX
	end
	local made = { flash = flash, swirl = swirl }
	cover = made
	return made
end

local function travelTo(world: Worlds.World)
	if travelling then
		return
	end
	travelling = true
	Window.close()
	local screen = covered()
	local swirl = screen.swirl
	if swirl then
		swirl.Size = UDim2.fromScale(0, 0)
		swirl.Rotation = 0
		swirl.ImageTransparency = 0
		-- 1.3 screens wide: past the corners of any screen that is wider than tall
		Theme.tween(swirl, 0.45, { Size = UDim2.fromScale(1.3, 1.3) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		Theme.tween(swirl, 8, { Rotation = 1080 }, Enum.EasingStyle.Linear)
	end
	Theme.tween(screen.flash, 0.45, { BackgroundTransparency = 0 }).Completed:Wait()
	local result = Net.call("UsePortal", { worldId = world.id })
	if result.ok then
		task.wait(0.25) -- the character's new position reaches us just after the reply
		Notifications.show("Welcome to " .. world.name .. "!", "success")
	end
	if swirl then
		Theme.tween(swirl, 0.6, { ImageTransparency = 1 })
	end
	Theme.tween(screen.flash, 0.6, { BackgroundTransparency = 1 })
	travelling = false
end

---------------------------------------------------------------------------
-- The menu
---------------------------------------------------------------------------
local function worldCard(board: Frame, world: Worlds.World, index: number, count: number, win: any)
	local open = State.current.worlds[tostring(world.id)] == true
	local share = 1 / count
	local card = C.frame({
		Name = world.name,
		Position = UDim2.new(share * (index - 1), EDGE - (EDGE * 2 - GAP) * share * (index - 1), 0, TOP),
		Size = UDim2.new(share, -(EDGE * 2 + GAP * (count - 1)) * share, 1, -TOP - BOTTOM),
		Parent = board,
	})
	local function go()
		LeaveWarning.check(function()
			travelTo(world)
		end)
	end

	local _, paper = C.panel({ Name = "Paper", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, CARD), style = "paper", radius = 8, shadowStrength = 0.8, Parent = card })
	if Art.back(paper, UIArt.Kit.Paper, 0.4) then
		(paper:FindFirstChildOfClass("UIStroke") :: UIStroke).Enabled = false
	end
	C.label({ Name = "World", Text = string.upper(world.name), FontFace = Fonts.western, TextSize = 25, TextColor3 = Colors.woodText, TextXAlignment = CENTER, TextWrapped = false, Position = UDim2.fromOffset(0, 28), Size = UDim2.new(1, 0, 0, 30), Parent = paper })
	C.label({
		Name = "Blurb",
		Text = world.blurb,
		FontFace = Fonts.bodyBold,
		TextSize = 17,
		TextColor3 = Colors.woodText,
		TextXAlignment = CENTER,
		Position = UDim2.fromOffset(20, 58),
		Size = UDim2.new(1, -40, 0, 64),
		Parent = paper,
	})
	local _, button = C.button({
		Name = "Go",
		text = if not open then "Coming soon" elseif world.id == Worlds.HOME then "Go home" else "Travel",
		style = "gold",
		art = true,
		font = Fonts.western,
		textSize = 24,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -14),
		Size = UDim2.new(1, -40, 0, 56),
		Parent = paper,
		onClick = go,
	})
	button.setEnabled(open)

	-- The portal stands on the paper, and is a button too. It is as big as there is room for.
	local portal = C.make("TextButton", {
		Name = "Portal",
		Text = "",
		AutoButtonColor = false,
		BackgroundTransparency = 1,
		Active = open,
		Selectable = false,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, STEPS - CARD),
		Size = UDim2.new(1, 0, 1, STEPS - CARD),
		ZIndex = 3,
		Parent = card,
	})
	Instance.new("UIAspectRatioConstraint").Parent = portal
	portalPicture(portal, world, open, win)
	if open then
		local scale = Instance.new("UIScale")
		scale.Parent = portal
		portal.MouseEnter:Connect(function()
			Theme.tween(scale, 0.15, { Scale = 1.04 })
		end)
		portal.MouseLeave:Connect(function()
			Theme.tween(scale, 0.15, { Scale = 1 })
		end)
		portal.Activated:Connect(go)
		if #world.zones > 0 then
			ticketTag(card, win)
		end
	end
end

function PortalMenu.open(portal: Model)
	Building.stop()
	local here = portal:GetAttribute("WorldId")
	local hereWorld = Worlds.get(here)
	if travelling or not hereWorld then
		return
	end
	local win = Window.open({
		name = "WorldPortal",
		bare = true,
		clear = true,
		width = WIDTH,
		height = HEIGHT,
		build = function(win)
			local board, under = C.board(win.content, { title = "World Portal", icon = ART.PortalIcon, emoji = "🌀", signWidth = 460, onClose = win.close })
			under.Text = "You are in " .. hereWorld.name .. ". Where to?"
			local index = 0
			for _, world in Worlds.LIST do
				-- In the farm world: Worlds 1 to 3. In a world: home takes its place.
				if world.id ~= here then
					index += 1
					worldCard(board, world, index, #Worlds.LIST - 1, win)
				end
			end
		end,
	})
	Window.closeWhenFar(win, portal:GetPivot().Position)
end

return PortalMenu
