--!strict
-- Covers the whole screen while something behind it loads. Client only. It has two looks:
--   "farm"    a morning on the farm: the windmill turns and a chicken walks along the sign
--   "portal"  a flight through the portal's swirl, towards a look at the world behind it
--
--   local release = LoadingScreen.hold("Loading your farm...", 0.45)   seconds to cover the screen
--   LoadingScreen.hold(text, seconds, worldId)   the portal look, with that world at its end
--   release()                    it goes when everyone who holds it has let go; twice is fine
--   LoadingScreen.isShown()      true while anyone holds it
--   LoadingScreen.whenClear(fn)  fn() as it goes, or now when it isn't there
--   LoadingScreen.keepOver()     before a teleport to another place: Roblox shows the screen as it
--                                looks now until that place has one of its own
--   LoadingScreen.joining        lets go of the one shown while joining (src/first)
--
-- It needs nothing from the client's own modules, because it is there before them. The
-- pictures come from Config/UIArt.luau; until they are there, plain colours stand in.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local UIArt = require(script.Parent:WaitForChild("Config"):WaitForChild("UIArt")) :: any

local LoadingScreen = {}
LoadingScreen.joining = nil :: (() -> ())?

local FADE = 0.6 -- seconds it takes to go
local WHITE = Color3.new(1, 1, 1)
local MIDDLE = Vector2.new(0.5, 0.5)

-- The farm. Places in the picture are parts of its width and height.
local PICTURE = 16 / 9
local LARGE = 1400 -- a picture wider than this on the screen gets the 4K pieces, on a computer or console. Never on a touch screen: a tablet is wide enough, but has no memory to spare
local BLADES = { at = UDim2.fromScale(0.7386, 0.3304), size = 0.207, turn = 14 } -- printed by loading_farm.py; seconds for a turn
local SIGN = { width = 0.4, bottom = 0.96, shape = 768 / 160, narrow = 0.62 } -- its width: this part of the screen's, or `narrow` of its height if that is more
local STEPS, STEP = 8, 0.125 -- pictures of the chicken's walk, and seconds each
local PACE = 0.85 -- how far the chicken goes in a second, in parts of its own size

-- The portal
local TURN = 6 -- seconds for the swirl to go round once
local RINGS, FLIGHT = 4, 2.4 -- rings that fly past, and seconds each takes

-- What is seen of a part when the screen covers everything: { part, property, value }
type Seen = { what: Instance, property: string, shown: number }
type Look = { root: Frame, seen: { Seen }, label: TextLabel, move: (number) -> (), setWorld: ((number) -> ())? }
local gui: ScreenGui? = nil
local looks: { farm: Look?, portal: Look? } = {}
local current: Look? = nil
local moving: RBXScriptConnection? = nil
local holds: { { text: string } } = {}
local waiting: { () -> () } = {}
local shows = 0 -- counts them, so an old one's end doesn't hide a new one

local function make(class: string, props: { [string]: any }): any
	local inst = Instance.new(class) :: any
	for key, value in props do
		if key ~= "Parent" then
			inst[key] = value
		end
	end
	inst.Parent = props.Parent
	return inst
end

local function gradient(parent: Instance, rotation: number, points: { { any } })
	local keys = {}
	for i, p in points do
		keys[i] = ColorSequenceKeypoint.new(p[1], p[2])
	end
	make("UIGradient", { Color = ColorSequence.new(keys), Rotation = rotation, Parent = parent })
end

local function picture(art: any, props: { [string]: any }): ImageLabel
	props.Image = if art and art.id ~= "" then "rbxassetid://" .. art.id else ""
	props.BackgroundTransparency = 1
	return make("ImageLabel", props)
end

