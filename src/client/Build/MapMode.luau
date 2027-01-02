-- Moving the pieces of the map in the game, for admins: trees, houses, rocks, props. Opened from the
-- Admin menu. The server does it and keeps it (src/server/LiveMap.luau, docs/MAP_EDITING.md).
--   MapMode.init()
--   MapMode.start() / MapMode.stop()   stop leaves what isn't saved as it is: it can still be saved
--   MapMode.active                     boolean
--
-- First pick a piece, then it can be moved, turned, raised, deleted or put back where the published map
-- has it. Everyone in this server sees each change once it is put down; Save makes it stay, everywhere.
-- "Add a piece" opens a window with new ones (MapPieceWindow); the chosen one is in hand until it is put down.
-- It rests on the ground as it did at home, with all of its foot, and stops at walls. Fine steps are for
-- getting its height and its turn just right.
-- Computer: click a piece, it follows the mouse, click again. R / Shift+R / Q / E turn, T / G raise and
--   lower, C changes the steps, B sets it on the ground, Delete, X or a right-click lets go, Z undoes.
--   N adds a piece.
-- Touch screen: tap a piece; after Move it stands where the middle of the screen points.
-- Gamepad: the middle of the screen points. RT picks and puts down, LT moves or holds still, LB and RB
--   turn, the D-pad raises, lowers, deletes (right) and puts back (left), X changes the steps, Y sets it
--   on the ground, B lets go and then leaves. With nothing in hand Y adds a piece.
-- Check: lune run tests/live_map/screen.luau
local CollectionService = game:GetService("CollectionService")
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local BuildLayout = require(script.Parent.BuildLayout)
local MapPieceWindow = require(script.Parent.MapPieceWindow)
local PadAim = require(script.Parent.PadAim)
local Placement = require(script.Parent.Placement)
local Maid = require(script.Parent.Parent.Maid)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local TouchTap = require(script.Parent.Parent.TouchTap)
local Util = require(script.Parent.Parent.Util)
local AreYouSure = require(script.Parent.Parent.UI.AreYouSure)
local C = require(script.Parent.Parent.UI.Components)
local Notifications = require(script.Parent.Parent.UI.Notifications)
local Theme = require(script.Parent.Parent.UI.Theme)
local Window = require(script.Parent.Parent.UI.Window)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local MapPieces = require(Shared.MapPieces)
local MapThings = require(Shared.MapThings)

local MapMode = {}
MapMode.active = false

local Colors = Theme.Colors
local PAD_ACTION = "FV_MapPad"
local REACH = 1000 -- studs from the camera
local HOLD = 0.2 -- seconds; a longer press goes on smoothly
-- turn, lift: of a short press, in degrees and studs. turning, lifting: of a longer one, in a second
local STEPS = {
	{ name = "Fine", turn = 1, lift = 0.05, turning = 10, lifting = 0.5 },
	{ name = "Medium", turn = 5, lift = 0.25, turning = 40, lifting = 2.5 },
	{ name = "Big", turn = 15, lift = 1, turning = 90, lifting = 8 },
}
local stepsNow = 2
local CORNER = 0.8 -- how far out the ground is felt, of the way to the edge of the foot
local SLOPE = 6 -- studs; a corner's ground that is higher than that is something else
local FLOOR = 0.35 -- steeper than this is a wall
local STILL = 12 -- pixels the mouse moves before a piece that was just picked comes along
local DIM = 0.75 -- how see-through a piece is while its copy is being moved

local session: any = nil
local unsaved = 0 -- changes that the server holds for us

local function pretty(name: string): string
	local text = string.gsub(string.gsub(string.gsub(name, "^Prop_", ""), "^W%d_", ""), "_", " ")
	return text
end

-------------------------------------------------------------------------------
-- What is pointed at
-------------------------------------------------------------------------------
-- Everything that walks about, and our own copy.
local function passers(): { Instance }
	local list: { Instance } = { Placement.clientFolder() }
	for _, player in Players:GetPlayers() do
		if player.Character then
			table.insert(list, player.Character)
		end
	end
	for _, name in { "FarmAnimals", "WildAnimals" } do
		local folder = workspace:FindFirstChild(name)
		if folder then
			table.insert(list, folder)
		end
	end
	return list
end

