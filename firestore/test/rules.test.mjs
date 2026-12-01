// Firestore security-rule tests — run with `npm test` (starts the emulator).
import { readFileSync } from "node:fs";
import { after, before, beforeEach, describe, test } from "node:test";
import { assertFails, assertSucceeds, initializeTestEnvironment } from "@firebase/rules-unit-testing";
import { addDoc, collection, doc, getDoc, setDoc, updateDoc, deleteDoc } from "firebase/firestore";

const SITE = "site_res01";
let env;
const mfa = { firebase: { sign_in_provider: "password", sign_in_second_factor: "totp" } };
const as = (uid, claims = {}) => env.authenticatedContext(uid, claims).firestore();

before(async () => {
  env = await initializeTestEnvironment({
    projectId: "demo-smartlock",
    firestore: { rules: readFileSync(new URL("../firestore.rules", import.meta.url), "utf8"), host: "127.0.0.1", port: 8080 },
  });
});
after(async () => env.cleanup());
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async (ctx) => {
    const db = ctx.firestore();
    await setDoc(doc(db, "memberships/admin1"), { [SITE]: "admin" });
    await setDoc(doc(db, "memberships/res1"), { [SITE]: "resident" });
    await setDoc(doc(db, "memberships/res2"), { [SITE]: "resident" });
    await setDoc(doc(db, `sites/${SITE}`), { name: "Residence 01" });
    await setDoc(doc(db, `sites/${SITE}/events/e1`), { userRef: "u_res1", result: "granted" });
    await setDoc(doc(db, `sites/${SITE}/events/e2`), { userRef: "u_res2", result: "granted" });
    await setDoc(doc(db, `sites/${SITE}/alerts/a1`), { risk: 95, status: "open" });
    await setDoc(doc(db, `sites/${SITE}/daily/2026-11-30`), { granted: 9 });
    await setDoc(doc(db, `sites/${SITE}/credentials/c1`), { type: "card" });
    await setDoc(doc(db, `sites/${SITE}/models/iforest`), { json: "{}" });
    await setDoc(doc(db, "community/p1"), { helpful: 3 });
  });
});

describe("events (append-only audit trail)", () => {
  test("admin reads any event", () => assertSucceeds(getDoc(doc(as("admin1"), `sites/${SITE}/events/e2`))));
  test("resident reads own event", () => assertSucceeds(getDoc(doc(as("res1", { uref: "u_res1" }), `sites/${SITE}/events/e1`))));
  test("resident cannot read another resident's event", () =>
    assertFails(getDoc(doc(as("res1", { uref: "u_res1" }), `sites/${SITE}/events/e2`))));
  test("stranger cannot read events", () => assertFails(getDoc(doc(as("x"), `sites/${SITE}/events/e1`))));
  test("unauthenticated cannot read events", () =>
    assertFails(getDoc(doc(env.unauthenticatedContext().firestore(), `sites/${SITE}/events/e1`))));
  test("nobody can create an event from a client", () =>
    assertFails(setDoc(doc(as("admin1", mfa), `sites/${SITE}/events/e9`), { result: "granted" })));
  test("admin cannot edit an event", () => assertFails(updateDoc(doc(as("admin1", mfa), `sites/${SITE}/events/e1`), { result: "denied" })));
  test("admin cannot delete an event", () => assertFails(deleteDoc(doc(as("admin1", mfa), `sites/${SITE}/events/e1`))));
});

describe("alerts (feedback buttons)", () => {
  test("resident can label an alert as theirs", () =>
    assertSucceeds(updateDoc(doc(as("res1"), `sites/${SITE}/alerts/a1`), { feedback: "this_was_me", feedbackBy: "res1", status: "resolved" })));
  test("feedback must be attributed to the caller", () =>
    assertFails(updateDoc(doc(as("res1"), `sites/${SITE}/alerts/a1`), { feedback: "this_was_me", feedbackBy: "res2" })));
  test("risk score cannot be edited", () =>
    assertFails(updateDoc(doc(as("admin1", mfa), `sites/${SITE}/alerts/a1`), { risk: 0, feedbackBy: "admin1" })));
  test("stranger cannot read alerts", () => assertFails(getDoc(doc(as("x"), `sites/${SITE}/alerts/a1`))));
});

describe("commands (remote unlock)", () => {
  const cmd = (uid, extra = {}) => ({ action: "unlock", deviceId: "lock_front_01", issuedBy: uid, status: "pending", ...extra });
  test("admin with MFA can request unlock", () =>
    assertSucceeds(addDoc(collection(as("admin1", mfa), `sites/${SITE}/commands`), cmd("admin1"))));
  test("admin without MFA cannot", () => assertFails(addDoc(collection(as("admin1"), `sites/${SITE}/commands`), cmd("admin1"))));
  test("resident cannot", () => assertFails(addDoc(collection(as("res1", mfa), `sites/${SITE}/commands`), cmd("res1"))));
  test("unknown action rejected", () =>
    assertFails(addDoc(collection(as("admin1", mfa), `sites/${SITE}/commands`), cmd("admin1", { action: "open_all_doors" }))));
  test("cannot pre-approve own command", () =>
    assertFails(addDoc(collection(as("admin1", mfa), `sites/${SITE}/commands`), cmd("admin1", { status: "approved" }))));
  test("cannot issue on behalf of another user", () =>
    assertFails(addDoc(collection(as("admin1", mfa), `sites/${SITE}/commands`), cmd("res1"))));
});

describe("credentials, models, aggregates, community", () => {
  test("admin with MFA manages credentials", () => assertSucceeds(getDoc(doc(as("admin1", mfa), `sites/${SITE}/credentials/c1`))));
  test("admin without MFA cannot read credentials", () => assertFails(getDoc(doc(as("admin1"), `sites/${SITE}/credentials/c1`))));
  test("resident cannot read credentials", () => assertFails(getDoc(doc(as("res1", mfa), `sites/${SITE}/credentials/c1`))));
  test("model documents are server-only", () => assertFails(getDoc(doc(as("admin1", mfa), `sites/${SITE}/models/iforest`))));
  test("members read daily aggregates", () => assertSucceeds(getDoc(doc(as("res1"), `sites/${SITE}/daily/2026-11-30`))));
  test("residents cannot write the site profile", () => assertFails(updateDoc(doc(as("res1", mfa), `sites/${SITE}`), { name: "x" })));
  test("signed-in user can upvote a community post by one", () =>
    assertSucceeds(updateDoc(doc(as("x"), "community/p1"), { helpful: 4 })));
  test("cannot inflate votes", () => assertFails(updateDoc(doc(as("x"), "community/p1"), { helpful: 100 })));
  test("cannot edit community text", () => assertFails(updateDoc(doc(as("x"), "community/p1"), { signalType: "fake" })));
  test("membership documents cannot be self-escalated", () => assertFails(setDoc(doc(as("res1"), "memberships/res1"), { [SITE]: "admin" })));
});
