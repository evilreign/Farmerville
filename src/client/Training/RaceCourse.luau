--!strict
-- The long course on the racer's own screen (its shape: Shared/Training/LongCourse), in the
-- look of the tier they own. Nobody else has it: they see the racer on the oval.
--
--   local course = RaceCourse.new(tier, parent)   the start of it; the rest follows
--   course.follow(s)       every frame: puts up what is ahead of `s`
--   course.back()          the racer ran over the line into the next race: the course is
--                          put up as it is `LENGTH` studs earlier, which looks the same
--
-- The track, the fence and the small scenery come in lengths that go round: what falls
-- behind is used again ahead, so a race makes no new parts once it is under way. The big
-- scenery and the ground stay put. Everything goes when `parent` is destroyed.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Assets = require(Shared.Util.Assets)
local Layout = require(Shared.Config.TrainingLayout)
local LongCourse = require(Shared.Training.LongCourse)
local Models = require(Shared.Training.Models)
local RaceSigns = require(Shared.Training.RaceSigns)
local Themes = require(Shared.Training.RaceThemes)

local PhoneMode = require(script.Parent.Parent.PhoneMode)

local RaceCourse = {}

local COUNT = 38 -- lengths in one race; each has three lengths of fence on both sides
local LENGTH = LongCourse.LENGTH / COUNT
local AHEAD, AHEAD_PHONE = 340, 250 -- studs of it that are up
local BEHIND = 30
local AT_ONCE = 5 -- lengths there from the first frame...
local PER_FRAME = 1 -- ...and new ones made in each frame after it
local GROUND = -0.2 -- the ground is this much lower than the track, or the two flicker far off
local TILE = 2048 -- the largest a part can be
local BIG_EVERY, BIG_EVERY_PHONE = 22, 34 -- studs between two pieces of big scenery
local SMALL = 2 -- pieces of small scenery on each side of a length; one on a phone
local CHALK = Color3.fromRGB(240, 232, 212)

export type Course = { follow: (s: number) -> (), back: () -> (), ahead: number }

-- One thing in a length: `along` studs into it, `offset` studs to the left of the middle.
type Thing = { move: (CFrame) -> (), along: number, offset: number, up: number, turn: number, loose: boolean }
type Stretch = { Thing }