-- The first thing on the way that can be seen. solid: only what you can stand on or bump into, and floors
-- that can't be seen count too (the look over them may let everything through).
local function cast(from: Vector3, way: Vector3, solid: boolean, except: Instance?): RaycastResult?
	local skip = passers()
	if except then
		table.insert(skip, except)
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = true
	params.RespectCanCollide = solid
	for _ = 1, 12 do
		params.FilterDescendantsInstances = skip
		local hit = workspace:Raycast(from, way, params)
		if not hit or hit.Instance:IsA("Terrain") or hit.Instance.Transparency < 1 or (solid and hit.Normal.Y > 0.9) then
			return hit
		end
		table.insert(skip, hit.Instance)
	end
	return nil
end

local function pointerRay(s: any): Ray?
	local camera = workspace.CurrentCamera
	if not camera then
		return nil
	end
	return Placement.screenRay(if s.pad or s.touch then camera.ViewportSize / 2 else UserInputService:GetMouseLocation(), true)
end

local function pieceAt(ray: Ray?): (Instance?, string)
	local hit = if ray then cast(ray.Origin, ray.Direction.Unit * REACH, false) else nil
	return MapThings.of(if hit then hit.Instance else nil)
end

type Foot = { x: number, z: number, wide: number, deep: number, bottom: number, tall: number }

-- What a piece stands on, from its pivot, as it is turned now: the middle and half the size of its lowest
-- solid parts. A tree stands on its trunk, a flower on a point.
local function footOf(thing: Instance, home: CFrame): Foot
	local solid: { any }, all: { any } = {}, {}
	local parts = thing:GetDescendants()
	table.insert(parts, thing)
	for _, d in parts do
		if d:IsA("BasePart") and (d.Transparency < 1 or d.CanCollide) then
			local cf, half = d.CFrame, d.Size / 2
			local right, up, look = cf.RightVector * half.X, cf.UpVector * half.Y, cf.LookVector * half.Z
			local reach = Vector3.new(math.abs(right.X) + math.abs(up.X) + math.abs(look.X), math.abs(right.Y) + math.abs(up.Y) + math.abs(look.Y), math.abs(right.Z) + math.abs(up.Z) + math.abs(look.Z))
			local one = { lo = cf.Position - home.Position - reach, hi = cf.Position - home.Position + reach }
			table.insert(all, one)
			if d.CanCollide then
				table.insert(solid, one)
			end
		end
	end
	local function low(list: { any }): (number, number)
		local bottom, top = math.huge, -math.huge
		for _, one in list do
			bottom, top = math.min(bottom, one.lo.Y), math.max(top, one.hi.Y)
		end
		return bottom, top
	end
	if #all == 0 then
		return { x = 0, z = 0, wide = 0, deep = 0, bottom = 0, tall = 0 }
	elseif #solid == 0 then
		local bottom, top = low(all)
		return { x = 0, z = 0, wide = 0, deep = 0, bottom = bottom, tall = top - bottom }
	end
	local bottom, top = low(solid)
	local lo, hi = Vector3.new(math.huge, 0, math.huge), Vector3.new(-math.huge, 0, -math.huge)
	for _, one in solid do
		if one.lo.Y <= bottom + math.max(1, (top - bottom) * 0.2) then
			lo, hi = lo:Min(one.lo), hi:Max(one.hi)
		end
	end
	return { x = (lo.X + hi.X) / 2, z = (lo.Z + hi.Z) / 2, wide = (hi.X - lo.X) / 2, deep = (hi.Z - lo.Z) / 2, bottom = bottom, tall = top - bottom }
end

-- The ground under a piece with its pivot over `at`: the highest under its foot, so that no corner of it
-- is in the ground. Looks down from `at`. Nil: there is none.
local function groundUnder(at: Vector3, yaw: number, foot: Foot, thing: Instance?): number?
	local hit = cast(at, Vector3.new(0, -REACH, 0), true, thing)
	if not hit then
		return nil
	end
	local highest = hit.Position.Y
	if foot.wide + foot.deep < 0.5 then
		return highest
	end
	-- Only the same floor: a fence or a bench beside it is nothing to stand on.
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = { hit.Instance }
	params.IgnoreWater = true
	-- Inside a shelf or under an arch: not from above the board over it.
	local over = workspace:Raycast(hit.Position + Vector3.new(0, 0.05, 0), Vector3.new(0, SLOPE, 0), params)
	local above = if over then math.max(over.Position.Y - highest - 0.05, 0.05) else SLOPE
	local turn = CFrame.new(at.X, highest + above, at.Z) * CFrame.Angles(0, math.rad(yaw), 0)
	for _, corner in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
		local from = turn * Vector3.new(foot.x + corner[1] * foot.wide * CORNER, 0, foot.z + corner[2] * foot.deep * CORNER)
		local under = workspace:Raycast(from, Vector3.new(0, -above - SLOPE, 0), params)
		if under then
			highest = math.max(highest, under.Position.Y)
		end
	end
	return highest
