"use strict";

const navLinks = [
  ["task","workflow","工作台"], ["overview","grid","项目总览"], ["executions","pulse","执行情况"],
  ["pending","inbox","待确认"], ["reports","file","报告中心"],
];
const lifecycleFilters = ["active","completed","paused","closed"];
const savedTasks = new Map();
const projectUI = {terms:{}, positions:{}, ascending:false};
const shortScreen = matchMedia("(max-height: 500px) and (min-width: 540px)");
const foldKey = () => shortScreen.matches ? "shortFolded" : "folded";
const dockFolded = () => ui[foldKey()];
let route, project, task, ui, lastTask, controller, snapshotText, toastTimer;

function parseRoute() {
  const [path,query] = location.hash.replace(/^#\/?/, "").split("?");
  const [section,key,tab,kind,id] = path.split("/").map(value => {
    try { return decodeURIComponent(value); } catch { return ""; }
  });
  if (section !== "task" || !key) {
    const filter = lifecycleFilters.includes(section) ? section : "";
    return {section:!section ? "" : navLinks.slice(1).some(([k]) => k === section) ? section : "overview",
      filter:section === "executions" && executionGroups.some(([k]) => k === key) ? key : filter};
  }
  const params = new URLSearchParams(query);
  const view = workViews.some(([k]) => k === tab) ? tab : "graph";
  const mode = view === "graph" && ["map","trace"].includes(params.get("mode")) ? params.get("mode") :
    view === "timeline" && ["list","stages"].includes(params.get("mode")) ? params.get("mode") : "";
  const result = {section, task:key, view, mode, file:params.get("file"), expand:params.get("expand") === "1"};
  if (id && Object.hasOwn(objectViews,kind)) result.target = ref(kind,id,params.get("at"));
  // 旧书签只负责解析。所有入口最后都落到同一组视图和对象。
  else if (tab === "flow") {
    result.mode = kind === "trace" ? "trace" : "map";
    if (kind && !["trace","map"].includes(kind)) result.target = ref("stage",kind);
  } else if (tab === "executions") {
    result.view = "timeline";
    result.mode = "list";
    if (kind) result.target = ref("execution",kind);
  } else if (tab === "activity") {
    result.activity = true;
    if (kind) result.target = ref("event",kind);
  } else if (tab === "reports" || tab === "docs") {
    result.view = "artifacts";
    result.library = tab;
    if (kind) result.target = ref("artifact",kind);
  } else if (tab === "members") {
    result.view = "agents";
    if (kind) result.target = ref("agent",kind);
  } else if (kind) {
    const type = {questions:"question",findings:"finding",agents:"agent",artifacts:"artifact",timeline:"execution"}[view];
    if (type) result.target = ref(type,kind);
  }
  return result;
}
function createState() {
  return {inspect:!narrowScreen.matches, folded:false, shortFolded:true, dock:"events", filters:{}, last:{}, positions:{},
    graph:"", timeline:"", canvases:{current:{}, map:{}, trace:{}}, raw:{}, file:null};
}
function chooseTask(tasks) {
  return tasks.find(t => t.task_id === lastTask) ||
    tasks.find(t => t.lifecycle === "active" && t.people.some(p => p.executions.some(e => e.status === "running"))) ||
    tasks.find(t => t.lifecycle === "active") || tasks[0];
}
function localLink(t, target, extra = {}) {
  return taskLink(t, route.view, target, {mode:route.mode, file:route.view === "artifacts" && ui.file, ...extra});
}
function viewLink(t, view) {
  let target = ui.last[view];
  const row = relatedRow(t,route.target), p = relatedPerson(t,route.target);
  if (view === route.view) target = route.target;
  else if (view === "agents" && p) target = ref("agent",p.participant_id);
  else if (view === "graph" || view === "timeline") {
    if (row) target = ref("execution",row.e.execution_id,route.target?.kind === "execution" ? route.target.at : "");
    else if (route.target?.kind === "claim" && view === "graph") target = route.target;
    else if (p && route.target?.kind === "agent") {
      const last = relatedRow(t,target);
      const e = last?.p === p ? last.e : p.executions.find(e => t.active_executions.includes(e.execution_id)) || p.executions.at(-1);
      target = e ? ref("execution",e.execution_id,last?.e === e ? target.at : "") :
        view === "graph" ? ref("agent",p.participant_id) : null;
    }
  } else if (view === "questions" && row) {
    const q = waitingFor(t,row.e);
    if (q) target = ref("question",q.interaction_id);
  } else if (view === "artifacts" && ui.file) target = ref("artifact",ui.file);
  return taskLink(t,view,target,{mode:ui[view]});
}
function normalizeSelection(t, preserveFilters = false) {
  if (route.activity) {
    ui.dock = "events";
    ui[foldKey()] = false;
    delete ui.filters["stream-filter"];
    delete ui.filters["event-kind"];
    delete route.activity;
  }
  for (const [view,item] of Object.entries(ui.last)) {
    if (!selectedObject(t,item)) delete ui.last[view];
  }
  if (!t.by.artifact.has(ui.file)) ui.file = null;
  for (const id in ui.raw) if (!t.by.artifact.has(id)) delete ui.raw[id];
  if (route.target && !selectedObject(t,route.target)) {
    route.target = null;
    route.expand = false;
    notify("该记录已失效或当前不可见");
  }
  const target = route.target;
  if (target?.at && !validPosition(t,target)) target.at = "";
  if (!target) route.expand = false;
  if (route.view === "artifacts") {
    if (route.library && !target) {
      const match = t.artifacts.find(m => route.library === "reports" ? isReport(m) : !isReport(m));
      ui.file = match && artifactId(match);
    } else if (target?.kind === "artifact") ui.file = target.id;
    else if (t.by.artifact.has(route.file)) ui.file = route.file;
    if (!ui.file && route.library !== "reports") ui.file = artifactId(t.reports[0] || t.artifacts[0] || {});
    if (!target && ui.file && !route.file) route.target = ref("artifact",ui.file);
    delete route.library;
  }
  if (route.view === "graph" || route.view === "timeline") ui[route.view] = route.mode;
  ui.last[route.view] = route.target;
  if (!preserveFilters) revealFilteredTarget(t);
  const canonical = localLink(t, route.target, {expand:route.expand});
  if (location.hash !== canonical) history.replaceState(null,"",canonical);
}
function validPosition(t,target) {
  if (target.kind === "claim") return t.stages.includes(target.at) && t.claim_preview.by_phase[target.at]?.includes(target.id);
  const v = visitFor(t,target);
  if (target.kind === "execution") return v?.executions.includes(target.id);
  if (target.at === "next" && ["stage","host"].includes(target.kind))
    return !t.phase_entries[target.id] || upcomingStages(t).includes(target.id);
  return ["stage","host"].includes(target.kind) && v && v.phase === target.id;
}

// 壳层常驻。仅替换输出确有变化的区域，保留输入法组合、文本选择和未变动的阅读器。
const rendered = new WeakMap();
function paint(element, html) {
  if (rendered.get(element) === html) return false;
  element.innerHTML = html;
  rendered.set(element,html);
  return true;
}
function capture() {
  if (!task || !$(".workspace")) return;
  for (const el of page.querySelectorAll("[data-scroll]")) {
    if (el.clientHeight) ui.positions[el.dataset.scroll] = [el.scrollLeft,el.scrollTop];
  }
  saveCanvas();
}
// 刷新时 pagehide 可能晚于浏览器保存历史条目的时刻。及时记录界面设置与位置，
// 不缓存任务正文，也不把项目数据写入 localStorage。
let saveTimer;
function saveState() {
  clearTimeout(saveTimer);
  if (!task || !ui || !$(".workspace")) return;
  capture();
  history.replaceState({task:task.task_id,ui},"");
}
function scheduleSave() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(saveState,150);
}
function restoreScroll() {
  for (const el of page.querySelectorAll("[data-scroll]")) {
    const position = ui.positions[el.dataset.scroll];
    if (position && el.clientHeight) el.scrollTo(...position);
  }
}
function rememberFocus() {
  const el = document.activeElement;
  if (!page.contains(el)) return () => {};
  const id = el.id, link = el.closest("a")?.getAttribute("href");
  const button = Array.from(el.attributes).find(a => a.name.startsWith("data-"));
  const caret = el.type === "search" ? [el.selectionStart,el.selectionEnd] : null;
  return () => {
    if (el.isConnected) return;
    const current = id ? document.getElementById(id) : link ? page.querySelector(`a[href="${CSS.escape(link)}"]`) :
      button && page.querySelector(`[${button.name}="${CSS.escape(button.value)}"]`);
    if (!current) return;
    current.focus({preventScroll:true});
    if (caret) current.setSelectionRange(...caret);
  };
}
function reveal(el, box, horizontal = false) {
  if (!el || !box) return;
  const a = el.getBoundingClientRect(), b = box.getBoundingClientRect();
  if (horizontal) {
    if (a.left < b.left || a.right > b.right) box.scrollLeft += a.left - b.left + (a.width - box.clientWidth)/2;
  } else if (a.top < b.top || a.bottom > b.bottom) box.scrollTop += a.top - b.top + (a.height - box.clientHeight)/2;
}
function notify(message) {
  clearTimeout(toastTimer);
  $("#feedback").textContent = message;
  $("#feedback").hidden = false;
  toastTimer = setTimeout(() => $("#feedback").hidden = true,2600);
}

