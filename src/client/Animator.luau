-- Client-side animation of tagged sub-models (docs/ART_STYLE.md):
--   FV_Spin: attributes SpinAxis (Vector3, sub-model local space), SpinSpeed (deg/s)
--   FV_Bob:  attributes BobHeight (studs), BobPeriod (seconds)
-- The sub-model's pivot is the rotation centre. Each animated sub-model is
-- positioned relative to its anchor: the nearest ancestor Model with a
-- PrimaryPart (the placed item), so it follows the item when the server
-- moves it. If there is no such ancestor, its initial pivot is the anchor.
--
-- Robustness: every part's offset from the sub-model's base pivot is recorded
-- when first seen, and parts are written with workspace:BulkMoveTo each frame
-- from anchorCF * offset * animation. Nothing depends on the previous frame's
-- (locally modified) state, so server moves, streaming in/out and respawns
-- can never make an animated part drift. A rigid move of the item does not
-- change the offset between the item's pivot and the sub-model, so the
-- recorded offset stays correct after the server moves an item.
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")

local Animator = {}

local TAGS = { "FV_Spin", "FV_Bob" }
local MAX_DISTANCE = 250

type Entry = {
	sub: PVInstance,
	anchor: Model?,
	anchorRetryAt: number,
	staticAnchor: CFrame, -- used when there is no anchor model
	offset: CFrame, -- anchorCF:ToObjectSpace(base pivot)
	parts: { BasePart },
	partOffsets: { [BasePart]: CFrame },
	recorded: boolean,
	parent: Entry?,
	offsetFromParent: CFrame?,
	depth: number,
	phase: number,
	currentCF: CFrame?,
	dirty: boolean,
	conns: { RBXScriptConnection },
}

local entries: { [Instance]: Entry } = {}
local buildSpaceOffset: (Model?, Instance) -> CFrame?
local ordered: { Entry } = {}
local orderDirty = false
local started = false

local function isTagged(inst: Instance): boolean
	for _, tag in TAGS do
		if inst:HasTag(tag) then
			return true
		end
	end
	return false
end

local function findAnchor(sub: Instance): Model?
	local current = sub.Parent
	while current and current ~= workspace and current ~= game do
		if current:IsA("Model") and current.PrimaryPart then
			return current
		end
		current = current.Parent
	end
	return nil
end

local function depthOf(inst: Instance): number
	local d = 0
	local current = inst.Parent
	while current do
		d += 1
		current = current.Parent
	end
	return d
end

-- Parts that belong to this sub-model and not to a nested animated sub-model.
local function collectParts(sub: Instance): { BasePart }
	local parts = {}
	local function visit(node: Instance)
		for _, child in node:GetChildren() do
			if child:IsA("BasePart") then
				if not isTagged(child) or child == sub then
					table.insert(parts, child)
					visit(child)
				end
			elseif isTagged(child) then
				-- nested animated sub-model: it animates its own parts
			else
				visit(child)
			end
		end
	end
	if sub:IsA("BasePart") then
		table.insert(parts, sub)
	end
	visit(sub)
	return parts
end

local function anchorCFrame(entry: Entry): CFrame?
	local anchor = entry.anchor
	if anchor then
		if not anchor.Parent or not anchor.PrimaryPart then
			return nil
		end
		return anchor:GetPivot()
	end
	return entry.staticAnchor
end

-- For catalog items the rotation centre is taken from a locally built copy of
-- the same item (builders are deterministic), so it never depends on how a
-- nested model's WorldPivot replicated after the server moved the item.
local Shared = game:GetService("ReplicatedStorage"):FindFirstChild("Shared")
local modelsModule: any = nil
local buildCache: { [string]: Model | false } = {}

local function referenceModel(anchor: Model): Model?
	local key: string
	local itemId = anchor:GetAttribute("ItemId")
	local barnTier = anchor:GetAttribute("BarnTier")
	local fenceLength = anchor:GetAttribute("FenceLength")
	if type(itemId) == "string" then
		key = itemId .. (if type(fenceLength) == "number" then "|" .. fenceLength else "")
	elseif type(barnTier) == "number" then
		key = "barn|" .. barnTier
	else
		return nil
	end
	local cached = buildCache[key]
	if cached ~= nil then
		return if cached then cached else nil
	end
	if not modelsModule then
		local ok, m = pcall(function()
			local shared = Shared or game:GetService("ReplicatedStorage"):WaitForChild("Shared")
			return require(shared:FindFirstChild("Models") or shared:WaitForChild("Models"))
		end)
		modelsModule = if ok then m else false
	end
	local model: Model? = nil
	if modelsModule then
		local ok, built = pcall(function()
			if type(itemId) == "string" then
				if type(fenceLength) == "number" then
					return modelsModule.buildFence(itemId, fenceLength)
				end
				return modelsModule.build(itemId)
			end
			return modelsModule.buildBarn(barnTier)
		end)
		if ok then
			model = built
		end
	end
	buildCache[key] = model or false
	return model