end

-- Where a piece stands that is put down there: on the ground, and not in a wall.
local function spotAt(ray: Ray, held: any): Vector3?
	local hit = cast(ray.Origin, ray.Direction.Unit * REACH, true, held.thing)
	if hit and hit.Normal.Y < FLOOR then
		hit = cast(hit.Position + hit.Normal * 0.3, Vector3.new(0, -REACH, 0), true, held.thing)
	end
	if not hit then
		return nil
	end
	local foot: Foot, spot = held.foot, hit.Position
	local turn = CFrame.Angles(0, math.rad(held.yaw), 0)
	local middle = spot + turn * Vector3.new(foot.x, 0, foot.z) + Vector3.new(0, math.clamp(foot.tall / 2, 0.5, 3), 0)
	local away = Vector3.zero
	for _, side in { Vector3.new(foot.wide, 0, 0), Vector3.new(-foot.wide, 0, 0), Vector3.new(0, 0, foot.deep), Vector3.new(0, 0, -foot.deep) } do
		if side.Magnitude > 0.1 then
			local way = turn * side
			local wall = cast(middle, way, true, held.thing)
			if wall and math.abs(wall.Normal.Y) < FLOOR then
				away -= way - (wall.Position - middle)
			end
		end
	end
	spot += away
	local ground = groundUnder(spot + Vector3.new(0, 1, 0), held.yaw, foot, held.thing)
	return if ground then Vector3.new(spot.X, ground, spot.Z) else spot
end

-- Flowers and grass let every ray through, so that they are in nobody's way. Here they can be picked.
local function openPlants(s: any)
	local world = workspace:FindFirstChild(MapThings.WORLD)
	if not world then
		return
	end
	local opened: { [BasePart]: boolean } = {}
	local function open(d: Instance)
		if d:IsA("BasePart") and not d.CanQuery and d.Transparency < 1 then
			opened[d] = true
			d.CanQuery = true
		end
	end
	s.maid:give(world.DescendantAdded:Connect(open))
	s.maid:give(function()
		for part in opened do
			part.CanQuery = false
		end
	end)
	task.spawn(function()
		for i, d in world:GetDescendants() do
			if session ~= s then
				return
			end
			open(d)
			if i % 4000 == 0 then
				task.wait()
			end
		end
	end)
end

-------------------------------------------------------------------------------
-- The piece in hand
-------------------------------------------------------------------------------
local arrange: (any) -> ()

local function dim(thing: Instance, by: number)
	local all = thing:GetDescendants()
	table.insert(all, thing)
	for _, d in all do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = by
		end
	end
end

local function letGo(s: any)
	local held = s.held
	if not held then
		return
	end
	s.held, s.push = nil, nil
	held.ghost:Destroy()
	if held.thing then
		dim(held.thing, 0)
	end
	arrange(s)
end

local function pick(s: any, thing: Instance?, path: string)
	if not thing or s.busy then
		return
	elseif MapThings.isNeeded(thing, path) then
		Notifications.show("The game needs that where it is, so it can't be moved.", "info")
		return
	end
	local copy = thing:Clone()
	if not copy then
		return
	end
	-- Without tags, or what makes fans turn would hold on to the copy.
	local all = copy:GetDescendants()
	table.insert(all, copy)
	for _, d in all do
		for _, tag in CollectionService:GetTags(d) do
			CollectionService:RemoveTag(d, tag)
		end
		if d:IsA("LuaSourceContainer") and d ~= copy then
			d:Destroy()
		end
	end
	local model = copy
	if not copy:IsA("Model") then
		model = Instance.new("Model")
		copy.Parent = model
		model.PrimaryPart = copy
	end
	local home = (thing :: any):GetPivot() :: CFrame
	local foot = footOf(thing, home)
	local bottom = home.Position.Y + foot.bottom
	local ground = groundUnder(Vector3.new(home.Position.X, bottom + math.max(2, foot.tall / 2), home.Position.Z), 0, foot, thing) or bottom
	letGo(s)
	local ghost, highlight = Placement.makeGhost(model)
	highlight.FillTransparency = 0.85
	highlight.FillColor, highlight.OutlineColor = Placement.SELECT_COLOR, Placement.SELECT_COLOR
	dim(thing, DIM)
	s.held = {
		thing = thing,
		name = pretty(thing.Name),
		ghost = ghost,
		home = home,
		foot = foot,
		spot = Vector3.new(home.Position.X, ground, home.Position.Z),
		rise = home.Position.Y - ground, -- of its pivot over the ground, as now
		yaw = 0,
		lift = 0,
		follow = not (s.touch or s.pad),
		from = UserInputService:GetMouseLocation(), -- nil once the mouse has moved on
	}
	arrange(s)
