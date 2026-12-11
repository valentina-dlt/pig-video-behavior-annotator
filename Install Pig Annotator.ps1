$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
function Tell($message) { [void][System.Windows.Forms.MessageBox]::Show($message,'PiG Annotator') }
function Find-Tool($name) {
  $cmd=Get-Command $name -ErrorAction SilentlyContinue
  if($cmd){return $cmd.Source}
  return $null
}
function Refresh-Path {
  $env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')+';'+$env:Path
}
function Ensure-Tool($name,$package) {
  if(Find-Tool $name){return}
  if(!(Find-Tool winget)){throw "$name is missing. Install it using your organization's software center, then reopen Setup."}
  $choice=[System.Windows.Forms.MessageBox]::Show("Install $name? This is a one-time requirement.",'PiG Annotator','YesNo','Question')
  if($choice -ne 'Yes'){throw "Setup stopped. $name is required."}
  & winget install --id $package --exact --scope user --accept-package-agreements --accept-source-agreements
  Refresh-Path
  if(!(Find-Tool $name)){throw "$name is not available yet. Close this window and reopen Setup after installation."}
}
function Find-Python {
  $candidates=@()
  if(Get-Command py -ErrorAction SilentlyContinue){
    $candidates+=@(@{exe='py';args=@('-3')})
  }
  $candidates+=@(@{exe='python';args=@()})
  foreach($base in @("$env:LOCALAPPDATA\Programs\Python","$env:ProgramFiles")){
    if(Test-Path $base){
      Get-ChildItem $base -Directory -Filter 'Python3*' -ErrorAction SilentlyContinue | Sort-Object Name -Descending | ForEach-Object {
        $candidate=Join-Path $_.FullName 'python.exe'
        if(Test-Path $candidate){$candidates+=@(@{exe=$candidate;args=@()})}
      }
    }
  }
  foreach($candidate in $candidates){
    if(!(Get-Command $candidate.exe -ErrorAction SilentlyContinue)){continue}
    if($candidate.exe -eq 'python' -and (Get-Command python).Source -like '*\WindowsApps\*'){continue}
    $exe=$candidate.exe
    $arguments=$candidate.args
    try{
      $output=& $exe @arguments -c "import sys; assert sys.version_info >= (3,9); print(sys.executable)" 2>$null
      if($LASTEXITCODE -eq 0 -and $output -and (Test-Path ($output | Select-Object -Last 1))){return ($output | Select-Object -Last 1)}
    }catch{}
  }
  return $null
}
function Ensure-Python {
  $python=Find-Python
  if($python){return $python}
  if(!(Find-Tool winget)){
    Tell 'Python 3.9 or newer is required. Install Python 3.12 from python.org or your university software center, then run this installer again.'
    Start-Process 'https://www.python.org/downloads/windows/'
    throw 'Python not installed. Setup has stopped safely.'
  }
  $choice=[System.Windows.Forms.MessageBox]::Show('Install Python 3.12? This is required to open PiG Annotator.','PiG Annotator','YesNo','Question')
  if($choice -ne 'Yes'){throw 'Setup stopped. Python is required.'}
  & winget install --id Python.Python.3.12 --exact --scope user --accept-package-agreements --accept-source-agreements | Out-Host
  Refresh-Path
  $python=Find-Python
  if(!$python){throw 'Python installation could not be verified. Please install Python 3.12 through your university software center or python.org, then reopen Setup.'}
  return $python
}
try {
  $dialog=New-Object System.Windows.Forms.FolderBrowserDialog
  $dialog.Description='Choose where to install PiG Annotator (software only)'
  $dialog.SelectedPath=[Environment]::GetFolderPath('MyDocuments')
  if($dialog.ShowDialog() -ne 'OK'){exit 0}
  $dest=Join-Path $dialog.SelectedPath 'PiG-Annotator'
  Ensure-Tool git 'Git.Git'
  $python=Ensure-Python
  if(!(Test-Path $dest)){
    & git clone https://github.com/valentina-dlt/pig-video-behavior-annotator.git $dest
    if($LASTEXITCODE -ne 0){throw 'Could not download the application. Check GitHub access.'}
  } elseif(!(Test-Path (Join-Path $dest '.git'))){throw 'This folder already exists and is not an application clone. Choose another installation folder.'} else {
    & git -C $dest pull --ff-only
    if($LASTEXITCODE -ne 0){throw 'Could not update the existing installation. Check GitHub access and local changes.'}
  }
  Set-Content -LiteralPath (Join-Path $dest '.python-path.txt') -Value $python -Encoding ASCII
  if(!(Find-Tool ffmpeg) -or !(Find-Tool ffprobe)){
    $choice=[System.Windows.Forms.MessageBox]::Show('Install FFmpeg for cropped video exports? You can still annotate without it.','PiG Annotator','YesNo','Question')
    if($choice -eq 'Yes'){
      if(Find-Tool winget){
        & winget install --id Gyan.FFmpeg --exact --accept-package-agreements --accept-source-agreements
        Refresh-Path
      }else{Tell 'Install FFmpeg using your software center before exporting clips.'}
    }
  }
  $shell=New-Object -ComObject WScript.Shell
  $shortcut=$shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'PiG Annotator.lnk'))
  $shortcut.TargetPath=Join-Path $dest 'Open Pig Annotator.bat'
  $shortcut.WorkingDirectory=$dest
  $shortcut.Save()
  & $python (Join-Path $dest 'launch.py')
  if($LASTEXITCODE -ne 0){throw 'The application could not start. See the error in the setup window and %TEMP%\pig-annotator.log.'}
} catch {Tell $_.Exception.Message; exit 1}
