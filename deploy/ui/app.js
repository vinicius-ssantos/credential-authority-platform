"use strict";
// The token travels in the fragment, which the browser never sends; it is kept in memory and removed from the bar.
const token = location.hash.slice(1);
history.replaceState(null, "", "/");
const $ = (id) => document.getElementById(id);
let repositories = {};

async function call(path, body) {
  const response = await fetch(path, {method: "POST", body: JSON.stringify(body || {}),
    headers: {"Content-Type": "application/json", "Authorization": "Bearer " + token}});
  const reply = await response.json();
  if (!response.ok) throw new Error(reply.error);
  return reply;
}

function say(message) {
  $("message").textContent = message;
  $("message").hidden = false;
}

function items(list, rows, empty) {
  list.replaceChildren(...(rows.length ? rows : [empty]).map((row) => {
    const item = document.createElement("li");
    item.textContent = row;
    return item;
  }));
}

function options(select, entries) {
  const chosen = select.value;
  select.replaceChildren(...entries.map(([value, label]) => new Option(label, value)));
  if (entries.some(([value]) => value === chosen)) select.value = chosen;
}

const named = (id) => repositories[id] || "repository " + id;
const when = (seconds) => new Date(seconds * 1000).toLocaleString();

async function refresh() {
  const state = await call("/api/overview");
  repositories = state.repositories;
  $("who").textContent = state.role === "operator" ? "Signed in as operator." : "Signed in as viewer: read only.";
  document.querySelectorAll("button.operator").forEach((b) => { b.disabled = state.role !== "operator"; });
  const now = Date.now() / 1000;
  const status = (t) => t.revoked ? "revoked" : t.expires_at <= now ? "expired" : "active";
  const describe = (t) => `${t.id}: ${status(t)}, ${[...t.repository_ids.map(named), ...(t.secrets || [])].join(", ")}, ` +
    `${t.operations.join(" and ")}, ${t.per_day ? `up to ${t.per_day} requests a day` : `${t.used} of ${t.max_operations} requests`}, until ${when(t.expires_at)}`;
  items($("tasks"), state.tasks.map(describe), "No task yet: nothing is allowed.");
  items($("revoked"), state.tasks.filter((t) => t.revoked).map(describe), "None.");
  items($("denials"), state.events.filter((e) => e.event === "denied").reverse()
    .map((e) => `${when(e.ts)}: ${e.reason} (correlation ${e.correlation})`), "No denial recorded.");
  items($("events"), state.events.slice(-20).reverse()
    .map((e) => [when(e.ts), e.event, e.task, e.state, e.reason].filter(Boolean).join(" ")), "Nothing yet.");
  const repos = Object.entries(repositories).map(([id, name]) => [id, `${name} (ID ${id})`]);
  document.querySelectorAll("select.repository").forEach((s) => options(s, repos));
  document.querySelectorAll("select.task").forEach((s) => options(s, state.tasks.map((t) => [t.id, `${t.id} (${status(t)})`])));
}

function submit(id, action) {
  $(id).addEventListener("submit", async (event) => {
    event.preventDefault();
    say("Working.");
    try {
      const [message, again] = await action();
      if (again) await refresh();
      say(message);
    } catch (error) {
      say("Refused: " + error.message);
    }
  });
}

submit("f-task", async () => {
  const reply = await call("/api/task", {repository_id: Number($("repo").value),
    metadata_only: $("access").value === "metadata", hours: Number($("hours").value),
    requests: Number($("requests").value)});
  return [`Task ${reply.task} created.`, true];
});
submit("f-simulate", async () => {
  const reply = await call("/api/simulate", {task: $("sim-task").value, repository_id: Number($("sim-repo").value),
    operation: $("sim-op").value});
  return [reply.decision === "allow" ? "The policy would allow it." : "The policy would deny it: " + reply.reason, false];
});
submit("f-revoke", async () => {
  const reply = await call("/api/revoke", {task: $("kill").value});
  return [`${reply.revoked} revoked. Its next request is denied.`, true];
});
submit("f-stop", async () => {
  await call("/api/stop");
  return ["Instance stopped. Start it again in the terminal.", false];
});

const reload = () => refresh().catch((error) => say("Refused: " + error.message));
$("refresh").addEventListener("click", () => { $("message").hidden = true; reload(); });

document.querySelectorAll("nav button").forEach((tab) => tab.addEventListener("click", () => {
  document.querySelectorAll("main section").forEach((view) => { view.hidden = view.id !== tab.dataset.view; });
  document.querySelectorAll("nav button").forEach((other) => other === tab
    ? other.setAttribute("aria-current", "page") : other.removeAttribute("aria-current"));
  $("message").hidden = true;
  reload();  // The agent and other operators act meanwhile.
}));

reload();
