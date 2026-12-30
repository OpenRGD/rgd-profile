"use strict";
const $ = id => document.getElementById(id);
let session = location.hash.slice(1);
if (session) {
  sessionStorage.setItem("rgd-profile-session", session);
  history.replaceState(null, "", "/");
} else session = sessionStorage.getItem("rgd-profile-session") || "";
let state = null, busy = false;
function el(tag, text, cls) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (cls) item.className = cls;
  return item;
}
function message(text, error=false) {
  $("message").textContent = text; $("message").className = error ? "error" : "";
}
async function request(path, data, binary=false) {
  const opts = {headers: {"X-Profile-Session": session}, cache: "no-store"};
  if (data !== undefined) {
    opts.method = "POST";
    opts.headers["Content-Type"] = binary ? "application/octet-stream" : "application/json";
    opts.body = binary ? data : JSON.stringify(data);
  }
  const r = await fetch(path, opts);
  if (!r.ok) {
    const error = await r.json().catch(() => ({}));
    throw new Error(error.error || "Request failed.");
  }
  return path === "/api/export" ? r.blob() : r.json();
}
function render(next) {
  state = next;
  $("workspace").hidden = !state.base; $("empty").hidden = !!state.base;
  if (!state.base) return;
  const d = state.diagnostic || {};
  const root = d.integrity?.payload || {};
  const structure = d.structure?.payload || {};
  $("status").replaceChildren();
  for (const [label, value, hint] of [
    ["Source integrity", root.matches ? "Match" : "Unverified", root.computed || "No computed root"],
    ["Core structure", d.verified ? "Verified" : "Inspection only", String(structure.modules_count ?? "—") + " selected modules"],
    ["Physical / semantic", "Not assessed", "Identity and operational authority not established"]
  ]) {
    const item = el("div"); item.append(el("small", label), el("strong", value), el("small", hint)); $("status").append(item);
  }
  if (!d.verified) $("status").append(el("pre", [d.integrity?.diagnostic,d.structure?.diagnostic].filter(Boolean).join("\n") || "Core verification did not pass."));
  $("documents").replaceChildren();
  for (const name of state.documents) {
    const b = el("button", name.replace(/^spec\//,"")); b.type = "button";
    b.disabled = !/\.(jsonc|json|txt|md)$/.test(name);
    b.addEventListener("click", async () => {
      const base = state.base;
      try {
        const result = await request("/api/document", {base, name});
        if (state.base === base) { $("document-title").textContent = name; $("source").textContent = result.text; }
      } catch(e) { message(e.message, true); }
    });
    $("documents").append(b);
  }
  $("fields").replaceChildren();
  for (const f of state.fields) {
    const div = el("div", undefined, "field"), label = el("label", f.label);
    label.htmlFor = f.key;
    const input = el("input"); input.id = f.key;
    input.type = f.kind === "weight" ? "number" : "text";
    input.value = f.value; input.required = true;
    if (f.kind === "weight") { input.min=0;input.max=1;input.step="any"; }
    else input.maxLength=80;
    div.append(label,input,el("small", f.file + " · " + f.path.join(".")),
      el("small", f.reason + (f.kernel_selected ? "" : " Not selected by this kernel.")));
    $("fields").append(div);
  }
  if (!state.fields.length) $("fields").append(el("p","No supported editable fields in this document."));
  $("propose").disabled = !state.fields.length;
  $("review").hidden = !state.pending;
  $("diff").replaceChildren();
  for (const d of state.pending || []) {
    const item = el("div", undefined, "diff"); item.append(el("strong",d.label),el("p",d.file+" · "+d.path.join(".")));
    const values=el("div");values.append(el("del",JSON.stringify(d.before)),document.createTextNode(" → "),el("ins",JSON.stringify(d.after)));
    item.append(values,el("p",d.reason));$("diff").append(item);
  }
  $("saved").hidden = !state.saved;
  if(state.saved) $("root").textContent = state.saved.integrity.payload.computed;
}
async function perform(fn) {
  if (busy) return;
  busy = true;
  const buttons = [...document.querySelectorAll("button")];
  const disabled = buttons.map(b => b.disabled);
  buttons.forEach(b => b.disabled = true);
  message("Working…");
  try { await fn(); message("Ready."); }
  catch(e) { message(e.message,true); }
  finally { buttons.forEach((b,i) => {if(b.isConnected)b.disabled=disabled[i];}); busy=false; $("propose").disabled=!state?.fields?.length; }
}
function resetSource() { $("document-title").textContent="Source viewer";$("source").textContent="Select a document to view its original source."; }
$("file").addEventListener("change", () => {
  const file=$("file").files[0]; $("file").value="";
  if(file) perform(async () => {if(file.size>8*1024*1024)throw new Error("Archive exceeds 8 MiB.");render(await request("/api/import",file,true));resetSource();});
});
$("new").addEventListener("submit", e => {e.preventDefault();perform(async()=>{render(await request("/api/new",{name:$("name").value}));resetSource();});});
$("edit").addEventListener("submit", e => {
  e.preventDefault();
  const changes={};
  for(const f of state.fields){ const v=$(f.key).value;const value=f.kind==="weight"?Number(v):v;if(value!==f.value)changes[f.key]=value;}
  perform(async()=>render(await request("/api/propose",{base:state.base,changes})));
});
$("discard").addEventListener("click",()=>perform(async()=>render(await request("/api/discard",{base:state.base}))));
$("confirm").addEventListener("click",()=>perform(async()=>render(await request("/api/confirm",{base:state.base,proposal:state.proposal}))));
$("export").addEventListener("click",()=>perform(async()=>{
  const blob=await request("/api/export",{base:state.base}), url=URL.createObjectURL(blob), a=el("a");
  a.href=url;a.download="profile-revision.rgd";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}));
request("/api/state").then(render).catch(e=>message(e.message,true));
