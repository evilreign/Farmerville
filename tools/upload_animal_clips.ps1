<#
Uploads Farmerville's animal clips to Roblox so the live game can play them,
and writes their ids into src/shared/AnimalClipIds.luau (docs/ANIMALS.md,
"Publishing").

Before running it, in Studio:
  1. Run require(game.ReplicatedStorage.Shared.Animals).sortImported()
  2. In the Explorer, right-click ReplicatedStorage > Assets > Animals > Clips
     and pick "Save to File...". Save it as Clips.rbxmx (XML) in this repo's
     tools folder.

Then, from the repo folder in a PowerShell window:
  powershell -ExecutionPolicy Bypass -File tools\upload_animal_clips.ps1 -UserId 12345678
  (or -GroupId 12345 when the game belongs to a group)

It asks for your Open Cloud API key (typing is hidden) unless the
ROBLOX_API_KEY environment variable holds it. The key is never saved.

Options:
  -File <path>     the saved clips (default tools\Clips.rbxmx)
  -Only Horse,Frog only these species
  -Force           upload again clips that already have an id
  -DryRun          check the file and list what would be uploaded; needs no key

Clips already uploaded are remembered in tools\animal_clip_ids.json and
skipped, so it can be stopped and run again. Works in Windows PowerShell 5.1
and PowerShell 7.
#>
[CmdletBinding()]
param(
	[string]$File = "",
	[string]$UserId = "",
	[string]$GroupId = "",
	[string[]]$Only = @(),
	[switch]$Force,
	[switch]$DryRun,
	[string]$ApiBase = "https://apis.roblox.com/assets/v1"  # for testing only
)

$ErrorActionPreference = "Stop"
# "-Only Horse,Frog" arrives as one string when run with -File; split it.
$Only = @($Only | ForEach-Object { $_ -split "[,\s]+" } | Where-Object { $_ -ne "" })
$Repo = Split-Path -Parent $PSScriptRoot
if ($File -eq "") { $File = Join-Path $PSScriptRoot "Clips.rbxmx" }
$IdsJson = Join-Path $PSScriptRoot "animal_clip_ids.json"
$IdsLuau = Join-Path $Repo "src/shared/AnimalClipIds.luau"
$Api = $ApiBase
$Clips = @("Idle", "Walk", "Run", "Graze", "Startle", "Flee", "Struggle", "Exhausted", "Squint", "Blink")
$AnimClasses = @("CurveAnimation", "KeyframeSequence")

function Fail($msg) { Write-Host $msg -ForegroundColor Red; exit 1 }

if (-not (Test-Path $File)) {
	Fail "Can't find $File. In Studio, right-click ReplicatedStorage > Assets > Animals > Clips > Save to File..., and save it there as Clips.rbxmx."
}
if ($File -notmatch '\.rbxmx$') { Fail "Save the clips as .rbxmx (XML), not .rbxm." }
if (-not $DryRun) {
	if (($UserId -eq "") -eq ($GroupId -eq "")) { Fail "Give either -UserId (your account) or -GroupId (if the game belongs to a group). The clips must belong to the same owner as the game." }
}

# --- read the saved clips --------------------------------------------------
$doc = New-Object System.Xml.XmlDocument
$doc.PreserveWhitespace = $true
$doc.Load((Resolve-Path -LiteralPath $File).Path)
$root = $doc.DocumentElement
if ($root.LocalName -ne "roblox") { Fail "$File isn't a Roblox XML model file." }
$shared = $root.SelectSingleNode("SharedStrings")

function Get-Name($item) {
	foreach ($p in $item.SelectNodes("Properties/string")) {
		if ($p.GetAttribute("name") -eq "Name") { return $p.InnerText }
	}
	return ""
}

$found = @()
foreach ($item in $root.SelectNodes("//Item")) {
	if ($AnimClasses -notcontains $item.GetAttribute("class")) { continue }
	$name = Get-Name $item
	if ($name -notmatch '^([A-Za-z]+)_([A-Za-z]+)$') { continue }
	$species = $Matches[1]; $clip = $Matches[2]
	if ($Clips -notcontains $clip) { continue }
	if ($Only.Count -gt 0 -and ($Only -notcontains $species)) { continue }
	$found += [pscustomobject]@{ Name = $name; Species = $species; Clip = $clip; Item = $item }
}
if ($found.Count -eq 0) { Fail "No animal clips (like Horse_Walk) found in $File. Did sortImported() build them?" }

