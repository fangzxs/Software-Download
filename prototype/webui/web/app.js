const state = {
  apps: [],
  categories: [],
  activeCat: "全部",
  query: "",
  picked: new Set(),
  tasks: [],
  timer: null,
};

const $ = (id) => document.getElementById(id);

function bytes(n) {
  if (!n) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024;
    i += 1;
  }
  return `${n.toFixed(n >= 100 || i === 0 ? 0 : 1)} ${units[i]}`;
}

function speed(n) {
  return n ? `${bytes(n)}/s` : "—";
}

function eta(sec) {
  if (!sec) return "—";
  if (sec < 60) return `${sec}s`;
  return `${Math.floor(sec / 60)}m ${sec % 60}s`;
}

async function boot() {
  const data = await window.pywebview.api.boot();
  state.apps = data.apps;
  state.categories = data.categories;
  $("outDir").textContent = data.out_dir;
  renderNav();
  renderGrid();
}

function renderNav() {
  const nav = $("nav");
  nav.innerHTML = "";
  const all = { name: "全部", count: state.apps.length };
  for (const cat of [all, ...state.categories]) {
    const btn = document.createElement("button");
    btn.innerHTML = `<span>${cat.name}</span><span class="count">${cat.count}</span>`;
    if (cat.name === state.activeCat) btn.classList.add("active");
    btn.onclick = () => {
      state.activeCat = cat.name;
      renderNav();
      renderGrid();
    };
    nav.appendChild(btn);
  }
}

function visibleApps() {
  const q = state.query.trim().toLowerCase();
  return state.apps.filter((app) => {
    if (state.activeCat !== "全部" && app.category !== state.activeCat) return false;
    if (!q) return true;
    return (app.name + " " + app.category).toLowerCase().includes(q);
  });
}

function renderGrid() {
  const grid = $("grid");
  grid.innerHTML = "";
  const list = visibleApps();
  $("empty").hidden = list.length > 0;

  for (const app of list) {
    const card = document.createElement("div");
    card.className = "card" + (state.picked.has(app.id) ? " picked" : "");
    const icon = app.icon
      ? `<img src="${app.icon}" alt="" />`
      : `<span>${app.name.slice(0, 1).toUpperCase()}</span>`;
    card.innerHTML = `
      <div class="icon">${icon}</div>
      <div class="meta">
        <div class="name" title="${app.name}">${app.name}</div>
        <div class="cat">${app.category}</div>
      </div>
      <div class="tick">✓</div>`;
    card.onclick = () => {
      if (state.picked.has(app.id)) state.picked.delete(app.id);
      else state.picked.add(app.id);
      renderGrid();
      syncSelected();
    };
    grid.appendChild(card);
  }
}

function syncSelected() {
  const n = state.picked.size;
  $("selected").textContent = `已选 ${n} 个`;
  $("downloadBtn").disabled = n === 0;
}

async function startDownload() {
  if (!state.picked.size) return;
  const ids = [...state.picked];
  await window.pywebview.api.download(ids);
  state.picked.clear();
  renderGrid();
  syncSelected();
  poll(true);
}

function renderTasks() {
  const list = $("taskList");
  const badge = $("taskBadge");
  const items = state.tasks;
  badge.textContent = items.length;

  $("tasks").classList.toggle("collapsed", items.length === 0);
  if (!items.length) {
    list.innerHTML = `<div class="task-empty">暂无任务，勾选软件后点「下载选中」</div>`;
    return;
  }

  list.innerHTML = "";
  for (const t of items) {
    const cls = t.status === "done" ? "task done" : t.status === "failed" ? "task failed" : t.status === "paused" ? "task paused" : "task";
    const percent = t.status === "done" ? 100 : t.percent;

    let stat = "";
    if (t.status === "running") stat = `${bytes(t.done)} / ${bytes(t.total)}`;
    else if (t.status === "waiting") stat = "排队中";
    else if (t.status === "paused") stat = "已暂停";
    else if (t.status === "done") stat = "已完成";
    else if (t.status === "failed") stat = t.error || "失败";
    else if (t.status === "cancelled") stat = "已取消";

    const right = t.status === "running"
      ? `<b>${percent}%</b><br/>${speed(t.speed)} · ${eta(t.eta)}`
      : `<b>${t.status === "done" ? "100%" : percent + "%"}</b><br/>${stat}`;

    const actions = [];
    if (t.status === "running" || t.status === "waiting") actions.push(`<button class="mini" data-act="pause" data-id="${t.id}" title="暂停">❚❚</button>`);
    if (t.status === "paused") actions.push(`<button class="mini" data-act="resume" data-id="${t.id}" title="继续">▶</button>`);
    if (t.status === "running" || t.status === "paused" || t.status === "waiting") actions.push(`<button class="mini" data-act="cancel" data-id="${t.id}" title="取消">✕</button>`);
    if (t.status === "done") actions.push(`<button class="mini" data-act="open" data-id="${t.id}" title="打开目录">↗</button>`);

    const row = document.createElement("div");
    row.className = cls;
    row.innerHTML = `
      <div>
        <div class="t-name">${t.name}</div>
        <div class="t-file">${t.filename || ""}</div>
      </div>
      <div class="bar"><i style="width:${Math.min(percent, 100)}%"></i></div>
      <div class="t-stat">${right}</div>
      <div class="t-actions">${actions.join("")}</div>`;
    list.appendChild(row);
  }

  list.querySelectorAll("button[data-act]").forEach((btn) => {
    btn.onclick = async () => {
      const id = Number(btn.dataset.id);
      const act = btn.dataset.act;
      if (act === "pause") await window.pywebview.api.pause(id);
      if (act === "resume") await window.pywebview.api.resume(id);
      if (act === "cancel") await window.pywebview.api.cancel(id);
      if (act === "open") await window.pywebview.api.open_task_dir(id);
      poll(true);
    };
  });
}

async function poll(force = false) {
  const data = await window.pywebview.api.state();
  const changed = JSON.stringify(data.tasks) !== JSON.stringify(state.tasks);
  if (changed || force) {
    state.tasks = data.tasks;
    renderTasks();
  }
}

function bind() {
  $("search").addEventListener("input", (e) => {
    state.query = e.target.value;
    renderGrid();
  });
  $("downloadBtn").onclick = startDownload;
  $("openDir").onclick = () => window.pywebview.api.open_out_dir();
  $("clearDone").onclick = () => {
    state.tasks = state.tasks.filter((t) => t.status !== "done");
    renderTasks();
  };
}

window.addEventListener("pywebviewready", async () => {
  bind();
  await boot();
  poll(true);
  setInterval(() => poll(), 600);
});