end

buildSpaceOffset = function(anchor: Model?, sub: Instance): CFrame?
	if not anchor then
		return nil
	end
	-- path of names from the anchor down to the sub-model
	local path = {}
	local current: Instance? = sub
	while current and current ~= anchor do
		table.insert(path, 1, current.Name)
		current = current.Parent
	end
	if current ~= anchor then
		return nil
	end
	local reference = referenceModel(anchor)
	if not reference then
		return nil
	end
	local node: Instance? = reference
	for _, name in path do
		node = node and node:FindFirstChild(name)
	end
	if not node or not node:IsA("PVInstance") or node.ClassName ~= sub.ClassName then
		return nil
	end
	return reference:GetPivot():ToObjectSpace((node :: PVInstance):GetPivot())
end

-- Records (first time) or refreshes an entry. The base pose is captured only
-- once, from the un-animated pose the server replicated; later refreshes
-- never read the locally animated pose back, so nothing can drift.
local function record(entry: Entry)
	local sub = entry.sub
	entry.dirty = false
	if not entry.recorded then
		entry.recorded = true
		entry.anchor = findAnchor(sub)
		local base = sub:GetPivot()
		entry.staticAnchor = if entry.anchor then CFrame.new() else base
		local anchorCF = anchorCFrame(entry) or CFrame.new()
		entry.offset = buildSpaceOffset(entry.anchor, sub) or anchorCF:ToObjectSpace(base)
	elseif not entry.anchor then
		-- the item's PrimaryPart may have streamed in after the sub-model
		local anchor = findAnchor(sub)
		if anchor and anchor.PrimaryPart then
			local baseWorld = entry.staticAnchor * entry.offset
			entry.anchor = anchor
			entry.offset = anchor:GetPivot():ToObjectSpace(baseWorld)
		end
	end
	-- the current un-animated world pivot, for parts we have not seen yet
	local anchorCF = anchorCFrame(entry)
	local baseNow = if anchorCF then anchorCF * entry.offset else sub:GetPivot()
	entry.parts = collectParts(sub)
	local offsets = entry.partOffsets
	for _, part in entry.parts do
		if not offsets[part] then
			offsets[part] = baseNow:ToObjectSpace(part.CFrame)
		end
	end
	for part in offsets do
		if not part.Parent or not part:IsDescendantOf(sub) and part ~= sub then
			offsets[part] = nil
		end
	end
	local parent = entry.parent
	if parent and parent.recorded and parent.anchor == entry.anchor then
		entry.offsetFromParent = parent.offset:ToObjectSpace(entry.offset)
	else
		entry.parent = nil
		entry.offsetFromParent = nil
	end
end

local function findParentEntry(entry: Entry): Entry?
	local current = entry.sub.Parent
	while current and current ~= entry.anchor and current ~= workspace do
		local e = entries[current]
		if e then
			return e
		end
		current = current.Parent
	end
	return nil
end

local function unregister(inst: Instance)
	local entry = entries[inst]
	if not entry then
		return
	end
	-- still tagged with the other tag? keep it
	if inst.Parent and isTagged(inst) then
		return
	end
	entries[inst] = nil
	for _, c in entry.conns do
		c:Disconnect()
	end
	orderDirty = true
	-- children that pointed at it need re-linking
	for _, e in entries do
		if e.parent == entry then
			e.parent = nil
			e.dirty = true
		end
	end
end

local function register(inst: Instance)
	if entries[inst] or not inst:IsA("PVInstance") then
		return
	end
	if not inst:IsDescendantOf(workspace) then
		return
	end
	local pos = (inst :: PVInstance):GetPivot().Position
	local entry: Entry = {
		sub = inst :: PVInstance,
		anchor = nil,
		anchorRetryAt = 0,
		staticAnchor = CFrame.new(),
		offset = CFrame.new(),
		parts = {},
		partOffsets = {},
		recorded = false,
		parent = nil,
		offsetFromParent = nil,
		depth = depthOf(inst),
		phase = ((pos.X * 0.173 + pos.Z * 0.311) % 1) * math.pi * 2,
		currentCF = nil,
		dirty = true,
		conns = {},
	}
	entries[inst] = entry
	orderDirty = true
	-- parts streaming in or out of the sub-model
	table.insert(entry.conns, inst.DescendantAdded:Connect(function(d)
		if d:IsA("BasePart") then
			entry.dirty = true
		end
	end))
	table.insert(entry.conns, inst.DescendantRemoving:Connect(function(d)
		if d:IsA("BasePart") then
			entry.dirty = true
		end
	end))
	-- every existing entry may need re-linking to a new parent
	for _, e in entries do
		e.dirty = true
	end
