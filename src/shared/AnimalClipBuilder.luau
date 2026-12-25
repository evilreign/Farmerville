--!strict
-- Builds an animal's clips in Studio from the clip data in the repo, so the
-- clips never have to be imported by hand.
--
-- assets/blender/clips_to_data.py writes every exported clip as a text file
-- under src/server/AnimalClipData/<Species>/<Clip>.txt (a StringValue in
-- ServerScriptService.Server.AnimalClipData). Animals.sortImported() calls
-- AnimalClipBuilder.build() with that text and the imported model's bones and
-- gets back an ordinary CurveAnimation: it plays through the Animator, opens
-- in the Animation Editor, and saves with the place like any other clip.
--
-- The clip is fitted to the bones Studio actually made. The data holds each
-- bone's rest pose as Blender exported it; comparing that with the imported
-- bones gives, per bone, the fixed turn the importer applied to its axes,
-- and every frame is converted with it. So it doesn't matter how the
-- importer orients bones, only that it keeps their positions.

local AnimalClipBuilder = {}

export type Bone = { name: string, parent: number, rest: CFrame, animated: boolean }
export type Clip = {
	fps: number,
	frames: number,
	looped: boolean,
	bones: { Bone },
	top: CFrame,
	-- frame -> bone index -> local transform (glTF space), animated bones only
	locals: { { [number]: CFrame } },
}

local B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local decodeTable: { [number]: number } = {}
for i = 1, #B64 do
	decodeTable[string.byte(B64, i)] = i - 1
end

local function base64(text: string): buffer
	text = string.gsub(text, "[^%w%+/=]", "")
	local pad = 0
	if string.sub(text, -2) == "==" then
		pad = 2
	elseif string.sub(text, -1) == "=" then
		pad = 1
	end
	local n = #text // 4 * 3 - pad
	local out = buffer.create(n)
	local o = 0
	for i = 1, #text, 4 do
		local a = decodeTable[string.byte(text, i)] or 0
		local b = decodeTable[string.byte(text, i + 1)] or 0
		local c = decodeTable[string.byte(text, i + 2)] or 0
		local d = decodeTable[string.byte(text, i + 3)] or 0
		local v = bit32.bor(bit32.lshift(a, 18), bit32.lshift(b, 12), bit32.lshift(c, 6), d)
		if o < n then
			buffer.writeu8(out, o, bit32.band(bit32.rshift(v, 16), 255))
		end
		if o + 1 < n then
			buffer.writeu8(out, o + 1, bit32.band(bit32.rshift(v, 8), 255))
		end
		if o + 2 < n then
			buffer.writeu8(out, o + 2, bit32.band(v, 255))
		end
		o += 3
	end
	return out
end

local function quatCFrame(x: number, y: number, z: number, qx: number, qy: number, qz: number, qw: number): CFrame
	local len = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
	if len < 1e-9 then
		return CFrame.new(x, y, z)
	end
	return CFrame.new(x, y, z, qx / len, qy / len, qz / len, qw / len)
end

-- Reads the text clips_to_data.py wrote.
function AnimalClipBuilder.decode(text: string): Clip
	local buf = base64(text)
	assert(buffer.readstring(buf, 0, 4) == "FVC1", "not animal clip data (FVC1)")
	local fps = buffer.readu16(buf, 4)
	local frames = buffer.readu16(buf, 6)
	local looped = buffer.readu8(buf, 8) == 1
	local count = buffer.readu8(buf, 9)
	local o = 10
	local bones: { Bone } = {}
	local animatedList: { number } = {}
	for i = 1, count do
		local len = buffer.readu8(buf, o)
		local name = buffer.readstring(buf, o + 1, len)
		o += 1 + len
		local parent = buffer.readi8(buf, o) + 1 -- 0 = top
		o += 1
		local f = function(k: number): number
			return buffer.readf32(buf, o + 4 * k)
		end
		local rest = quatCFrame(f(0), f(1), f(2), f(3), f(4), f(5), f(6))
		o += 28
		local animated = buffer.readu8(buf, o) == 1
		o += 1
		bones[i] = { name = name, parent = parent, rest = rest, animated = animated }
		if animated then
			table.insert(animatedList, i)
		end
	end
	local function f32(k: number): number
		return buffer.readf32(buf, o + 4 * k)
	end
	local top = quatCFrame(f32(0), f32(1), f32(2), f32(3), f32(4), f32(5), f32(6))
	o += 28
	local locals: { { [number]: CFrame } } = {}
	for frame = 1, frames do
		local row: { [number]: CFrame } = {}
		for _, i in animatedList do
			local tx, ty, tz = buffer.readi16(buf, o) / 1000, buffer.readi16(buf, o + 2) / 1000, buffer.readi16(buf, o + 4) / 1000
			local qx, qy, qz, qw =
				buffer.readi16(buf, o + 6) / 32767,
				buffer.readi16(buf, o + 8) / 32767,
				buffer.readi16(buf, o + 10) / 32767,
				buffer.readi16(buf, o + 12) / 32767
			row[i] = quatCFrame(tx, ty, tz, qx, qy, qz, qw)
			o += 14
		end
		locals[frame] = row
	end
	return { fps = fps, frames = frames, looped = looped, bones = bones, top = top, locals = locals }
