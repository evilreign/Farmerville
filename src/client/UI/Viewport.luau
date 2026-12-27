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
--   Viewport.setGroupActive(group, on)  only active groups spin
--   The camera orbits the model (cheap) instead of moving its parts.
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.Theme)
local DecorClips = require(script.Parent.Parent.DecorClips)

local Viewport = {}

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
}

local entries: { Entry } = {}
local activeGroups: { [string]: boolean } = {}
local buildQueue: { { entry: Entry, build: () -> Model? } } = {}
local loopStarted = false

local FOV = 28

local function placeCamera(entry: Entry)
	local yaw = math.rad(entry.yaw)
	local pitch = math.rad(entry.pitch)
	-- Front of models faces -Z, so the default view comes from -Z, slightly right.
	local dir = Vector3.new(math.sin(yaw) * math.cos(pitch), math.sin(pitch), -math.cos(yaw) * math.cos(pitch))
	entry.camera.CFrame = CFrame.lookAt(entry.center + dir * entry.distance, entry.center)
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
		world.Parent = entry.vp
		model.Parent = world
		DecorClips.play(model, entry.clip)
	else
		model.Parent = entry.vp
	end
	frameModel(entry, model)
	entry.ready = true
end

local function onScreen(entry: Entry): boolean
	local vp = entry.vp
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
	end
	local scroller = entry.scroller
	if scroller then
		local ok, inside = pcall(function()
			local p, s = vp.AbsolutePosition, vp.AbsoluteSize
			local sp, ss = scroller.AbsolutePosition, scroller.AbsoluteSize
			return not (p.Y > sp.Y + ss.Y or p.Y + s.Y < sp.Y or p.X > sp.X + ss.X or p.X + s.X < sp.X)
		end)
		return ok and inside
	end
	return true
end

local function step(dt: number)
	-- build queued models: a small time budget per frame
	local budgetEnd = os.clock() + 0.006
	while #buildQueue > 0 and os.clock() < budgetEnd do
		local job = table.remove(buildQueue, 1) :: any
		local entry: Entry = job.entry
		if entry.vp.Parent then
			local ok, model = pcall(job.build)
			if ok and model then
				present(entry, model)
			elseif not ok then
				warn("[Viewport] build failed:", model)
			end
		end
	end
	-- spin visible previews in active groups
	for i = #entries, 1, -1 do
		local entry = entries[i]
		if not entry.vp.Parent then
			table.remove(entries, i)
		elseif entry.spin and entry.ready and activeGroups[entry.group] and onScreen(entry) then
			if entry.sway then
				entry.swing = (entry.swing + entry.speed * 2 * dt) % 360
				entry.yaw = entry.front + math.sin(math.rad(entry.swing)) * entry.sway
			else
				entry.yaw = (entry.yaw + entry.speed * dt) % 360
			end
			placeCamera(entry)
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
	}
	table.insert(entries, entry)
	table.insert(buildQueue, { entry = entry, build = build })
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