# --- what's already uploaded ----------------------------------------------
$ids = @{}
if (Test-Path $IdsJson) {
	$loaded = Get-Content -LiteralPath $IdsJson -Raw | ConvertFrom-Json
	foreach ($p in $loaded.PSObject.Properties) { $ids[$p.Name] = [string]$p.Value }
}
$todo = @($found | Where-Object { $Force -or -not $ids.ContainsKey($_.Name) })
Write-Host ("Found {0} clips; {1} already uploaded; {2} to upload." -f $found.Count, ($found.Count - $todo.Count), $todo.Count)

function Write-IdsLuau {
	$bySpecies = [ordered]@{}
	foreach ($k in ($ids.Keys | Sort-Object)) {
		if ($k -match '^([A-Za-z]+)_([A-Za-z]+)$') {
			if (-not $bySpecies.Contains($Matches[1])) { $bySpecies[$Matches[1]] = [ordered]@{} }
			$bySpecies[$Matches[1]][$Matches[2]] = $ids[$k]
		}
	}
	$lines = @(
		"--!strict",
		"-- Uploaded animal clip ids, by species and clip. Written by",
		"-- tools/upload_animal_clips.ps1; don't edit by hand (docs/ANIMALS.md,",
		"-- Publishing). Empty until the clips are uploaded: the game then plays the",
		"-- clips built in Studio, which only works in Studio.",
		"return {"
	)
	foreach ($s in $bySpecies.Keys) {
		$lines += "`t$s = {"
		foreach ($c in $bySpecies[$s].Keys) { $lines += "`t`t$c = `"$($bySpecies[$s][$c])`"," }
		$lines += "`t},"
	}
	$lines += "} :: { [string]: { [string]: string } }"
	[System.IO.File]::WriteAllText($IdsLuau, (($lines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding $false))
	$json = [ordered]@{}
	foreach ($k in ($ids.Keys | Sort-Object)) { $json[$k] = $ids[$k] }
	[System.IO.File]::WriteAllText($IdsJson, ($json | ConvertTo-Json), (New-Object System.Text.UTF8Encoding $false))
}

# One clip as its own model file, the way Studio saves a single object.
function Get-ClipBytes($entry) {
	$one = New-Object System.Xml.XmlDocument
	$one.AppendChild($one.ImportNode($root, $false)) | Out-Null
	foreach ($n in $root.ChildNodes) {
		if ($n.LocalName -eq "Meta" -or $n.LocalName -eq "External") { $one.DocumentElement.AppendChild($one.ImportNode($n, $true)) | Out-Null }
	}
	$one.DocumentElement.AppendChild($one.ImportNode($entry.Item, $true)) | Out-Null
	if ($shared) { $one.DocumentElement.AppendChild($one.ImportNode($shared, $true)) | Out-Null }
	$settings = New-Object System.Xml.XmlWriterSettings
	$settings.OmitXmlDeclaration = $true
	$settings.Encoding = New-Object System.Text.UTF8Encoding $false
	$ms = New-Object System.IO.MemoryStream
	$w = [System.Xml.XmlWriter]::Create($ms, $settings)
	$one.Save($w)
	$w.Close()
	return $ms.ToArray()
}

if ($DryRun) {
	foreach ($e in $todo) {
		$bytes = Get-ClipBytes $e
		Write-Host ("  {0,-24} {1,8:N0} bytes" -f $e.Name, $bytes.Length)
	}
	Write-Host "Dry run: nothing uploaded."
	exit 0
}

# --- upload ----------------------------------------------------------------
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
$http.DefaultRequestHeaders.Add("x-api-key", $key)

if ($UserId -ne "") { $creator = @{ userId = $UserId } } else { $creator = @{ groupId = $GroupId } }

function Send-WithRetry([scriptblock]$make) {
	for ($try = 1; $try -le 6; $try++) {
		try {
			$resp = $http.SendAsync((& $make)).GetAwaiter().GetResult()
		} catch {
			Write-Host "    Couldn't reach Roblox ($($_.Exception.Message)); trying again in $(10 * $try) s..."
			Start-Sleep -Seconds (10 * $try)
			$code = 0; $body = "$($_.Exception.Message)"
			continue
		}
		$body = $resp.Content.ReadAsStringAsync().GetAwaiter().GetResult()
		$code = [int]$resp.StatusCode
		if ($code -eq 429 -or $code -ge 500) {
			$wait = 15 * $try
			if ($resp.Headers.RetryAfter -and $resp.Headers.RetryAfter.Delta) { $wait = [int]$resp.Headers.RetryAfter.Delta.Value.TotalSeconds + 1 }
			Write-Host "    Roblox said $code; waiting $wait s and trying again..."
			Start-Sleep -Seconds $wait
			continue
		}
		return @{ Code = $code; Body = $body }
	}
	return @{ Code = $code; Body = $body }
}

$done = 0
foreach ($e in $todo) {
	$bytes = Get-ClipBytes $e
	$request = @{
		assetType = "Animation"
		displayName = "Farmerville $($e.Name)"
		description = "Farmerville animal clip $($e.Name)"
		creationContext = @{ creator = $creator }
	} | ConvertTo-Json -Depth 5 -Compress
	Write-Host ("[{0}/{1}] {2}" -f ($done + 1), $todo.Count, $e.Name)
	$r = Send-WithRetry {
		$form = New-Object System.Net.Http.MultipartFormDataContent
		$form.Add((New-Object System.Net.Http.StringContent($request, [System.Text.Encoding]::UTF8, "application/json")), "request")
		$fileContent = New-Object System.Net.Http.ByteArrayContent(, $bytes)
		$fileContent.Headers.ContentType = [System.Net.Http.Headers.MediaTypeHeaderValue]::Parse("model/x-rbxm")
		$form.Add($fileContent, "fileContent", "$($e.Name).rbxmx")
		$msg = New-Object System.Net.Http.HttpRequestMessage([System.Net.Http.HttpMethod]::Post, "$Api/assets")
		$msg.Content = $form
		$msg
	}
	if ($r.Code -eq 401 -or $r.Code -eq 403) {
		Fail "Roblox refused the key ($($r.Code)): $($r.Body)`nCheck the key has the 'assets' API with Read and Write, that it isn't limited to other IP addresses, and that -UserId/-GroupId is the key's owner."
	}
	if ($r.Code -ge 300) { Write-Host "    Upload failed ($($r.Code)): $($r.Body)" -ForegroundColor Yellow; continue }
	$op = ($r.Body | ConvertFrom-Json)
	$assetId = $null
	if ($op.done -and $op.response) { $assetId = $op.response.assetId }
	$path = $op.path
	for ($poll = 0; -not $assetId -and $poll -lt 30; $poll++) {
		Start-Sleep -Seconds 2
		$p = Send-WithRetry { New-Object System.Net.Http.HttpRequestMessage([System.Net.Http.HttpMethod]::Get, "$Api/$path") }
		if ($p.Code -ge 300) { continue }
		$o = $p.Body | ConvertFrom-Json
		if ($o.done) {
			if ($o.response) { $assetId = $o.response.assetId } else { Write-Host "    Roblox rejected it: $($p.Body)" -ForegroundColor Yellow; break }
		}
	}
	if (-not $assetId) { Write-Host "    No id yet for $($e.Name); run the script again later to retry it." -ForegroundColor Yellow; continue }
	$ids[$e.Name] = "rbxassetid://$assetId"
	Write-IdsLuau
	Write-Host "    rbxassetid://$assetId"
	$done++
	Start-Sleep -Milliseconds 700
}
Write-IdsLuau
$http.Dispose()
Write-Host ""
Write-Host "Uploaded $done of $($todo.Count). Ids are in src/shared/AnimalClipIds.luau."
Write-Host "Next: let Rojo sync (or restart it), then File > Publish to Roblox in Studio."
