-- The pictures of the paths, seen from above, made in Blender (assets/blender/path_sheets.py,
-- assets/textures/Path_*.png). Each is the number of the uploaded image.
-- Models/PathSurface.luau draws the paths with them.
--
-- `turned` is the same picture upside down, for the two that don't look the same that way.
export type Picture = { id: string, turned: string? }

local PathPictures = {
	seam = "138020285080754", -- Path_seam.png

	path_dirt = { id = "111377037069667" }, -- Path_path_dirt.png, and so on
	land_path_gravel = { id = "104054399662843" },
	land_path_cobble = { id = "131734553626832" },
	land_path_flagstone = { id = "82701768083974" },
	land_path_boardwalk = { id = "84198077608166" },
	path_brick = { id = "105763124798083" },
	path_log = { id = "114656035251327" },
	path_mosaic = { id = "75146208761628" },
	path_brook = { id = "122142774622216" },
	path_cogs = { id = "85578024140706", turned = "107856752573969" }, -- Path_path_cogs.png, Path_path_cogs_turned.png
	path_dragon = { id = "136070492089174", turned = "74033201964438" },
}

return PathPictures
