"use strict";

const $ = selector => document.querySelector(selector);
const page = $("#page");
const icons = {
  flow: "M8 2h8v5H8zM2 16h7v6H2zM15 16h7v6h-7zM12 7v5m-6.5 4v-4h13v4",
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  inbox: "M3 14l3-10h12l3 10v6H3zM3 14h5l2 3h4l2-3h5",
  file: "M14 2H5v20h14V7zM14 2v6h5M9 12h6m-6 4h5",
  refresh: "M20 10a8 8 0 1 0-2 8M20 4v6h-6",
  moon: "M20.6 14A9 9 0 0 1 10 3.4 9 9 0 1 0 20.6 14Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0ZM12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4",
  pulse: "M2 12h5l3-9 4 18 3-9h5",
  list: "M4 6h1m4 0h11M4 12h1m4 0h11M4 18h1m4 0h11",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6",
  right: "m9 6 6 6-6 6",
  back: "M21 12H3m7-7-7 7 7 7",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9-5v5l3 2",
  check: "m4 12 5 5L20 6",
  done: "M21 12a9 9 0 1 1-6-8.5M9 11l3 3 9-10",
  message: "M21 11.5a9 9 0 0 1-13 8L3 21l1.5-5a9 9 0 1 1 16.5-4.5ZM8 12h.1m3.9 0h.1m3.9 0h.1",
  users: "M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0Zm4-3a3.5 3.5 0 0 1 0 7m1 4a5 5 0 0 1 5 5v1",
  full: "m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5",
  design: "M4 20l1-5L17 3q1-1 2 0l2 2q1 1 0 2L9 19zM14 6l4 4M4 21h16",
  implement: "m7 7-5 5 5 5m10-10 5 5-5 5m-3-14-4 18",
  review: "M14 2H4v19h7M14 2v6h5V7l-5-5ZM8 9h3m-3 4h2m10 3a4 4 0 1 1-8 0 4 4 0 1 1 8 0Zm-1 3 3 3",
  "bug-review": "M7 8h10v7a5 5 0 0 1-10 0ZM9 8V6a3 3 0 0 1 6 0v2M7 11 3 8m4 6H2m5 3-4 3m14-9 4-3m-4 6h5m-5 3 4 3m-9-7v7",
  folder: "M3 5h7l2 3h9v12H3ZM3 11h18",
  warn: "M12 3 2 21h20ZM12 10v4m0 3v.3",
  pause: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM10 9v6m4-6v6",
};
function icon(name, size = 18) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
}

