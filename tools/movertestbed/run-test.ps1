<#
.SYNOPSIS
Plays one round on an arena with moving parts on the local test server and checks the parts in the bot's game.

.DESCRIPTION
    pwsh -File tools/movertestbed/run-test.ps1 -Arena MoverTestbed

Uses the Sumo bots of C:\Users\Julian\Documents\dev\second-client (their autoJoin.lua needs the "lua" control command).
Steps: checks that the server has the moving-parts code and the client mod has the arena's props, waits until no round
runs (Server.log: "scores.lock is released"), copies the arena to the server's Data folder (deploy.ps1 never does) with a
backup, makes the first bot an admin for the test, stops the bots' driving, picks the arena and starts a round. During
the round it samples the parts and parks a test car per part (tools/movertestbed/spots/<arena>.json, or one on every lift
and in front of every arm). After the round it takes the admin rights back, sets the arena back to random, lets the bots
drive again and judges the run with tools/movertestbed/check.lua, which prints PASS/FAIL per check.

Safe with someone playing: it only picks the arena and starts a round between rounds, never stops a game without
-userpath (yours), never passes -Force to sumo-bots.ps1 and never restarts the server. Exit code 0 when everything passed.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Arena,
    [string]$ServerRoot = 'C:\Users\Julian\Documents\DesktopCleanup\beammp_Server\windows',
    [int]$ServerPort = 30814,
    [string]$BotFolder = 'C:\Users\Julian\Documents\dev\second-client',
    [ValidateRange(2, 8)][int]$Bots = 2,       # a round needs two players, and it ends when one is left
    [int]$MaxRoundMinutes = 6,                 # how long to wait for the round; it usually ends at the first safezone
    [int]$IdleTimeoutMinutes = 30,             # how long to wait for the round someone else plays to end
    [switch]$RestartBots,                      # restart bots whose autoJoin.lua has no "lua" command (only those with -userpath)
    [string]$OutDir = ''
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$data = Join-Path $ServerRoot 'Resources\Server\Sumo\Data'
$serverLog = Join-Path $ServerRoot 'Server.log'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
if (-not $OutDir) { $OutDir = Join-Path $env:TEMP "movertest\$Arena-$stamp" }
$backupDir = Join-Path $ServerRoot "SumoBackups\movertest-$stamp"
$failures = [System.Collections.Generic.List[string]]::new()

function Say([string]$Text) { Write-Host "[movertest] $Text" }
function Stop-Test([string]$Why) {
    Write-Host "FAIL  $Why"
    Write-Host "`nFAILED: the test could not run"
    exit 1
}

