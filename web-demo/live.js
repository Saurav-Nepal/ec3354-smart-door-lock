// Live mode for the dashboard: binds the event stream to Cloud Firestore with a real-time listener.
// Used by index.html when opened as ?live=1 after signing in (Firebase Auth); otherwise the page renders
// the bundled demonstration snapshot in data.js.
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-app.js";
import { getAuth, onAuthStateChanged } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js";
import { collection, getFirestore, limit, onSnapshot, orderBy, query } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-firestore.js";

export function startLive(firebaseConfig, siteId, onEvents, onAlerts) {
  const app = initializeApp(firebaseConfig);
  const db = getFirestore(app);
  onAuthStateChanged(getAuth(app), (user) => {
    if (!user) return;
    // newest 20 events, pushed over a WebSocket as soon as the bridge writes them
    onSnapshot(query(collection(db, `sites/${siteId}/events`), orderBy("deviceTime", "desc"), limit(20)),
      (snap) => onEvents(snap.docs.map((d) => ({ id: d.id, ...d.data() }))));
    onSnapshot(query(collection(db, `sites/${siteId}/alerts`), orderBy("risk", "desc"), limit(10)),
      (snap) => onAlerts(snap.docs.map((d) => d.data()).filter((a) => a.status === "open")));
  });
}
