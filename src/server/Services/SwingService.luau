--!strict
-- Lets players sit on decorations with a seat: the swing of the golden maple (DecorRig builds the seat, from `seat` in
-- Config/DecorRigs.luau).
--
-- The seat is welded to the moving part, so whoever sits is moved by the same clip, on every screen, and nothing runs per
-- frame. Its prompt stands still beside it. Anybody can use anybody's swing, one at a time. Jumping gets them off, as from
-- every Roblox seat: the space bar, the jump button of a phone, A on a gamepad.
-- BenchService uses the same rules and the same sign for the benches of the map.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local BarnGate = require(Shared.BarnGate)
local DecorRig = require(Shared.Models.DecorRig)
local TrainingConfig = require(Shared.Training.Config)
local RideService = require(script.Parent.RideService)

local SwingService = {}

SwingService.REACH = 9 -- studs from the seat
local AGAIN = 1 -- seconds after getting off, so that a held button doesn't put them straight back

local offAt: { [Player]: number } = setmetatable({}, { __mode = "k" }) :: any

function SwingService.sit(player: Player, seat: Seat)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if
		not humanoid
		or humanoid.Health <= 0
		or humanoid.Sit
		or humanoid.PlatformStand -- flying
		or seat.Occupant
		or player:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) == true
		or RideService.animalOf(player)
		or RideService.isGuest(player)
		or os.clock() - (offAt[player] or -math.huge) < AGAIN
	then
		return
	end
	seat:Sit(humanoid)
end

-- The sign to sit down with, for one seat. `still` holds it: something that doesn't move. Only one for each name.
function SwingService.offer(seat: Seat, still: BasePart, what: string)
	local name = what .. "Prompt"
	if still:FindFirstChild(name) then
		return
	end
	local spot = Instance.new("Attachment")
	spot.Name = name
	spot.CFrame = still.CFrame:ToObjectSpace(seat.CFrame) + Vector3.new(0, 1.5, 0)
	spot.Parent = still
	local prompt = Instance.new("ProximityPrompt")
	prompt.ObjectText = what
	prompt.ActionText = "Sit"
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = SwingService.REACH
	prompt:AddTag(BarnGate.RIVAL_TAG)
	prompt.Parent = spot
	prompt.Triggered:Connect(function(player)
		SwingService.sit(player, seat)
	end)
	local last: Player? = nil
	seat:GetPropertyChangedSignal("Occupant"):Connect(function()
		local who = seat.Occupant
		prompt.Enabled = who == nil
		if who then
			last = Players:GetPlayerFromCharacter(who.Parent)
		elseif last then
			offAt[last] = os.clock()
			last = nil
		end
	end)
end

local function add(inst: Instance)
	-- The ones in the shop, in crates and in players' hands are only to look at.
	if not inst:IsA("Seat") or not inst:IsDescendantOf(Workspace) or inst:FindFirstAncestorWhichIsA("Tool") then
		return
	end
	local model = inst:FindFirstAncestorWhichIsA("Model")
	local still = model and model:FindFirstChild("HumanoidRootPart")
	if still and still:IsA("BasePart") then
		SwingService.offer(inst, still, "Swing")
	end
end

function SwingService.start()
	CollectionService:GetInstanceAddedSignal(DecorRig.SEAT_TAG):Connect(add)
	for _, inst in CollectionService:GetTagged(DecorRig.SEAT_TAG) do
		add(inst)
	end
end

return SwingService