# --- before anything changes ---------------------------------------------------------------------------------
$movingPath = Join-Path $repo "Server\Sumo\Data\arenas\$Arena\moving.json"
if (-not (Test-Path $movingPath)) { Stop-Test "no $movingPath" }
if (-not (Get-Command nvim -ErrorAction SilentlyContinue)) { Stop-Test 'nvim is needed for check.lua' }
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Stop-Test 'python is needed for install_arena.py' }
if (-not (Test-Path $serverLog)) { Stop-Test "no server at $ServerRoot" }
if (-not (Test-Path (Join-Path $ServerRoot 'Resources\Server\Sumo\SumoMovers.lua'))) {
    Stop-Test "the server has no SumoMovers.lua: deploy a build with the moving parts first (and restart the server)"
}
$moving = Get-Content $movingPath -Raw | ConvertFrom-Json
$models = @($moving.parts | ForEach-Object { if ($_.model) { $_.model } elseif ($_.type -eq 'arm') { 'sumo_arm' } elseif ($_.type -eq 'lift') { 'sumo_lift' } }) | Sort-Object -Unique
$zipPath = Join-Path $ServerRoot 'Resources\Client\SumoGamemode.zip'
if (-not (Test-Path $zipPath)) { Stop-Test "no client mod at $zipPath" }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($zipPath)
try {
    $entries = @($zip.Entries | ForEach-Object { $_.FullName.Replace('\', '/') })
} finally { $zip.Dispose() }
$missing = @($models | Where-Object { $m = $_; -not ($entries | Where-Object { $_ -like "vehicles/$m/*" }) })
if ($missing) { Stop-Test "the client mod on the server has no $($missing -join ', '): deploy a build with them first" }
if (-not ($entries -contains 'lua/ge/extensions/SumoMovers.lua')) { Stop-Test 'the client mod on the server has no SumoMovers.lua: deploy first' }
if (-not (Get-NetTCPConnection -State Listen -LocalPort $ServerPort -ErrorAction SilentlyContinue)) { Stop-Test "no server listens on port $ServerPort" }

New-Item -ItemType Directory -Force (Join-Path $OutDir 'samples') | Out-Null
Copy-Item $movingPath (Join-Path $OutDir 'moving.json')
$spotsFile = Join-Path $PSScriptRoot "spots\$Arena.json"
$spotArgs = @('-l', (Join-Path $PSScriptRoot 'check.lua'), 'spots', $movingPath)
if (Test-Path $spotsFile) { $spotArgs += $spotsFile }
$spotsJson = (& nvim @spotArgs 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or (-not $spotsJson.StartsWith('[') -and $spotsJson -ne '{}')) { Stop-Test "check.lua spots: $spotsJson" }
Set-Content (Join-Path $OutDir 'spots.json') $spotsJson -Encoding utf8
$spotCount = if ($spotsJson -eq '{}') { 0 } else { @($spotsJson | ConvertFrom-Json).Count }
Say "$($moving.parts.Count) parts, $spotCount test cars; results go to $OutDir"

# --- the bots --------------------------------------------------------------------------------------------------
function Get-Bots {
    # games started by the bot scripts: those have -userpath, the player's own game doesn't
    $roots = Get-CimInstance Win32_Process -Filter "Name = 'BeamNG.drive.x64.exe'" |
        Where-Object { $_.CommandLine -match '-userpath\s+"?([^"]+?)"?\s+-' -and $_.CommandLine -notmatch '--type=' } |
        ForEach-Object { if ($_.CommandLine -match '-userpath\s+"?([^"]+?)"?\s+-') { $Matches[1].Trim() } } | Sort-Object -Unique
    foreach ($root in $roots) {
        $current = Join-Path $root 'current'
        $config = Join-Path $current 'autoJoin.json'
        if (-not (Test-Path $config)) { continue }
        $cfg = Get-Content $config -Raw | ConvertFrom-Json
        if ([int]$cfg.port -ne $ServerPort -or $cfg.host -notin @('127.0.0.1', 'localhost')) { continue }
        $status = try { Get-Content (Join-Path $current 'autoJoin.status.json') -Raw | ConvertFrom-Json } catch { $null }
        [pscustomobject]@{ Root = $root; Current = $current; Name = $status.name; Status = [string]$status.status; Drive = [string]$cfg.drive; }
    }
}

function Wait-BotsReady([int]$Seconds) {
    $until = (Get-Date).AddSeconds($Seconds)
    do {
        $ready = @(Get-Bots | Where-Object { $_.Status -like 'done*' -and $_.Name })
        if ($ready.Count -ge $Bots) { return $ready }
        Start-Sleep 5
    } while ((Get-Date) -lt $until)
    return $ready
}

function Send-BotCommand($Bot, [hashtable]$Command) {
    $file = Join-Path $Bot.Current 'autoJoin.command.json'
    $until = (Get-Date).AddSeconds(10)
    while ((Test-Path $file) -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 100 } # the last one isn't read yet
    $temp = "$file.tmp"
    Set-Content $temp ($Command | ConvertTo-Json -Compress -Depth 5) -Encoding utf8 -NoNewline
    Move-Item $temp $file -Force
}

# Runs Game Engine Lua in the bot, returns the raw answer (JSON text) or $null after the timeout
function Invoke-BotLua($Bot, [string]$Code, [int]$Timeout = 15) {
    $id = Get-Random -Minimum 1 -Maximum 99999
    $result = Join-Path $Bot.Current 'autoJoin.result.json'
    Remove-Item $result -ErrorAction SilentlyContinue
    Send-BotCommand $Bot @{ command = 'lua'; arg = $Code; id = $id }
    $until = (Get-Date).AddSeconds($Timeout)
    while ((Get-Date) -lt $until) {
        if (Test-Path $result) {
            $text = try { Get-Content $result -Raw -ErrorAction Stop } catch { '' }
            if ($text -match ('"id"\s*:\s*' + $id + '\b') -and $text.TrimEnd().EndsWith('}')) {
                Remove-Item $result -ErrorAction SilentlyContinue
                return $text
            }
        }
        Start-Sleep -Milliseconds 100
    }
    return $null
}

function Get-Answer([string]$Text) { if ($Text) { try { $Text | ConvertFrom-Json } catch { $null } } }

$bots = @(Get-Bots | Where-Object { $_.Status -like 'done*' -and $_.Name })
if ($bots.Count -lt $Bots) {
    Say "starting bots: $($bots.Count) of $Bots are on the server"
    & (Join-Path $BotFolder 'sumo-bots.ps1') -Count $Bots -NoWindow -ServerPort $ServerPort | Out-Host
    $bots = @(Wait-BotsReady 300)
}
if ($bots.Count -lt $Bots) { Stop-Test "only $($bots.Count) of $Bots bots are on the server (sumo-bots.ps1 may lack memory for more)" }
$bots = @($bots | Select-Object -First $Bots)
$probe = Get-Content (Join-Path $PSScriptRoot 'probe.lua') -Raw
$old = @()
foreach ($bot in $bots) {
    $answer = Get-Answer (Invoke-BotLua $bot $probe 15)
    if (-not $answer -or $answer.result -ne 'probe ready') { $old += $bot }
}
if ($old -and $RestartBots) {
    foreach ($bot in $old) {
        Say "restarting the bot in $($bot.Root): its autoJoin.lua has no lua command"
        & (Join-Path $BotFolder 'stop-second-client.ps1') -ProfileRoot $bot.Root | Out-Host
    }
    & (Join-Path $BotFolder 'sumo-bots.ps1') -Count $Bots -NoWindow -ServerPort $ServerPort | Out-Host
    $bots = @(Wait-BotsReady 300 | Select-Object -First $Bots)
    $old = @()
    foreach ($bot in $bots) {
        $answer = Get-Answer (Invoke-BotLua $bot $probe 15)
        if (-not $answer -or $answer.result -ne 'probe ready') { $old += $bot }
    }
}
if ($old) { Stop-Test "no answer from the bot(s) in $(($old | ForEach-Object Root) -join ', '): their autoJoin.lua is older than the lua command, restart them or pass -RestartBots" }
$main = $bots[0]
$movingText = Get-Content $movingPath -Raw
$answer = Get-Answer (Invoke-BotLua $main "moverProbe.parts = jsonDecode([==[$movingText]==]).parts return #moverProbe.parts")
if (-not $answer.ok) { Stop-Test "the probe can't read moving.json: $($answer.error)" }
Say "bots: $(($bots | ForEach-Object Name) -join ', ')"

# --- wait until no round runs ------------------------------------------------------------------------------------
function Test-Idle {
    $lines = Get-Content $serverLog -Tail 4000
    $started, $released = -1, -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match 'Chosen class:|SpawnSumoGoal called|Sumo game starting') { $started = $i }
        elseif ($lines[$i] -match 'scores\.lock is released') { $released = $i }
    }
    $sample = Get-Answer (Invoke-BotLua $main 'local s = moverProbe.sample() return {gameRunning = s.gameRunning}' 10)
    return ($released -gt $started -or $started -lt 0) -and $sample -and -not $sample.result.gameRunning
}
$until = (Get-Date).AddMinutes($IdleTimeoutMinutes)
while (-not (Test-Idle)) {
    if ((Get-Date) -gt $until) { Stop-Test "a round was still running after $IdleTimeoutMinutes minutes" }
    Say 'a round is running, waiting for it to end'
    Start-Sleep 10
}

# --- the round ---------------------------------------------------------------------------------------------------
$logStart = (Get-Item $serverLog).Length
$botLogStart = @{}
foreach ($bot in $bots) { $botLogStart[$bot.Name] = (Get-Item (Join-Path $bot.Current 'beamng.log')).Length }
Copy-Item (Join-Path $data 'scores.json') (Join-Path $OutDir 'scores-before.json') -ErrorAction SilentlyContinue
$adminAdded = $false
$arenaPicked = $false
$ended = $false
$sampleNo = 0

function Save-Sample([string]$Phase) {
    $text = Invoke-BotLua $main 'return moverProbe.sample()' 10
    if (-not $text) { return $null }
    $script:sampleNo++
    Set-Content (Join-Path $OutDir ('samples\{0:D4}-{1}.json' -f $script:sampleNo, $Phase)) $text -Encoding utf8
    return (Get-Answer $text).result
}

function Chat([string]$Text) {
    $answer = Get-Answer (Invoke-BotLua $main "return moverProbe.chat([==[$Text]==])")
    if (-not $answer -or -not $answer.result) { $failures.Add("the bot could not send '$Text'") }
}

try {
    Say "installing $Arena on the server (backup in $backupDir)"
    & python (Join-Path $PSScriptRoot 'install_arena.py') install $data $Arena $backupDir | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'install_arena.py install failed' }
    & python (Join-Path $PSScriptRoot 'install_arena.py') admins-add $data $backupDir $main.Name | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'install_arena.py admins-add failed' }
    $adminAdded = $true
    Start-Sleep 5 # the server reads settings.json again within 2 s
    foreach ($bot in $bots) { Send-BotCommand $bot @{ command = 'stop' } }
    Chat '/sumo reload arenas'
    Start-Sleep 2
    if (-not (Test-Idle)) { throw 'someone started a round in the meantime' }
    Chat "/sumo arena $Arena"
    $arenaPicked = $true
    Start-Sleep 2
    Chat '/sumo start' # with minutes it would change the round length for every later round
    Say "round started on $Arena"

    $spawned = $false
    $partsSince = $null
    $sawRound = $false
    $deadline = (Get-Date).AddMinutes($MaxRoundMinutes)
    $startBy = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline) {
        $s = Save-Sample 'round'
        if ($s) {
            if ($s.gameRunning) { $sawRound = $true }
            $parts = @($s.parts | Where-Object { $_.known })
            if ($sawRound -and -not $partsSince -and $parts.Count -ge $moving.parts.Count) { $partsSince = Get-Date }
            # swings spawn level and tilt to their start in about a second: park the cars once every part is in place
            if (-not $spawned -and $partsSince -and ((Get-Date) - $partsSince).TotalSeconds -ge 3) {
                if ($s.arena -and $s.arena -ne $Arena) { throw "the round is played on $($s.arena), not $Arena" }
                if ($spotCount -gt 0) {
                    $text = Invoke-BotLua $main "return moverProbe.spawnCars(jsonDecode([==[$spotsJson]==]))" 30
                    if ($text) { Set-Content (Join-Path $OutDir 'spawned.json') $text -Encoding utf8 }
                    Say "parked $spotCount test cars"
                }
                $spawned = $true
            }
            if ($sawRound -and -not $s.gameRunning) { $ended = $true; break }
        }
        if (-not $sawRound -and (Get-Date) -gt $startBy) { throw "no round started on $Arena within 2 minutes (is $($main.Name) an admin? enough players?)" }
        Start-Sleep -Milliseconds 300
    }
    if (-not $ended) { $failures.Add('the round did not end in time') }
    Say 'round over'
} catch {
    $failures.Add("$_")
} finally {
    $null = Invoke-BotLua $main 'return moverProbe.clearCars()' 10
    if ($ended) {
        Start-Sleep 5
        1..3 | ForEach-Object { $null = Save-Sample 'after'; Start-Sleep 2 }
    }
    if ($arenaPicked) { Chat '/sumo arena random' }
    if ($adminAdded) { & python (Join-Path $PSScriptRoot 'install_arena.py') admins-remove $data $backupDir | Out-Host }
    foreach ($bot in $bots) {
        if ($bot.Drive -and $bot.Drive -notin @('none', 'circle', 'random', 'chase')) { Send-BotCommand $bot @{ command = 'run'; arg = $bot.Drive } }
        elseif ($bot.Drive -and $bot.Drive -ne 'none') { Send-BotCommand $bot @{ command = $bot.Drive } }
    }
}

