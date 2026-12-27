--!strict
-- Draws the lasso rope for every animal being led back (any player's): from
-- the leader's right hand to a noose round the animal's neck, hanging slack
-- when the animal is close and pulling straighter as it falls behind. The
-- server tags the animal FV_Lassoed and sets LedBy = the leader's UserId
-- (LeadService, or LeashService for a farm animal on a walk). Built from the
-- Blender rope pieces through RopeMesh.
--
--   LeadRopes.start()   once, from the chase Controller
--
-- One rope at every moment. During this player's own chase the Controller
-- draws the lasso and the lead rope here waits:
--   LeadRopes.hold(animal)             the chase rope is out: draw no lead rope
--   LeadRopes.handover(animal, lasso)  the chase is over and the catch may go
--       on the lasso: keep stepping the chase rope until the server's lead
--       rope tag arrives, then swap them in the same frame
--   LeadRopes.drop(animal)             no lead after all (failed, claimed at
--       once, left): the chase rope goes and the hold ends
-- Onlookers' chase ropes (Watch) stop the frame the tag arrives; the server
-- takes LassoBy off in the same step it adds the tag (LeadService).

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Lasso = require(script.Parent.Lasso)
local RopeMesh = require(script.Parent.RopeMesh)

local LeadRopes = {}

local TAG = "FV_Lassoed"
local MAX_DRAW_DISTANCE = 220 -- studs from the camera
local LEAD_GAP = 3.5 -- studs from the leader to the animal's nose at rest
local HAND_HEIGHT = 3
local ROPE_HALF = 0.1 -- half the lead rope's thickness (RopeMesh THICK)

type Drawn = {
	animal: Model,
	folder: Folder,
	line: RopeMesh.Rope,
	loop: RopeMesh.Loop,
	neck: () -> (Vector3, Vector3, Vector3?),
	radius: number,
	wide: number, -- the neck's width over its height where the loop sits
	slack: number, -- the rope's length at rest
	shown: boolean,
}

local drawn: { [Model]: Drawn } = {}
local started = false

local HANDOVER_WAIT = 15 -- seconds a handed-over chase rope waits for the tag
type Held = { lasso: Lasso.Lasso?, waitUntil: number }
local held: { [Model]: Held } = {}

local function endHold(animal: Model)
	local h = held[animal]
	if h then
		held[animal] = nil
		local l = h.lasso
		if l then
			pcall(function()
				l:destroy()
			end)
		end
	end
end

function LeadRopes.hold(animal: Model)
	endHold(animal)
	held[animal] = { lasso = nil, waitUntil = math.huge }
end

function LeadRopes.handover(animal: Model, lasso: Lasso.Lasso)
	local h = held[animal]
	if h and h.lasso and h.lasso ~= lasso then
		pcall(h.lasso.destroy, h.lasso)
	end
	held[animal] = { lasso = lasso, waitUntil = os.clock() + HANDOVER_WAIT }
end

function LeadRopes.drop(animal: Model)
	endHold(animal)
end

-- How many ropes this client shows for `animal` right now (tests, debugging).
function LeadRopes.ropesFor(animal: Model): number
	local n = 0
	local h = held[animal]
	if h and h.lasso then
		n += 1
	end
	local d = drawn[animal]
	if d and not h and d.shown then
		n += 1
	end
	return n
end

local function add(inst: Instance)
	if drawn[inst :: any] or not inst:IsA("Model") then
		return
	end
	local animal = inst :: Model
	local folder = Instance.new("Folder")
	folder.Name = "LeadRope"
	folder.Parent = workspace
	-- The lasso its leader owns.
	local id = animal:GetAttribute("LedBy")
	local tier = RopeMesh.tierOf(if type(id) == "number" then Players:GetPlayerByUserId(id) else nil)
	local neck, radius, wide = Lasso.neckOf(animal)
	local size = animal:GetExtentsSize()
	-- From the hand of a leader just ahead of the nose to the neck, however high
	-- it is: a tall animal needs more rope to hang slack.
	local at = animal:GetPivot():PointToObjectSpace((neck()))
	local ahead = math.max(size.X, size.Z) / 2 + LEAD_GAP + at.Z
	local reach = math.sqrt(ahead * ahead + (at.Y - HAND_HEIGHT) ^ 2)
	drawn[animal] = {
		animal = animal,
		folder = folder,
		line = RopeMesh.rope(folder, tier),
		loop = RopeMesh.loop(folder, tier),
		neck = neck,
		radius = radius,
		wide = wide,
		slack = math.max(math.max(size.X, size.Z) / 2 + 4, reach + 1),
		shown = false,
	}
	-- Hidden until step() places it (this frame, or after a chase rope's hold).
	drawn[animal].line:setVisible(false)
	drawn[animal].loop:setVisible(false)
	if wide < 0.9 then
		drawn[animal].loop:setRingOnly(true) -- an oval: the mesh only scales round
	end
end

local function remove(inst: Instance)
	local d = drawn[inst :: any]
	if d then
		drawn[inst :: any] = nil
		d.line:destroy()
		d.loop:destroy()
		d.folder:Destroy()
	end
end

local function step(dt: number)
	-- Handed-over chase ropes: until the lead rope's tag arrives.
	local now = os.clock()
	for animal, h in held do
		local l = h.lasso
		if not l then
			continue -- the chase is still on
		end
		if drawn[animal] or not animal.Parent or now > h.waitUntil then
			endHold(animal) -- the lead rope below takes over this frame
		else
			local ok = pcall(l.update, l, dt)
			if not ok then
				endHold(animal)
			end
		end
	end
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for animal, d in drawn do
		if held[animal] then
			d.line:setVisible(false)
			d.loop:setVisible(false)
			d.shown = false
			continue
		end
		local id = animal:GetAttribute("LedBy")
		local leader = if type(id) == "number" then Players:GetPlayerByUserId(id) else nil
		local char = leader and leader.Character
		local hp = char and Lasso.handOf(char)()
		local neckPos, axis, neckUp = d.neck()
		if not hp or (neckPos - camPos).Magnitude > MAX_DRAW_DISTANCE or not animal.Parent then
			d.line:setVisible(false)
			d.loop:setVisible(false)
			d.shown = false
			continue
		end
		d.line:setVisible(true)
		d.loop:setVisible(true)
		d.shown = true
		-- Out by half the rope (RopeMesh's 0.2), so its inside lies on the neck.
		local tip = d.loop:place(neckPos, axis, hp, d.radius + ROPE_HALF, d.radius * d.wide + ROPE_HALF, neckUp)
		local dist = (tip - hp).Magnitude
		-- Slack rope hangs; a taut one is nearly straight.
		local sag = math.clamp((d.slack - dist) * 0.45, 0.08, 2.2)
		d.line:setPath(RopeMesh.sag(hp, tip, sag, 14))
	end
end

function LeadRopes.start()
	if started then
		return
	end
	started = true
	for _, inst in CollectionService:GetTagged(TAG) do
		add(inst)
	end
	CollectionService:GetInstanceAddedSignal(TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(TAG):Connect(remove)
	RunService.RenderStepped:Connect(function(dt: number)
		if next(drawn) ~= nil or next(held) ~= nil then
			local ok, err = pcall(step, dt)
			if not ok then
				warn("[Farmerville] lasso rope:", err)
			end
		end
	end)
end

return LeadRopes
