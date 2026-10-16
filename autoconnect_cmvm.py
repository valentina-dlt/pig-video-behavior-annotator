#!/usr/bin/env python3
"""Reconnect the previously-authorized University of Edinburgh CMVM SMB share.

Runs as the signed-in macOS user via LaunchAgent; never stores credentials.
Uses the macOS Keychain for any remembered SMB login. Does not modify files.
"""
import os
import plistlib
import socket
import subprocess
import sys
import time
from pathlib import Path

URL = "smb://cmvm.datastore.ed.ac.uk/cmvm"
HOST = "cmvm.datastore.ed.ac.uk"
VOLUME = "/Volumes/cmvm"
LABEL = "uk.ac.ed.pig-annotator.cmvm-autoconnect"
AGENT = Path.home() / "Library" / "LaunchAgents" / (LABEL + ".plist")
LOG = Path.home() / "Library" / "Logs" / "PigAnnotator-CMVM-AutoMount.log"


def log(message):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as out:
        out.write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + message + "\n")


def mounted():
    try:
        output = subprocess.run(
            ["/sbin/mount"], capture_output=True, text=True, timeout=7, check=False
        ).stdout
        return any(" on " + VOLUME + " (smbfs," in row
                   for row in output.splitlines())
    except (OSError, subprocess.TimeoutExpired):
        return False


def reconnect():
    if mounted():
        return 0
    try:
        with socket.create_connection((HOST, 445), timeout=4):
            pass
    except OSError:
        # Off-campus without VPN or Wi-Fi not yet ready. launchd retries.
        return 0
    try:
        result = subprocess.run(
            ["/usr/bin/osascript", "-e", 'mount volume "' + URL + '"'],
            capture_output=True, text=True, timeout=30, check=False
        )
        if result.returncode:
            log("SMB reconnection unsuccessful: " +
                (result.stderr or result.stdout).strip()[:350])
        elif mounted():
            log("CMVM SMB share mounted successfully.")
        else:
            log("Mount command returned but /Volumes/cmvm not yet visible.")
    except (OSError, subprocess.TimeoutExpired) as exc:
        log("SMB reconnection attempt failed: " + str(exc))
    return 0


def install():
    if sys.platform != "darwin":
        raise RuntimeError("macOS is required for this LaunchAgent")
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    job = {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(Path(__file__).resolve())],
        "RunAtLoad": True,
        "StartInterval": 120,
        "StandardOutPath": str(LOG),
        "StandardErrorPath": str(LOG),
        "ProcessType": "Background",
    }
    new = plistlib.dumps(job)
    changed = not AGENT.exists() or AGENT.read_bytes() != new
    if changed:
        AGENT.write_bytes(new)
        AGENT.chmod(0o600)
    domain = "gui/" + str(os.getuid())
    if changed:
        subprocess.run(["/bin/launchctl", "bootout", domain, str(AGENT)],
                       capture_output=True, timeout=10, check=False)
    status = subprocess.run(
        ["/bin/launchctl", "print", domain + "/" + LABEL],
        capture_output=True, timeout=10, check=False
    )
    if changed or status.returncode:
        result = subprocess.run(
            ["/bin/launchctl", "bootstrap", domain, str(AGENT)],
            capture_output=True, text=True, timeout=10, check=False
        )
        if result.returncode:
            raise RuntimeError("launchctl bootstrap failed: " +
                               (result.stderr or result.stdout).strip())
    log("Automatic CMVM SMB mount agent installed: checks every 120 seconds.")
    print("CMVM auto-mount installed. No password stored by this program.")


if __name__ == "__main__":
    if "--install" in sys.argv:
        install()
    else:
        sys.exit(reconnect())
