/* Shared read-only source monitor for both application pages. */
(() => {
  const info=window.pigWorkspace;
  if(!info || info.needs_setup) return;
  let busy=false, unavailable=false, dismissed=false, lastCheck=0, lastFailureCheck=0, awaySince=null, currentState="checking", checkedRoot=null, pending=null;
  const activeRoot=()=>typeof window.pigActiveSource==="function"?window.pigActiveSource():info.series;
  const badge=document.createElement("button");
  badge.type="button";badge.id="sourceConnection";badge.textContent="Source …";badge.title="Check video source connection";
  const bar=document.querySelector(".header-main")||document.querySelector(".header-right .header-actions");
  if(!bar)return;
  bar.append(badge);
  const dialog=document.createElement("dialog");
  dialog.className="source-dialog";
  dialog.setAttribute("aria-labelledby","sourceDialogTitle");
  dialog.innerHTML='<div class="source-heading"><strong id="sourceDialogTitle">Reconnect video source</strong><button type="button" data-close aria-label="Close">×</button></div><p>Videos cannot be read. Reconnect the datastore manually, then retry.</p><div id="sourceSteps"></div><details><summary>Connection details</summary><div id="sourceDetail"></div></details><div class="source-actions"><button type="button" data-close>Later</button><button type="button" id="sourceRetry">Check connection</button></div><div id="sourceResult" role="status"></div>';
  document.body.append(dialog);
  const steps=dialog.querySelector("#sourceSteps");
  if(info.platform==="win32"){
    steps.textContent="1. Connect to the university network or VPN. 2. In File Explorer, reconnect your mapped network drive or open the datastore share. 3. Check connection here.";
  }else{
    steps.textContent="1. Connect to the university network or VPN. 2. Finder → Go → Connect to Server (⌘K). Reopen your datastore share. 3. Check connection here.";
  }
  if(!info.video_root && info.platform==="darwin"){
    const address=document.createElement("div");
    address.textContent="Datastore: smb://cmvm.datastore.ed.ac.uk/cmvm";
    address.style.cssText="font-size:12px;overflow-wrap:anywhere;margin:8px 0";
    steps.append(address);
  }
  const sourceAddress=document.createElement("div");
  sourceAddress.style.cssText="font-size:12px;overflow-wrap:anywhere;margin:8px 0";
  steps.append(sourceAddress);
  const style=document.createElement("style");
  style.textContent="#sourceConnection{font-size:11px!important;min-height:24px!important;padding:3px 7px!important;white-space:nowrap}#sourceConnection[data-state=unavailable]{color:#9a3228;border-color:#c88e85;background:#fff5f2}#sourceConnection[data-state=connected]{color:#286747}.source-dialog{width:min(440px,calc(100vw - 24px));box-sizing:border-box;padding:16px;background:#fff;color:#202724;border:1px solid #d5dbd6;border-radius:10px;font:14px/1.45 system-ui;box-shadow:0 14px 48px #0003}.source-dialog::backdrop{background:#0007}.source-heading,.source-actions{display:flex;align-items:center;justify-content:space-between;gap:8px}.source-heading strong{font-size:16px}.source-heading button{padding:2px 8px;font-size:20px}.source-dialog details{font-size:12px;margin:12px 0;overflow-wrap:anywhere}.source-actions{justify-content:flex-end}#sourceResult{font-size:12px;margin-top:8px}";
  document.head.append(style);
  function show(){
    if(!dialog.open && !document.querySelector("dialog[open]"))dialog.showModal();
  }
  function close(){dismissed=true;if(dialog.open)dialog.close();}
  for(const button of dialog.querySelectorAll("[data-close]"))button.onclick=close;
  dialog.addEventListener("cancel",()=>{dismissed=true;});
  window.addEventListener("keydown",e=>{if(dialog.open){e.stopImmediatePropagation();if(e.key==="Escape"){e.preventDefault();close();}}},true);
  async function check(force=false,relative="",root=activeRoot()){
    if(!root || root==="unresolved-legacy-source")return;
    if(busy){if(root!==checkedRoot)pending={force:true,relative,root};return;}
    if(root!==checkedRoot){unavailable=false;dismissed=false;lastCheck=0;checkedRoot=root;}
    if(!force && (unavailable || Date.now()-lastCheck<12000))return;
    busy=true;lastCheck=Date.now();
    const retry=dialog.querySelector("#sourceRetry");
    retry.disabled=true;dialog.querySelector("#sourceResult").textContent="Checking read-only access…";
    try{
      const query=new URLSearchParams({root});if(relative)query.set("relative",relative);
      const r=await fetch("/api/source-health?"+query,{cache:"no-store"});
      if(!r.ok)throw Error("Health check unavailable");
      const d=await r.json();
      if(d.state==="checking"){lastCheck=0;return;}
      if(d.path)sourceAddress.textContent="Source: "+d.path;
      currentState=d.state;
      badge.dataset.state=d.state;
      badge.textContent=d.state==="connected"?"Source ✓":d.state==="unavailable"?"Reconnect source":d.state==="folder_only"?"Source folder ✓":"Source ?";
      badge.title=d.message||"Check video source";
      dialog.querySelector("#sourceDetail").textContent=d.message||"";
      dialog.querySelector("#sourceResult").textContent=d.state==="connected"?"Read-only video access restored. Retry the video or export.":d.state==="folder_only"?"Folder reachable; video access not yet verified.":d.state==="unavailable"?"Still unavailable. Reconnect manually, then check again.":"Could not verify source access.";
      if(d.state==="unavailable"){
        dialog.querySelector("#sourceDialogTitle").textContent="Reconnect video source";
        dialog.querySelector("#sourceRetry").textContent="Check connection";
        if(!unavailable){dismissed=false;unavailable=true;}
        if(!dismissed)show();
      }else if(d.state==="connected"){
        const recovered=unavailable;
        unavailable=false;dismissed=false;
        if(recovered)window.dispatchEvent(new CustomEvent("pig-source-reconnected",{detail:{root}}));
        if(dialog.open){dialog.querySelector("#sourceDialogTitle").textContent="Video source connected";dialog.querySelector("#sourceRetry").textContent="Check again";}
      }
    }catch(e){badge.textContent="Source ?";badge.title="Could not check the local server";dialog.querySelector("#sourceResult").textContent="Local server check unavailable.";}
    finally{busy=false;retry.disabled=false;if(pending){const p=pending;pending=null;check(p.force,p.relative,p.root);}}
  }
  badge.onclick=()=>{dismissed=false;show();check(true,"",checkedRoot||activeRoot());};
  dialog.querySelector("#sourceRetry").onclick=()=>check(true,"",checkedRoot||activeRoot());
  window.pigCheckSource=()=>check(true);
  window.addEventListener("pig-source-selected",e=>{const root=e.detail?.root;if(!root)return;if(e.detail.path)sourceAddress.textContent="Source: "+e.detail.path;if(e.detail.check!==false&&root!==checkedRoot)check(true,"",root);});
  function markReadable(){
    checkedRoot=activeRoot()||checkedRoot;
    unavailable=false;dismissed=false;currentState="connected";
    badge.dataset.state="connected";badge.textContent="Source ✓";
    badge.title="Video loaded successfully";
    if(dialog.open){
      dialog.querySelector("#sourceDialogTitle").textContent="Video source connected";
      dialog.querySelector("#sourceResult").textContent="Video access restored.";
    }
    // Successful media access is evidence, not a reason to send another probe.
    // Do not dispatch reconnect here: the caller is already loading a video.
  }
  function onFailure(root=activeRoot(),relative=""){if(!root||root==="unresolved-legacy-source")return;if(root!==checkedRoot || (!unavailable && !busy && Date.now()-lastFailureCheck>=12000)){lastFailureCheck=Date.now();check(true,relative,root);}}
  const priorFetch=window.fetch.bind(window);
  window.fetch=async(url,options)=>{
    const watched=/^\/api\/(network-folder|network-catalogue|network-video|crop-preview|export)(\?|$)/.test(String(url));
    let root=activeRoot();
    if(watched)try{const u=new URL(String(url),location.href);const body=options?.body?JSON.parse(options.body):{};root=u.searchParams.get("root")||body.root||body.bound?.root||root;}catch(_){}
    try {const response=await priorFetch(url,options);if(!response.ok && watched)onFailure(root);return response;}
    catch(error){if(watched && error.name!=="AbortError")onFailure(root);throw error;}
  };
  document.addEventListener("error",e=>{if(e.target instanceof HTMLVideoElement)onFailure();},true);
  document.addEventListener("loadedmetadata",e=>{if(e.target instanceof HTMLVideoElement && e.target.currentSrc.includes("/api/network-video?"))markReadable();},true);
  function markAway(){if(awaySince===null)awaySince=Date.now();}
  function returnToApp(){
    if(document.hidden || !document.hasFocus())return;
    const elapsed=awaySince===null?0:Date.now()-awaySince;
    awaySince=null;
    if(elapsed>=5*60*1000 && !unavailable)check(false);
  }
  document.addEventListener("visibilitychange",()=>{if(document.hidden)markAway();else returnToApp();});
  window.addEventListener("blur",markAway);
  window.addEventListener("focus",returnToApp);
  window.addEventListener("online",()=>check(true));
  check(true);
})();
