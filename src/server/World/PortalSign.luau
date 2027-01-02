--!strict
-- PortalSign.luau
-- The wooden arrows: those that say NEW ANIMALS and point at the world portal, the one
-- that says CHICKEN RUN and points at the start of the race track, and the one that says
-- BUCKING BULLS and points at the bulls' arch. Where they stand is WorldLayout.PORTAL_SIGNS,
-- CHICKEN_RUN_SIGNS and BULL_SIGNS.
--
--   PortalSign.ensure(world?): number   puts up the ones that aren't there yet and takes down the ones
--                                       that are no longer on the list, returns how many it changed
--
-- The models are Prop_PortalSign in assets/Props/FarmPack_PortalSign.glb, made by
-- assets/blender/portal_sign.py, Prop_ChickenRunSign in FarmPack_ChickenRunSign.glb, by
-- chicken_run_sign.py, and Prop_BuckingBullsSign in FarmPack_BuckingBullsSign.glb, by
-- bucking_bulls_sign.py. Until one is imported there are no signs of its kind.
--
-- They go in World.Village.Signposts as PortalSign_<name>, ChickenRunSign_<name> and BuckingBullsSign_<name>. It works on the world as it
-- stands, like PlotSign: no new bake is needed, and a sign that was moved by hand is left
-- alone. So is one that was deleted by hand (MapEdits.luau). A new spot on the list needs sortAssets().

local CollectionService = game:GetService("CollectionService")
local Workspace = game:GetService("Workspace")

local Shared = game:GetService("ReplicatedStorage").Shared
local Assets = require(Shared.Util.Assets)
local TrainingLayout = require(Shared.Config.TrainingLayout)
local WorldLayout = require(Shared.Config.WorldLayout)
local Booth = require(script.Parent.Booth)

local PortalSign = {}

local SINK = 0.08 -- the stones go this far into the grass, which is never quite flat

-- The little portal glows like the big one (World/Portal.luau).
local GLOW = {
	SwirlBack = Color3.fromRGB(14, 44, 140),
	SwirlArms1 = Color3.fromRGB(28, 104, 226),
	SwirlArms2 = Color3.fromRGB(150, 224, 255),
}
local EYES = { Eyes = Color3.fromRGB(255, 253, 248), Pupils = Color3.fromRGB(38, 28, 34) } -- these have no picture either
local SPIN = { SwirlArms1 = 26, SwirlArms2 = 40 } -- degrees per second

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

local function portalAt(world: Instance): Vector3
	for _, portal in CollectionService:GetTagged("FV_WorldPortal") or {} do
		if portal:IsA("Model") and portal:GetAttribute("WorldId") == 0 and portal:IsDescendantOf(world) then
			return portal:GetPivot().Position
		end
	end
	return WorldLayout.PORTAL_CFRAME.Position
end

type Kind = { asset: string, prefix: string, what: string, spots: { { name: string, x: number, z: number } }, target: (world: Instance) -> Vector3 }
local KINDS: { Kind } = {
	{ asset = "Prop_PortalSign", prefix = "PortalSign_", what = "the portal", spots = WorldLayout.PORTAL_SIGNS, target = portalAt },
	{
		asset = "Prop_ChickenRunSign",
		prefix = "ChickenRunSign_",
		what = "the chicken run",
		spots = WorldLayout.CHICKEN_RUN_SIGNS,
		target = function()
			return TrainingLayout.RACE_SIGN_UP.Position
		end,
	},
	{
		asset = "Prop_BuckingBullsSign",
		prefix = "BuckingBullsSign_",
		what = "the bucking bulls",
		spots = WorldLayout.BULL_SIGNS,
		target = function()
			return TrainingLayout.STRENGTH_ARCH.Position
		end,
	},
}

