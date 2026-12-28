--!strict
-- Flat shapes on the ground without a dent, for the paths (PathShape, PathMoves). Pure logic.
--
--   PathFaces.square(x, z, yaw, w, d)   w along its X, d along its Z, round (x, z)
--   PathFaces.without(faces, hole)      takes a face away from others
--   PathFaces.areaOf(faces)
--   PathFaces.holds(face, point)

local PathFaces = {}

export type Point = { x: number, z: number }
export type Face = { Point } -- in order round it

local THIN = 0.02 -- studs; what is thinner isn't kept
PathFaces.THIN = THIN

function PathFaces.square(x: number, z: number, yaw: number, w: number, d: number): Face
	local c, s = math.cos(yaw), math.sin(yaw)
	local out = {}
	for n, at in { { -w / 2, -d / 2 }, { w / 2, -d / 2 }, { w / 2, d / 2 }, { -w / 2, d / 2 } } do
		out[n] = { x = x + at[1] * c + at[2] * s, z = z - at[1] * s + at[2] * c }
	end
	return out
end

-- Twice the area to the side of the line a-b on which a face lies, 0 on the line.
function PathFaces.side(a: Point, b: Point, p: Point): number
	return (b.x - a.x) * (p.z - a.z) - (b.z - a.z) * (p.x - a.x)
end

function PathFaces.holds(face: Face, p: Point): boolean
	local left, right = true, true
	for n, a in face do
		local d = PathFaces.side(a, face[n % #face + 1], p)
		left, right = left and d >= 0, right and d <= 0
	end
	return left or right
end

function PathFaces.area(face: Face): number
	local sum = 0
	for n = 2, #face - 1 do
		sum += PathFaces.side(face[1], face[n], face[n + 1])
	end
	return sum / 2
end

function PathFaces.areaOf(faces: { Face }): number
	local sum = 0
	for _, face in faces do
		sum += math.abs(PathFaces.area(face))
	end
	return sum
end

-- The part of a face on one side of the line a-b.
function PathFaces.clip(face: Face, a: Point, b: Point, keep: number): Face
	local out = {}
	for n, p in face do
		local q = face[n % #face + 1]
		local sp, sq = PathFaces.side(a, b, p) * keep, PathFaces.side(a, b, q) * keep
		if sp >= 0 then
			table.insert(out, p)
		end
		if (sp > 0 and sq < 0) or (sp < 0 and sq > 0) then
			local t = sp / (sp - sq)
			table.insert(out, { x = p.x + (q.x - p.x) * t, z = p.z + (q.z - p.z) * t })
		end
	end
	return out
end

-- How wide a face is where it is slimmest, near enough.
function PathFaces.width(face: Face): number
	local longest = 0
	for n, p in face do
		local q = face[n % #face + 1]
		longest = math.max(longest, (q.x - p.x) ^ 2 + (q.z - p.z) ^ 2)
	end
	return if longest > 0 then math.abs(PathFaces.area(face)) / math.sqrt(longest) else 0
end

-- Takes a face away from others.
function PathFaces.without(faces: { Face }, hole: Face): { Face }
	local turn = if PathFaces.area(hole) > 0 then 1 else -1
	local out = {}
	for _, face in faces do
		local inside = face
		local pieces = {}
		for n, a in hole do
			local b = hole[n % #hole + 1]
			local outside = PathFaces.clip(inside, a, b, -turn)
			if #outside >= 3 and PathFaces.width(outside) > THIN / 2 then
				table.insert(pieces, outside)
			end
			inside = PathFaces.clip(inside, a, b, turn)
			if #inside < 3 then
				break
			end
		end
		if #inside >= 3 and PathFaces.width(inside) > THIN / 2 then
			for _, piece in pieces do
				table.insert(out, piece)
			end
		else
			table.insert(out, face) -- they don't meet
		end
	end
	return out
end

return PathFaces
