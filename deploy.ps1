[CmdletBinding()]
param(
    [string]$PackagePath,
    [string]$ServerRoot = 'C:\Users\Julian\Documents\DesktopCleanup\beammp_Server\windows',
    [switch]$SkipBuild,
    # Replace all the server's data files (arenas, scores, car stats, vehicle classes; see Test-ServerOwnedPath)
    # with the ones from the package, discarding everything changed live on the server.
    [switch]$OverwriteData,
    # Restart the server even when a reload would do (see the end of this script).
    [switch]$Restart
)

# Files the server changes while running. They are only copied when the server doesn't have them yet,
# unless -OverwriteData is given. Use copyArenasFromServer.ps1 to bring live edits back into the repo.
function Test-ServerOwnedPath([string]$relativePath) {
    $relativePath -ieq 'Server\Sumo\Data\arenas.json' -or
    $relativePath -ieq 'Server\Sumo\Data\scores.json' -or
    $relativePath -ieq 'Server\Sumo\Data\scoresLock.json' -or
    $relativePath -ieq 'Server\Sumo\Data\carStats.json' -or
    $relativePath -ilike 'Server\Sumo\Data\arenas\*' -or
    # vehicle classes edited in the admin menu
    $relativePath -ieq 'Server\Sumo\Data\allowedConfigs.json' -or
    # arenas and classes disabled in the admin menu
    $relativePath -ieq 'Server\Sumo\Data\disabled.json' -or
    $relativePath -ilike 'Server\Sumo\Data\vehicles\*.pc' -or
    # car pictures taken from the admin menu
    $relativePath -ilike 'Server\Sumo\Data\vehicles\*.jpg'
}

$ErrorActionPreference = 'Stop'

if (-not $PackagePath) {
    $PackagePath = Join-Path $PSScriptRoot 'export\BeamMP-Sumo.zip'
    if (-not $SkipBuild) {
        # Same steps as the "Compress Release" VS Code task.
        $sevenZip = Get-Command 7z -ErrorAction SilentlyContinue
        if (-not $sevenZip) {
            throw '7z was not found on PATH; it is required to build the release package.'
        }
        $python = Get-Command python -ErrorAction SilentlyContinue
        if (-not $python) {
            throw 'python was not found on PATH; it builds the client zips (tools/build_packs.py).'
        }
        $exportPath = Join-Path $PSScriptRoot 'export'
        New-Item -ItemType Directory -Force -Path $exportPath | Out-Null
        Remove-Item -LiteralPath $PackagePath -Force -ErrorAction SilentlyContinue

        # The client mod is a core zip (SumoGamemode.zip) plus asset packs (SumoAssets_*.zip), each under the
        # event server's 100 MB upload limit; see tools/assetPacks.json. Packs whose files did not change are kept.
        & $python.Source (Join-Path $PSScriptRoot 'tools\build_packs.py') --out (Join-Path $exportPath 'Client')
        if ($LASTEXITCODE -ne 0) { throw "Building the client zips failed (exit code $LASTEXITCODE)." }
        Push-Location $exportPath
        try {
            # -mx0: the client zips are compressed already
            & $sevenZip.Source a -tzip -mx0 BeamMP-Sumo.zip Client\*.zip ..\Server -aoa -r | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "7z failed building the release zip (exit code $LASTEXITCODE)." }
        } finally {
            Pop-Location
        }
        Write-Host "Built $PackagePath"
    }
}

$package = Get-Item -LiteralPath $PackagePath
if ($package.Extension -ne '.zip') {
    throw "The packaged mod must be a zip archive: $PackagePath"
}

$resourcesPath = Join-Path $ServerRoot 'Resources'
$serverExecutable = Join-Path $ServerRoot 'BeamMP-Server.exe'

if (-not (Test-Path -LiteralPath $resourcesPath -PathType Container)) {
    throw "BeamMP Resources directory not found: $resourcesPath"
}