end

-- A new piece in hand, which the server makes once it is put down.
local function hold(s: any, asset: string)
	if session ~= s or s.busy then
		return
	end
	local model = MapPieces.build(asset)
	if not model then
		Notifications.show("That piece isn't in this version of the game yet.", "info")
		return
	end
	for _, d in model:GetDescendants() do
		for _, tag in CollectionService:GetTags(d) do
			CollectionService:RemoveTag(d, tag)
		end
	end
	local home = model:GetPivot()
	local foot = footOf(model, home)
	local me = Players.LocalPlayer and Players.LocalPlayer.Character
	local root = me and me:FindFirstChild("HumanoidRootPart")
	local ghost, highlight = Placement.makeGhost(model)
	highlight.FillTransparency = 0.85
	highlight.FillColor, highlight.OutlineColor = Placement.SELECT_COLOR, Placement.SELECT_COLOR
	letGo(s)
	local held: any = {
		asset = asset, -- and no `thing`
		name = MapPieces.nameOf(asset),
		ghost = ghost,
		home = home,
		foot = foot,
		spot = if root then root.Position else workspace.CurrentCamera.CFrame.Position,
		rise = -foot.bottom,
		yaw = 0,
		lift = 0,
		follow = true,
		from = nil,
	}
	-- With its front to who looks.
	local look = workspace.CurrentCamera.CFrame.LookVector
	held.yaw = math.round(math.deg(math.atan2(-look.X, -look.Z)) / 15) * 15
	local ray = pointerRay(s)
	held.spot = (ray and spotAt(ray, held)) or held.spot
	s.held = held
	arrange(s)
end

local function addPiece(s: any)
	if s.busy or Window.isOpen() then
		return
	end
	s.window = MapPieceWindow.open(s.pad, function(asset)
		if s.pad then
			PadAim.letGo()
		end
		hold(s, asset)
	end)
end

local function placeOf(held: any): CFrame
	local at = held.spot + Vector3.new(0, held.rise + held.lift, 0)
	return CFrame.new(at) * CFrame.Angles(0, math.rad(held.yaw), 0) * held.home.Rotation
end

-- Asks the server for a change. `done`: what to do when it worked.
local function ask(s: any, action: string, payload: any, done: ((any) -> ())?)
	if s.busy then
		return
	end
	s.busy = true
	local result = Net.call("AdminMap" .. action, payload)
	s.busy = false
	if result.ok then
		unsaved = result.unsaved or unsaved
		if done then
			done(result)
		end
	end
	if session == s then
		arrange(s)
	end
end

local function putDown(s: any)
	local held = s.held
	if not held or s.busy then
		return
	end
	local to = placeOf(held)
	if held.asset then
		ask(s, "Add", { asset = held.asset, cframe = to }, function()
			if s.held == held then
				letGo(s)
			end
		end)
		return
	end
	if (to.Position - held.home.Position).Magnitude < 0.01 and held.yaw % 360 == 0 then
		letGo(s)
		return
	end
	ask(s, "Move", { thing = held.thing, cframe = to }, function()
		if s.held == held then
			letGo(s)
		end
	end)
end

local function onHeld(s: any, action: string, text: string)
	local held = s.held
	if held and held.asset then
		letGo(s) -- it isn't there yet
	elseif held then
		ask(s, action, { thing = held.thing }, function()
			if s.held == held then
				letGo(s)
			end
			Notifications.show(string.format(text, held.name), "success")
		end)
	end
end

local function follow(s: any)
	local held = s.held
	if held then
		held.follow = not held.follow
		held.from = nil
		arrange(s)
	end
end

-- Its lowest part exactly on the ground, also when it was in it or over it before.
local function toGround(s: any)
	local held = s.held
	if held then
		held.lift = -held.foot.bottom - held.rise
	end
end

local function nextSteps(s: any)
	stepsNow = stepsNow % #STEPS + 1
	arrange(s)
end

local function push(s: any, key: any, what: string, way: number)
	if s.held then
		s.push = { key = key, what = what, way = way, since = os.clock(), last = nil }
	end
end

local function release(s: any, key: any)
	local p = s.push
	if p and p.key == key then
		s.push = nil
		if not p.last and s.held then
			s.held[if p.what == "turn" then "yaw" else "lift"] += p.way * (STEPS[stepsNow] :: any)[p.what]
		end
	end
