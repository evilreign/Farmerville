-- The pictures of the paths, seen from above, made in Blender (assets/blender/path_sheets.py,
-- assets/textures/Path_*.png). Each is the number of the uploaded image.
-- Models/PathSurface.luau draws the paths with them.
export type Picture = { id: string }

local PathPictures = {
	seam = "138020285080754", -- Path_seam.png

	path_dirt = { id = "111377037069667" }, -- Path_path_dirt.png, and so on
	land_path_gravel = { id = "104054399662843" },
	land_path_cobble = { id = "113346638732022" },
	land_path_flagstone = { id = "82701768083974" },
	land_path_boardwalk = { id = "84198077608166" },
	path_brick = { id = "105763124798083" },
	path_log = { id = "114656035251327" },
	path_mosaic = { id = "75146208761628" },
	path_brook = { id = "122142774622216" },
	path_cogs = { id = "104345986810489" },
	path_dragon = { id = "136070492089174" },
}

return PathPictures
