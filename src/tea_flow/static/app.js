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
/* Lucide Icons
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

MIT License

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
const symbols = {
  "workflow": '<rect width="8" height="8" x="3" y="3" rx="2" /><path d="M7 11v4a2 2 0 0 0 2 2h4" /><rect width="8" height="8" x="13" y="13" rx="2" />',
  "chart-no-axes-gantt": '<path d="M6 5h12" /><path d="M4 12h10" /><path d="M12 19h8" />',
  "bot": '<path d="M12 8V4H8" /><rect width="16" height="12" x="4" y="8" rx="2" /><path d="M2 14h2" /><path d="M20 14h2" /><path d="M15 13v2" /><path d="M9 13v2" />',
  "terminal": '<path d="M12 19h8" /><path d="m4 17 6-6-6-6" />',
  "scan": '<path d="M3 7V5a2 2 0 0 1 2-2h2" /><path d="M17 3h2a2 2 0 0 1 2 2v2" /><path d="M21 17v2a2 2 0 0 1-2 2h-2" /><path d="M7 21H5a2 2 0 0 1-2-2v-2" />',
  "arrow-up-right": '<path d="M7 7h10v10" /><path d="M7 17 17 7" />',
  "panel-right": '<rect width="18" height="18" x="3" y="3" rx="2" /><path d="M15 3v18" />',
  "chevron-down": '<path d="m6 9 6 6 6-6" />',
  "chevron-left": '<path d="m15 18-6-6 6-6" />',
  "chevrons-up-down": '<path d="m7 15 5 5 5-5" /><path d="m7 9 5-5 5 5" />',
  "x": '<path d="M18 6 6 18" /><path d="m6 6 12 12" />',
  "copy": '<rect width="14" height="14" x="8" y="8" rx="2" ry="2" /><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2" />',
  "plus": '<path d="M5 12h14" /><path d="M12 5v14" />',
  "minus": '<path d="M5 12h14" />',
  "focus": '<circle cx="12" cy="12" r="3" /><path d="M3 7V5a2 2 0 0 1 2-2h2" /><path d="M17 3h2a2 2 0 0 1 2 2v2" /><path d="M21 17v2a2 2 0 0 1-2 2h-2" /><path d="M7 21H5a2 2 0 0 1-2-2v-2" />',
  "radio": '<path d="M16.247 7.761a6 6 0 0 1 0 8.478" /><path d="M19.075 4.933a10 10 0 0 1 0 14.134" /><path d="M4.925 19.067a10 10 0 0 1 0-14.134" /><path d="M7.753 16.239a6 6 0 0 1 0-8.478" /><circle cx="12" cy="12" r="2" />',
  "git-branch": '<path d="M15 6a9 9 0 0 0-9 9V3" /><circle cx="18" cy="6" r="3" /><circle cx="6" cy="18" r="3" />',
  "circle-check": '<circle cx="12" cy="12" r="10" /><path d="m16 9-5.5 5.5L8 12" />',
  "circle-dashed": '<path d="M10.1 2.182a10 10 0 0 1 3.8 0" /><path d="M13.9 21.818a10 10 0 0 1-3.8 0" /><path d="M17.609 3.721a10 10 0 0 1 2.69 2.7" /><path d="M2.182 13.9a10 10 0 0 1 0-3.8" /><path d="M20.279 17.609a10 10 0 0 1-2.7 2.69" /><path d="M21.818 10.1a10 10 0 0 1 0 3.8" /><path d="M3.721 6.391a10 10 0 0 1 2.7-2.69" /><path d="M6.391 20.279a10 10 0 0 1-2.69-2.7" />',
  "circle-pause": '<circle cx="12" cy="12" r="10" /><line x1="10" x2="10" y1="15" y2="9" /><line x1="14" x2="14" y1="15" y2="9" />',
  "loader-circle": '<path d="M21 12a9 9 0 1 1-6.219-8.56" />',
  "lock-keyhole": '<circle cx="12" cy="16" r="1" /><rect x="3" y="10" width="18" height="12" rx="2" /><path d="M7 10V7a5 5 0 0 1 10 0v3" />',
  "file-code": '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" /><path d="M14 2v5a1 1 0 0 0 1 1h5" /><path d="M10 12.5 8 15l2 2.5" /><path d="m14 12.5 2 2.5-2 2.5" />',
  "file-text": '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" /><path d="M14 2v5a1 1 0 0 0 1 1h5" /><path d="M10 9H8" /><path d="M16 13H8" /><path d="M16 17H8" />',
  "clipboard-check": '<rect width="8" height="4" x="8" y="2" rx="1" ry="1" /><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" /><path d="m9 14 2 2 4-4" />',
  "messages-square": '<path d="M16 10a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 14.286V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" /><path d="M20 9a2 2 0 0 1 2 2v10.286a.71.71 0 0 1-1.212.502l-2.202-2.202A2 2 0 0 0 17.172 19H10a2 2 0 0 1-2-2v-1" />',
  "shield-check": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" /><path d="m9 12 2 2 4-4" />',
  "clock-3": '<circle cx="12" cy="12" r="10" /><path d="M12 6v6h4" />',
  "play": '<path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z" />',
  "chevron-up": '<path d="m18 15-6-6-6 6" />',
};
function icon(name, size = 18) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${symbols[name] || `<path d="${icons[name]}"/>`}</svg>`;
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
        .map(([key,title]) => `<a href="#/${key === "all" ? "overview" : key}" class="${key===filter ? "selected" : ""}">${title}</a>`).join("")}</div>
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
  return `<a class="breadcrumb" href="${taskLink(t,"graph")}">${icon("back",16)}返回指挥中心</a>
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

// 三种视图只改变同一份任务快照的展示方式。选中项保存协议编号，不保留上次轮询的对象。
const workViews=[["graph","workflow","Graph"],["timeline","chart-no-axes-gantt","Timeline"],["agents","bot","Agent"]];
const inCenter=()=>route[0]==="task" && workViews.some(([key])=>key===route[2]);
let center={},project;
const narrowScreen=matchMedia("(max-width: 970px)");
narrowScreen.addEventListener("change",()=>{
  center.inspect=null;
  if(inCenter() && data?.task_id===route[1])render();
});
const clockText=value=>new Date(value).toLocaleTimeString("zh-CN",{hour12:false,hour:"2-digit",minute:"2-digit",second:"2-digit",fractionalSecondDigits:3});

function chooseTask(tasks) {
  return tasks.find(t=>t.task_id===center.task) ||
    tasks.find(t=>t.lifecycle==="active" && t.people.some(p=>p.executions.some(e=>e.status==="running"))) ||
    tasks.find(t=>t.lifecycle==="active") || tasks[0];
}

const streamTypes={
  open:["folder","创建任务"], claim:["users","认领职责"],begin:["play","开始执行"],
  question:["message","用户确认","attention"], answer:["circle-check","用户答复","success"],
  progress:["pulse","进度更新","active"],notification:["radio","通知","reserved"],
  implementation_result:["circle-check","提交实施","success"],fix_result:["circle-check","提交修复","success"],
  review_result:["review","独立审查","reserved"],report:["file","汇总报告","reserved"],
  submit:["file","提交文档","success"],failed:["warn","执行失败","error"],discussion:["messages-square","讨论意见"],
};
function consoleEntries(t) {
  const logs=center.dock==="logs";
  const term=center.term.trim().toLowerCase();
  const rows=logs?executions([t]).sort((a,b)=>(b.e.started_at||"").localeCompare(a.e.started_at||"")):t.activity;
  const results=[];
  for (const item of rows) {
    const {e,p}=item;
    const person=logs?e.agent || p:t.people.find(p=>p.participant_id===item.participant_id);
    const [tone,symbol,title]=logs?nodeStyle({state:e.status}):[];
    const [glyph,text,color]=logs?[symbol,title,tone]:streamTypes[item.type] || ["message",label(item.type),""];
    const timestamp=logs?e.started_at:item.timestamp;
    const question=item.interaction_id && t.interactions.find(q=>q.interaction_id===item.interaction_id);
    const id=logs?e.execution_id:item.execution_id;
    const message=logs?[e.execution_id,label(e.phase),label(e.role),e.failure || e.skip_reason || e.batch_id].filter(Boolean).join(" · "):
      item.body || question?.question || (item.type==="claim"?label(item.role):item.type==="open"?t.title:labels[item.phase] || item.phase || "");
    const author=item.agent_name || (person?name(person):"系统");
    if(![author,text,message,id,p?.session_id || person?.session_id].join(" ").toLowerCase().includes(term))continue;
    const href=logs?taskLink(t,"executions",id):eventLink(t,item);
    const action=id?`data-execution="${esc(id)}"`:person && !question?`data-person="${esc(person.participant_id)}"`:"";
    results.push(`<a class="console-row" href="${href}" ${action} title="${esc(message)}">
      <code title="${timestamp?date(timestamp):""}">${timestamp?clockText(timestamp):"尚未开始"}</code>
      <span class="event-kind ${color}">${icon(glyph,14)}${text}</span><span class="cut">${esc(author)}</span>
      <span class="cut">${esc(message)}</span>${icon("right",13)}</a>`);
  }
  return results.join("") || empty(center.term?"没有匹配的记录":logs?"暂无执行记录":"暂无协作动态");
}
function consoleDock(t) {
  return `<div class="dock-head">
    <button data-dock="events" aria-pressed="${center.dock==="events"}">${icon("radio",16)}实时事件流 ${count(t.activity.length)}</button>
    <button data-dock="logs" aria-pressed="${center.dock==="logs"}">${icon("terminal",16)}执行日志 ${count(executions([t]).length)}</button>
    <label class="search">${icon("search",14)}<input type="search" id="stream-filter" placeholder="筛选记录" aria-label="筛选记录" value="${esc(center.term)}"></label>
    <button class="icon" data-toggle="dock" title="${center.folded?"展开":"收起"}日志" aria-label="${center.folded?"展开":"收起"}日志">
      ${icon(center.folded?"chevron-up":"chevron-down",16)}</button>
    </div><div class="console-body">${consoleEntries(t)}</div>`;
}

function taskMenu(t,view) {
  return `<details class="task-menu"><summary title="切换任务 · ${esc(t.task_id)}">
    ${icon("full",19)}<h1 class="cut">${esc(t.title)}</h1>${icon("chevrons-up-down",15)}</summary>
    <div class="switcher">
      <label class="search">${icon("search",15)}<input type="search" id="task-filter" placeholder="搜索任务或 ID" aria-label="搜索任务或 ID"></label>
      <div class="choices">${project.tasks.map(task=>`<a href="${taskLink(task,view)}" data-task="${esc(task.task_id)}"
        aria-current="${task.task_id===t.task_id}"><span class="cut">${esc(task.title)}</span>${status(task)}</a>`).join("")}</div>
      <a href="#/overview">${icon("grid",14)}项目总览${icon("right",14)}</a>
    </div></details>`;
}

function currentNode(items) {
  const current=items.filter(item=>item.v.current);
  return current.find(item=>item.state==="running") || current.find(item=>blockedStatus[item.state]) || current[0];
}
function workspace(t,view) {
  if (center.task!==t.task_id)center={task:t.task_id,dock:"events",term:"",peopleQuery:"",inspect:null};
  const columns=workspaceColumns(t);
  const items=columns.flat();
  const selected=items.find(item=>item.key===center.key) || currentNode(items);
  const person=t.people.find(p=>p.participant_id===center.person) || selected.person || t.people[0];
  const context=view==="agents" && person && person!==selected.person ?
    {person,agent:person,v:currentNode(items).v,symbol:"bot",state:person.status} : selected;
  const show=center.inspect ?? !narrowScreen.matches;
  return `<div class="workspace ${show?"inspect-open":""} ${center.folded?"folded":""}">
    <div class="workspace-bar">
      <div class="task-switch">${taskMenu(t,view)}${status(t)}</div>
      <nav class="view-switch" aria-label="工作台视图">
        ${workViews.map(([key,symbol,text])=>`<a href="${taskLink(t,key)}" ${view===key?'aria-current="page"':""}>${icon(symbol,16)}${text}</a>`).join("")}
      </nav>
      <div class="workspace-actions"><a href="${taskLink(t)}">任务详情 ${icon("arrow-up-right",15)}</a>
        <button class="icon" data-toggle="inspector" aria-pressed="${show}" aria-label="切换检查器" title="切换检查器">${icon("panel-right",17)}</button></div>
    </div>
    <div class="stage-area">${view==="graph"?workspaceGraph(t,columns,selected):view==="timeline"?
      workspaceTimeline(t,context):workspaceAgents(t,context)}</div>
    <aside class="context-panel" aria-label="上下文检查器">${contextPanel(t,context,view)}</aside>
    <section class="console" aria-label="事件与执行日志">${consoleDock(t)}</section>
    <div class="status-bar">
      <span>${icon("folder",14)}${esc(project.project)}</span>
      <span>${icon("bot",14)}${t.people.length} 个 Agent</span>
      <span>${icon("git-branch",13)}${phase(t)}${reason(t)}</span>
      <span>${icon("lock-keyhole",13)}${offline?"离线演示 · 模拟数据":"本机只读 · 每 10 秒刷新"}</span>
    </div>
  </div>`;
}

function filterPeople() {
  const rows=page.querySelectorAll(".person-row[data-person]");
  for(const row of rows)row.hidden=!row.dataset.identity.toLowerCase().includes(center.peopleQuery.trim().toLowerCase());
  $("#no-people").hidden=Array.from(rows).some(row=>!row.hidden);
}
function mountWorkspace(t,view) {
  if (view==="graph")fitGraph();
  if (view==="agents")filterPeople();
  const active=$('.work-list [aria-pressed="true"]');
  if(active)active.scrollIntoView({block:"nearest",inline:"nearest"});
  const work=$(".workspace");
  work.oninput=event=>{
    const {id,value}=event.target;
    if(id==="stream-filter"){
      center.term=value;
      $(".console-body").innerHTML=consoleEntries(t);
    }
    if(id==="people-filter"){center.peopleQuery=value; filterPeople();}
    if(id==="task-filter")for(const row of work.querySelectorAll("[data-task]"))
      row.hidden=!(row.textContent+" "+row.dataset.task).toLowerCase().includes(value.trim().toLowerCase());
  };
  work.onclick=event=>{
    const control=event.target.closest("button,a");
    if(!control || event.ctrlKey || event.metaKey || event.shiftKey)return;
    const {node,execution,person,toggle,scale,dock,shift}=control.dataset;
    if(control.hasAttribute("data-task"))$(".task-menu").open=false;
    if(narrowScreen.matches && control.closest(".view-switch"))center.inspect=false;
    if(control.dataset.copy) {
      navigator.clipboard.writeText(control.dataset.copy).then(()=>{
        control.innerHTML=icon("check",14);
        setTimeout(()=>control.innerHTML=icon("copy",13),1300);
      }).catch(()=>control.title="复制失败，请手动选择文本");
      return;
    }
    if(scale && scale!=="now"){
      const svg=$(".topology");
      const ratio=svg.width.baseVal.value/svg.viewBox.baseVal.width;
      center.scale=scale==="fit"?Math.min(svg.parentElement.clientWidth/svg.viewBox.baseVal.width,svg.parentElement.clientHeight/svg.viewBox.baseVal.height)
        :scale==="reset"?1:Math.max(.25,Math.min(2.2,ratio+(scale==="in" ? .15 : -.15)));
      fitGraph();
      return;
    }
    if(toggle==="inspector")center.inspect=!work.classList.contains("inspect-open");
    else if(toggle==="dock")center.folded=!center.folded;
    else if(dock){center.dock=dock;center.folded=false;}
    else if(scale==="now"){center.start=center.scale=center.person=center.key=center.execution=null;}
    else if(node || person || execution || shift){
      center.execution=execution || (node && center.execution);
      const columns=workspaceColumns(t),items=columns.flat();
      let item;
      if(shift) {
        center.start+=Number(shift);
        item=columns[center.start+(shift==="1"?3:0)][0];
      } else if(person){
        const matches=items.filter(i=>i.person?.participant_id===person);
        item=matches.findLast(i=>i.row) || matches[0];
      } else item=items.find(i=>node?i.key===node:i.row?.e.execution_id===execution);
      if(!item && !person)return;
      event.preventDefault();
      center.person=person || item.person?.participant_id;
      center.key=item?.key;
      if(!shift)center.inspect=true;
      if((person && view!=="agents") || (execution && view==="agents")) {
        if(person)center.peopleQuery="";
        location.hash=taskLink(t,person?"agents":item.row.e.started_at?"timeline":"graph");
        return;
      }
    } else return;
    const savedScroll=[".console-body",".work-list",".canvas-scroll"].map(sel=>[sel,$(sel)?.scrollTop,$(sel)?.scrollLeft]);
    const focusKey=event.detail===0 && [...control.attributes].find(attr=>attr.name.startsWith("data-"));
    render();
    for(const [sel,top,left] of savedScroll) {
      if(top===undefined || sel===".console-body" && dock || sel===".canvas-scroll" && !node)continue;
      $(sel).scrollTo(left,top);
    }
    if(focusKey)page.querySelector(`[${focusKey.name}="${CSS.escape(focusKey.value)}"]`)?.focus({preventScroll:true});
  };
}
document.addEventListener("click",event=>{
  if(!event.target.closest(".task-menu") && $(".task-menu"))$(".task-menu").open=false;
});
document.addEventListener("keydown",event=>{
  if(event.key!=="Escape" || !inCenter())return;
  if($(".task-menu")?.open)$(".task-menu").open=false;
  else if($(".inspect-open"))$(".ins-head button").click();
});

let data, route, source, controller;
const links = [["","workflow","指挥中心"],["overview","grid","项目总览"],["executions","pulse","执行情况"],["pending","inbox","待确认"],["reports","file","报告中心"]];
function render() {
  const [section, , tab, selected] = route;
  const target=section==="task" ? (tab==="executions" ? tab : "") : section;
  const current=links.find(([key])=>key===target) || links[1];
  document.body.classList.toggle("command",inCenter());
  $("#navigation").innerHTML = links.map(([key,symbol,text]) =>
    `<a href="${!key && section==="task" && data?taskLink(data,"graph"):"#/"+key}" ${current[0]===key ? 'aria-current="page"' : ""}>${icon(symbol,17)}${text}</a>`).join("");
  if (!data) return;
  document.title = (section === "task" ? data.title : current[2]) + " · Tea Flow";
  window.onresize=null;
  if(inCenter()){
    page.innerHTML=workspace(data,tab);
    mountWorkspace(data,tab);
    window.onresize=()=>fitGraph();
    return;
  }
  page.innerHTML = section === "task" ? detail(data, tab, selected)
    : section === "executions" ? projectExecutions(data)
    : ["reports","pending"].includes(section) ? library(data,section === "pending") : overview(data);
  if (section === "task" && tab === "flow") mountFlow(data,selected);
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
  async function read(url) {
    const response=await fetch(url,{signal});
    const result=await response.json();
    if (!response.ok) throw new Error(result.message);
    return result;
  }
  const taskURL=()=>"/api/tasks/"+encodeURIComponent(route[1]);
  function beginRead(url) {
    if(source===url)return;
    source=url;
    data=null;
    page.innerHTML=empty("正在读取任务…");
    render();
  }
  $("#refresh").classList.add("busy");
  try {
    // 切换任务先清空旧快照。菜单已有项目索引时直接读新任务，轮询时再更新索引。
    if(route[0]==="task")beginRead(taskURL());
    let index=inCenter() && navigate ? project : null;
    if(!route[0] || (inCenter() && !index)) {
      index=await read("/api/tasks");
      if(signal.aborted)return;
      if(!route[0]){
        const task=chooseTask(index.tasks);
        if(task) {
          route=["task",task.task_id,"graph"];
          history.replaceState(null,"",taskLink(task,"graph"));
        } else route=["overview"];
      }
    }
    const url=route[0]==="task"?taskURL():"/api/tasks";
    beginRead(url);
    const next=url==="/api/tasks" && index ? index : await read(url);
    if(signal.aborted)return;
    const warnings=[...(next.warnings || []),...(index?.errors || next.errors || []).map(e=>e.task_id+" · "+e.message)];
    feedback(warnings);
    const changed=index && (!project || project.project!==index.project ||
      index.tasks.length!==project.tasks.length || index.tasks.some((task,i)=>
        task.revision!==project.tasks[i].revision || task.task_id!==project.tasks[i].task_id));
    if(index)project=index;
    // 数据不变时保留输入焦点、滚动位置、展开的成员信息和原文选择。
    if (navigate || changed || JSON.stringify(next) !== JSON.stringify(data)) {
      const typing = document.activeElement.matches('input[type="search"]') && document.activeElement.id;
      const opened=$(".task-menu")?.open;
      const term=$("#task-filter")?.value;
      const positions=navigate?[]:[".console-body",".work-list",".ins-content"].map(key=>[key,$(key)?.scrollTop]);
      data = next;
      render();
      if(opened && $(".task-menu")){
        $(".task-menu").open=true;
        $("#task-filter").value=term;
        $("#task-filter").dispatchEvent(new Event("input",{bubbles:true}));
      }
      for(const [key,top] of positions)if(top && $(key))$(key).scrollTop=top;
      if(typing)document.getElementById(typing)?.focus();
    } else {
      document.querySelectorAll("time").forEach(el => el.textContent = relative(el.dateTime));
    }
    if (navigate) {
      if ($("#target")) $("#target").scrollIntoView({block:"center"});
      else window.scrollTo(0,0);
    }
  } catch (error) {
    if (signal.aborted || error.name === "AbortError") return;
    const message = error instanceof TypeError ? "无法连接本机服务，请确认 tea-flow web 仍在运行。" : error.message;
    feedback([message + (data ? " 当前显示上次读取的数据。" : "")], true);
    if (!data) page.innerHTML = `<a class="breadcrumb" href="#/overview">${icon("back")}返回项目总览</a>`;
  } finally {
    if (!signal.aborted) $("#refresh").classList.remove("busy");
  }
}
function navigate() {
  const previous=route;
  route = location.hash.slice(2).split("/");
  query = "";
  filter = ["active","completed","paused","closed"].includes(route[0]) ? route[0] : "all";
  // 在同一任务的三个视图间立即切换，下一次轮询再更新快照。
  if(inCenter() && data?.task_id===route[1] && previous?.[0]==="task" && workViews.some(([key])=>key===previous[2])) {
    render();
    return;
  }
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
$("#theme").onclick = () => {
  const dark=!document.documentElement.classList.contains("dark");
  theme(dark);
  try {localStorage.setItem("tea-flow-theme",dark?"dark":"light");} catch {}
};
$("#refresh").innerHTML = icon("refresh",19);
$("#refresh").onclick = () => load();
window.addEventListener("hashchange",navigate);
const offline=document.body.hasAttribute("data-offline");
if(!offline)setInterval(() => {if (!document.hidden && !$("#refresh").classList.contains("busy")) load();}, 10000);
let savedTheme;
try {savedTheme=localStorage.getItem("tea-flow-theme");} catch {}
theme(savedTheme!=="light");
navigate();
