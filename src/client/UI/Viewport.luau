-- 3D previews in ViewportFrames.
--   Viewport.create(parent, buildFn, opts) -> ViewportFrame
--     buildFn() returns a Model (Models.build etc.). The model is built a few
--     per frame from a queue so opening a big shop never hitches.
--     opts: group (string), spin (bool, default true), size, position, zindex,
--           yaw (deg), pitch (deg), zoom (multiplier), speed (deg/s),
--           clip (instead of the model's idle clip, if it has clips),
--           sway (deg): swing this far to each side of yaw instead of turning round
--           aim(model) -> (Vector3?, number): show this much of its height around this spot,
--           for a close-up; the model stands at the origin, facing -Z. nil: all of it
--           many (bool): for a page with hundreds of them, such as the animal index. The model is only
--           built when it is nearly scrolled into view, and goes again when enough others were seen since.
--           It turns as on a phone on every device, and not at all while the page scrolls.
--   Viewport.setGroupActive(group, on)  only active groups spin, and have smooth edges
--   The camera orbits the model (cheap) instead of moving its parts.
--
-- Unless graphics quality is high, Roblox doesn't smooth the edges in a ViewportFrame, so what turns
-- there looks jagged. Those in active groups are therefore drawn more than once, each time a fraction of a
-- pixel off, and mixed (smooth). Copies that play a clip start it together.
--   Computer: four times, in every frame.
--   Phone: three times, but turned 20 times a second. Roblox only draws a ViewportFrame again when
--   something in it changes, so at 60 frames a second that is no more drawing than once in every frame.
--   Slow phone or tablet, and "Lower graphics": three times, and it stands still. So it is drawn when
--   it comes on screen, and after that costs nothing. An iPad with 3 GB is one of these.
--   A clip changes the picture in every frame, so on phones and tablets it stands at its start.
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.Theme)
local DecorClips = require(script.Parent.Parent.DecorClips)
local PhoneMode = require(script.Parent.Parent.PhoneMode)

local Viewport = {}

type Layer = { vp: ViewportFrame, camera: Camera, offset: Vector2, copy: Instance, track: AnimationTrack? }
type Entry = {
	vp: ViewportFrame,
	camera: Camera,
	group: string,
	spin: boolean,
	yaw: number,
	pitch: number,
	speed: number,
	sway: number?,
	swing: number, -- how far along a sway is, in degrees of a full swing
	front: number, -- the yaw it sways about
	zoom: number,
	center: Vector3,
	distance: number,
	ready: boolean,
	scroller: ScrollingFrame?,
	scrollerChecked: boolean,
	clip: string?,
	aim: ((model: Model) -> (Vector3?, number))?,
	original: Instance?, -- what to copy for the layers; before its clip, if it plays one
	shown: Instance?,
	track: AnimationTrack?,
	layers: { Layer }?,
	smoothing: Smoothing?, -- what `layers` are made after
	waited: number, -- seconds since a phone turned it
	build: (() -> Model?)?, -- only with `many`: how to make it, again and again
	seen: number, -- when it was last on screen
}

local entries: { Entry } = {}
local activeGroups: { [string]: boolean } = {}
local buildQueue: { { entry: Entry, build: () -> Model? } } = {}
local loopStarted = false

local FOV = 28

-- By PhoneMode's level: the picture and the layers over it. How far each is off, in pixels, and how
-- see-through it is, so that all of them count the same.
type Smoothing = { first: Vector2, over: { { offset: Vector2, mix: number } }, every: number, turns: boolean, clips: boolean }
local SMOOTHING: { [number]: Smoothing } = {
	[0] = {
		first = Vector2.new(-0.125, -0.375),
		over = {
			{ offset = Vector2.new(0.375, -0.125), mix = 1 / 2 },
			{ offset = Vector2.new(-0.375, 0.125), mix = 2 / 3 },
			{ offset = Vector2.new(0.125, 0.375), mix = 3 / 4 },
		},
		every = 0,
		turns = true,
		clips = true,
	},
	[1] = {
		first = Vector2.new(-1 / 3, 0),
		over = {
			{ offset = Vector2.new(0, 1 / 3), mix = 1 / 2 },
			{ offset = Vector2.new(1 / 3, -1 / 3), mix = 2 / 3 },
		},
		every = 1 / 20, -- seconds between turns
		turns = true,
		clips = false,
	},
}
local STILL = table.clone(SMOOTHING[1])
STILL.every, STILL.turns = 0.25, false -- only looks whether its size on screen has changed
SMOOTHING[2], SMOOTHING[3] = STILL, STILL
local SMALLER = 1.5 -- pixels that the lowest one is less high, or its hard edge would show
local SCREEN_SCALE = 1.25 -- pixels in one of Roblox's: 1 to 1.5 on most computers, and it doesn't tell

