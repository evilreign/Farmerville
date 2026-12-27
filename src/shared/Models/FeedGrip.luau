--!strict
-- Fits a bag of feed to an avatar's hands, whatever its body shape and size.
--   FeedGrip.scale(character)       how big a bag its hands go round: width, height, depth
--   FeedGrip.inHand(character, name?) the bag (origin bottom centre, label +Z) in the right hand,
--                                   carried, or poured in the clip Feed_<name>
--   FeedGrip.box(character) -> CFrame, number
--                                   the middle of a cube between both palms in the right hand's space,
--                                   in the clip Feed_Hold, and how wide it is
--   FeedGrip.toolGrip(character, inHand) the Tool.Grip that holds a handle there
--   FeedGrip.inLeftHand(character)  the same bag from the left hand as the strip comes off
--   FeedGrip.pourAt(character, brim) -> "Pour" or "PourHigh" (the clip without "Feed_") for a trough
--                                   this high, and how far ahead of the player the bag's mouth is
-- In the Feed_ clips both arms mirror each other and only turn about the shoulder axis, so the
-- palms stay the same distance apart. That distance comes from the avatar's rest measurements,
-- which this reads once; it never moves a joint. docs/FEED.md, Animations.

local Poses = require(script.Parent.Parent.Config.FeedPoses)

local FeedGrip = {}

-- Where Roblox's rigs attach a tool to the right hand.
local HAND_GRIP = CFrame.new(0, -0.15, 0) * CFrame.Angles(math.rad(-90), 0, 0)
local BACK = 0.46 -- from the bag's middle to its side at the player's chest
local MARGIN = 0.05 -- the shaking dips the mouth this much per stud of arm

type Body = {
	waist: number, -- the waist's height over the ground, standing
	torso: Vector3, -- waist to right shoulder
	upper: Vector3, -- shoulder to elbow
	fore: Vector3, -- elbow to wrist
	hand: Vector3, -- wrist to the hand's middle
	width: number, -- of the hand
	press: number, -- how far it sinks into the cloth
}
export type PourName = "Pour" | "PourHigh"
type Pose = { lean: number, upper: number, fore: number, hand: number, pitch: number, height: number, depth: number, splay: { upper: number, fore: number, hand: number } }

-- The usual blocky avatar, for a character that isn't put together as R15.
local USUAL: Body = {
	waist = 2.4,
	torso = Vector3.new(1, 1.363, 0),
	upper = Vector3.new(0.5, -0.728, 0),
	fore = Vector3.new(0, -0.76, 0),
	hand = Vector3.new(0, -0.125, 0),
	width = 1,
	press = 0,
}

local function measure(character: Instance): Body
	local function part(name: string): BasePart?
		local p = character:FindFirstChild(name)
		return if p and p:IsA("BasePart") then p else nil
	end
	-- Every R15 part marks its joints with these, however the joints are made.
	local function joint(name: string, holder: string): Vector3?
		local p = part(holder)
		local a = p and p:FindFirstChild(name)
		return if a and a:IsA("Attachment") then a.Position else nil
	end
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local root, hand = part("HumanoidRootPart"), part("RightHand")
	local hip, hipIn = joint("RootRigAttachment", "HumanoidRootPart"), joint("RootRigAttachment", "LowerTorso")
	local waist, waistIn = joint("WaistRigAttachment", "LowerTorso"), joint("WaistRigAttachment", "UpperTorso")
	local shoulder, shoulderIn = joint("RightShoulderRigAttachment", "UpperTorso"), joint("RightShoulderRigAttachment", "RightUpperArm")
	local elbow, elbowIn = joint("RightElbowRigAttachment", "RightUpperArm"), joint("RightElbowRigAttachment", "RightLowerArm")
	local wrist, wristIn = joint("RightWristRigAttachment", "RightLowerArm"), joint("RightWristRigAttachment", "RightHand")
	if
		not (humanoid and root and hand and hip and hipIn and waist and waistIn)
		or not (shoulder and shoulderIn and elbow and elbowIn and wrist and wristIn)
	then
		return USUAL
	end
	return {
		waist = humanoid.HipHeight + root.Size.Y / 2 + hip.Y - hipIn.Y + waist.Y,
		torso = shoulder - waistIn,
		upper = elbow - shoulderIn,
		fore = wrist - elbowIn,
		hand = -wristIn,
		width = hand.Size.X,
		-- A modelled hand is long, and its thumb reaches further in than the palm.
		press = hand.Size.X * if hand.Size.Y > hand.Size.X then Poses.press else Poses.pressBlock,
	}