end

-------------------------------------------------------------------------------
-- Undo, saving, leaving
-------------------------------------------------------------------------------
local function undo(s: any)
	ask(s, "Undo", {}, function(result)
		Notifications.show(string.format("%s is back how it was.", pretty(result.name)), "success")
	end)
end

local function bringBack(s: any)
	ask(s, "BringBack", {}, function(result)
		Notifications.show(string.format("%s is back, %s from you.", pretty(result.name), Util.length(result.distance)), "success")
	end)
end

local function save(s: any, after: (() -> ())?)
	if unsaved == 0 then
		Notifications.show("There's nothing to save.", "info")
		return
	end
	ask(s, "Save", {}, function()
		Notifications.show("The map is saved, in every server and after every update.", "success")
		if after then
			after()
		end
	end)
end

local function leave(s: any)
	letGo(s)
	if unsaved == 0 then
		MapMode.stop()
		return
	end
	local win = AreYouSure.ask({
		name = "LeaveMap",
		subtitle = "Stop moving the map",
		warning = if unsaved == 1 then "You have 1 change that isn't saved." else string.format("You have %d changes that aren't saved.", unsaved),
		detail = "Save them, and everyone sees them in every server.",
		last = "Or throw them away, and it all goes back.",
		noText = "Throw away",
		yesText = "Save",
		yes = function()
			save(s, MapMode.stop)
		end,
		no = function()
			ask(s, "Discard", {}, MapMode.stop)
		end,
	})
	if s.pad and win and win.holder then
		pcall(function()
			(GuiService :: any):Select(win.holder)
		end)
	end
end

-------------------------------------------------------------------------------
-- The board
-------------------------------------------------------------------------------
local GAP = 8

local function buildBoard(s: any)
	local gui, root = C.screen("FV_MapMode", 16)
	C.freeMouse(root)
	s.maid:give(gui)
	local bar, body = C.panel({ Name = "Bar", AnchorPoint = Vector2.new(0, 1), style = "board", Parent = root })
	s.status = C.label({ Name = "Status", Text = "", FontFace = Theme.Fonts.western, TextSize = 18, TextColor3 = Colors.woodText, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Size = UDim2.new(1, 0, 0, 24), Parent = body })
	local _, over = C.screen("FV_MapAim", 15, true)
	s.maid:give(over.Parent)
	s.dot = C.frame({ Name = "Aim", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(12, 12), BackgroundTransparency = 0, BackgroundColor3 = Colors.white, Visible = false, Parent = over })
	Theme.corner(s.dot, 6)
	Theme.stroke(s.dot, Colors.ink, 2, 0)

	-- Two sets of buttons: with nothing in hand, and with a piece.
	local function set(name: string): (Frame, UIGridLayout)
		local frame = C.frame({ Name = name, Position = UDim2.fromOffset(0, 30), Size = UDim2.new(1, 0, 1, -30), Parent = body })
		local grid = Instance.new("UIGridLayout")
		grid.CellPadding = UDim2.fromOffset(GAP, GAP)
		grid.SortOrder = Enum.SortOrder.LayoutOrder
		grid.Parent = frame
		return frame, grid
	end
	local free, freeGrid = set("Free")
	local holding, holdingGrid = set("Holding")
	local buttons: { TextButton } = {}
	local function button(parent: Frame, order: number, text: string, style: string, onClick: (() -> ())?): (TextButton, any)
		local made, api = C.button({ Name = text, text = text, style = style, art = true, textSize = 16, LayoutOrder = order, Parent = parent, onClick = onClick })
		table.insert(buttons, made)
		return made, api
	end
	local _
	_, s.undo = button(free, 1, "Undo", "wood", function()
		undo(s)
	end)
	button(free, 0, "Add a piece", "gold", function()
		addPiece(s)
	end)
	button(free, 2, "Bring back deleted", "wood", function()
		bringBack(s)
	end)
	_, s.save = button(free, 3, "Save", "gold", function()
		save(s)
	end)
	button(free, 4, "Done", "wood", function()
		leave(s)
	end)
	button(holding, 1, "Put down", "gold", function()
		putDown(s)
	end)
	_, s.follow = button(holding, 2, "Move", "wood", function()
		follow(s)
	end)
	for i, one in { { "Turn left", "turn", 1 }, { "Turn right", "turn", -1 }, { "Up", "lift", 1 }, { "Down", "lift", -1 } } do
		local made = button(holding, 2 + i, one[1] :: string, "wood")
		made.InputBegan:Connect(function(input)
			if input.UserInputType == Enum.UserInputType.Touch or input.UserInputType == Enum.UserInputType.MouseButton1 then
				push(s, input, one[2] :: string, one[3] :: number)
			end
		end)
	end
	_, s.steps = button(holding, 7, "Steps", "wood", function()
		nextSteps(s)
	end)
	button(holding, 8, "To the ground", "wood", function()
		toGround(s)
	end)
	s.delete = button(holding, 9, "Delete", "danger", function()
		onHeld(s, "Delete", "%s is deleted. Undo brings it back.")
	end)
	s.putBack = button(holding, 10, "Put back", "wood", function()
		onHeld(s, "Reset", "%s is where it was at first.")
	end)
	button(holding, 11, "Cancel", "wood", function()
		letGo(s)
	end)
	s.free, s.holding = free, holding
	s.onBoard = function(): boolean
		local at = UserInputService:GetMouseLocation() - Placement.guiInset() - bar.AbsolutePosition
		local size = bar.AbsoluteSize
		return at.X >= 0 and at.Y >= 0 and at.X <= size.X and at.Y <= size.Y
	end

	s.place = function()
		local size = gui.AbsoluteSize / C.currentScale
		if size.Y <= 1 then
			return
		end
		local layout = BuildLayout.place(size.X, size.Y, C.currentScale, s.touch)
		local wide = math.min(layout.width, 930)
		local tall = if s.touch then 68 else 42
		local count = if not s.held then 5 elseif s.held.asset then 9 else 11
		local inside = wide - C.PANEL_EDGE * 2
		local columns = if s.held then 6 else count
		local rows = math.ceil(count / columns)
		local cell = UDim2.fromOffset(math.floor((inside - GAP * (columns - 1)) / columns), tall)
		freeGrid.CellSize, holdingGrid.CellSize = cell, cell
		s.status.TextSize = if s.touch then 24 else 18
		for _, one in buttons do -- everything is drawn smaller on a phone
			one.TextSize = if s.touch then 21 else 16
			local shown = one:FindFirstChild("Text") -- Art.buttonFace
			if shown then
				(shown :: TextLabel).TextSize = one.TextSize
			end
		end
		bar.Size = UDim2.fromOffset(wide, C.PANEL_EDGE * 2 + 30 + rows * tall + (rows - 1) * GAP)
		-- The numbered bar is away, so on a computer it can be lower than build mode's board.
		bar.Position = UDim2.new(0, layout.left + (layout.width - wide) / 2, 1, -(if s.touch then layout.bottom else 16))
	end
	s.maid:give(gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(s.place))
