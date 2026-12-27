--!strict
-- The sign over a wild animal: its Speed and Strength beside yours, and how
-- hard it would be to catch, before a chase starts (docs/CHASE.md).
--   Scout.start()        once, from App
--   Scout.animals() -> { Model }   the wild animals that can be clicked
--   Scout.show(animal)   gives a clicked one the sign, from any distance
--   Scout.release()      something else was clicked: back to the nearest one
--   Scout.clicked() -> Model?   the one that has the sign because of a click
--
-- The nearest animal in view gets the sign by itself. One you click or tap
-- keeps it for a while instead. The sign is a normal screen element that follows
-- the animal, held inside the screen, because the top of a giant isn't in view
-- from close by.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local Finishes = require(Shared:WaitForChild("Config"):WaitForChild("Finishes"))
local Difficulty = require(Shared:WaitForChild("Chase"):WaitForChild("Difficulty"))
local Wary = require(Shared:WaitForChild("Chase"):WaitForChild("Wary"))
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local C = require(script.Parent.Parent.UI.Components)
local NamingScreen = require(script.Parent.Parent.UI.NamingScreen)
local Theme = require(script.Parent.Parent.UI.Theme)
local Window = require(script.Parent.Parent.UI.Window)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)
local Controller = require(script.Parent.Controller)

local Scout = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

local WILD_TAG = "FV_WildAnimal" -- ChaseService.TAG
local SCAN_EVERY = 0.2
local RANGE = 45 -- studs from you to the animal's body
local STICK = 6 -- studs nearer another animal must be to take the sign over
local PICK_TIME = 8 -- seconds a clicked animal keeps the sign once out of range
local PICK_RANGE = 400
local WIDTH, HEIGHT = 250, 142
local MIN_SCALE = 0.75 -- the sign stays readable on a phone, where the rest shrinks more
local MARGIN = 8
local ABOVE = 1.5 -- studs between the animal's top and the sign

type Card = {
	root: Frame,
	body: Frame,
	scale: UIScale,
	name: TextLabel,
	speed: (animal: number, mine: number) -> (),
	strength: (animal: number, mine: number) -> (),
	verdict: (text: string, color: Color3) -> (),
}

local player = Players.LocalPlayer
local card: Card? = nil
local target: Model? = nil
local targetTop = 0 -- studs from the target's pivot to just above it
local picked: { animal: Model, untilTime: number }? = nil
local started = false

local GREEN, YELLOW = Color3.fromRGB(126, 200, 104), Color3.fromRGB(250, 206, 84)
local ORANGE, RED = Color3.fromRGB(244, 158, 74), Color3.fromRGB(238, 118, 96)

local function row(parent: Instance, icon: string, name: string, y: number)
	local function text(props: { [string]: any }): TextLabel
		props.Size = props.Size or UDim2.fromOffset(90, 26)
		props.TextWrapped = false
		props.Parent = parent
		return C.label(props)
	end
	text({ Name = name .. "Icon", Text = icon, TextSize = 20, Position = UDim2.fromOffset(10, y), Size = UDim2.fromOffset(26, 26) })
	text({ Name = name, Text = name, FontFace = Fonts.western, TextSize = 17, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(40, y) })
	local theirs = text({
		Name = name .. "Animal",
		Text = "",
		FontFace = Fonts.numberHeavy,
		TextSize = 22,
		TextXAlignment = Enum.TextXAlignment.Right,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -84, 0, y),
		Size = UDim2.fromOffset(60, 26),
	})
	local mine = text({
		Name = name .. "You",
		Text = "",
		FontFace = Fonts.bodyBold,
		TextSize = 16,
		TextColor3 = Colors.woodTextDim,
		TextXAlignment = Enum.TextXAlignment.Right,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -12, 0, y),
		Size = UDim2.fromOffset(68, 26),
	})
	return function(animal: number, own: number)
		theirs.Text = Util.round1(animal)
		theirs.TextColor3 = if own >= animal then Colors.woodGood else Colors.woodBad
		mine.Text = "You " .. Util.round1(own)
	end
end