// 模板中的协议文本统一转义，报告只解释有限的 Markdown 排版，不加载外部资源。
function esc(value) {
  return String(value ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}
const labels = {
  entry: "范围确认",
  full: "完整流程", design: "方案设计", implement: "导入实施", review: "综合审查", "bug-review": "缺陷审查",
  requirements: "需求分析", design_review: "设计查漏", design_revision: "设计完善", design_approval: "设计审批",
  implementation: "开发实施", code_review: "代码审查", report: "汇总报告", fix_approval: "修复审批", fix: "问题修复",
  delivery_approval: "交付确认", done: "已交付", designer: "设计者", "design-reviewer": "设计查漏",
  implementer: "实施者", "design-auditor": "设计审计", "bug-reviewer": "缺陷审查", reporter: "报告人", fixer: "修复者",
  active: "进行中", paused: "已暂停", completed: "已完成", closed: "已关闭", working: "工作中", waiting: "等待中",
  released: "已释放", finished: "已结束", pending: "待开始", running: "执行中", waiting_for_user: "待确认",
  waiting_for_dependency: "等待依赖", submitted: "已提交", stop_requested: "等待停止", stopped: "已停止",
  cancelled: "已取消", stale: "已失效", failed: "失败", skipped: "已跳过", answered: "已回答", superseded: "已取代",
  duplicate: "已合并", claimed: "已认领", unclaimed: "待认领", collecting: "独立审查", discussing: "联合讨论",
  settled: "已汇合", open: "待处理", disputed: "有争议", withdrawn: "已撤回", accepted_for_fix: "待修复",
  fixed_pending_verification: "待复核", closed_verified: "已验证关闭", reported_only: "仅记录",
  dismissed: "已排除", deferred_by_user: "已延期", passed: "通过", not_run: "未执行",
  approve: "批准", reject: "拒绝", bug_only: "仅缺陷审查", clarification: "澄清", design_question: "设计问题",
  workflow_choice: "流程选择", fix_scope_approval: "修复范围审批", pause_confirmation: "暂停确认",
  decision_revision: "决定修订", claim_confirmation: "认领确认", close_confirmation: "关闭确认",
  initial: "初始需求", requirement_versions: "需求文档", versions: "设计文档",
  implementation_result: "实施记录", fix_result: "修复记录",
};
const gate = {
  awaiting_stop: "等待停止回执", invalidated_input: "输入已变化，需重新核对", limit_reached: "已达到修复轮数上限",
  awaiting_user: "等待用户确认", awaiting_host: "等待主持人认领", awaiting_conclusion: "等待主持人提交结论",
  awaiting_reviewers: "等待审查与讨论完成", awaiting_claim: "等待认领",
};
const label = key => esc(labels[key] || key || "—");
const count = n => `<span class="count">${n}</span>`;
const empty = message => `<div class="empty">${icon("inbox", 29)}${message}</div>`;
const pill = (title, tone = "") => `<span class="pill ${tone}">${title}</span>`;
const date = value => new Date(value).toLocaleString("zh-CN", {hour12:false});
const shortDate = value => new Date(value).toLocaleString("zh-CN", {month:"2-digit", day:"2-digit", hour:"2-digit", minute:"2-digit", hour12:false});
function relative(value) {
  const minutes = Math.floor((Date.now() - Date.parse(value)) / 60000);
  if (minutes < 1) return "刚刚";
  if (minutes < 60) return minutes + " 分钟前";
  if (minutes < 1440) return Math.floor(minutes / 60) + " 小时前";
  if (minutes < 10080) return Math.floor(minutes / 1440) + " 天前";
  return shortDate(value).split(" ")[0];
}
const time = value => `<time datetime="${esc(value)}" title="${esc(date(value))}">${relative(value)}</time>`;
function name(person) {
  return person?.agent_name || person?.platform || person?.participant_id || "未登记";
}
function agentInfo(person) {
  const platform = person.platform || "平台未登记";
  return esc([platform,person.model || "模型未登记","思考 "+(person.reasoning_effort || "未登记")].join(" · "));
}
function who(task, id) {
  return id ? esc(name(task.people.find(p => p.participant_id === id) || {participant_id:id})) : "系统";
}
function participantColor(person) {
  return "a" + ([...person.participant_id].reduce((s,c)=>s+c.codePointAt(0),0) % 6);
}
function shortSession(id) {
  if (!id) return "未登记";
  const chars = [...id];
  return chars.length <= 15 ? id : chars.slice(0,5).join("") + "…" + chars.slice(-9).join("");
}
function sessionInfo(person, compact = false) {
  if (!person) return "";
  const id = person.session_id;
  const value = compact ? shortSession(id) : id || "未登记";
  return `<span class="session-info">
    <code class="participant-tag ${participantColor(person)}" title="任务内参与者编号">${esc(person.participant_id)}</code>
    <span title="session_id · ${esc(id || "未登记")}">会话 ID <code class="session-value">${esc(value)}</code></span>
  </span>`;
}
function avatar(person) {
  const text = name(person);
  return `<span class="avatar ${participantColor(person)}" title="${esc(text)} · ${esc(person.participant_id)}">${esc([...text][0].toUpperCase())}</span>`;
}
function status(t) {
  const active = t.lifecycle === "active";
  let tone = active ? "jade" : t.lifecycle === "completed" ? "blue" : "";
  let title = label(t.lifecycle);
  if (active && t.gate === "awaiting_user") [tone, title] = ["amber", "待确认"];
  if (active && ["invalidated_input", "limit_reached", "awaiting_stop"].includes(t.gate)) [tone, title] = ["red", "需关注"];
  if (active && ["awaiting_claim", "awaiting_host"].includes(t.gate)) [tone, title] = ["violet", "待认领"];
  return pill(`<i></i>${title}`, tone);
}
function phase(t) {
  return t.entry_confirmed === false ? "范围确认" : label(t.phase);
}
function steps(t, compact = false) {
  const marks = flowStages(t).map((key, i) => {
    const current = t.entry_confirmed === false ? "entry" : t.phase;
    const visits = t.phase_entries[key] || 0;
    const starts = t.execution_starts[key] || 0;
    const state = current === key ? "current" : t.phases[key] === "completed" ? "completed" : visits ? "visited" : "pending";
    const mark = state === "completed" ? icon("check", 15) : i + 1;
    const visitsText = `进入 ${visits} 次`;
    const startsText = key === "entry" || key.endsWith("_approval") ? "用户确认" : `执行 ${starts} 次`;
    const claimed = !compact && !visits && t.claim_preview.by_phase[key]?.length;
    return compact ? `<i class="${state}" title="${label(key)} · ${visitsText} · ${startsText}"></i>` :
      `<li class="${state}"><a href="${taskLink(t,"flow",key)}"><b>${mark}</b><span>${label(key)}</span>
        <small class="${visits>1?"repeat":""}">${visitsText}</small><small>${startsText}</small>
        ${claimed?`<small class="reserved">提前认领 ${claimed}</small>`:""}</a></li>`;
  }).join("");
  return compact ? `<div class="segments" aria-hidden="true">${marks}</div>` : `<ol class="steps">${marks}</ol>`;
}
function reportTitle(item) {
  if (item.type === "report") return `汇总报告 · ${esc(item.report_id || item.message_id)}`;
  return `${label(item.role)}报告 · ${esc(item.execution_id)}`;
}
const isReport = m => ["report", "review_result"].includes(m.type);
const taskLink = (t, tab = "", id = "") => `#/task/${t.task_id}${tab && "/" + tab}${id && "/" + encodeURIComponent(id)}`;
function eventLink(t, m) {
  if (isReport(m)) return taskLink(t, "reports", m.message_id);
  if (m.interaction_id) return taskLink(t, "questions", m.interaction_id);
  if (m.execution_id && !m.message_id) return taskLink(t, "executions", m.execution_id);
  return taskLink(t, "activity", m.message_id);
}
function eventInfo(t, item) {
  const actions = {
    open: ["folder", "创建了任务"], claim: ["users", "认领了" + label(item.role) + "职责"],
    begin: ["pulse", "开始" + label(item.phase)], submit: ["file", "提交了" + label(item.phase) + "文档"],
    failed: ["pause", label(item.phase) + "执行失败"],
    report: ["file", "提交了汇总报告"], review_result: ["review", "提交了" + label(item.role) + "报告"],
    implementation_result: ["done", "提交了实施结果"], fix_result: ["done", "提交了修复结果"],
    answer: ["done", "登记了用户答复"], question: ["message", "发起了用户确认"],
    discussion: ["message", "提交了讨论意见"], disagreement: ["message", "提出了异议"],
    progress: ["pulse", "更新了" + label(item.phase) + "进度"], notification: ["message", "发布了通知"],
    stop_request: ["pause", "请求停止"], stop_ack: ["pause", "已确认停止"], user_decision: ["done", "登记了用户决定"],
    clarification_request: ["message", "发起了澄清"], clarification_response: ["message", "回复了澄清"],
  };
  const [symbol, action] = actions[item.type] || ["message", label(item.type)];
  const color = {message:"amber", file:"blue", users:"violet", review:"violet", pause:"red"}[symbol] || "jade";
  const author = item.agent_name ? esc(item.agent_name) : who(t, item.participant_id);
  return [`<span class="symbol ${color}">${icon(symbol, 16)}</span>`, `<strong>${author}</strong> ${action}`];
}
function recent(events) {
  if (!events.length) return empty("暂无协作动态");
  return `<div class="timeline">${events.map(([t, m]) => {
    const [symbol, text] = eventInfo(t, m);
    return `<a href="${eventLink(t, m)}">${symbol}<div><p>${text}</p><div class="meta"><span class="cut">${esc(t.title)}</span>${time(m.timestamp)}</div></div></a>`;
  }).join("")}</div>`;
}
const head = (title, end = "") => `<div class="section-head"><h2>${title}</h2>${end}</div>`;
const more = (href, text = "查看全部") => `<a class="more" href="${href}">${text}${icon("right", 14)}</a>`;
const search = hint => `<label class="search">${icon("search", 16)}<input type="search" id="search" placeholder="${hint}" aria-label="${hint}" value="${esc(query)}"></label>`;

let query = "", filter = "all", ascending = false;
const match = text => text.toLowerCase().includes(query.trim().toLowerCase());
function taskList(tasks) {
  const filtered = tasks.filter(t => (filter === "all" || filter === t.lifecycle) && match(t.title + " " + t.task_id));
  if (ascending) filtered.reverse();
  if (!filtered.length) return empty(tasks.length ? "没有符合条件的任务" : "当前项目还没有 Tea Flow 任务");
  return `<div class="task-grid columns"><span>任务名称</span><span>状态</span><span>当前阶段</span><span>参与成员</span>
    <button id="order" title="切换时间排序">最近更新 ${ascending ? "↑" : "↓"}</button><span></span></div>
    ${filtered.map(t => `<a class="task-grid row" href="${taskLink(t)}">
      <div class="task-name"><span class="type ${t.mode}" title="${label(t.mode)}">${icon(t.mode, 19)}</span>
        <div><h3 class="cut" title="${esc(t.title)}">${esc(t.title)}</h3><code>${esc(t.task_id)}</code></div></div>
      <div>${status(t)}</div><div class="stage">${phase(t)}${steps(t, true)}</div>
      <div class="stack">${t.people.slice(0,3).map(avatar).join("") || "—"}${t.people.length > 3 ? `<span class="avatar">+${t.people.length-3}</span>` : ""}</div>
      ${time(t.updated_at)}${icon("right", 16)}</a>`).join("")}`;
}
function summary(data) {
  const tasks = data.tasks;
  const metrics = [
    ["进行中任务", tasks.filter(t => t.lifecycle === "active").length, "active", "pulse"],
    ["待确认", tasks.flatMap(t => t.pending).length, "pending", "inbox"],
    ["已完成", tasks.filter(t => t.lifecycle === "completed").length, "completed", "done"],
    ["审查报告", tasks.flatMap(t => t.reports).length, "reports", "file"],
  ];
  return `<section class="hero">
    <h1>${esc(data.project)}</h1>
    <div class="metrics">${metrics.map(([title, n, key, symbol]) => `<a href="#/${key}">
      <span>${icon(symbol, 16)}${title}</span><b>${n}</b></a>`).join("")}</div></section>`;
}
function overview(data) {
  const events = data.tasks.flatMap(t => t.activity.map(m => [t, m]))
    .sort((a,b) => b[1].timestamp.localeCompare(a[1].timestamp)).slice(0,6);
  const filters = [["all","全部"],["active","进行中"],["paused","已暂停"],["completed","已完成"],["closed","已关闭"]];
  return `${summary(data)}<div class="overview">
    <section class="panel tasks">
      ${head("项目任务 " + count(data.tasks.length), search("搜索任务或 ID"))}
      <div class="filters">${filters.filter(([key]) => key === "all" || key !== "closed" || data.tasks.some(t => t.lifecycle === key))
        .map(([key,title]) => `<a href="#/${key === "all" ? "" : key}" class="${key===filter ? "selected" : ""}">${title}</a>`).join("")}</div>
      <div id="results">${taskList(data.tasks)}</div>
    </section>
    <aside class="panel">${head("近期动态",icon("pulse",20))}${recent(events)}</aside>
  </div>`;
}
function libraryRows(data, pending) {
  const items = data.tasks.flatMap(t => (pending ? t.pending : t.reports).map(m => ({
    task:t, event:m, title:pending ? esc(m.question) : reportTitle(m), at:pending ? m.created_at : m.timestamp,
  }))).filter(row => match(row.task.title + " " + row.title + " " + row.task.task_id))
    .sort((a,b) => b.at.localeCompare(a.at));
  if (!items.length) return empty(query ? "没有匹配的记录" : pending ? "没有待确认的问题" : "暂无公开审查报告");
  return items.map(({task:t, event:m, title, at}) => `<a class="entry" href="${eventLink(t,m)}">
    <span class="type ${pending ? "implement" : "review"}">${icon(pending ? "inbox" : "file")}</span>
    <div class="grow"><h3>${title}</h3><p class="meta">${esc(t.title)} · ${label(m.phase)} · ${who(t,m.created_by || m.participant_id)}</p></div>
    ${time(at)}${icon("right",16)}</a>`).join("");
}
function library(data, pending) {
  const n = data.tasks.flatMap(t => pending ? t.pending : t.reports).length;
  const hint = pending ? "请在原会话中答复，登记后可在此查看结果。" : "按提交时间排列，包含已公开的独立审查和历版汇总报告。";
  return `<div class="breadcrumb">${icon("folder",16)}${esc(data.project)}</div>
    <section class="panel library">${head((pending ? "待确认 " : "报告中心 ") + count(n),search(pending ? "搜索任务或问题" : "搜索任务或报告名"))}
    <p class="hint">${hint}</p><div id="results">${libraryRows(data,pending)}</div></section>`;
}

const executionGroups = [
  ["running", "执行中", ["running"], "jade"],
  ["waiting", "等待处理", ["waiting_for_user", "waiting_for_dependency", "stop_requested"], "amber"],
  ["pending", "待开始", ["pending"], "violet"],
  ["submitted", "已提交", ["submitted"], "blue"],
  ["failed", "失败", ["failed"], "red"],
  ["completed", "已完成", ["completed"], ""],
  ["other", "其他", [], ""],
];
function executions(tasks) {
  return tasks.flatMap(t => t.people.flatMap(p => p.executions.map(e => ({
    t, p, e, group:executionGroups.find(([, , values]) => values.includes(e.status)) || executionGroups.at(-1),
  })))).sort((a,b) => executionGroups.indexOf(a.group) - executionGroups.indexOf(b.group)
    || (b.e.started_at || "").localeCompare(a.e.started_at || ""));
}
function executionStatus({e,group}) {
  const status = e.status === "submitted" && e.discussion_done ? "已确认讨论" : label(e.status);
  return pill(`<i></i>${status}`,group[3]);
}
function executionRows(data) {
  const rows = executions(data.tasks).filter(({t,p,e,group}) =>
    (!route[1] || route[1] === group[0]) && match([t.title,t.task_id,name(e.agent || p),agentInfo(e.agent || p),p.participant_id,p.session_id,e.execution_id,
      e.role,label(e.role),label(e.phase),label(e.status),e.batch_id].join(" ")));
  if (!rows.length) return empty(query ? "没有匹配的执行" : "暂无执行记录");
  return `<div class="execution-grid columns"><span>任务与执行编号</span><span>Agent · 职责 / 模型 · 思考程度</span>
    <span>阶段与批次</span><span>执行状态</span><span>开始时间</span><span></span></div>
    ${rows.map(row => {
      const {t,p,e} = row;
      const agent = e.agent || p;
      return `<a class="execution-grid row" href="${taskLink(t,"executions",e.execution_id)}">
        <div><h3 class="cut">${esc(t.title)}</h3><code>${esc(e.execution_id)}</code></div>
        <div class="assignee">${avatar(agent)}<div><h3>${esc(name(agent))} · ${label(e.role)}</h3><div class="meta">${agentInfo(agent)}</div>
          ${sessionInfo(p,true)}</div></div>
        <div>${label(e.phase)}<div class="meta">${esc(e.batch_id || (e.assignment && "分工 "+e.assignment))}</div></div>
        <div>${executionStatus(row)}</div><div class="meta">${e.started_at ? shortDate(e.started_at) : "尚未开始"}</div>
        ${icon("right",16)}</a>`;
    }).join("")}`;
}
function projectExecutions(data) {
  const rows = executions(data.tasks);
  const filters = [["","全部",rows.length], ...executionGroups.map(group =>
    [group[0],group[1],rows.filter(r => r.group === group).length])];
  return `<div class="breadcrumb">${icon("folder",16)}${esc(data.project)}</div>
    <section class="panel tasks">
      ${head("执行情况",search("搜索任务、成员或会话 ID"))}
      <div class="filters">${filters.filter(([key,,n])=>!key || n || key === route[1]).map(([key,title,n])=>
        `<a class="${key===(route[1] || "")?"selected":""}" href="#/executions${key && "/"+key}">${title} ${n}</a>`).join("")}</div>
      <div id="results">${executionRows(data)}</div></section>`;
}
function executionList(t, selected, currentOnly = false) {
  const rows = executions([t]).filter(({e})=>!currentOnly || t.active_executions.includes(e.execution_id));
  if (currentOnly && !rows.length) return "";
  const title = currentOnly ? "当前执行" : "全部执行";
  return `<section class="panel">${head(title+" "+count(rows.length),currentOnly ? more(taskLink(t,"executions")) : "")}
    ${rows.map(row => {
      const {p,e} = row;
      const agent = e.agent || p;
      const messages = t.activity.filter(m=>m.execution_id===e.execution_id);
      const latest = messages.find(m=>m.type==="progress");
      const output = messages.find(m=>isReport(m) || m.tests);
      const question = t.interactions.find(q=>q.status==="waiting_for_user" && q.scope.kind==="execution"
        && q.scope.ids.includes(e.execution_id));
      const info = [e.execution_id,label(e.phase),e.batch_id,e.assignment && "分工 "+e.assignment,
        e.round && "修复第 "+e.round+" 轮"].filter(Boolean).join(" · ");
      const times = [e.started_at ? "开始于 "+date(e.started_at) : "尚未开始",e.finished_at && "结束于 "+date(e.finished_at)];
      const paths = e.write_paths || e.paths;
      return `<details class="member execution" ${selected===e.execution_id?'id="target" open':""}>
        <summary>${avatar(agent)}<div class="grow"><h3>${esc(name(agent))} · ${label(e.role)}</h3>
          <p class="agent-info">${agentInfo(agent)}</p>${sessionInfo(p)}<p class="meta">${esc(info)}</p>
          ${latest ? `<p class="excerpt cut">${esc(latest.body)}</p>` : ""}</div>${executionStatus(row)}${icon("right",15)}</summary>
        <div class="expanded">
          <p class="meta">${esc(times.filter(Boolean).join(" · "))}</p>
          ${e.agent && ["agent_name","model","reasoning_effort"].some(k=>p[k]!==agent[k]) ?
            `<p>上方为启动身份。当前登记为 ${esc(name(p))} · ${agentInfo(p)}</p>` : ""}
          ${paths?.length ? `<p>涉及路径 · ${esc(paths.join("、"))}</p>` : ""}
          ${e.retry_of ? more(taskLink(t,"executions",e.retry_of),"重试来源 · "+esc(e.retry_of)) : ""}
          ${e.failure || e.skip_reason ? `<p>原因 · ${esc(e.failure || e.skip_reason)}</p>` : ""}
          ${e.dependency_count ? `<p>等待 ${e.dependency_count} 条定向澄清回复</p>` : ""}
          ${question ? more(eventLink(t,question),esc(question.question)) : ""}
          ${latest ? more(eventLink(t,latest),"进度 · "+esc(latest.body)) : ""}
          ${output ? more(taskLink(t,isReport(output)?"reports":"docs",output.message_id),
            isReport(output)?reportTitle(output):"查看结果和测试证据") : ""}
          ${e.document_id ? more(taskLink(t,"docs",e.document_id),"查看提交文档") : ""}
        </div>
      </details>`;
    }).join("") || empty("尚未开始执行")}</section>`;
}

function detail(t, tab, selected) {
  if (tab === "flow") return flowPage(t,selected);
  const reports = t.activity.filter(isReport);
  const interactions = t.interactions.filter(q => q.status === "answered" && !q.duplicate_of);
  const pending = t.interactions.filter(q => q.status === "waiting_for_user");
  const tests = t.activity.filter(m => m.tests);
  const docs = [...tests, ...t.documents.slice().reverse()];
  const tabs = [
    ["overview","任务进度"],["executions","执行情况",t.people.reduce((n,p)=>n+p.executions.length,0)],
    ["activity","协作记录",t.activity.length],["reports","审查报告",reports.length],
    ["questions","用户交互",t.interactions.length],["findings","审查发现",t.findings.length],["docs","任务文档",docs.length],
  ];
  const current = tabs.some(([key]) => key === tab) ? tab : "overview";
  const stats = [["参与成员", t.people.length,"overview"],["已答交互",interactions.length+" 轮","questions"],
    ["审查报告",reports.length,"reports"],["修复轮次",t.fix_rounds_started+"/"+t.max_fix_rounds,"overview"]];
  let content;
  switch (current) {
    case "executions": content = executionList(t,selected); break;
    case "activity": content = activity(t,selected); break;
    case "questions": content = questions(t,selected); break;
    case "findings": content = findings(t); break;
    case "reports": content = reader(t, reports, current, selected); break;
    case "docs": content = reader(t, docs, current, selected); break;
    default: content = progress(t, pending, reports);
  }
  return `<a class="breadcrumb" href="#/">${icon("back",16)}返回项目总览</a>
    <div class="detail-title">
      <div><div class="title-line"><h1>${esc(t.title)}</h1>${status(t)}</div>
        <div class="meta"><code>${esc(t.task_id)}</code> · ${label(t.mode)} · 更新于 ${shortDate(t.updated_at)}</div></div>
      <div class="stats">${stats.map(([key,value,section]) =>
        `<a href="${taskLink(t,section)}"><span>${key}</span><b>${value}</b></a>`).join("")}</div>
    </div>
    <section class="panel progress">
      ${head("流程进度", `<div class="flow-actions"><span class="gate">${phase(t)}${reason(t)}</span>
        <a class="flow-open" href="${taskLink(t,"flow")}">${icon("flow",16)}展开完整流程图</a></div>`)}${steps(t)}
    </section>
    <nav class="tabs" aria-label="任务详情">${tabs.map(([key,text,n]) =>
      `<a href="${taskLink(t,key)}" class="${key===current ? "selected" : ""}">${text}${n === undefined ? "" : count(n)}</a>`).join("")}</nav>
    ${t.collecting ? '<p class="notice">独立审查尚未封口，相关报告、讨论和发现暂不可见。</p>' : ""}
    ${content}`;
}
function reason(t) {
  if (t.lifecycle !== "active") return " · " + label(t.lifecycle);
  if (t.discussion?.discussing && t.gate === "awaiting_reviewers") return " · 联合讨论中";
  const role = t.missing_role ? " · " + label(t.missing_role) : "";
  return t.gate ? " · " + esc(gate[t.gate] || t.gate) + role : "";
}
function members(t) {
  const people = t.people.map(p => {
    const roles = [...new Set(p.claims.map(c => c.role))].map(label).join("、") || "未认领职责";
    const current = p.executions.at(-1);
    const last = current ? `${label(current.phase)} · ${label(current.status)}` : "暂无执行";
    return `<details class="member">
      <summary>${avatar(p)}<div class="grow"><h3>${esc(name(p))} · ${roles}</h3>
        <div class="agent-info">${agentInfo(p)}</div>${sessionInfo(p)}</div>
        <span class="last">${last}</span>${pill(label(p.status), p.status==="working" ? "jade" : "")}${icon("right",15)}</summary>
      <div class="expanded"><p class="meta">最后登记于 ${date(p.updated_at)}</p>
        ${p.claims.map(c=>`<p>${label(c.role)}${c.assignment ? " · 分工 "+c.assignment : ""} · ${label(c.status)}</p>`).join("")}
        ${p.executions.map(e => more(taskLink(t,"executions",e.execution_id),
          `${esc(e.execution_id)} · ${label(e.role)} · ${label(e.phase)} · ${label(e.status)}`)).join("")}
      </div></details>`;
  }).join("");
  return `<section class="panel">${head("成员协作 " + count(t.people.length),more(taskLink(t,"activity"),"协作记录"))}
    ${people || empty("暂无参与成员")}</section>`;
}
function assignments(t) {
  const parts = t.repairs.length ? t.repairs : t.implementation?.assignments;
  if (!parts) return "";
  return `<section class="panel">${head(t.repairs.length ? "修复分工" : "实施分工")}
    ${parts.map(p=>`<div class="entry"><div class="grow">
      <h3>${p.assignment}. ${esc(p.name || p.finding_ids.join("、"))} · ${p.participant_id ? who(t,p.participant_id) : "待认领"}</h3>
      <p class="meta">${esc(p.paths.join(" · "))}</p></div>${pill(label(p.status))}</div>`).join("")}</section>`;
}
function reviews(t) {
  if (!t.batches.length) return "";
  const host = t.discussion;
  return `<section class="panel">${head("审查批次 " + count(t.batches.length))}
    ${host ? `<p class="hint">${label(host.role)}主持 · ${host.participant_id ? who(t,host.participant_id) : "待认领"}</p>` : ""}
    ${t.batches.slice().reverse().map(b => `<div class="entry">
      <div class="grow"><h3>${label(b.role)} · ${esc(b.batch_id)}</h3>
        <p class="meta">有效独立提交 ${b.independent}/${b.minimum} · 已认领 ${b.claimed} · 已提交 ${b.submitted} · 讨论中 ${b.discussing} · 缺 ${b.missing} 人</p>
        ${b.conclusion && !t.collecting ? more(taskLink(t,"activity",b.conclusion.message_id),"查看主持人结论") : ""}
      </div>${pill(label(b.state), t.active_batches.includes(b.batch_id) ? "jade" : "")}</div>`).join("")}
    </section>`;
}
function progress(t, pending, reports) {
  const facts = [
    ["创建时间",date(t.created_at)], ["设计版本",t.design_version ? "v"+t.design_version : "—"],
    ["审批记录",t.approval_id], ["代码快照",t.snapshot_id], ["完成修复",t.fix_rounds_completed+" 轮"],
    ["工作范围",t.scope.join("、") || "按需求及批准设计"],
  ];
  const waiting = pending.length ? `<section class="panel waiting">
    ${head("待确认 " + count(pending.length),more(taskLink(t,"questions")))}
    ${pending.map(q=>`<a class="entry" href="${eventLink(t,q)}"><span class="grow">${esc(q.question)}</span>${icon("right")}</a>`).join("")}</section>` : "";
  const limitations = t.risks.map(r=>`<p class="notice">${esc(r.execution_id)} · ${esc(r.test?.command)} · ${label(r.test?.status)} · ${esc(r.test?.evidence)}</p>`).join("");
  const latest = reports.slice(0,3).map(m => `<a class="entry" href="${eventLink(t,m)}">
    <span class="symbol blue">${icon("file",16)}</span>
    <div class="grow"><h3>${reportTitle(m)}</h3><div class="meta">${who(t,m.participant_id)} · ${shortDate(m.timestamp)}</div></div>${icon("right",16)}</a>`).join("");
  return `<div class="split">
    <div class="group">${waiting}${limitations}${executionList(t,null,true)}${assignments(t)}${members(t)}${reviews(t)}</div>
    <div class="group">
      <section class="panel">${head("最新报告", more(taskLink(t,"reports")))}${latest || empty("暂无公开审查报告")}</section>
      <section class="panel">${head("任务信息",more(taskLink(t,"docs"),"查看文档"))}
        <dl>${facts.map(([k,v])=>`<dt>${k}</dt><dd>${esc(v || "—")}</dd>`).join("")}</dl></section>
    </div></div>`;
}
function activity(t, selected) {
  return `<section class="panel">${head("协作时间线",count(t.activity.length))}
    <div class="timeline feed">${t.activity.map(m => {
      const [symbol, text] = eventInfo(t,m);
      const target = selected && m.message_id === selected;
      const body = isReport(m) ? more(eventLink(t,m), reportTitle(m)) : m.body ? `<p class="body">${esc(m.body)}</p>` : "";
      const question = m.interaction_id && t.interactions.find(q=>q.interaction_id === m.interaction_id);
      return `<article ${target ? 'id="target"' : ""}>${symbol}<div>
        <div class="event"><p>${text}</p><span class="meta">${shortDate(m.timestamp)}</span></div>
        ${body}${question ? more(eventLink(t,m),esc(question.question)) : ""}
        </div></article>`;
    }).join("")}</div></section>`;
}
function answer(q) {
  if (!q.answer) return "";
  const {text, option_id, ...rest} = q.answer;
  const option = q.options.find(o => o.id === option_id);
  const value = text || option?.label || labels[option_id] || option_id;
  return `<div class="answer"><b>用户答复</b> · ${esc(value)}
    ${Object.keys(rest).length ? `<pre>${esc(JSON.stringify(rest,null,2))}</pre>` : ""}</div>`;
}
function questions(t, selected) {
  return `<section class="panel">${head("用户交互")}
    <p class="hint">每条已答主问题计一轮。待确认、取消和合并记录单独展示。</p>
    ${t.interactions.slice().reverse().map(q => `<article class="record" ${q.interaction_id === selected ? 'id="target"' : ""}>
      <div class="event"><span class="meta">${esc(q.interaction_id)} · ${label(q.phase)} · ${who(t,q.created_by)} · ${shortDate(q.created_at)}</span>
        ${pill(label(q.status),q.status==="waiting_for_user"?"amber":"")}</div>
      <h3>${esc(q.question)}</h3>${q.recommendation ? `<p>建议 · ${esc(q.recommendation)}</p>` : ""}
      ${q.duplicate_of ? `<p>已合并至 ${esc(q.duplicate_of)}</p>` : answer(q)}
    </article>`).join("") || empty("暂无用户交互")}</section>`;
}
function findings(t) {
  return `<section class="panel">${head("审查发现", count(t.findings.length))}
    ${t.findings.map(f => `<details class="member">
      <summary>${pill(esc(f.severity),["P0","P1"].includes(f.severity) ? "red":"amber")}
        <div class="grow"><h3>${esc(f.title)}</h3><p class="meta">${esc(f.finding_id)} · ${who(t,f.source_participant_id)} · ${esc(f.batch_id)}</p></div>
        ${pill(label(f.status))}${icon("right",16)}</summary>
      <dl>${[["触发条件",f.scenario],["实际行为",f.actual],["预期行为",f.expected],["影响",f.impact],["建议",f.suggestion],
        ["验证",f.verification],["修复记录",f.fix_evidence],["证据",JSON.stringify(f.evidence)]].filter(([,v])=>v)
        .map(([k,v])=>`<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl></details>`).join("") || empty("暂无公开审查发现")}</section>`;
}

function markdown(text) {
  const inline = line => esc(line).replace(/\x60([^\x60]+)\x60|\*\*([^*]+)\*\*/g,
    (_, code, strong) => code ? `<code>${code}</code>` : `<strong>${strong}</strong>`);
  let html = "", fence = "", list = false;
  for (const line of text.split(/\r?\n/)) {
    const bullet = line.match(/^\s*[-*+] +(.+)/);
    const heading = line.match(/^(#{1,6}) +(.+)/);
    if (list && !bullet) {html += "</ul>"; list = false;}
    if (fence) {
      if (line.startsWith(fence)) {html += "</code></pre>"; fence = "";}
      else html += esc(line) + "\n";
    } else if (/^(\x60{3}|~~~)/.test(line)) {
      fence = line.slice(0,3);
      html += "<pre><code>";
    } else if (bullet) {
      if (!list) html += "<ul>";
      list = true;
      html += `<li>${inline(bullet[1])}</li>`;
    } else if (heading) {
      const level = Math.min(heading[1].length + 1, 4);
      html += `<h${level}>${inline(heading[2])}</h${level}>`;
    } else if (line.startsWith("> ")) html += `<blockquote>${inline(line.slice(2))}</blockquote>`;
    else if (line.trim()) html += `<p>${inline(line)}</p>`;
  }
  return html + (list ? "</ul>" : "") + (fence ? "</code></pre>" : "");
}
function reader(t, items, tab, selected) {
  if (!items.length) return `<section class="panel">${empty("暂无公开审查报告")}</section>`;
  const id = m => m.message_id || m.id;
  const title = m => isReport(m) ? reportTitle(m) : label(m.type) + (m.version ? " v" + m.version : "");
  const byline = m => [m.agent_name ? esc(m.agent_name) : who(t,m.participant_id),
    m.timestamp && shortDate(m.timestamp)].filter(Boolean).join(" · ");
  const current = items.find(m => id(m) === selected) || items[0];
  const info = [current.wave_id,current.batch_id,current.message_id,
    current.review_round > 0 ? "第 "+current.review_round+" 轮修复" : null].filter(Boolean).map(esc);
  const tests = (current.tests || []).map(test => `<div class="answer">${pill(label(test.status))}
    <code>${esc(test.command)}</code><p>${esc(test.evidence)}</p></div>`).join("");
  return `<div class="reader">
    <nav class="panel files" aria-label="文档列表">${items.map(m=>`<a href="${taskLink(t,tab,id(m))}"
      class="${m===current?"chosen":""}">${icon("file",17)}<div><h3>${title(m)}</h3>
      <div class="meta">${byline(m)}</div></div></a>`).join("")}</nav>
    <article class="panel paper">
      ${head(title(current), '<button id="raw" aria-pressed="false">查看原文</button>')}
      <p class="meta">${[byline(current),...info,current.status && label(current.status)].filter(Boolean).join(" · ")}</p>
      ${current.participant_id ? `<p class="agent-info">${agentInfo(current)}</p>
        ${sessionInfo(t.people.find(p=>p.participant_id===current.participant_id))}` : ""}
      <div class="prose">${markdown(current.body)}</div>
      <pre id="source" hidden>${esc(current.body)}</pre>
      ${tests ? `<h2>测试记录</h2>${tests}` : ""}
    </article></div>`;
}

let data, route, source, controller;
const links = [["","grid","项目总览"],["executions","pulse","执行情况"],["pending","inbox","待确认"],["reports","file","报告中心"]];
function render() {
  const [section, , tab, selected] = route;
  const current = links.find(([key])=>key===(section==="task" && tab==="executions" ? tab : section)) || links[0];
  $("#navigation").innerHTML = links.map(([key,symbol,text]) =>
    `<a href="#/${key}" ${current[0]===key ? 'aria-current="page"' : ""}>${icon(symbol,17)}${text}</a>`).join("");
  if (!data) return;
  document.title = (section === "task" ? data.title : current[2]) + " · Tea Flow";
  page.innerHTML = section === "task" ? detail(data, tab, selected)
    : section === "executions" ? projectExecutions(data)
    : current[0] ? library(data,section === "pending") : overview(data);
  if (section === "task" && tab === "flow") mountFlow(data,selected);
  else window.onresize=null;
  // 窄屏上只移动各自的横向滚动区域，避免当前步骤和报告选项出现在屏幕外。
  for (const selector of [".steps .current", ".tabs .selected", ".files .chosen"]) {
    const item = $(selector);
    if (!item) continue;
    const box = item.parentElement;
    box.scrollLeft = item.getBoundingClientRect().left - box.getBoundingClientRect().left
      + (item.clientWidth - box.clientWidth) / 2;
  }
}
function feedback(errors, failed = false) {
  $("#alerts").innerHTML = errors.map(text => `<p class="notice">${icon("warn",16)}${esc(text)}</p>`).join("");
  $("#sync").classList.toggle("failed",failed);
  $("#sync").textContent = failed ? "同步失败" : "已同步 " + new Date().toLocaleTimeString("zh-CN",{hour12:false});
}
async function load(navigate = false) {
  if (controller) controller.abort();
  controller = new AbortController();
  const {signal} = controller;
  const [section, id] = route;
  const url = section === "task" ? "/api/tasks/" + encodeURIComponent(id) : "/api/tasks";
  if (source !== url) {
    data = null;
    source = url;
    page.innerHTML = empty("正在读取任务…");
    render();
  }
  $("#refresh").classList.add("busy");
  try {
    const response = await fetch(url, {signal});
    const next = await response.json();
    if (!response.ok) throw new Error(next.message);
    const warnings = next.warnings || next.errors.map(e => e.task_id + " · " + e.message);
    feedback(warnings);
    // 数据不变时保留输入焦点、滚动位置、展开的成员信息和原文选择。
    if (navigate || JSON.stringify(next) !== JSON.stringify(data)) {
      const typing = document.activeElement === $("#search");
      data = next;
      render();
      if (typing) $("#search")?.focus();
    } else {
      document.querySelectorAll("time").forEach(el => el.textContent = relative(el.dateTime));
    }
    if (navigate) {
      if ($("#target")) $("#target").scrollIntoView({block:"center"});
      else window.scrollTo(0,0);
    }
  } catch (error) {
    if (error.name === "AbortError") return;
    const message = error instanceof TypeError ? "无法连接本机服务，请确认 tea-flow web 仍在运行。" : error.message;
    feedback([message + (data ? " 当前显示上次读取的数据。" : "")], true);
    if (!data) page.innerHTML = `<a class="breadcrumb" href="#/">${icon("back")}返回项目总览</a>`;
  } finally {
    if (!signal.aborted) $("#refresh").classList.remove("busy");
  }
}
function navigate() {
  route = location.hash.slice(2).split("/");
  query = "";
  filter = ["active","completed","paused","closed"].includes(route[0]) ? route[0] : "all";
  load(true);
}
function updateResults() {
  if (route[0] === "executions") {
    $("#results").innerHTML = executionRows(data);
    return;
  }
  $("#results").innerHTML = ["pending","reports"].includes(route[0]) ? libraryRows(data,route[0]==="pending") : taskList(data.tasks);
}
function theme(dark) {
  document.documentElement.classList.toggle("dark",dark);
  $("#theme").innerHTML = icon(dark ? "sun" : "moon",19);
  $("#theme").title = dark ? "切换浅色模式" : "切换深色模式";
}
page.addEventListener("input",event => {
  if (event.target.id === "search") {query = event.target.value; updateResults();}
});
page.addEventListener("click",event => {
  if (event.target.id === "order") {ascending = !ascending; updateResults();}
  if (event.target.id === "raw") {
    const raw = $("#source").hidden;
    $("#source").hidden = !raw;
    $(".prose").hidden = raw;
    event.target.textContent = raw ? "查看排版" : "查看原文";
    event.target.setAttribute("aria-pressed",raw);
  }
});
$("#theme").onclick = () => theme(!document.documentElement.classList.contains("dark"));
$("#refresh").innerHTML = icon("refresh",19);
$("#refresh").onclick = () => load();
window.addEventListener("hashchange",navigate);
setInterval(() => {if (!document.hidden && !$("#refresh").classList.contains("busy")) load();}, 10000);
theme(matchMedia("(prefers-color-scheme: dark)").matches);
navigate();