end

local WORDS = {
	mouse = { free = "Click a piece of the map, or N adds one", held = "click to put it down, R turns, T and G raise and lower, C: finer steps, X lets go" },
	touch = { free = "Tap a piece of the map, or add one", held = "press Move, then look around to carry it" },
	pad = { free = "RT picks, Y adds one, LT saves, B leaves, D-pad: left undoes, right brings back", held = "RT puts down, LT moves, LB RB turn, D-pad: height, delete, X steps, Y ground, B lets go" },
}

arrange = function(s: any)
	local words = if s.pad then WORDS.pad elseif s.touch then WORDS.touch else WORDS.mouse
	local held = s.held
	s.status.Text = if held then held.name .. ":  " .. words.held else words.free
	s.free.Visible, s.holding.Visible = held == nil, held ~= nil
	s.dot.Visible = s.pad or (s.touch and held ~= nil and held.follow)
	s.save.setText(if unsaved > 0 then string.format("Save (%d)", unsaved) else "Save")
	s.save.setStyle(if unsaved > 0 then "gold" else "wood")
	if held then
		s.delete.Visible, s.putBack.Visible = not held.asset, not held.asset
		s.follow.setText(if held.follow then "Hold still" else "Move")
		s.steps.setText("Steps: " .. STEPS[stepsNow].name)
		s.follow.setStyle(if held.follow then "gold" else "wood")
	end
	s.place()
end

-------------------------------------------------------------------------------
-- Every frame
-------------------------------------------------------------------------------
local function isTouch(now: boolean): boolean
	local kind = UserInputService:GetLastInputType()
	if kind == Enum.UserInputType.Touch then
		return true
	elseif kind == Enum.UserInputType.Keyboard or string.find(kind.Name, "^Mouse") or string.find(kind.Name, "^Gamepad") then
		return UserInputService.TouchEnabled and not UserInputService.MouseEnabled
	end
	return now
end

