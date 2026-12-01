// Drives HiveMQ's public WebSocket client in Chrome, subscribes to the lock topic,
// runs the virtual lock, and screenshots the received messages.
const puppeteer = require("puppeteer-core");
const { spawn } = require("child_process");
const OUT = process.argv[2] || "hivemq_capture.png";
(async () => {
  const b = await puppeteer.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    headless: "new", defaultViewport: { width: 1440, height: 1500, deviceScaleFactor: 2 } });
  const p = await b.newPage();
  await p.goto("https://www.hivemq.com/demos/websocket-client/", { waitUntil: "networkidle2", timeout: 60000 });
  await p.evaluate(() => document.querySelectorAll("#onetrust-banner-sdk, .cookie, [id*=cookie]").forEach(e => e.remove()));
  await p.click("#connectButton");
  for (let i = 0; i < 30; i++) {
    await new Promise(r => setTimeout(r, 1000));
    const st = await p.evaluate(() => { const e = document.querySelector("#connectionStatus, .connectionStatus, #connectionStatusText"); return (e ? e.textContent : "") + "|" + !!document.querySelector("#addSubButton").offsetParent; });
    if (i % 5 === 0) console.log("status", st);
    if (st.endsWith("true")) break;
  }
  await p.screenshot({ path: "debug_after_connect.png" });
  await p.click("#addSubButton");
  await p.waitForSelector("#subscribeTopic", { visible: true });
  await p.$eval("#subscribeTopic", e => e.value = "");
  await p.type("#subscribeTopic", "home/site_res01/lock/#");
  await p.select("#QoSInput", "1");
  await p.click("#subscribeButton");
  await new Promise(r => setTimeout(r, 2000));
  console.log("subscribed; running simulator…");
  await new Promise((res) => { const c = spawn("node", ["virtual_lock.mjs", "night"], { env: { ...process.env, NO_FIRESTORE: "1" }, stdio: "inherit" }); c.on("exit", res); });
  await new Promise(r => setTimeout(r, 2500));
  const n = await p.evaluate(() => document.body.innerText.split("home/site_res01/lock").length - 1);
  console.log("messages with our topic on page:", n);
  await p.evaluate(() => { const h = [...document.querySelectorAll("*")].find(e => e.textContent.trim() === "Messages" && e.children.length === 0); h && h.scrollIntoView(); window.scrollBy(0, -380); });
  await new Promise(r => setTimeout(r, 800));
  await p.screenshot({ path: OUT });
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
