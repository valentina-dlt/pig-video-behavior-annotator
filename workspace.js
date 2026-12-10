/* Load the current local workspace before annotation state is initialized.
   Keep the legacy browser keys for existing installations; new reviewers
   get completely separate browser drafts, video handles and review positions. */
(() => {
  const req = new XMLHttpRequest();
  let info;
  try {
    req.open("GET", "/api/workspace", false);
    req.send();
    if (req.status !== 200) throw Error("Workspace unavailable");
    info = JSON.parse(req.responseText);
    if (!info.scope) throw Error("Workspace identity unavailable");
  } catch (error) {
    document.documentElement.replaceChildren(document.createTextNode("Cannot verify the save workspace. Restart the local server and reload."));
    throw error;
  }
  window.pigWorkspace = info;
  window.pigWorkspaceKey = key => (info.reviewer || info.isolate_cache) ? "workspace:" + info.scope + ":" + key : key;
  const nativeFetch = window.fetch.bind(window);
  window.fetch = (url, options = {}) => {
    if (String(url).startsWith("/api/")) {
      const headers = new Headers(options.headers || {});
      headers.set("X-Pig-Workspace", info.scope);
      options = {...options, headers};
    }
    return nativeFetch(url, options);
  };
})();