-- With `many`:
local KEPT = 60 -- models at once; a screen shows about 20
local AHEAD = 0.5 -- of the page's height: how far outside it they are built already
local MANY_SECONDS = 0.003 -- of a frame, for building them
local REST = 0.15 -- seconds since a page last moved, before its pictures turn and get their copies

local function placeCamera(entry: Entry)
	local yaw = math.rad(entry.yaw)
	local pitch = math.rad(entry.pitch)
	-- Front of models faces -Z, so the default view comes from -Z, slightly right.
	local dir = Vector3.new(math.sin(yaw) * math.cos(pitch), math.sin(pitch), -math.cos(yaw) * math.cos(pitch))
	local at = CFrame.lookAt(entry.center + dir * entry.distance, entry.center)
	local layers = entry.layers
	local how = entry.smoothing
	if not (layers and how) then
		entry.camera.CFrame = at
		return
	end
	local pixels = math.max(entry.vp.AbsoluteSize.Y * SCREEN_SCALE, 1)
	local pixel = 2 * entry.distance * math.tan(math.rad(FOV / 2)) / pixels -- in studs
	entry.camera.CFrame = at * CFrame.new(how.first.X * pixel, how.first.Y * pixel, entry.distance * SMALLER / pixels)
	for _, layer in layers do
		layer.camera.CFrame = at * CFrame.new(layer.offset.X * pixel, layer.offset.Y * pixel, 0)
	end
end

local function rough(entry: Entry)
	local layers = entry.layers
	if layers then
		entry.layers = nil
		for _, layer in layers do
			layer.vp:Destroy()
		end
		placeCamera(entry)
	end
end

local function playIn(world: Instance, clip: string?): AnimationTrack?
	local model = world:FindFirstChildOfClass("Model")
	return if model then DecorClips.play(model, clip) else nil
end

local function inStep(entry: Entry)
	local track = entry.track
	if not (track and entry.layers) then
		return
	end
	for _, layer in entry.layers do
		local other = layer.track
		if other and other.Length > 0 and math.abs(other.TimePosition - track.TimePosition) > 0.005 then
			other.TimePosition = track.TimePosition
		end
	end
end

local function smooth(entry: Entry, smoothing: Smoothing)
	local layers: { Layer } = {}
	for i, how in smoothing.over do
		local vp = Instance.new("ViewportFrame")
		vp.Name = "Smooth"
		vp.BackgroundTransparency = 1
		vp.BorderSizePixel = 0
		vp.Size = UDim2.fromScale(1, 1)
		vp.ZIndex = i
		vp.Ambient = entry.vp.Ambient
		vp.LightColor = entry.vp.LightColor
		vp.LightDirection = entry.vp.LightDirection
		vp.ImageTransparency = how.mix
		local camera = Instance.new("Camera")
		camera.FieldOfView = FOV
		camera.Focus = entry.camera.Focus
		camera.Parent = vp
		vp.CurrentCamera = camera
		local copy = (entry.original :: Instance):Clone()
		copy.Parent = vp
		table.insert(layers, { vp = vp, camera = camera, offset = how.offset, copy = copy })
	end
	if entry.track then
		-- From the start again, all four at once, so that what the clip's markers do is in step too.
		(entry.shown :: Instance):Destroy()
		local first = (entry.original :: Instance):Clone()
		first.Parent = entry.vp
		entry.shown = first
	end
	entry.layers, entry.smoothing = layers, smoothing
	placeCamera(entry)
	for _, layer in layers do
		layer.vp.Parent = entry.vp -- goes, hides and grows with it
	end
	if entry.track then
		entry.track = playIn(entry.shown :: Instance, entry.clip)
		for _, layer in layers do
			layer.track = playIn(layer.copy, entry.clip)
		end
		if not smoothing.clips then
			-- Played all the same: that hides the parts that wait for their moment.
			for _, track in { entry.track, layers[1].track, layers[2].track } :: { AnimationTrack } do
				track:AdjustSpeed(0)
			end
		end
	end
