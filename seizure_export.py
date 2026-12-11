"""Local, read-only-source seizure export. No third-party Python packages."""
import csv
import base64
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape
import network_video_stream as network

HEADERS = ("Pig", "Seizure ID", "Date", "Onset", "Offset", "Duration (s)", "Filepath")
LOCK = threading.Lock()
STATUS = {"state": "idle", "message": "No export running.", "done": 0, "total": 0, "log": [], "files": []}

def snapshot():
    with LOCK:
        return json.loads(json.dumps(STATUS))

def update(**values):
    with LOCK:
        STATUS.update(values)

def log(message):
    with LOCK:
        STATUS["log"].append(str(message))

def date_at(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc)

def stamp(name):
    m = re.search(r"(\d{4}-\d\d-\d\d)[ T](\d\d)-(\d\d)-(\d\d)", name)
    if not m:
        raise ValueError("Missing recording timestamp: " + name)
    return datetime.fromisoformat(m[1]+"T"+m[2]+":"+m[3]+":"+m[4]).replace(tzinfo=timezone.utc).timestamp()*1000

def finite(x):
    return isinstance(x, (int,float)) and not isinstance(x,bool) and math.isfinite(x)

def validate(groups, raw_sessions):
    if any(g.get("status") not in ("confirmed","rejected") for g in groups):
        raise ValueError("Resolve all pending and uncertain groups first.")
    markers = {m["id"]:m for g in groups for m in g["markers"] if not m.get("manual")}
    for pig,session in raw_sessions:
        for i,e in enumerate(session.get("state",{}).get("events",[])):
            if e.get("seizureDetected") not in ("Yes","Possible"):
                continue
            prefix=f"{pig}:{i}:{e.get('loggedAt') or ''}:"
            source=e.get("sourceMetadata") or {}
            if not any(k.startswith(prefix) and finite(m.get("seconds")) and abs(m["seconds"]-float(e["time"]))<.001 and m.get("label")==e["seizureDetected"] and (not source.get("source_root") or (m.get("sourceRoot")==source["source_root"] and m.get("sourceRelative")==source.get("source_relative",""))) for k,m in markers.items()):
                raise ValueError("Unaccounted original marker for Pig "+pig+"; refresh and review.")
    rows = sorted((g for g in groups if g["status"]=="confirmed"),key=lambda g:(str(g.get("animal","")).zfill(40), g.get("onset",{}).get("at",0)))
    if not rows:
        raise ValueError("No confirmed episodes.")
    counts={}
    result=[]
    for g in rows:
        pig=str(g.get("animal",""))
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}",pig):
            raise ValueError("Invalid pig ID.")
        a,b,c=g.get("onset"),g.get("offset"),g.get("crop")
        if not g.get("cropVerified") or not isinstance(c,dict) or not all(finite(c.get(k)) for k in ("x","y","w","h")) or min(c["x"],c["y"])<0 or min(c["w"],c["h"])<=0 or c["x"]+c["w"]>1.000001 or c["y"]+c["h"]>1.000001:
            raise ValueError("Verify all crops first.")
        for bound in (a,b):
            if not isinstance(bound,dict) or not all(finite(bound.get(k)) for k in ("at","base","seconds")) or not isinstance(bound.get("relative"),str) or bound["seconds"]<0 or abs(bound["at"]-bound["base"]-bound["seconds"]*1000)>1 or stamp(bound["relative"])!=bound["base"]:
                raise ValueError("Invalid source recording bounds.")
        if b["at"]<=a["at"]:
            raise ValueError("Offset must follow onset.")
        source_root=a.get("root") or network.SERIES
        if (b.get("root") or network.SERIES)!=source_root or (g.get("cropReference") and (g["cropReference"].get("root") or network.SERIES)!=source_root) or any((m.get("sourceRoot") or network.SERIES)!=source_root for m in g["markers"]):
            raise ValueError("Episode or crop spans different video sources. Split or correct it in Consolidate before export.")
        counts[pig]=counts.get(pig,0)+1
        seq=f"S{counts[pig]:03d}"
        date=date_at(a["at"]).date().isoformat()
        path=f"Seizure Clips/Pig {pig}/Pig{pig}_{seq}_{date}.mp4"
        onset=date_at(a["at"]).isoformat(timespec="milliseconds")[11:23]
        offset_dt=date_at(b["at"])
        offset=offset_dt.isoformat(timespec="milliseconds")[11:23]
        if offset_dt.date().isoformat()!=date:
            offset=offset_dt.date().isoformat()+" "+offset
        result.append({"g":g,"pig":pig,"seq":seq,"path":path,"row":[pig,f"P{pig}-{seq}",date,onset,offset,round((b["at"]-a["at"])/1000,3),path]})
    return result

