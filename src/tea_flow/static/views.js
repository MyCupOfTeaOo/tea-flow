"use strict";

const filterValue = id => ui.filters[id] || "";
function listFilter(id,title,choices) {
  const value = filterValue(id);
  if (value && !choices.some(([key]) => key===value)) choices.push([value,label(value)+"（无匹配）"]);
  return selectFilter(id,title,choices);
}
function restoreFilters() {
  for (const field of page.querySelectorAll('select,input[type="search"]:not(#task-filter)')) {
    const value = filterValue(field.id);
    if (field.value !== value) field.value = value;
  }
}
const uniqueOptions = values => Array.from(new Set(values.filter(Boolean)),key => [key,label(key)]);
const currentAttr = selected => selected ? 'aria-current="true"' : "";
const selectedId = kind => route.target?.kind === kind ? route.target.id : null;
const visibilityNote = t => t.collecting ?
  `<p class="visibility">${icon("lock-keyhole",14)}独立审查收集中，报告、讨论和相关发现暂不可见。</p>` : "";

function listTools(t) {
  switch (route.view) {
    case "timeline": {
      const modes = [["","时间线"],["stages","阶段"],["list","执行列表"]];
      const options = executionGroups.filter(([key]) => t.rows.some(row => row.group[0] === key));
      return `<nav class="segmented" aria-label="Timeline 展示模式">${modes.map(([key,text]) =>
        `<a data-keep href="${localLink(t,route.target,{mode:key})}" ${key===route.mode?'aria-current="page"':""}>${text}</a>`).join("")}</nav>
        ${route.mode === "stages" ? "" : fieldSearch("execution-filter","搜索执行、成员或会话") + listFilter("execution-status","全部状态",options)}`;
    }
    case "agents":
      return `<h2>协作成员 ${count(t.people.length)}</h2>${fieldSearch("people-filter","搜索成员、职责或会话")}
        ${listFilter("person-status","全部登记状态",uniqueOptions(t.people.map(p => p.status)))}`;
    case "questions": {
      const answered = t.interactions.filter(q => q.status === "answered" && !q.duplicate_of).length;
      return `<h2>用户交互 <small>已答 ${answered} 轮</small></h2>${fieldSearch("question-filter","搜索问题、回答或成员")}
        ${listFilter("question-status","全部状态",uniqueOptions(t.interactions.map(q => q.status)))}`;
    }
    case "findings": {
      const rounds = new Map(t.findings.map(f => [f.wave_id || f.batch_id,roundText(t,f) || esc(f.batch_id)]));
      return `<h2>审查发现 ${count(t.findings.length)}</h2>${fieldSearch("finding-filter","搜索发现、编号或证据")}
        ${listFilter("severity","严重程度",uniqueOptions(t.findings.map(f => f.severity).sort()))}
        ${listFilter("round","全部轮次",[...rounds])}
        ${listFilter("finding-status","全部状态",uniqueOptions(t.findings.map(f => f.status)))}`;
    }
  }
}
function executionMatch(row) {
  return (!filterValue("execution-status") || row.group[0] === filterValue("execution-status")) &&
    rowMatches(row,filterValue("execution-filter"));
}
function personMatch(p) {
  return (!filterValue("person-status") || p.status === filterValue("person-status")) &&
    matches(filterValue("people-filter"),name(p),p.participant_id,p.session_id,p.platform,p.model,p.reasoning_effort,
      ...p.claims.flatMap(c => [c.role,label(c.role),c.claim_id]),...p.executions.map(e => e.execution_id));
}
function questionMatch(t,q) {
  return (!filterValue("question-status") || q.status === filterValue("question-status")) &&
    matches(filterValue("question-filter"),q.question,q.kind,label(q.kind),label(q.phase),q.interaction_id,q.created_by,
      name(t.by.agent.get(q.created_by)),JSON.stringify(q.answer),q.scope.ids,q.recommendation,...q.decisions.map(d => JSON.stringify(d.answer)));
}
function findingMatch(t,f) {
  return (!filterValue("finding-status") || f.status === filterValue("finding-status")) &&
    (!filterValue("severity") || f.severity === filterValue("severity")) &&
    (!filterValue("round") || (f.wave_id || f.batch_id) === filterValue("round")) &&
    matches(filterValue("finding-filter"),JSON.stringify(f),name(t.by.agent.get(f.source_participant_id)),label(f.status),roundText(t,f));
}
// 显式定位优先于冲突的筛选条件。轮询和普通编辑都不会清空输入。
function revealFilteredTarget(t) {
  const item = selectedObject(t,route.target);
  if (!item) return;
  const clear = (...keys) => keys.forEach(key => delete ui.filters[key]);
  if (route.view === "timeline" && item.e) {
    if (!item.e.started_at && !route.mode) route.mode = ui.timeline = "list";
    if (!executionMatch(item)) clear("execution-filter","execution-status");
  }
  if (route.view === "agents" && ["claim","agent"].includes(route.target.kind) && !personMatch(item.p || item))
    clear("people-filter","person-status");
  if (selectedId("question") && route.view === "questions" && !questionMatch(t,item)) clear("question-filter","question-status");
  if (selectedId("finding") && !findingMatch(t,item)) clear("finding-filter","finding-status","severity","round");
  if (selectedId("artifact") && !fileMatch(t,item)) clear("file-filter");
}

