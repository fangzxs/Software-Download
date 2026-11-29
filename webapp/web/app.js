const S = {
  apps: [],
  categories: [],
  cat: "全部",
  query: "",
  picked: new Set(),
  current: null,
  details: {},
  tasks: [],
  completed: [],
  settings: {},
  polling: false,
  toastTimer: null,
};

const $ = (id) => document.getElementById(id);
const api = () => window.pywebview.api;

/* ---------- 工具 ---------- */
function bytes(n) {
  n = Number(n) || 0;
  if (n <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024;
    i += 1;
  }
  return `${n.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function speed(n) {
  return n > 0 ? `${bytes(n)}/s` : "—";
}

function eta(sec) {
  sec = Number(sec) || 0;
  if (!sec) return "—";
  if (sec < 60) return `${sec}s`;
  return `${Math.floor(sec / 60)}m ${sec % 60}s`;
}

function toast(text) {
  const el = $("toast");
  el.textContent = text;
  el.hidden = false;
  clearTimeout(S.toastTimer);
  S.toastTimer = setTimeout(() => { el.hidden = true; }, 2600);
}

function initial(name) {
  return (name || "?").trim().slice(0, 1).toUpperCase();
}

/* ---------- 视图切换 ---------- */
function showView(name) {
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("on", v.id === `view-${name}`));
  document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === name));
  $("searchBox").style.display = name === "software" ? "flex" : "none";
  if (name === "download") poll(true);
}

/* ---------- 软件列表 ---------- */
function renderCategories() {
  const box = $("categories");
  const all = { name: "全部", count: S.apps.length };
  box.innerHTML = "";
  [all, ...S.categories].forEach((cat) => {
    const a = document.createElement("a");
    a.href = "#";
    a.className = cat.name === S.cat ? "on" : "";
    a.innerHTML = `<span>${cat.name === "全部" ? "全部软件" : cat.name}</span><em>${cat.count}</em>`;
    a.onclick = (e) => {
      e.preventDefault();
      S.cat = cat.name;
      renderCategories();
      renderRows();
    };
    box.appendChild(a);
  });
}

function visibleApps() {
  const q = S.query.trim().toLowerCase();
  return S.apps.filter((app) => {
    if (S.cat !== "全部" && app.category !== S.cat) return false;
    if (!q) return true;
    return (app.name + " " + app.category).toLowerCase().includes(q);
  });
}

function iconHtml(app, cls) {
  return app.icon
    ? `<img src="${app.icon}" alt="" />`
    : `<span>${initial(app.name)}</span>`;
}

function renderRows() {
  const list = visibleApps();
  const box = $("rows");
  box.innerHTML = "";
  $("listTitle").textContent = S.cat === "全部" ? "全部软件" : S.cat;
  $("listCount").textContent = `${list.length} 个脚本`;

  if (!list.length) {
    box.innerHTML = `<div class="empty">没有匹配的软件</div>`;
    return;
  }

  for (const app of list) {
    const row = document.createElement("div");
    row.className = "row";
    if (S.current === app.id) row.classList.add("on");
    if (S.picked.has(app.id)) row.classList.add("picked");
    const cached = S.details[app.id];
    row.innerHTML = `
      <div class="tick">✓</div>
      <div class="ic">${iconHtml(app)}</div>
      <div><div class="nm">${app.name}</div><div class="sub">${app.category} · 官网直链</div></div>
      <div class="ver">${cached && cached.ok ? cached.version || "latest" : ""}</div>`;
    row.onclick = (e) => {
      if (e.target.classList.contains("tick")) {
        togglePick(app.id);
      } else {
        selectApp(app.id);
      }
    };
    row.querySelector(".tick").onclick = (e) => {
      e.stopPropagation();
      togglePick(app.id);
    };
    box.appendChild(row);
  }
  syncPicked();
}

function togglePick(id) {
  if (S.picked.has(id)) S.picked.delete(id);
  else S.picked.add(id);
  renderRows();
}

function syncPicked() {
  const n = S.picked.size;
  $("downloadPicked").disabled = n === 0;
  $("downloadPicked").textContent = n ? `下载选中 (${n})` : "下载选中";
}

/* ---------- 详情 ---------- */
async function selectApp(id) {
  S.current = id;
  renderRows();
  const panel = $("detail");
  const app = S.apps[id];
  const cached = S.details[id];

  if (cached && cached.ok) {
    renderDetail(cached);
    return;
  }
  if (cached && !cached.ok) {
    renderDetail({ ...cached, name: app.name, category: app.category, icon: app.icon });
    return;
  }

  panel.innerHTML = `
    <div class="dhead">
      <div class="big-ic">${iconHtml(app)}</div>
      <div><h3>${app.name}</h3><p>${app.category}</p></div>
    </div>
    <div class="loading">正在解析官网地址…</div>`;

  const data = await api().detail(id);
  S.details[id] = data;
  if (S.current === id) {
    renderDetail(data.error ? { ...data, name: app.name, category: app.category, icon: app.icon } : data);
    renderRows();
  }
}

function renderDetail(d) {
  const panel = $("detail");
  if (!d || (d.ok === false && !d.name)) {
    panel.innerHTML = `<div class="dempty"><div class="dempty-ic">!</div><p>${(d && d.error) || "解析失败"}</p></div>`;
    return;
  }

  const app = S.apps[d.id] || { name: d.name, category: d.category, icon: d.icon };
  const rows = [];
  if (d.ok) {
    rows.push(["版本", d.version || "latest", false]);
    rows.push(["文件名", d.filename || "—", true]);
    rows.push(["下载地址", d.url || "—", true]);
    rows.push(["分类", d.category || app.category, false]);
    rows.push(["断点续传", d.range ? "支持（分段下载）" : "单流下载", false]);
    rows.push(["脚本来源", `scripts/${app.category}/${d.source || app.name}`, true]);
  }

  panel.innerHTML = `
    <div class="dhead">
      <div class="big-ic">${iconHtml(app)}</div>
      <div>
        <h3>${app.name}${d.ok ? '<span class="badge">已解析</span>' : ""}</h3>
        <p>${app.category}</p>
      </div>
    </div>
    ${d.ok ? "" : `<div class="loading" style="color:#c0392b">${d.error || "解析失败"}</div>`}
    <div class="meta">
      ${rows.map(([k, v, mono]) => `<div class="item"><div class="k">${k}</div><div class="v ${mono ? "mono" : ""}">${v}</div></div>`).join("")}
    </div>
    <div class="actions">
      <button class="btn primary" data-act="dl">下载</button>
      <button class="btn" data-act="copy">复制链接</button>
      <button class="btn" data-act="dir">目录</button>
    </div>
    <div class="dnote">版本由脚本实时解析；取链失败会自动回退到上一次可用版本。</div>`;

  panel.querySelector('[data-act="dl"]').onclick = async () => {
    await api().download([d.id]);
    toast("已加入下载队列");
    updateNav();
  };
  panel.querySelector('[data-act="copy"]').onclick = async () => {
    if (!d.url) return;
    try {
      await navigator.clipboard.writeText(d.url);
      toast("链接已复制");
    } catch {
      toast("复制失败");
    }
  };
  panel.querySelector('[data-act="dir"]').onclick = () => api().open_out_dir();
}

/* ---------- 下载页 ---------- */
function statusText(t) {
  switch (t.status) {
    case "waiting": return "排队中";
    case "running": return "下载中";
    case "paused": return "已暂停";
    case "done": return "已完成";
    case "failed": return "失败";
    case "cancelled": return "已取消";
    default: return t.status;
  }
}

function renderTasks() {
  const box = $("tasklist");
  const tasks = S.tasks;
  if (!tasks.length && !S.completed.length) {
    box.innerHTML = `<div class="empty">暂无任务，去「软件」页勾选后开始下载</div>`;
    return;
  }

  box.innerHTML = "";
  for (const t of tasks) {
    const cls = ["task"];
    if (t.status === "done") cls.push("done");
    if (t.status === "failed") cls.push("failed");
    if (t.status === "paused") cls.push("paused");
    const percent = t.status === "done" ? 100 : t.percent;

    let meta;
    if (t.status === "running") {
      meta = `<b>${percent}%</b> · ${speed(t.speed)} · 剩余 ${eta(t.eta)}`;
    } else if (t.status === "done") {
      meta = `<b>已完成</b> · ${bytes(t.total)}`;
    } else if (t.status === "failed") {
      meta = `<span class="err">${(t.error || "失败").slice(0, 40)}</span>`;
    } else {
      meta = `<b>${statusText(t)}</b>`;
    }

    const ops = [];
    if (t.status === "running") ops.push(`<button class="mini" data-act="pause" data-id="${t.id}">❚❚</button>`);
    if (t.status === "paused") ops.push(`<button class="mini" data-act="resume" data-id="${t.id}">▶</button>`);
    if (["running", "paused", "waiting"].includes(t.status)) ops.push(`<button class="mini" data-act="cancel" data-id="${t.id}">✕</button>`);
    if (t.status === "done") ops.push(`<button class="mini" data-act="open" data-id="${t.id}">↗</button>`);

    const row = document.createElement("div");
    row.className = cls.join(" ");
    row.innerHTML = `
      <div>
        <div class="nm">${t.name || t.filename}</div>
        <div class="fl">${t.filename || ""}${t.total ? " · " + bytes(t.total) : ""}</div>
      </div>
      <div class="track"><i style="width:${Math.min(percent, 100)}%"></i></div>
      <div class="meta2">${meta}</div>
      <div class="ops">${ops.join("")}</div>`;
    box.appendChild(row);
  }

  for (const c of S.completed) {
    const row = document.createElement("div");
    row.className = "task done";
    row.innerHTML = `
      <div><div class="nm">${c.name || c.filename}</div><div class="fl">${c.filename || ""}${c.size ? " · " + bytes(c.size) : ""}</div></div>
      <div class="track"><i style="width:100%"></i></div>
      <div class="meta2"><b>已完成</b>${c.size ? " · " + bytes(c.size) : ""}</div>
      <div class="ops"><button class="mini" data-act="openpath" data-path="${c.path}">↗</button></div>`;
    box.appendChild(row);
  }

  box.querySelectorAll("button[data-act]").forEach((btn) => {
    btn.onclick = async () => {
      const id = Number(btn.dataset.id);
      const act = btn.dataset.act;
      if (act === "pause") await api().pause(id);
      if (act === "resume") await api().resume(id);
      if (act === "cancel") await api().cancel(id);
      if (act === "open") await api().open_task_dir(id);
      if (act === "openpath") await api().open_path(btn.dataset.path);
      poll(true);
    };
  });
}

function renderStats(data) {
  $("statRunning").innerHTML = `${data.running} <span>个任务</span>`;
  $("statSpeed").innerHTML = `${(data.speed / 1024 / 1024).toFixed(1)} <span>MB/s</span>`;
  $("statDone").innerHTML = `${data.done_count + S.completed.length} <span>个文件</span>`;
  $("statWaiting").innerHTML = `${data.waiting} <span>个任务</span>`;
  $("dlHint").textContent = `并发 ${S.settings.max_concurrent || 3} · ${S.settings.use_system_proxy ? "系统代理已开启" : "未使用代理"}`;
}

async function poll(force = false) {
  const data = await api().state();
  const changed = force || JSON.stringify(data.tasks) !== JSON.stringify(S.tasks);
  S.tasks = data.tasks;
  S.completed = data.completed || [];
  if (changed) {
    renderTasks();
    renderStats(data);
    updateNav();
  }
  if (S.tasks.some((t) => ["running", "waiting", "paused"].includes(t.status))) {
    setTimeout(() => poll(), 600);
  }
}

function updateNav() {
  const active = S.tasks.filter((t) => ["running", "waiting", "paused"].includes(t.status)).length;
  const pill = $("navCount");
  pill.hidden = active === 0;
  pill.textContent = active;
}

/* ---------- 设置页 ---------- */
function renderSettings() {
  const s = S.settings;
  $("outDirText").textContent = s.out_dir || "—";
  $("outDirText").title = s.out_dir || "";

  const seg = $("segConcurrent");
  seg.innerHTML = "";
  [1, 2, 3, 4, 6, 8].forEach((n) => {
    const span = document.createElement("span");
    span.textContent = n;
    if (Number(s.max_concurrent) === n) span.classList.add("on");
    span.onclick = async () => {
      S.settings = await api().update_settings({ max_concurrent: n });
      renderSettings();
      toast(`并发已设为 ${n}`);
    };
    seg.appendChild(span);
  });

  document.querySelectorAll(".switch[data-key]").forEach((el) => {
    const key = el.dataset.key;
    if (["resume_note", "restore_note"].includes(key)) {
      el.classList.add("on");
      return;
    }
    el.classList.toggle("on", !!s[key]);
    el.onclick = async () => {
      const next = !el.classList.contains("on");
      el.classList.toggle("on", next);
      S.settings = await api().update_settings({ [key]: next });
      renderSettings();
    };
  });

  $("proxyNote").textContent = s.use_system_proxy ? "读取 Windows 系统代理" : "已关闭";
  $("aboutVersion").textContent = `${S.appName} ${S.version}`;
  $("aboutSub").textContent = `${S.apps.length} 个官方脚本 · ${S.scriptsSource}`;
}

/* ---------- 启动 ---------- */
async function boot() {
  const data = await api().boot();
  S.apps = data.apps;
  S.categories = data.categories;
  S.settings = data.settings;
  S.completed = data.completed || [];
  S.appName = data.app_name;
  document.querySelector(".app-title").textContent = data.app_name;
  document.title = data.app_name;
  S.version = data.version;
  S.scriptsSource = data.scripts_source;

  $("scriptsSource").textContent =
    data.frozen
      ? (data.scripts_source === "内置" ? "内置 scripts（打包在 exe 内）" : "外置 scripts 目录")
      : "项目 scripts 目录";

  renderCategories();
  renderRows();
  renderSettings();
  renderTasks();
  updateNav();
  poll(true);

  if (data.errors && data.errors.length) {
    toast(`有 ${data.errors.length} 个脚本加载失败`);
  }

  document.querySelectorAll(".nav a").forEach((a) => {
    a.onclick = (e) => {
      e.preventDefault();
      showView(a.dataset.view);
    };
  });
  showView((location.hash || "#software").slice(1));

  $("search").oninput = (e) => {
    S.query = e.target.value;
    renderRows();
  };

  $("downloadPicked").onclick = async () => {
    if (!S.picked.size) return;
    const ids = [...S.picked];
    S.picked.clear();
    renderRows();
    await api().download(ids);
    toast(`已开始 ${ids.length} 个下载`);
    poll(true);
  };

  $("refreshAll").onclick = async () => {
    S.details = {};
    toast("已清空版本缓存，重新选择软件即可刷新");
    renderRows();
  };

  $("pickDir").onclick = async () => {
    const path = await api().pick_dir();
    if (path) {
      S.settings = await api().update_settings({ out_dir: path });
      renderSettings();
      toast("保存目录已更新");
    }
  };

  $("openDir").onclick = () => api().open_out_dir();
  $("openScripts").onclick = () => api().open_scripts_dir();

  $("pauseAll").onclick = async () => {
    for (const t of S.tasks) {
      if (t.status === "running") await api().pause(t.id);
    }
    poll(true);
  };
  $("resumeAll").onclick = async () => {
    for (const t of S.tasks) {
      if (t.status === "paused") await api().resume(t.id);
    }
    poll(true);
  };
  $("clearDone").onclick = () => {
    S.completed = [];
    api().clear_completed();
    poll(true);
    renderTasks();
  };
}

window.addEventListener("pywebviewready", () => {
  boot().catch((err) => {
    document.body.innerHTML = `<pre style="padding:20px;color:#c0392b">启动失败：${err}</pre>`;
  });
});
