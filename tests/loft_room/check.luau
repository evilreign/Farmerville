-- The barn's loft is open up to the roof: no beams or trusses cross it, in any barn.
--   lune run tests/loft_room/check.luau
-- 1. Builds every barn (Models/Barn.luau) and looks for parts in the loft's room.
-- 2. No post or beam stands in a ground-floor doorway, just inside the wall.
-- 3. The room that BarnPen gives an animal of some height is under the roof that is built.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local V3, V2 = roblox.Vector3, roblox.Vector2

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local anything: any
anything = setmetatable({}, {
	__index = function()
		return anything
	end,
	__call = function()
		return anything
	end,
	__newindex = function() end,
})

-- Every part that the barn is built of: { name, cf, size }.
local parts: { any } = {}
local function keep(props: any): any
	local size = props.Size or V3.new(props.Diameter, props.Height or props.Diameter, props.Diameter)
	table.insert(parts, { name = props.Name or "Part", cf = props.CFrame, size = size })
	return anything
end
local Build = setmetatable({
	part = keep,
	wedge = keep,
	cylinder = keep,
	ball = keep,
	vary = function(color)
		return color
	end,
	beam = function(a, b, props)
		table.insert(parts, { name = props.Name or "Beam", cf = roblox.CFrame.lookAt((a + b) / 2, b), size = V3.new(props.Width, props.Thickness, (b - a).Magnitude) })
		return anything
	end,
}, { __index = anything })

local random = {
	NextNumber = function(_, low, high)
		return if low then (low + high) / 2 else 0.5
	end,
	NextInteger = function(_, low)
		return low
	end,
}
local loaded: { [string]: any } = {
	["src/shared/Util/Build"] = Build,
	["src/shared/Util/Assets"] = { get = function() end },
	["src/shared/Models/Well"] = { position = function()
		return V3.new(0, 0, 0)
	end, build = function() end },
}
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
		end,
	})
end
local function load(path: string): any
	if loaded[path] == nil then
		loaded[path] = luau.load(luau.compile(fs.readFile(path .. ".luau")), {
			debugName = path,
			environment = {
				script = node(path),
				require = function(n)
					return load(n.path)
				end,
				Vector3 = V3, Vector2 = V2, CFrame = roblox.CFrame, Color3 = roblox.Color3, Enum = roblox.Enum,
				Random = { new = function()
					return random
				end }, Instance = anything, game = anything, workspace = anything, NumberSequence = anything, ColorSequence = anything,
			},
		})()
	end
	return loaded[path]
end

local Progression = load("src/shared/Config/Progression")
local BarnPen = load("src/shared/BarnPen")
local Barn = load("src/shared/Models/Barn")
local model = { SetAttribute = function() end }

for _, tier in Progression.BARN_TIERS do
	table.clear(parts)
	Barn.build(model, tier, random)
	local G, U, W, D = tier.groundHeight, tier.upperHeight, tier.width, tier.depth
	local left = -tier.penDepth / 2 -- the middle of the building
	local barn = { x = 0, z = 0, yaw = 0 }
	-- Points where the head or the back of an animal may be, half a stud under the most it may
	-- have (BarnPen.upperRect). The lanterns hang by the side walls.
	local points = {}
	local top = G + U + BarnPen.roofRise(tier, 0)
	for height = 4, top - G, 0.8 do
		if BarnPen.fitsUpper(tier, height, 1) then
			local rect = BarnPen.upperRect(barn, tier, height)
			for i = 0, 24 do
				local x = rect.x - rect.sx / 2 + rect.sx * i / 24
				if W / 2 - math.abs(x - left) > 3 then
					table.insert(points, V2.new(x, G + height))
				end
			end
		end
	end
	local hit: string? = nil
	for _, part in parts do
		-- Does a line along the loft at one of those points go through it?
		local half = part.size / 2
		local way = part.cf:VectorToObjectSpace(V3.new(0, 0, 1))
		for _, p in points do
			local from = part.cf:PointToObjectSpace(V3.new(p.X, p.Y, 0))
			local low, high = -D / 2 + 1.5, D / 2 - 1.5
			for _, axis in { "X", "Y", "Z" } do
				if math.abs(way[axis]) < 1e-6 then
					high = if math.abs(from[axis]) < half[axis] then high else -math.huge
				else
					local a, b = (-half[axis] - from[axis]) / way[axis], (half[axis] - from[axis]) / way[axis]
					low, high = math.max(low, math.min(a, b)), math.min(high, math.max(a, b))
				end
			end
			if high - low > 0.01 then
				hit = string.format("%s at %.1f, %.1f, %.1f", part.name, p.X - left, p.Y - G, (low + high) / 2)
				break
			end
		end
		if hit then
			break
		end
	end
	-- The room of each doorway from the wall's inner face to 3 studs in, above the sill.
	local blocked: string? = nil
	local doors = BarnPen.doors(barn, tier)
	for _, door in doors do
		for _, part in parts do
			local half = part.size / 2
			local middle = V3.new(door.centre.X, door.height / 2, door.centre.Y)
			if (part.cf.Position - middle).Magnitude > half.Magnitude + door.half + door.height / 2 + 3 then
				continue -- nowhere near
			end
			for i = 0, 20 do
				local along = door.centre + door.along * (door.half - 0.1) * (i / 10 - 1)
				for inside = 1.1, 3, 0.2 do
					local p = along - door.out * inside
					for y = 1, door.height - 0.2, 0.4 do
						local q = part.cf:PointToObjectSpace(V3.new(p.X, y, p.Y))
						if math.abs(q.X) < half.X and math.abs(q.Y) < half.Y and math.abs(q.Z) < half.Z then
							blocked = string.format("%s in %s", part.name, door.name)
						end
					end
				end
			end
		end
	end
	check(tier.name .. ": every doorway is clear", blocked == nil and #doors >= 3, blocked)
	local most = 0
	while BarnPen.fitsUpper(tier, most + 0.1, 4) do
		most += 0.1
	end
	check(string.format("%s: nothing hangs in the loft", tier.name), hit == nil and #parts > 200 and #points > 100, hit or string.format("animals up to %.1f studs, %.1f before", most, U - 1))
	check("and it is as roomy as before by the walls", BarnPen.upperRect(barn, tier, U - 1).sx == BarnPen.upperRect(barn, tier).sx)
end

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
