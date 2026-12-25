--!strict
-- Uploaded asset ids of the player and bull clips: the chase and Shared.Clips.
--
-- Studio plays the clips straight from their data (Shared.Chase.ClipBuilder), so
-- there a 0 doesn't show. A live game can only play uploaded ones: with a 0 the
-- bull stands still and the player moves without that clip.
-- tools/upload_clips_and_sounds.ps1 uploads what is new or changed and fills in the
-- numbers (docs/CHASE.md, "Publishing").
return {
	Chase_Notice = 126150163710105,
	Chase_Standoff = 138749771855821,
	Chase_Launch = 125632580748078,
	Chase_Sprint = 90413239396151,
	Chase_Sprint_B = 88288761184680,
	Chase_Boost = 71713117655193,
	Chase_Dash = 82589287761140,
	Chase_Stumble = 115928836274579,
	Chase_Dive = 105604277026171,
	Chase_Leap = 102219100802012,
	Chase_Hold = 89661093404607,
	Chase_Tug = 82711853401084,
	Chase_Victory = 129821181160646,
	Chase_Victory_B = 92236506086479,
	Chase_Lasso = 104526457791101,
	Chase_Fail = 127774360541594,
	Chase_Brace = 91579067004363,
	Chase_Heave = 108671257991150,
	Chase_Slip = 121646878465951,
	LevelUp_Strength = 131469669218847,
	LevelUp_Speed = 129878326650622,
	Train_Tired = 129373385255172,
	Train_Set = 106339268865477,
	Train_Hurdle = 100373942414012,
	Ride_Sit = 137759596122185,
	Ride_Slip1 = 125580229036776,
	Ride_Slip2 = 77244948428358,
	Ride_Slip3 = 99854399628659,
	Ride_WhipUp = 71485404983693,
	Ride_WhipDown = 136584889989240,
	Ride_WhipLeft = 86523263232073,
	Ride_WhipRight = 133331170046877,
	Ride_Fall = 75134166840945,
	Ride_Win = 109330539178163,
	Bull_Idle = 101819473225088,
	Bull_Eyes = 134088843625778,
	Bull_Ride = 81964786338652,
	Bull_BuckUp = 85766199218734,
	Bull_BuckDown = 86861605815175,
	Bull_BuckLeft = 73644077090401,
	Bull_BuckRight = 132747674357620,
	Bull_Snort = 133926748599758,
	Bull_Spin = 73594470050376,
	Bull_Change = 128733000743094,
} :: { [string]: number }
