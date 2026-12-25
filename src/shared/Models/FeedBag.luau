--!strict
-- A bag of feed in a player's hands, as a Tool, and the feed lying in a trough.
--   FeedBag.tool(bag, open, scale?) -> Tool   (bag from Config/Feed BAGS)
--   FeedBag.fit(tool, character)       puts it where the Feed_ clips hold it
--   FeedBag.rip(tool, character)       the strip comes off in the left hand and drops
--   FeedBag.pour(tool, on)             feed runs out of the mouth
--   FeedBag.showPile(model, trough, mix)
-- The shapes come from Models/Items/FeedBags.luau or the imported meshes: upright,
-- origin at the bottom, label at +Z, with the parts Bag, Top and Feed.

local Shared = script.Parent.Parent
local Models = require(Shared.Models)
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Feed = require(Shared.Config.Feed)
local Water = require(Shared.Config.Water)

local FeedBag = {}

-- The bag's bottom relative to the right hand in the clips (IN_HAND, printed by
-- assets/animation/feed_r15.py). The label (+Z) faces away from the player there.
local IN_HAND = CFrame.new(0.1315, 0.5897, 1.2631, 0.4669, -0.589, -0.6596, 0.1127, -0.7002, 0.705, -0.8771, -0.4035, -0.2605) * CFrame.Angles(0, math.pi, 0)
-- Where Roblox's rigs attach a tool to the right hand.
local HAND_GRIP = CFrame.new(0, -0.15, 0) * CFrame.Angles(math.rad(-90), 0, 0)
-- The torn strip in the left hand, held by the tab at its +X end.
local STRIP_IN_HAND = CFrame.new(-0.7, -0.3, 0)
local MOUTH = Vector3.new(0, 2.1, 0.23) -- the lip on the label side
local PILE_HEIGHT = 0.8
-- Studs the heap stays off each wall where they are thinner than the heap's corners
-- or the ribs allow; otherwise it reaches into the walls.
local PILE_INSET = { FeedTrough_Plastic = 0.075, FeedTrough_Aluminum = 0.04 } :: { [string]: number }

function FeedBag.tool(bag: Feed.Bag, open: boolean, scale: number?): Tool
	local size = scale or 1
	local tool = Instance.new("Tool")
	tool.Name = bag.name
	tool.CanBeDropped = false
	tool.RequiresHandle = true
	tool.ManualActivationOnly = true
	tool:SetAttribute("FV_FeedBag", bag.id)
	local handle = Build.part({ Name = "Handle", Size = Vector3.new(0.3, 0.3, 0.3), CFrame = CFrame.new(), Transparency = 1, CanCollide = false, CanQuery = false, CastShadow = false })
	handle.Anchored = false
	handle.Massless = true
	handle.Parent = tool

	local model = Models.build(bag.id)
	if size ~= 1 then
		model:ScaleTo(model:GetScale() * size)
	end
	local pivot = model:GetPivot()
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency < 1 then
			if open and d.Name == "Top" then
				continue
			end
			d.Anchored = false
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.Massless = true
			local weld = Instance.new("Weld")
			weld.Name = "BagWeld"
			weld.Part0 = handle
			weld.Part1 = d
			weld.C0 = pivot:ToObjectSpace(d.CFrame)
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
		grain.Size = NumberSequence.new(0.32 * size, 0.24 * size)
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

function FeedBag.fit(tool: Tool, character: Instance, scale: number?)
	local hand = character:FindFirstChild("RightHand")
	local grip = hand and hand:FindFirstChild("RightGripAttachment")
	local at = if grip and grip:IsA("Attachment") then grip.CFrame else HAND_GRIP
	local bagInHand = IN_HAND.Rotation + IN_HAND.Position * (scale or 1)
	tool.Grip = bagInHand:Inverse() * at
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
	weld.Part0 = hand
	weld.C0 = STRIP_IN_HAND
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
