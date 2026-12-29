--!strict
-- The racer's own course round Farmerville (its way: Shared/Training/LongCourse), in the
-- look of the tier they own. Only on their screen: everyone else sees them on the oval.
--
--   local course = RaceCourse.new(tier, parent, s, ground)   put up from `s` on; the rest follows.
--                          `ground` is how high the ground under it is
--   course.follow(s, back?)   every frame: puts up what is ahead of `s`, and leaves up what
--                          is up to `back` studs behind it. At the finish the camera looks back
--
-- The farm world is all round it, so this is only the track, its fence, an arch at each
-- line, a bridge over each dirt path (Shared/Training/Bridges) and, not on a phone, the
-- tier's small scenery along the fence. The bridges are in the tier's materials, with its
-- own things on their piers and, not on a phone, strung between them. The track comes in
-- lengths that go round: what falls behind is used again ahead, so a race makes no new parts
-- once it is under way. Everything goes when `parent` is destroyed.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Bridges = require(Shared.Training.Bridges)
local Layout = require(Shared.Config.TrainingLayout)
local LongCourse = require(Shared.Training.LongCourse)
local Models = require(Shared.Training.Models)
local RaceSigns = require(Shared.Training.RaceSigns)
local Themes = require(Shared.Training.RaceThemes)

local PhoneMode = require(script.Parent.Parent.PhoneMode)

local RaceCourse = {}

local COUNT = 76 -- lengths all the way round; each has three lengths of fence on both sides
local LENGTH = LongCourse.LOOP / COUNT
local AHEAD, AHEAD_PHONE = 340, 250 -- studs of it that are up
local BEHIND = 30
local AT_ONCE = 5 -- lengths there from the first frame...
local PER_FRAME = 1 -- ...and new ones made in each frame after it
local DOWN = -LongCourse.HEIGHT -- the fence and the scenery stand on the ground, below the track
local NEAR, FAR = 13, 13.8 -- studs from the middle of the track to the small scenery, along the fence
local SMALL = 2 -- pieces of it on each side of a length
local ON_DECK = 0.36 -- how much the boards of a bridge lie above LongCourse.at without its HEIGHT
local BOARD = Color3.fromRGB(196, 150, 98)
local LINE_OUT = 1 -- how far out on the piers the poles of what is strung between them stand
local CHALK = Color3.fromRGB(240, 232, 212)

export type Course = { follow: (s: number, back: number?) -> (), ahead: number }

-- One thing in a length: `along` studs into it, `offset` studs to the left of the middle and
-- `long` studs of the way. `slab`: a piece of track, which stops where a bridge starts.
-- `flat`: a mark on the track, or on the boards.
type Thing = { move: (CFrame) -> (), along: number, offset: number, long: number, up: number, turn: number, loose: boolean, flat: boolean?, slab: Part? }
type Stretch = { Thing }

