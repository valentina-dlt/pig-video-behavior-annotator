import argparse,json,os,sys,tempfile,urllib.request
from pathlib import Path
import tkinter as tk
from tkinter import filedialog,messagebox

def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def save(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(d,f,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def discover(roots):
    found={}
    for base in roots:
        if not base.is_dir() or str(base).startswith(chr(92)*2): continue
        for folder,dirs,files in os.walk(base,followlinks=False):
            p=Path(folder)
            dirs[:]=[d for d in dirs if d.lower() not in {".git","exports","exported_clips","appdata","videos","node_modules"} and not (p/d).is_symlink()] if len(p.relative_to(base).parts)<5 else []
            if "session.json" not in files: continue
            try:
                d=read(p/"session.json")
                events=d.get("draft",d).get("state",{}).get("events")
                if not isinstance(events,list): continue
                root=(p.parent if p.name.startswith("pig_") else p).resolve()
                found.setdefault(root,{})[str(p)]=len(events)
            except (OSError,ValueError,AttributeError): continue
    return found

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--setup-file",required=True)
    a=ap.parse_args()
    cfg=Path(os.environ["LOCALAPPDATA"])/"PiG Annotator"/"workspace.json"
    if cfg.exists():
        d=read(cfg)
        if Path(d["data_dir"]).is_dir():
            print("Keeping existing workspace:",d["data_dir"]); return
        raise RuntimeError("Existing workspace unavailable. Restore its folder; configuration has not been changed.")
    try:
        with urllib.request.urlopen("http://127.0.0.1:8765/api/workspace",timeout=2) as r: active=json.load(r)
    except (OSError,ValueError): active={}
    if active.get("data_dir") and not active.get("needs_setup") and Path(active["data_dir"]).is_dir():
        d={k:active[k] for k in ("data_dir","workspace_root","reviewer","video_root","isolate_cache") if k in active}
        d["scope_required"]=True
        save(cfg,d); print("Reusing running workspace:",d["data_dir"]); return
    ui=tk.Tk(); ui.withdraw()
    try:
        roots=[Path.home()/x for x in ("Documents","Downloads","Desktop")]+[Path(a.setup_file).resolve().parent]
        try:
            import ctypes
            buf=ctypes.create_unicode_buffer(32768)
            if ctypes.windll.shell32.SHGetFolderPathW(None,5,None,0,buf)==0: roots.append(Path(buf.value))
        except Exception: pass
        found=discover(roots)
        if not found:
            if not messagebox.askyesno("PiG Annotator","No saved sessions found. Do you have a previous workspace elsewhere?"): return
            path=filedialog.askdirectory(title="Locate previous workspace")
            if not path: raise RuntimeError("Recovery cancelled")
            found=discover([Path(path)])
            if not found: raise RuntimeError("No readable session.json found. Nothing changed.")
        paths=list(found)
        dialog=tk.Toplevel(ui); dialog.title("Recover saved PiG sessions"); dialog.geometry("850x320")
        tk.Label(dialog,text="Select your existing workspace. No research files will be moved or deleted.").pack(pady=12)
        lb=tk.Listbox(dialog,width=110); lb.pack(fill="both",expand=True,padx=12)
        for p in paths: lb.insert("end",f"{sum(found[p].values())} annotations | {len(found[p])} sessions | {p}")
        lb.selection_set(0); selected=[]
        def accept():
            if lb.curselection(): selected.append(paths[lb.curselection()[0]]); dialog.destroy()
        tk.Button(dialog,text="Use selected workspace",command=accept).pack(pady=12)
        dialog.grab_set(); ui.wait_window(dialog)
        if not selected: raise RuntimeError("Recovery cancelled. Nothing changed.")
        p=selected[0]; marker=read(p/"reviewer.json") if (p/"reviewer.json").exists() else {}
        reviewer=marker.get("reviewer","")
        root=p.parent.parent if reviewer and p.parent.name=="reviewers" else p
        save(cfg,{"data_dir":str(p),"workspace_root":str(root),"reviewer":reviewer,"video_root":marker.get("video_root",""),"isolate_cache":bool(reviewer),"scope_required":True})
        print("Recovered workspace in place:",p)
    finally: ui.destroy()

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("Recovery:",e,file=sys.stderr); sys.exit(1)
