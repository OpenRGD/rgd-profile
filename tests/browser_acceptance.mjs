// Real browser against the installed Profile entry point and pinned Core.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {createRequire} from "node:module";
import {access, rename, readFile, writeFile} from "node:fs/promises";
import {createHash} from "node:crypto";
import path from "node:path";

const {chromium} = createRequire(import.meta.url)(process.env.PROFILE_PLAYWRIGHT_MODULE);
const destination = process.env.PROFILE_EXPORTED_RGD;
assert(destination && path.isAbsolute(destination), "Explicit export destination required");

const previewMode = process.env.PROFILE_BROWSER_MODE === "preview";
const server = previewMode
  ? spawn("python", ["tests/serve_preview.py"], {stdio:["ignore","pipe","pipe"]})
  : spawn("rgd-profile", ["--no-browser"], {stdio:["ignore","pipe","pipe"]});
let browser;
let stderr = "";
server.stderr.on("data", chunk => {stderr += chunk.toString();});
try {
  const localUrl = await new Promise((resolve,reject) => {
    let output = "";
    const timer = setTimeout(() => reject(new Error("Local Profile did not start")), 30000);
    server.once("error", err => {clearTimeout(timer);reject(err);});
    server.once("exit", code => {clearTimeout(timer);reject(new Error("Profile exited: "+code+" "+stderr.slice(-1000)));});
    server.stdout.on("data", chunk => {
      output += chunk.toString();
      const match = output.match(previewMode ? /http:\/\/127\.0\.0\.1:\d+\// : /http:\/\/127\.0\.0\.1:\d+\/#[A-Za-z0-9_-]+/);
      if (match) {clearTimeout(timer);resolve(match[0]);}
    });
  });
  browser = await chromium.launch({headless:true});
  const page = await browser.newPage({acceptDownloads:true});
  page.setDefaultTimeout(90000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto(localUrl);
  await page.locator("#name").fill("profile-browser-reference");
  await page.getByRole("button", {name:"Create from Core"}).click();
  await page.locator("#public_name").waitFor({state:"visible"});
  // The actual guided interview is available without a provider.
  await page.locator('#navigation [data-view="assistant"]').click();
  await page.locator("#assistant-guide").click();
  await page.locator("#assistant-question").waitFor({state:"visible"});
  await page.locator("#assistant-answer").fill("Guided Research");
  await page.locator("#assistant-next").click();
  await page.waitForFunction(()=>document.querySelector("#assistant-step")?.textContent.includes("MISSION"));
  assert.match(await page.locator("#assistant-transcript").innerText(),/Guided Research/);
  assert.match(await page.locator("#assistant-transcript").innerText(),/What public name/);
  await page.locator("#assistant-skip").click();
  await page.waitForFunction(()=>document.querySelector("#assistant-step")?.textContent.includes("COMMUNICATION"));
  await page.locator("#assistant-skip").click();
  await page.waitForFunction(()=>document.querySelector("#assistant-step")?.textContent.includes("ORCHESTRA"));
  await page.locator("#assistant-skip").click();
  await page.locator("#assistant-result").waitFor({state:"visible"});
  await page.locator("#assistant-suggestions input").first().check();
  await page.locator("#assistant-apply").click();
  assert.equal(await page.locator("#public_name").inputValue(),"Guided Research");
  assert.equal(await page.locator("#review").isHidden(),true);
  await page.locator("#discard").click();
  await page.waitForFunction(()=>document.querySelector("#public_name")?.value!=="Guided Research");
  // Preset is only a comparison, then applies selected soft values to the draft.
  await page.locator('#navigation [data-view="templates"]').click();
  await page.locator('[data-preset="research"]').click();
  await page.locator("#template-result").waitFor({state:"visible"});
  assert.match(await page.locator("#template-origin").innerText(),/Research/);
  assert.equal(await page.locator("#template-suggestions input:checked").count(),0);
  await page.locator("#template-suggestions input").first().check();
  await page.locator("#template-apply").click();
  assert.equal(await page.locator("#review").isHidden(),true);
  await page.locator("#discard").click();
  await page.waitForFunction(()=>document.querySelector("#draft-badge")?.textContent==="BASE");
  const original = await page.locator("#public_name").inputValue();
  const originalRoot = await page.locator("#status").innerText();
  assert.match(originalRoot,/Verified/);
  await page.locator("#public_name").fill("Discard this change");
  await page.locator("#propose").click();
  await page.locator("#review").waitFor({state:"visible"});
  assert.match(await page.locator("#diff").innerText(),/Discard this change/);
  await page.locator("#discard").click();
  await page.locator("#review").waitFor({state:"hidden"});
  assert.equal(await page.locator("#public_name").inputValue(), original);

  // Reproduce the reported UI reset: failed review, successful review, edit
  // after review, failed confirmation, retry. The same test exercises both modes.
  const endpoint = previewMode ? "**/api/preview" : "**/api/propose";
  const confirmationEndpoint = previewMode ? "**/api/preview" : "**/api/confirm";
  async function failOnce(pattern, op, status) {
    let count=0;
    const handler=async route=>{
      const isOperation=!previewMode||route.request().postDataJSON().op===op;
      if(isOperation&&count===0){
        count++;
        await route.fulfill({status,contentType:"application/json",body:JSON.stringify({error:"Injected "+op+" failure"})});
      }else await route.fallback();
    };
    await page.route(pattern,handler);
    return async()=>{await page.unroute(pattern,handler);assert.equal(count,1);};
  }
  await page.locator("#public_name").fill("Profile Browser Research");
  await page.locator("#divergent_thinking_weight_float").fill("0.65");
  let removeFailure=await failOnce(endpoint,"propose",400);
  await page.locator("#propose").click();
  await page.locator("#message.error").waitFor({state:"visible"});
  assert.match(await page.locator("#message").innerText(),/Draft kept/);
  assert.equal(await page.locator("#public_name").inputValue(),"Profile Browser Research");
  assert.equal(await page.locator("#divergent_thinking_weight_float").inputValue(),"0.65");
  assert.equal(await page.locator("#review").isHidden(),true);
  await removeFailure();
  await page.locator("#propose").click();
  await page.locator("#review").waitFor({state:"visible"});
  let diff=await page.locator("#diff").innerText();
  assert.match(diff,/Profile Browser Research/);
  assert.match(diff,/0\.65/);
  assert.equal(await page.locator("#public_name").inputValue(),"Profile Browser Research");
  assert.equal(await page.locator("#divergent_thinking_weight_float").inputValue(),"0.65");

  // Expand across domains without losing the original draft.
  await page.locator('#navigation [data-view="communication"]').click();
  await page.locator("#language_default").fill("IT_IT");
  await page.locator("#max_wpm_speed").fill("150");
  assert.equal(await page.locator("#review").isHidden(),true);
  await page.locator('#navigation [data-view="mission"]').click();
  await page.locator("#aspiration_description_0").fill("Advance verified robotics research.");
  await page.locator('#navigation [data-view="body"]').click();
  assert.match(await page.locator("#protected-fields").innerText(),/Calibration profile/);
  assert.equal(await page.locator("#fields input:visible").count(),0);
  await page.locator('#navigation [data-view="constraints"]').click();
  assert.match(await page.locator("#protected-fields").innerText(),/Hard invariant/);
  // Switching sections must not reset or stale the reviewed values.
  await page.getByRole("button",{name:"Orchestra",exact:false}).first().click();
  assert.equal(await page.locator("#divergent_thinking_weight_float").inputValue(),"0.65");
  await page.getByRole("button",{name:"Identity",exact:false}).first().click();
  assert.equal(await page.locator("#public_name").inputValue(),"Profile Browser Research");
  await page.locator("#public_name").fill("Stale proposal guard");
  await page.locator("#review").waitFor({state:"hidden"});
  assert.equal(await page.locator("#confirm").isDisabled(),true);
  await page.locator("#public_name").fill("Profile Browser Research");
  await page.getByRole("button",{name:"Overview",exact:false}).first().click();
  assert.equal(await page.locator("#divergent_thinking_weight_float").inputValue(),"0.65");
  await page.locator("#propose").click();
  await page.locator("#review").waitFor({state:"visible"});
  diff=await page.locator("#diff").innerText();
  assert.match(diff,/Advance verified robotics research/);
  assert.match(diff,/IT_IT/);

  removeFailure=await failOnce(confirmationEndpoint,"confirm",503);
  await page.locator("#confirm").click();
  await page.locator("#message.error").waitFor({state:"visible"});
  assert.match(await page.locator("#message").innerText(),/Draft kept/);
  assert.equal(await page.locator("#public_name").inputValue(),"Profile Browser Research");
  assert.equal(await page.locator("#divergent_thinking_weight_float").inputValue(),"0.65");
  assert.equal(await page.locator("#saved").isHidden(),true);
  await removeFailure();
  await page.locator("#confirm").click();
  await page.locator("#saved").waitFor({state:"visible"});
  assert.equal(await page.locator("#public_name").inputValue(),"Profile Browser Research");
  assert.equal(await page.locator("#divergent_thinking_weight_float").inputValue(),"0.65");
  const revision = await page.locator("#root").innerText();
  assert.match(revision,/^sha256:[a-f0-9]{64}$/);
  assert(!originalRoot.includes(revision), "New source root must differ");
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.locator("#export").click()
  ]);
  assert.equal(download.suggestedFilename(), "profile-revision.rgd");
  await download.saveAs(destination);
  await access(destination);

  // The actual downloaded portable document is the next input.
  await page.locator("#file").setInputFiles(destination);
  await page.waitForFunction(root =>
    document.querySelector("#public_name")?.value === "Profile Browser Research" &&
    document.querySelector("#status")?.textContent.includes(root) &&
    document.querySelector("#saved")?.hidden === true, revision);
  assert.equal(await page.locator("#divergent_thinking_weight_float").inputValue(),"0.65");
  await page.locator('#navigation [data-view="communication"]').click();
  assert.equal(await page.locator("#language_default").inputValue(),"IT_IT");
  assert.equal(await page.locator("#max_wpm_speed").inputValue(),"150");
  await page.locator('#navigation [data-view="mission"]').click();
  assert.equal(await page.locator("#aspiration_description_0").inputValue(),"Advance verified robotics research.");
  await page.getByRole("button",{name:"02_operation/social_identity.jsonc",exact:true}).click();
  await page.waitForFunction(() => document.querySelector("#source")?.textContent.includes("Profile Browser Research"));
  // Reuse the actual first download as donor for a distinct target profile.
  await page.locator("#name").fill("profile-template-target");
  await page.getByRole("button",{name:"Create from Core"}).click();
  await page.waitForFunction(()=>document.querySelector("#public_name")?.value!=="Profile Browser Research" &&
    document.querySelector("#draft-badge")?.textContent==="BASE");
  await page.locator("#public_name").fill("Template Target");
  await page.locator('#navigation [data-view="templates"]').click();
  await page.locator("#template-donor").setInputFiles(destination);
  await page.locator("#template-compare").click();
  await page.locator("#template-result").waitFor({state:"visible"});
  assert.match(await page.locator("#template-origin").innerText(),/Imported verified RGD/);
  assert.equal(await page.locator("#template-source-root").innerText(),revision);
  assert(!((await page.locator("#template-suggestions").innerText()).includes("Public name")));
  const language=page.locator("#template-suggestions label").filter({hasText:"Language"});
  await language.locator("input").check();
  const creativity=page.locator("#template-suggestions label").filter({hasText:"Creativity"});
  await creativity.locator("input").check();
  await page.locator("#template-apply").click();
  assert.equal(await page.locator("#public_name").inputValue(),"Template Target");
  assert.equal(await page.locator("#divergent_thinking_weight_float").inputValue(),"0.65");
  await page.locator('#navigation [data-view="communication"]').click();
  assert.equal(await page.locator("#language_default").inputValue(),"IT_IT");
  assert.notEqual(await page.locator("#max_wpm_speed").inputValue(),"150");
  await page.locator("#propose").click();
  await page.locator("#review").waitFor({state:"visible"});
  await page.locator("#confirm").click();
  await page.locator("#saved").waitFor({state:"visible"});
  const templateRoot=await page.locator("#root").innerText();
  assert.notEqual(templateRoot,revision);
  const [templateDownload]=await Promise.all([
    page.waitForEvent("download"),page.locator("#export").click()
  ]);
  await templateDownload.saveAs(destination+".template.rgd");
  await rename(destination+".template.rgd",destination);
  await page.locator("#file").setInputFiles(destination);
  await page.waitForFunction(root=>document.querySelector("#public_name")?.value==="Template Target" &&
    document.querySelector("#status")?.textContent.includes(root) &&
    document.querySelector("#saved")?.hidden===true,templateRoot);
  console.log("PASS actual RGD donor reuse with selective transfer and verified target export");
  await page.setViewportSize({width:390,height:844});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth <= window.innerWidth+1),"Mobile shell overflows");
  await page.getByRole("button",{name:"Overview",exact:false}).first().click();
  assert.equal(await page.locator("#public_name").inputValue(),"Template Target");
  await page.setViewportSize({width:1280,height:800});
  if (previewMode) {
    // A separate browser context starts empty; reloading loses tab-only state.
    const other = await browser.newPage();
    await other.goto(localUrl);
    await other.locator("#empty").waitFor({state:"visible"});
    assert.equal(await other.locator("#workspace").isHidden(), true);
    await other.close();
    await page.reload();
    await page.locator("#empty").waitFor({state:"visible"});
    assert.equal(await page.locator("#workspace").isHidden(), true);
  }
  assert.deepEqual(errors,[]);
  console.log("PASS installed Profile + real Core + Chromium: create, discard, edit, verify, export, reimport");
  console.log("PASS draft preservation on review/confirm failure and success; stale review refused by UI; section continuity and mobile shell");
  // Test-only handoff receipt: keep exact transport bytes and independently
  // observed verified source root separate. No runtime owner/activation claim.
  await writeFile(destination+".receipt.json",JSON.stringify({
    source_root:templateRoot,
    archive_sha256:"sha256:"+createHash("sha256").update(await readFile(destination)).digest("hex")
  })+"\n");
  console.log("Source root:",templateRoot);
} finally {
  if (browser) await browser.close();
  if(server.exitCode===null&&server.signalCode===null){
    const exited=new Promise(resolve=>server.once("exit",resolve));
    server.kill("SIGTERM");
    await exited;
  }
}