-- The pictures `name`1, `name`2 and so on, side by side over `parent`, which is `across` by `down`
-- of them. They load after the plain picture under them, which also hides their seams.
-- `turned`: only the upper half has pictures; the lower half is the same, upside down.
-- nil until every one of them has an id.
local function pieces(parent: Instance, name: string, across: number, down: number, turned: boolean?): { ImageLabel }?
	local group = UIArt.Loading
	local count = across * down
	local list = {}
	for i = 1, count do
		local art = group[name .. (if turned and i > count / 2 then count + 1 - i else i)]
		if not art or art.id == "" then
			return nil
		end
		list[i] = art
	end
	local labels = {}
	for i, art in list do
		labels[i] = picture(art, {
			Name = name .. i,
			Position = UDim2.fromScale((i - 1) % across / across, (i - 1) // across / down),
			Size = UDim2.fromScale(1 / across, 1 / down),
			Rotation = if turned and i > count / 2 then 180 else 0,
			Parent = parent,
		})
	end
	return labels
end

-- A size in pixels that `parts` pieces share evenly, or gaps would open between them.
local function even(size: number, parts: number): number
	return math.ceil(size / parts) * parts
end

local function words(props: { [string]: any }): TextLabel
	props.BackgroundTransparency = 1
	props.AnchorPoint = MIDDLE
	props.FontFace = Font.new("rbxasset://fonts/families/Merriweather.json", Enum.FontWeight.Bold)
	props.TextScaled = true
	return make("TextLabel", props)
end

local function screenGui(): ScreenGui
	local made = gui
	if not made then
		made = make("ScreenGui", {
			Name = "FV_Loading",
			DisplayOrder = 1000,
			IgnoreGuiInset = true,
			ScreenInsets = Enum.ScreenInsets.None,
			ResetOnSpawn = false,
			ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
			Enabled = false,
			Parent = Players.LocalPlayer:WaitForChild("PlayerGui"),
		})
		gui = made
	end
	return made :: ScreenGui
end

local function backdrop(name: string): Frame
	return make("Frame", {
		Name = name,
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = WHITE,
		BorderSizePixel = 0,
		Active = true, -- clicks and taps stop here
		ClipsDescendants = true,
		Visible = false,
		Parent = screenGui(),
	})
end

local function farmLook(): Look
	local root = backdrop("Farm")
	-- Sky and grass, until the picture is there.
	gradient(root, 90, {
		{ 0, Color3.fromRGB(88, 180, 242) },
		{ 0.4, Color3.fromRGB(205, 234, 250) },
		{ 0.43, Color3.fromRGB(140, 208, 82) },
		{ 1, Color3.fromRGB(104, 181, 58) },
	})
	local art = UIArt.Loading
	local scene = picture(art.Farm, { Name = "Scene", AnchorPoint = MIDDLE, Position = UDim2.fromScale(0.5, 0.5), ZIndex = 1, Parent = root })
	local blades = picture(art.Blades, {
		Name = "Blades",
		ZIndex = 2,
		AnchorPoint = MIDDLE,
		Position = BLADES.at,
		Size = UDim2.fromScale(BLADES.size, BLADES.size),
		SizeConstraint = Enum.SizeConstraint.RelativeXX,
		Parent = scene,
	})
	local kit = UIArt.Kit.Sign
	local sign = picture(kit, { Name = "Sign", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromScale(0.5, SIGN.bottom), ZIndex = 3, Parent = root })
	local label = words({ Name = "Text", Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.72, 0.42), TextColor3 = Color3.fromRGB(74, 42, 20), ZIndex = 2, Parent = sign })
	local chicken = picture(art.Chicken, {
		Name = "Chicken",
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromScale(0.8, 0.8),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ImageRectSize = Vector2.new(256, 256),
		ZIndex = 2,
		Parent = sign,
	})

	local look: Look
	-- Adds the sharp pieces the first time a screen needs them, so a phone never loads the largest.
	local asked: { [string]: boolean } = {}
	local function sharpen(parent: Instance, name: string, across: number, down: number): boolean
		if asked[name] == nil then
			local made = pieces(parent, name, across, down)
			asked[name] = made ~= nil
			for _, piece in made or {} do
				piece.ImageTransparency = (parent :: any).ImageTransparency
				table.insert(look.seen, { what = piece :: any, property = "ImageTransparency", shown = 0 })
			end
		end
		return asked[name]
	end

	-- The picture covers the screen whatever its shape, and the sign keeps to its middle.
	local function fit()
		local size = root.AbsoluteSize
		if size.X < 1 or size.Y < 1 then
			return
		end
		local width = even(math.max(size.X, size.Y * PICTURE), 4)
		scene.Size = UDim2.fromOffset(width, even(width / PICTURE, 6))
		local signWidth = math.min(size.X * 0.8, math.max(size.X * SIGN.width, size.Y * SIGN.narrow))
		signWidth = even(signWidth, 2)
		sign.Size = UDim2.fromOffset(signWidth, signWidth / SIGN.shape)
		if width <= LARGE or UserInputService.TouchEnabled or not sharpen(scene, "Farm4K_", 4, 3) then
			sharpen(scene, "Farm_", 2, 2)
		end
		if signWidth > 768 then -- as wide as the picture of `kit`
			sharpen(sign, "Sign_", 2, 1)
		end
	end

	look = {
		root = root,
		label = label,
		seen = {
			{ what = root, property = "BackgroundTransparency", shown = 0 },
			{ what = scene, property = "ImageTransparency", shown = 0 },
			{ what = blades, property = "ImageTransparency", shown = 0 },
			{ what = sign, property = "ImageTransparency", shown = 0 },
			{ what = chicken, property = "ImageTransparency", shown = 0 },
			{ what = label, property = "TextTransparency", shown = 0 },
		},
		move = function(t: number)
			blades.Visible = scene.IsLoaded -- not in an empty sky
			blades.Rotation = t / BLADES.turn * 360 % 360
			-- To the end of the sign, round, and back.
			local size = 0.8 / SIGN.shape -- of the sign's width
			local first, last = 0.16, 0.84
			local way = (t * PACE * size + 0.12) % (2 * (last - first))
			local back = way > last - first
			chicken.Position = UDim2.fromScale(if back then last - (way - (last - first)) else first + way, 0.06)
			local step = math.floor(t / STEP) % STEPS
			local x, y = step % 4 * 256, step // 4 * 256
			-- A picture that starts at its right edge and goes left is a mirrored one.
			chicken.ImageRectOffset = Vector2.new(if back then x + 256 else x, y)
			chicken.ImageRectSize = Vector2.new(if back then -256 else 256, 256)
		end,
	}
	root:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	fit()
	return look