function renderList(t) {
  const area = $(".stage-area");
  const key = route.view + "-" + route.mode;
  if ($(".list-pane")?.dataset.list !== key) {
    area.innerHTML = `<div class="list-pane" data-list="${key}"><div class="list-tools"></div>
      <div class="work-list" data-scroll="${key}"></div></div>`;
  }
  paint($(".list-tools"),listTools(t));
  updateListResults(t);
}
function updateListResults(t) {
  const render = {timeline:timelineView, agents:agentView, questions:questionsView, findings:findingsView}[route.view];
  paint($(".work-list"),render(t));
}
function questionShortcut(q) {
  return q ? `<a class="question-link" href="${objectLink(task,"question",q.interaction_id)}" title="${esc(q.question)}">
    ${icon("message",14)}待确认${icon("arrow-up-right",12)}</a>` : "";
}
function executionTable(t,rows) {
  return `<div class="run-row columns"><span>阶段 / 编号</span><span>Agent / 职责</span><span>分工与批次</span><span>状态</span><span>开始时间</span></div>${
    rows.map(({p,e}) => {
      const agent = e.agent || p, q = waitingFor(t,e);
      const detail = [e.assignment && "分工 "+e.assignment,e.batch_id,e.round && "修复第 "+e.round+" 轮",
        t.previousAttempt.has(e.execution_id) && "重试"].filter(Boolean);
      return `<div class="run-row item-row" ${currentAttr(e.execution_id===selectedId("execution"))}>
        <a class="row-main" href="${localLink(t,ref("execution",e.execution_id))}">${label(e.phase)}<small>${esc(e.execution_id)}</small></a>
        <span>${esc(name(agent))} · ${label(e.role)}<small title="${esc(p.session_id)}">${esc(shortSession(p.session_id))}</small></span>
        <span>${esc(detail.join(" · ") || "—")}</span>
        <span>${q ? questionShortcut(q) : executionStatus(e)}</span>
        <span class="meta" title="${timestamp(e.started_at)}">${e.started_at ? shortDate(e.started_at) : "尚未开始"}</span>
      </div>`;
    }).join("")}`;
}

