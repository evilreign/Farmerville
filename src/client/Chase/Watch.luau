--!strict
-- Other players' chases, as this client sees them: the lasso. The chaser's
-- client streams its animal to the server (ChaseService.onSync), which moves
-- the animal for everyone and sets on it:
--   LassoBy     the chaser's UserId while the lasso is out
--   LassoState  "swing" | "throw" | "tight"
-- Here each such animal gets the same Lasso the chaser sees, in the chaser's
-- hand (their Chase_Lasso clip replicates), stepped through the same states.
--   Watch.start()
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Animals = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Animals"))
local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)
local Lasso = require(script.Parent.Lasso)
local RopeMesh = require(script.Parent.RopeMesh)

local Watch = {}

local WILD_TAG = "FV_WildAnimal" -- ChaseService.TAG
local LEAD_TAG = "FV_Lassoed" -- LeadService.ROPE_TAG: the lead rope is on
local SCAN_EVERY = 0.25

type Watched = { lasso: Lasso.Lasso, state: string, character: Model }

local watched: { [Model]: Watched } = {}
local folder: Folder? = nil
local preloaded: { [Model]: boolean } = setmetatable({}, { __mode = "k" }) :: any

local function stopWatching(animal: Model)
	local w = watched[animal]
	if w then
		watched[animal] = nil
		pcall(function()
			w.lasso:destroy()
		end)
	end
end

-- Steps a lasso to `state` the way the chaser's clip markers do.
local function advance(w: Watched, state: string)
	if w.state == state then
		return
	end
	local order = { none = 0, swing = 1, throw = 2, tight = 3 }
	local from, to = order[w.state] or 0, order[state] or 0
	if to >= 1 and from < 1 then
		w.lasso:swing()
	end
	if to >= 2 and from < 2 then
		w.lasso:throw()
	end
	if to >= 3 and from < 3 then
		w.lasso:tight()
	end
	w.state = state
end

local function scan()
	local me = Players.LocalPlayer
	local seen: { [Model]: boolean } = {}
	for _, tag in { WILD_TAG, Animals.TAG } do
		for _, inst in CollectionService:GetTagged(tag) do
			if inst:IsA("Model") and not seen[inst] then
				seen[inst] = true
				local animal = inst :: Model
				-- Someone else's chase: fetch the clips it will play.
				if animal:GetAttribute("ChasedBy") ~= nil and not preloaded[animal] then
					preloaded[animal] = true
					pcall(AnimalAnimator.preload, animal, { "Startle", "Flee", "Struggle", "Exhausted" })
				end
				local by = animal:GetAttribute("LassoBy")
				local state = animal:GetAttribute("LassoState")
				local chaser = if type(by) == "number" then Players:GetPlayerByUserId(by) else nil
				local character = chaser and chaser.Character
				if chaser and chaser ~= me and character and type(state) == "string" and animal:IsDescendantOf(workspace) and not animal:HasTag(LEAD_TAG) then
					local w = watched[animal]
					if w and w.character ~= character then
						stopWatching(animal)
						w = nil
					end
					if not w then
						local f = folder
						if not f then
							local made = Instance.new("Folder")
							made.Name = "ChaseWatch"
							made.Parent = workspace
							f = made
							folder = made
						end
						local ok, l = pcall(Lasso.new, character, animal, f :: Folder, RopeMesh.tierOf(chaser))
						if ok and l then
							w = { lasso = l, state = "none", character = character }
							watched[animal] = w
						end
					end
					if w then
						advance(w, state)
					end
				end
			end
		end
	end
	for animal, w in watched do
		local by = animal:GetAttribute("LassoBy")
		if not animal.Parent or not w.character.Parent or type(by) ~= "number" or animal:GetAttribute("LassoState") == nil then
			stopWatching(animal)
		end
	end
end

local started = false
function Watch.start()
	if started then
		return
	end
	started = true
	local sinceScan = SCAN_EVERY
	RunService.RenderStepped:Connect(function(dt: number)
		sinceScan += dt
		if sinceScan >= SCAN_EVERY then
			sinceScan = 0
			local ok, err = pcall(scan)
			if not ok then
				warn("[Farmerville] chase watch: " .. tostring(err))
			end
		end
		for animal, w in watched do
			-- The lead rope (LeadRopes) takes over the frame its tag arrives.
			if animal:HasTag(LEAD_TAG) then
				stopWatching(animal)
				continue
			end
			local ok = pcall(function()
				w.lasso:update(dt)
			end)
			if not ok then
				stopWatching(animal)
			end
		end
	end)
end

return Watch