if (-not (Test-Path -LiteralPath $serverExecutable -PathType Leaf)) {
    throw "BeamMP server executable not found: $serverExecutable"
}

$destinationPath = Join-Path $resourcesPath $package.Name
$stagingPath = Join-Path $resourcesPath ".$($package.Name).deploying"

Remove-Item -LiteralPath $stagingPath -Force -ErrorAction SilentlyContinue
Copy-Item -LiteralPath $package.FullName -Destination $stagingPath
Move-Item -LiteralPath $stagingPath -Destination $destinationPath -Force
Write-Host "Deployed $($package.Name) to $resourcesPath"

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$keptServerFiles = 0
$packagedClientZips = @{}
$changedServerCode = @()
$archive = [System.IO.Compression.ZipFile]::OpenRead($destinationPath)
try {
    foreach ($entry in $archive.Entries) {
        $relativePath = $entry.FullName.Replace('/', '\')
        if (-not ($relativePath.StartsWith('Client\') -or $relativePath.StartsWith('Server\'))) {
            continue
        }
        if (-not $entry.Name) {
            continue
        }
        if ($relativePath -ilike 'Client\*.zip') {
            $packagedClientZips[$entry.Name.ToLowerInvariant()] = $true
        }

        $resourcePath = Join-Path $resourcesPath $relativePath
        if (-not $OverwriteData -and (Test-ServerOwnedPath $relativePath) -and (Test-Path -LiteralPath $resourcePath -PathType Leaf)) {
            $keptServerFiles++
            continue
        }
        # Server code that changes needs a restart; client zips and server data alone can be reloaded.
        if ($relativePath -like 'Server\*' -and -not ($relativePath -like 'Server\*\Data\*')) {
            $existing = if (Test-Path -LiteralPath $resourcePath -PathType Leaf) { [IO.File]::ReadAllBytes($resourcePath) } else { $null }
            $reader = $entry.Open(); $buffer = [IO.MemoryStream]::new()
            try { $reader.CopyTo($buffer) } finally { $reader.Dispose() }
            if ($null -eq $existing -or -not [Linq.Enumerable]::SequenceEqual([byte[]]$existing, $buffer.ToArray())) {
                $changedServerCode += $relativePath
            }
        }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $resourcePath) | Out-Null
        $source = $entry.Open()
        try {
            $destination = [IO.File]::Open($resourcePath, [IO.FileMode]::Create, [IO.FileAccess]::Write)
            try {
                $source.CopyTo($destination)
            } finally {
                $destination.Dispose()
            }
        } finally {
            $source.Dispose()
        }
    }
} finally {
    $archive.Dispose()
}
Write-Host "Unpacked Client and Server resources for BeamMP."

# The server sends every zip in Resources/Client to the players, so a pack that is no longer part of the mod
# (or the 168 MB all-in-one SumoGamemode.zip of older builds, now replaced by the core zip) would load twice.
$clientResources = Join-Path $resourcesPath 'Client'
foreach ($name in @('SumoGamemode.zip', 'SumoAssets_*.zip')) {
    Get-ChildItem -LiteralPath $clientResources -Filter $name -File -ErrorAction SilentlyContinue |
        Where-Object { -not $packagedClientZips.ContainsKey($_.Name.ToLowerInvariant()) } |
        ForEach-Object {
            Remove-Item -LiteralPath $_.FullName -Force
            Write-Host "Removed $($_.Name) from Resources\Client: it is not part of this build."
        }
}
if ($keptServerFiles -gt 0) {
    Write-Host "Kept $keptServerFiles server data file(s) (arenas, scores, car stats, vehicle classes) already on the server; pass -OverwriteData to replace them."
}

# Started with tools/serverHost/BeamMP-Server-Host.ps1 instead of the watchdog, the server takes console
# commands from server-commands.txt. Then new client zips only need `reloadmods`: no restart, nobody kicked.
# Players get the new mod when they rejoin.
$hostStateFile = Join-Path $ServerRoot 'server-host.json'
$serverHost = $null
if (Test-Path -LiteralPath $hostStateFile) {
    try {
        $serverHost = Get-Content -LiteralPath $hostStateFile -Raw | ConvertFrom-Json
        if (-not (Get-Process -Id $serverHost.hostPid -ErrorAction SilentlyContinue) -or
            -not (Get-Process -Id $serverHost.serverPid -ErrorAction SilentlyContinue)) { $serverHost = $null }
    } catch { $serverHost = $null }
}
if ($serverHost -and -not $Restart -and $changedServerCode.Count -eq 0) {
    $serverLog = Join-Path $ServerRoot 'server-console.log'   # written by the host; Server.log leaves out command answers
    $logLinesBefore = @(Get-Content -LiteralPath $serverLog -ErrorAction SilentlyContinue).Count
    Add-Content -LiteralPath (Join-Path $ServerRoot 'server-commands.txt') -Value 'reloadmods'
    $deadline = (Get-Date).AddSeconds(20)
    $reloaded = $false
    while (-not $reloaded -and (Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
        $reloaded = @(Get-Content -LiteralPath $serverLog -ErrorAction SilentlyContinue | Select-Object -Skip $logLinesBefore) -match 'Mods reloaded|Loaded \d+ Mods' | Select-Object -First 1
    }
    if ($reloaded) {
        Write-Host "Reloaded the client mods without restarting the server (PID $($serverHost.serverPid)). Rejoin to get them."
        return
    }
    Write-Warning 'The server did not confirm reloadmods within 20 s; restarting it instead.'
} elseif ($serverHost -and $changedServerCode.Count -gt 0) {
    Write-Host "Server code changed ($($changedServerCode.Count) file(s), e.g. $($changedServerCode[0])): restarting the server."
}

function Get-TargetServerProcesses {
    Get-Process -Name 'BeamMP-Server' -ErrorAction SilentlyContinue |
        Where-Object {
            $_.Path -and
            [string]::Equals(
                [IO.Path]::GetFullPath($_.Path).TrimEnd('\'),
                [IO.Path]::GetFullPath($serverExecutable).TrimEnd('\'),
                [StringComparison]::OrdinalIgnoreCase
            )
        }
}

$previousProcessIds = @((Get-TargetServerProcesses).Id)
if ($previousProcessIds.Count -eq 0) {
    Write-Host 'No matching BeamMP server process is running.'
} else {
    foreach ($serverProcess in Get-TargetServerProcesses) {
        $processId = $serverProcess.Id
        $closed = $serverProcess.CloseMainWindow()
        if ($closed) {
            $serverProcess.WaitForExit(5000) | Out-Null
        }

        $serverProcess.Refresh()
        if (-not $serverProcess.HasExited) {
            Stop-Process -Id $processId
            $serverProcess.WaitForExit(10000) | Out-Null
        }
    }
    Write-Host "Stopped BeamMP server process(es): $($previousProcessIds -join ', ')"
}

$newServerProcess = $null
if ($previousProcessIds.Count -gt 0) {
    $deadline = (Get-Date).AddSeconds(15)
    do {
        Start-Sleep -Milliseconds 500
        $newServerProcess = Get-TargetServerProcesses |
            Where-Object { $previousProcessIds -notcontains $_.Id } |
            Select-Object -First 1
    } while (-not $newServerProcess -and (Get-Date) -lt $deadline)
}

if (-not $newServerProcess) {
    $newServerProcess = Start-Process `
        -FilePath $serverExecutable `
        -WorkingDirectory $ServerRoot `
        -PassThru
    Start-Sleep -Seconds 2
}

if ($newServerProcess.HasExited) {
    throw "BeamMP server exited during startup (PID $($newServerProcess.Id))."
}

Write-Host "BeamMP server is running with PID $($newServerProcess.Id)"