end

local function frameModel(entry: Entry, model: Model)
	entry.camera.FieldOfView = FOV
	if entry.aim then
		local spot, height = entry.aim(model)
		if spot then
			entry.center = spot
			entry.distance = height / 2 / math.tan(math.rad(FOV / 2)) * entry.zoom
			entry.camera.Focus = CFrame.new(spot)
			placeCamera(entry)
			return
		end
	end
	local root = model.PrimaryPart
	local center: Vector3
	local size: Vector3
	if root then
		center = root.CFrame.Position
		size = root.Size
	else
		local cf, s = model:GetBoundingBox()
		center = cf.Position
		size = s
	end
	-- Fit the bounding sphere, but a sphere is conservative so pull in a bit.
	local radius = math.max(size.Magnitude / 2, 0.5)
	local fit = radius / math.tan(math.rad(FOV / 2))
	entry.center = center - Vector3.new(0, size.Y * 0.04, 0)
	-- The view is wider than it is high, so a tall, thin animal needs more: its
	-- height from the lowered centre, a little closer at the top.
	local tall = (size.Y * 0.54 / math.tan(math.rad(FOV / 2)) + size.Y * 0.1 + math.max(size.X, size.Z) * 0.35) * 0.95
	entry.distance = math.max(fit * 0.86, tall) * entry.zoom
	entry.camera.Focus = CFrame.new(center)
	placeCamera(entry)
end

-- Puts a new model in front of the camera, playing its clip if it has one.
local function present(entry: Entry, model: Model)
	model:PivotTo(CFrame.new())
	for _, d in model:GetDescendants() do
		-- lights and particles do nothing useful in a ViewportFrame
		if d:IsA("ParticleEmitter") or d:IsA("Light") or d:IsA("Sparkles") or d:IsA("Fire") or d:IsA("Smoke") then
			d:Destroy()
		end
	end
	if model:FindFirstChildOfClass("AnimationController") then
		local world = Instance.new("WorldModel") -- joints only work in one
		model.Parent = world
		-- Without a clip nothing in it ever changes, so the one on show can be copied.
		local plays = entry.clip ~= nil or model:GetAttribute("Idle") ~= nil
		local original = if plays then world:Clone() else world
		world.Parent = entry.vp
		entry.track = DecorClips.play(model, entry.clip)
		entry.original, entry.shown = original, world
	else
		model.Parent = entry.vp
		entry.original, entry.shown = model, model
	end
	frameModel(entry, model)
	entry.ready = true
end

-- Whether it can be seen. `ahead`: or nearly, that many times the height of its page away.
local function onScreen(entry: Entry, ahead: number?): boolean
	local vp = entry.vp
	local scroller = entry.scroller
	if scroller then
		local p, s = vp.AbsolutePosition, vp.AbsoluteSize
		local sp, ss = scroller.AbsolutePosition, scroller.AbsoluteSize
		local more = ss.Y * (ahead or 0)
		if p.Y > sp.Y + ss.Y + more or p.Y + s.Y < sp.Y - more or p.X > sp.X + ss.X or p.X + s.X < sp.X then
			return false
		end
	end
	-- every ancestor must be visible and enabled
	local node: Instance? = vp
	while node do
		if node:IsA("GuiObject") then
			if not node.Visible then
				return false
			end
		elseif node:IsA("LayerCollector") then
			if not node.Enabled then
				return false
			end
			break
		end
		node = node.Parent
	end
	if not node then
		return false
	end
	if not entry.scrollerChecked then
		entry.scrollerChecked = true
		entry.scroller = vp:FindFirstAncestorWhichIsA("ScrollingFrame")
		if entry.scroller then
			return onScreen(entry, ahead)
		end
	end
	return true
end