end

local function portalLook(): Look
	local root = backdrop("Portal")
	gradient(root, 35, { { 0, Color3.fromRGB(24, 44, 150) }, { 0.5, Color3.fromRGB(40, 92, 226) }, { 1, Color3.fromRGB(24, 44, 150) } })
	local art = UIArt.Portal
	-- `size` in parts of the screen's width or height
	local function round(name: string, what: any, size: number, by: string, zIndex: number): ImageLabel
		return picture(what, {
			Name = name,
			AnchorPoint = MIDDLE,
			Position = UDim2.fromScale(0.5, 0.44),
			Size = UDim2.fromScale(size, size),
			SizeConstraint = (Enum.SizeConstraint :: any)[by],
			ZIndex = zIndex,
			Parent = root,
		})
	end
	local swirl = round("Swirl", art.Swirl, 1.45, "RelativeXX", 1)
	local turning = pieces(swirl, "Swirl_", 4, 4, true)
	local rimArt = if UIArt.Loading.Rim.id ~= "" then UIArt.Loading.Rim else art.SwirlRim
	local rings = {}
	for i = 1, RINGS do
		rings[i] = round("Ring" .. i, rimArt, 0, "RelativeXX", 2)
	end
	local world = round("World", nil, 0.5, "RelativeYY", 3)
	local rim = round("Rim", rimArt, 0.6, "RelativeYY", 4)
	local label = words({ Name = "Text", Position = UDim2.fromScale(0.5, 0.87), Size = UDim2.fromScale(0.8, 0.1), TextColor3 = WHITE, ZIndex = 5, Parent = root })
	local edge = make("UIStroke", { Color = Color3.fromRGB(16, 30, 104), Thickness = 3, Parent = label })
	local seen: { Seen } = {
		{ what = root, property = "BackgroundTransparency", shown = 0 },
		{ what = swirl, property = "ImageTransparency", shown = 0 },
		{ what = world, property = "ImageTransparency", shown = 0 },
		{ what = rim, property = "ImageTransparency", shown = 0 },
		{ what = label, property = "TextTransparency", shown = 0 },
		{ what = edge, property = "Transparency", shown = 0 },
	}
	local function fades(labels: { ImageLabel }?)
		for _, piece in labels or {} do
			table.insert(seen, { what = piece :: any, property = "ImageTransparency", shown = 0 })
		end
	end
	local views: { [number]: { ImageLabel } } = {} -- the sharp pieces of each world seen so far
	fades(turning)
	return {
		root = root,
		label = label,
		seen = seen,
		setWorld = function(id: number)
			local look = art["World_" .. id]
			world.Image = if look and look.id ~= "" then "rbxassetid://" .. look.id else ""
			if not views[id] then
				views[id] = pieces(world, "World_" .. id .. "_", 2, 2) or {}
				fades(views[id])
			end
			for of, labels in views do
				for _, piece in labels do
					piece.Visible = of == id
				end
			end
		end,
		move = function(t: number)
			local screen = root.AbsoluteSize
			local across = even(screen.X * 1.45, 4) -- past the corners of any screen wider than tall
			swirl.Size = UDim2.fromOffset(across, across)
			swirl.Rotation = t / TURN * 360 % 360
			rim.Rotation = t / TURN * 720 % 360
			-- The world comes nearer all the while, but never arrives.
			local near = 0.34 + 0.26 * (1 - math.exp(-t / 2.5))
			local wide = even(screen.Y * near, 2)
			world.Size = UDim2.fromOffset(wide, wide)
			rim.Size = UDim2.fromScale(near * 1.2, near * 1.2)
			-- Rings out of the middle, faster the nearer they are. They fade in and out by themselves.
			local gone = swirl.ImageTransparency
			for i, ring in rings do
				local p = (t / FLIGHT + i / RINGS) % 1
				local size = 0.12 + 1.5 * p * p
				ring.Size = UDim2.fromScale(size, size)
				ring.Rotation = 90 * i + p * 120
				ring.ImageTransparency = 1 - (1 - gone) * math.min(1, p * 4, (1 - p) * 3)
			end
		end,
	}
