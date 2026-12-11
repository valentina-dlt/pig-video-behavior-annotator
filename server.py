#!/usr/bin/env python3
"""Local-only PiG Annotator server with durable session and CSV autosaving."""
import csv
import hashlib
import signal
import threading
import io
import json
import os
import shutil
import tempfile
import subprocess
import sys
import time
import re
from urllib.parse import urlsplit, parse_qs
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
import network_video_stream
import seizure_export

PROJECT_DIR = Path(__file__).resolve().parent
# Machine-local workspace selection, independent of the code checkout.
WORKSPACE_CONFIG = (Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) if os.name == "nt" else Path.home() / "Library" / "Application Support") / "PiG Annotator" / "workspace.json"
def workspace_path():
    if WORKSPACE_CONFIG.exists():
        value = json.loads(WORKSPACE_CONFIG.read_text(encoding="utf-8"))["data_dir"]
        path = Path(value).expanduser().resolve()
        if not path.is_dir():
            raise RuntimeError("Configured workspace is unavailable: " + str(path))
        if path == Path("/Volumes") or Path("/Volumes") in path.parents:
            raise RuntimeError("Workspace must be on local storage")
        return path
    return PROJECT_DIR / "session_data"

DATA_DIR = workspace_path()
WORKSPACE_SETTINGS = json.loads(WORKSPACE_CONFIG.read_text(encoding="utf-8")) if WORKSPACE_CONFIG.exists() else {}
REVIEWER = WORKSPACE_SETTINGS.get("reviewer", "")
VIDEO_LIBRARY = WORKSPACE_SETTINGS.get("video_root", "")
if VIDEO_LIBRARY:
    network_video_stream.CONFIGURED_ROOT = Path(VIDEO_LIBRARY)
    network_video_stream.SERIES = Path(VIDEO_LIBRARY).name
WORKSPACE_SCOPE = hashlib.sha256(str(DATA_DIR).encode()).hexdigest()[:24]
NEEDS_SETUP = not WORKSPACE_CONFIG.exists() and not DATA_DIR.exists()
WORKSPACE_SWITCHING = False
SOURCE_HEALTH_LOCK = Lock()

def paths_for(pig):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", pig):
        raise ValueError("Invalid pig number")
    directory = DATA_DIR / ("pig_" + pig)
    return directory / "session.json", directory / ("pig_" + pig + "_seizure_details.csv")

def source_path(root):
    if not re.fullmatch(r"source:[a-f0-9]{64}", root or ""):
        raise ValueError("Invalid saved source ID")
    record=DATA_DIR/"video_sources"/(root[7:]+".json")
    if not record.is_file():
        raise FileNotFoundError("Original annotation source is not registered in this workspace")
    return json.loads(record.read_text(encoding="utf-8"))["path"]

network_video_stream.SOURCE_LOOKUP=source_path

def selected_source(pig):
    session,_=paths_for(pig)
    pointer=session.parent/"source.json"
    if pointer.is_file():
        root=json.loads(pointer.read_text(encoding="utf-8"))["root"]
        return {"root":root,"path":Path(source_path(root)).as_posix(),"custom":True}
    return {"root":network_video_stream.SERIES,"path":Path(VIDEO_LIBRARY).as_posix() if VIDEO_LIBRARY else "", "custom":False}

def list_pigs():
    return sorted(p.name[4:] for p in DATA_DIR.glob("pig_*") if p.is_dir())

MAX_BODY = 20 * 1024 * 1024
PROCESSING_PATH = DATA_DIR / "processing" / "review.json"
PROCESSING_LOCK = Lock()

