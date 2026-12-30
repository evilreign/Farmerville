--!strict
-- The saddles that animals wear while somebody rides them: Blender meshes, one made for each kind
-- of animal (assets/blender/saddles.py). Client Tack.luau shows them; Riding.luau seats people on them.
-- Until one is imported its animal is ridden bareback.
--
--   Saddles.shape(variant) -> SaddleShapes.Shape?   at size 1; nil: none for this animal
--   Saddles.template(variant) -> MeshPart?          nil: not imported
--   Saddles.seats(variant) -> Seat?                 where people sit in one that takes them along, driver and passengers
--   Saddles.last(variant) -> number?               where it ends behind, at size 1
--   Saddles.top(shape, z) -> number?                how high it is there, at size 1

local Assets = require(script.Parent.Util.Assets)
local AnimalSeats = require(script.Parent.Config.AnimalSeats)
local SaddleSeats = require(script.Parent.Config.SaddleSeats)
local SaddleShapes = require(script.Parent.Config.SaddleShapes)

local Saddles = {}

-- A colour with a body of its own (Cow_Bull) has its own.
local function nameOf(variant: string): string
	return if SaddleShapes[variant] then variant else string.match(variant, "^[^_]+") or variant
end

function Saddles.shape(variant: string): SaddleShapes.Shape?
	return SaddleShapes[nameOf(variant)]
end

function Saddles.template(variant: string): MeshPart?
	local found = Assets.get("Saddles", "Saddle_" .. nameOf(variant))
	if found and found:IsA("MeshPart") then
		return found
	end
	return if found then found:FindFirstChildWhichIsA("MeshPart", true) else nil
end

-- For one with room for passengers, on stilts, or hung on the back of a yeti. nil: as AnimalSeats has it.
function Saddles.seats(variant: string): AnimalSeats.Seat?
	local seats = SaddleSeats[nameOf(variant)]
	return if seats and Saddles.template(variant) then seats else nil
end

-- How far back somebody can sit on it, at size 1. nil: no saddle there, or none that ends.
function Saddles.last(variant: string): number?
	local shape = SaddleShapes[nameOf(variant)]
	if not shape or #shape.tops == 0 or not Saddles.template(variant) then
		return nil
	end
	return shape.from + shape.step * (#shape.tops - 1)
end

-- How high it is along the spine, z from the middle of the animal. nil: in front of it or behind it, or on a steep back.
function Saddles.top(shape: SaddleShapes.Shape, z: number): number?
	if #shape.tops == 0 then
		return nil -- hung on a steep back
	end
	local at = (z - shape.from) / shape.step + 1
	if at < 1 or at > #shape.tops then
		return nil
	end
	local i = math.min(#shape.tops - 1, math.floor(at))
	return shape.tops[i] + (shape.tops[i + 1] - shape.tops[i]) * (at - i)
end

return Saddles