-- Whether the page that it is on is being scrolled.
local pages: { [ScrollingFrame]: { at: Vector2, moved: number } } = setmetatable({}, { __mode = "k" }) :: any
local function scrolling(entry: Entry, now: number): boolean
	local scroller = entry.scroller
	if not scroller then
		return false
	end
	local at = scroller.CanvasPosition
	local page = pages[scroller]
	if not page then
		pages[scroller] = { at = at, moved = -math.huge }
		return false
	elseif page.at ~= at then
		page.at, page.moved = at, now
	end
	return now - page.moved < REST
end

local function buildInto(entry: Entry, build: () -> Model?)
	local ok, model = pcall(build)
	if ok and model then
		present(entry, model)
	else
		entry.build = nil -- it would fail again
		if not ok then
			warn("[Viewport] build failed:", model)
		end
	end
end

-- Those with `many`: what is on screen is built first, then what is close to it. Lets go of the one
-- not seen for the longest time when there are too many. Returns whether it built any.
local function stepMany(now: number): boolean
	local first: { Entry }, later: { Entry } = {}, {}
	local built = 0
	local oldest: Entry? = nil
	for _, entry in entries do
		if not (entry.build and entry.vp.Parent and activeGroups[entry.group]) then
			continue
		end
		if onScreen(entry) then
			entry.seen = now
			if not entry.ready then
				table.insert(first, entry)
			end
		elseif not entry.ready then
			if onScreen(entry, AHEAD) then
				table.insert(later, entry)
			end
		elseif (not oldest or entry.seen < oldest.seen) and not onScreen(entry, AHEAD) then
			oldest = entry
		end
		built += if entry.ready then 1 else 0
	end
	table.move(later, 1, #later, #first + 1, first)
	local budgetEnd = os.clock() + MANY_SECONDS
	for _, entry in first do
		entry.seen = now
		buildInto(entry, entry.build :: () -> Model?)
		built += 1
		if os.clock() >= budgetEnd then
			break
		end
	end
	if built > KEPT and oldest then
		rough(oldest)
		if oldest.shown then
			oldest.shown:Destroy()
		end
		oldest.shown, oldest.original, oldest.ready = nil, nil, false
	end
	return #first > 0
end

local function step(dt: number)
	-- build queued models: a small time budget per frame
	local budgetEnd = os.clock() + 0.006
	while #buildQueue > 0 and os.clock() < budgetEnd do
		local job = table.remove(buildQueue, 1) :: any
		if job.entry.vp.Parent then
			buildInto(job.entry, job.build)
		end
	end
	local now = os.clock()
	local busy = now >= budgetEnd
	busy = stepMany(now) or busy
	-- smooth the visible previews in active groups, and turn those that spin
	local level = PhoneMode.level()
	local made = false -- one a frame gets its copies, so that a full shop never hitches
	for i = #entries, 1, -1 do
		local entry = entries[i]
		if not entry.vp.Parent then
			table.remove(entries, i)
		elseif entry.ready and activeGroups[entry.group] then
			if entry.build and scrolling(entry, now) then
				continue -- nothing is drawn again or copied until the page rests
			end
			if not onScreen(entry) then
				rough(entry) -- only what you see has copies
				continue
			end
			-- A see-through picture (the index's dark shapes) can't be mixed.
			local smoothing = SMOOTHING[if entry.build then math.max(level, 1) else level]
			local how = if smoothing and entry.vp.ImageTransparency == 0 then smoothing else nil
			if entry.layers and entry.smoothing ~= how then
				rough(entry)
			end
			if how and not made and not entry.layers and entry.original and not busy then
				made = true
				smooth(entry, how)
				entry.waited = how.every * (i % 3) / 3 -- they don't all turn in the same frame
			end
			for _, layer in entry.layers or {} do
				layer.vp.ImageColor3 = entry.vp.ImageColor3
			end
			if how and how.clips then
				inStep(entry)
			end
			if not entry.spin or (smoothing and not smoothing.turns) then
				entry.yaw = entry.front
			elseif entry.sway then
				entry.swing = (entry.swing + entry.speed * 2 * dt) % 360
				entry.yaw = entry.front + math.sin(math.rad(entry.swing)) * entry.sway
			else
				entry.yaw = (entry.yaw + entry.speed * dt) % 360
			end
			-- (A dark shape goes as slowly as the others, or it would be drawn more often than they are.)
			local every = if smoothing and (entry.layers or not how) then smoothing.every else 0
			entry.waited += dt
			if entry.waited >= every then
				entry.waited = if every > 0 then entry.waited % every else 0
				placeCamera(entry)
			end
		end
	end
end

local function ensureLoop()
	if loopStarted then
		return
	end
	loopStarted = true
	RunService.RenderStepped:Connect(step)
end

function Viewport.create(parent: Instance, build: () -> Model?, opts: { [string]: any }?): ViewportFrame
	ensureLoop()
	local o = opts or {}
	local vp = Instance.new("ViewportFrame")
	vp.Name = o.Name or "Preview"
	vp.BackgroundTransparency = 1
	vp.BorderSizePixel = 0
	vp.Size = o.Size or UDim2.fromScale(1, 1)
	vp.Position = o.Position or UDim2.new()
	vp.AnchorPoint = o.AnchorPoint or Vector2.zero
	vp.ZIndex = o.ZIndex or 2
	vp.LayoutOrder = o.LayoutOrder or 0
	-- soft, bright daylight to match the painterly world
	vp.Ambient = Color3.fromRGB(168, 170, 178)
	vp.LightColor = Color3.fromRGB(255, 246, 228)
	vp.LightDirection = Vector3.new(-0.55, -1, 0.45)
	local camera = Instance.new("Camera")
	camera.FieldOfView = FOV
	camera.Parent = vp
	vp.CurrentCamera = camera
	local entry: Entry = {
		vp = vp,
		camera = camera,
		group = o.group or "default",
		spin = o.spin ~= false,
		yaw = o.yaw or 32,
		pitch = o.pitch or 20,
		speed = o.speed or 28,
		sway = o.sway,
		swing = 0,
		front = o.yaw or 32,
		zoom = o.zoom or 1,
		center = Vector3.zero,
		distance = 10,
		ready = false,
		scroller = nil,
		scrollerChecked = false,
		clip = o.clip,
		aim = o.aim,
		original = nil,
		shown = nil,
		track = nil,
		layers = nil,
		smoothing = nil,
		waited = 0,
		build = if o.many then build else nil,
		seen = 0,
	}
	table.insert(entries, entry)
	if not o.many then
		table.insert(buildQueue, { entry = entry, build = build })
	end
	vp.Parent = parent
	return vp
end

-- Builds immediately (for single, important previews such as the crate reveal).
function Viewport.createNow(parent: Instance, build: () -> Model?, opts: { [string]: any }?): ViewportFrame
	local vp = Viewport.create(parent, function()
		return nil
	end, opts)
	local entry = entries[#entries]
	local ok, model = pcall(build)
	if ok and model then
		present(entry, model)
	elseif not ok then
		warn("[Viewport] build failed:", model)
	end
	return vp
end

function Viewport.setGroupActive(group: string, on: boolean)
	activeGroups[group] = on or nil
end

-- Removes every queued build for a group (window closed before they built).
function Viewport.cancelGroup(group: string)
	for i = #buildQueue, 1, -1 do
		if buildQueue[i].entry.group == group then
			table.remove(buildQueue, i)
		end
	end
	activeGroups[group] = nil
end

-- A soft, light rarity-tinted backdrop behind a preview (sky-like wash).
function Viewport.backdrop(parent: Instance, color: Color3): Frame
	local f = Instance.new("Frame")
	f.Name = "Backdrop"
	f.BackgroundColor3 = Color3.new(1, 1, 1)
	f.BorderSizePixel = 0
	f.Size = UDim2.fromScale(1, 1)
	f.ZIndex = 1
	Theme.corner(f, Theme.Radius.medium)
	local g = Instance.new("UIGradient")
	g.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, Theme.tint(color, 0.42)),
		ColorSequenceKeypoint.new(0.55, Theme.tint(color, 0.68)),
		ColorSequenceKeypoint.new(1, Theme.tint(color, 0.9)),
	})
	g.Rotation = -90
	g.Parent = f
	f.Parent = parent
	return f
end

return Viewport
