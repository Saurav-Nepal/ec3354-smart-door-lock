// Reads documents back from the live Firestore database and renders an evidence page.
const fs=require("fs"),os=require("os");
const T=JSON.parse(fs.readFileSync(os.homedir()+"/.config/configstore/firebase-tools.json")).tokens.access_token;
const P=process.argv[2]||"iot-final-sem", B=`https://firestore.googleapis.com/v1/projects/${P}/databases/(default)/documents`;
const h={Authorization:"Bearer "+T,"x-goog-user-project":P};
(async()=>{
  const counts={};
  for (const c of ["events","alerts","daily","users"]) { let n=0,t=""; do { const r=await (await fetch(`${B}/sites/site_res01/${c}?pageSize=300${t?"&pageToken="+t:""}`,{headers:h})).json(); n+=(r.documents||[]).length; t=r.nextPageToken||""; } while(t); counts[c]=n; }
  const alert=await (await fetch(`${B}/sites/site_res01/alerts/al_9db29ef5`,{headers:h})).json();
  const q=await (await fetch(`${B}/sites/site_res01:runQuery`,{method:"POST",headers:{...h,"Content-Type":"application/json"},body:JSON.stringify({structuredQuery:{from:[{collectionId:"events"}],orderBy:[{field:{fieldPath:"seq"},direction:"DESCENDING"}],limit:7}})})).json();
  const simp=f=>Object.fromEntries(Object.entries(f).map(([k,v])=>[k, v.stringValue??v.integerValue??v.doubleValue??v.booleanValue??v.timestampValue??(v.mapValue?simp(v.mapValue.fields||{}):v.arrayValue?"[…]":null)]));
  const a=simp(alert.fields);
  const rows=q.map(r=>simp(r.document.fields)).map(e=>`<tr><td>${e.seq}</td><td>${e.deviceTime.replace("T"," ").slice(0,19)}</td><td>${e.userRef??"—"}</td><td>${e.method}</td><td>${e.result}</td><td>${(+e.edgeScore).toFixed(2)}</td><td>${e.risk}</td><td class="h">${e.prevHash.slice(0,12)}…</td></tr>`).join("");
  const now=new Date().toISOString().replace("T"," ").slice(0,19)+" UTC";
  const html=`<!doctype html><meta charset="utf-8"><style>
  body{margin:0;background:#fff;font:13px/1.5 Menlo,ui-monospace,monospace;color:#111}
  .w{padding:22px 26px}.t{font:600 17px -apple-system,Segoe UI,sans-serif;margin-bottom:4px}.s{color:#555;margin-bottom:14px;font-family:-apple-system,sans-serif}
  .b{border:1px solid #bbb;border-radius:6px;padding:12px 14px;margin-bottom:14px;background:#f7f7f7}.k{color:#555}
  table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:5px 8px;text-align:left}th{font-family:-apple-system,sans-serif;color:#444}
  .g{display:grid;grid-template-columns:1fr 1.35fr;gap:14px}.h{color:#555}</style><div class="w">
  <div class="t">Cloud Firestore read-back — project ${P} · database (default) · asia-southeast1</div>
  <div class="s">Fetched live through the Firestore REST API (v1) at ${now} · timestamps in UTC</div>
  <div class="b">GET ${B.replace("https://","")}/sites/site_res01/{events|alerts|daily|users}<br>
  <span class="k">→ document counts:</span> events ${counts.events} · alerts ${counts.alerts} · daily ${counts.daily} · users ${counts.users}</div>
  <div class="g"><div class="b"><b>GET …/sites/site_res01/alerts/al_9db29ef5</b><br><br>
  name: ${alert.name.split("/documents/")[1]}<br>risk: ${a.risk}<br>summary: "${a.summary}"<br>status: "${a.status}"<br>method: "${a.method}"<br>
  createdAt: ${a.createdAt}<br>attribution: {<br>${Object.entries(a.attribution).map(([k,v])=>`&nbsp;&nbsp;${k}: ${v}`).join("<br>")}<br>}<br>eventId: "${a.eventId.slice(0,23)}…"<br>
  createTime: ${alert.createTime}<br>updateTime: ${alert.updateTime}</div>
  <div class="b"><b>POST …/sites/site_res01:runQuery</b> &nbsp;<span class="k">events ORDER BY seq DESC LIMIT 7</span><br><br>
  <table><tr><th>seq</th><th>deviceTime (UTC)</th><th>userRef</th><th>method</th><th>result</th><th>edge</th><th>risk</th><th>prevHash</th></tr>${rows}</table></div></div></div>`;
  fs.writeFileSync(__dirname+"/shots/firestore_readback.html",html);
  console.log(counts);
})();