function RaceCourse.new(tier: number, parent: Instance): Course
	local theme = Themes[tier]
	local terrain = Workspace.Terrain
	-- The first tier has the farm's own ground.
	local track = theme.track or { material = Enum.Material.Ground, colors = { terrain:GetMaterialColor(Enum.Material.Ground) } }
	local ground = theme.infield or { material = Enum.Material.LeafyGrass, color = terrain:GetMaterialColor(Enum.Material.LeafyGrass) }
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

	-- On a phone the scenery throws no shadows: they cost as much as the thing itself.
	local function scenery(model: Model?): Model?
		if model and phone then
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") then
					d.CastShadow = false
				end
			end
		end
		return model
	end

	-- What stays put ---------------------------------------------------------
	local first = LongCourse.at(0).Position
	for x = 0, 1 do
		for z = 0, 1 do
			local tile = slab("Ground", Vector3.new(TILE, 4, TILE), ground.material, ground.color)
			tile.Position = first + Vector3.new((x - 0.5) * TILE, GROUND - 2, TILE / 3 - (z + 0.5) * TILE)
		end
	end
	for _, s in { 0, LongCourse.LENGTH } do
		local at = LongCourse.at(s)
		local arch = Models.race(tier, "Arch", at * CFrame.Angles(0, math.pi, 0) + Vector3.new(0, GROUND, 0), folder)
		if arch then
			RaceSigns.write(arch, theme.sign, theme.signColor)
		end
		local line = slab("Start", Vector3.new(Layout.TRACK_WIDTH, 0.06, 0.8), Enum.Material.SmoothPlastic, Color3.fromRGB(250, 246, 236))
		line.CFrame = at * CFrame.new(0, 0.11, 0)
	end
	-- Big scenery on both sides, larger the further off it is.
	local around = math.floor(LongCourse.LENGTH / (if phone then BIG_EVERY_PHONE else BIG_EVERY))
	for i = 0, math.ceil(around * (1 + ahead / LongCourse.LENGTH)) do
		local rng = Random.new(tier * 1000 + i % around) -- the same again after the finish
		local side = if i % 2 == 0 then 1 else -1
		local far = rng:NextNumber()
		local s = (i + rng:NextNumber(0.1, 0.9)) * LongCourse.LENGTH / around
		local spot = LongCourse.at(s, side * (38 + 90 * far)).Position + Vector3.new(0, GROUND, 0)
		if tier == 1 then
			scenery(Assets.place("Trees", rng, spot, { scaleRange = NumberRange.new(0.8, 1.2), parent = folder }))
		else
			-- Its front is towards the track, more or less.
			local facing = LongCourse.at(s).Rotation * CFrame.Angles(0, -side * math.pi / 2 + rng:NextNumber(-0.5, 0.5), 0)
			local model = scenery(Models.race(tier, "DecorA", CFrame.new(spot) * facing, folder))
			if model then
				model:ScaleTo(model:GetScale() * (1.3 + 2.2 * far))
			end
		end
	end

	-- What goes round --------------------------------------------------------
	local up: { [number]: Stretch } = {} -- by number, counted from the start line
	local spare: { Stretch } = {}

	local function make(): Stretch
		local out: Stretch = {}
		local function part(p: Part, along: number, offset: number, high: number)
			table.insert(out, {
				move = function(cf)
					p.CFrame = cf
				end,
				along = along,
				offset = offset,
				up = high,
				turn = 0,
				loose = false,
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
					up = GROUND,
					turn = turn,
					loose = loose,
				})
			end
		end
		for i = 0, 1 do
			-- A bit longer than its share, so a bend has no gaps; one a hair higher than
			-- the other, so the overlaps don't flicker.
			local color = track.colors[i % #track.colors + 1]
			part(slab("Track", Vector3.new(Layout.TRACK_WIDTH, 0.8, LENGTH / 2 * 1.12), track.material, color), (i + 0.5) * LENGTH / 2, 0, -0.34 + i * 0.015)
			for _, lane in { 0.5, 1.5, 2.5 } do
				local line = slab("Line", Vector3.new(0.24, 0.06, 4.5), if theme.track then Enum.Material.Neon else Enum.Material.SmoothPlastic, if theme.track then theme.glow else CHALK)
				line.Transparency = if theme.track then 0.35 else 0.25
				part(line, (i + 0.5) * LENGTH / 2, Layout.laneOffset(lane), 0.09)
			end
		end
		for _, side in { 1, -1 } do
			for i = 0, 2 do
				model(Models.race(tier, "Rail", CFrame.identity, folder), (i + 0.5) * LENGTH / 3, side * Layout.RAIL_OFFSET, math.pi / 2, false)
			end
			for i = 1, if phone then 1 else SMALL do
				local small = if tier == 1
					then Assets.place(if i % 2 == 1 then "Bushes" else "Flowers", Random.new(#folder:GetChildren()), Vector3.new(), { parent = folder })
					else Models.race(tier, "DecorB", CFrame.identity, folder)
				model(scenery(small), 0, side, 0, true)
			end
		end
		return out
	end

	local function place(stretch: Stretch, index: number)
		local rng = Random.new(tier * 1000 + 500 + index % COUNT) -- the same again after the finish
		for _, thing in stretch do
			local along, offset, turn = thing.along, thing.offset, thing.turn
			if thing.loose then -- small scenery, on its own side
				along = rng:NextNumber(0, LENGTH)
				offset *= rng:NextNumber(15, 32)
				turn = rng:NextNumber(0, math.pi * 2)
			end
			thing.move(LongCourse.at(index * LENGTH + along, offset) * CFrame.new(0, thing.up, 0) * CFrame.Angles(0, turn, 0))
		end
	end

	local function follow(s: number, atOnce: number)
		local from, to = math.floor((s - BEHIND) / LENGTH), math.floor((s + ahead) / LENGTH)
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
			local stretch = table.remove(spare)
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

	follow(0, AT_ONCE)
	folder.Parent = parent
	return {
		ahead = ahead,
		follow = function(s)
			follow(s, PER_FRAME)
		end,
		back = function()
			local before = up
			up = {}
			for index, stretch in before do
				up[index - COUNT] = stretch
				place(stretch, index - COUNT)
			end
		end,
	}
end

return RaceCourse