# --- logs and the verdict ----------------------------------------------------------------------------------------
function Copy-Tail([string]$From, [long]$Offset, [string]$To) {
    $stream = [IO.File]::Open($From, 'Open', 'Read', 'ReadWrite')
    try {
        $null = $stream.Seek([Math]::Min($Offset, $stream.Length), 'Begin')
        $reader = [IO.StreamReader]::new($stream)
        Set-Content $To $reader.ReadToEnd() -Encoding utf8
    } finally { $stream.Dispose() }
}
Copy-Tail $serverLog $logStart (Join-Path $OutDir 'server.log')
foreach ($bot in $bots) { Copy-Tail (Join-Path $bot.Current 'beamng.log') $botLogStart[$bot.Name] (Join-Path $OutDir "beamng-$($bot.Name).log") }
Copy-Item (Join-Path $data 'scores.json') (Join-Path $OutDir 'scores-after.json') -ErrorAction SilentlyContinue
@{ arena = $Arena; bots = @($bots | ForEach-Object Name); started = $stamp } | ConvertTo-Json | Set-Content (Join-Path $OutDir 'run.json') -Encoding utf8

Write-Host ''
foreach ($f in $failures) { Write-Host "FAIL  runner: $f" }
& nvim -l (Join-Path $PSScriptRoot 'check.lua') check $OutDir
$checked = $LASTEXITCODE
Write-Host "Samples and logs: $OutDir"
if ($failures.Count -gt 0 -or $checked -ne 0) { exit 1 }
exit 0
