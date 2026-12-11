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
try {
  $dialog=New-Object System.Windows.Forms.FolderBrowserDialog
  $dialog.Description='Choose where to install PiG Annotator (software only)'
  $dialog.SelectedPath=[Environment]::GetFolderPath('MyDocuments')
  if($dialog.ShowDialog() -ne 'OK'){exit 0}
  $dest=Join-Path $dialog.SelectedPath 'PiG-Annotator'
  Ensure-Tool git 'Git.Git'
  if(!(Find-Tool py)){
    Ensure-Tool python 'Python.Python.3.12'
  }
  if(!(Test-Path $dest)){
    & git clone https://github.com/valentina-dlt/pig-video-behavior-annotator.git $dest
    if($LASTEXITCODE -ne 0){throw 'Could not download the application. Check GitHub access.'}
  } elseif(!(Test-Path (Join-Path $dest '.git'))){throw 'This folder already exists and is not an application clone. Choose another installation folder.'}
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
  Start-Process -FilePath (Join-Path $dest 'Open Pig Annotator.bat') -WorkingDirectory $dest
} catch {Tell $_.Exception.Message; exit 1}