function navigation() {
  const section = route.section || "task";
  const current = navLinks.find(([key]) => key === section);
  const chosen = project && chooseTask(project.tasks);
  const home = chosen ? taskLink(chosen) : "#/";
  paint($("#navigation"), navLinks.map(([key,symbol,text]) =>
    `<a href="${key === "task" ? home : "#/"+key}" ${section===key?'aria-current="page"':""}>${icon(symbol,16)}${text}</a>`).join(""));
  $("#project-name").textContent = project?.project || "";
  $("#project-name").title = project?.project || "";
  document.body.classList.toggle("command",section === "task");
  document.title = (task ? task.title : current[2]) + " · Tea Flow";
}
function taskMenu(t) {
  return `<details class="task-menu"><summary title="切换任务 · ${esc(t.task_id)}">
      ${icon("full",18)}<h1 class="cut">${esc(t.title)}</h1>${icon("chevrons-up-down",15)}</summary>
    <div class="switcher">
      ${fieldSearch("task-filter","搜索任务或 ID")}
      <div class="choices" data-scroll="choices">${project.tasks.map(item => `<a href="${taskLink(item,route.view)}"
        data-task="${esc(item.task_id)}" aria-current="${item.task_id===t.task_id}" title="${esc(item.task_id)}">
        <span class="cut">${esc(item.title)}</span>${status(item)}</a>`).join("")}<p class="no-match">没有匹配的任务</p></div>
      <a href="#/overview">${icon("grid",15)}项目总览${icon("right",14)}</a>
    </div></details>`;
}
function taskHeader(t) {
  const blocked = t.active.filter(({e}) => blockedStatus.includes(e.status) && !waitingFor(t,e));
  const gap = claimGap(t);
  const attention = blocked.length ? `<a class="alert-link blocked" href="${objectLink(t,"execution",blocked[0].e.execution_id)}">
    ${icon("lock-keyhole",13)}${blocked.length} 项受阻</a>` : gap ?
    `<a class="alert-link blocked" href="${localLink(t,stageRef(t.current))}" title="${esc(gap)}">${icon("warn",14)}${label(t.missing_role)}待认领</a>` : "";
  const pending = t.pending.length ? objectLink(t,"question",t.pending[0].interaction_id) : taskLink(t,"questions");
  const counts = {questions:t.interactions.length, findings:t.findings.length, artifacts:t.artifacts.length};
  return `<div class="task-switch">${taskMenu(t)}
      ${!gap && !(t.lifecycle==="active" && t.gate==="awaiting_user") ? status(t) : ""}
      <a class="phase-link" href="${localLink(t,stageRef(t.current))}">${icon("git-branch",14)}${phase(t)}</a>
    </div>
    <div class="task-facts">
      <a href="${taskLink(t,"agents")}">${icon("bot",15)}${t.people.length} Agent</a>
      <span title="已启动修复轮次 / 配置上限">修复 ${t.fix_rounds_started}/${t.max_fix_rounds} 轮</span>
      ${attention}<a class="alert-link ${t.pending.length?"attention":"idle"}" href="${pending}">${icon("inbox",14)}待确认 ${t.pending.length}</a>
    </div>
    <nav class="view-switch" aria-label="任务视图" data-scroll="views">
      ${workViews.map(([key,symbol,text]) => `<a data-keep href="${viewLink(t,key)}" ${route.view===key?'aria-current="page"':""}>
        ${icon(symbol,16)}${text}${counts[key] !== undefined ? count(counts[key]) : ""}</a>`).join("")}
    </nav>
    <div class="workspace-actions">
      <button data-task-info title="任务概况与阶段记录">${icon("list",15)}<span>任务概况</span></button>
      ${toolButton('data-toggle="inspector"',"切换检查器","panel-right")}
    </div>`;
}