function overlapPeak(t,rows) {
  const points = [];
  for (const {e} of rows) {
    const a=Date.parse(e.started_at), b=Date.parse(e.finished_at || t.updated_at);
    if (b>a) points.push([a,1],[b,-1]);
  }
  let peak=0, current=0;
  for (const [,delta] of points.sort((a,b) => a[0]-b[0] || a[1]-b[1])) peak = Math.max(peak,current+=delta);
  return peak;
}
function timelineView(t) {
  const stages = route.mode === "stages";
  const all = t.rows.filter(executionMatch).sort((a,b) => (a.e.started_at || "Z").localeCompare(b.e.started_at || "Z"));
  const rows = all.filter(({e}) => e.started_at);
  const countPending = all.length - rows.length;
  const begin = Date.parse(t.created_at), end = Date.parse(t.updated_at);
  const span = Math.max(1,end-begin);
  const info = [
    stages ? t.visits.length+" 次进入" : route.mode === "list" ? all.length+" 条执行记录" : "峰值并行 "+overlapPeak(t,rows)+" 项",
    "截至 "+clockText(t.updated_at), !route.mode && "包含等待时间",
  ].filter(Boolean).join(" · ");
  const summary = `<div class="list-note"><span>${info}</span>
    ${countPending && !route.mode ? `<a class="more" href="${localLink(t,route.target,{mode:"list"})}">另有 ${countPending} 项未启动 ${icon("right",14)}</a>` : ""}
    ${!route.mode && rows.some(r => r.e.waits.length) ? '<span class="wait-key">等待 / 阻塞</span>' : ""}</div>`;
  if (!stages && !all.length) return empty(t.rows.length ? "没有匹配的执行记录" : "尚无执行记录");
  if (route.mode === "list") return summary + executionTable(t,all);
  if (!stages && !rows.length) return summary + empty("当前筛选下没有已启动的执行");
  const items = stages ? t.visits : rows;
  const scale = `<div class="time-row columns"><span>${stages?"阶段 / 进入次数":"阶段 / Agent"}</span><div class="tick-labels">
    ${[0,1,2,3,4].map(i => `<code>${duration((end-begin)*i/4)}</code>`).join("")}</div><span>跨度</span></div>`;
  const bar = (a,b,kind) => `<rect class="${kind}" x="${(a-begin)*1000/span}" y="5" width="${Math.max(2,(b-a)*1000/span)}" height="14" rx="3"/>`;
  return summary + scale + items.map(item => {
    const {p,e} = item;
    const start = stages ? item.at : e.started_at, finish = stages ? item.end : e.finished_at;
    const a = Date.parse(start), b = Date.parse(finish || t.updated_at);
    const target = stages ? stageRef(item) : ref("execution",e.execution_id);
    const isCurrent = stages ? route.target?.kind === "stage" && item === stageVisit(t,route.target) : selectedId("execution") === e.execution_id;
    const state = stages ? item.current ? t.lifecycle : "finished" : e.status;
    const [tone,,text] = visual(state);
    const barTone = !stages && blockedStatus.includes(e.status) && e.waits.length ? "active" : tone;
    const hint = stages ? "第 "+item.number+" 次 · #"+item.seq : esc(name(e.agent || p))+" · "+text;
    const info = stages ? item.wave_id : e.execution_id;
    const waiting = stages ? "" : e.waits.map(w => {
      const left = Math.max(a,Date.parse(w.start)), right = Math.min(b,Date.parse(w.end || t.updated_at));
      return right > left ? bar(left,right,"waiting-part") : "";
    }).join("");
    const q = !stages && waitingFor(t,e);
    const title = [info && esc(info),timestamp(start),finish ? timestamp(finish) : "未结束",text].filter(Boolean).join(" · ");
    return `<div class="time-row item-row" ${currentAttr(isCurrent)} title="${title}">
      <a class="row-main" href="${localLink(t,target)}">${label(stages ? item.phase : e.phase)}${!stages && e.assignment ? " · "+e.assignment : ""}
        ${!stages && e.round ? `<span class="round-tag">修复 ${e.round}</span>` : ""}
        ${!stages && t.previousAttempt.has(e.execution_id) ? '<span class="round-tag">重试</span>' : ""}<small class="cut">${hint}</small></a>
      ${Number.isFinite(a) && b>=a ? `<svg class="time-track ${barTone}" width="100%" height="24" viewBox="0 0 1000 24" preserveAspectRatio="none">
        ${bar(a,b,"span-bar")}${waiting}</svg>` : "<span>无时间记录</span>"}
      <span><code>${duration(b-a)}</code>${questionShortcut(q)}</span></div>`;
  }).join("");
}
function agentView(t) {
  const group = p => p.status === "working" ? 0 : p.status === "waiting_for_user" ? 1 : p.status === "waiting" ? 2 : 3;
  const people = t.people.filter(personMatch).sort((a,b) => group(a)-group(b));
  if (!people.length) return empty(t.people.length ? "没有匹配的成员" : "暂无登记成员");
  const selected = relatedPerson(t,route.target);
  return `<p class="list-note">按参与者列出最后登记的身份与职责，登记状态不代表会话在线。</p>
    <div class="person-row columns"><span>Agent / 会话 ID</span><span>平台 / 模型 · 思考</span><span>认领职责</span><span>当前执行 / 全部</span><span>登记状态</span></div>${
    people.map(p => {
      const active = p.executions.filter(e => t.active_executions.includes(e.execution_id));
      const roles = [...new Set(p.claims.map(c => c.role))].map(label).join("、");
      const pending = t.pending.find(q => q.created_by === p.participant_id || forQuestion(t,q).some(row => row.p === p));
      return `<div class="person-row item-row" ${currentAttr(p===selected)} data-person="${esc(p.participant_id)}">
        <a class="row-main assignee" href="${objectLink(t,"agent",p.participant_id)}">${avatar(p)}
          <span>${esc(name(p))}<small class="session-id" title="${esc(p.session_id)}">${esc(p.session_id || "会话未登记")}</small></span></a>
        <span>${esc(p.platform || "未登记")}<small>${esc(p.model || "未登记")} · ${esc(p.reasoning_effort || "未登记")}</small></span>
        <span>${roles || "未认领"}</span>
        <span>${active.length} / ${p.executions.length}${active.map(e => `<small>${label(e.phase)} · ${label(e.status)}</small>`).join("")}</span>
        <span>${pending && p.status==="waiting_for_user" ? questionShortcut(pending) : badge(p.status)}
        ${pending && p.status!=="waiting_for_user" ? questionShortcut(pending) : ""}</span>
      </div>`;
    }).join("")}`;
}
function answerText(q,answer=q.answer) {
  if (!answer) return "";
  const option = q.options.find(o => o.id === answer.option_id);
  return esc(answer.text || option?.label) || label(answer.option_id);
}
function questionsView(t) {
  const items = t.interactions.filter(q => questionMatch(t,q)).reverse();
  if (!items.length) return empty(t.interactions.length ? "没有匹配的交互记录" : "暂无用户交互");
  function group(title,rows) {
    if (!rows.length) return "";
    return `<h3 class="group-title">${title} ${rows.length}</h3>${rows.map(q => {
      const linked = forQuestion(t,q);
      return `<div class="question-row item-row ${isWaiting(q)?"pending":""}" ${currentAttr(selectedId("question")===q.interaction_id)}>
        <span>${badge(q.status)}</span>
        <a class="row-main" href="${objectLink(t,"question",q.interaction_id)}">${esc(q.question)}
        <small>${esc(q.interaction_id)} · ${label(q.kind)}${q.kind===q.phase?"":" · "+label(q.phase)} · ${who(t,q.created_by)}
          ${linked.length?" · "+linked.map(({e}) => esc(e.execution_id)).join("、"):""}</small>
          ${q.duplicate_of ? `<small>合并至 ${esc(q.duplicate_of)}</small>` : q.answer ? `<span class="excerpt">答复 · ${answerText(q)}</span>` : ""}</a>
        <time title="${timestamp(q.created_at)}">${shortDate(q.created_at)}</time>${icon("right",15)}
      </div>`;
    }).join("")}`;
  }
  return `<p class="list-note">本机只读，请在原会话中答复。已答轮数只统计主问题。</p>` +
    group("待确认",items.filter(isWaiting)) + group("历史记录",items.filter(q => !isWaiting(q)));
}
function severity(f) {
  const tone = ["P0","P1"].includes(f.severity) ? "error" : f.severity === "P2" ? "attention" : "idle";
  return `<span class="severity ${tone}">${icon("warn",13)}${esc(f.severity)}</span>`;
}
function findingLinks(t,f) {
  const {reports,fixes,checks} = findingRecords(t,f);
  const source = reports.find(m => m.execution_id === f.source_execution_id);
  const entries = [];
  if (source) entries.push([source,"来源报告"]);
  for (const m of [...fixes,...checks].sort((a,b) => a.timestamp.localeCompare(b.timestamp))) {
    const round = m.review_round ? "第 "+m.review_round+" 轮 · " : "";
    if (isResult(m)) entries.push([m,round+"修复结果"]);
    if (hasEvidence(m)) entries.push([t.by.artifact.get(evidenceId(m)),round+(isResult(m)?"测试记录":"复核证据")]);
  }
  if (!entries.length) return "";
  return `<div class="finding-links">${entries.map(([m,title]) =>
    `<a href="${objectLink(t,"artifact",artifactId(m))}">${icon("file-text",14)}${title}${icon("arrow-up-right",12)}</a>`).join("")}</div>`;
}
function findingsView(t) {
  const items = t.findings.filter(f => findingMatch(t,f));
  if (!items.length) return visibilityNote(t) + empty(t.findings.length ? "没有匹配的审查发现" : "暂无公开审查发现");
  return `<div class="finding-row columns"><span>级别</span><span>审查发现 / 来源</span><span>轮次与批次</span><span>状态</span></div>${
    items.map(f => `<div class="finding-row item-row" ${currentAttr(selectedId("finding")===f.finding_id)}>
      ${severity(f)}<a class="row-main" href="${objectLink(t,"finding",f.finding_id)}">${esc(f.title)}
        <small>${esc(f.finding_id)} · ${who(t,f.source_participant_id)} · ${label(f.category)}</small></a>
      <span>${roundText(t,f)}<small>${esc(f.batch_id)}</small></span><span>${badge(f.status)}</span>
    </div>${selectedId("finding")===f.finding_id ? findingLinks(t,f) : ""}`).join("")}`;
}