end

-- The right hand's middle in a pose, from the point on the ground under the player.
local function handAt(body: Body, pose: Pose): Vector3
	local function turned(ahead: number, out: number, v: Vector3): Vector3
		return CFrame.Angles(math.rad(ahead), 0, math.rad(out)) * v
	end
	return Vector3.new(0, body.waist, 0)
		+ turned(pose.lean, 0, body.torso)
		+ turned(pose.upper, pose.splay.upper, body.upper)
		+ turned(pose.fore, pose.splay.fore, body.fore)
		+ turned(pose.hand, pose.splay.hand, body.hand)
end

local function scaleOf(body: Body): Vector3
	local palms = 2 * (handAt(body, Poses.hold).X - body.width / 2 + body.press)
	local wide = math.max(palms / Poses.gripWidth, Poses.narrowest)
	local tall = math.min(wide * Poses.slim, Poses.tallest)
	return Vector3.new(wide, tall, tall)
end

function FeedGrip.scale(character: Instance): Vector3
	return scaleOf(measure(character))
end

function FeedGrip.inHand(character: Instance, name: PourName?): CFrame
	local body = measure(character)
	local pose: Pose = if name then Poses[name] else Poses.hold
	local scale = scaleOf(body)
	return CFrame.Angles(0, 0, math.rad(-pose.splay.hand))
		* CFrame.new(-handAt(body, pose).X, 0, 0)
		* CFrame.Angles(math.rad(pose.pitch), 0, 0)
		* CFrame.new(0, -pose.height * scale.Y, -pose.depth * scale.Z)
		* CFrame.Angles(0, math.pi, 0) -- the label away from the player
end

function FeedGrip.box(character: Instance): (CFrame, number)
	local scale = scaleOf(measure(character))
	local width = Poses.gripWidth * scale.X
	-- A cube is deeper than the bag, so it reaches further out from the same place at the chest.
	return FeedGrip.inHand(character) * CFrame.new(0, Poses.hold.height * scale.Y, width / 2 - BACK * scale.Z), width
end

function FeedGrip.toolGrip(character: Instance, inHand: CFrame): CFrame
	local hand = character:FindFirstChild("RightHand")
	local grip = hand and hand:FindFirstChild("RightGripAttachment")
	return inHand:Inverse() * (if grip and grip:IsA("Attachment") then grip.CFrame else HAND_GRIP)
end

-- Where the left hand has the bag's strip at the Rip marker of Feed_Tear, so that the strip
-- stays in place when it goes from the bag to that hand.
function FeedGrip.inLeftHand(character: Instance): CFrame
	local body = measure(character)
	local function handIn(turns: { upper: Vector3, fore: Vector3, hand: Vector3 }, side: number): CFrame
		local function bone(turn: Vector3, v: Vector3): CFrame
			return CFrame.Angles(math.rad(turn.X), math.rad(turn.Y), math.rad(turn.Z)) * CFrame.new(v.X * side, v.Y, v.Z)
		end
		return CFrame.new(body.torso.X * side, body.torso.Y, body.torso.Z)
			* bone(turns.upper, body.upper)
			* bone(turns.fore, body.fore)
			* bone(turns.hand, body.hand)
	end
	return handIn(Poses.rip.left, -1):Inverse() * handIn(Poses.rip.right, 1) * FeedGrip.inHand(character)
end

-- The highest brim the bag clears in this clip, and how far ahead its mouth is.
local function pour(body: Body, name: PourName): (number, number)
	local pose: Pose = Poses[name]
	local scale = scaleOf(body)
	local hand = handAt(body, pose)
	local tilt = CFrame.Angles(math.rad(pose.hand + pose.pitch), 0, 0)
	local up = Poses.mouth - pose.height
	local mouth = hand + tilt * (Vector3.new(0, up, -pose.depth) * scale.Y)
	local lip = hand + tilt * (Vector3.new(0, up, -pose.depth - 0.33) * scale.Y)
	local arm = body.upper.Magnitude + body.fore.Magnitude
	return math.min(lip.Y, mouth.Y) - MARGIN * arm, -mouth.Z
end

function FeedGrip.pourAt(character: Instance, brim: number): (PourName, number)
	local body = measure(character)
	local clears, reach = pour(body, "Pour")
	if brim <= clears then
		return "Pour", reach
	end
	local _, highReach = pour(body, "PourHigh")
	return "PourHigh", highReach
end

return FeedGrip