function createWorkspace() {
  page.innerHTML = `<div class="workspace">
    <div class="workspace-bar"></div>
    <div class="stage-area"></div>
    <button class="scrim" data-toggle="inspector" aria-label="收起详情抽屉" tabindex="-1"></button>
    <aside class="context-panel" aria-label="上下文检查器">
      <div class="resize" data-size="width" role="separator" aria-label="检查器宽度" aria-orientation="vertical" tabindex="0"></div>
      <div class="ins-head"></div><div class="ins-content" data-scroll="inspector"></div>
    </aside>
    <section class="console" aria-label="事件与执行日志">
      <div class="resize" data-size="height" role="separator" aria-label="活动面板高度" aria-orientation="horizontal" tabindex="0"></div>
      <div class="dock-head"></div><div class="console-body"></div>
    </section>
    <div class="status-bar"></div>
  </div>`;
  workspaceObserver.observe($(".stage-area"));
}
function updateLayout() {
  const work = $(".workspace");
  const open = ui.inspect && !route.expand;
  work.classList.toggle("inspect-open",open);
  work.classList.toggle("folded",dockFolded());
  work.classList.toggle("expanded",!!route.expand);
  work.classList.toggle("reading-focus",!!route.expand && route.target?.kind === "artifact");
  work.dataset.view = route.view;
  $('.workspace-actions [data-toggle="inspector"]').setAttribute("aria-pressed",open);
  for (const key of ["width","height"]) {
    if (ui[key]) work.style.setProperty("--"+key,ui[key]+"px");
  }
  const drawer = narrowScreen.matches && open;
  $(".stage-area").inert = drawer;
  $(".console").inert = drawer;
  measureHandles();
}
function measureHandles() {
  if (!task || !$(".workspace")) return;
  for (const key of ["width","height"]) {
    const handle = $(`[data-size="${key}"]`);
    const [min,max] = sizeLimits(key);
    handle.setAttribute("aria-valuemin",min);
    handle.setAttribute("aria-valuemax",max);
    handle.setAttribute("aria-valuenow",Math.round(handle.parentElement.getBoundingClientRect()[key]));
  }
}
function sizeLimits(key) {
  return key === "width" ? [290,Math.min(650,Math.floor(innerWidth*.46))] :
    [124,Math.max(124,Math.floor(($(".workspace").clientHeight - $(".workspace-bar").offsetHeight - 28)*.63))];
}
function resizePanel(key, value) {
  const [min,max] = sizeLimits(key);
  ui[key] = Math.max(min,Math.min(max,value));
  $(".workspace").style.setProperty("--"+key,ui[key]+"px");
  measureHandles();
  scheduleSave();
}
const workspaceObserver = new ResizeObserver(() => {
  if (!task || !$(".workspace")) return;
  measureHandles();
  if ($(".topology")) resizeCanvas();
});
function setPanelDrag(event) {
  const handle = event.target.closest("[data-size]");
  if (!handle || event.button !== 0) return;
  event.preventDefault();
  const key = handle.dataset.size, coord = key === "width" ? "clientX" : "clientY";
  const start = handle.parentElement.getBoundingClientRect()[key] + event[coord];
  handle.setPointerCapture(event.pointerId);
  handle.onpointermove = move => resizePanel(key,start-move[coord]);
  handle.onlostpointercapture = () => { handle.onpointermove = null; };
}

