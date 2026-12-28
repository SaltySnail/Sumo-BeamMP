# Runs BeamMP-Server.exe like BeamMP-Server-Watchdog.bat does (restart after a crash or exit, back up the
# log first), but keeps the server's console input, so other programs can send it console commands.
# deploy.ps1 uses that to run `reloadmods` instead of restarting the server.
#
#   Send a command:  add a line to server-commands.txt next to the server (e.g. `reloadmods`, `say hi`).
#   Type a command:  type it in this window and press Enter.
#   Stop for good:   type `exit` here (or create server-host.stop), or close this window.
#
# Install: copy this file and "BeamMP Server Host.cmd" next to BeamMP-Server.exe and start the .cmd
# instead of the watchdog. server-host.json tells deploy.ps1 which host and server process are running.
param([string]$ServerRoot = $PSScriptRoot)

$ErrorActionPreference = 'Stop'
$exe = Join-Path $ServerRoot 'BeamMP-Server.exe'
$commandFile = Join-Path $ServerRoot 'server-commands.txt'
$stateFile = Join-Path $ServerRoot 'server-host.json'
$stopFile = Join-Path $ServerRoot 'server-host.stop'
# Everything the server prints, also the answers to console commands, which Server.log leaves out.
$consoleLog = Join-Path $ServerRoot 'server-console.log'
if (-not (Test-Path -LiteralPath $exe)) { throw "BeamMP-Server.exe not found in $ServerRoot" }
try { $Host.UI.RawUI.WindowTitle = 'BeamMP Server Host' } catch { }

function Write-HostLine([string]$text, [string]$color = 'DarkCyan') {
    Write-Host "[host $(Get-Date -Format HH:mm:ss)] $text" -ForegroundColor $color
}

# Lines waiting in server-commands.txt; the file is renamed first so no line written meanwhile is lost.
function Read-QueuedCommands {
    if (-not (Test-Path -LiteralPath $commandFile)) { return @() }
    $taking = "$commandFile.taking"
    try { Move-Item -LiteralPath $commandFile -Destination $taking -Force } catch { return @() }
    $queued = @(Get-Content -LiteralPath $taking | Where-Object { $_.Trim() })
    Remove-Item -LiteralPath $taking -Force
    return $queued
}

$typed = [System.Text.StringBuilder]::new()
$stopping = $false
Remove-Item -LiteralPath $stopFile -Force -ErrorAction SilentlyContinue

while (-not $stopping) {
    $psi = [Diagnostics.ProcessStartInfo]::new($exe)
    $psi.WorkingDirectory = $ServerRoot
    $psi.UseShellExecute = $false
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $server = [Diagnostics.Process]::Start($psi)
    $server.StandardInput.AutoFlush = $true
    $outputs = @($server.StandardOutput, $server.StandardError)
    $pending = @($outputs[0].ReadLineAsync(), $outputs[1].ReadLineAsync())
    Write-HostLine "BeamMP server started (PID $($server.Id))" 'Cyan'
    [IO.File]::WriteAllText($stateFile, (@{ hostPid = $PID; serverPid = $server.Id; started = (Get-Date).ToString('o'); commandFile = $commandFile } | ConvertTo-Json))

    while (-not $server.HasExited -or ($pending | Where-Object { $_ -and $_.IsCompleted })) {
        # show and keep the server's output
        for ($i = 0; $i -lt 2; $i++) {
            while ($pending[$i] -and $pending[$i].IsCompleted) {
                $line = $pending[$i].Result
                if ($null -eq $line) { $pending[$i] = $null; break }
                Write-Host $line
                [IO.File]::AppendAllText($consoleLog, $line + [Environment]::NewLine)
                $pending[$i] = $outputs[$i].ReadLineAsync()
            }
        }
        if ($server.HasExited) { continue }
        $commands = @(Read-QueuedCommands)
        try {
            while ([Console]::KeyAvailable) {
                $key = [Console]::ReadKey($true)
                if ($key.Key -eq 'Enter') { Write-Host ''; $commands += $typed.ToString(); [void]$typed.Clear() }
                elseif ($key.Key -eq 'Backspace') { if ($typed.Length) { [void]$typed.Remove($typed.Length - 1, 1); Write-Host "`b `b" -NoNewline } }
                elseif ($key.KeyChar -and -not [char]::IsControl($key.KeyChar)) { [void]$typed.Append($key.KeyChar); Write-Host $key.KeyChar -NoNewline }
            }
        } catch { }   # no console to read keys from (started hidden)
        foreach ($command in $commands) {
            $command = $command.Trim()
            if (-not $command) { continue }
            if ($command -eq 'exit') { $stopping = $true }
            Write-HostLine "> $command"
            try { $server.StandardInput.WriteLine($command) } catch { Write-HostLine "could not send it: $($_.Exception.Message)" 'Yellow' }
        }
        if (Test-Path -LiteralPath $stopFile) {
            $stopping = $true
            Remove-Item -LiteralPath $stopFile -Force
            try { $server.StandardInput.WriteLine('exit') } catch { }
            if (-not $server.WaitForExit(15000)) { $server.Kill() }
        }
        Start-Sleep -Milliseconds 100
    }

    Copy-Item -LiteralPath $consoleLog -Destination "$consoleLog.previous" -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $consoleLog -Force -ErrorAction SilentlyContinue
    Write-HostLine "BeamMP server stopped (exit code $($server.ExitCode))" 'Yellow'
    Copy-Item -LiteralPath (Join-Path $ServerRoot 'Server_previous.log') -Destination (Join-Path $ServerRoot 'Server_previous_previous.log') -Force -ErrorAction SilentlyContinue
    Copy-Item -LiteralPath (Join-Path $ServerRoot 'Server.log') -Destination (Join-Path $ServerRoot 'Server_previous.log') -Force -ErrorAction SilentlyContinue
    if (-not $stopping) { Write-HostLine 'restarting it' 'Yellow'; Start-Sleep -Seconds 1 }
}
Remove-Item -LiteralPath $stateFile -Force -ErrorAction SilentlyContinue
Write-HostLine 'stopped for good'
