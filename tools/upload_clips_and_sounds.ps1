<#
Uploads Farmerville's player and mechanical bull clips, and its own sounds, to
Roblox, and writes their ids into src/shared/Chase/AnimationIds.luau and
SoundIds.luau. Without that they only work in Studio: in the Roblox app the bull
stands still, and the player runs, lassos and rides without moving their arms.
(The animals have their own script, upload_animal_clips.ps1.)

Nothing to save from Studio first. From the repo folder, in a PowerShell window:
  powershell -ExecutionPolicy Bypass -File tools\upload_clips_and_sounds.ps1 -UserId 12345678
  (or -GroupId 12345 when the game belongs to a group)

It asks for your Open Cloud API key (typing is hidden) unless the
ROBLOX_API_KEY environment variable holds it. The key is never saved. It needs
the Assets API with Read and Write, like the one for the animals.

Options:
  -Only Bull_Idle,BullSnort  only these; * works too: -Only Bull_*
  -Force                     upload again even if nothing changed
  -DryRun                    list what would be uploaded; needs no key

What was uploaded is remembered in tools\clip_and_sound_ids.json with a
fingerprint, so running it again only uploads what is new or has changed. Works
in Windows PowerShell 5.1 and PowerShell 7.
#>
[CmdletBinding()]
param(
	[string]$UserId = "",
	[string]$GroupId = "",
	[string[]]$Only = @(),
	[switch]$Force,
	[switch]$DryRun,
	[string]$SaveTo = "",  # with -DryRun: also write the files here
	[string]$ApiBase = "https://apis.roblox.com/assets/v1"  # for testing only
)

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$Record = Join-Path $PSScriptRoot "clip_and_sound_ids.json"
$ClipIds = Join-Path $Repo "src/shared/Chase/AnimationIds.luau"
$SoundIds = Join-Path $Repo "src/shared/Chase/SoundIds.luau"
$Utf8 = New-Object System.Text.UTF8Encoding $false
$Inv = [System.Globalization.CultureInfo]::InvariantCulture
# "powershell -File" hands over a list as one text.
$Only = @($Only | ForEach-Object { $_ -split "," } | ForEach-Object { $_.Trim() } | Where-Object { $_ })

function Fail($msg) { Write-Host $msg -ForegroundColor Red; exit 1 }
function Num($x) { return ([double]$x).ToString("0.#######", $Inv) }
function Parse($text) { return [double]::Parse($text, $Inv) }

if (-not $DryRun) {
	if (($UserId -eq "") -eq ($GroupId -eq "")) { Fail "Give either -UserId (your account) or -GroupId (if the game belongs to a group). The clips must belong to the same owner as the game." }
}

# --- the clips, read from the same data the game uses ------------------------
$parents = @{}
$clips = [ordered]@{}
function Read-ClipFile($path) {
	$in = ""; $clip = $null; $key = $null
	foreach ($line in [System.IO.File]::ReadAllLines($path)) {
		if ($line -match '^\tparents = \{') { $in = "parents"; continue }
		if ($line -match '^\tclips = \{') { $in = "clips"; continue }
		if ($in -eq "parents") {
			if ($line -match '^\t\t(\w+) = "(\w+)"') { $parents[$Matches[1]] = $Matches[2] }
			continue
		}
		if ($in -ne "clips") { continue }
		if ($line -match '^\t\t(\w+) = \{\s*$') {
			$clip = @{ Name = $Matches[1]; Loop = $false; Priority = 2; Keys = New-Object System.Collections.ArrayList }
			$clips[$clip.Name] = $clip
		} elseif ($line -match '^\t\t\tloop = (true|false)') { $clip.Loop = $Matches[1] -eq "true"
		} elseif ($line -match '^\t\t\tpriority = (\d+)') { $clip.Priority = [int]$Matches[1]
		} elseif ($line -match '^\t\t\t\t\{ t = ([-\d.eE]+), markers = \{(.*?)\}, poses = \{') {
			$t = $Matches[1]
			$markers = @([regex]::Matches($Matches[2], '"([^"]+)"') | ForEach-Object { $_.Groups[1].Value })
			$key = @{ T = (Parse $t); Markers = $markers; Poses = [ordered]@{} }
			[void]$clip.Keys.Add($key)
		} elseif ($line -match '^\t\t\t\t\t(\w+) = \{ ([^}]+) \}') {
			$joint = $Matches[1]
			$key.Poses[$joint] = @($Matches[2] -split "," | ForEach-Object { Parse $_.Trim() })
			if ($key.Poses[$joint].Count -ne 9) { Fail "$path`: a pose of $($clip.Name) doesn't have 9 numbers." }
		} elseif ($line -match '\S' -and $line -notmatch '^\t*(\} \},?|\},?|keys = \{)\s*$') {
			Fail "$path`: can't read this line: $line"
		}
	}
}
Read-ClipFile (Join-Path $Repo "src/shared/Chase/AnimationData.luau")
foreach ($f in (Get-ChildItem (Join-Path $Repo "src/shared/Clips") -Filter *.luau | Sort-Object Name)) { Read-ClipFile $f.FullName }