def processing_state():
    if PROCESSING_PATH.exists():
        return json.loads(PROCESSING_PATH.read_text(encoding="utf-8"))
    return {"revision": 0, "gap": 60, "groups": []}


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".pig-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_DIR), **kwargs)

    def log_message(self, fmt, *args):
        return

    def respond(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path in ("/","/index.html","/processing.html") and NEEDS_SETUP:
            self.send_response(302)
            self.send_header("Location","/workspace.html")
            self.end_headers()
            return
        if parsed.path == "/api/workspace":
            return self.respond(200, {"data_dir":str(DATA_DIR), "project_dir":str(PROJECT_DIR), "configured":WORKSPACE_CONFIG.exists(), "reviewer":REVIEWER, "video_root":Path(VIDEO_LIBRARY).as_posix() if VIDEO_LIBRARY else "", "platform":sys.platform, "series":network_video_stream.SERIES, "scope":WORKSPACE_SCOPE, "needs_setup":NEEDS_SETUP, "suggested_root":str(Path.home()/"Documents"/"PiG-Annotator-Workspace"), "isolate_cache":WORKSPACE_SETTINGS.get("isolate_cache",False), "workspace_root":WORKSPACE_SETTINGS.get("workspace_root",str(DATA_DIR))})
        if parsed.path == "/api/export-file":
            try:
                args = parse_qs(parsed.query)
                root = seizure_export.saved_export_root(DATA_DIR,args.get("run",[""])[0])
                path = (root / args.get("file",[""])[0]).resolve()
                if path not in [p.resolve() for p in seizure_export.saved_export_files(root)]:
                    return self.respond(404, {"error":"Export file not found"})
                with path.open("rb") as handle:
                    self.send_response(200)
                    self.send_header("Content-Type","application/octet-stream")
                    self.send_header("Content-Length",str(path.stat().st_size))
                    self.end_headers()
                    shutil.copyfileobj(handle,self.wfile,1024*1024)
                return
            except (OSError,ValueError) as exc:
                return self.respond(400, {"error":str(exc)})
        if parsed.path == "/api/export-runs":
            return self.respond(200, {"runs":seizure_export.saved_exports(DATA_DIR)})
        if parsed.path == "/api/export-zip":
            run_id=parse_qs(parsed.query).get("run",[""])[0]
            try:
                with tempfile.TemporaryFile() as archive:
                    seizure_export.archive_export(DATA_DIR,run_id,archive)
                    length=archive.tell()
                    archive.seek(0)
                    self.send_response(200)
                    self.send_header("Content-Type","application/zip")
                    self.send_header("Content-Disposition",'attachment; filename="CDKL5_Pig_Seizure_Review_'+run_id+'.zip"')
                    self.send_header("Content-Length",str(length))
                    self.send_header("Cache-Control","no-store")
                    self.end_headers()
                    try:
                        shutil.copyfileobj(archive,self.wfile,1024*1024)
                    except (BrokenPipeError,ConnectionResetError):
                        pass
                    return
            except (OSError,ValueError) as exc:
                return self.respond(400,{"error":str(exc)})
        if parsed.path == "/api/export-status":
            return self.respond(200, seizure_export.snapshot())
        if parsed.path == "/api/export-dependencies":
            return self.respond(200, seizure_export.available())
        if parsed.path == "/api/processing":
            try:
                with PROCESSING_LOCK:
                    return self.respond(200, processing_state())
            except (OSError, ValueError) as exc:
                return self.respond(500, {"error": str(exc)})
        if parsed.path == "/api/source-health":
            if not SOURCE_HEALTH_LOCK.acquire(blocking=False):
                return self.respond(200,{"state":"checking"})
            try:
                args=parse_qs(parsed.query)
                relative=args.get("relative",[""])[0]
                root=args.get("root",[network_video_stream.SERIES])[0]
                source=source_path(root) if root.startswith("source:") else VIDEO_LIBRARY
                if not root.startswith("source:") and root!=network_video_stream.SERIES:
                    raise ValueError("Unknown source")
                result=subprocess.run([sys.executable,str(PROJECT_DIR/"source_health.py"),source,relative],capture_output=True,text=True,timeout=8)
                if result.returncode:
                    return self.respond(200,{"state":"unknown","message":"Connection check could not run."})
                return self.respond(200,{**json.loads(result.stdout),"path":source})
            except subprocess.TimeoutExpired:
                return self.respond(200,{"state":"unavailable","message":"Video source did not respond to a read-only check."})
            except (OSError,ValueError) as exc:
                return self.respond(200,{"state":"unavailable","message":str(exc)})
            finally:
                SOURCE_HEALTH_LOCK.release()
        if parsed.path == "/api/network-folder":
            root = parse_qs(parsed.query).get("root", [""])[0]
            try:
                path = network_video_stream.locate_series_root(root)
                return self.respond(200, {"available": True, "root": root,
                                          "mount": str(path)})
            except (OSError, ValueError) as exc:
                return self.respond(404, {"available": False, "error": str(exc)})
        if parsed.path == "/api/network-catalogue":
            args = parse_qs(parsed.query)
            try:
                catalogue = network_video_stream.discover_catalogue(
                    args.get("root", [""])[0],
                    args.get("start", [""])[0],
                    args.get("end", [""])[0])
                return self.respond(200, catalogue)
            except (OSError, ValueError) as exc:
                return self.respond(404, {"error": str(exc)})
        if parsed.path == "/api/network-video":
            token = parse_qs(parsed.query).get("token", [""])[0]
            return network_video_stream.serve(self, token)
        if parsed.path == "/api/mount-diagnostics" and os.name == "nt":
            return self.respond(200,{"mounts":[],"volume_names":[],"errors":[],"configured_source":VIDEO_LIBRARY,"available":bool(VIDEO_LIBRARY and Path(VIDEO_LIBRARY).is_dir())})
        if parsed.path == "/api/mount-diagnostics":
            # Read the OS mount table only; never recursively traverse SMB
            # shares or download video data for this report.
            report = {"mounts": [], "volume_names": [], "errors": []}
            try:
                mount_result = subprocess.run(
                    ["mount"], capture_output=True, text=True, timeout=5, check=False
                )
                if mount_result.returncode:
                    report["errors"].append("mount command failed: " +
                                            mount_result.stderr.strip()[:200])
                for line in mount_result.stdout.splitlines():
                    match = re.search(r" on (/Volumes/[^()]+) \(([^)]*)\)", line)
                    if not match:
                        continue
                    target = match.group(1).strip()
                    options = match.group(2).split(",")
                    filesystem = options[0].strip() if options else "unknown"
                    report["mounts"].append({
                        "target": target, "filesystem": filesystem,
                        "network": filesystem.lower() in ("smbfs", "nfs", "webdav")
                    })
            except (OSError, subprocess.TimeoutExpired) as exc:
                report["errors"].append("Could not read mount table: " + str(exc))
            try:
                report["volume_names"] = sorted(os.listdir("/Volumes"))[:100]
            except OSError as exc:
                report["errors"].append("Could not list /Volumes: " + str(exc))
            return self.respond(200, report)
        if parsed.path == "/api/update-status":
            status = DATA_DIR / "update-status.json"
            if not status.exists():
                return self.respond(200, {"state":"idle","message":"No update requested"})
            try:
                return self.respond(200, json.loads(status.read_text(encoding="utf-8")))
            except (ValueError, OSError):
                return self.respond(500, {"error":"Cannot read update status"})
        if parsed.path == "/api/files":
            try:
                pig = parse_qs(parsed.query).get("pig", [""])[0]
                session_path, csv_path = paths_for(pig)
            except ValueError as exc:
                return self.respond(400, {"error": str(exc)})
            from html import escape
            entries = []
            for path in (session_path, csv_path):
                if path.exists():
                    entries.append('<li><a href="/api/file?pig=' + pig + '&name=' +
                                   path.name + '">' + escape(path.name) + '</a></li>')
            body = ('<!doctype html><meta charset="utf-8"><title>Pig ' + escape(pig) +
                    ' files</title><h1>Pig ' + escape(pig) +
                    ' — saved session files</h1><ul>' + ''.join(entries) +
                    '</ul><p>Click to download. Local files are stored in ' +
                    escape(str(session_path.parent)) + '</p>').encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if parsed.path == "/api/file":
            try:
                args = parse_qs(parsed.query)
                session_path, csv_path = paths_for(args.get("pig", [""])[0])
                name = args.get("name", [""])[0]
                path = next((p for p in (session_path, csv_path) if p.name == name), None)
                if path is None or not path.is_file():
                    return self.respond(404, {"error": "File not found"})
                body = path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", 'attachment; filename="' + path.name + '"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
            except ValueError as exc:
                return self.respond(400, {"error": str(exc)})
        if parsed.path == "/api/pig-source":
            try:
                return self.respond(200,selected_source(parse_qs(parsed.query).get("pig",[""])[0]))
            except (OSError,ValueError,KeyError) as exc:
                return self.respond(400,{"error":str(exc)})
        if parsed.path == "/api/pigs":
            return self.respond(200, {"pigs": list_pigs(), "legacy": (DATA_DIR / "session.json").exists()})
        if parsed.path != "/api/session":
            return super().do_GET()
        try:
            SESSION_PATH, CSV_PATH = paths_for(parse_qs(parsed.query).get("pig", ["17"])[0])
        except ValueError as exc:
            return self.respond(400, {"error": str(exc)})
        if not SESSION_PATH.exists():
            legacy = DATA_DIR / "session.json"
            if parse_qs(parsed.query).get("pig", ["17"])[0] == "17" and legacy.exists():
                try:
                    return self.respond(200, {"exists": True, "session": json.loads(legacy.read_text(encoding="utf-8")), "legacy": True})
                except (ValueError, OSError) as exc:
                    return self.respond(500, {"error": "Legacy session unreadable: " + str(exc)})
            return self.respond(200, {"exists": False})
        try:
            session = json.loads(SESSION_PATH.read_text(encoding="utf-8"))
            return self.respond(200, {"exists": True, "session": session})
        except (OSError, ValueError) as exc:
            return self.respond(500, {"error": "Cannot read session.json: " + str(exc)})

    def do_POST(self):
        global WORKSPACE_SWITCHING
        if WORKSPACE_SWITCHING:
            return self.respond(409,{"error":"Workspace changing; reload after restart"})
        if self.path == "/api/workspace-picker":
            if urlsplit(self.headers.get("Origin","")).netloc not in ("127.0.0.1:8765","localhost:8765"):
                return self.respond(403,{"error":"Local application only"})
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0 <= size <= 16384:
                    raise ValueError("Invalid picker request")
                packet=json.loads(self.rfile.read(size)) if size else {}
                video_picker=packet.get("purpose")=="video"
                candidates=[]
                if video_picker:
                    pig=packet.get("pig")
                    if pig:
                        source=selected_source(str(pig))
                        if source.get("custom"):
                            candidates.append(source.get("path"))
                    memory=DATA_DIR/"video-picker.json"
                    if memory.is_file():
                        try: candidates.append(json.loads(memory.read_text(encoding="utf-8")).get("path"))
                        except (OSError,ValueError): pass
                    registry=DATA_DIR/"video_sources"
                    if registry.is_dir():
                        for record in sorted(registry.glob("*.json"),key=lambda p:p.stat().st_mtime,reverse=True):
                            try: candidates.append(json.loads(record.read_text(encoding="utf-8")).get("path"))
                            except (OSError,ValueError): pass
                    candidates.extend([VIDEO_LIBRARY,packet.get("initial")])
                else:
                    candidates.append(packet.get("initial"))
                initial=""
                for candidate in candidates:
                    if not isinstance(candidate,str) or not candidate: continue
                    path=Path(candidate).expanduser()
                    if path.is_absolute() and path.is_dir():
                        initial=str(path)
                        break
                env={**os.environ,"PIG_PICKER_INITIAL":initial}
                if os.name == "nt":
                    command=["powershell.exe","-NoProfile","-STA","-Command","Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description='Choose a folder'; if($env:PIG_PICKER_INITIAL){$d.SelectedPath=$env:PIG_PICKER_INITIAL}; if($d.ShowDialog() -eq 'OK'){[Console]::OutputEncoding=[Text.Encoding]::UTF8; [Console]::WriteLine($d.SelectedPath)}"]
                else:
                    script='on run argv\nif (count of argv) > 0 then\nset startFolder to POSIX file (item 1 of argv) as alias\nreturn POSIX path of (choose folder with prompt "Choose a folder" default location startFolder)\nelse\nreturn POSIX path of (choose folder with prompt "Choose a folder")\nend if\nend run'
                    command=["/usr/bin/osascript","-e",script]+([initial] if initial else [])
                result=subprocess.run(command,capture_output=True,text=True,encoding="utf-8",timeout=120,env=env)
                chosen=result.stdout.strip() if result.returncode==0 else ""
                if video_picker and chosen:
                    atomic_write(memory,json.dumps({"path":chosen},ensure_ascii=False).encode("utf-8"))
                return self.respond(200,{"path":chosen})
            except (OSError,ValueError,TypeError,subprocess.SubprocessError) as exc:
                return self.respond(400,{"error":str(exc)})
        if self.path == "/api/workspace-config":
            if urlsplit(self.headers.get("Origin","")).netloc not in ("127.0.0.1:8765","localhost:8765"):
                return self.respond(403,{"error":"Local application only"})
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0 < size <= 8192: raise ValueError("Invalid setup request")
                packet=json.loads(self.rfile.read(size))
                mode=packet.get("mode")
                root=Path(str(packet.get("root",""))).expanduser()
                if not root.is_absolute(): raise ValueError("Enter an absolute local workspace folder")
                root=root.resolve()
                if root == Path("/Volumes") or Path("/Volumes") in root.parents:
                    raise ValueError("Research data must be stored locally, not on the video mount")
                if root == Path.home() or root == Path(root.anchor) or root == PROJECT_DIR:
                    raise ValueError("Choose a dedicated research folder")
                if seizure_export.snapshot().get("state")=="running":
                    raise ValueError("Finish the active export before changing workspaces")
                reviewer=str(packet.get("reviewer","")).strip()
                video_root=""
                if mode=="legacy":
                    if not root.is_dir() or not (any(root.glob("pig_*/session.json")) or (root/"session.json").is_file()):
                        raise ValueError("Select an existing session_data folder")
                    target=root
                    reviewer=""
                elif mode in ("create","open"):
                    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",reviewer):
                        raise ValueError("Reviewer ID must use letters, numbers, underscore or hyphen")
                    target=(root/"reviewers"/reviewer).resolve()
                    if root not in target.parents:
                        raise ValueError("Invalid reviewer directory")
                    if mode=="create":
                        if target.exists(): raise ValueError("Reviewer already exists; choose Open instead")
                        source=Path(str(packet.get("video_root",""))).expanduser()
                        if not source.is_absolute() or not source.is_dir() or source == Path("/"):
                            raise ValueError("Select an existing video source directory")
                        video_root=str(source.resolve())
                        if source.resolve()==target or target.is_relative_to(source.resolve()):
                            raise ValueError("Keep the research workspace outside the source video folder")
                        target.mkdir(parents=True,exist_ok=False)
                        atomic_write(target/"reviewer.json",json.dumps({"reviewer":reviewer,"video_root":video_root}).encode())
                    elif not (target/"reviewer.json").is_file():
                        raise ValueError("Reviewer workspace not found")
                    else:
                        video_root=json.loads((target/"reviewer.json").read_text(encoding="utf-8")).get("video_root","")
                else:
                    raise ValueError("Choose Create, Open or Legacy")
                settings={"data_dir":str(target),"workspace_root":str(root),"reviewer":reviewer,"video_root":video_root,"isolate_cache":bool(reviewer or target!=DATA_DIR or WORKSPACE_SETTINGS.get("isolate_cache")),"scope_required":True}
                WORKSPACE_SWITCHING=True
                try:
                    atomic_write(WORKSPACE_CONFIG,json.dumps(settings,indent=2).encode())
                except Exception:
                    WORKSPACE_SWITCHING=False
                    raise
                self.respond(200,{"restarting":True,"data_dir":str(target)})
                def restart():
                    time.sleep(0.8)
                    subprocess.Popen([sys.executable,"-c","import time,os,sys;time.sleep(1.5);os.execv(sys.argv[1],sys.argv[1:])",sys.executable,str(PROJECT_DIR/"server.py")],cwd=str(PROJECT_DIR),**({"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS} if os.name=="nt" else {"start_new_session":True}))
                    if os.name=="nt": os._exit(0)
                    os.kill(os.getpid(),signal.SIGTERM)
                threading.Thread(target=restart,daemon=True).start()
                return
            except (ValueError,KeyError,TypeError,OSError) as exc:
                return self.respond(400,{"error":str(exc)})
        if (REVIEWER or WORKSPACE_SETTINGS.get("scope_required") or self.headers.get("X-Pig-Workspace")) and self.headers.get("X-Pig-Workspace") != WORKSPACE_SCOPE:
            return self.respond(409,{"error":"Workspace changed. Reload this tab before saving."})
        if self.path == "/api/pig-source":
            if urlsplit(self.headers.get("Origin","")).netloc not in ("127.0.0.1:8765","localhost:8765"):
                return self.respond(403,{"error":"Local application only"})
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=16384: raise ValueError("Invalid source request")
                packet=json.loads(self.rfile.read(length))
                session,_=paths_for(str(packet["pig"]))
                path=Path(str(packet["path"])).expanduser()
                if not path.is_absolute(): raise ValueError("Choose an absolute video folder")
                path=path.resolve(strict=True)
                if not path.is_dir(): raise ValueError("Choose a readable video folder")
                if path==DATA_DIR or DATA_DIR in path.parents or path in DATA_DIR.parents:
                    raise ValueError("The original video source must be separate from the research save folder")
                if path==PROJECT_DIR or PROJECT_DIR in path.parents or path in PROJECT_DIR.parents:
                    raise ValueError("The original video source must be separate from the application folder")
                with os.scandir(path) as entries: next(entries,None)
                key=hashlib.sha256(os.path.normcase(str(path)).encode("utf-8")).hexdigest()
                root="source:"+key
                record=DATA_DIR/"video_sources"/(key+".json")
                if not record.exists():
                    atomic_write(record,json.dumps({"path":str(path)},ensure_ascii=False).encode("utf-8"))
                atomic_write(session.parent/"source.json",json.dumps({"root":root}).encode("utf-8"))
                return self.respond(200,selected_source(str(packet["pig"])))
            except (OSError,ValueError,TypeError,KeyError) as exc:
                return self.respond(400,{"error":str(exc)})
        if self.path == "/api/desktop-shortcut":
            if urlsplit(self.headers.get("Origin","")).netloc not in ("127.0.0.1:8765","localhost:8765"):
                return self.respond(403,{"error":"Local application only"})
            try:
                import desktop_shortcut
                return self.respond(200,{"message":desktop_shortcut.create()})
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                return self.respond(400,{"error":str(exc)})
        if self.path == "/api/open-workspace":
            if urlsplit(self.headers.get("Origin","")).netloc not in ("127.0.0.1:8765","localhost:8765"):
                return self.respond(403, {"error":"Local app only"})
            try:
                if os.name == "nt":
                    os.startfile(str(DATA_DIR))
                else:
                    subprocess.run(["/usr/bin/open",str(DATA_DIR)],check=True,timeout=10)
                return self.respond(200, {"opened":True})
            except (OSError,subprocess.SubprocessError) as exc:
                return self.respond(400, {"error":str(exc)})
        if self.path == "/api/crop-preview":
            if urlsplit(self.headers.get("Origin", "")).netloc not in ("127.0.0.1:8765", "localhost:8765"):
                return self.respond(403, {"error":"Only the local annotator can preview"})
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=16384:
                    return self.respond(413, {"error":"Invalid preview request"})
                packet=json.loads(self.rfile.read(size))
                return self.respond(200,seizure_export.preview_frame(packet["bound"],packet["crop"]))
            except (OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.TimeoutExpired) as exc:
                return self.respond(400,{"error":str(exc)})

        if self.path == "/api/export":
            if urlsplit(self.headers.get("Origin", "")).netloc not in ("127.0.0.1:8765", "localhost:8765"):
                return self.respond(403, {"error": "Only the local annotator can export"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096:
                    return self.respond(413, {"error": "Invalid export request"})
                settings = json.loads(self.rfile.read(size))
                for key in ("before", "after"):
                    if not seizure_export.finite(settings.get(key)) or not 0 <= settings[key] <= 300:
                        raise ValueError("Padding must be 0–300 seconds")
                for key in ("labels", "audio", "sheet", "clips"):
                    if not isinstance(settings.get(key), bool):
                        raise ValueError("Invalid export setting")
                if not settings["sheet"] and not settings["clips"]:
                    raise ValueError("Select at least one output")
                if settings["clips"] and not seizure_export.available()["available"]:
                    raise ValueError(seizure_export.available()["error"])
                with PROCESSING_LOCK:
                    current = processing_state()
                    if current["revision"] != settings.get("revision"):
                        return self.respond(409, {"error": "Review changed; refresh before export"})
                    raw = []
                    for pig in set(list_pigs()) | ({"17"} if (DATA_DIR / "session.json").exists() else set()):
                        source, _ = paths_for(pig)
                        if not source.exists() and pig == "17":
                            source = DATA_DIR / "session.json"
                        if source.exists():
                            raw.append((pig, json.loads(source.read_text(encoding="utf-8"))))
                    rows = seizure_export.validate(current["groups"], raw)
                    return self.respond(202, seizure_export.start(DATA_DIR, rows, settings))
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
                return self.respond(400, {"error": str(exc)})
        if self.path == "/api/processing":
            if urlsplit(self.headers.get("Origin", "")).netloc not in ("127.0.0.1:8765", "localhost:8765"):
                return self.respond(403, {"error": "Only the local annotator can save review data"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= MAX_BODY:
                    return self.respond(413, {"error": "Invalid review size"})
                packet = json.loads(self.rfile.read(size))
                groups = packet["groups"]
                gap = packet["gap"]
                if not isinstance(groups, list) or not isinstance(gap, (int, float)) or not 1 <= gap <= 1440:
                    raise ValueError("Invalid review data")
                ids = set()
                group_ids = set()
                for group in groups:
                    if group["status"] not in ("pending", "confirmed", "rejected", "uncertain") or not group["markers"]:
                        raise ValueError("Invalid review group")
                    if group["id"] in group_ids:
                        raise ValueError("Duplicate review group")
                    group_ids.add(group["id"])
                    for marker in group["markers"]:
                        if marker["id"] in ids:
                            raise ValueError("Duplicate original marker")
                        ids.add(marker["id"])
                with PROCESSING_LOCK:
                    previous = processing_state()
                    if packet["revision"] != previous["revision"]:
                        return self.respond(409, {"error": "Review changed in another tab. Reload before editing."})
                    previous_ids = {m["id"] for g in previous["groups"] for m in g["markers"]}
                    if not previous_ids.issubset(ids):
                        raise ValueError("Cannot remove original markers from review history")
                    packet = {"revision": previous["revision"] + 1, "gap": gap, "groups": groups}
                    if PROCESSING_PATH.exists():
                        shutil.copy2(PROCESSING_PATH, PROCESSING_PATH.with_suffix(".json.bak"))
                    atomic_write(PROCESSING_PATH, json.dumps(packet, ensure_ascii=False, indent=2).encode("utf-8"))
                    return self.respond(200, {"revision": packet["revision"]})
            except (OSError, ValueError, TypeError, KeyError) as exc:
                return self.respond(400, {"error": str(exc)})
        if self.path == "/api/network-video":
            origin = self.headers.get("Origin", "")
            if urlsplit(origin).netloc not in ("127.0.0.1:8765", "localhost:8765"):
                return self.respond(403, {"error":"Only the local annotator can register recordings"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size <= 0 or size > 4096:
                    return self.respond(413, {"error":"Invalid video registration request"})
                request = json.loads(self.rfile.read(size))
                result = network_video_stream.register(request)
                return self.respond(200, result)
            except (ValueError, OSError, TypeError) as exc:
                return self.respond(404, {"error":str(exc)})
        if self.path == "/api/update":
            origin = self.headers.get("Origin", "")
            if urlsplit(origin).netloc not in ("127.0.0.1:8765", "localhost:8765"):
                return self.respond(403, {"error": "Update must originate from the local app"})
            try:
                STATUS = DATA_DIR / "update-status.json"
                if STATUS.exists():
                    existing = json.loads(STATUS.read_text(encoding="utf-8"))
                    if existing.get("state") in ("running", "restarting") and time.time() - existing.get("updated", 0) < 180:
                        return self.respond(409, {"error": "Update already running"})
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                STATUS.write_text(json.dumps({"state":"running","message":"Starting update","updated":time.time()}))
                subprocess.Popen([sys.executable, str(PROJECT_DIR / "update_from_github.py"), str(os.getpid())],
                                 cwd=str(PROJECT_DIR), env={**os.environ,"PIG_ANNOTATOR_DATA_DIR":str(DATA_DIR)}, **({"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS} if os.name=="nt" else {"start_new_session":True}),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return self.respond(202, {"started":True})
            except (OSError, ValueError) as exc:
                return self.respond(500, {"error":str(exc)})
        if self.path != "/api/session":
            return self.respond(404, {"error": "Unknown endpoint"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > MAX_BODY:
                return self.respond(413, {"error": "Invalid session size"})
            packet = json.loads(self.rfile.read(size))
            session = packet["session"]
            csv_text = packet["csv"]
            SESSION_PATH, CSV_PATH = paths_for(str(packet.get("pig", "")))
            if str(session.get("pig", packet["pig"])) != str(packet["pig"]):
                raise ValueError("Session pig does not match destination")
            if not isinstance(session, dict) or not isinstance(csv_text, str):
                raise ValueError("Expected session object and CSV string")
            if not isinstance(session.get("state", {}).get("events"), list):
                raise ValueError("Missing annotation events")
            parsed = list(csv.reader(io.StringIO(csv_text)))
            if not parsed or "seizure_detected" not in parsed[0]:
                raise ValueError("Missing CSV seizure fields")
            if len(parsed) - 1 != len(session["state"]["events"]):
                raise ValueError("CSV row count does not match session event count")
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            # Preserve the immediately preceding good version before replacement.
            for path in (SESSION_PATH, CSV_PATH):
                if path.exists():
                    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
            session["savedAt"] = datetime.now(timezone.utc).isoformat()
            atomic_write(CSV_PATH, csv_text.encode("utf-8"))
            atomic_write(SESSION_PATH, (json.dumps(session, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            return self.respond(200, {"saved": True, "savedAt": session["savedAt"],
                                      "csv": str(CSV_PATH), "session": str(SESSION_PATH)})
        except (ValueError, KeyError, TypeError, OSError) as exc:
            return self.respond(400, {"error": str(exc)})


if __name__ == "__main__":
    # The user requested automatic reconnection across Wi-Fi/location changes.
    # Install a user-scoped launchd task (no root access, stored passwords,
    # modification of video files, or change to university network settings).
    try:
        if sys.platform != "darwin" or REVIEWER or NEEDS_SETUP:
            raise OSError("University-specific auto-mount skipped for new workspace")
        result = subprocess.run(
            [sys.executable, str(PROJECT_DIR / "autoconnect_cmvm.py"), "--install"],
            capture_output=True, text=True, timeout=18, check=False
        )
        if result.returncode:
            print("CMVM auto-mount setup:", (result.stderr or result.stdout).strip(),
                  flush=True)
    except (OSError, subprocess.TimeoutExpired) as error:
        print("CMVM auto-mount setup unavailable:", error, flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()