def executable(name):
    for p in (shutil.which(name), str(Path.home()/".local"/"bin"/name), str(Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"PiG Annotator"/"bin"/(name+".exe")), "/opt/homebrew/bin/"+name, "/usr/local/bin/"+name, "/usr/bin/"+name):
        if p and os.path.isfile(p) and os.access(p,os.X_OK):
            return p
    raise RuntimeError(name+" not found. Install FFmpeg and FFprobe (Homebrew or standalone binaries in ~/.local/bin), then retry.")

def available():
    try:
        return {"available":True,"ffmpeg":executable("ffmpeg"),"ffprobe":executable("ffprobe")}
    except RuntimeError as exc:
        return {"available":False,"error":str(exc)}

def run(args, timeout=1800, env=None, cwd=None):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE, text=True,timeout=timeout,env=env,cwd=cwd)
    if p.returncode or (Path(args[0]).stem.lower() == "ffmpeg" and p.stderr.strip()):
        raise RuntimeError(Path(args[0]).name+": "+p.stderr.strip()[-1800:])
    return p.stdout

def probe(path, ffprobe):
    info=json.loads(run([ffprobe,"-v","error","-show_streams","-show_format","-of","json",str(path)],30))
    v=next((v for v in info["streams"] if v["codec_type"]=="video"),None)
    if not v:
        raise ValueError("No video stream in "+str(path))
    return {"duration":float(info["format"]["duration"]),"w":int(v["width"]),"h":int(v["height"]),"fps":v["avg_frame_rate"] if v["avg_frame_rate"]!="0/0" else v["r_frame_rate"],"audio":any(v["codec_type"]=="audio" for v in info["streams"])}

def select_segments(g,before,after,ffprobe,root_lookup=None,catalogue=None):
    start=g["onset"]["at"]-before*1000;end=g["offset"]["at"]+after*1000
    # Search the verified mounted series, never arbitrary paths.
    source_root=g["onset"].get("root") or network.SERIES
    if (g["offset"].get("root") or network.SERIES)!=source_root:
        raise ValueError("Episode crosses video sources. Split and verify the crops separately in Consolidate.")
    catalogue=catalogue or network.discover_catalogue
    root_lookup=root_lookup or (lambda relative:network._find_source(source_root,relative,None))
    day0=(date_at(start)-timedelta(days=1)).date()
    day1=(date_at(end)+timedelta(days=1)).date()
    if (day1-day0).days>14:
        raise ValueError("Episode spans too many days; check the boundaries.")
    items=catalogue(source_root,day0.isoformat(),day1.isoformat())["items"]
    by={}
    for r in items:
        base=stamp(r["name"])
        if start-3600000<=base<end:
            by.setdefault(base,[]).append(r["relative"])
    for b in (g["onset"],g["offset"]):
        by.setdefault(b["base"],[]).append(b["relative"])
    choices={g["onset"]["base"]:g["onset"]["relative"],g["offset"]["base"]:g["offset"]["relative"]}
    if g["onset"]["base"]==g["offset"]["base"] and g["onset"]["relative"]!=g["offset"]["relative"]:
        raise ValueError("Onset and offset use different duplicate recordings; resolve in Consolidate.")
    seg=[];cursor=start
    for base in sorted(by):
        if cursor>=end-0.01:
            break
        paths=sorted(set(by[base]))
        if base>cursor+5000:
            raise ValueError(f"Recording gap at {date_at(cursor).isoformat()}; cannot create continuous clip.")
        # Files at earlier timestamps can't cover a later time unless their verified duration does.
        if base<cursor-3600000:
            continue
        if base not in choices and len(paths)>1:
            # Ignore a multiple-match recording only if it is safely before the requested interval.
            if base+1800000<cursor-1000:
                continue
            raise ValueError("Ambiguous recordings at "+date_at(base).isoformat()+"; resolve source before export.")
        rel=choices.get(base,paths[0])
        p=root_lookup(rel)
        info=probe(p,ffprobe)
        stop=base+info["duration"]*1000
        if stop<=cursor+0.01:
            continue
        if base>cursor:
            # Real camera gaps of <=5s are not filled with fabricated footage.
            if base-cursor>100:
                log(f"Camera gap of {(base-cursor)/1000:.3f}s at {date_at(cursor).isoformat()}; timestamp jumps to next available frame.")
            cursor=base
        a=max(0,(cursor-base)/1000);b=min(info["duration"],(end-base)/1000)
        if b>a:
            seg.append({"path":p,"base":base,"start":a,"length":b-a,"info":info})
            cursor=base+b*1000
    if not seg or cursor<end-100:
        raise ValueError("Recording coverage incomplete, including requested padding.")
    # Required recordings must be used, not replaced by overlapping alternate files.
    src={str(s["path"]) for s in seg}
    for bound in (g["onset"],g["offset"]):
        if str(root_lookup(bound["relative"])) not in src:
            raise ValueError("Selected source recording not present in assembled clip.")
    return seg

