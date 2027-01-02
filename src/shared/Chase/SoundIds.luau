--!strict
-- Uploaded sound ids, for the chase (docs/CHASE.md, "Sounds"), the prize wheel
-- (docs/ANIMALS.md), the mechanical bull and the rooster race (docs/TRAINING.md). The files
-- are in assets/audio, made by the scripts there; the recordings behind some are listed in
-- assets/audio/recordings/SOURCES.md. tools/upload_clips_and_sounds.ps1 uploads those
-- that are still 0 and fills in their number; it finds the file in the comment. A 0
-- means that sound is skipped.
return {
	StandoffWhistle = 130686519058263, -- assets/audio/standoff_whistle.ogg: the whistle as the standoff begins
	StandoffSting = 70498373393007, -- assets/audio/standoff_sting.ogg: the guitar hit as the animal bolts
	ChaseMusic = 92765507235708, -- assets/audio/chase_music.ogg: looped bluegrass tune of a chase, from the bolt to the outcome
	ChaseMusic2 = 85613698090941, -- assets/audio/chase_music2.ogg: looped spaghetti western one, for every second chase
	CatchJingle = 135857281177348, -- assets/audio/catch_jingle.ogg: the jingle when you catch the animal
	Wind = 97534124423507, -- assets/audio/wind_loop.ogg: looped desert wind under the standoff
	PosterWheel = 94161877614330, -- assets/audio/poster_wheel.ogg: the prize wheel's tick, stop and loss in one file
	BullMooLong = 126934843347721, -- assets/audio/bull_moo_long.ogg: a long moo, when you are bucked off
	BullMooShort = 89650950331380, -- assets/audio/bull_moo_short.ogg: a short one, played softly on every buck
	BullMooShort2 = 105606021662757, -- assets/audio/bull_moo_short2.ogg: another; a buck plays any of the four
	BullMooShort3 = 82239288450144, -- assets/audio/bull_moo_short3.ogg: another; a buck plays any of the four
	BullMooShort4 = 113803706691684, -- assets/audio/bull_moo_short4.ogg: another; a buck plays any of the four
	BullSnort = 84546283627881, -- assets/audio/bull_snort.ogg: two blasts of air, with the steam
	BullMotor = 127281603223929, -- assets/audio/bull_motor.ogg: looped motor while somebody rides
	MusicFarm = 109595578433497, -- assets/audio/music_farm.ogg: looped background music of the farm world
	MusicMeadow = 120512685195066, -- assets/audio/music_meadow.ogg: looped, World 1's hub and meadow zones
	MusicJungle = 91161021442705, -- assets/audio/music_jungle.ogg: looped, World 1's jungle zones
	MusicSavannah = 87405076878689, -- assets/audio/music_savannah.ogg: looped, World 1's savannah zones
	RaceShot = 94897420538656, -- assets/audio/race_shot.ogg: the shot for "GO!" in the rooster race
	RaceMusic = 84544216202614, -- assets/audio/race_music.ogg: looped chase tune while you race
	RaceTornado = 106905909869790, -- assets/audio/race_tornado.ogg: looped gale, as loud as the race's tornado is near
	RaceHooves = 114072921919353, -- assets/audio/race_hooves.ogg: looped gallop of the race's stampede
	RaceEffects = 81913626474529, -- assets/audio/race_effects.ogg: the race's short sounds in one file (Config/RaceSounds.luau)
	RocketLaunch = 135202104263011, -- assets/audio/rocket_launch.ogg: the whole launch, from the hatch to the last of the roar
	RocketReturn = 118044853526451, -- assets/audio/rocket_return.ogg: the rocket comes back down and the roof shuts
	Frog = 102056984004712, -- assets/audio/animal_frog.ogg: all of the frog's sounds in one file (Config/AnimalVoices.luau)
	Duck = 77417546583951, -- assets/audio/animal_duck.ogg: all of the duck's sounds in one file (Config/AnimalVoices.luau)
	Chicken = 130167725582050, -- assets/audio/animal_chicken.ogg: all of the chicken's sounds in one file (Config/AnimalVoices.luau)
	Rabbit = 113488151171766, -- assets/audio/animal_rabbit.ogg: all of the rabbit's sounds in one file (Config/AnimalVoices.luau)
	Turkey = 110208447829329, -- assets/audio/animal_turkey.ogg: all of the turkey's sounds in one file (Config/AnimalVoices.luau)
	Sheep = 75630081890211, -- assets/audio/animal_sheep.ogg: all of the sheep's sounds in one file (Config/AnimalVoices.luau)
	Goat = 126517065991446, -- assets/audio/animal_goat.ogg: all of the goat's sounds in one file (Config/AnimalVoices.luau)
	Pig = 76991524358010, -- assets/audio/animal_pig.ogg: all of the pig's sounds in one file (Config/AnimalVoices.luau)
	Llama = 76239510111950, -- assets/audio/animal_llama.ogg: all of the llama's sounds in one file (Config/AnimalVoices.luau)
	Donkey = 93642660782256, -- assets/audio/animal_donkey.ogg: all of the donkey's sounds in one file (Config/AnimalVoices.luau)
	Emu = 135283941316600, -- assets/audio/animal_emu.ogg: all of the emu's sounds in one file (Config/AnimalVoices.luau)
	Cow = 91388221348078, -- assets/audio/animal_cow.ogg: all of the cow's sounds in one file (Config/AnimalVoices.luau)
	Horse = 80639305397845, -- assets/audio/animal_horse.ogg: all of the horse's sounds in one file (Config/AnimalVoices.luau)
	Ostrich = 93900959141823, -- assets/audio/animal_ostrich.ogg: all of the ostrich's sounds in one file (Config/AnimalVoices.luau)
	Buffalo = 84804734315683, -- assets/audio/animal_buffalo.ogg: all of the buffalo's sounds in one file (Config/AnimalVoices.luau)
	TreeFrog = 104800023016174, -- assets/audio/animal_treefrog.ogg: all of the tree frog's sounds in one file (Config/AnimalVoices.luau)
	Toucan = 136804140197362, -- assets/audio/animal_toucan.ogg: all of the toucan's sounds in one file (Config/AnimalVoices.luau)
	Sloth = 83741307263839, -- assets/audio/animal_sloth.ogg: all of the sloth's sounds in one file (Config/AnimalVoices.luau)
	Lemur = 101477356318499, -- assets/audio/animal_lemur.ogg: all of the lemur's sounds in one file (Config/AnimalVoices.luau)
	Koala = 93040192024783, -- assets/audio/animal_koala.ogg: all of the koala's sounds in one file (Config/AnimalVoices.luau)
	Iguana = 102436885293941, -- assets/audio/animal_iguana.ogg: all of the iguana's sounds in one file (Config/AnimalVoices.luau)
	Armadillo = 91809668227084, -- assets/audio/animal_armadillo.ogg: all of the armadillo's sounds in one file (Config/AnimalVoices.luau)
	Warthog = 123850200359077, -- assets/audio/animal_warthog.ogg: all of the warthog's sounds in one file (Config/AnimalVoices.luau)
	Baboon = 137502116695042, -- assets/audio/animal_baboon.ogg: all of the baboon's sounds in one file (Config/AnimalVoices.luau)
	Vulture = 97218178950216, -- assets/audio/animal_vulture.ogg: all of the vulture's sounds in one file (Config/AnimalVoices.luau)
	Tiger = 98038696877393, -- assets/audio/animal_tiger.ogg: all of the tiger's sounds in one file (Config/AnimalVoices.luau)
	Flamingo = 0, -- assets/audio/animal_flamingo.ogg: all of the flamingo's sounds in one file (Config/AnimalVoices.luau)
	Macaque = 0, -- assets/audio/animal_macaque.ogg: all of the macaque's sounds in one file (Config/AnimalVoices.luau)
	Gorilla = 0, -- assets/audio/animal_gorilla.ogg: all of the gorilla's sounds in one file (Config/AnimalVoices.luau)
	Anaconda = 0, -- assets/audio/animal_anaconda.ogg: all of the anaconda's eating and drinking sounds in one file (Config/AnimalVoices.luau)
	Meerkat = 0, -- assets/audio/animal_meerkat.ogg: all of the meerkat's sounds in one file (Config/AnimalVoices.luau)
	GiantTortoise = 0, -- assets/audio/animal_gianttortoise.ogg: all of the giant tortoise's sounds in one file (Config/AnimalVoices.luau)
	Hippo = 0, -- assets/audio/animal_hippo.ogg: all of the hippo's sounds in one file (Config/AnimalVoices.luau)
	Crocodile = 0, -- assets/audio/animal_crocodile.ogg: all of the crocodile's sounds in one file (Config/AnimalVoices.luau)
	KomodoDragon = 0, -- assets/audio/animal_komododragon.ogg: all of the Komodo dragon's sounds in one file (Config/AnimalVoices.luau)
	Jaguar = 0, -- assets/audio/animal_jaguar.ogg: all of the jaguar's sounds in one file (Config/AnimalVoices.luau)
} :: { [string]: number }
