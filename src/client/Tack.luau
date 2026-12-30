--!strict
-- The saddle under everybody who rides an animal, and the reins in their hands. Only pictures:
-- every client draws them itself for the riders it sees, and nothing hangs from them.
--
--   Tack.start()   once
--
-- A saddle is a mesh made for the back of that kind of animal (Shared/Saddles.luau). It is put
-- where the bones under it are, every frame, so it goes along with the back in every gait. The
-- rider's own clips follow the same back (Riding.luau).
--
-- The reins are the lasso's: a loop round the neck where a noose lies (Lasso.neckOf), and a line
-- from either side of it to the rider's hands, over the front of the saddle and past its horn.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local SaddleShapes = require(Shared:WaitForChild("Config"):WaitForChild("SaddleShapes"))
local Saddles = require(Shared:WaitForChild("Saddles"))

local Lasso = require(script.Parent.Chase.Lasso)
local Riding = require(script.Parent.Riding)
local RopeMesh = require(script.Parent.Chase.RopeMesh)
local restWorld = require(script.Parent.Chase.BoneRest)

local Tack = {}

local SADDLE_REACH = 200 -- studs from the camera, and more for a giant
local REIN_REACH = 90
local LEATHER = 4 -- the lasso of brown leather (RopeMesh)
local THICK, THICKEST = 0.09, 0.16 -- of the reins; a giant's are a little thicker
local APART = math.rad(55) -- where they leave the loop: so far to either side of what faces the rider
local SLACK = 0.05 -- of their length that they hang down
local POINTS = 14
local CLEAR = 0.08 -- studs over the saddle

type Hold = { bone: Bone, weight: number, rest: CFrame } -- rest: the animal's pivot, seen from the bone at rest
type Worn = {
	model: Model,
	character: Model,
	scale: number,
	folder: Folder,
	shape: SaddleShapes.Shape,
	part: MeshPart?,
	holds: { Hold },
	offset: CFrame, -- the mesh, from the animal's pivot at rest
	neck: () -> (Vector3, Vector3, Vector3?),
	radius: number,
	wide: number,
	loop: RopeMesh.Loop,
	lines: { RopeMesh.Rope }, -- left, right
	reins: boolean, -- shown
}

local worn: { [Player]: Worn } = {}

-- Where the animal's pivot would be if it moved with the bones under the saddle. `at`: the point of the
-- back that the bones carry, from the pivot.
function Tack.ride(moves: { { cf: CFrame, weight: number } }, at: Vector3): CFrame
	local turn, point, total = CFrame.identity, Vector3.zero, 0
	for _, move in moves do
		total += move.weight
		turn = if total == move.weight then move.cf.Rotation else turn:Lerp(move.cf.Rotation, move.weight / total)
		point += move.cf * at * move.weight
	end
	return turn + (point / total - turn * at)
end

-- The point of the loop so far round to one side (-1 left, 1 right) from what faces `toward`.
function Tack.ring(centre: Vector3, axis: Vector3, toward: Vector3, right: Vector3, radius: number, minor: number, major: Vector3?, side: number): Vector3
	local n = axis.Unit
	local fwd = toward - centre
	fwd -= n * fwd:Dot(n)
	fwd = if fwd.Magnitude > 1e-3 then fwd.Unit else n:Cross(right).Unit
	local across = n:Cross(fwd)
	if across:Dot(right) < 0 then
		across = -across
	end
	local way = fwd * math.cos(APART) + across * (math.sin(APART) * side)
	if major and minor < radius then
		local u = major - n * major:Dot(n)
		if u.Magnitude > 1e-3 then
			u = u.Unit
			local a, b = way:Dot(u) / radius, way:Dot(n:Cross(u)) / minor
			return centre + way / math.sqrt(a * a + b * b)
		end
	end
	return centre + way * radius
end

-- A rein from the loop to a hand. `saddle`: where the animal's pivot is for the saddle (Tack.ride).
function Tack.rein(from: Vector3, hand: Vector3, saddle: CFrame, shape: SaddleShapes.Shape, scale: number, side: number): { Vector3 }
	local points = RopeMesh.sag(from, hand, (hand - from).Magnitude * SLACK, POINTS)
	local hornZ, hornWide, hornTop = shape.horn[1], shape.horn[2], shape.horn[3]
	for i = 2, #points - 1 do
		local p = saddle:PointToObjectSpace(points[i]) / scale
		local spine = Saddles.top(shape, p.Z)
		if not spine then
			continue
		end
		-- Over the leather. The nearer to its side, the lower that is.
		local half = shape.size.X / 2
		local top = spine - 0.5 * p.X * p.X / half + CLEAR / scale
		local x = p.X
		if math.abs(p.Z - hornZ) < hornWide and p.Y < hornTop then
			x = side * math.max(side * x, hornWide)
		end
		if p.Y < top or x ~= p.X then
			points[i] = saddle * (Vector3.new(x, math.max(p.Y, top), p.Z) * scale)
		end
	end
	return points
end

local function handOf(character: Model, side: string): Vector3?
	local hand = character:FindFirstChild(side .. "Hand") or character:FindFirstChild(side .. " Arm")
	return if hand and hand:IsA("BasePart") then hand.Position else nil
