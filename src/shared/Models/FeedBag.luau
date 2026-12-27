--!strict
-- A bag of feed in a player's hands, as a Tool, and the feed lying in a trough.
--   FeedBag.tool(bag, open, scale?) -> Tool   (bag from Config/Feed BAGS)
--   FeedBag.fit(tool, character)       puts it between the palms, as carried
--   FeedBag.regrip(tool, character, name?) slides it to how the clip Feed_<name> pours it, or back
--   FeedBag.rip(tool, character)       the strip comes off in the left hand and drops
--   FeedBag.pour(tool, on)             feed runs out of the mouth
--   FeedBag.showPile(model, trough, mix)
-- The shapes come from Models/Items/FeedBags.luau or the imported meshes: upright,
-- origin at the bottom, label at +Z, with the parts Bag, Trim, Top and Feed.

local TweenService = game:GetService("TweenService")

local Shared = script.Parent.Parent
local Models = require(Shared.Models)
local FeedGrip = require(script.Parent.FeedGrip)
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Feed = require(Shared.Config.Feed)
local FeedPoses = require(Shared.Config.FeedPoses)
local Water = require(Shared.Config.Water)

local FeedBag = {}

-- Where Roblox's rigs attach a tool to the right hand.
local HAND_GRIP = CFrame.new(0, -0.15, 0) * CFrame.Angles(math.rad(-90), 0, 0)
local MOUTH = Vector3.new(0, 2.05, 0.23) -- the lip on the label side
local REGRIP = TweenInfo.new(0.3, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut) -- while the arms go up
local PILE_HEIGHT = 0.8
-- Studs the heap stays off each wall where they are thinner than the heap's corners
-- or the ribs allow; otherwise it reaches into the walls.
local PILE_INSET = { FeedTrough_Plastic = 0.075, FeedTrough_Aluminum = 0.04 } :: { [string]: number }

function FeedBag.tool(bag: Feed.Bag, open: boolean, scale: Vector3?): Tool
	local size = scale or Vector3.one
	local tool = Instance.new("Tool")
	tool.Name = bag.name
	tool.CanBeDropped = false
	tool.RequiresHandle = true
	tool.ManualActivationOnly = true
	tool:SetAttribute("FV_FeedBag", bag.id)
	tool:SetAttribute("BagScale", size)
	local handle = Build.part({ Name = "Handle", Size = Vector3.new(0.3, 0.3, 0.3), CFrame = CFrame.new(), Transparency = 1, CanCollide = false, CanQuery = false, CastShadow = false })
	handle.Anchored = false
	handle.Massless = true
	handle.Parent = tool

	local model = Models.build(bag.id)
	-- The model is centred with its pull tab and charm; the hands need the bag itself centred.
	local pivot = model:GetPivot()
	local body = model:FindFirstChild("Bag", true)
	if body and body:IsA("BasePart") then
		local at = pivot:PointToObjectSpace(body.Position)
		pivot *= CFrame.new(at.X, 0, at.Z)
		-- Imported bags have the label at -Z, like every asset's front, and the stand-ins at +Z.
		-- The pull tab tells them apart: seen from the label, it sticks out on the right.
		local top = model:FindFirstChild("Top", true)
		if top and top:IsA("BasePart") and pivot:PointToObjectSpace(top.Position).X < -0.005 then
			pivot *= CFrame.Angles(0, math.pi, 0)
		end
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency < 1 then
			if open and d.Name == "Top" then
				continue
			end
			local at = pivot:ToObjectSpace(d.CFrame)
			-- the bag's width, height and depth along the part's own sides
			d.Size *= at:VectorToObjectSpace(size):Abs()
			d.Anchored = false
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.Massless = true
			local weld = Instance.new("Weld")
			weld.Name = "BagWeld"
			weld.Part0 = handle
			weld.Part1 = d
			weld.C0 = at.Rotation + at.Position * size
			weld.Parent = d
			d.Parent = tool
		end
	end
	model:Destroy()

	local mouth = Instance.new("Attachment")
	mouth.Name = "Mouth"
	mouth.Position = MOUTH * size
	mouth.Parent = handle
	for _, color in bag.colors do
		local grain = Instance.new("ParticleEmitter")
		grain.Name = "Grain"
		grain.Texture = "rbxasset://textures/particles/smoke_main.dds"
		grain.Color = ColorSequence.new(color)
		grain.LightInfluence = 1
		grain.Size = NumberSequence.new(0.32 * size.Y, 0.24 * size.Y)
		grain.Transparency = NumberSequence.new(0)
		grain.Rate = 160 / #bag.colors
		grain.Lifetime = NumberRange.new(0.4, 0.5)
		grain.Speed = NumberRange.new(2.5, 4)
		grain.SpreadAngle = Vector2.new(9, 9)
		grain.Acceleration = Vector3.new(0, -26, 0)
		grain.RotSpeed = NumberRange.new(-200, 200)
		grain.EmissionDirection = Enum.NormalId.Top
		grain.Enabled = false
		grain.Parent = mouth
	end
	return tool
