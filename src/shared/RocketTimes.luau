--!strict
-- The clock of the rocket's launch, in seconds from the moment its passenger lets go of E. The clips
-- (assets/animation/rocket_rig.py) and the sounds (assets/audio/make_rocket_audio.py) are made to it:
-- after changing a time here, change it there and make them again. tests/rocket checks the clips.
return {
	HATCH_OPEN = 0.2,
	WALK_IN = 1.0, -- the leaves are out of the way
	HATCH_SHUT = 3.2,
	ABOARD = 4.2, -- the hatch is shut: from here the server holds the passenger
	IGNITE = 4.5,
	DOORS_OPEN = 5.0, -- the doors in the roof
	FULL = 8.5,
	DOORS_WIDE = 11.0,
	LIFTOFF = 11.5,
	DARK = 16.0, -- the passenger's screen begins to go black...
	GONE = 17.0, -- ...and the trip goes on, or is over
	BACK = 19.0, -- for those who stayed: the rocket comes down again
	LANDED = 25.5,
	DOORS_SHUT = 26.0,
	LAST = 30.0,
}
