import tempfile, pathlib, subprocess, csv, json
import seizure_export as e
from openpyxl import load_workbook
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)
    names=["2023-03-02 04-00-00.mp4","2023-03-02 04-00-04.mp4"]
    for n in names:
        subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","testsrc2=size=640x360:rate=25","-f","lavfi","-i","sine=frequency=440:sample_rate=48000","-t","4","-c:v","libx264","-c:a","aac",str(p/n)],check=True)
    a=e.stamp(names[0]); b=e.stamp(names[1]);g={"status":"confirmed","animal":"17","cropVerified":True,"crop":{"x":.1,"y":.1,"w":.8,"h":.8},"onset":{"at":a+3000,"base":a,"seconds":3,"relative":names[0]},"offset":{"at":b+1000,"base":b,"seconds":1,"relative":names[1]},"markers":[{"id":"manual","manual":True}]}
    rows=e.validate([g],[])
    e.network.discover_catalogue=lambda *args:{"items":[{"name":n,"relative":n} for n in names]}
    e.network._find_source=lambda root,rel,size:p/rel
    settings={"before":1,"after":1,"labels":True,"audio":True}
    out=e.render_clip(rows[0],p,settings,e.executable("ffmpeg"),e.executable("ffprobe"))
    info=e.probe(out,e.executable("ffprobe")); print(info)
    assert info["audio"] and info["w"]==512 and info["h"]==288 and abs(info["duration"]-4)<.25
    csvpath,xlsx=e.write_sheet(p,rows)
    ws=load_workbook(xlsx).active
    assert ws["G2"].hyperlink.target.endswith("Pig17_S001_2023-03-02.mp4")
    assert ws["F2"].value==2
    print("Cross-recording video, crop, audio, duration, workbook and hyperlink passed.")