function RaceCourse.new(tier: number, parent: Instance, start: number, ground: number): Course
	local theme = Themes[tier]
	local terrain = Workspace.Terrain
	-- The first tier has the farm's own ground.
	local track = theme.track or { material = Enum.Material.Ground, colors = { terrain:GetMaterialColor(Enum.Material.Ground) } }
	local phone = PhoneMode.level() > 0
	local ahead = if phone then AHEAD_PHONE else AHEAD

	local folder = Instance.new("Folder")
	folder.Name = "RaceCourse"

	local function slab(name: string, size: Vector3, material: Enum.Material, color: Color3): Part
		local part = Instance.new("Part")
		part.Name = name
		part.Anchored = true
		part.CanCollide, part.CanTouch, part.CanQuery, part.CastShadow = false, false, false, false
		part.Size = size
		part.Material = material
		part.Color = color
		part.TopSurface = Enum.SurfaceType.Smooth
		part.Parent = folder
		return part
	end

	-- Where a race starts, and where it ends and the next one starts.
	for _, s in { 0, LongCourse.LENGTH } do
		local at = LongCourse.at(s) + Vector3.new(0, ground, 0)
		local arch = Models.race(tier, "Arch", at * CFrame.Angles(0, math.pi, 0) + Vector3.new(0, DOWN, 0), folder)
		if arch then
			RaceSigns.write(arch, theme.sign, theme.signColor)
		end
		local line = slab("Start", Vector3.new(Layout.TRACK_WIDTH, 0.06, 0.8), Enum.Material.SmoothPlastic, Color3.fromRGB(250, 246, 236))
		line.CFrame = at * CFrame.new(0, 0.11, 0)
	end

	-- The bridges stay up the whole race: there is one for each farm.
	for _, bridge in Bridges.LIST do
		local at = LongCourse.at(bridge.s)
		local base = at + Vector3.new(0, ground - at.Position.Y, 0)
		local model = Models.bridge(tier, bridge.model, base * CFrame.new(bridge.x, 0, bridge.z), folder)
		if model then
			-- A sill at each end: the track is laid in straight lengths and the bridge bends,
			-- so where they meet there would be a wedge of nothing. It is a hair above both, but
			-- below the chalk and the water of a puddle, or they would flicker.
			for _, far in { -1, 1 } do
				local sill = slab("Sill", Vector3.new(Layout.TRACK_WIDTH + 3.6, 0.3, 1.3), Enum.Material.Wood, track.colors[1]:Lerp(Color3.new(), 0.25))
				sill.CFrame = LongCourse.at(bridge.s + far * (Bridges.REACH + 0.2)) * CFrame.new(0, ground - 0.06, 0)
			end
			local pieces = { model }
			for _, side in { 1, -1 } do
				local tops = {}
				for i, far in { -1, 1 } do
					local s, offset, up = Bridges.pier(bridge, side, far)
					local top = LongCourse.at(s, offset)
					top += Vector3.new(0, ground + up - top.Position.Y, 0)
					local ornament = Models.race(tier, "BridgeTop", top * CFrame.Angles(0, math.pi, 0), folder)
					if ornament then
						table.insert(pieces, ornament)
					end
					tops[i] = (top * CFrame.new(-side * LINE_OUT, 0, 0)).Position
				end
				if not phone then
					local along = CFrame.lookAt((tops[1] + tops[2]) / 2, tops[2])
					Models.race(tier, "BridgeLine", along * CFrame.Angles(0, math.pi / 2, 0), folder)
				end
			end
			for _, piece in if phone then pieces else {} do
				for _, d in piece:GetDescendants() do
					if d:IsA("BasePart") then
						d.CastShadow = false
					end
				end
			end
			continue
		end
		-- Not imported yet: only boards, so that nobody runs on air.
		local count = 24
		local length = 2 * Bridges.REACH / count
		for i = 0, count - 1 do
			local board = slab("Board", Vector3.new(Layout.TRACK_WIDTH + 3.5, 0.5, length * 1.08), Enum.Material.Wood, BOARD)
			board.CFrame = LongCourse.lying(bridge.s - Bridges.REACH + (i + 0.5) * length, 0, length) * CFrame.new(0, ground - 0.19, 0)
		end
	end

	-- What goes round --------------------------------------------------------
	local up: { [number]: Stretch } = {} -- by number, counted from the start line
	local spare: { Stretch } = {}

	local function make(): Stretch
		local out: Stretch = {}
		local function part(p: Part, along: number, offset: number, high: number, track: boolean)
			table.insert(out, {
				move = function(cf)
					p.CFrame = cf
				end,
				along = along,
				offset = offset,
				long = p.Size.Z,
				up = high,
				turn = 0,
				loose = false,
				flat = not track,
				slab = if track then p else nil,
			})
		end
		local function model(m: Model?, along: number, offset: number, turn: number, loose: boolean)
			if m then
				local it: Model = m
				table.insert(out, {
					move = function(cf)
						it:PivotTo(cf)
					end,
					along = along,
					offset = offset,
					long = LENGTH / 3,
					up = DOWN,
					turn = turn,
					loose = loose,
				})
			end
		end
		for i = 0, 1 do
			-- A bit longer than its share, so a bend has no gaps; one a hair higher than
			-- the other, so the overlaps don't flicker.
			local color = track.colors[i % #track.colors + 1]
			part(slab("Track", Vector3.new(Layout.TRACK_WIDTH, 0.8, LENGTH / 2 * 1.12), track.material, color), (i + 0.5) * LENGTH / 2, 0, -0.34 + i * 0.015, true)
			for _, lane in { 0.5, 1.5, 2.5 } do
				local line = slab("Line", Vector3.new(0.24, 0.06, 4.5), if theme.track then Enum.Material.Neon else Enum.Material.SmoothPlastic, if theme.track then theme.glow else CHALK)
				line.Transparency = if theme.track then 0.35 else 0.25
				part(line, (i + 0.5) * LENGTH / 2, Layout.laneOffset(lane), 0.015, false)
			end
		end
		for _, side in { 1, -1 } do
			for i = 0, 2 do
				model(Models.race(tier, "Rail", CFrame.identity, folder), (i + 0.5) * LENGTH / 3, side * Layout.RAIL_OFFSET, math.pi / 2, false)
			end
			-- The first tier's is the farm's own flowers and bushes, which are there already.
			for _ = 1, if phone or tier == 1 then 0 else SMALL do
				model(Models.race(tier, "DecorB", CFrame.identity, folder), 0, side, 0, true)
			end
		end
		return out
	end

	-- A piece of track, less what of it a bridge takes the place of.
	local function layTrack(part: Part, s: number, long: number, up: number)
		local from, to = s - long / 2, s + long / 2
		local bridge = Bridges.between(from, to)
		if bridge then
			if bridge.s > s then
				to = math.max(from, bridge.s - Bridges.REACH)
			else
				from = math.min(to, bridge.s + Bridges.REACH)
			end
		end
		local left = to - from
		part.Transparency = if left < 0.1 then 1 else 0
		part.Size = Vector3.new(part.Size.X, part.Size.Y, math.max(left, 0.1))
		part.CFrame = LongCourse.at((from + to) / 2) + Vector3.new(0, ground + up, 0)
	end

	local function place(stretch: Stretch, index: number)
		local rng = Random.new(tier * 1000 + 500 + index % COUNT) -- the same each time round
		for _, thing in stretch do
			local along, offset, turn = thing.along, thing.offset, thing.turn
			if thing.loose then -- small scenery, on its own side
				along = rng:NextNumber(0, LENGTH)
				offset *= rng:NextNumber(NEAR, FAR)
				turn = rng:NextNumber(0, math.pi * 2)
			end
			local s = (index * LENGTH + along) % LongCourse.LOOP
			local up = thing.up
			if thing.slab then
				layTrack(thing.slab, s, thing.long, up)
				continue
			end
			local bridge = Bridges.between(s - 4, s + 4)
			if bridge and thing.loose then
				up -= 60 -- nowhere to stand: out of sight, under the ground
			elseif bridge and up < 0 then
				up += math.min(Bridges.height(s), ON_DECK) -- a fence that stands on the boards
			end
			local at = if thing.loose then LongCourse.at(s, offset) elseif thing.flat then LongCourse.resting(s, offset, thing.long) else LongCourse.lying(s, offset, thing.long)
			thing.move((at + Vector3.new(0, ground + up, 0)) * CFrame.Angles(0, turn, 0))
		end
	end

	local function follow(s: number, atOnce: number, back: number)
		local from, to = math.floor((s - BEHIND - back) / LENGTH), math.floor((s + ahead) / LENGTH)
		for index, stretch in up do
			if index < from or index > to then
				up[index] = nil
				table.insert(spare, stretch)
			end
		end
		for index = from, to do
			if up[index] then
				continue
			end
			local stretch = table.remove(spare, 1) -- the one that fell behind first
			if not stretch then
				if atOnce <= 0 then
					break
				end
				atOnce -= 1
				stretch = make()
			end
			up[index] = stretch :: Stretch
			place(stretch :: Stretch, index)
		end
	end

	follow(start, AT_ONCE, 0)
	folder.Parent = parent
	return {
		ahead = ahead,
		follow = function(s, back)
			follow(s, PER_FRAME, back or 0)
		end,
	}
end

return RaceCourse
