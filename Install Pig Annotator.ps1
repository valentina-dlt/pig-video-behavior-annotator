$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$repo = 'https://github.com/valentina-dlt/pig-video-behavior-annotator.git'
$docs = [Environment]::GetFolderPath('MyDocuments')
$dest = Join-Path $docs 'PiG-Annotator'
$local = Join-Path $env:LOCALAPPDATA 'PiG Annotator'
function Notify($msg) {
    [void][System.Windows.Forms.MessageBox]::Show($msg, 'PiG Annotator')
}
function RefreshPath {
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
}
function FindGit {
    $cmd = Get-Command git.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($p in @("$env:LOCALAPPDATA\Programs\Git\cmd\git.exe", "$env:ProgramFiles\Git\cmd\git.exe")) {
        if (Test-Path -LiteralPath $p) { return $p }
    }
}
function FindPython {
    $cmd = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($cmd) {
        try {
            $p = & $cmd.Source -3 -c "import sys; assert sys.version_info >= (3,9); print(sys.executable)"
            if ($LASTEXITCODE -eq 0 -and $p -and (Test-Path -LiteralPath $p)) { return $p }
        } catch {}
    }
    $paths = @()
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike '*\WindowsApps\*') { $paths += $cmd.Source }
    foreach ($base in @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles")) {
        if (Test-Path -LiteralPath $base) {
            foreach ($dir in (Get-ChildItem -LiteralPath $base -Directory -Filter 'Python3*' -ErrorAction SilentlyContinue)) {
                $paths += (Join-Path $dir.FullName 'python.exe')
            }
        }
    }
    foreach ($p in $paths) {
        if (!(Test-Path -LiteralPath $p)) { continue }
        try {
            $out = & $p -c "import sys; assert sys.version_info >= (3,9); print(sys.executable)"
            if ($LASTEXITCODE -eq 0 -and $out -and (Test-Path -LiteralPath $out)) { return $out }
        } catch {}
    }
}
function InstallPackage($id) {
    $cmd = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (!$cmd) { throw "Windows Package Manager unavailable. Ask IT to install $id." }
    & $cmd.Source install --id $id --exact --scope user --accept-package-agreements --accept-source-agreements | Out-Host
    RefreshPath
}
function ExistingServer {
    try { return Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/workspace' -TimeoutSec 2 } catch { return $null }
}
try {
    Write-Host 'Checking dependencies...'
    $git = FindGit
    if (!$git) { InstallPackage 'Git.Git'; $git = FindGit }
    if (!$git) { throw 'Git for Windows could not be verified.' }
    $python = FindPython
    if (!$python) { InstallPackage 'Python.Python.3.12'; $python = FindPython }
    if (!$python) { throw 'Python 3.9 or newer could not be verified.' }
    $env:Path = (Split-Path $git) + ';' + (Split-Path $python) + ';' + $env:Path
    $old = ExistingServer
    if ($old) { Notify 'Save annotations and close old Annotator tabs before continuing. Your existing workspace will be retained.' }
    Write-Host 'Finding existing application...'
    $shell = New-Object -ComObject WScript.Shell
    $shortcutPath = Join-Path ([Environment]::GetFolderPath('Desktop')) 'PiG Annotator.lnk'
    $candidates = @($dest, (Join-Path $local 'app'), $PSScriptRoot)
    if (Test-Path -LiteralPath $shortcutPath) {
        $link = $shell.CreateShortcut($shortcutPath)
        if ($link.WorkingDirectory) { $candidates += $link.WorkingDirectory }
    }
    if ($old -and $old.project_dir) { $candidates += [string]$old.project_dir }
    $remotes = @($repo,'https://github.com/valentina-dlt/pig-video-behavior-annotator','git@github.com:valentina-dlt/pig-video-behavior-annotator.git')
    $existing = $null
    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        if (Test-Path -LiteralPath (Join-Path $candidate '.git')) {
            $remote = & $git -C $candidate remote get-url origin
            if ($LASTEXITCODE -eq 0 -and $remote -in $remotes) { $existing = $candidate; break }
        }
    }
    if ($existing) {
        $dest = $existing
        Write-Host "Updating $dest"
        & $git -C $dest pull --ff-only
        if ($LASTEXITCODE -ne 0) { throw 'Git update failed. Existing application and research retained.' }
    } else {
        if (Test-Path -LiteralPath $dest) { throw "Documents\PiG-Annotator already exists but is not a valid Git clone. No files overwritten." }
        Write-Host 'Downloading Git-connected application to Documents...'
        & $git clone $repo $dest
        if ($LASTEXITCODE -ne 0) { throw 'Git clone failed. Check that GitHub access is active.' }
    }
    foreach ($file in @('launch.py','server.py','recover_windows.py','Open Pig Annotator.bat')) {
        if (!(Test-Path -LiteralPath (Join-Path $dest $file))) {
            & $git -C $dest restore --source=HEAD -- $file
            if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath (Join-Path $dest $file))) { throw "Missing application file: $file" }
        }
    }
    Set-Content -LiteralPath (Join-Path $dest '.python-path.txt') -Value $python -Encoding UTF8
    Set-Content -LiteralPath (Join-Path $dest '.git-path.txt') -Value $git -Encoding UTF8
    Write-Host 'Recovering existing annotation sessions...'
    & $python (Join-Path $dest 'recover_windows.py') --setup-file $PSCommandPath
    if ($LASTEXITCODE -ne 0) { throw 'Workspace recovery stopped. Existing research was retained.' }
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = Join-Path $dest 'Open Pig Annotator.bat'
    $shortcut.WorkingDirectory = $dest
    $shortcut.Arguments = ''
    $shortcut.Save()
    if ($old -and [string]$old.project_dir -ne $dest) {
        Notify 'Installation complete. Restart Windows once, then open PiG Annotator from the Desktop. Existing research files are retained.'
        exit 0
    }
    & $python (Join-Path $dest 'launch.py')
    if ($LASTEXITCODE -ne 0) { throw 'Application startup failed. See the console and pig-annotator.log in the Windows temporary folder.' }
    Notify 'Setup complete. Use the PiG Annotator desktop shortcut.'
    exit 0
} catch {
    Write-Host $_.Exception.Message
    Notify $_.Exception.Message
    exit 1
}
