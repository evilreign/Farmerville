-- Measures store sounds: volume and pitch over time, to find where each part starts and ends.
-- Silent: nothing is wired to a speaker. Changes nothing in the place. Takes about 20 seconds.
-- Run it on the CLIENT of a play session (an AudioAnalyzer reads zero on the server).
-- Prints one line per sound: id, seconds, highest peak, then six strings with one character per
-- 0.05 s: all, 0-1, 1-2, 2-4, 4-8 and 8-16 kHz. A character is (dB + 90) / 1.5, from 0-9A-Za-z.
local IDS = { 9119302136, 9119302388, 9119302835, 9113783296, 9113783465, 9113783476, 9113971433, 9113971531, 9113971975, 9113972148, 9116309699, 9116309937, 9116310137, 9116310339, 9116296343, 9116287624, 9116287926, 9116288334, 9116288098, 9116291139, 9116292118, 9116303194, 9116303533, 9116303929, 9116293484, 9116293638, 9116293858, 9114298269, 9114298423, 9114299403, 9114299417, 9113173992, 9113174525, 9113174757, 9114300941, 9113172303, 9113172407, 9113172410, 9113172728 }
local BANDS = { { 0, 24000 }, { 0, 1000 }, { 1000, 2000 }, { 2000, 4000 }, { 4000, 8000 }, { 8000, 16000 } }
local CODE = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
local STEP = 0.05
local RunService = game:GetService("RunService")
local folder = Instance.new("Folder")
folder.Name = "SoundMeasure"
folder.Parent = workspace
local runs = {}
for _, id in IDS do
	local player = Instance.new("AudioPlayer")
	player.Asset = "rbxassetid://" .. id
	local analyzer = Instance.new("AudioAnalyzer")
	analyzer.SpectrumEnabled = true
	local wire = Instance.new("Wire")
	wire.SourceInstance = player
	wire.TargetInstance = analyzer
	wire.Parent = analyzer
	analyzer.Parent = folder
	player.Parent = folder
	table.insert(runs, { id = id, player = player, analyzer = analyzer, steps = {}, peak = 0 })
end
local from = os.clock()
local waiting = true
while waiting and os.clock() - from < 20 do
	waiting = false
	for _, r in runs do
		waiting = waiting or not r.player.IsReady
	end
	task.wait(0.1)
end
for _, r in runs do
	if r.player.IsReady then
		r.player:Play()
	end
end
from = os.clock()
while os.clock() - from < 11 do
	RunService.Heartbeat:Wait()
	for _, r in runs do
		local spectrum = if r.player.IsPlaying then r.analyzer:GetSpectrum() else {}
		if #spectrum > 0 then
			r.peak = math.max(r.peak, r.analyzer.PeakLevel)
			local at = math.floor(r.player.TimePosition / STEP) + 1
			local step = r.steps[at]
			if not step then
				step = { n = 0, 0, 0, 0, 0, 0, 0 }
				r.steps[at] = step
			end
			step.n += 1
			for i, v in spectrum do
				local hz = (i - 0.5) * 24000 / #spectrum
				for b, band in BANDS do
					if hz >= band[1] and hz < band[2] then
						step[b] += v * v
					end
				end
			end
		end
	end
end
local out = {}
for _, r in runs do
	local words = { tostring(r.id), string.format("%.2f", r.player.TimeLength), string.format("%.3f", r.peak) }
	local last = 0
	for at in r.steps do
		last = math.max(last, at)
	end
	for b = 1, #BANDS do
		local s = {}
		for at = 1, last do
			local step = r.steps[at]
			if step then
				local db = 10 * math.log10(step[b] / step.n + 1e-9)
				local n = math.clamp(math.floor((db + 90) / 1.5), 0, #CODE - 1)
				table.insert(s, string.sub(CODE, n + 1, n + 1))
			else
				table.insert(s, "-")
			end
		end
		table.insert(words, table.concat(s))
	end
	table.insert(out, table.concat(words, " "))
end
folder:Destroy()
print(table.concat(out, "\n"))
return table.concat(out, "\n")
