--!strict
-- Uploaded sound ids for the chase (docs/CHASE.md, "Sounds"). The files are in
-- assets/audio (original, made by assets/audio/make_standoff_audio.py). Upload
-- each .ogg in Studio (Asset Manager > Bulk Import, or the Creator Dashboard),
-- then paste its number here. A 0 means that sound is skipped.
return {
	StandoffWhistle = 0, -- assets/audio/standoff_whistle.ogg: the whistle as the standoff begins
	StandoffSting = 0, -- assets/audio/standoff_sting.ogg: the guitar hit as the animal bolts
	Wind = 0, -- assets/audio/wind_loop.ogg: looped desert wind under the standoff
} :: { [string]: number }