local function build(): Card
	-- Under the HUD, so it never covers a button.
	local _, root = C.screen("FV_Scout", 9, true)
	local body = C.frame({
		Name = "Sign",
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromOffset(WIDTH, HEIGHT),
		Visible = false,
		Parent = root,
	})
	Theme.woodSign(body, Theme.Radius.medium)
	local scale = Instance.new("UIScale")
	scale.Parent = body
	local name = C.label({
		Name = "Animal",
		Text = "",
		FontFace = Fonts.western,
		TextSize = 20,
		TextScaled = true,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = true,
		Position = UDim2.fromOffset(10, 7),
		Size = UDim2.new(1, -20, 0, 26),
		Parent = body,
	})
	local limit = Instance.new("UITextSizeConstraint")
	limit.MaxTextSize = 20
	limit.Parent = name
	local speed = row(body, "👟", "Speed", 38)
	local strength = row(body, "💪", "Strength", 66)
	local strip = C.frame({
		Name = "Verdict",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 10, 1, -10),
		Size = UDim2.new(1, -20, 0, 30),
		BackgroundTransparency = 0,
		Parent = body,
	})
	Theme.corner(strip, Theme.Radius.pill)
	Theme.stroke(strip, Colors.woodEdge, 1.5, 0)
	local text = C.label({
		Name = "Text",
		Text = "",
		FontFace = Fonts.western,
		TextSize = 17,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		Size = UDim2.fromScale(1, 1),
		Parent = strip,
	})
	return {
		root = root,
		body = body,
		scale = scale,
		name = name,
		speed = speed,
		strength = strength,
		verdict = function(words: string, color: Color3)
			text.Text = words
			strip.BackgroundColor3 = color
		end,
	}
end

local function statsOf(animal: Model): (string, number, number)
	local variant = (animal:GetAttribute("Variant") :: string?) or animal.Name
	local stats = Animals.stats(variant)
	return variant, (animal:GetAttribute("AnimalSpeed") :: number?) or stats.speed, (animal:GetAttribute("AnimalStrength") :: number?) or stats.strength
end

-- What the server would make of a chase with these numbers (ChaseService).
local function verdict(speed: number, strength: number, animalSpeed: number, animalStrength: number): (string, Color3)
	local chase = Difficulty.compute(speed, strength, animalSpeed, animalStrength)
	if not chase.possible then
		-- Which stat it is: each one tried with the other evenly matched.
		local fast = not Difficulty.compute(speed, 1, animalSpeed, 1).possible
		local strong = not Difficulty.compute(1, strength, 1, animalStrength).possible
		return "Too " .. (if fast and strong then "fast and strong" elseif fast then "fast" else "strong") .. " for you", RED
	elseif chase.label == "Easy" then
		return "Easy to catch", GREEN
	elseif chase.label == "Fair" then
		return "Fair match", YELLOW
	elseif chase.label == "Hard" then
		return "Hard to catch", ORANGE
	end
	return "Nearly impossible", RED
end

local function mayShow(animal: Model): boolean
	if not animal:IsDescendantOf(workspace) or not CollectionService:HasTag(animal, WILD_TAG) then
		return false
	end
	if animal:GetAttribute("ChasedBy") or animal:GetAttribute("Caught") then
		return false
	end
	-- A runaway from someone else's farm is theirs to catch.
	local owner = animal:GetAttribute("OwnerUserId")
	return owner == nil or owner == player.UserId
end

local function character(): BasePart?
	if Controller.isBusy() or BuildMode.active or NamingScreen.isOpen() or Window.isOpen() or player:GetAttribute("InMinigame") then
		return nil
	end
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root else nil
end

local function choose(root: BasePart): Model?
	if picked then
		if os.clock() < picked.untilTime and mayShow(picked.animal) then
			return picked.animal
		end
		picked = nil
	end
	local camera = workspace.CurrentCamera
	local best: Model?, bestDistance = nil, math.huge
	for _, inst in CollectionService:GetTagged(WILD_TAG) do
		if not inst:IsA("Model") or not mayShow(inst) then
			continue
		end
		local offset = inst:GetPivot().Position - root.Position
		local far = offset.Magnitude
		if far > RANGE + 40 * math.max(1, Animals.sizeOf(inst)) then
			continue
		end
		local _, size = inst:GetBoundingBox()
		local distance = math.max(0, far - math.max(size.X, size.Z) / 2)
		if distance > RANGE then
			continue
		end
		local _, inView = camera:WorldToViewportPoint(inst:GetPivot().Position)
		-- Up close it stays put when the camera looks over the animal.
		if not inView and distance > 10 then
			continue
		end
		if inst == target then
			distance -= STICK
		end
		if distance < bestDistance then
			best, bestDistance = inst, distance
		end
	end
	return best