function renderWorkspace({focus = false, refresh = false, resetInspector = false} = {}) {
  const t = task;
  if (!$(".workspace")) createWorkspace();
  const restore = rememberFocus();
  const open = $(".task-menu")?.open, term = $("#task-filter")?.value;
  const changed = paint($(".workspace-bar"),taskHeader(t));
  if (open && changed) {
    $(".task-menu").open = true;
    $("#task-filter").value = term;
    filterTasks(term);
  }
  updateLayout();
  paint($(".status-bar"),`<span>${icon("folder",14)}<code>${esc(t.task_id)}</code></span>
    <span>${label(t.mode)}</span><span>${icon("git-branch",13)}${phase(t)}${reason(t)}</span>
    ${t.collecting ? `<span class="private">${icon("lock-keyhole",13)}独立审查收集中</span>` : ""}
    <span>${icon("lock-keyhole",13)}${offline?"离线演示 · 模拟数据":"本机只读 · 每 10 秒刷新"}</span>`);
  if (resetInspector) delete ui.positions.inspector;
  renderInspector(t);
  renderDock(t,refresh);
  if (route.expand && route.target.kind !== "artifact") renderExpanded(t);
  else {
    rendered.delete($(".stage-area"));
    if (route.view === "graph") renderGraph(t,focus);
    else if (route.view === "artifacts") renderReader(t);
    else renderList(t);
  }
  restoreFilters();
  restoreScroll();
  reveal($(".view-switch [aria-current]"),$(".view-switch"),true);
  if (focus && !route.expand) {
    reveal($(".work-list [aria-current]"),$(".work-list"));
    reveal($(".files [aria-current]"),$(".files"));
    reveal($(".console-body [aria-current]"),$(".console-body"));
  }
  restore();
  saveState();
}

