"use strict";
const $ = id => document.getElementById(id);
const hosted = document.body.dataset.mode === "preview";
const uploadLimit = hosted ? 3000000 : 8*1024*1024;
let session = "";
if (!hosted) {
  session = location.hash.slice(1);
  if (session) {
    sessionStorage.setItem("rgd-profile-session", session);
    history.replaceState(null, "", "/");
  } else session = sessionStorage.getItem("rgd-profile-session") || "";
} else {
  $("workspace-mode").textContent = "OpenRGD · Protected preview";
  $("preview-note").hidden = false;
  $("footer").textContent = "Local unsigned candidate · no robot activation. Download before leaving this tab.";
}

// Base snapshot, form draft, reviewed proposal and verified export are separate.
// Only an explicit import/create/discard resets form values. No persistent store.
let state = null, busy = false, view = "overview";
let draft = new Map(), reviewedDraft = null, savedDraft = null;
let selectedField = null, selectedDocument = null, documentEpoch = 0;
let previewArchive = null, previewChanges = null, previewExport = null;

function el(tag, text, cls) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (cls) item.className = cls;
  return item;
}
function message(text, error=false) {
  $("message").textContent = text; $("message").className = error ? "error" : "";
}
async function responseJson(r) {
  let payload;
  try { payload = await r.json(); } catch (_) {
    throw new Error(r.ok ? "Unexpected response. Try again." : "Request failed (HTTP " + r.status + ").");
  }
  if (!r.ok) {
    throw new Error(typeof payload?.error === "string" ? payload.error : "Request failed (HTTP " + r.status + ").");
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload))
    throw new Error("Unexpected response. Try again.");
  return payload;
}
function checkedState(next, sameBase=false) {
  if (!next || typeof next !== "object" || !Array.isArray(next.fields) ||
      !Array.isArray(next.documents) || !(next.base === null || typeof next.base === "string"))
    throw new Error("Invalid workspace response.");
  if (sameBase && next.base !== state?.base)
    throw new Error("Source changed; reopen the document.");
  return next;
}
function fileBase64(file) {
  return new Promise((resolve,reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Cannot read selected archive."));
    reader.onload = () => resolve(String(reader.result).split(",",2)[1]);
    reader.readAsDataURL(file);
  });
}
function zipBlob(encoded) {
  return new Blob([Uint8Array.from(atob(encoded), c=>c.charCodeAt(0))], {type:"application/zip"});
}
async function previewRequest(path, data) {
  if (path === "/api/export") {
    if (!previewExport || data.base !== state?.base || !state?.saved)
      throw new Error("No verified candidate to export.");
    return zipBlob(previewExport);
  }
  if (path === "/api/state")
    return checkedState(await responseJson(await fetch("/api/state",{cache:"no-store"})));
  const op = path.split("/").pop();
  let original = previewArchive, input;
  if (op === "new") input = {op,name:data.name};
  else if (op === "import") {
    if (data.size > uploadLimit) throw new Error("Preview archive exceeds 3 MB.");
    original = await fileBase64(data);
    input = {op,archive:original};
  } else {
    if (!original) throw new Error("Open an RGD document first.");
    input = {op,archive:original,...data};
    if (op === "confirm") input.changes = previewChanges;
  }
  const r = await fetch("/api/preview", {
    method:"POST",cache:"no-store",headers:{"Content-Type":"application/json","X-Profile-Preview":"1"},
    body:JSON.stringify(input)
  });
  const result = await responseJson(r);
  if (op === "document") {
    if (typeof result.text !== "string") throw new Error("Invalid document response.");
    return {text:result.text};
  }
  const next = checkedState(result.state,op!=="new"&&op!=="import");
  // Commit transport state only after the response matches the expected operation.
  if (op === "new" || op === "import") {
    if (!next.base || (op==="new" && typeof result.archive!=="string")) throw new Error("Invalid opened document.");
    previewArchive = op === "new" ? result.archive : original;
    previewChanges = null; previewExport = null;
  } else if (op === "propose") {
    if (!Array.isArray(next.pending) || !next.pending.length || typeof next.proposal !== "string")
      throw new Error("No review proposal returned.");
    previewChanges = structuredClone(data.changes); previewExport = null;
  } else if (op === "discard") {
    previewChanges = null; previewExport = null;
  } else if (op === "confirm") {
    if (next.saved?.verified!==true || typeof result.archive!=="string") throw new Error("No verified revision returned.");
    previewExport = result.archive; previewChanges = null;
  }
  return next;
}
async function request(path, data, binary=false) {
  if (hosted) return previewRequest(path,data);
  const opts = {headers: {"X-Profile-Session": session}, cache: "no-store"};
  if (data !== undefined) {
    opts.method = "POST";
    opts.headers["Content-Type"] = binary ? "application/octet-stream" : "application/json";
    opts.body = binary ? data : JSON.stringify(data);
  }
  const r = await fetch(path, opts);
  if (path==="/api/export" && r.ok) return r.blob();
  return responseJson(r);
}
function snapshot() { return JSON.stringify([...draft.entries()].sort((a,b)=>a[0].localeCompare(b[0]))); }
function resetDraft() {
  draft = new Map((state?.fields||[]).map(f=>[f.key,String(f.value)]));
  reviewedDraft = savedDraft = null;
}
function changesFromDraft() {
  const changes = {};
  for (const f of state?.fields||[]) {
    const raw = draft.get(f.key);
    if (typeof raw!=="string") throw new Error("A draft field is missing.");
    let value = raw;
    if (f.kind==="weight") {
      value = Number(raw);
      if (!raw.trim() || !Number.isFinite(value) || value<0 || value>1)
        throw new Error(f.label + ": enter a number between 0 and 1.");
    } else if (!raw.trim() || raw.length>80) {
      throw new Error(f.label + ": enter 1–80 characters.");
    }
    if (value!==f.value) changes[f.key]=value;
  }
  return changes;
}
function dirty() {
  return (state?.fields||[]).some(f=>draft.get(f.key)!==String(f.value));
}
function currentReview() {
  return !!(state?.pending?.length && state.proposal && reviewedDraft!==null && reviewedDraft===snapshot());
}
function currentSaved() {
  return !!(state?.saved?.verified && savedDraft!==null && savedDraft===snapshot());
}
function updateInspector(f) {
  selectedField=f?.key||null;
  $("inspector-title").textContent=f?.label||"Profile context";
  const target=$("inspector-field");
  target.replaceChildren();
  if (!f) {
    target.append(el("p","Focus an editable field to see its source and meaning."));
    return;
  }
  target.append(el("p","Editable · declared value"),el("p",f.file+" · "+f.path.join("."),"inspector-path"),el("p",f.reason));
  if (!f.kernel_selected) target.append(el("p","Not selected by this kernel. Runtime consumption is not established.","inspector-note"));
}
function updateHero() {
  const value = draft.get("public_name");
  $("hero-name").textContent = value?.trim() || "Unnamed profile";
  $("hero-context").textContent = (dirty()?"Candidate personalization":"Declared source persona")+" · not verified physical identity";
}
function applyView() {
  for (const b of document.querySelectorAll("[data-view]")) b.setAttribute("aria-pressed",String(b.dataset.view===view));
  $("editor-title").textContent=({overview:"Personalize",identity:"Identity",orchestra:"Orchestra",source:"Personalize"})[view];
  $("personalize").hidden=view==="source";
  for (const item of $("fields").querySelectorAll(".field"))
    item.hidden = view==="identity" ? item.dataset.group!=="identity" :
                  view==="orchestra" ? item.dataset.group!=="orchestra" : false;
  $("source-panel").hidden=view!=="source";
}
function updateControls() {
  const changed=dirty(), review=currentReview(), saved=currentSaved();
  $("workspace").setAttribute("aria-busy",String(busy));
  for (const id of ["file","name"]) $(id).disabled=busy;
  $("new").querySelector("button").disabled=busy;
  for (const input of $("fields").querySelectorAll("input")) input.disabled=busy;
  for (const b of $("documents").querySelectorAll("button")) b.disabled=busy || b.dataset.readable!=="true";
  $("propose").disabled=busy||!state?.fields?.length||!changed||saved;
  $("discard").hidden=!changed&&!review;
  $("discard").disabled=busy||(!changed&&!review);
  $("confirm").disabled=busy||!review;
  $("export").disabled=busy||!saved;
  $("review").hidden=!review;
  $("saved").hidden=!saved;
  if(saved) $("root").textContent=state.saved.integrity.payload.computed;
  const badge=$("draft-badge");
  badge.textContent=saved?"VERIFIED CANDIDATE":review?"REVIEW READY":changed?"UNSAVED DRAFT":"BASE";
  badge.className="draft-badge"+(saved?" verified":review?" reviewed":changed?" dirty":"");
  updateHero();
}
function render(next, transition="preserve") {
  const replacement=transition==="replace"||next.base!==state?.base;
  state=checkedState(next);
  if(replacement || transition==="discard") {
    resetDraft();
    if(replacement) {view="overview";selectedField=null;resetSource();}
  }
  $("workspace").hidden=!state.base; $("empty").hidden=!!state.base;
  if(!state.base){updateControls();return;}
  const d=state.diagnostic||{}, root=d.integrity?.payload||{}, structure=d.structure?.payload||{};
  $("status").replaceChildren();
  for(const [label,value,hint,tone] of [
    ["SOURCE INTEGRITY",root.matches?"Match":"Unverified",root.computed||"No computed root",root.matches?"good":"caution"],
    ["CORE STRUCTURE",d.verified?"Verified":"Inspection only",String(structure.modules_count??"—")+" selected modules",d.verified?"good":"caution"],
    ["DOCUMENTS",String(state.documents.length),"Source files in this archive",""],
    ["OPERATIONAL AUTHORITY","Not assessed","No robot activation","caution"]
  ]){
    const item=el("div");item.append(el("small",label),el("strong",value,tone),el("small",hint,"status-detail"));$("status").append(item);
  }
  if(!d.verified)$("status").append(el("pre",[d.integrity?.diagnostic,d.structure?.diagnostic].filter(Boolean).join("\n")||"Core verification did not pass."));
  $("documents").replaceChildren();
  let lastGroup=null;
  for(const name of state.documents){
    const group=name.startsWith("spec/")?name.split("/")[1]:"project";
    if(group!==lastGroup){$("documents").append(el("div",group,"doc-group"));lastGroup=group;}
    const b=el("button",name.replace(/^spec\//,""));b.type="button";
    b.dataset.readable=String(/\.(jsonc|json|txt|md)$/.test(name));
    b.setAttribute("aria-current",String(name===selectedDocument));
    b.addEventListener("click",()=>openDocument(name));
    $("documents").append(b);
  }
  $("fields").replaceChildren();
  for(const f of state.fields){
    const group=f.file.includes("/02_operation/")?"identity":"orchestra";
    const div=el("div",undefined,"field"+(f.kind==="text"?" text-field":""));div.dataset.group=group;
    const caption=el("div",undefined,"field-caption"),label=el("label",f.label);
    label.htmlFor=f.key;
    caption.append(el("div","EDITABLE · "+(group==="identity"?"PERSONA":"SOFT PREFERENCE"),"access-label"),label,el("small",f.reason+(f.kernel_selected?"":" · Not kernel-selected")));
    const input=el("input");input.id=f.key;input.type=f.kind==="weight"?"number":"text";
    input.value=draft.get(f.key)??String(f.value);input.required=true;
    if(f.kind==="weight"){input.min=0;input.max=1;input.step="any";}else input.maxLength=80;
    const control=el("div",undefined,"field-control");control.append(input);
    let meter=null;
    if(f.kind==="weight"){
      meter=el("progress");meter.max=1;meter.value=Math.max(0,Math.min(1,Number(input.value)||0));
      meter.setAttribute("aria-label",f.label+" preference");
      const limits=el("div",undefined,"field-value");limits.append(el("span","0.0"),el("span","1.0"));
      control.append(meter,limits);
    }
    input.addEventListener("focus",()=>updateInspector(f));
    input.addEventListener("input",()=>{
      draft.set(f.key,input.value);
      // A changed form cannot confirm any earlier review.
      reviewedDraft=null;
      if(meter)meter.value=Math.max(0,Math.min(1,Number(input.value)||0));
      updateControls();
    });
    div.append(caption,control);$("fields").append(div);
  }
  if(!state.fields.length)$("fields").append(el("p","No supported editable fields in this document."));
  $("diff").replaceChildren();
  for(const d of state.pending||[]){
    const item=el("div",undefined,"diff");item.append(el("strong",d.label),el("p",d.file+" · "+d.path.join(".")));
    const values=el("div",undefined,"diff-values");values.append(el("del",JSON.stringify(d.before)),document.createTextNode(" → "),el("ins",JSON.stringify(d.after)));
    item.append(values,el("p",d.reason));$("diff").append(item);
  }
  updateInspector(state.fields.find(f=>f.key===selectedField));
  applyView();updateControls();
}
async function perform(fn,success="Ready.") {
  if(busy)return;
  busy=true;updateControls();message("Working…");
  try{await fn();message(success);}
  catch(e){message((e?.message||"Request failed.")+(state?.base&&dirty()?" Draft kept; you can retry.":""),true);}
  finally{busy=false;updateControls();}
}
function resetSource(){
  documentEpoch++;selectedDocument=null;
  $("document-title").textContent="Source viewer";$("source").textContent="Select a document to view its original source.";
}
async function openDocument(name){
  if(busy||!state?.base)return;
  const base=state.base, epoch=++documentEpoch;
  selectedDocument=name;view="source";applyView();
  for(const b of $("documents").querySelectorAll("button"))b.setAttribute("aria-current",String(b.textContent===name.replace(/^spec\//,"")));
  $("document-title").textContent=name;$("source").textContent="Loading source…";
  try{
    const result=await request("/api/document",{base,name});
    if(state?.base===base&&epoch===documentEpoch){$("source").textContent=result.text;}
  }catch(e){if(epoch===documentEpoch){$("source").textContent="Source unavailable.";message(e.message,true);}}
}
$("navigation").addEventListener("click",e=>{
  const button=e.target.closest("[data-view]");
  if(button){view=button.dataset.view;applyView();}
});
$("file").addEventListener("change",()=>{
  const file=$("file").files[0];$("file").value="";
  if(file)perform(async()=>{
    if(file.size>uploadLimit)throw new Error(hosted?"Preview archive exceeds 3 MB.":"Archive exceeds 8 MiB.");
    render(await request("/api/import",file,true),"replace");
  },"Document opened.");
});
$("new").addEventListener("submit",e=>{
  e.preventDefault();perform(async()=>render(await request("/api/new",{name:$("name").value}),"replace"),"Reference created.");
});
$("edit").addEventListener("submit",e=>{
  e.preventDefault();
  perform(async()=>{
    const changes=changesFromDraft();
    if(!Object.keys(changes).length)throw new Error("No changed values to review.");
    // Refuse the previous review while a new review is being requested.
    reviewedDraft=null;
    const next=checkedState(await request("/api/propose",{base:state.base,changes}),true);
    if(!Array.isArray(next.pending)||!next.pending.length||typeof next.proposal!=="string")
      throw new Error("No review proposal returned.");
    reviewedDraft=snapshot();savedDraft=null;render(next);
  },"Review ready. Your draft is retained.");
});
$("discard").addEventListener("click",()=>perform(async()=>{
  const next=checkedState(await request("/api/discard",{base:state.base}),true);
  render(next,"discard");
},"Draft discarded. Original values restored."));
$("confirm").addEventListener("click",()=>perform(async()=>{
  if(!currentReview())throw new Error("Review the current draft first.");
  const next=checkedState(await request("/api/confirm",{base:state.base,proposal:state.proposal}),true);
  if(next.saved?.verified!==true)throw new Error("No verified revision returned.");
  savedDraft=snapshot();reviewedDraft=null;render(next);
},"Revision verified. Download the candidate."));
$("export").addEventListener("click",()=>perform(async()=>{
  if(!currentSaved())throw new Error("Verify the current draft before exporting.");
  const blob=await request("/api/export",{base:state.base}),url=URL.createObjectURL(blob),a=el("a");
  a.href=url;a.download="profile-revision.rgd";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
},"Verified revision downloaded."));
perform(async()=>render(await request("/api/state"),"replace"),"Workspace ready.");
