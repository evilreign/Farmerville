--!strict
-- A bone's rest (bind) pose in world space: the chain of Bone.CFrame offsets
-- up to the part that holds the bones. Bone.WorldCFrame isn't that: it
-- carries the parent bones' animation (a grazing head is off by up to 170
-- degrees), so offsets measured at rest must be placed with this instead.
local function restWorld(bone: Bone): CFrame
	local cf = bone.CFrame
	local p = bone.Parent
	while p and p:IsA("Bone") do
		cf = p.CFrame * cf
		p = p.Parent
	end
	if p and p:IsA("BasePart") then
		return p.CFrame * cf
	end
	return bone.WorldCFrame
end

return restWorld