function feedback(errors, failed = false) {
  paint($("#alerts"),errors.map(message => `<p class="notice">${icon("warn",16)}${esc(message)}</p>`).join(""));
  $("#sync").classList.toggle("failed",failed);
  $("#sync").innerHTML = failed ? "同步失败" : offline ? "离线演示" :
    "已同步<span>" + new Date().toLocaleTimeString("zh-CN",{hour12:false}) + "</span>";
}
async function read(url, signal) {
  let response;
  try { response = await fetch(url,{signal}); }
  catch (error) {
    if (signal.aborted) throw error;
    throw new Error("无法连接本机服务，请确认 tea-flow web 仍在运行。");
  }
  if (!response.ok) {
    const error = new Error((await response.json()).message || "记录不存在");
    error.status = response.status;
    throw error;
  }
  return response.json();
}
async function load(navigate = false) {
  controller?.abort();
  controller = new AbortController();
  const {signal} = controller;
  $("#refresh").classList.add("busy");
  try {
    const index = navigate && route.task && project ? project : await read("/api/tasks",signal);
    if (signal.aborted) return;
    if (!route.section) {
      const chosen = chooseTask(index.tasks);
      route = chosen ? {section:"task",task:chosen.task_id,view:"graph",mode:""} : {section:"overview",filter:""};
      if (!chosen) history.replaceState(null,"","#/overview");
    }
    const next = route.task ? await read("/api/tasks/" + encodeURIComponent(route.task),signal) : null;
    if (signal.aborted) return;
    const previous = project;
    project = index;
    feedback([...(next?.warnings || []), ...index.errors.map(e => e.task_id + " · " + e.message)]);
    if (next) {
      const text = JSON.stringify(next);
      const changed = snapshotText !== text;
      if (!navigate && !changed && JSON.stringify(previous) === JSON.stringify(index)) return;
      if (!navigate) capture();
      if (changed) task = taskModel(next);
      snapshotText = text;
      lastTask = task.task_id;
      if (navigate || !ui) {
        ui = savedTasks.get(lastTask) || createState();
        savedTasks.set(lastTask,ui);
        if (route.target && route.view !== "artifacts" && !history.state?.ui) ui.inspect = true;
      }
      const before = recordKey(route.target);
      normalizeSelection(task,!navigate);
      navigation();
      renderWorkspace({focus:navigate,refresh:!navigate,resetInspector:before !== recordKey(route.target) || navigate && !!route.target});
    } else {
      navigation();
      if (navigate || !$(".project-page") || JSON.stringify(previous) !== JSON.stringify(project)) renderProject(project,navigate);
      else for (const el of page.querySelectorAll("time")) el.textContent = relative(el.dateTime);
    }
  } catch (error) {
    if (signal.aborted || error.name === "AbortError") return;
    const stale = task || (!route.task && $(".project-page"));
    if (error.status === 404 && route.task) {
      savedTasks.delete(route.task);
      clearPage();
    }
    feedback([error.message + (stale && error.status !== 404 ? " 当前显示上次读取的数据。" : "")],true);
    if (!task && !$(".project-page")) {
      page.innerHTML = `<a class="back-link" href="#/overview">${icon("back",16)}返回项目总览</a>`;
    }
  } finally {
    if (!signal.aborted) $("#refresh").classList.remove("busy");
  }
}
function clearPage() {
  workspaceObserver.disconnect();
  task = ui = snapshotText = null;
  page.innerHTML = empty("正在读取…");
}
function savePosition() {
  if (task) capture();
  else if (route && $(".project-page")) projectUI.positions[projectKey()] = window.scrollY;
}
function navigate({keep=false, saved=false} = {}) {
  const previous = route;
  if (!saved) savePosition();
  route = parseRoute();
  const same = task && task.task_id === route.task;
  if (same) {
    const changed = recordKey(previous.target) !== recordKey(route.target) || previous.target?.at !== route.target?.at;
    const switchView = route.view !== previous.view;
    if (narrowScreen.matches && (switchView || route.view === "artifacts" && route.target?.kind === "artifact")) ui.inspect = false;
    if (!keep && route.target && (route.target.kind !== "artifact" || route.view !== "artifacts")) ui.inspect = true;
    normalizeSelection(task,keep);
    renderWorkspace({focus:changed || switchView || previous.mode !== route.mode,resetInspector:changed});
    return;
  }
  if (route.section && !route.task && !task && project && $(".project-page")) {
    navigation();
    renderProject(project,true);
    return;
  }
  clearPage();
  navigation();
  load(true);
}
function go(href, keep = false) {
  savePosition();
  if (location.hash !== href) history.pushState(null,"",href);
  navigate({keep,saved:true});
}
function filterTasks(value) {
  for (const row of page.querySelectorAll("[data-task]")) row.hidden = !matches(value,row.textContent,row.dataset.task);
}
async function copyText(value, source) {
  try {
    await navigator.clipboard.writeText(value);
    notify("已复制");
  } catch {
    if (source) {
      showRaw(true);
      const range = document.createRange();
      range.selectNodeContents($("#source"));
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
    }
    notify(source ? "请手动复制已选中的原文" : "复制失败，请手动选择文本");
  }
}
function togglePanel(key) {
  capture();
  if (key === "inspector") ui.inspect = !ui.inspect;
  else ui[foldKey()] = !dockFolded();
  renderWorkspace();
  if (key === "inspector") {
    const button = ui.inspect ? $(".ins-head [data-toggle]") : $(".workspace-actions [data-toggle]");
    button?.focus({preventScroll:true});
  }
}
page.addEventListener("input",event => {
  const {id,value} = event.target;
  if (id === "search") {
    projectUI.terms[route.section] = value;
    renderProjectResults(project);
  } else if (id === "task-filter") filterTasks(value);
  else if (task && id && event.target.matches('select,input[type="search"]')) {
    ui.filters[id] = value;
    if (event.target.closest(".console")) updateDockResults(task);
    else if (route.view === "artifacts") renderFiles(task);
    else updateListResults(task);
    scheduleSave();
  }
});
page.addEventListener("click", event => {
  const control = event.target.closest("button,a");
  if (!control || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.defaultPrevented) return;
  const {id,dataset:attrs} = control;
  if (control.matches('a[href^="#/"]')) {
    event.preventDefault();
    if ($(".task-menu")) $(".task-menu").open = false;
    if ($(".claims-menu")) $(".claims-menu").open = false;
    if (control.closest(".files")) $(".reader").classList.remove("show-files");
    go(control.getAttribute("href"),"keep" in attrs);
    return;
  }
  if (id === "order") {
    projectUI.ascending = !projectUI.ascending;
    renderProjectResults(project);
    $("#order")?.focus({preventScroll:true});
  }
  if (!task) return;
  if (attrs.copy) copyText(attrs.copy);
  else if (id === "copy-source") copyText(task.by.artifact.get(ui.file).body,true);
  else if (id === "raw") { showRaw($("#source").hidden); saveState(); }
  else if (id === "file-toggle") {
    const reader = $(".reader");
    control.setAttribute("aria-expanded",reader.classList.toggle("show-files"));
  } else if ("taskInfo" in attrs) {
    ui.inspect = true;
    go(localLink(task,null));
  } else if (attrs.toggle) togglePanel(attrs.toggle);
  else if (attrs.dock) {
    capture();
    ui.dock = attrs.dock;
    ui[foldKey()] = false;
    renderWorkspace();
  } else if (attrs.scale || attrs.shift) { graphAction(task,attrs); saveState(); }
});
page.addEventListener("pointerdown",setPanelDrag);
document.addEventListener("click",event => {
  for (const menu of page.querySelectorAll("details[open]")) {
    if (menu.matches(".task-menu,.claims-menu") && !menu.contains(event.target)) menu.open = false;
  }
});
document.addEventListener("keydown",event => {
  if (!task) return;
  const handle = event.target.closest("[data-size]");
  if (handle && ["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","Home","End"].includes(event.key)) {
    event.preventDefault();
    const key = handle.dataset.size;
    const [min,max] = sizeLimits(key);
    const delta = ["ArrowLeft","ArrowUp"].includes(event.key) ? 24 : -24;
    resizePanel(key,event.key === "Home" ? min : event.key === "End" ? max : handle.parentElement.getBoundingClientRect()[key]+delta);
  }
  if (event.key !== "Escape") return;
  const menu = $(".task-menu[open],.claims-menu[open]");
  if (menu) {
    menu.open = false;
    menu.querySelector("summary").focus();
  } else if ($(".reader.show-files")) $("#file-toggle").click();
  else if (route.expand) go(localLink(task,route.target));
  else if (ui.inspect) togglePanel("inspector");
});
narrowScreen.addEventListener("change", () => {
  if (!task) return;
  capture();
  if (narrowScreen.matches) ui.desktopInspector = ui.inspect;
  ui.inspect = !narrowScreen.matches && (ui.desktopInspector ?? true);
  renderWorkspace();
});
shortScreen.addEventListener("change", () => {
  if (!task) return;
  capture();
  renderWorkspace();
});
function theme(dark) {
  document.documentElement.classList.toggle("dark",dark);
  $("#theme").innerHTML = icon(dark ? "sun" : "moon",18);
  $("#theme").title = dark ? "切换浅色模式" : "切换深色模式";
}
$("#theme").onclick = () => {
  const dark = !document.documentElement.classList.contains("dark");
  theme(dark);
  try { localStorage.setItem("tea-flow-theme",dark?"dark":"light"); } catch {}
};
$("#refresh").innerHTML = icon("refresh",18);
$("#refresh").onclick = () => load();
if (offline) {
  $("#refresh").hidden = true;
  $("#read-only").textContent = "离线演示 · 所有成员、任务和测试结果均为模拟数据";
} else setInterval(() => { if (!document.hidden && !$("#refresh").classList.contains("busy")) load(); },10000);
window.addEventListener("hashchange",() => navigate());
page.addEventListener("scroll",scheduleSave,true);
page.addEventListener("change",saveState);
window.addEventListener("pagehide",saveState);
if (history.state?.task === parseRoute().task && history.state?.ui) savedTasks.set(history.state.task,history.state.ui);
let savedTheme;
try { savedTheme = localStorage.getItem("tea-flow-theme"); } catch {}
theme(savedTheme !== "light");
navigate();
