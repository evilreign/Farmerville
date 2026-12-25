--!strict
-- Uploaded asset ids of the player and bull clips: the chase and Shared.Clips.
--
-- Studio plays the clips straight from their data (Shared.Chase.ClipBuilder), so
-- there a 0 doesn't show. A live game can only play uploaded ones: with a 0 the
-- bull stands still and the player moves without that clip.
-- tools/upload_clips_and_sounds.ps1 uploads what is new or changed and fills in the
-- numbers (docs/CHASE.md, "Publishing").
return {
	Chase_Notice = 0,
	Chase_Standoff = 0,
	Chase_Launch = 0,
	Chase_Sprint = 0,
	Chase_Sprint_B = 0,
	Chase_Boost = 0,
	Chase_Dash = 0,
	Chase_Stumble = 0,
	Chase_Dive = 0,
	Chase_Leap = 0,
	Chase_Hold = 0,
	Chase_Tug = 0,
	Chase_Victory = 0,
	Chase_Victory_B = 0,
	Chase_Lasso = 0,
	Chase_Fail = 0,
	Chase_Brace = 0,
	Chase_Heave = 0,
	Chase_Slip = 0,
	LevelUp_Strength = 0,
	LevelUp_Speed = 0,
	Train_Tired = 0,
	Train_Set = 0,
	Train_Hurdle = 0,
	Ride_Sit = 0,
	Ride_Slip1 = 0,
	Ride_Slip2 = 0,
	Ride_Slip3 = 0,
	Ride_WhipUp = 0,
	Ride_WhipDown = 0,
	Ride_WhipLeft = 0,
	Ride_WhipRight = 0,
	Ride_Fall = 0,
	Ride_Win = 0,
	Bull_Idle = 0,
	Bull_Eyes = 0,
	Bull_Ride = 0,
	Bull_BuckUp = 0,
	Bull_BuckDown = 0,
	Bull_BuckLeft = 0,
	Bull_BuckRight = 0,
	Bull_Snort = 0,
	Bull_Spin = 0,
	Bull_Change = 0,
} :: { [string]: number }
