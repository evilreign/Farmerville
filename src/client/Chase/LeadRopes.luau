--!strict
-- Draws the lasso rope for every animal being led back (any player's): from
-- the leader's right hand to a noose round the animal's neck, hanging slack
-- when the animal is close and pulling straighter as it falls behind. The
-- server tags the animal FV_Lassoed and sets LedBy = the leader's UserId
-- (LeadService, or LeashService for a farm animal on a walk). Built from the
-- Blender rope pieces through RopeMesh.
--
--   LeadRopes.start()   once, from the chase Controller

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

type Drawn = {
	animal: Model,
	folder: Folder,
	line: RopeMesh.Rope,
	loop: RopeMesh.Loop,
	neck: () -> (Vector3, Vector3, Vector3?),
	radius: number,
	wide: number, -- the neck's width over its height where the loop sits
	slack: number, -- the rope's length at rest
}

local drawn: { [Model]: Drawn } = {}
local started = false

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
	}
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

local function step()
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for animal, d in drawn do
		local id = animal:GetAttribute("LedBy")
		local leader = if type(id) == "number" then Players:GetPlayerByUserId(id) else nil
		local char = leader and leader.Character
		local hp = char and Lasso.handOf(char)()
		local neckPos, axis, neckUp = d.neck()
		if not hp or (neckPos - camPos).Magnitude > MAX_DRAW_DISTANCE or not animal.Parent then
			d.line:setVisible(false)
			d.loop:setVisible(false)
			continue
		end
		d.line:setVisible(true)
		d.loop:setVisible(true)
		local tip = d.loop:place(neckPos, axis, hp, d.radius, d.radius * d.wide, neckUp)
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
	RunService.RenderStepped:Connect(function()
		if next(drawn) ~= nil then
			local ok, err = pcall(step)
			if not ok then
				warn("[Farmerville] lasso rope:", err)
			end
		end
	end)
end

return LeadRopes
