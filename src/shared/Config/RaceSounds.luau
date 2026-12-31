--!strict
-- Made by assets/audio/make_race_sounds.py; change it there. Where each sound of the chicken run is in
-- race_effects.ogg, in seconds: { from, to }. The file's id is RaceEffects in Shared/Chase/SoundIds.luau.
return {
	count = { { 0.350, 0.870 } },
	jump = { { 1.100, 1.784 }, { 2.014, 2.650 }, { 2.880, 3.539 } },
	land = { { 3.769, 4.289 } },
	corn = { { 4.519, 5.339 } },
	perfect = { { 5.569, 6.789 } },
	close = { { 7.019, 8.039 } },
	hot = { { 8.269, 9.689 } },
	hurdle = { { 9.919, 10.739 }, { 10.969, 11.789 } },
	bale = { { 12.019, 12.939 } },
	mud = { { 13.169, 13.889 }, { 14.119, 14.839 } },
	crack = { { 15.069, 15.889 }, { 16.119, 16.939 }, { 17.169, 17.989 } },
	thunder = { { 18.219, 21.689 }, { 21.919, 25.702 } },
	warn = { { 25.932, 27.452 } },
	crow = { { 27.682, 30.252 } },
	cheer = { { 30.482, 34.052 } },
} :: { [string]: { { number } } }