end

local function rebuildOrder()
	orderDirty = false
	ordered = {}
	for _, e in entries do
		table.insert(ordered, e)
	end
	table.sort(ordered, function(a, b)
		return a.depth < b.depth
	end)
end

local function animationCFrame(sub: Instance, t: number, phase: number): CFrame
	local cf = CFrame.new()
	if sub:HasTag("FV_Bob") then
		local height = sub:GetAttribute("BobHeight")
		local period = sub:GetAttribute("BobPeriod")
		local h = if type(height) == "number" then height else 0.5
		local p = if type(period) == "number" and period > 0 then period else 3
		cf = CFrame.new(0, math.sin(t * math.pi * 2 / p + phase) * h, 0)
	end
	if sub:HasTag("FV_Spin") then
		local axis = sub:GetAttribute("SpinAxis")
		local speed = sub:GetAttribute("SpinSpeed")
		local a = if typeof(axis) == "Vector3" and axis.Magnitude > 1e-4 then axis.Unit else Vector3.yAxis
		local s = if type(speed) == "number" then speed else 30
		cf = cf * CFrame.fromAxisAngle(a, math.rad((s * t) % 360))
	end
	return cf
end

local movedParts: { BasePart } = {}
local movedCFrames: { CFrame } = {}

local function step()
	if orderDirty then
		rebuildOrder()
	end
	local camera = workspace.CurrentCamera
	local camPos = if camera then camera.CFrame.Position else Vector3.zero
	local t = os.clock()
	local now = t
	table.clear(movedParts)
	table.clear(movedCFrames)
	for _, entry in ordered do
		local sub = entry.sub
		if not sub.Parent then
			continue
		end
		if entry.dirty then
			entry.parent = findParentEntry(entry)
			local ok, err = pcall(record, entry)
			if not ok then
				warn("[Animator] record failed:", err)
				entry.dirty = false
				continue
			end
		end
		-- a sub-model that streamed in before its item's PrimaryPart: look again later
		if not entry.anchor and now >= entry.anchorRetryAt then
			entry.anchorRetryAt = now + 1
			if findAnchor(sub) then
				pcall(record, entry)
			end
		end
		local baseCF: CFrame
		if entry.parent and entry.offsetFromParent then
			local parentCF = entry.parent.currentCF
			if not parentCF then
				entry.currentCF = nil
				continue
			end
			baseCF = parentCF * entry.offsetFromParent
		else
			local anchorCF = anchorCFrame(entry)
			if not anchorCF then
				entry.currentCF = nil
				continue
			end
			baseCF = anchorCF * entry.offset
		end
		if (baseCF.Position - camPos).Magnitude > MAX_DISTANCE then
			entry.currentCF = nil
			continue
		end
		local target = baseCF * animationCFrame(sub, t, entry.phase)
		entry.currentCF = target
		local offsets = entry.partOffsets
		for _, part in entry.parts do
			local offset = offsets[part]
			if offset and part.Parent then
				table.insert(movedParts, part)
				table.insert(movedCFrames, target * offset)
			end
		end
	end
	if #movedParts > 0 then
		local ok = pcall(function()
			workspace:BulkMoveTo(movedParts, movedCFrames, Enum.BulkMoveMode.FireCFrameChanged)
		end)
		if not ok then
			for i, part in movedParts do
				part.CFrame = movedCFrames[i]
			end
		end
	end
end

function Animator.start()
	if started then
		return
	end
	started = true
	for _, tag in TAGS do
		for _, inst in CollectionService:GetTagged(tag) do
			register(inst)
		end
		CollectionService:GetInstanceAddedSignal(tag):Connect(register)
		CollectionService:GetInstanceRemovedSignal(tag):Connect(unregister)
	end
	-- tagged instances outside the workspace (e.g. shop previews) are ignored;
	-- pick them up if they move into the workspace later (e.g. build ghosts)
	workspace.DescendantAdded:Connect(function(d)
		if isTagged(d) and not entries[d] then
			register(d)
		end
	end)
	workspace.DescendantRemoving:Connect(function(d)
		local entry = entries[d]
		if entry then
			entries[d] = nil
			for _, c in entry.conns do
				c:Disconnect()
			end
			orderDirty = true
			for _, e in entries do
				if e.parent == entry then
					e.parent = nil
					e.dirty = true
				end
			end
		end
	end)
	RunService.RenderStepped:Connect(function()
		local ok, err = pcall(step)
		if not ok then
			warn("[Animator] step error:", err)
		end
	end)
end

-- For tests: run one frame manually.
Animator._step = step
Animator._register = register
Animator._entries = entries

return Animator
