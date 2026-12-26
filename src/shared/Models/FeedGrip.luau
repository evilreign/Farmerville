--!strict
-- Fits a bag of feed to an avatar's hands, whatever its body shape and size.
--   FeedGrip.scale(character)       how big a bag its hands go round
--   FeedGrip.inHand(character)      the bag (origin bottom centre, label +Z) in the right hand
--   FeedGrip.pourAt(character, brim) -> "Pour" or "PourHigh" (the clip without "Feed_") for a trough
--                                   this high, and how far ahead of the player the bag's mouth is
-- In the Feed_ clips both arms mirror each other and only turn about the shoulder axis, so the
-- palms stay the same distance apart. That distance comes from the avatar's rest measurements,
-- which this reads once; it never moves a joint. docs/FEED.md, Animations.

local Poses = require(script.Parent.Parent.Config.FeedPoses)

local FeedGrip = {}

local MARGIN = 0.05 -- the shaking dips the mouth this much per stud of arm

type Body = {
	waist: number, -- the waist's height over the ground, standing
	torso: Vector3, -- waist to right shoulder
	upper: Vector3, -- shoulder to elbow
	fore: Vector3, -- elbow to wrist
	hand: Vector3, -- wrist to the hand's middle
	width: number, -- of the hand
}
export type PourName = "Pour" | "PourHigh"
type Pose = { lean: number, upper: number, fore: number, hand: number }

-- The usual blocky avatar, for a character that isn't put together as R15.
local USUAL: Body = {
	waist = 2.4,
	torso = Vector3.new(1, 1.363, 0),
	upper = Vector3.new(0.5, -0.728, 0),
	fore = Vector3.new(0, -0.76, 0),
	hand = Vector3.new(0, -0.125, 0),
	width = 1,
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
	}
end

-- The right hand's middle in a pose, from the point on the ground under the player.
local function handAt(body: Body, pose: Pose): Vector3
	local function turned(ahead: number, out: number, v: Vector3): Vector3
		return CFrame.Angles(math.rad(ahead), 0, math.rad(out)) * v
	end
	return Vector3.new(0, body.waist, 0)
		+ turned(pose.lean, 0, body.torso)
		+ turned(pose.upper, Poses.splay.upper, body.upper)
		+ turned(pose.fore, Poses.splay.fore, body.fore)
		+ turned(pose.hand, 0, body.hand)
end

local function scaleOf(body: Body): number
	local palms = 2 * (handAt(body, Poses.hold).X - body.width / 2)
	return math.clamp(palms / Poses.gripWidth, 0.3, 3)
end

function FeedGrip.scale(character: Instance): number
	return scaleOf(measure(character))
end

function FeedGrip.inHand(character: Instance): CFrame
	local body = measure(character)
	local scale = scaleOf(body)
	return CFrame.new(-handAt(body, Poses.hold).X, 0, 0)
		* CFrame.Angles(math.rad(Poses.grip.pitch), 0, 0)
		* CFrame.new(0, -Poses.grip.height * scale, -Poses.grip.depth * scale)
		* CFrame.Angles(0, math.pi, 0) -- the label away from the player
end

-- The highest brim the bag clears in this clip, and how far ahead its mouth is.
local function pour(body: Body, name: PourName): (number, number)
	local pose: Pose = Poses[name]
	local scale = scaleOf(body)
	local hand = handAt(body, pose)
	local tilt = CFrame.Angles(math.rad(pose.hand + Poses.grip.pitch), 0, 0)
	local up = Poses.mouth - Poses.grip.height
	local mouth = hand + tilt * (Vector3.new(0, up, -Poses.grip.depth) * scale)
	local lip = hand + tilt * (Vector3.new(0, up, -Poses.grip.depth - 0.33) * scale)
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
