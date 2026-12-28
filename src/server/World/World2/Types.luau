--!strict
-- What a zone's module (Zone1 to Zone9) returns, and what its `build` gets.
local World2Layout = require(game:GetService("ReplicatedStorage").Shared.Config.World2Layout)

export type Options = {
	scale: number?,
	sink: number?, -- studs into the floor
	bottom: number?, -- `hang` only: its lowest point is this high above the floor, however far up its top goes
	lamp: boolean?, -- false: its glowing parts shine but light nothing up
	flat: boolean?, -- true: walk through it and over it
}
export type Prop = {
	name: string,
	count: number,
	r: number, -- room it takes, studs from its middle
	near: number?, -- only this close to the wall, so the middle stays open to run in
	inward: boolean?, -- its front faces the trail
	row: number?, -- built as a run of this many pieces side by side...
	step: number?, -- ...this far apart
	scale: NumberRange?,
	lamp: boolean?,
	flat: boolean?,
}
-- Local coordinates everywhere (World2Layout).
export type Kit = {
	put: (name: string, x: number, z: number, yaw: number?, opts: Options?) -> Model?, -- on the floor
	hang: (name: string, x: number, z: number, yaw: number, opts: Options?) -> Model?, -- from the ceiling
	take: (x: number, z: number, r: number) -> (), -- nothing else goes here
	free: (x: number, z: number, r: number) -> boolean,
	open: (x: number, z: number, r: number) -> boolean, -- free, off the trail, clear of gates and tunnels
	facing: (dx: number, dz: number) -> number, -- the yaw that looks this way
	lamp: (part: BasePart, color: Color3, range: number, brightness: number?) -> (),
	groundY: (x: number, z: number) -> number,
	headroom: (x: number, z: number) -> number,
	layout: typeof(World2Layout),
	folder: Folder, -- for parts of your own
	rng: Random,
}
export type Scenery = {
	look: { ambient: Color3, haze: Color3, density: number, tint: Color3 }, -- light and air
	floor: Enum.Material,
	patch: Enum.Material?, -- in soft patches on the floor
	beyond: { along: number, floor: Enum.Material, patch: Enum.Material? }?, -- another floor from `along` studs in
	wall: Enum.Material, -- and ceiling
	skin: string?, -- its gate, wall rocks and tunnels, from SKINS in init.luau; the look of its area if left out
	props: { Prop },
	hanging: { { name: string, count: number, r: number, scale: NumberRange?, lamp: boolean? } }?, -- from the ceiling
	small: { [string]: number }, -- low things all over the floor, and how often
	smallCount: number,
	acrossTrail: { { name: string, along: number, r: number?, scale: number?, lamp: boolean? } }?, -- stands over the trail, `along` studs in
	keepWall: { { side: number, along: number, room: number } }?, -- no wall rocks here: `build` puts something in the wall
	closesEnd: boolean?, -- Zone 9: its `build` closes the far end of the valley
	build: ((kit: Kit, zone: World2Layout.Zone) -> ())?,
}

return {}
