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
  if (op === "template") {
    if (!result.template || !Array.isArray(result.template.suggestions)) throw new Error("Invalid template response.");
    return result;
  }
  if (op === "assist") {
    if (!result.assistant || typeof result.assistant.complete !== "boolean") throw new Error("Invalid assistant response.");
    return result;
  }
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
    if (f.kind==="weight" || f.kind==="integer") {
      value = Number(raw);
      if (!raw.trim() || !Number.isFinite(value) || value<f.minimum || value>f.maximum ||
          (f.kind==="integer"&&!Number.isInteger(value)))
        throw new Error(f.label + ": enter " + (f.kind==="integer"?"a whole number":"a number") + " between " + f.minimum + " and " + f.maximum + ".");
    } else if (!raw.trim() || Array.from(raw).length>f.max_length) {
      throw new Error(f.label + ": enter 1–"+f.max_length+" characters.");
    } else if (f.kind==="language" && !/^[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8}){0,3}$/.test(raw)) {
      throw new Error("Language: enter a language tag such as EN_US or it-IT.");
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
  target.append(el("p",f.owner==="calibration"?"Calibration owner":f.owner==="read_only"?"Protected · read only":"Editable · declared value"),el("p",f.file+" · "+f.path.join("."),"inspector-path"),el("p",f.reason));
  if (f.context) target.append(el("p",f.context,"inspector-path"));
  if (f.kernel_selected===false) target.append(el("p","Not selected by this kernel. Runtime consumption is not established.","inspector-note"));
}
function updateHero() {
  const value = draft.get("public_name");
  $("hero-name").textContent = value?.trim() || "Unnamed profile";
  $("hero-context").textContent = (dirty()?"Candidate personalization":"Declared source persona")+" · not verified physical identity";
}
const DOMAINS = {identity:"Identity",communication:"Communication",mission:"Mission & aspirations",orchestra:"Orchestra",body:"Body & calibration",constraints:"Constraints"};
const QUICK = new Set(["public_name","task_success_weight_float","divergent_thinking_weight_float"]);
function applyView() {
  for (const b of document.querySelectorAll("#navigation [data-view]")) b.setAttribute("aria-pressed",String(b.dataset.view===view));
  $("editor-title").textContent=view==="overview"?"Quick configuration":DOMAINS[view]||"Source";
  $("personalize").hidden=["source","assistant","templates"].includes(view);
  $("assistant-panel").hidden=view!=="assistant";
  $("template-panel").hidden=view!=="templates";
  $("domain-summary").hidden=view!=="overview";
  let visible=0;
  for (const item of $("fields").querySelectorAll(".field")) {
    item.hidden = view==="overview" ? !QUICK.has(item.dataset.key) : item.dataset.group!==view;
    if(!item.hidden)visible++;
  }
  for(const item of $("protected-fields").querySelectorAll(".protected-row")){
    item.hidden=item.dataset.group!==view;
    if(!item.hidden)visible++;
  }
  $("protected-fields").hidden=view==="overview"||!$("protected-fields").querySelector(".protected-row:not([hidden])");
  $("domain-empty").hidden=view==="source"||view==="overview"||visible>0;
  $("source-panel").hidden=view!=="source";
}
function renderDomains(){
  const target=$("domain-summary");target.replaceChildren();
  for(const [key,label] of Object.entries(DOMAINS)){
    const editable=state.fields.filter(f=>f.group===key).length;
    const locked=(state.readonly||[]).filter(f=>f.group===key).length;
    const button=el("button",undefined,"domain-tile");button.type="button";
    button.append(el("strong",label),el("small",editable+" editable · "+locked+" protected"));
    button.addEventListener("click",()=>{view=key;applyView();});
    target.append(button);
  }
  const protectedTarget=$("protected-fields");protectedTarget.replaceChildren();
  for(const f of state.readonly||[]){
    const item=el("div",undefined,"protected-row");item.dataset.group=f.group;
    const label=el("button",f.label,"protected-label");label.type="button";
    label.addEventListener("click",()=>updateInspector(f));
    item.append(el("small",f.owner==="calibration"?"CALIBRATION OWNER":"READ ONLY","protected-tag"),
      label,el("div",String(f.value),"protected-value"),el("small",f.reason));
    protectedTarget.append(item);
  }
}
function updateControls() {
  const changed=dirty(), review=currentReview(), saved=currentSaved();
  $("workspace").setAttribute("aria-busy",String(busy));
  for (const id of ["file","name"]) $(id).disabled=busy;
  $("new").querySelector("button").disabled=busy;
  for (const input of $("fields").querySelectorAll("input,textarea")) input.disabled=busy;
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
  assistantControls();
  templateControls();
}
function render(next, transition="preserve") {
  const replacement=transition==="replace"||next.base!==state?.base;
  state=checkedState(next);
  if(replacement || transition==="discard") {
    resetDraft();
    resetTemplate();
    if(replacement) {view="overview";selectedField=null;resetSource();resetAssistant();}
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
    const group=f.group;
    const div=el("div",undefined,"field"+(["text","language","longtext"].includes(f.kind)?" text-field":""));div.dataset.group=group;div.dataset.key=f.key;
    const caption=el("div",undefined,"field-caption"),label=el("label",f.label);
    label.htmlFor=f.key;
    caption.append(el("div","EDITABLE · "+DOMAINS[group].toUpperCase(),"access-label"),label,el("small",f.reason+(f.kernel_selected?"":" · Not kernel-selected")));
    if(f.context)caption.append(el("small",f.context,"field-context"));
    const input=el(f.kind==="longtext"?"textarea":"input");input.id=f.key;
    if(f.kind==="longtext"){input.rows=4;input.maxLength=f.max_length;}
    else {
      input.type=["weight","integer"].includes(f.kind)?"number":"text";
      if(["weight","integer"].includes(f.kind)){input.min=f.minimum;input.max=f.maximum;input.step=f.kind==="integer"?"1":"any";}else input.maxLength=f.max_length;
    }
    input.value=draft.get(f.key)??String(f.value);input.required=true;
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
  if(!state.fields.length && !(state.readonly||[]).length)$("fields").append(el("p","No supported editable fields in this document."));
  renderDomains();
  renderTemplateCatalog();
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
// Interview memory belongs only to the current document and draft.
let interviewState=null, assistantResult=null, assistantSnapshot=null;
function resetAssistant(){
  interviewState=null;assistantResult=null;assistantSnapshot=null;
  $("assistant-story").value="";$("assistant-consent").checked=false;
  $("assistant-start").hidden=false;$("assistant-question").hidden=true;
  $("assistant-result").hidden=true;$("assistant-reset").hidden=true;
  $("assistant-cautions").replaceChildren();$("assistant-suggestions").replaceChildren();
  $("assistant-transcript").replaceChildren();$("assistant-transcript").hidden=true;
}
function assistantControls(){
  const available=state?.assistant_ai_available===true;
  const model=state?.assistant_ai_model||"GPT-5.4 mini";
  $("assistant-provider").textContent=available?model+" · AI Gateway · up to three follow-ups · explicit opt-in.":model+" · AI pilot pending admission. Guided mode works without external inference.";
  $("assistant-consent-row").hidden=!available;
  $("assistant-ai").disabled=busy||!state?.fields?.length||!available||!$("assistant-consent").checked||!$("assistant-story").value.trim();
  $("assistant-guide").disabled=busy||!state?.fields?.length;
  for(const id of ["assistant-next","assistant-skip","assistant-reset"])$(id).disabled=busy;
  $("assistant-apply").disabled=busy||!assistantResult?.complete||assistantSnapshot!==snapshot()||
    !$("assistant-suggestions").querySelector("input:checked");
  for(const input of $("assistant-panel").querySelectorAll("input,textarea,select")) input.disabled=busy;
}
function showAssistant(result){
  assistantResult=result;
  const transcript=$("assistant-transcript");
  transcript.replaceChildren();
  if(interviewState.mode==="ai") {
    const story=el("div",undefined,"assistant-turn user-turn");
    story.append(el("small","YOUR STORY"),el("p",interviewState.story));transcript.append(story);
  }
  for(const entry of interviewState.answers){
    const row=el("div",undefined,"assistant-turn");
    row.append(el("small",entry.topic.toUpperCase()),el("strong",entry.question),el("p",entry.answer||"Skipped · existing value retained unless requested elsewhere"));
    transcript.append(row);
  }
  transcript.hidden=!transcript.childElementCount;
  $("assistant-start").hidden=true;$("assistant-reset").hidden=false;
  $("assistant-question").hidden=result.complete;$("assistant-result").hidden=!result.complete;
  $("assistant-cautions").replaceChildren();
  if(result.cautions?.length){
    $("assistant-cautions").append(el("h3","Coherence notes"));
    for(const note of result.cautions)$("assistant-cautions").append(el("p",note));
  }
  if(!result.complete){
    const q=result.question;
    const limit=interviewState.mode==="ai"?(state?.assistant_ai_max_followups||3):4;
    $("assistant-step").textContent="QUESTION "+(interviewState.answers.length+1)+" / "+limit+" · "+q.topic.toUpperCase();
    $("assistant-prompt").textContent=q.prompt;$("assistant-context").textContent=q.context||"";
    const control=$("assistant-answer-control");control.replaceChildren();
    const input=el(q.kind==="choice"?"select":"textarea");input.id="assistant-answer";
    if(q.kind==="choice"){
      const blank=el("option","Choose a preference");blank.value="";input.append(blank);
      for(const choice of q.choices){const opt=el("option",choice.label);opt.value=choice.value;input.append(opt);}
    }else{
      input.rows=3;input.maxLength=1200;
      input.placeholder=q.current===undefined?"Your answer":String(q.current);
    }
    input.setAttribute("aria-label","Interview answer");control.append(input);
  }else{
    $("assistant-suggestions").replaceChildren();
    for(const [i,s] of (result.suggestions||[]).entries()){
      const row=el("label",undefined,"assistant-suggestion"),check=el("input");
      check.type="checkbox";check.dataset.index=String(i);check.checked=false;
      check.addEventListener("change",assistantControls);
      const content=el("div");content.append(el("strong",s.label),el("p",JSON.stringify(s.before)+" → "+JSON.stringify(s.value)),el("small",s.reason));
      if(s.basis?.length)content.append(el("small","Based on: "+s.basis.map(ref=>ref==="story"?"your story":ref.replace("answer:","answer · ")).join(", "),"assistant-basis"));
      row.append(check,content);$("assistant-suggestions").append(row);
    }
    if(!result.suggestions?.length)$("assistant-suggestions").append(el("p","No changes suggested. You can continue editing manually."));
  }
  assistantControls();
}
async function turnAssistant(next){
  const res=await request("/api/assist",{base:state.base,interview:next});
  if(!res?.assistant||typeof res.assistant.complete!=="boolean")throw new Error("Invalid assistant response.");
  interviewState=next;showAssistant(res.assistant);
}
function startAssistant(mode){
  perform(async()=>{
    const draftValues=changesFromDraft();
    const start={mode,story:mode==="ai"?$("assistant-story").value:"",answers:[],draft:draftValues,consent:mode==="ai"&&$("assistant-consent").checked};
    assistantSnapshot=snapshot();
    await turnAssistant(start);
  },mode==="ai"?"AI interview ready.":"Guided interview ready.");
}
function answerAssistant(skip){
  perform(async()=>{
    if(!interviewState||!assistantResult?.question||assistantSnapshot!==snapshot())
      throw new Error("The draft changed. Restart the interview.");
    const answer=skip?"":$("assistant-answer").value;
    if(!skip&&!answer.trim())throw new Error("Enter an answer or skip.");
    await turnAssistant({...interviewState,answers:[...interviewState.answers,{topic:assistantResult.question.topic,question:assistantResult.question.prompt,answer}]});
  },"Interview updated.");
}
$("assistant-story").addEventListener("input",assistantControls);
$("assistant-consent").addEventListener("change",assistantControls);
$("assistant-guide").addEventListener("click",()=>startAssistant("guided"));
$("assistant-ai").addEventListener("click",()=>startAssistant("ai"));
$("assistant-next").addEventListener("click",()=>answerAssistant(false));
$("assistant-skip").addEventListener("click",()=>answerAssistant(true));
$("assistant-reset").addEventListener("click",()=>{resetAssistant();assistantControls();});
$("assistant-apply").addEventListener("click",()=>{
  if(busy||!assistantResult?.complete||assistantSnapshot!==snapshot())return message("Draft changed. Restart the interview.",true);
  const selected=[...$("assistant-suggestions").querySelectorAll("input:checked")];
  const suggestions=selected.map(input=>assistantResult.suggestions[Number(input.dataset.index)]);
  if(suggestions.some(s=>!state.fields.some(f=>f.key===s.key)))return message("Unsupported proposal.",true);
  for(const s of suggestions)draft.set(s.key,String(s.value));
  reviewedDraft=null;savedDraft=null;
  resetAssistant();view="overview";render(state);
  message("Selected suggestions added to your draft. Review changes before verification.");
});
// Template comparison is advisory, scoped to this source and exact draft.
let templateResult=null, templateSnapshot=null, donorFile=null;
function resetTemplate(){
  templateResult=null;templateSnapshot=null;donorFile=null;
  $("template-donor").value="";$("template-result").hidden=true;
  $("template-suggestions").replaceChildren();$("template-skipped").replaceChildren();
  $("template-notes").replaceChildren();
}
function renderTemplateCatalog(){
  const target=$("template-presets");target.replaceChildren();
  for(const p of state?.template_presets||[]){
    const button=el("button",undefined,"template-preset");button.type="button";button.dataset.preset=p.id;
    button.append(el("strong",p.label),el("small",p.description),el("span",p.fields_count+" preference fields","eyebrow"));
    button.addEventListener("click",()=>compareTemplate(p.id));target.append(button);
  }
  $("template-limit").textContent=hosted?"Preview: target + donor archives together up to 3 MB. Larger transfers use the local editor.":"Local donor archive limit: 8 MiB.";
}
function templateControls(){
  const ready=!!state?.fields?.length&&!busy;
  for(const button of $("template-presets").querySelectorAll("button"))button.disabled=!ready;
  $("template-donor").disabled=!ready;
  $("template-compare").disabled=!ready||!donorFile;
  const stale=!!templateResult&&templateSnapshot!==snapshot();
  $("template-stale").hidden=!stale;
  $("template-apply").disabled=!ready||!templateResult||stale||!$("template-suggestions").querySelector("input:checked");
  for(const input of $("template-suggestions").querySelectorAll("input"))input.disabled=!ready||stale;
}
function encodedBytes(value){
  return Math.floor(value.length*3/4)-(value.endsWith("==")?2:value.endsWith("=")?1:0);
}
function showTemplate(result){
  templateResult=result;
  $("template-origin").textContent=result.origin.label;
  $("template-source-root").textContent=result.origin.source_root||"Illustrative preset · not a reference profile";
  $("template-summary").textContent=result.suggestions.length+" differences · "+result.unchanged+" unchanged · "+result.skipped.length+" incompatible";
  const list=$("template-suggestions");list.replaceChildren();
  for(const [i,s] of result.suggestions.entries()){
    const row=el("label",undefined,"assistant-suggestion"),check=el("input");
    check.type="checkbox";check.dataset.index=String(i);check.checked=false;
    check.addEventListener("change",templateControls);
    const content=el("div");content.append(el("strong",s.label),el("p",JSON.stringify(s.before)+" → "+JSON.stringify(s.value)),el("small",s.reason));
    if(s.context)content.append(el("small",s.context,"assistant-basis"));
    row.append(check,content);list.append(row);
  }
  if(!result.suggestions.length)list.append(el("p","No compatible differences to apply."));
  const skipped=$("template-skipped");skipped.replaceChildren();
  if(result.skipped.length){
    skipped.append(el("h3","Incompatible fields"));
    for(const s of result.skipped)skipped.append(el("p",s.label+" · "+s.reason));
  }
  const notes=$("template-notes");notes.replaceChildren();
  for(const note of result.notes)notes.append(el("p",note));
  $("template-result").hidden=false;
  templateControls();
}
function compareTemplate(preset=null){
  perform(async()=>{
    // Clear the previous comparison before requesting another one. The
    // target/draft and donor selection remain available on request failure.
    templateResult=null;templateSnapshot=null;$("template-result").hidden=true;
    const values=changesFromDraft(), before=snapshot();
    let payload;
    if(preset!==null)payload={mode:"preset",preset,draft:values};
    else{
      if(!donorFile)throw new Error("Choose a donor RGD archive.");
      if(donorFile.size>uploadLimit)throw new Error("Donor archive exceeds the limit.");
      if(hosted&&encodedBytes(previewArchive)+donorFile.size>uploadLimit)
        throw new Error("Target and donor together exceed 3 MB. Use the local editor.");
      payload={mode:"donor",donor:await fileBase64(donorFile),draft:values};
    }
    const result=await request("/api/template",{base:state.base,template:payload});
    if(!result?.template||!Array.isArray(result.template.suggestions))throw new Error("Invalid template response.");
    templateSnapshot=before;showTemplate(result.template);
  },"Template compared. Select the changes you want to keep.");
}
$("template-donor").addEventListener("change",()=>{
  donorFile=$("template-donor").files[0]||null;
  templateResult=null;templateSnapshot=null;$("template-result").hidden=true;templateControls();
});
$("template-compare").addEventListener("click",()=>compareTemplate());
$("template-apply").addEventListener("click",()=>{
  if(busy||!templateResult||templateSnapshot!==snapshot())return message("Draft changed. Compare again.",true);
  const selected=[...$("template-suggestions").querySelectorAll("input:checked")];
  const suggestions=selected.map(input=>templateResult.suggestions[Number(input.dataset.index)]);
  if(!suggestions.length||suggestions.some(s=>!state.fields.some(f=>f.key===s.key&&f.group!=="identity")))
    return message("Unsupported template selection.",true);
  for(const s of suggestions)draft.set(s.key,String(s.value));
  reviewedDraft=null;savedDraft=null;
  resetTemplate();view="overview";render(state);
  message("Selected template preferences added to draft. Review changes before verification.");
});
perform(async()=>render(await request("/api/state"),"replace"),"Workspace ready.");