end

local function refresh()
	local root = character()
	local animal = if root then choose(root) else nil
	target = animal
	if not animal then
		if card then
			card.body.Visible = false
		end
		return
	end
	local c = card or build()
	card = c
	local centre, size = animal:GetBoundingBox()
	targetTop = centre.Position.Y + size.Y / 2 + ABOVE - animal:GetPivot().Position.Y
	local variant, animalSpeed, animalStrength = statsOf(animal)
	local levels = State.current.levels
	-- The attributes are what the server reads for a chase.
	local speed = (player:GetAttribute("Speed") :: number?) or levels.speed.level
	local strength = (player:GetAttribute("Strength") :: number?) or levels.strength.level
	if State.current.isAdmin and player:GetAttribute("MatchAnimalStats") == true then
		speed, strength = animalSpeed, animalStrength -- as ChaseService does
	end
	local finish = Finishes.get(Animals.finishOf(animal))
	c.name.Text = AnimalInfo.label(variant, Animals.sizeOf(animal), if finish then finish.id else nil)
	c.name.TextColor3 = if finish then finish.color else Colors.woodText
	c.speed(animalSpeed, speed)
	c.strength(animalStrength, strength)
	local wait = Wary.left(animal, player.UserId)
	if wait > 0 then
		-- It got away from you: only you have to wait.
		c.verdict(string.format("Try again in %d s", math.ceil(wait)), ORANGE)
	else
		c.verdict(verdict(speed, strength, animalSpeed, animalStrength))
	end
end

local function follow()
	local c, animal = card, target
	if not c or not animal then
		return
	end
	local camera = workspace.CurrentCamera
	if not animal.Parent or Controller.isBusy() then
		c.body.Visible = false
		return
	end
	local at = camera:WorldToViewportPoint(animal:GetPivot().Position + Vector3.new(0, targetTop, 0))
	if at.Z <= 0 then
		c.body.Visible = false
		return
	end
	local screen = camera.ViewportSize
	local scale = math.max(C.currentScale, MIN_SCALE)
	local half, height = WIDTH * scale / 2 + MARGIN, HEIGHT * scale + MARGIN
	local x = math.clamp(at.X, half, math.max(half, screen.X - half))
	local y = math.clamp(at.Y, height, math.max(height, screen.Y - MARGIN))
	c.scale.Scale = scale / C.currentScale
	c.body.Position = UDim2.fromOffset(x / C.currentScale, y / C.currentScale)
	c.body.Visible = true
end

function Scout.animals(): { Model }
	local animals: { Model } = {}
	local eye = workspace.CurrentCamera.CFrame.Position
	for _, inst in CollectionService:GetTagged(WILD_TAG) do
		if inst:IsA("Model") and mayShow(inst) and (inst:GetPivot().Position - eye).Magnitude <= PICK_RANGE then
			table.insert(animals, inst)
		end
	end
	return animals
end

function Scout.show(animal: Model)
	picked = { animal = animal, untilTime = os.clock() + PICK_TIME }
	refresh()
end

function Scout.release()
	if picked then
		picked = nil
		refresh()
	end
end

function Scout.clicked(): Model?
	return if picked and os.clock() < picked.untilTime then picked.animal else nil
end

function Scout.start()
	if started then
		return
	end
	started = true
	local since = 0
	RunService:BindToRenderStep("FV_Scout", Enum.RenderPriority.Camera.Value + 2, function(dt: number)
		since += dt
		if since >= SCAN_EVERY then
			since = 0
			local ok, err = pcall(refresh)
			if not ok then
				warn("[Farmerville] animal sign: " .. tostring(err))
			end
		end
		follow()
	end)
end

return Scout
