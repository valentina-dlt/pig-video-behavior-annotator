/* Shared, compact project guide. No changes to session or playback state. */
(() => {
  const button = document.getElementById("projectHelp");
  if (!button) return;
  const dialog = document.createElement("dialog");
  dialog.className = "project-guide";
  dialog.setAttribute("aria-labelledby", "projectGuideTitle");
  dialog.innerHTML = `
    <div class="guide-heading"><strong id="projectGuideTitle">Project workflow</strong><button type="button" class="guide-close" aria-label="Close guide">×</button></div>
    <ol>
      <li data-stage="setup"><strong>Set up</strong><span>Settings → Workspace, Video library and Manage animals. Choose your reviewer, video source and review dates.</span></li>
      <li data-stage="annotate"><strong>Annotate</strong><span>Select a pig. Watch videos and log seizures (Y / ?), notes (T) or restless sleep (R) using buttons or keyboard shortcuts. Videos automatically load in sequence. Optionally, select <b>Finish + next</b>. Progress saves automatically.</span></li>
      <li data-stage="consolidate"><strong>Consolidate annotations / Generate cropped clips</strong><span>Switch to Seizure Processing. Group annotations into seizure events, set onset and offset times, draw video crop boundaries and confirm each episode.</span></li>
      <li data-stage="review"><strong>Review</strong><span>Double-check confirmed episodes and crops. Verify individually or use <b>Verify All</b>.</span></li>
      <li data-stage="export"><strong>Export</strong><span>Generate seizure clips and the consolidated spreadsheet. Download the saved export.</span></li>
    </ol>
    <div class="guide-foot">Original video files are never modified.</div>`;
  document.body.append(dialog);
  const style=document.createElement("style");
  style.textContent=`
    #projectHelp { width:25px!important; height:25px!important; min-height:25px!important; min-width:25px!important; padding:0!important; border-radius:50%!important; font-size:13px!important; font-weight:700; line-height:1; display:inline-grid; place-items:center; flex:0 0 auto; }
    .project-guide { box-sizing:border-box; width:min(440px,calc(100vw - 30px)); max-height:calc(100dvh - 48px); padding:16px 18px 12px; color:var(--text,#202724); background:var(--panel,#fff); border:1px solid #cdd5ce; border-radius:12px; box-shadow:0 14px 48px #0003; overflow:auto; }
    .project-guide::backdrop { background:#1118; }
    .project-guide .guide-heading { display:flex; align-items:center; justify-content:space-between; gap:12px; font-size:16px; }
    .project-guide .guide-close { border:0; background:transparent; min-height:26px; width:28px; padding:0; font-size:23px; cursor:pointer; color:inherit; }
    .project-guide ol { margin:12px 0 10px; padding-left:22px; }
    .project-guide li { padding:6px 0 6px 4px; font-size:13px; line-height:1.4; }
    .project-guide li strong { display:block; font-size:13px; }
    .project-guide li span { display:block; opacity:.84; }
    .project-guide li.guide-current { border-left:2px solid #388064; padding-left:8px; }
    .project-guide .guide-foot { border-top:1px solid #d8ded9; padding-top:9px; font-size:11px; opacity:.75; }
  `;
  document.head.append(style);
  function close() { if (dialog.open) dialog.close(); }
  button.addEventListener("click", () => {
    if (dialog.open) return;
    const selected=document.querySelector("#tabExport.active")?"export":document.querySelector("#tabReview.active")?"review":document.getElementById("tabConsolidate")?"consolidate":"annotate";
    for(const li of dialog.querySelectorAll("li")) li.classList.toggle("guide-current",li.dataset.stage===selected);
    dialog.showModal();
  });
  dialog.querySelector(".guide-close").addEventListener("click",close);
  dialog.addEventListener("click",e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)close();}});
  // Prevent existing global annotation/playback shortcuts from acting while reading.
  window.addEventListener("keydown",e=>{if(!dialog.open)return; e.stopImmediatePropagation(); if(e.key==="Escape"){e.preventDefault();close();}},true);
})();