def filter_escape(path):
    return str(path).replace("\\","\\\\").replace(":","\\:").replace("'","\\'")

def crop_pixels(crop,w,h):
    if not isinstance(crop,dict) or not all(finite(crop.get(k)) for k in ("x","y","w","h")) or min(crop["x"],crop["y"])<0 or min(crop["w"],crop["h"])<=0 or crop["x"]+crop["w"]>1.000001 or crop["y"]+crop["h"]>1.000001:
        raise ValueError("Invalid saved crop")
    x=min(w-2,max(0,int(crop["x"]*w)//2*2));y=min(h-2,max(0,int(crop["y"]*h)//2*2))
    cw=min(w-x,max(2,int(crop["w"]*w)//2*2));ch=min(h-y,max(2,int(crop["h"]*h)//2*2))
    return x,y,cw,ch

def preview_frame(bound,crop,root_lookup=None):
    if not isinstance(bound,dict) or not finite(bound.get("seconds")) or bound["seconds"]<0:
        raise ValueError("Invalid preview timestamp")
    relative=bound.get("relative")
    if not isinstance(relative,str) or not relative:
        raise ValueError("Missing source recording")
    source_root=bound.get("root") or network.SERIES
    root_lookup=root_lookup or (lambda relative:network._find_source(source_root,relative,None))
    source=root_lookup(relative)
    ffmpeg,ffprobe=executable("ffmpeg"),executable("ffprobe")
    info=probe(source,ffprobe)
    if bound["seconds"]>info["duration"]+.001:
        raise ValueError("Timestamp falls outside recording")
    x,y,cw,ch=crop_pixels(crop,info["w"],info["h"])
    num,den=map(float,info["fps"].split("/"))
    frame=den/num if num>0 and den>0 else .04
    seconds=min(bound["seconds"],max(0,info["duration"]-frame))
    result=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-ss",f"{seconds:.6f}","-i",str(source),"-map","0:v:0","-frames:v","1","-vf",f"crop={cw}:{ch}:{x}:{y},scale='min(800,iw)':-2","-an","-c:v","mjpeg","-q:v","2","-f","image2pipe","pipe:1"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
    if result.returncode or not result.stdout:
        raise RuntimeError("Preview frame unavailable: "+result.stderr.decode("utf-8",errors="replace")[-600:])
    return {"src":"data:image/jpeg;base64,"+base64.b64encode(result.stdout).decode("ascii"),"duration":info["duration"],"seconds":seconds,"cropPixels":[x,y,cw,ch]}

def overlay_font():
    candidates=(
        str(Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/"arial.ttf"),
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Verdana.ttf",
        "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    )
    for candidate in candidates:
        if Path(candidate).is_file() and os.access(candidate,os.R_OK):
            return Path(candidate)
    raise RuntimeError("No readable overlay font found. A system Arial, Helvetica or DejaVu Sans font is required.")

def overlay_environment(tmp,font):
    # Standalone macOS FFmpeg may have no compiled-in Fontconfig config.
    # Keep its configuration and cache isolated to this temporary export.
    config=tmp/"fonts.conf"
    cache=tmp/"font-cache";cache.mkdir()
    config.write_text('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">\n<fontconfig><dir>'+escape(str(font.parent))+'</dir><cachedir>'+escape(str(cache))+'</cachedir></fontconfig>',encoding="utf-8")
    env=os.environ.copy()
    env["FONTCONFIG_FILE"]=str(config)
    env["FONTCONFIG_PATH"]=str(tmp)
    env.pop("FONTCONFIG_SYSROOT",None)
    return env

def render_clip(row, root, settings, ffmpeg, ffprobe):
    g=row["g"];segments=select_segments(g,settings["before"],settings["after"],ffprobe)
    crop=g["crop"];first=segments[0]["info"];w,h=first["w"],first["h"]
    x,y,cw,ch=crop_pixels(crop,w,h)
    if any((s["info"]["w"],s["info"]["h"],s["info"]["fps"])!=(w,h,first["fps"]) for s in segments):
        raise ValueError("Source dimensions or frame rates differ; cannot preserve native clip characteristics.")
    audio=settings["audio"] and any(s["info"]["audio"] for s in segments)
    out=root/row["path"];out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pigclip-") as tmp:
        tmp=Path(tmp);font=overlay_font() if settings["labels"] else None;env=overlay_environment(tmp,font) if font else None;left=tmp/"left.txt";
        if font:
            shutil.copy2(font,tmp/("overlay"+font.suffix)); font=tmp/("overlay"+font.suffix)
        left.write_text(f"Pig {row['pig']} · {row['seq']}",encoding="utf-8")
        parts=[]
        for i,s in enumerate(segments):
            part=tmp/f"part{i:03}.mp4";parts.append(part)
            filters=[f"crop={cw}:{ch}:{x}:{y}","setpts=PTS-STARTPTS"]
            if settings["labels"]:
                right=tmp/f"right{i}.txt"
                epoch=(s["base"]/1000+s["start"])
                right.write_text("%{pts:gmtime:"+f"{epoch:.3f}"+":%Y-%m-%d %H\\:%M\\:%S}",encoding="utf-8")
                size=max(12,min(32,cw//32,ch//12))
                common=f":fontfile=\'{filter_escape(font.name)}\':fontcolor=white:fontsize={size}:box=1:boxcolor=black@0.65:boxborderw=4:y=8"
                filters.append("drawtext=textfile='"+filter_escape(left.name)+"'"+common+":x=8")
                filters.append("drawtext=textfile='"+filter_escape(right.name)+"'"+common+":x=w-tw-8")
            cmd=[ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-y","-ss",f"{s['start']:.6f}","-i",str(s["path"])]
            if audio and not s["info"]["audio"]:
                cmd+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
            cmd+=["-t",f"{s['length']:.6f}","-map","0:v:0","-vf",",".join(filters),"-c:v","libx264","-preset","fast","-crf","18","-pix_fmt","yuv420p","-fps_mode","passthrough"]
            if audio:
                cmd+=["-map","0:a:0" if s["info"]["audio"] else "1:a:0","-c:a","aac","-ar","48000","-ac","2","-af","apad"]
            else:
                cmd+=["-an"]
            cmd += ["-movflags","+faststart",str(part)]
            run(cmd,env=env,cwd=str(tmp))
        staged=out.with_suffix(".partial.mp4")
        try:
            if len(parts)==1:
                shutil.copy2(parts[0],staged)
            else:
                manifest=tmp/"parts.txt";manifest.write_text("".join("file '"+p.name+"'\n" for p in parts))
                run([ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-y","-f","concat","-safe","1","-i",str(manifest),"-c","copy","-movflags","+faststart",str(staged)])
            verified=probe(staged,ffprobe)
            if verified["duration"]<=0 or verified["w"]!=cw or verified["h"]!=ch or (audio and not verified["audio"]):
                raise ValueError("Output media validation failed.")
            os.replace(staged,out)
        finally:
            if staged.exists():
                staged.unlink()
    return out

def write_sheet(root,rows):
    csv_path=root/"CDKL5_Pig_Seizure_Log.csv"
    with csv_path.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f);writer.writerow(HEADERS);writer.writerows(r["row"] for r in rows)
    xlsx=root/"CDKL5_Pig_Seizure_Log.xlsx"
    def cell(v,col,i):
        ref=f"{col}{i}"
        if isinstance(v,(int,float)):
            return f'<c r="{ref}"><v>{v}</v></c>'
        style=' s="1"' if i==1 else (' s="2"' if col=="G" else '')
        return f'<c r="{ref}" t="inlineStr"{style}><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'
    body=[];links=[];rels=[]
    for i,row in enumerate([HEADERS]+[r["row"] for r in rows],1):
        body.append(f'<row r="{i}">'+''.join(cell(v,col,i) for col,v in zip("ABCDEFG",row))+'</row>')
        if i>1:
            links.append(f'<hyperlink ref="G{i}" r:id="rId{i}"/>')
            rels.append(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="{escape(quote(str(row[6]),safe="/"))}" TargetMode="External"/>')
    ns="http://schemas.openxmlformats.org/spreadsheetml/2006/main";rel="http://schemas.openxmlformats.org/officeDocument/2006/relationships";pkg="http://schemas.openxmlformats.org/package/2006/relationships"
    files={
      "[Content_Types].xml":'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
      "_rels/.rels":f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
      "xl/workbook.xml":f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Seizure Log" sheetId="1" r:id="rId1"/></sheets></workbook>',
      "xl/_rels/workbook.xml.rels":f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="{rel}/styles" Target="styles.xml"/></Relationships>',
      "xl/styles.xml":f'<styleSheet xmlns="{ns}"><fonts count="3"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font><font><u/><color rgb="FF0563C1"/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
      "xl/worksheets/sheet1.xml":f'<worksheet xmlns="{ns}" xmlns:r="{rel}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="1" width="10" customWidth="1"/><col min="2" max="6" width="20" customWidth="1"/><col min="7" max="7" width="65" customWidth="1"/></cols><sheetData>{"".join(body)}</sheetData><autoFilter ref="A1:G{len(body)}"/><hyperlinks>{"".join(links)}</hyperlinks></worksheet>',
      "xl/worksheets/_rels/sheet1.xml.rels":f'<Relationships xmlns="{pkg}">{"".join(rels)}</Relationships>'
    }
    with zipfile.ZipFile(xlsx,"w",zipfile.ZIP_DEFLATED) as z:
        for name,data in files.items():
            z.writestr(name,'<?xml version="1.0" encoding="UTF-8"?>'+data)
    return [csv_path,xlsx]

def saved_export_root(data_dir,run_id):
    if not isinstance(run_id,str) or not re.fullmatch(r"\d{8}-\d{6}-\d{6}",run_id):
        raise ValueError("Invalid export run")
    exports=(data_dir/"exports").resolve()
    root=exports/run_id/"CDKL5 Pig Seizure Review"
    if not root.is_dir() or root.is_symlink() or root.parent.is_symlink():
        raise ValueError("Export folder not found")
    return root

def saved_export_files(root):
    return sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".mp4",".xlsx",".csv") and not p.name.endswith(".partial.mp4") and p.resolve().is_relative_to(root.resolve()))

def saved_exports(data_dir):
    exports=data_dir/"exports"
    active=snapshot()
    runs=[]
    if not exports.is_dir():
        return runs
    for folder in sorted(exports.iterdir(),reverse=True):
        try:
            root=saved_export_root(data_dir,folder.name)
            if active.get("state")=="running" and active.get("folder")==str(root):
                continue
            files=saved_export_files(root)
            if files:
                runs.append({"id":folder.name,"count":len(files),"clips":sum(p.suffix.lower()==".mp4" for p in files),"sheets":sum(p.suffix.lower() in (".xlsx",".csv") for p in files),"url":"/api/export-zip?run="+folder.name})
        except (OSError,ValueError):
            continue
    return runs

def archive_export(data_dir,run_id,output):
    root=saved_export_root(data_dir,run_id)
    active=snapshot()
    if active.get("state")=="running" and active.get("folder")==str(root):
        raise ValueError("Export is still running")
    files=saved_export_files(root)
    if not files:
        raise ValueError("No saved output files in this export")
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as z:
        for path in files:
            z.write(path,(Path(root.name)/path.relative_to(root)).as_posix())

def start(data_dir,rows,settings):
    with LOCK:
        if STATUS["state"]=="running":
            raise ValueError("An export is already running.")
        run_id=datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        root=data_dir/"exports"/run_id/"CDKL5 Pig Seizure Review"
        root.mkdir(parents=True,exist_ok=False)
        STATUS.update(state="running",message="Starting export",done=0,total=(len(rows) if settings["clips"] else 0)+(1 if settings["sheet"] else 0),log=[],files=[],folder=str(root))
    def worker():
        saved=[]
        def add_file(p):
            rel=p.relative_to(root).as_posix()
            saved.append({"path":rel,"url":"/api/export-file?run="+run_id+"&file="+quote(rel,safe="")})
            update(files=list(saved))
        try:
            done=0
            if settings["clips"]:
                ffmpeg,ffprobe=executable("ffmpeg"),executable("ffprobe")
                for row in rows:
                    update(message="Exporting "+row["row"][1])
                    log("Producing "+row["path"])
                    add_file(render_clip(row,root,settings,ffmpeg,ffprobe))
                    done+=1;update(done=done)
            if settings["sheet"]:
                for file in write_sheet(root,rows):
                    add_file(file)
                done+=1;update(done=done)
                if not settings["clips"]:
                    log("Spreadsheet filepaths are planned paths; clips were not generated in this run.")
            update(state="complete",message="Export complete")
        except Exception as exc:
            log(str(exc));update(state="failed",message="Export stopped: "+str(exc))
    threading.Thread(target=worker,daemon=True).start()
    return snapshot()
