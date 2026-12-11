@echo off
setlocal
title PiG Annotator Setup
set "PIG_SETUP_FILE=%~f0"
powershell.exe -NoProfile -STA -Command "$ErrorActionPreference='Stop'; $raw=[IO.File]::ReadAllText($env:PIG_SETUP_FILE); $marker=':'+'POWERSHELL_PAYLOAD'; $code=$raw.Substring($raw.IndexOf($marker)+$marker.Length); & ([scriptblock]::Create($code))"
if errorlevel 1 pause
exit /b
:POWERSHELL_PAYLOAD
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
$repo='https://github.com/valentina-dlt/pig-video-behavior-annotator.git'
$homeDir=Join-Path $env:LOCALAPPDATA 'PiG Annotator'
$dest=Join-Path $homeDir 'app'
$docs=[Environment]::GetFolderPath('MyDocuments')
$setupLog=Join-Path $homeDir 'setup.log'
New-Item -ItemType Directory -Force -Path $homeDir | Out-Null
function Tell($message){[void][Windows.Forms.MessageBox]::Show($message,'PiG Annotator Setup')}
function Step($message){Write-Host $message; Add-Content -LiteralPath $setupLog -Value $message}
function Refresh-Path {
 $env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')+';'+$env:Path
}
function Find-Git {
 $cmd=Get-Command git.exe -ErrorAction SilentlyContinue
 if($cmd){return $cmd.Source}
 foreach($p in @("$env:LOCALAPPDATA\Programs\Git\cmd\git.exe","$env:ProgramFiles\Git\cmd\git.exe")){if(Test-Path -LiteralPath $p){return $p}}
}
function Find-Python {
 $candidates=@()
 $py=Get-Command py.exe -ErrorAction SilentlyContinue
 if($py){$candidates+=@(@{exe=$py.Source;args=@('-3')})}
 $p=Get-Command python.exe -ErrorAction SilentlyContinue
 if($p -and $p.Source -notlike '*\WindowsApps\*'){$candidates+=@(@{exe=$p.Source;args=@()})}
 foreach($base in @("$env:LOCALAPPDATA\Programs\Python","$env:ProgramFiles")){
  if(Test-Path $base){Get-ChildItem $base -Directory -Filter 'Python3*' -ErrorAction SilentlyContinue | Sort-Object Name -Descending | ForEach-Object {
   $p=Join-Path $_.FullName 'python.exe'
   if(Test-Path $p){$candidates+=@(@{exe=$p;args=@()})}
  }}
 }
 foreach($c in $candidates){
  try{$exe=$c.exe;$a=$c.args;$o=& $exe @a -c "import sys; assert sys.version_info >= (3,9); print(sys.executable)" 2>$null
   if($LASTEXITCODE -eq 0 -and $o){return ($o|Select-Object -Last 1)}
  }catch{}
 }
}
function Install-Package($id){
 if(!(Get-Command winget.exe -ErrorAction SilentlyContinue)){throw "Windows Package Manager is unavailable. Ask university IT to install $id, then reopen this setup."}
 Step "Installing $id..."
 & winget.exe install --id $id --exact --scope user --accept-package-agreements --accept-source-agreements | Out-Host
 Refresh-Path
}
function Read-Workspace {
 try{return Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/workspace' -TimeoutSec 2}catch{return $null}
}
try{
 Step '1/6 Checking dependencies'
 $git=Find-Git
 if(!$git){Install-Package 'Git.Git';$git=Find-Git}
 if(!$git){throw 'Git installation could not be verified. Ask university IT to install Git for Windows.'}
 $python=Find-Python
 if(!$python){Install-Package 'Python.Python.3.12';$python=Find-Python}
 if(!$python){throw 'Python installation could not be verified. Install Python 3.12 through the university software center, then run setup again.'}
 $env:Path=(Split-Path $git)+';'+(Split-Path $python)+';'+$env:Path
 Step '2/6 Finding existing Git installation'
 $shell=New-Object -ComObject WScript.Shell
 $desktop=[Environment]::GetFolderPath('Desktop')
 $shortcutPath=Join-Path $desktop 'PiG Annotator.lnk'
 $candidates=@($dest,(Join-Path $docs 'PiG-Annotator'),(Split-Path $env:PIG_SETUP_FILE))
 if(Test-Path $shortcutPath){
  $oldLink=$shell.CreateShortcut($shortcutPath)
  $candidates+=@($oldLink.WorkingDirectory,(Split-Path $oldLink.TargetPath))
 }
 $old=Read-Workspace
 if($old -and $old.project_dir){$candidates+=$old.project_dir}
 foreach($base in @($docs,(Join-Path $env:USERPROFILE 'Downloads'),$desktop)){
  if(Test-Path $base){$candidates+=@(Get-ChildItem -LiteralPath $base -Directory -ErrorAction SilentlyContinue | Where-Object {$_.Name -match 'pig.*annotator|annotator.*pig'} | ForEach-Object {$_.FullName})}
 }
 foreach($candidate in ($candidates|Where-Object {$_}|Select-Object -Unique)){
  if(!(Test-Path -LiteralPath (Join-Path $candidate '.git'))){continue}
  $remote=& $git -C $candidate remote get-url origin 2>$null
  if($LASTEXITCODE -eq 0 -and $remote -match '^(https://github\.com/|git@github\.com:)valentina-dlt/pig-video-behavior-annotator(\.git)?
 Tell 'If GitHub asks you to sign in, use the account that accepted the PiG Annotator invitation. Setup will continue after sign-in.'
 $env:GIT_TERMINAL_PROMPT='1'
 & $git -c credential.interactive=true ls-remote $repo HEAD | Out-Host
 if($LASTEXITCODE -ne 0){throw 'GitHub access failed. Accept the repository invitation and sign in with that account, then reopen setup. No research data changed.'}
 Step '3/6 Installing application'
 if(Test-Path -LiteralPath $dest){
  if(!(Test-Path (Join-Path $dest '.git'))){throw "Existing software folder is not a Git clone: $dest. Setup will not overwrite it."}
  $remote=& $git -C $dest remote get-url origin
  if($remote -notmatch '^(https://github\.com/|git@github\.com:)valentina-dlt/pig-video-behavior-annotator(\.git)?{throw 'Existing installation has an unexpected GitHub remote. Setup stopped without overwriting it.'}
  & $git -C $dest pull --ff-only
  if($LASTEXITCODE -ne 0){throw 'Update failed; existing installation was retained.'}
 }else{
  $stage=Join-Path $homeDir ('app-install-'+[guid]::NewGuid().ToString('N'))
  & $git clone $repo $stage
  if($LASTEXITCODE -ne 0){throw 'Download failed. Reopen setup after checking GitHub access.'}
  Move-Item -LiteralPath $stage -Destination $dest
 }
 foreach($file in @('launch.py','server.py','recover_windows.py')){
  if(!(Test-Path -LiteralPath (Join-Path $dest $file))){
   & $git -C $dest restore --source=HEAD -- $file
   if($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath (Join-Path $dest $file))){throw "Required application file missing: $file. Research files were not changed."}
  }
 }
 Set-Content -LiteralPath (Join-Path $dest '.python-path.txt') -Value $python -Encoding UTF8
 Set-Content -LiteralPath (Join-Path $dest '.git-path.txt') -Value $git -Encoding UTF8
 Step '4/6 Finding saved research sessions'
 $old=Read-Workspace
 & $python (Join-Path $dest 'recover_windows.py') --setup-file $env:PIG_SETUP_FILE
 if($LASTEXITCODE -ne 0){throw 'Research recovery needs attention. Existing files have not been removed. See the setup window.'}
 Step '5/6 Checking video export tools'
 if(!(Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or !(Get-Command ffprobe.exe -ErrorAction SilentlyContinue)){
  $choice=[Windows.Forms.MessageBox]::Show('Install FFmpeg for crop previews and exports? Select No to annotate only.','PiG Annotator Setup','YesNo','Question')
  if($choice -eq 'Yes'){
   try{Install-Package 'Gyan.FFmpeg'}catch{Tell 'FFmpeg installation was unavailable. Annotation can still work; ask IT for FFmpeg before exporting.'}
  }
 }
 Step '6/6 Creating desktop shortcut and opening app'
 $shell=New-Object -ComObject WScript.Shell
 $shortcut=$shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'PiG Annotator.lnk'))
 $shortcut.TargetPath=Join-Path $dest 'Open Pig Annotator.bat'
 $shortcut.Arguments=''
 $shortcut.WorkingDirectory=$dest
 $shortcut.Save()
 if($old -and [string]$old.project_dir -ne $dest){
  Tell 'Setup complete. The previous application server is still running. Save your work and restart Windows, then use the new PiG Annotator desktop shortcut. Old files have been preserved.'
  exit 0
 }
 & $python (Join-Path $dest 'launch.py')
 if($LASTEXITCODE -ne 0){throw "The application did not start. Send the setup log and $env:TEMP\pig-annotator.log to the maintainer."}
 Tell 'Setup complete. From now on use the PiG Annotator desktop shortcut.'
 exit 0
}catch{
 Step ("ERROR: "+$_.Exception.Message)
 Tell ($_.Exception.Message+[Environment]::NewLine+'Setup log: '+$setupLog)
 exit 1
}
){
   $dest=$candidate
   Step "Reusing Git installation: $dest"
   break
  }
 }
 Step 'Checking GitHub access'
 Tell 'If GitHub asks you to sign in, use the account that accepted the PiG Annotator invitation. Setup will continue after sign-in.'
 $env:GIT_TERMINAL_PROMPT='1'
 & $git -c credential.interactive=true ls-remote $repo HEAD | Out-Host
 if($LASTEXITCODE -ne 0){throw 'GitHub access failed. Accept the repository invitation and sign in with that account, then reopen setup. No research data changed.'}
 Step '3/6 Installing application'
 if(Test-Path -LiteralPath $dest){
  if(!(Test-Path (Join-Path $dest '.git'))){throw "Existing software folder is not a Git clone: $dest. Setup will not overwrite it."}
  $remote=& $git -C $dest remote get-url origin
  if($remote -ne $repo){throw 'Existing installation has an unexpected GitHub remote. Setup stopped without overwriting it.'}
  & $git -C $dest pull --ff-only
  if($LASTEXITCODE -ne 0){throw 'Update failed; existing installation was retained.'}
 }else{
  $stage=Join-Path $homeDir ('app-install-'+[guid]::NewGuid().ToString('N'))
  & $git clone $repo $stage
  if($LASTEXITCODE -ne 0){throw 'Download failed. Reopen setup after checking GitHub access.'}
  Move-Item -LiteralPath $stage -Destination $dest
 }
 Set-Content -LiteralPath (Join-Path $dest '.python-path.txt') -Value $python -Encoding UTF8
 Set-Content -LiteralPath (Join-Path $dest '.git-path.txt') -Value $git -Encoding UTF8
 Step '4/6 Finding saved research sessions'
 $old=Read-Workspace
 & $python (Join-Path $dest 'recover_windows.py') --setup-file $env:PIG_SETUP_FILE
 if($LASTEXITCODE -ne 0){throw 'Research recovery needs attention. Existing files have not been removed. See the setup window.'}
 Step '5/6 Checking video export tools'
 if(!(Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or !(Get-Command ffprobe.exe -ErrorAction SilentlyContinue)){
  $choice=[Windows.Forms.MessageBox]::Show('Install FFmpeg for crop previews and exports? Select No to annotate only.','PiG Annotator Setup','YesNo','Question')
  if($choice -eq 'Yes'){
   try{Install-Package 'Gyan.FFmpeg'}catch{Tell 'FFmpeg installation was unavailable. Annotation can still work; ask IT for FFmpeg before exporting.'}
  }
 }
 Step '6/6 Creating desktop shortcut and opening app'
 $shell=New-Object -ComObject WScript.Shell
 $shortcut=$shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'PiG Annotator.lnk'))
 $shortcut.TargetPath=$python
 $shortcut.Arguments='"'+(Join-Path $dest 'launch.py')+'"'
 $shortcut.WorkingDirectory=$dest
 $shortcut.Save()
 if($old -and [string]$old.project_dir -ne $dest){
  Tell 'Setup complete. The previous application server is still running. Save your work and restart Windows, then use the new PiG Annotator desktop shortcut. Old files have been preserved.'
  exit 0
 }
 & $python (Join-Path $dest 'launch.py')
 if($LASTEXITCODE -ne 0){throw "The application did not start. Send the setup log and $env:TEMP\pig-annotator.log to the maintainer."}
 Tell 'Setup complete. From now on use the PiG Annotator desktop shortcut.'
 exit 0
}catch{
 Step ("ERROR: "+$_.Exception.Message)
 Tell ($_.Exception.Message+[Environment]::NewLine+'Setup log: '+$setupLog)
 exit 1
}
){throw 'Existing installation has an unexpected GitHub remote. Setup stopped without overwriting it.'}
  & $git -C $dest pull --ff-only
  if($LASTEXITCODE -ne 0){throw 'Update failed; existing installation was retained.'}
 }else{
  $stage=Join-Path $homeDir ('app-install-'+[guid]::NewGuid().ToString('N'))
  & $git clone $repo $stage
  if($LASTEXITCODE -ne 0){throw 'Download failed. Reopen setup after checking GitHub access.'}
  Move-Item -LiteralPath $stage -Destination $dest
 }
 Set-Content -LiteralPath (Join-Path $dest '.python-path.txt') -Value $python -Encoding UTF8
 Set-Content -LiteralPath (Join-Path $dest '.git-path.txt') -Value $git -Encoding UTF8
 Step '4/6 Finding saved research sessions'
 $old=Read-Workspace
 & $python (Join-Path $dest 'recover_windows.py') --setup-file $env:PIG_SETUP_FILE
 if($LASTEXITCODE -ne 0){throw 'Research recovery needs attention. Existing files have not been removed. See the setup window.'}
 Step '5/6 Checking video export tools'
 if(!(Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or !(Get-Command ffprobe.exe -ErrorAction SilentlyContinue)){
  $choice=[Windows.Forms.MessageBox]::Show('Install FFmpeg for crop previews and exports? Select No to annotate only.','PiG Annotator Setup','YesNo','Question')
  if($choice -eq 'Yes'){
   try{Install-Package 'Gyan.FFmpeg'}catch{Tell 'FFmpeg installation was unavailable. Annotation can still work; ask IT for FFmpeg before exporting.'}
  }
 }
 Step '6/6 Creating desktop shortcut and opening app'
 $shell=New-Object -ComObject WScript.Shell
 $shortcut=$shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'PiG Annotator.lnk'))
 $shortcut.TargetPath=$python
 $shortcut.Arguments='"'+(Join-Path $dest 'launch.py')+'"'
 $shortcut.WorkingDirectory=$dest
 $shortcut.Save()
 if($old -and [string]$old.project_dir -ne $dest){
  Tell 'Setup complete. The previous application server is still running. Save your work and restart Windows, then use the new PiG Annotator desktop shortcut. Old files have been preserved.'
  exit 0
 }
 & $python (Join-Path $dest 'launch.py')
 if($LASTEXITCODE -ne 0){throw "The application did not start. Send the setup log and $env:TEMP\pig-annotator.log to the maintainer."}
 Tell 'Setup complete. From now on use the PiG Annotator desktop shortcut.'
 exit 0
}catch{
 Step ("ERROR: "+$_.Exception.Message)
 Tell ($_.Exception.Message+[Environment]::NewLine+'Setup log: '+$setupLog)
 exit 1
}
){
   $dest=$candidate
   Step "Reusing Git installation: $dest"
   break
  }
 }
 Step 'Checking GitHub access'
 Tell 'If GitHub asks you to sign in, use the account that accepted the PiG Annotator invitation. Setup will continue after sign-in.'
 $env:GIT_TERMINAL_PROMPT='1'
 & $git -c credential.interactive=true ls-remote $repo HEAD | Out-Host
 if($LASTEXITCODE -ne 0){throw 'GitHub access failed. Accept the repository invitation and sign in with that account, then reopen setup. No research data changed.'}
 Step '3/6 Installing application'
 if(Test-Path -LiteralPath $dest){
  if(!(Test-Path (Join-Path $dest '.git'))){throw "Existing software folder is not a Git clone: $dest. Setup will not overwrite it."}
  $remote=& $git -C $dest remote get-url origin
  if($remote -ne $repo){throw 'Existing installation has an unexpected GitHub remote. Setup stopped without overwriting it.'}
  & $git -C $dest pull --ff-only
  if($LASTEXITCODE -ne 0){throw 'Update failed; existing installation was retained.'}
 }else{
  $stage=Join-Path $homeDir ('app-install-'+[guid]::NewGuid().ToString('N'))
  & $git clone $repo $stage
  if($LASTEXITCODE -ne 0){throw 'Download failed. Reopen setup after checking GitHub access.'}
  Move-Item -LiteralPath $stage -Destination $dest
 }
 Set-Content -LiteralPath (Join-Path $dest '.python-path.txt') -Value $python -Encoding UTF8
 Set-Content -LiteralPath (Join-Path $dest '.git-path.txt') -Value $git -Encoding UTF8
 Step '4/6 Finding saved research sessions'
 $old=Read-Workspace
 & $python (Join-Path $dest 'recover_windows.py') --setup-file $env:PIG_SETUP_FILE
 if($LASTEXITCODE -ne 0){throw 'Research recovery needs attention. Existing files have not been removed. See the setup window.'}
 Step '5/6 Checking video export tools'
 if(!(Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or !(Get-Command ffprobe.exe -ErrorAction SilentlyContinue)){
  $choice=[Windows.Forms.MessageBox]::Show('Install FFmpeg for crop previews and exports? Select No to annotate only.','PiG Annotator Setup','YesNo','Question')
  if($choice -eq 'Yes'){
   try{Install-Package 'Gyan.FFmpeg'}catch{Tell 'FFmpeg installation was unavailable. Annotation can still work; ask IT for FFmpeg before exporting.'}
  }
 }
 Step '6/6 Creating desktop shortcut and opening app'
 $shell=New-Object -ComObject WScript.Shell
 $shortcut=$shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'PiG Annotator.lnk'))
 $shortcut.TargetPath=$python
 $shortcut.Arguments='"'+(Join-Path $dest 'launch.py')+'"'
 $shortcut.WorkingDirectory=$dest
 $shortcut.Save()
 if($old -and [string]$old.project_dir -ne $dest){
  Tell 'Setup complete. The previous application server is still running. Save your work and restart Windows, then use the new PiG Annotator desktop shortcut. Old files have been preserved.'
  exit 0
 }
 & $python (Join-Path $dest 'launch.py')
 if($LASTEXITCODE -ne 0){throw "The application did not start. Send the setup log and $env:TEMP\pig-annotator.log to the maintainer."}
 Tell 'Setup complete. From now on use the PiG Annotator desktop shortcut.'
 exit 0
}catch{
 Step ("ERROR: "+$_.Exception.Message)
 Tell ($_.Exception.Message+[Environment]::NewLine+'Setup log: '+$setupLog)
 exit 1
}