end

local function fade(look: Look, seconds: number, shown: boolean)
	for _, part in look.seen do
		local value = if shown then part.shown else 1
		if seconds <= 0 then
			(part.what :: any)[part.property] = value
		elseif shown then
			(part.what :: any)[part.property] = 1
		end
		-- Also at once: it takes over from one that is still fading out.
		TweenService:Create(part.what, TweenInfo.new(math.max(seconds, 0.01), Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { [part.property] = value } :: any):Play()
	end
end

local function stop()
	if moving then
		moving:Disconnect()
		moving = nil
	end
	if current then
		current.root.Visible = false
		current = nil
	end
	screenGui().Enabled = false
end

local function show(seconds: number, worldId: number?)
	shows += 1
	stop()
	local look: Look
	if worldId then
		look = looks.portal or portalLook()
		looks.portal = look
		if look.setWorld then
			look.setWorld(worldId)
		end
	else
		look = looks.farm or farmLook()
		looks.farm = look
	end
	current = look
	local t = 0
	look.move(0)
	moving = RunService.Heartbeat:Connect(function(dt: number)
		t += dt
		look.move(t)
	end)
	fade(look, seconds, true)
	look.root.Visible = true
	screenGui().Enabled = true
end

local function setText(text: string)
	if current then
		current.label.Text = text
	end
end

local function hide()
	local this = shows
	if current then
		fade(current, FADE, false)
	end
	task.delay(FADE, function()
		if shows == this and #holds == 0 then
			stop()
		end
	end)
	local now = waiting
	waiting = {}
	for _, fn in now do
		task.spawn(fn)
	end
end

function LoadingScreen.isShown(): boolean
	return #holds > 0
end

function LoadingScreen.whenClear(fn: () -> ())
	if #holds == 0 then
		fn()
	else
		table.insert(waiting, fn)
	end
end

function LoadingScreen.keepOver()
	if #holds > 0 and gui then
		local picture = gui:Clone()
		pcall(function()
			game:GetService("TeleportService"):SetTeleportGui(picture :: any)
		end)
	end
end

function LoadingScreen.hold(text: string, seconds: number, worldId: number?): () -> ()
	local hold = { text = text }
	table.insert(holds, hold)
	if #holds == 1 then
		show(seconds, worldId)
	end
	setText(text)
	return function()
		local i = table.find(holds, hold)
		if not i then
			return
		end
		table.remove(holds, i)
		if #holds == 0 then
			hide()
		else
			setText(holds[#holds].text)
		end
	end
end

return LoadingScreen
