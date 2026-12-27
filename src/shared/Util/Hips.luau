--!strict
-- The joint between an R15 character's root part and its hips (LowerTorso.Root).
--
--   Hips.rest(character) -> (CFrame, CFrame, BasePart)?   its C0 and C1, and the LowerTorso
--   Hips.sitting(character) -> number   studs from what they sit on up to the middle of the root part
--   Hips.up(character) -> number?       how far animations hold the hips over where they rest
--
-- It is a Motor6D, or an AnimationConstraint on a character with Roblox's newer avatar joints.
-- Both have C0 and C1, meaning the same.

local Hips = {}

function Hips.rest(character: Model): (CFrame?, CFrame?, BasePart?)
	local lower = character:FindFirstChild("LowerTorso")
	local joint: any = lower and lower:FindFirstChild("Root")
	if not lower or not lower:IsA("BasePart") or not joint then
		return nil, nil, nil
	elseif joint:IsA("Motor6D") or joint:IsA("AnimationConstraint") then
		return joint.C0, joint.C1, lower
	end
	return nil, nil, nil
end

function Hips.sitting(character: Model): number
	local c0, c1, lower = Hips.rest(character)
	if c0 and c1 and lower then
		return c1.Y - c0.Y + lower.Size.Y / 2
	end
	local root = character:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root.Size.Y / 2 else 1
end

function Hips.up(character: Model): number?
	local c0, c1, lower = Hips.rest(character)
	local root = character:FindFirstChild("HumanoidRootPart")
	if c0 and c1 and lower and root and root:IsA("BasePart") then
		return (root.CFrame * c0):ToObjectSpace(lower.CFrame * c1).Y
	end
	return nil
end

return Hips
