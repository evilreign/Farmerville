--!strict
-- The boots from Dusty's stall, on a player's feet.
--   WornBoots.dress(character, tier)   swaps whatever boots it wore; tier 1 (Worn Sneakers)
--                                      is the avatar's own shoes
-- The foot of a boot is welded to the foot and its shaft to the lower leg, so ankles bend.
-- The player's own feet and lower legs are hidden meanwhile: a boot shaped round a square
-- Roblox foot looks like a box. The meshes are Gear_Worn_<tier> (assets/blender/worn_gear.py),
-- stretched to the player's legs. Until they are imported, simple boots are built from parts.
-- Works for R15 and R6, where a plain block stands in for the thigh.

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Gear = require(script.Parent.Gear)
local Shapes = require(script.Parent.WornShapes)

local WornBoots = {}

WornBoots.NAME = "WornBoots"

-- On a leg that a boot hides: its transparency before that.
local HIDDEN = "BootsHid"
-- The meshes point their toes to +Z, a character looks along -Z.
local TURN = CFrame.Angles(0, math.pi, 0)

-- Where one piece goes: the part it is welded to, the middle of the bottom of the foot or
-- lower leg it replaces (in that part's space) and the size of that foot or lower leg.
type Place = { part: BasePart, bottom: Vector3, size: Vector3 }

local function place(part: BasePart, from: number, height: number): Place
	return { part = part, bottom = Vector3.new(0, from - part.Size.Y / 2, 0), size = Vector3.new(part.Size.X, height, part.Size.Z) }
end

-- By mesh name. Empty while the legs aren't there yet.
local function places(character: Model): { [string]: Place }
	local out: { [string]: Place } = {}
	for _, side in { "Left", "Right" } do
		local letter = string.sub(side, 1, 1)
		local foot, leg = character:FindFirstChild(side .. "Foot"), character:FindFirstChild(side .. "LowerLeg")
		local whole = character:FindFirstChild(side .. " Leg") -- R6
		if foot and leg and foot:IsA("BasePart") and leg:IsA("BasePart") then
			out["Foot" .. letter] = place(foot, 0, foot.Size.Y)
			out["Shaft" .. letter] = place(leg, 0, leg.Size.Y)
		elseif whole and whole:IsA("BasePart") then
			local k = whole.Size.Y / 2
			out["Foot" .. letter] = place(whole, 0, Shapes.FOOT.Y * k)
			out["Shaft" .. letter] = place(whole, Shapes.LEG_FROM * k, Shapes.LEG.Y * k)
		end
	end
	return out
end

-- How much a mesh is stretched to stand in for a foot or lower leg of `size`.
local function stretch(isFoot: boolean, size: Vector3): Vector3
	if not isFoot then
		return Vector3.new(size.X, size.Y / Shapes.LEG.Y, size.Z)
	end
	-- A boot is taller than a block foot, so a thick foot doesn't need all of it.
	local tall = if size.Y <= Shapes.FOOT.Y then size.Y / Shapes.FOOT.Y else math.max(1, size.Y / 0.45)
	return Vector3.new(size.X, tall, size.Z)
end

local function attach(piece: BasePart, to: BasePart, offset: CFrame, parent: Instance)
	piece.Anchored = false
	piece.Massless = true
	piece.CanCollide = false
	piece.CanTouch = false
	piece.CanQuery = false
	piece.CFrame = to.CFrame * offset
	local weld = Instance.new("Weld")
	weld.Part0 = to
	weld.Part1 = piece
	weld.C0 = offset
	weld.Parent = piece
	piece.Parent = parent
end

-- The avatar's own 3D shoes would stick out of the boots.
local function showShoes(character: Model, on: boolean)
	for _, item in character:GetChildren() do
		if item:IsA("Accessory") and (item.AccessoryType == Enum.AccessoryType.LeftShoe or item.AccessoryType == Enum.AccessoryType.RightShoe) then
			local handle = item:FindFirstChild("Handle")
			if handle and handle:IsA("BasePart") then
				handle.Transparency = if on then 0 else 1
			end
		end
	end
end

local function showLegs(character: Model)
	for _, part in character:GetChildren() do
		local before: any = part:GetAttribute(HIDDEN)
		if before and part:IsA("BasePart") then
			part.Transparency = before
			part:SetAttribute(HIDDEN, nil)
		end
	end
end

local function hideLeg(part: BasePart, model: Model)
	if part:GetAttribute(HIDDEN) then
		return
	end
	part:SetAttribute(HIDDEN, part.Transparency)
	if string.sub(part.Name, -4) == " Leg" then
		-- R6 has one part for the whole leg: put its upper half back.
		local size = Vector3.new(part.Size.X, part.Size.Y / 2, part.Size.Z)
		local thigh = Build.part({ Name = "Thigh", Size = size, Color = part.Color, Transparency = part.Transparency })
		attach(thigh, part, CFrame.new(0, part.Size.Y / 4, 0), model)
	end
	part.Transparency = 1
end

function WornBoots.dress(character: Model, tier: number)
	local old = character:FindFirstChild(WornBoots.NAME)
	if old then
		old:Destroy()
	end
	showLegs(character)
	local shapes = Shapes.BOOTS[tier]
	local on: { [string]: Place } = if shapes then places(character) else {}
	showShoes(character, next(on) == nil)
	if not shapes or next(on) == nil then
		return
	end
	local model = Instance.new("Model")
	model.Name = WornBoots.NAME
	local template = Assets.get("Gear", "Gear_Worn_" .. tier)
	for name, spot in on do
		hideLeg(spot.part, model)
		local box = shapes[name]
		local isFoot = string.sub(name, 1, 4) == "Foot"
		local grow = stretch(isFoot, spot.size)
		local middle = Vector3.new(box[1], box[2] - (if isFoot then 0 else Shapes.LEG_FROM), box[3]) * grow
		local size = Vector3.new(box[4], box[5], box[6]) * grow
		local offset = CFrame.new(spot.bottom) * TURN * CFrame.new(middle)
		local mesh = template and template:FindFirstChild(name)
		if mesh and mesh:IsA("BasePart") then
			-- The importer can leave a mesh turned (Assets.splitPacks).
			local turn = mesh.CFrame.Rotation
			local own = turn:VectorToObjectSpace(size)
			local piece = mesh:Clone()
			piece.Name = "Boot"
			piece.Size = Vector3.new(math.abs(own.X), math.abs(own.Y), math.abs(own.Z))
			attach(piece, spot.part, offset * turn, model)
		else
			attach(Build.part({ Name = "Boot", Size = size, Color = Gear.COLORS.boots[tier] }), spot.part, offset, model)
		end
	end
	model.Parent = character
end

return WornBoots