end

local function scaled(cf: CFrame, k: number): CFrame
	return if k == 1 then cf else (cf - cf.Position) + cf.Position * k
end

export type Fit = {
	-- bone index -> the imported Bone
	bones: { [number]: Instance },
	-- bone index -> fixed correction (imported frame = glTF frame * correction)
	correction: { [number]: CFrame },
	align: CFrame,
	scale: number,
	-- worst position mismatch between the data's rest pose and the imported
	-- bones after alignment (studs); large means the fit is wrong
	error: number,
	missing: { string },
}

-- Rest world transforms of the imported bones, relative to the part that
-- holds them (what Roblox skins against).
local function importedRest(boneByName: { [string]: Bone_ }): { [string]: CFrame }
	local out: { [string]: CFrame } = {}
	local function world(b: any): CFrame
		local cached = out[b.Name]
		if cached then
			return cached
		end
		local p = b.Parent
		local cf = if p and p:IsA("Bone") then world(p) * b.CFrame else b.CFrame
		out[b.Name] = cf
		return cf
	end
	for _, b in boneByName do
		world(b)
	end
	return out
end
type Bone_ = any

-- Matches the data's bones to the imported ones (by name) and works out how
-- the importer turned each bone.
function AnimalClipBuilder.fit(clip: Clip, boneByName: { [string]: Instance }): Fit
	local restWr = importedRest(boneByName :: any)
	local restWg: { [number]: CFrame } = {}
	for i, b in clip.bones do
		restWg[i] = (if b.parent > 0 then restWg[b.parent] else clip.top) * b.rest
	end
	local missing = {}
	local found: { [number]: Instance } = {}
	for i, b in clip.bones do
		local inst = boneByName[b.name]
		if inst then
			found[i] = inst
		else
			table.insert(missing, b.name)
		end
	end
	-- Only bones that move in this clip, and the chain above them, have to
	-- match: an Idle exported before an eyelid change still fits a model
	-- whose lid bones sit elsewhere now.
	local matters: { [number]: boolean } = {}
	for i, b in clip.bones do
		if b.animated then
			local j = i
			while j > 0 and not matters[j] do
				matters[j] = true
				j = clip.bones[j].parent
			end
		end
	end
	-- Scale: compare the spread of bone positions.
	local first: number? = nil
	for i in found do
		if clip.bones[i].parent == 0 then
			first = i
			break
		end
	end
	if not first then
		first = next(found)
	end
	local scale = 1
	if first then
		local sg, sr = 0, 0
		for i in found do
			if not matters[i] then
				continue
			end
			sg += (restWg[i].Position - restWg[first].Position).Magnitude
			sr += (restWr[clip.bones[i].name].Position - restWr[clip.bones[first].name].Position).Magnitude
		end
		if sg > 1e-6 then
			scale = sr / sg
			if math.abs(scale - 1) < 0.002 then
				scale = 1
			end
		end
	end
	local correction: { [number]: CFrame } = {}
	local align = CFrame.identity
	local err = 0
	if first then
		-- The importer may turn or move the whole skeleton: find that from
		-- bone positions alone (they don't depend on how each bone's axes
		-- were turned). Frame from the first bone, the bone farthest from it
		-- and the bone farthest off that line.
		local o = first
		local og, orr = scaled(restWg[o], scale).Position, restWr[clip.bones[o].name].Position
		local far, farD = o, 0
		for i in found do
			local d = (scaled(restWg[i], scale).Position - og).Magnitude
			if matters[i] and d > farD then
				far, farD = i, d
			end
		end
		local axisG = (scaled(restWg[far], scale).Position - og).Unit
		local side, sideD = o, 0
		for i in found do
			local v = scaled(restWg[i], scale).Position - og
			local d = (v - axisG * v:Dot(axisG)).Magnitude
			if matters[i] and d > sideD then
				side, sideD = i, d
			end
		end
		local function frame(p0: Vector3, p1: Vector3, p2: Vector3): CFrame
			local x = (p1 - p0).Unit
			local z = x:Cross(p2 - p0).Unit
			local y = z:Cross(x)
			return CFrame.fromMatrix(p0, x, y, z)
		end
		local fg = frame(og, scaled(restWg[far], scale).Position, scaled(restWg[side], scale).Position)
		local fr = frame(orr, restWr[clip.bones[far].name].Position, restWr[clip.bones[side].name].Position)
		align = fr * fg:Inverse()
		for i in found do
			local g = align * scaled(restWg[i], scale)
			local r = restWr[clip.bones[i].name]
			if matters[i] then
				err = math.max(err, (g.Position - r.Position).Magnitude)
			end
			local c = g:Inverse() * r
			correction[i] = c - c.Position -- rotation only
		end
	end
	return { bones = found, correction = correction, align = align, scale = scale, error = err, missing = missing }
