--!strict
-- Uploaded sound ids, for the chase (docs/CHASE.md, "Sounds"), the prize wheel
-- (docs/ANIMALS.md) and the mechanical bull (docs/TRAINING.md). The files are in assets/audio (original, made by the scripts
-- there). tools/upload_clips_and_sounds.ps1 uploads those that are still 0 and fills in
-- their number; it finds the file in the comment. A 0 means that sound is skipped.
return {
	StandoffWhistle = 130686519058263, -- assets/audio/standoff_whistle.ogg: the whistle as the standoff begins
	StandoffSting = 70498373393007, -- assets/audio/standoff_sting.ogg: the guitar hit as the animal bolts
	Wind = 97534124423507, -- assets/audio/wind_loop.ogg: looped desert wind under the standoff
	PosterWheel = 94161877614330, -- assets/audio/poster_wheel.ogg: the prize wheel's tick, stop and loss in one file
	BullBellowA = 107964819378637, -- assets/audio/bull_bellow_a.ogg: a long roar, when you are bucked off
	BullBellowB = 119045593672229, -- assets/audio/bull_bellow_b.ogg: a short angry one, on some bucks
	BullGrunt = 91346278881007, -- assets/audio/bull_grunt.ogg: a huff as a buck lands
	BullSnort = 106602156767091, -- assets/audio/bull_snort.ogg: two blasts of air, with the steam
	BullMachine = 99452834850748, -- assets/audio/bull_machine.ogg: looped motor while somebody rides
} :: { [string]: number }