local function update(s: any)
	local pad = PadAim.isOn(s.pad)
	local touch = not pad and isTouch(s.touch)
	if pad ~= s.pad or touch ~= s.touch then
		s.pad, s.touch = pad, touch
		arrange(s)
	end
	local held = s.held
	if held and held.thing and not held.thing.Parent then
		-- Somebody else changed it, or it is too far off now.
		letGo(s)
		held = nil
	end
	if not held then
		local thing, path = nil, ""
		if not touch and not Window.isOpen() then
			thing, path = pieceAt(pointerRay(s))
		end
		if thing ~= s.seen then
			s.seen, s.seenPath = thing, path
			s.hover.Enabled = thing ~= nil
			if thing then
				s.hover.Adornee = thing
				s.hover.OutlineColor = if MapThings.isNeeded(thing, path) then Placement.INVALID_COLOR else Placement.SELECT_COLOR
			end
		end
		return
	end
	s.hover.Enabled, s.seen = false, nil
	if s.busy or Window.isOpen() then
		return
	end
	local p, clock = s.push, os.clock()
	if p and (p.last or clock - p.since >= HOLD) then
		held[if p.what == "turn" then "yaw" else "lift"] += p.way * (STEPS[stepsNow] :: any)[p.what .. "ing"] * math.min(clock - (p.last or clock), 0.1)
		p.last = clock
	end
	if held.from and not pad and not touch and (UserInputService:GetMouseLocation() - held.from).Magnitude > STILL then
		held.from = nil
	end
	-- On its way to a button of the board the mouse doesn't take the piece along.
	if held.follow and not held.from and not (not pad and not touch and s.onBoard()) then
		local ray = pointerRay(s)
		held.spot = (ray and spotAt(ray, held)) or held.spot
	end
	held.ghost:PivotTo(placeOf(held))
end

-------------------------------------------------------------------------------
-- On and off
-------------------------------------------------------------------------------
local function click(s: any)
	if Window.isOpen() then
		return
	elseif s.held then
		putDown(s)
	else
		pick(s, pieceAt(pointerRay(s)))
	end
end

local KEYS: { [string]: { any } } = {
	T = { "lift", 1 },
	G = { "lift", -1 },
	R = { "turn", 1 },
}
local PAD: { [string]: { any } } = {
	ButtonL1 = { "turn", 1 },
	ButtonR1 = { "turn", -1 },
	DPadUp = { "lift", 1 },
	DPadDown = { "lift", -1 },
}

local function onKey(s: any, key: Enum.KeyCode)
	local hold = KEYS[key.Name]
	if not s.held then
		if key == Enum.KeyCode.Z then
			undo(s)
		elseif key == Enum.KeyCode.N then
			addPiece(s)
		end
	elseif hold then
		local back = key == Enum.KeyCode.R and UserInputService:IsKeyDown(Enum.KeyCode.LeftShift)
		push(s, key, hold[1], if back then -hold[2] else hold[2])
	elseif key == Enum.KeyCode.Q or key == Enum.KeyCode.E then
		s.held.yaw += if key == Enum.KeyCode.Q then -90 else 90
	elseif key == Enum.KeyCode.C then
		nextSteps(s)
	elseif key == Enum.KeyCode.B then
		toGround(s)
	elseif key == Enum.KeyCode.Delete or key == Enum.KeyCode.Backspace then
		onHeld(s, "Delete", "%s is deleted. Undo brings it back.")
	elseif key == Enum.KeyCode.X then
		letGo(s)
	end
end

local function onPad(s: any, key: Enum.KeyCode)
	if key == Enum.KeyCode.ButtonR2 then
		click(s)
	elseif key == Enum.KeyCode.ButtonB then
		if s.held then
			letGo(s)
		else
			leave(s)
		end
	elseif s.held then
		local hold = PAD[key.Name]
		if hold then
			push(s, key, hold[1], hold[2])
		elseif key == Enum.KeyCode.ButtonL2 then
			follow(s)
		elseif key == Enum.KeyCode.ButtonX then
			nextSteps(s)
		elseif key == Enum.KeyCode.ButtonY then
			toGround(s)
		elseif key == Enum.KeyCode.DPadRight then
			onHeld(s, "Delete", "%s is deleted. Undo brings it back.")
		elseif key == Enum.KeyCode.DPadLeft then
			onHeld(s, "Reset", "%s is where it was at first.")
		end
	elseif key == Enum.KeyCode.ButtonY then
		addPiece(s)
	elseif key == Enum.KeyCode.ButtonL2 then
		save(s)
	elseif key == Enum.KeyCode.DPadLeft then
		undo(s)
	elseif key == Enum.KeyCode.DPadRight then
		bringBack(s)
	end
