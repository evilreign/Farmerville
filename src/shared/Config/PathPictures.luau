-- The pictures of the paths, seen from above, made in Blender (assets/blender/path_sheets.py,
-- assets/textures/Path_*.png). Each is the number of the uploaded image. While any of them is "",
-- paths are the single tiles they were before (Models/PathSurface.luau).
--
-- `turned` is the same picture upside down, for the two that don't look the same that way.
export type Picture = { id: string, turned: string? }

local PathPictures = {
	seam = "", -- Path_seam.png

	path_dirt = { id = "" }, -- Path_path_dirt.png, and so on
	land_path_gravel = { id = "" },
	land_path_cobble = { id = "" },
	land_path_flagstone = { id = "" },
	land_path_boardwalk = { id = "" },
	path_brick = { id = "" },
	path_log = { id = "" },
	path_mosaic = { id = "" },
	path_brook = { id = "" },
	path_cogs = { id = "", turned = "" }, -- Path_path_cogs.png, Path_path_cogs_turned.png
	path_dragon = { id = "", turned = "" },
}

return PathPictures