const fileGroups = [
  ["需求与设计",m => ["initial","requirement_versions","versions"].includes(m.type)],
  ["审查报告",m => m.type === "review_result"], ["汇总报告",m => m.type === "report"],
  ["实施与修复",isResult], ["测试与复核证据",m => m.type === "evidence"],
];
function fileMatch(t,m) {
  return matches(filterValue("file-filter"),artifactTitle(m),m.agent_name,m.execution_id,m.batch_id,m.wave_id,
    artifactId(m),roundText(t,m),m.body);
}
function renderFiles(t) {
  const groups = fileGroups.map(([title,test]) => {
    const items = t.artifacts.filter(m => test(m) && fileMatch(t,m));
    if (!items.length) return "";
    return `<h3>${title} ${items.length}</h3>${items.map(m => {
      const author = m.agent_name ? esc(m.agent_name) : m.participant_id && who(t,m.participant_id);
      const detail = [author,m.batch_id && esc(m.batch_id),m.wave_id && !m.batch_id && esc(m.wave_id)].filter(Boolean).join(" · ");
      return `<a href="${objectLink(t,"artifact",artifactId(m))}" ${currentAttr(ui.file===artifactId(m))}>
        ${icon(m.type==="evidence"?"clipboard-check":isReport(m)?"review":"file-text",15)}
        <span>${artifactTitle(m)}${detail ? `<small>${detail}</small>` : ""}</span></a>`;
    }).join("")}`;
  }).join("");
  paint($(".files"),groups || empty("无匹配文档"));
}
function evidenceDetails(t,m) {
  const tests = (m.tests || []).map(test => `<div class="evidence">
    ${badge(test.status)}<code>${esc(test.command)}</code><p>${esc(test.evidence)}</p>
    ${test.retests && t.by.execution.has(test.retests) ? objectRow(t,"execution",test.retests,"复测来源 · "+esc(test.retests)) : ""}</div>`);
  const verifications = (m.verifications || []).map(v => `<div class="evidence">
    ${badge(v.outcome)}${findingLink(t,v.finding_id)}<p>${esc(v.evidence)}</p></div>`);
  return tests.join("") + verifications.join("");
}
function readerBody(t,m) {
  const author = m.agent_name ? esc(m.agent_name) : who(t,m.participant_id);
  const meta = [author,m.timestamp && timestamp(m.timestamp),m.status && label(m.status),roundText(t,m),
    m.review_round > 0 && "修复第 "+m.review_round+" 轮",esc(m.wave_id),esc(m.batch_id),esc(m.message_id)].filter(Boolean);
  const source = m.type === "evidence" ? m.source : null;
  const extra = hasEvidence(m) && !source ? `<h3 class="evidence-title">
    ${objectRow(t,"artifact",evidenceId(m),m.tests?.length?"测试记录":"复核证据")}</h3>${evidenceDetails(t,m)}` : "";
  const detail = source ? evidenceDetails(t,m) + objectRow(t,"artifact",source.message_id,"来源 · "+artifactTitle(source)) :
    `<div class="prose">${markdown(m.body)}</div>`;
  return `<div class="paper">
    <div class="byline">${meta.join(" · ")}</div>
    ${m.participant_id ? `<div class="byline">${agentInfo(m)}${sessionInfo(t.by.agent.get(m.participant_id))}</div>` : ""}
    <div class="formatted">${detail}</div><pre id="source" hidden>${esc(m.body)}</pre>
    ${extra}</div>`;
}
function renderReader(t) {
  const area = $(".stage-area");
  if (!$(".reader")) {
    area.innerHTML = `<div class="reader">
      <aside class="explorer">${fieldSearch("file-filter","搜索文件或正文")}
        <nav class="files" aria-label="文档列表" data-scroll="files"></nav></aside>
      <article class="document">
        <div class="reader-tools"></div><div class="reading-area" tabindex="0"></div>
      </article></div>`;
  }
  renderFiles(t);
  const m = t.by.artifact.get(ui.file);
  const tools = $(".reader-tools"), reader = $(".reading-area");
  const changed = reader.dataset.id !== ui.file;
  if (changed) $(".reader").classList.remove("show-files");
  const toggle = `<button id="file-toggle" aria-label="文档目录" title="文档目录"
    aria-expanded="${$(".reader").classList.contains("show-files")}">${icon("folder",16)}目录</button>`;
  if (!m) {
    paint(tools,toggle);
    paint(reader,visibilityNote(t)+empty("暂无可阅读的公开文档"));
    return;
  }
  reader.dataset.id = ui.file;
  paint(tools,`${toggle}<h2 title="${artifactTitle(m)}" class="cut">${artifactTitle(m)}</h2>
    <button id="raw" aria-pressed="false">查看原文</button>
    ${toolButton('id="copy-source"',"复制原文","copy")}
    <a class="icon" href="${localLink(t,ref("artifact",ui.file),{expand:!route.expand})}"
      title="${route.expand?"退出专注阅读":"专注阅读"}" aria-label="${route.expand?"退出专注阅读":"专注阅读"}">${icon(route.expand?"x":"scan",16)}</a>`);
  const bodyChanged = paint(reader,visibilityNote(t)+readerBody(t,m));
  if (bodyChanged) {
    const source = $("#source");
    source.textContent = m.body;
    // 保留末尾空行的行盒，避免浏览器手动选择时吞掉原文的最后一个换行。
    if (m.body.endsWith("\n")) source.append(document.createElement("br"));
  }
  showRaw(!!ui.raw[ui.file],false);
  if (changed) reader.scrollTop = 0;
}
function showRaw(raw, save = true) {
  const reader = $(".reading-area");
  if (save) capture();
  ui.raw[ui.file] = raw;
  $("#source").hidden = !raw;
  $(".formatted").hidden = raw;
  $("#raw").textContent = raw ? "查看排版" : "查看原文";
  $("#raw").setAttribute("aria-pressed",raw);
  reader.dataset.scroll = "paper-"+ui.file+(raw?"-raw":"");
  if (save) reader.scrollTop = ui.positions[reader.dataset.scroll]?.[1] || 0;
}

