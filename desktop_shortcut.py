"""Create a desktop launcher pointing to the installed software, never the
workspace or source videos. Do not overwrite an unrelated desktop item."""
import os
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def create():
    if sys.platform=="darwin":
        # Finder resolves the real Desktop, including redirected/iCloud Desktop.
        script='''on run argv
set targetFile to POSIX file (item 1 of argv) as alias
tell application "Finder"
set desktopFolder to desktop
if exists item "PiG Annotator" of desktopFolder then
return "A PiG Annotator desktop item already exists. To replace it, remove the old shortcut first."
end if
set linkFile to make new alias file at desktopFolder to targetFile
set name of linkFile to "PiG Annotator"
end tell
return "Desktop shortcut created."
end run'''
        result=subprocess.run(["/usr/bin/osascript","-e",script,str(ROOT/"Open Pig Annotator.command")],capture_output=True,text=True,timeout=30,check=True)
        return result.stdout.strip()
    if os.name=="nt":
        env={**os.environ,"PIG_LAUNCHER":str(ROOT/"Open Pig Annotator.bat")}
        script="""$shell=New-Object -ComObject WScript.Shell
$desktop=[Environment]::GetFolderPath('Desktop')
$link=Join-Path $desktop 'PiG Annotator.lnk'
if(Test-Path $link){Write-Output 'A PiG Annotator shortcut already exists. Remove it first if you need to replace it.';exit}
$s=$shell.CreateShortcut($link)
$s.TargetPath=$env:PIG_LAUNCHER
$s.WorkingDirectory=Split-Path $env:PIG_LAUNCHER
$s.Save()
Write-Output 'Desktop shortcut created.'"""
        result=subprocess.run(["powershell.exe","-NoProfile","-Command",script],env=env,capture_output=True,text=True,timeout=30,check=True)
        return result.stdout.strip()
    raise RuntimeError("Desktop shortcut creation is supported on Mac and Windows.")

if __name__=="__main__":
    print(create())