end

function MapMode.stop()
	local s = session
	if not s then
		return
	end
	letGo(s)
	if s.window then
		s.window.close()
	end
	session = nil
	MapMode.active = false
	s.maid:clean()
end

function MapMode.start()
	if session or not State.current.isAdmin then
		return
	end
	local maid = Maid.new()
	local s: any = {
		maid = maid,
		pad = PadAim.isOn(),
		touch = isTouch(UserInputService.TouchEnabled and not UserInputService.MouseEnabled),
		held = nil,
		push = nil,
		busy = false,
		seen = nil,
	}
	session = s
	MapMode.active = true
	local hover = Instance.new("Highlight")
	hover.Name = "MapHover"
	hover.FillTransparency = 1
	hover.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
	hover.Enabled = false
	hover.Parent = Placement.clientFolder()
	s.hover = maid:give(hover)
	buildBoard(s)
	arrange(s)
	openPlants(s)
	ProximityPromptService.Enabled = false -- E turns a piece here
	maid:give(function()
		ProximityPromptService.Enabled = true
	end)
	maid:give(RunService.RenderStepped:Connect(function()
		update(s)
	end))

	local leftDown: Vector2?, rightDown: Vector2? = nil, nil
	maid:give(UserInputService.InputBegan:Connect(function(input, processed)
		if input.UserInputType == Enum.UserInputType.MouseButton1 then
			leftDown = if processed then nil else UserInputService:GetMouseLocation()
		elseif input.UserInputType == Enum.UserInputType.MouseButton2 then
			rightDown = UserInputService:GetMouseLocation()
		elseif not processed and input.UserInputType == Enum.UserInputType.Keyboard and not Window.isOpen() then
			onKey(s, input.KeyCode)
		end
	end))
	maid:give(UserInputService.InputEnded:Connect(function(input)
		release(s, input) -- a button of the board
		if input.UserInputType == Enum.UserInputType.Keyboard then
			release(s, input.KeyCode)
			return
		end
		local left = input.UserInputType == Enum.UserInputType.MouseButton1
		if not left and input.UserInputType ~= Enum.UserInputType.MouseButton2 then
			return
		end
		-- A click, and not the end of turning the camera.
		local down = if left then leftDown else rightDown
		if left then
			leftDown = nil
		else
			rightDown = nil
		end
		if down and (UserInputService:GetMouseLocation() - down).Magnitude <= 8 then
			if left then
				click(s)
			else
				letGo(s)
			end
		end
	end))
	if s.pad then
		PadAim.letGo() -- of the menu's button
	end
	ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState, input: InputObject)
		if state ~= Enum.UserInputState.Begin then
			release(s, input.KeyCode)
			return Enum.ContextActionResult.Pass
		elseif input.KeyCode == Enum.KeyCode.ButtonB and s.window and Window.current == s.window and not GuiService.MenuIsOpen then
			s.window.close()
			PadAim.letGo()
			return Enum.ContextActionResult.Sink
		elseif GuiService.MenuIsOpen or Window.isOpen() then
			return Enum.ContextActionResult.Pass
		elseif GuiService.SelectedObject then
			if input.KeyCode ~= Enum.KeyCode.ButtonB then
				return Enum.ContextActionResult.Pass
			end
			PadAim.letGo()
			return Enum.ContextActionResult.Sink
		end
		s.pad = true
		task.spawn(onPad, s, input.KeyCode)
		return Enum.ContextActionResult.Sink
	end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonR2, Enum.KeyCode.ButtonL2, Enum.KeyCode.ButtonB, Enum.KeyCode.ButtonX, Enum.KeyCode.ButtonY, Enum.KeyCode.ButtonL1, Enum.KeyCode.ButtonR1, Enum.KeyCode.DPadUp, Enum.KeyCode.DPadDown, Enum.KeyCode.DPadLeft, Enum.KeyCode.DPadRight)
	maid:give(function()
		ContextActionService:UnbindAction(PAD_ACTION)
	end)
end

function MapMode.init()
	-- A tap picks a piece, or another one. It never puts one down: that is what the button is for.
	TouchTap.connect(function()
		return session ~= nil and not Window.isOpen()
	end, function(point)
		local s = session
		if s then
			pick(s, pieceAt(Placement.screenRay(point, true)))
		end
	end)
	State.Changed:Connect(function()
		if not State.current.isAdmin then
			unsaved = 0 -- the server saves them then
			MapMode.stop()
		end
	end)
end

return MapMode