-- A sign with its post on `at`, its arrow pointing at `target`. asset: which one, the portal's if left out.
function PortalSign.spawn(at: Vector3, target: Vector3, parent: Instance?, asset: string?): Model
	local model = Assets.spawn(Assets.get("Props", asset or "Prop_PortalSign") :: Instance, CFrame.new(at), nil, nil)
	local post = model:FindFirstChild("Post", true) :: BasePart
	local arrow = model:FindFirstChild("Arrow", true) :: BasePart
	model.PrimaryPart = post

	-- The arrow sticks out from the post to the side it points to, whichever way the
	-- importer turned the model.
	local now = flat(arrow.CFrame.Position - post.CFrame.Position)
	local want = flat(target - at)
	local turn = math.atan2(-want.Z, want.X) - math.atan2(-now.Z, now.X)
	local middle = CFrame.new(post.CFrame.Position)
	model:PivotTo(middle * CFrame.Angles(0, turn, 0) * middle:Inverse() * model:GetPivot())
	model:PivotTo(model:GetPivot() + flat(at - post.CFrame.Position) - Vector3.new(0, SINK, 0))

	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d:SetAttribute("FV_Styled", true) -- painted already
			d.CanCollide = d == post
			d.CanQuery = d == post -- so that the camera doesn't jump for the arrow
			local glow = GLOW[d.Name]
			if glow then
				d.Material = Enum.Material.Neon
				d.Color = glow
			end
			local eye = EYES[d.Name]
			if eye then
				d.Material = Enum.Material.SmoothPlastic
				d.Color = eye
			end
			d.CastShadow = not glow and not eye and d.Name ~= "Letters"
		end
	end

	local back = model:FindFirstChild("SwirlBack", true) :: BasePart? -- only the portal's sign has one
	local way = want.Unit
	for name, speed in SPIN do
		local arms = model:FindFirstChild(name, true)
		if back and arms then
			local core = CFrame.fromMatrix(back.CFrame.Position, way, Vector3.yAxis, way:Cross(Vector3.yAxis))
			local sub = Instance.new("Model") -- turned by client/Animator
			sub.Name = name
			sub.WorldPivot = core
			sub:SetAttribute("SpinAxis", Vector3.new(0, 0, 1))
			sub:SetAttribute("SpinSpeed", speed)
			sub:AddTag("FV_Spin")
			arms.Parent = sub
			sub.Parent = model
		end
	end
	model:SetAttribute("FV_Object", true)
	model:SetAttribute("FV_NoSnap", true) -- it is on the ground already, by its post
	model.Parent = parent
	return model
end

local function ensureKind(kind: Kind, root: Instance, signs: Instance): number
	local listed = {}
	for _, spot in kind.spots do
		listed[kind.prefix .. spot.name] = true
	end
	local gone = 0
	for _, sign in signs:GetChildren() do
		if sign:GetAttribute("AssetName") == kind.asset and string.match(sign.Name, "^" .. kind.prefix) and not listed[sign.Name] then
			sign:Destroy()
			gone += 1
		end
	end
	if gone > 0 then
		print(string.format("[Farmerville] Took down %d signs to %s", gone, kind.what))
	end
	if not Assets.get("Props", kind.asset) then
		return gone
	end
	local target = kind.target(root)
	local count = 0
	for _, spot in kind.spots do
		local name = kind.prefix .. spot.name
		if not signs:FindFirstChild(name) then
			local ground = Booth.onGround(CFrame.new(spot.x, WorldLayout.GROUND_Y, spot.z), 1.4)
			PortalSign.spawn(ground.Position, target, signs, kind.asset).Name = name
			count += 1
		end
	end
	if count > 0 then
		print(string.format("[Farmerville] Put up %d signs to %s", count, kind.what))
	end
	return count + gone
end

function PortalSign.ensure(world: Instance?): number
	local root = world or Workspace:FindFirstChild("World")
	local village = root and root:FindFirstChild("Village")
	local signs = village and village:FindFirstChild("Signposts")
	if not (root and signs) then
		return 0
	end
	local changed = 0
	for _, kind in KINDS do
		changed += ensureKind(kind, root, signs)
	end
	return changed
end

return PortalSign
