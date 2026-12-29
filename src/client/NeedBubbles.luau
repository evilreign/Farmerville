-- The bubbles over your animals that are hungry or thirsty.
--   NeedBubbles.start()
--   NeedBubbles.needs(model) -> (boolean, boolean)   hungry, thirsty
--
-- Like the one over an animal that is ready to harvest (Harvest.luau): a bag of the
-- plainest feed it eats when it is hungry, a drop of water when it is thirsty, side
-- by side when it is both. Over an animal that is also ready, they float above that
-- bubble. They show while its food or water is low (AnimalInfo.isLow) and
-- there is none that it can get to: the server sets FoodNear and WaterNear when there is.
-- Not while somebody rides it, who sits right there.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.UI.Theme)
local C = require(script.Parent.UI.Components)
local Viewport = require(script.Parent.UI.Viewport)
local Context = require(script.Parent.Context)
local Harvest = require(script.Parent.Harvest)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Feed = require(Shared.Config.Feed)
local Riding = require(Shared.Riding)
local Models = require(Shared.Models)

local NeedBubbles = {}

local CHECK_SECONDS = 0.4
local SIZE = 2.4 -- studs
local GAP = 0.2

type Bubbles = { gui: BillboardGui, food: Frame?, water: Frame?, top: number }
local shown: { [Model]: Bubbles } = {}
local started = false

function NeedBubbles.needs(model: Model): (boolean, boolean)
	local variant = model:GetAttribute("Variant")
	if type(variant) ~= "string" or model:GetAttribute("Loose") == true or model:GetAttribute(Riding.RIDER) or model:GetAttribute("OwnerUserId") ~= Players.LocalPlayer.UserId then
		return false, false
	end
	local info = AnimalInfo.derive(variant, tonumber(model:GetAttribute("Size")) or 1)
	local food, water = tonumber(model:GetAttribute("Food")), tonumber(model:GetAttribute("Water"))
	local hungry = food ~= nil and AnimalInfo.isLow(food, info.maxFood) and model:GetAttribute("FoodNear") ~= true
	local thirsty = water ~= nil and AnimalInfo.isLow(water, info.maxWater) and model:GetAttribute("WaterNear") ~= true
	return hungry, thirsty
end

local function disc(gui: BillboardGui, color: Color3, order: number): Frame
	local frame = Harvest.disc(gui, color)
	frame.SizeConstraint = Enum.SizeConstraint.RelativeYY
	frame.LayoutOrder = order
	return frame
end

local function foodDisc(gui: BillboardGui, model: Model): Frame
	local bag = Feed.BAGS[Feed.feedTierOfSpecies(AnimalInfo.speciesOf(model:GetAttribute("Variant") :: string), model:GetAttribute("OldFeed") == true)]
	local frame = disc(gui, bag.colors[1], 1)
	Viewport.create(frame, function()
		return Models.build(bag.id)
	end, { group = "needs", spin = false, yaw = 156, pitch = 14, zoom = 1.15, ZIndex = 3 })
	return frame
end

-- A drop: a circle, and a square half as wide standing on its corner, from the
-- circle's middle up. Its sides touch the circle where the point begins.
local function waterDisc(gui: BillboardGui): Frame
	local color = Theme.Colors.skyDark
	local frame = disc(gui, Theme.Colors.sky, 2)
	local wide, y = 0.44, 0.58
	local round = C.frame({ Name = "Drop", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, y), Size = UDim2.fromScale(wide, wide), BackgroundTransparency = 0, BackgroundColor3 = color, ZIndex = 3, Parent = frame })
	Theme.corner(round, 999)
	C.frame({
		Name = "Point",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, y - wide / 2 * math.sqrt(0.5)),
		Size = UDim2.fromScale(wide / 2, wide / 2),
		Rotation = 45,
		BackgroundTransparency = 0,
		BackgroundColor3 = color,
		ZIndex = 3,
		Parent = frame,
	})
	local shine = C.frame({ Name = "Shine", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.42, 0.61), Size = UDim2.fromScale(0.09, 0.15), Rotation = 20, BackgroundTransparency = 0.25, BackgroundColor3 = Theme.Colors.white, ZIndex = 4, Parent = frame })
	Theme.corner(shine, 999)
	return frame
end

local function add(model: Model, part: BasePart, playerGui: Instance): Bubbles
	local _, size = model:GetBoundingBox()
	local gui = Instance.new("BillboardGui")
	gui.Name = "FV_NeedBubbles"
	gui.Adornee = part
	gui.Size = UDim2.fromScale(SIZE * 2 + GAP, SIZE)
	gui.MaxDistance = Harvest.SIGN_DISTANCE
	gui.LightInfluence = 0
	gui.ResetOnSpawn = false
	local list = Theme.list(gui, Enum.FillDirection.Horizontal, 0, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	list.Padding = UDim.new(GAP / (SIZE * 2 + GAP), 0)
	gui.Parent = playerGui
	return { gui = gui, top = size.Y / 2 }
end

local function remove(model: Model)
	shown[model].gui:Destroy()
	shown[model] = nil
end

local function update(model: Model)
	local hungry, thirsty = NeedBubbles.needs(model)
	local bubbles = shown[model]
	if not hungry and not thirsty then
		if bubbles then
			remove(model)
		end
		return
	end
	if not bubbles then
		local part = model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true)
		if not part or not Context.playerGui then
			return
		end
		bubbles = add(model, part, Context.playerGui)
		shown[model] = bubbles
	end
	if hungry and not bubbles.food then
		bubbles.food = foodDisc(bubbles.gui, model)
	end
	if thirsty and not bubbles.water then
		bubbles.water = waterDisc(bubbles.gui)
	end
	if bubbles.food then
		bubbles.food.Visible = hungry
	end
	if bubbles.water then
		bubbles.water.Visible = thirsty
	end
	-- The harvest bubble's middle is 0.6 of its size above the animal.
	local above = if Harvest.isReady(model) then Harvest.SIGN_SIZE * 1.1 + GAP + SIZE / 2 else SIZE * 0.6
	bubbles.gui.StudsOffsetWorldSpace = Vector3.new(0, bubbles.top + above, 0)
end

local function check()
	local folder = workspace:FindFirstChild("FarmAnimals")
	for model in shown do
		if not folder or model.Parent ~= folder then
			remove(model)
		end
	end
	if folder then
		for _, model in folder:GetChildren() do
			if model:IsA("Model") then
				update(model)
			end
		end
	end
end

function NeedBubbles.start()
	if started then
		return
	end
	started = true
	task.spawn(function()
		while true do
			check()
			task.wait(CHECK_SECONDS)
		end
	end)
	RunService.Heartbeat:Connect(function()
		-- As far as the harvest bubble, in studs, so that they never touch.
		local lift = Harvest.lift() * Harvest.SIGN_SIZE / SIZE
		for _, bubbles in shown do
			bubbles.gui.SizeOffset = Vector2.new(0, lift)
		end
	end)
end

return NeedBubbles
