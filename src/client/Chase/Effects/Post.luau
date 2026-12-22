--!strict
-- Post-processing for the chase cinematic: its own ColorCorrectionEffect
-- (grade presets + short pulses + the anime "impact frame"), a BlurEffect for
-- whip pans / impacts and a DepthOfFieldEffect that follows the subject.
--
-- The existing Lighting effects are left alone, except other
-- DepthOfFieldEffects, which are disabled while the cinematic runs (two DOFs
-- don't combine well) and get their exact Enabled value back in destroy().

local Lighting = game:GetService("Lighting")

local Util = require(script.Parent.Util)

local Post = {}

-- Grade presets, added on top of the world's own ColorCorrection.
export type Grade = { brightness: number, contrast: number, saturation: number, tint: Color3 }

local GRADES: { [string]: Grade } = {
	none = { brightness = 0, contrast = 0, saturation = 0, tint = Color3.new(1, 1, 1) },
	intro = { brightness = 0, contrast = 0.06, saturation = 0.06, tint = Color3.fromRGB(255, 250, 242) },
	chase = { brightness = 0.01, contrast = 0.1, saturation = 0.14, tint = Color3.fromRGB(255, 249, 238) },
	finale = { brightness = 0, contrast = 0.16, saturation = 0.1, tint = Color3.fromRGB(255, 244, 228) },
	success = { brightness = 0.05, contrast = 0.08, saturation = 0.24, tint = Color3.fromRGB(255, 236, 200) },
	fail = { brightness = -0.03, contrast = 0.1, saturation = -0.5, tint = Color3.fromRGB(214, 226, 255) },
}

local TUNING = {
	gradeEase = 3.5,
	-- Slow motion pulls the grade toward this (scaled by how slow it is).
	slowMo = { contrast = 0.12, saturation = -0.32, tint = Color3.fromRGB(226, 236, 255) },
	blurDecay = 30, -- blur size per second
	dof = { ease = 8, near = 0, far = 0.3, radius = 14 },
	-- Impact frame: frames 1..N, high contrast black & white.
	impact = { contrast = 1.1, saturation = -1, brightness = 0.12 },
	-- Anime impact frame modes (one per rendered frame, see impactSequence):
	--   ink   the world blows out to paper white (subjects drawn as black ink by Comic)
	--   dark  the world drops to near black (subjects drawn white)
	impactModes = {
		light = { contrast = 1.1, saturation = -1, brightness = 0.12 },
		ink = { contrast = 1.6, saturation = -1, brightness = 0.55 },
		dark = { contrast = 1.8, saturation = -1, brightness = -0.55 },
	},
	-- "Spider-Verse" focus: the world drains and darkens while the subjects
	-- (tinted by their Highlight fill) stay vivid. Added at full strength.
	focus = { contrast = 0.22, saturation = -0.78, brightness = -0.1, tint = Color3.fromRGB(222, 228, 245), attack = 0.07, release = 0.3 },
}

export type Post = {
	setGrade: (name: string) -> (),
	pulse: (contrast: number, saturation: number, brightness: number, duration: number) -> (),
	blur: (size: number) -> (),
	setFocus: (distance: number, radius: number, far: number, near: number) -> (),
	impactFrames: (frames: number) -> (),
	impactSequence: (modes: { string }) -> (),
	focus: (duration: number, strength: number) -> (),
	update: (dt: number, timeScale: number) -> (),
	destroy: () -> (),
}

function Post.new(camera: Camera): Post
	local cc = Instance.new("ColorCorrectionEffect")
	cc.Name = "ChaseGrade"
	cc.Enabled = true
	cc.Parent = Lighting

	local blur = Instance.new("BlurEffect")
	blur.Name = "ChaseBlur"
	blur.Size = 0
	blur.Enabled = false
	blur.Parent = Lighting

	-- Turn off the world's DOF while ours runs; remember exactly how it was.
	local disabled: { [DepthOfFieldEffect]: boolean } = {}
	local function collect(container: Instance)
		for _, child in container:GetChildren() do
			if child:IsA("DepthOfFieldEffect") then
				disabled[child] = child.Enabled
				child.Enabled = false
			end
		end
	end
	collect(Lighting)
	collect(camera)

	local dof = Instance.new("DepthOfFieldEffect")
	dof.Name = "ChaseDOF"
	dof.NearIntensity = 0
	dof.FarIntensity = 0
	dof.FocusDistance = 30
	dof.InFocusRadius = 30
	dof.Parent = Lighting

	local grade: Grade = table.clone(GRADES.none)
	local target: Grade = GRADES.none
	local pulseC, pulseS, pulseB, pulseLeft, pulseLen = 0, 0, 0, 0, 1
	local blurSize = 0
	local impactLeft = 0
	local impactQueue: { string } = {}
	local focusT, focusLen, focusStrength = 0, 0, 0
	local focusDist, focusRadius, focusFar, focusNear = 30, 30, 0, 0
	local fDist, fRadius, fFar, fNear = 30, 30, 0, 0
	local alive = true

	local self = {} :: Post

	function self.setGrade(name: string)
		target = GRADES[name] or GRADES.none
	end

	function self.pulse(contrast: number, saturation: number, brightness: number, duration: number)
		pulseC, pulseS, pulseB = contrast, saturation, brightness
		pulseLen = math.max(duration, 0.05)
		pulseLeft = pulseLen
	end

	function self.blur(size: number)
		blurSize = math.max(blurSize, size)
	end

	function self.setFocus(distance: number, radius: number, far: number, near: number)
		fDist, fRadius, fFar, fNear = distance, radius, far, near
	end

	function self.impactFrames(frames: number)
		impactLeft = math.max(impactLeft, frames)
	end

	function self.impactSequence(modes: { string })
		for _, m in modes do
			if #impactQueue < 8 then
				table.insert(impactQueue, m)
			end
		end
	end

	function self.focus(duration: number, strength: number)
		focusT = 0
		focusLen = math.max(duration, 0.1)
		focusStrength = math.clamp(strength, 0, 1)
	end

	function self.update(dt: number, timeScale: number)
		if not alive then
			return
		end
		local k = 1 - math.exp(-TUNING.gradeEase * dt)
		grade.brightness += (target.brightness - grade.brightness) * k
		grade.contrast += (target.contrast - grade.contrast) * k
		grade.saturation += (target.saturation - grade.saturation) * k
		grade.tint = grade.tint:Lerp(target.tint, k)

		local slow = Util.clamp01((1 - timeScale) / 0.75)
		local p = if pulseLeft > 0 then Util.smoothstep(pulseLeft / pulseLen) else 0
		pulseLeft = math.max(0, pulseLeft - dt)

		local contrast = grade.contrast + TUNING.slowMo.contrast * slow + pulseC * p
		local saturation = grade.saturation + TUNING.slowMo.saturation * slow + pulseS * p
		local brightness = grade.brightness + pulseB * p
		local tint = grade.tint:Lerp(TUNING.slowMo.tint, slow * 0.6)

		-- Focus envelope (real time).
		focusT += dt
		if focusT < focusLen then
			local F = TUNING.focus
			local fk = Util.smoothstep(math.min(Util.clamp01(focusT / F.attack), Util.clamp01((focusLen - focusT) / F.release))) * focusStrength
			contrast += F.contrast * fk
			saturation += F.saturation * fk
			brightness += F.brightness * fk
			tint = tint:Lerp(F.tint, fk)
		end

		if #impactQueue > 0 then
			-- One mode per rendered frame.
			local mode = TUNING.impactModes[table.remove(impactQueue, 1) :: string] or TUNING.impactModes.light
			contrast = mode.contrast
			saturation = mode.saturation
			brightness = mode.brightness
			tint = Color3.new(1, 1, 1)
		elseif impactLeft > 0 then
			-- Counted in rendered frames, not seconds, so it reads as a hard frame.
			impactLeft -= 1
			contrast = TUNING.impact.contrast
			saturation = TUNING.impact.saturation
			brightness = TUNING.impact.brightness
			tint = Color3.new(1, 1, 1)
		end

		cc.Contrast = contrast
		cc.Saturation = saturation
		cc.Brightness = brightness
		cc.TintColor = tint

		blurSize = math.max(0, blurSize - TUNING.blurDecay * dt)
		blur.Size = blurSize
		blur.Enabled = blurSize > 0.25

		local e = TUNING.dof.ease
		focusDist = Util.damp(focusDist, fDist, e, dt)
		focusRadius = Util.damp(focusRadius, fRadius, e, dt)
		focusFar = Util.damp(focusFar, fFar, e * 0.5, dt)
		focusNear = Util.damp(focusNear, fNear, e * 0.5, dt)
		dof.FocusDistance = math.clamp(focusDist, 0, 200)
		dof.InFocusRadius = math.clamp(focusRadius, 0, 50)
		dof.FarIntensity = math.clamp(focusFar, 0, 1)
		dof.NearIntensity = math.clamp(focusNear, 0, 1)
	end

	function self.destroy()
		if not alive then
			return
		end
		alive = false
		cc:Destroy()
		blur:Destroy()
		dof:Destroy()
		for effect, enabled in disabled do
			pcall(function()
				effect.Enabled = enabled
			end)
		end
		table.clear(disabled)
	end

	return self
end

Post.GRADES = GRADES

return Post
