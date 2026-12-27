--!strict
-- Your own character with a bag of feed: the clips for holding it, tearing its top
-- off and pouring it (Shared.Clips.Feed), and stepping up to the trough for that.
--   FeedBag.start(localPlayer)
--
-- The server decides what happens (FeedService) and says so with the Player
-- attribute FeedAction. Each client plays the clips for its own character only,
-- because that replicates through the Animator.

local ContentProvider = game:GetService("ContentProvider")
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local AnimationLibrary = require(script.Parent.Chase.AnimationLibrary)

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Feed = require(Shared.Config.Feed)
local FeedGrip = require(Shared.Models.FeedGrip)
local Assets = require(Shared.Util.Assets)

local FeedBag = {}

local FADE = 0.2
local MAX_STEP = 7
local STEP_SECONDS = 0.3

local CLIPS = { Hold = "Feed_Hold", Tear = "Feed_Tear", Pour = "Feed_Pour", PourHigh = "Feed_PourHigh" }

local function watchCharacter(player: Player, character: Model)
	local humanoid = character:WaitForChild("Humanoid", 10) :: Humanoid?
	if not humanoid then
		return
	end
	local tracks: { [string]: AnimationTrack | false } = {}
	local function trackOf(name: string): AnimationTrack?
		if tracks[name] == nil then
			tracks[name] = AnimationLibrary.loadClip(humanoid, CLIPS[name]) or false
		end
		return tracks[name] or nil
	end
	local function set(name: string, on: boolean)
		local track = if on or tracks[name] then trackOf(name) else nil
		if track and track.IsPlaying ~= on then
			if on then
				track:Play(FADE)
			else
				track:Stop(FADE)
			end
		end
	end
	local function update()
		local tool = character:FindFirstChildOfClass("Tool")
		local holding = tool ~= nil and tool:GetAttribute("FV_FeedBag") ~= nil
		local crate = tool ~= nil and tool:GetAttribute("FV_Crate") ~= nil -- carried the same way
		local action = player:GetAttribute("FeedAction")
		set("Hold", holding or crate)
		set("Tear", holding and action == "Tear")
		set("Pour", holding and action == "Pour")
		set("PourHigh", holding and action == "PourHigh")
	end
	character.ChildAdded:Connect(update)
	character.ChildRemoved:Connect(update)
	local changed = player:GetAttributeChangedSignal("FeedAction"):Connect(update)
	local training = player:GetAttributeChangedSignal("InMinigame"):Connect(function()
		if player:GetAttribute("InMinigame") and (player:GetAttribute("FeedBag") or player:GetAttribute("HeldCrate")) then
			humanoid:UnequipTools() -- back on the hotbar
		end
	end)
	character.Destroying:Once(function()
		changed:Disconnect()
		training:Disconnect()
	end)
	update()
end

-- Turns to the nearest side of the trough and steps up to it. With something in the
-- way, such as the fence, it only turns.
local function stepUp(character: Model, trough: Model)
	local root = character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local info = Feed.TROUGHS_BY_ID[trough:GetAttribute("ItemId") :: any]
	if not root or not info then
		return
	end
	local pivot = trough:GetPivot()
	local here = pivot:PointToObjectSpace(root.Position)
	local halfX, halfZ = info.size.X / 2, info.size.Z / 2
	local edge: Vector3
	local out: Vector3
	if math.abs(here.X) - halfX > math.abs(here.Z) - halfZ then
		out = Vector3.new(if here.X < 0 then -1 else 1, 0, 0)
		edge = Vector3.new(out.X * halfX, here.Y, math.clamp(here.Z, -halfZ + 1, halfZ - 1))
	else
		out = Vector3.new(0, 0, if here.Z < 0 then -1 else 1)
		edge = Vector3.new(math.clamp(here.X, -halfX + 1.2, halfX - 1.2), here.Y, out.Z * halfZ)
	end
	local _, reach = FeedGrip.pourAt(character, info.size.Y)
	local spot = pivot:PointToWorldSpace(edge + out * Feed.standOff(info, reach, out.X ~= 0))
	spot = Vector3.new(spot.X, root.Position.Y, spot.Z)
	local facing = -pivot:VectorToWorldSpace(out)

	local step = spot - root.Position
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { character, trough }
	params.RespectCanCollide = true
	local blocked = step.Magnitude > MAX_STEP or (step.Magnitude > 0.05 and workspace:Raycast(root.Position, step, params) ~= nil)
	if blocked then
		local at = if step.Magnitude > MAX_STEP then pivot.Position else pivot:PointToWorldSpace(edge)
		local look = Vector3.new(at.X, root.Position.Y, at.Z)
		if (look - root.Position).Magnitude < 0.1 then
			return
		end
		spot, facing = root.Position, (look - root.Position).Unit
	end
	TweenService:Create(root, TweenInfo.new(STEP_SECONDS, Enum.EasingStyle.Sine, Enum.EasingDirection.Out), {
		CFrame = CFrame.lookAt(spot, spot + facing),
	}):Play()
end

function FeedBag.start(player: Player)
	-- Otherwise a bag is plain grey until its picture has loaded.
	task.spawn(function()
		ContentProvider:PreloadAsync(Assets.list("Feed"))
	end)
	player.CharacterAdded:Connect(function(character)
		watchCharacter(player, character)
	end)
	if player.Character then
		task.spawn(watchCharacter, player, player.Character)
	end
	ProximityPromptService.PromptButtonHoldBegan:Connect(function(prompt, who)
		local character = player.Character
		local trough = prompt.Parent and prompt.Parent:FindFirstAncestorOfClass("Model")
		if who == Players.LocalPlayer and prompt.Name == "FeedPrompt" and character and trough then
			stepUp(character, trough)
		end
	end)
end

return FeedBag
