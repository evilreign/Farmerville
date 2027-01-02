-- Measures store sounds: volume and pitch over time, to find where each part starts and ends.
-- Silent: nothing is wired to a speaker. Changes nothing in the place. Takes about 20 seconds.
-- Run it on the CLIENT of a play session (an AudioAnalyzer reads zero on the server).
-- Prints one line per sound: id, seconds, highest peak, then seven strings with one character per
-- 0.05 s: all, 0-150, 150-300, 300-600, 600-1200, 1200-4000 and 4000-24000 Hz. A character is (dB + 90) / 1.5, from 0-9A-Za-z.
local IDS = { 9120791804, 9120792224, 9120792954, 9120790529, 9120790553, 9120790555, 9120790837, 9120790847, 9120791326, 9120788137, 9120788992, 9120788662, 9120789029, 9113175439, 9113174400, 9113174643, 9114300947, 9113175779, 9113173813, 9113173815, 9113175015, 9113173814, 9114300445, 9114300443, 9114296603, 9114296241, 9114300828, 9113171380, 9114296792, 9114296118 }
local BANDS = { { 0, 24000 }, { 0, 150 }, { 150, 300 }, { 300, 600 }, { 600, 1200 }, { 1200, 4000 }, { 4000, 24000 } }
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
				step = { n = 0, 0, 0, 0, 0, 0, 0, 0 }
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