end

-- Bone.Transform for every animated bone at one frame.
function AnimalClipBuilder.transforms(clip: Clip, fit: Fit, frame: number): { [number]: CFrame }
	local row = clip.locals[frame]
	local wg: { [number]: CFrame } = {}
	local wr: { [number]: CFrame } = {}
	local out: { [number]: CFrame } = {}
	for i, b in clip.bones do
		local l = row[i] or b.rest
		wg[i] = (if b.parent > 0 then wg[b.parent] else clip.top) * l
		local inst = fit.bones[i]
		if inst then
			wr[i] = fit.align * scaled(wg[i], fit.scale) * fit.correction[i]
			if b.animated then
				local p = (inst :: any).Parent
				local parentWorld = CFrame.identity
				if p and p:IsA("Bone") then
					-- the imported parent's animated world transform
					for j, pinst in fit.bones do
						if pinst == p then
							parentWorld = wr[j]
							break
						end
					end
				end
				out[i] = (inst :: any).CFrame:Inverse() * parentWorld:Inverse() * wr[i]
			end
		end
	end
	return out
end

-- An ordinary CurveAnimation for `clip`, fitted to the imported bones.
-- Folders follow the imported bone hierarchy; only bones the clip animates
-- get curves, so a clip such as Squint layers over another.
function AnimalClipBuilder.build(text: string, name: string, boneByName: { [string]: Instance }): (CurveAnimation, Fit)
	local clip = AnimalClipBuilder.decode(text)
	local fit = AnimalClipBuilder.fit(clip, boneByName)
	local anim = Instance.new("CurveAnimation")
	anim.Name = name
	anim.Loop = clip.looped
	anim.Priority = Enum.AnimationPriority.Core

	local folders: { [Instance]: Folder } = {}
	local function folderFor(bone: Instance): Folder
		local existing = folders[bone]
		if existing then
			return existing
		end
		local p = bone.Parent
		local parentFolder: Instance = anim
		if p and p:IsA("Bone") then
			parentFolder = folderFor(p)
		end
		local f = Instance.new("Folder")
		f.Name = bone.Name
		f.Parent = parentFolder
		folders[bone] = f
		return f
	end

	local curves: { [number]: { pos: Vector3Curve, rot: RotationCurve } } = {}
	for i, b in clip.bones do
		local inst = fit.bones[i]
		if b.animated and inst then
			local f = folderFor(inst)
			local pos = Instance.new("Vector3Curve")
			pos.Name = "Position"
			pos.Parent = f
			for _, axis in { "X", "Y", "Z" } do
				local fc = Instance.new("FloatCurve")
				fc.Name = axis
				fc.Parent = pos
			end
			local rot = Instance.new("RotationCurve")
			rot.Name = "Rotation"
			rot.Parent = f
			curves[i] = { pos = pos, rot = rot }
		end
	end

	local linear = Enum.KeyInterpolationMode.Linear
	for frame = 1, clip.frames do
		local t = (frame - 1) / clip.fps
		for i, cf in AnimalClipBuilder.transforms(clip, fit, frame) do
			local c = curves[i]
			if c then
				local p = cf.Position
				;(c.pos:FindFirstChild("X") :: FloatCurve):InsertKey(FloatCurveKey.new(t, p.X, linear))
				;(c.pos:FindFirstChild("Y") :: FloatCurve):InsertKey(FloatCurveKey.new(t, p.Y, linear))
				;(c.pos:FindFirstChild("Z") :: FloatCurve):InsertKey(FloatCurveKey.new(t, p.Z, linear))
				c.rot:InsertKey(RotationCurveKey.new(t, cf - p, linear))
			end
		end
	end
	return anim, fit
end

return AnimalClipBuilder