end

local function gripFor(character: Instance, name: FeedGrip.PourName?): CFrame
	local hand = character:FindFirstChild("RightHand")
	local grip = hand and hand:FindFirstChild("RightGripAttachment")
	local at = if grip and grip:IsA("Attachment") then grip.CFrame else HAND_GRIP
	return FeedGrip.inHand(character, name):Inverse() * at
end

function FeedBag.fit(tool: Tool, character: Instance)
	tool.Grip = gripFor(character)
end

-- Moves the weld Roblox holds the tool with, not the arms. Tool.Grip stays as carried, so
-- that taking the bag out again starts from there.
function FeedBag.regrip(tool: Tool, character: Instance, name: FeedGrip.PourName?)
	local hand = character:FindFirstChild("RightHand")
	local weld = hand and hand:FindFirstChild("RightGrip")
	if weld and weld:IsA("Weld") then
		TweenService:Create(weld, REGRIP, { C1 = gripFor(character, name) }):Play()
	end
end

function FeedBag.rip(tool: Tool, character: Instance)
	local top = tool:FindFirstChild("Top") :: BasePart?
	local weld = top and top:FindFirstChild("BagWeld") :: Weld?
	local hand = character:FindFirstChild("LeftHand") :: BasePart?
	if not top or not weld then
		return
	end
	if not hand then
		top:Destroy()
		return
	end
	top.Name = "TornStrip"
	top.Parent = character
	-- The left hand has the tab at this moment of the clip, so the strip carries on from there.
	local size = (tool:GetAttribute("BagScale") :: Vector3?) or Vector3.one
	local bagInHand = FeedPoses.tabInLeftHand * CFrame.new(-FeedPoses.tab * size) * CFrame.Angles(0, math.pi, 0)
	weld.Part0 = hand
	weld.C0 = bagInHand * weld.C0
	task.delay(0.35, function()
		if top.Parent then
			weld:Destroy()
			top.CanCollide = true
			top.Massless = false
		end
	end)
	task.delay(4, function()
		top:Destroy()
	end)
end

function FeedBag.pour(tool: Tool, on: boolean)
	for _, grain in tool:GetDescendants() do
		if grain:IsA("ParticleEmitter") and grain.Enabled ~= on then
			grain.Enabled = on
		end
	end
end

-- The imported heap for this feed, or a plain slab until it is there.
local function buildPile(bag: Feed.Bag, round: boolean): BasePart
	local template = Assets.get("Feed", bag.pile)
	local mesh = template and template:FindFirstChild(if round then "Round" else "Square", true)
	local pile: BasePart
	if mesh and mesh:IsA("BasePart") then
		pile = mesh:Clone()
		pile.Anchored = true
		pile.CanCollide = false
		pile.CanTouch = false
		pile.CanQuery = false
	else
		pile = Build.part({ Color = bag.colors[1], Material = Enum.Material.Sand, decor = true })
	end
	pile.Name = "FeedPile"
	pile:SetAttribute("Feed", bag.id)
	return pile
end

-- The feed inside a trough: it rises and spreads as the trough fills, and looks
-- like the feed there is most of.
function FeedBag.showPile(model: Model, trough: Water.Trough, mix: Feed.Mix?)
	local bag = Feed.mostOf(mix)
	local pile = model:FindFirstChild("FeedPile") :: BasePart?
	if pile and (not bag or pile:GetAttribute("Feed") ~= bag.id) then
		pile:Destroy()
		pile = nil
	end
	if not bag then
		return
	end
	local basin = trough.basin
	local shown = pile or buildPile(bag, basin.round == true)
	local f = math.clamp(Feed.total(mix) / trough.capacity, 0, 1)
	local size = basin.floor:Lerp(basin.full, f) - Vector2.one * 2 * (PILE_INSET[trough.asset] or 0)
	local height = PILE_HEIGHT * (0.5 + 0.5 * f)
	-- The heap's edge is 3/8 of its height: that meets the brim when full.
	local bottom = basin.floorY + (basin.fullY - basin.floorY - PILE_HEIGHT * 0.375) * f
	shown.Size = Vector3.new(size.X, height, size.Y)
	shown.CFrame = model:GetPivot() * CFrame.new(0, bottom + height / 2, 0)
	shown.Parent = model
end

return FeedBag