function dockTools(t) {
  const logs = ui.dock === "logs";
  const options = logs ? executionGroups.filter(([key]) => t.rows.some(r => r.group[0] === key)) :
    [...new Map(t.activity.map(m => [m.type,eventStyle(m)[1]]))].sort(([a],[b]) => a.localeCompare(b));
  return `<button data-dock="events" aria-pressed="${!logs}">${icon("radio",16)}实时事件流 ${count("")}</button>
    <button data-dock="logs" aria-pressed="${logs}">${icon("terminal",16)}执行日志 ${count("")}</button>
    <div class="dock-filters">${fieldSearch("stream-filter","筛选记录")}
      ${listFilter(logs?"log-status":"event-kind",logs?"全部状态":"全部事件",options)}</div>
    ${toolButton('data-toggle="dock"',dockFolded()?"展开活动面板":"收起活动面板",dockFolded()?"chevron-up":"chevron-down")}`;
}
function consoleEntries(t) {
  const logs = ui.dock === "logs", term = filterValue("stream-filter");
  const kind = filterValue(logs?"log-status":"event-kind");
  const items = logs ? [...t.rows].sort((a,b) => (b.e.started_at || "").localeCompare(a.e.started_at || "")) : t.activity;
  const results = [];
  for (const item of items) {
    if (kind && kind !== (logs ? item.group[0] : item.type)) continue;
    const {p,e} = item;
    const person = p || t.by.agent.get(item.participant_id);
    const [tone,glyph,text] = logs ? visual(e.status) : [];
    const [symbol,title,color] = logs ? [glyph,text,tone] : eventStyle(item);
    const at = logs ? e.started_at : item.timestamp;
    const question = t.by.question.get(item.interaction_id);
    const decision = question?.decisions.find(d => d.decision_id === item.decision_id);
    const message = logs ? [esc(e.execution_id),label(e.phase),label(e.role),esc(e.failure || e.skip_reason || e.batch_id)].filter(Boolean).join(" · ") :
      esc(item.body?.length > 200 ? item.body.slice(0,200)+"…" : item.body) || (question ? esc(question.question)+(decision ? " · "+answerText(question,decision.answer) : "") :
        item.type === "claim" ? label(item.role)+" · "+esc(item.claim_id) : item.type === "open" ? esc(t.title) : label(item.phase));
    const author = logs ? esc(name(e.agent || p)) : eventAuthor(t,item);
    const key = logs ? e.execution_id : eventId(item);
    if (logs ? !rowMatches(item,term) : !matches(term,author,title,message,item.body,key,item.interaction_id,item.execution_id,
      item.participant_id,person?.session_id,item.batch_id,item.type,label(item.phase),label(item.role))) continue;
    const direct = logs || question || isResult(item) || isReport(item);
    const detail = logs ? objectLink(t,"execution",key) : direct ? eventLink(t,item) : localLink(t,ref("event",key));
    const related = direct ? detail : item.execution_id ? objectLink(t,"execution",item.execution_id) :
      item.claim_id ? objectLink(t,"claim",item.claim_id) : person ? objectLink(t,"agent",person.participant_id) : detail;
    const current = selectedId(logs?"execution":"event") === key;
    results.push(`<div class="console-row" data-entry="${esc(key)}" ${currentAttr(current)}>
      <a href="${detail}" class="row-main" title="${at?timestamp(at):""}">
        <code>${at?clockText(at):"尚未开始"}</code>
        <span class="event-kind ${color || "idle"}">${icon(symbol,14)}${title}</span><span class="cut">${author}</span>
        <span class="cut" title="${message}">${message}</span></a>
      ${detail!==related ? `<a class="jump" href="${related}" title="定位关联对象" aria-label="定位关联对象">${icon("arrow-up-right",14)}</a>` :
        icon("right",13)}</div>`);
  }
  return results.join("") || empty(term || kind ? "没有匹配的记录" : logs ? "暂无执行记录" : "暂无协作动态");
}
function updateDockResults(t) {
  paint($(".console-body"),consoleEntries(t));
}
function renderDock(t,refresh) {
  const list = $(".console-body");
  list.dataset.scroll = ui.dock;
  // 在历史中阅读时以第一条可见记录为锚点。停在顶部时让新事件自然出现。
  const y = list.getBoundingClientRect().top;
  const visible = refresh && list.scrollTop > 0 && !dockFolded() ?
    Array.from(list.children).find(el => el.getBoundingClientRect().bottom > y) : null;
  const offset = visible?.getBoundingClientRect().top;
  paint($(".dock-head"),dockTools(t));
  $('[data-dock="events"] .count').textContent = t.activity.length;
  $('[data-dock="logs"] .count').textContent = t.rows.length;
  updateDockResults(t);
  if (visible?.dataset.entry) {
    const anchor = Array.from(list.children).find(el => el.dataset.entry === visible.dataset.entry);
    if (anchor) ui.positions[ui.dock] = [0,list.scrollTop + anchor.getBoundingClientRect().top - offset];
  }
  if (!ui.positions[ui.dock]) list.scrollTop = 0;
}