end

local function variantOf(model: Model): string
	return tostring(model:GetAttribute("Variant") or model.Name)
end

local function putAway(player: Player)
	local w = worn[player]
	if w then
		worn[player] = nil
		w.loop:destroy()
		for _, line in w.lines do
			line:destroy()
		end
		w.folder:Destroy()
	end
end

local function putOn(player: Player, model: Model, character: Model): Worn?
	local variant = variantOf(model)
	local shape = Saddles.shape(variant)
	if not shape then
		return nil
	end
	local bones: { [string]: Bone } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") then
			bones[d.Name] = bones[d.Name] or d
		end
	end
	local pivot = model:GetPivot()
	local holds: { Hold } = {}
	for _, one in shape.bones do
		local bone = bones[one[1]]
		if not bone then
			return nil -- still streaming in
		end
		table.insert(holds, { bone = bone, weight = one[2], rest = restWorld(bone):ToObjectSpace(pivot) })
	end
	local scale = Animals.modelScale(model)
	local folder = Instance.new("Folder")
	folder.Name = "Tack"
	folder.Parent = workspace

	local template = Saddles.template(variant)
	local part: MeshPart? = nil
	local offset = CFrame.identity
	if template then
		-- How the importer left it turned; its front is at +Z then, and an animal's at -Z.
		local turn = template.CFrame.Rotation
		local size = turn:VectorToObjectSpace(shape.size * scale)
		local p = template:Clone()
		p.Name = "Saddle"
		p.Size = Vector3.new(math.abs(size.X), math.abs(size.Y), math.abs(size.Z))
		p.Anchored = true
		p.CanCollide = false
		p.CanTouch = false
		p.CanQuery = false
		p.CastShadow = true
		offset = CFrame.new(shape.middle * scale) * CFrame.Angles(0, math.pi, 0) * turn
		p.CFrame = pivot * offset
		p.Parent = folder
		part = p
	end

	local neck, radius, wide = Lasso.neckOf(model)
	local thick = math.clamp(THICK * (0.7 + 0.3 * radius), THICK * 0.7, THICKEST)
	local loop = RopeMesh.loop(folder, LEATHER)
	loop:setRingOnly(true)
	loop:setThickness(thick)
	loop:setVisible(false)
	local lines = { RopeMesh.rope(folder, LEATHER), RopeMesh.rope(folder, LEATHER) }
	for _, line in lines do
		line:setThickness(thick)
		line:setVisible(false)
	end
	local w: Worn = {
		model = model,
		character = character,
		scale = scale,
		folder = folder,
		shape = shape,
		part = part,
		holds = holds,
		offset = offset,
		neck = neck,
		radius = radius + thick / 2,
		wide = wide,
		loop = loop,
		lines = lines,
		reins = false,
	}
	worn[player] = w
	return w
end

local function show(w: Worn, away: number)
	local moves = {}
	for i, hold in w.holds do
		moves[i] = { cf = hold.bone.TransformedWorldCFrame * hold.rest, weight = hold.weight }
	end
	local saddle = Tack.ride(moves, w.shape.anchor * w.scale)
	if w.part then
		w.part.CFrame = saddle * w.offset
	end
	local left, right = handOf(w.character, "Left"), handOf(w.character, "Right")
	local reins = left ~= nil and right ~= nil and away < REIN_REACH + w.scale * 10
	if reins ~= w.reins then
		w.reins = reins
		w.loop:setVisible(reins)
		for _, line in w.lines do
			line:setVisible(reins)
		end
	end
	if not reins or not left or not right then
		return
	end
	local centre, axis, up = w.neck()
	local toward = (left + right) / 2
	local minor = w.radius * w.wide
	w.loop:place(centre, axis, toward, w.radius, minor, up)
	local aside = saddle.RightVector
	for i, hand in { left, right } do
		local side = if i == 1 then -1 else 1
		local from = Tack.ring(centre, axis, toward, aside, w.radius, minor, up, side)
		w.lines[i]:setPath(Tack.rein(from, hand, saddle, w.shape, w.scale, side))
	end
end

local function step()
	local camera = workspace.CurrentCamera
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local model = if character then Riding.riddenBy(player) else nil
		local away = if model and camera then (model:GetPivot().Position - camera.CFrame.Position).Magnitude else math.huge
		local w = worn[player]
		if w and (w.model ~= model or w.character ~= character or not w.holds[1].bone:IsDescendantOf(workspace) or w.scale ~= Animals.modelScale(w.model)) then
			putAway(player)
			w = nil :: any
		end
		if not model or not character or away > SADDLE_REACH + Animals.modelScale(model) * 20 then
			putAway(player)
			continue
		end
		w = w or putOn(player, model, character) :: any
		if w then
			show(w, away)
		end
	end
end

function Tack.start()
	Players.PlayerRemoving:Connect(putAway)
	-- After the animations of the last frame, right before the picture: as LeadRopes does.
	RunService.RenderStepped:Connect(function()
		local ok, err = pcall(step)
		if not ok then
			warn("[Farmerville] saddles:", err)
		end
	end)
end

return Tack
