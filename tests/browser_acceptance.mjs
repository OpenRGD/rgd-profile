// Real browser against the installed Profile entry point and pinned Core.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {createRequire} from "node:module";
import {access} from "node:fs/promises";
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

  await page.locator("#public_name").fill("Profile Browser Research");
  await page.locator("#divergent_thinking_weight_float").fill("0.65");
  await page.locator("#propose").click();
  await page.locator("#review").waitFor({state:"visible"});
  const diff = await page.locator("#diff").innerText();
  assert.match(diff,/Profile Browser Research/);
  assert.match(diff,/0\.65/);
  await page.locator("#confirm").click();
  await page.locator("#saved").waitFor({state:"visible"});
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
  await page.getByRole("button",{name:"02_operation/social_identity.jsonc",exact:true}).click();
  await page.waitForFunction(() => document.querySelector("#source")?.textContent.includes("Profile Browser Research"));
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
  console.log("Source root:",revision);
} finally {
  if (browser) await browser.close();
  server.kill("SIGTERM");
}
