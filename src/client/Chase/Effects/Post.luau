--!strict
-- Post-processing for the chase cinematic: its own ColorCorrectionEffect
-- (sun-bleached western grades + short pulses + one-frame "punch" frames on
-- impacts), a BlurEffect for whip pans / impacts / the heat haze wobble, a
-- SunRaysEffect that flares on big moments and a DepthOfFieldEffect that
-- follows the subject.
--
-- The existing Lighting effects are left alone, except other
-- DepthOfFieldEffects, which are disabled while the cinematic runs (two DOFs
-- don't combine well) and get their exact Enabled value back in destroy().

local Lighting = game:GetService("Lighting")

local Util = require(script.Parent.Util)

local Post = {}

-- Grade presets, added on top of the world's own ColorCorrection. The look is
-- warm sepia / burnt orange with crushed shadows: contrast up, brightness a
-- touch down, saturation pulled out so the orange tint does the talking.
export type Grade = { brightness: number, contrast: number, saturation: number, tint: Color3 }

local GRADES: { [string]: Grade } = {
	none = { brightness = 0, contrast = 0, saturation = 0, tint = Color3.new(1, 1, 1) },
	intro = { brightness = -0.01, contrast = 0.16, saturation = -0.12, tint = Color3.fromRGB(255, 232, 196) },
	standoff = { brightness = -0.03, contrast = 0.3, saturation = -0.22, tint = Color3.fromRGB(255, 210, 150) },
	chase = { brightness = -0.01, contrast = 0.18, saturation = -0.08, tint = Color3.fromRGB(255, 230, 192) },
	finale = { brightness = -0.02, contrast = 0.24, saturation = -0.12, tint = Color3.fromRGB(255, 220, 176) },
	success = { brightness = 0.03, contrast = 0.16, saturation = 0.02, tint = Color3.fromRGB(255, 222, 168) },
	fail = { brightness = -0.05, contrast = 0.2, saturation = -0.55, tint = Color3.fromRGB(236, 214, 184) },
}

local TUNING = {
	gradeEase = 3, -- 1/s
	-- Slow motion pulls the grade toward a bleached, high-contrast look.
	slowMo = { contrast = 0.14, saturation = -0.25, tint = Color3.fromRGB(255, 214, 160) },
	-- The extreme close-up of the eyes (added while "eyes" is on).
	eyes = { contrast = 0.06, saturation = -0.15, brightness = -0.05, tint = Color3.fromRGB(255, 200, 140) }, -- gentle: a white face (llama) mustn't blow out
	blurDecay = 30, -- blur size per second
	haze = { blur = 1.6, wobble = 0.9, speed = 5.5 }, -- heat haze: blur base + sine wobble
	sunRays = { base = 0.03, spread = 0.75, decay = 1.4 }, -- intensity pulses decay per second
	dof = { ease = 8 },
	-- Punch frame (one rendered frame each): a hard, blown-out warm exposure.
	punch = { contrast = 0.7, saturation = -0.4, brightness = 0.22, tint = Color3.fromRGB(255, 226, 180) },
	punchDark = { contrast = 0.9, saturation = -0.6, brightness = -0.3, tint = Color3.fromRGB(255, 190, 130) },
}

export type Post = {
	setGrade: (name: string) -> (),
	setEyes: (on: boolean) -> (),
	setHaze: (amount: number) -> (),
	pulse: (contrast: number, saturation: number, brightness: number, duration: number) -> (),
	blur: (size: number) -> (),
	sunRays: (intensity: number) -> (),
	setFocus: (distance: number, radius: number, far: number, near: number) -> (),
	punch: (frames: { string }) -> (),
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

	local rays = Instance.new("SunRaysEffect")
	rays.Name = "ChaseSunRays"
	rays.Intensity = 0
	rays.Spread = TUNING.sunRays.spread
	rays.Parent = Lighting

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
	local eyes, eyesTarget = 0, 0
	local haze, hazeTarget, hazeClock = 0, 0, 0
	local pulseC, pulseS, pulseB, pulseLeft, pulseLen = 0, 0, 0, 0, 1
	local blurSize = 0
	local rayPulse = 0
	local punchQueue: { string } = {}
	local focusDist, focusRadius, focusFar, focusNear = 30, 30, 0, 0
	local fDist, fRadius, fFar, fNear = 30, 30, 0, 0
	local alive = true

	local self = {} :: Post

	function self.setGrade(name: string)
		target = GRADES[name] or GRADES.none
	end

	function self.setEyes(on: boolean)
		eyesTarget = if on then 1 else 0
	end

	function self.setHaze(amount: number)
		hazeTarget = Util.clamp01(amount)
	end

	function self.pulse(contrast: number, saturation: number, brightness: number, duration: number)
		pulseC, pulseS, pulseB = contrast, saturation, brightness
		pulseLen = math.max(duration, 0.05)
		pulseLeft = pulseLen
	end

	function self.blur(size: number)
		blurSize = math.max(blurSize, size)
	end

	function self.sunRays(intensity: number)
		rayPulse = math.max(rayPulse, intensity)
	end

	function self.setFocus(distance: number, radius: number, far: number, near: number)
		fDist, fRadius, fFar, fNear = distance, radius, far, near
	end

	function self.punch(frames: { string })
		for _, m in frames do
			if #punchQueue < 6 then
				table.insert(punchQueue, m)
			end
		end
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
		eyes = Util.damp(eyes, eyesTarget, 14, dt)
		haze = Util.damp(haze, hazeTarget, 2, dt)

		local slow = Util.clamp01((1 - timeScale) / 0.75)
		local p = if pulseLeft > 0 then Util.smoothstep(pulseLeft / pulseLen) else 0
		pulseLeft = math.max(0, pulseLeft - dt)

		local E = TUNING.eyes
		local contrast = grade.contrast + TUNING.slowMo.contrast * slow + pulseC * p + E.contrast * eyes
		local saturation = grade.saturation + TUNING.slowMo.saturation * slow + pulseS * p + E.saturation * eyes
		local brightness = grade.brightness + pulseB * p + E.brightness * eyes
		local tint = grade.tint:Lerp(TUNING.slowMo.tint, slow * 0.5):Lerp(E.tint, eyes * 0.5)

		if #punchQueue > 0 then
			-- One mode per rendered frame, so it reads as a hard cut.
			local mode = table.remove(punchQueue, 1) :: string
			local P = if mode == "dark" then TUNING.punchDark else TUNING.punch
			contrast = P.contrast
			saturation = P.saturation
			brightness = P.brightness
			tint = P.tint
		end

		cc.Contrast = contrast
		cc.Saturation = saturation
		cc.Brightness = brightness
		cc.TintColor = tint

		-- Blur: pulses decay; the heat haze keeps a faint wobbling base.
		hazeClock += dt
		blurSize = math.max(0, blurSize - TUNING.blurDecay * dt)
		local H = TUNING.haze
		local hazeBlur = haze * (H.blur + H.wobble * math.sin(hazeClock * H.speed) * math.sin(hazeClock * H.speed * 0.37 + 1))
		local size = math.max(blurSize, hazeBlur)
		blur.Size = size
		blur.Enabled = size > 0.25

		rayPulse = math.max(0, rayPulse - TUNING.sunRays.decay * dt)
		rays.Intensity = math.clamp(TUNING.sunRays.base * math.min(1, haze + 0.5) + rayPulse, 0, 1)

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
		rays:Destroy()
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