# A clip as the KeyframeSequence that Shared.Chase.ClipBuilder builds.
function Get-ClipBytes($clip) {
	$script:ref = 0
	$sb = New-Object System.Text.StringBuilder
	function Open-Item($class) {
		$script:ref++
		[void]$sb.Append("<Item class=`"$class`" referent=`"RBX$($script:ref)`"><Properties>")
	}
	function Add-Pose($joint, $poses, $children) {
		Open-Item "Pose"
		$d = $poses[$joint]
		if (-not $d) { $d = @(0, 0, 0, 0, 0, 0, 0, 0, 0) }
		$rad = [Math]::PI / 180
		$sx = [Math]::Sin($d[0] * $rad); $cx = [Math]::Cos($d[0] * $rad)
		$sy = [Math]::Sin($d[1] * $rad); $cy = [Math]::Cos($d[1] * $rad)
		$sz = [Math]::Sin($d[2] * $rad); $cz = [Math]::Cos($d[2] * $rad)
		$m = [ordered]@{
			X = $d[3]; Y = $d[4]; Z = $d[5]
			R00 = $cy * $cz; R01 = -$cy * $sz; R02 = $sy
			R10 = $cx * $sz + $sx * $sy * $cz; R11 = $cx * $cz - $sx * $sy * $sz; R12 = -$sx * $cy
			R20 = $sx * $sz - $cx * $sy * $cz; R21 = $sx * $cz + $cx * $sy * $sz; R22 = $cx * $cy
		}
		[void]$sb.Append("<string name=`"Name`">$joint</string><CoordinateFrame name=`"CFrame`">")
		foreach ($k in $m.Keys) { [void]$sb.Append("<$k>$(Num $m[$k])</$k>") }
		[void]$sb.Append("</CoordinateFrame><token name=`"EasingStyle`">$([int]$d[6])</token><token name=`"EasingDirection`">$([int]$d[7])</token><float name=`"Weight`">$(Num $d[8])</float></Properties>")
		foreach ($c in @($children[$joint])) { if ($c) { Add-Pose $c $poses $children } }
		[void]$sb.Append("</Item>")
	}
	[void]$sb.Append('<roblox version="4">')
	Open-Item "KeyframeSequence"
	[void]$sb.Append("<string name=`"Name`">$($clip.Name)</string><bool name=`"Loop`">$($clip.Loop.ToString().ToLower())</bool><token name=`"Priority`">$($clip.Priority)</token></Properties>")
	foreach ($key in $clip.Keys) {
		Open-Item "Keyframe"
		[void]$sb.Append("<string name=`"Name`">Keyframe</string><float name=`"Time`">$(Num $key.T)</float></Properties>")
		foreach ($m in $key.Markers) {
			Open-Item "KeyframeMarker"
			[void]$sb.Append("<string name=`"Name`">$m</string><string name=`"Value`"></string></Properties></Item>")
		}
		# The joints of this key, and those above them, which only hold the tree.
		$children = @{}; $seen = @{ HumanoidRootPart = $true }
		foreach ($joint in $key.Poses.Keys) {
			for ($j = $joint; -not $seen.ContainsKey($j); $j = $up) {
				$seen[$j] = $true
				$up = $parents[$j]
				if (-not $up) { $up = "HumanoidRootPart" }
				if (-not $children.ContainsKey($up)) { $children[$up] = @() }
				$children[$up] += $j
			}
		}
		Add-Pose "HumanoidRootPart" $key.Poses $children
		[void]$sb.Append("</Item>")
	}
	[void]$sb.Append("</Item></roblox>")
	return , $Utf8.GetBytes($sb.ToString())
}

$sha = [System.Security.Cryptography.SHA256]::Create()
function Get-Print($bytes) { return ([BitConverter]::ToString($sha.ComputeHash($bytes)) -replace "-", "").Substring(0, 16).ToLower() }

# --- what there is, and what is already uploaded -------------------------------
$uploaded = @{}
if (Test-Path $Record) {
	$loaded = [System.IO.File]::ReadAllText($Record) | ConvertFrom-Json
	foreach ($p in $loaded.PSObject.Properties) { $uploaded[$p.Name] = @{ id = [string]$p.Value.id; print = [string]$p.Value.print } }
}
function Read-Ids($path) {
	$ids = @{}
	foreach ($m in [regex]::Matches([System.IO.File]::ReadAllText($path), '(?m)^\t(\w+) = (\d+),')) { $ids[$m.Groups[1].Value] = $m.Groups[2].Value }
	return $ids
}
$clipNow = Read-Ids $ClipIds
$soundNow = Read-Ids $SoundIds

$all = @()
foreach ($name in $clips.Keys) {
	$all += [pscustomobject]@{ Name = $name; Kind = "Animation"; Type = "model/x-rbxm"; File = "$name.rbxmx"; Bytes = (Get-ClipBytes $clips[$name]); Now = $clipNow[$name] }
}
foreach ($m in [regex]::Matches([System.IO.File]::ReadAllText($SoundIds), '(?m)^\t(\w+) = \d+, -- (assets/audio/[\w.]+\.ogg)')) {
	$path = Join-Path $Repo $m.Groups[2].Value
	if (-not (Test-Path $path)) { Write-Host "No file $path; skipping $($m.Groups[1].Value)." -ForegroundColor Yellow; continue }
	$all += [pscustomobject]@{ Name = $m.Groups[1].Value; Kind = "Audio"; Type = "audio/ogg"; File = (Split-Path -Leaf $path); Bytes = [System.IO.File]::ReadAllBytes($path); Now = $soundNow[$m.Groups[1].Value] }
}
function Save-Id($e, $id) {
	if ($e.Kind -eq "Audio") { $path = $SoundIds } else { $path = $ClipIds }
	$text = [System.IO.File]::ReadAllText($path)
	$line = "(?m)^(\t$($e.Name) = )\d+,"
	if ([regex]::IsMatch($text, $line)) {
		$text = [regex]::Replace($text, $line, "`${1}$id,")
	} else {  # a new clip that nobody listed yet
		$text = [regex]::Replace($text, "(?m)^\} ::", "`t$($e.Name) = $id,`n} ::")
	}
	[System.IO.File]::WriteAllText($path, $text, $Utf8)
	$uploaded[$e.Name] = @{ id = "$id"; print = $e.Print }
	$json = [ordered]@{}
	foreach ($k in ($uploaded.Keys | Sort-Object)) { $json[$k] = [ordered]@{ id = $uploaded[$k].id; print = $uploaded[$k].print } }
	[System.IO.File]::WriteAllText($Record, ($json | ConvertTo-Json), $Utf8)
}

$todo = @()
$wanted = 0
foreach ($e in $all) {
	if ($Only.Count -gt 0 -and -not ($Only | Where-Object { $e.Name -like $_ })) { continue }
	$wanted++
	$e | Add-Member Print (Get-Print $e.Bytes)
	$known = $uploaded[$e.Name]
	if ($known -and $known.print -eq $e.Print -and $e.Now -eq "0" -and -not $DryRun) {
		Save-Id $e $known.id  # uploaded before, but the id got lost, for example in a git reset
		$e.Now = $known.id
	}
	if ($known) { $isDone = ($known.print -eq $e.Print) -and ($known.id -eq $e.Now) } else { $isDone = $e.Now -and $e.Now -ne "0" }  # an id pasted by hand stays
	if ($Force -or -not $isDone) { $todo += $e }
}
if ($wanted -eq 0) { Fail "Nothing is called $($Only -join ', ')." }
Write-Host ("Found {0} clips and sounds; {1} already uploaded; {2} to upload." -f $wanted, ($wanted - $todo.Count), $todo.Count)

if ($DryRun) {
	foreach ($e in $todo) {
		Write-Host ("  {0,-20} {1,-10} {2,8} bytes" -f $e.Name, $e.Kind, $e.Bytes.Length)
		if ($SaveTo -ne "") { [System.IO.File]::WriteAllBytes((Join-Path $SaveTo $e.File), $e.Bytes) }
	}
	Write-Host "Dry run: nothing uploaded."
	exit 0
}
if ($todo.Count -eq 0) { Write-Host "Nothing to do."; exit 0 }

# --- upload --------------------------------------------------------------------
$key = $env:ROBLOX_API_KEY
if (-not $key) {
	$secure = Read-Host "Paste your Open Cloud API key (hidden)" -AsSecureString
	$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
	try { $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}
if (-not $key) { Fail "No API key given." }

Add-Type -AssemblyName System.Net.Http
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$http = New-Object System.Net.Http.HttpClient
$http.Timeout = [TimeSpan]::FromSeconds(120)
$http.DefaultRequestHeaders.Add("x-api-key", $key.Trim())
if ($UserId -ne "") { $creator = @{ userId = $UserId } } else { $creator = @{ groupId = $GroupId } }

function Send-WithRetry([scriptblock]$make) {
	$code = 0; $body = ""
	for ($try = 1; $try -le 6; $try++) {
		try {
			$resp = $http.SendAsync((& $make)).GetAwaiter().GetResult()
		} catch {
			$code = 0; $body = "$($_.Exception.Message)"
			Write-Host "    Couldn't reach Roblox ($body); trying again in $(10 * $try) s..."
			Start-Sleep -Seconds (10 * $try)
			continue
		}
		$body = $resp.Content.ReadAsStringAsync().GetAwaiter().GetResult()
		$code = [int]$resp.StatusCode
		if ($code -eq 429 -or $code -ge 500) {
			$wait = 15 * $try
			if ($resp.Headers.RetryAfter -and $resp.Headers.RetryAfter.Delta) { $wait = [int]$resp.Headers.RetryAfter.Delta.TotalSeconds + 1 }
			Write-Host "    Roblox said $code; waiting $wait s and trying again..."
			Start-Sleep -Seconds $wait
			continue
		}
		break
	}
	return @{ Code = $code; Body = $body }
}

$done = 0; $number = 0
foreach ($e in $todo) {
	$number++
	Write-Host ("[{0}/{1}] {2}" -f $number, $todo.Count, $e.Name)
	$request = @{
		assetType = $e.Kind
		displayName = "Farmerville $($e.Name)"
		description = "Farmerville $($e.Kind.ToLower()) $($e.Name)"
		creationContext = @{ creator = $creator }
	} | ConvertTo-Json -Depth 5 -Compress
	$r = Send-WithRetry {
		$form = New-Object System.Net.Http.MultipartFormDataContent
		$form.Add((New-Object System.Net.Http.StringContent($request, [System.Text.Encoding]::UTF8, "application/json")), "request")
		$fileContent = New-Object System.Net.Http.ByteArrayContent(, $e.Bytes)
		$fileContent.Headers.ContentType = [System.Net.Http.Headers.MediaTypeHeaderValue]::Parse($e.Type)
		$form.Add($fileContent, "fileContent", $e.File)
		$msg = New-Object System.Net.Http.HttpRequestMessage([System.Net.Http.HttpMethod]::Post, "$ApiBase/assets")
		$msg.Content = $form
		$msg
	}
	if ($r.Code -eq 401 -or $r.Code -eq 403) {
		Fail "Roblox refused the key ($($r.Code)): $($r.Body)`nCheck the key has the 'assets' API with Read and Write, that it isn't limited to other IP addresses, and that -UserId/-GroupId is the key's owner."
	}
	if ($r.Code -lt 200 -or $r.Code -ge 300) { Write-Host "    Upload failed ($($r.Code)): $($r.Body)" -ForegroundColor Yellow; continue }
	$op = $r.Body | ConvertFrom-Json
	$assetId = $null
	if ($op.done -and $op.response) { $assetId = $op.response.assetId }
	for ($poll = 0; -not $assetId -and $poll -lt 30; $poll++) {
		Start-Sleep -Seconds 2
		$p = Send-WithRetry { New-Object System.Net.Http.HttpRequestMessage([System.Net.Http.HttpMethod]::Get, "$ApiBase/$($op.path)") }
		if ($p.Code -lt 200 -or $p.Code -ge 300) { continue }
		$o = $p.Body | ConvertFrom-Json
		if ($o.done) {
			if ($o.response) { $assetId = $o.response.assetId } else { Write-Host "    Roblox rejected it: $($p.Body)" -ForegroundColor Yellow; break }
		}
	}
	if (-not $assetId) { Write-Host "    No id for $($e.Name); run the script again later to retry it." -ForegroundColor Yellow; continue }
	Save-Id $e $assetId
	Write-Host "    $assetId"
	$done++
	Start-Sleep -Milliseconds 700
}
$http.Dispose()
Write-Host ""
Write-Host "Uploaded $done of $($todo.Count). Their ids are in src/shared/Chase/AnimationIds.luau and SoundIds.luau."
if ($done -lt $todo.Count) { Write-Host "Run it again for the rest; what worked is skipped." -ForegroundColor Yellow }
Write-Host "Next: let Rojo sync (or restart it), then File > Publish to Roblox in Studio."
