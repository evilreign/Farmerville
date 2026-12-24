--!strict
-- Uploaded sound ids, for the chase (docs/CHASE.md, "Sounds") and the prize wheel
-- (docs/ANIMALS.md). The files are in assets/audio (original, made by the scripts
-- there). Upload each .ogg in Studio (Asset Manager > Bulk Import, or the Creator Dashboard),
-- then paste its number here. A 0 means that sound is skipped.
return {
	StandoffWhistle = 130686519058263, -- assets/audio/standoff_whistle.ogg: the whistle as the standoff begins
	StandoffSting = 70498373393007, -- assets/audio/standoff_sting.ogg: the guitar hit as the animal bolts
	Wind = 97534124423507, -- assets/audio/wind_loop.ogg: looped desert wind under the standoff
	PosterWheel = 94161877614330, -- assets/audio/poster_wheel.ogg: the prize wheel's tick, stop and loss in one file
} :: { [string]: number }
