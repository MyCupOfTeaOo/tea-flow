"use strict";

const $ = selector => document.querySelector(selector);
const page = $("#page");
const icons = {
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
  configuration_change: "配置变更", conflict_resolution: "争议裁决", finding_disposition: "发现处置",
  force_claim_confirmation: "接管确认", skip_confirmation: "跳过确认", stop_confirmation: "停止确认",
  initial: "初始需求", requirement_versions: "需求文档", versions: "设计文档",
  implementation_result: "实施结果", fix_result: "修复结果", review_result: "独立审查报告",
  execution: "执行", batch: "批次", wave: "审查波次", task: "任务", phase: "阶段", operation: "操作",
  persistent: "持续认领", once: "单次认领", resolved: "已解决", unresolved: "未解决",
  skill_conflict: "技能冲突", next: "下一批", current: "当前", awaiting_host: "待主持",
  introduced: "本次引入", exposed_existing: "暴露的既有问题", unrelated_existing: "无关既有问题",
  bug: "缺陷", design_gap: "设计缺口", design_mismatch: "设计不符", engineering_quality: "工程质量", uncertain: "待确认范围",
};
const gate = {
  awaiting_stop: "等待停止回执", invalidated_input: "输入已变化，需重新核对", limit_reached: "已达到修复轮数上限",
  awaiting_user: "等待用户确认", awaiting_host: "等待主持人认领", awaiting_conclusion: "等待主持人提交结论",
  awaiting_reviewers: "等待审查与讨论完成", awaiting_claim: "等待认领",
};
const label = key => esc(Object.hasOwn(labels, key) ? labels[key] : key || "—");
const count = n => `<span class="count">${n}</span>`;
const empty = message => `<div class="empty">${icon("inbox", 29)}${message}</div>`;

const date = value => new Date(value).toLocaleString("zh-CN", {hour12:false});
const shortDate = value => new Date(value).toLocaleString("zh-CN", {month:"2-digit", day:"2-digit", hour:"2-digit", minute:"2-digit", hour12:false});
function relative(value) {
  if (offline) return shortDate(value);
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
function phase(t) {
  return t.entry_confirmed === false ? "范围确认" : label(t.phase);
}
function stageTitle(v) {
  return v.phase === "done" && !v.seq ? "交付" : label(v.phase);
}
function reportTitle(item) {
  if (item.type === "report") return `汇总报告 · ${esc(item.report_id || item.message_id)}`;
  return `${label(item.role)}报告 · ${esc(item.execution_id)}`;
}
const isReport = m => ["report", "review_result"].includes(m.type);
const executionGroups = [
  ["running", "执行中", ["running"]],
  ["waiting", "等待处理", ["waiting_for_user", "waiting_for_dependency", "stop_requested"]],
  ["pending", "待开始", ["pending"]],
  ["submitted", "已提交", ["submitted"]],
  ["failed", "失败", ["failed"]],
  ["completed", "已完成", ["completed"]],
  ["other", "其他", []],
];
function executions(tasks) {
  return tasks.flatMap(t => t.people.flatMap(p => p.executions.map(e => ({
    t, p, e, group:executionGroups.find(([, , values]) => values.includes(e.status)) || executionGroups.at(-1),
  })))).sort((a,b) => executionGroups.indexOf(a.group) - executionGroups.indexOf(b.group)
    || (b.e.started_at || "").localeCompare(a.e.started_at || ""));
}
function reason(t) {
  if (t.lifecycle !== "active") return " · " + label(t.lifecycle);
  if (t.discussion?.discussing && t.gate === "awaiting_reviewers") return " · 联合讨论中";
  const role = t.missing_role ? " · " + label(t.missing_role) : "";
  return t.gate ? " · " + esc(gate[t.gate] || t.gate) + role : "";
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

const offline = document.body.hasAttribute("data-offline");
const narrowScreen = matchMedia("(max-width: 970px)");
const clockText = value => new Date(value).toLocaleTimeString("zh-CN", {
  hour12:false, hour:"2-digit", minute:"2-digit", second:"2-digit", fractionalSecondDigits:3,
});
const timestamp = value => value ? new Date(value).toLocaleDateString("zh-CN") + " " + clockText(value) : "—";
function duration(ms) {
  if (!Number.isFinite(ms) || ms < 0) return "—";
  if (ms < 1000) return Math.round(ms) + " ms";
  if (ms < 60000) return (ms/1000).toFixed(1) + " s";
  if (ms < 3600000) return Math.floor(ms/60000) + " 分 " + Math.floor(ms%60000/1000) + " 秒";
  return Math.floor(ms/3600000) + " 时 " + Math.floor(ms%3600000/60000) + " 分";
}

const workViews = [
  ["graph","workflow","Graph"], ["timeline","chart-no-axes-gantt","Timeline"], ["agents","bot","Agent"],
  ["questions","messages-square","Questions"], ["findings","review","Findings"], ["artifacts","folder","Artifacts"],
];
const objectViews = {
  stage:"graph", host:"graph", execution:"timeline", agent:"agents", claim:"agents",
  question:"questions", finding:"findings", artifact:"artifacts", event:"graph",
};
const ref = (kind, id, at) => ({kind, id:String(id), at:at ? String(at) : ""});
const recordKey = target => target ? target.kind + "/" + target.id : "";
function taskLink(t, view = "graph", target = null, options = {}) {
  const path = target ? "/" + target.kind + "/" + encodeURIComponent(target.id) : "";
  const params = new URLSearchParams();
  if (options.mode && !["current","time"].includes(options.mode)) params.set("mode", options.mode);
  if (target?.at) params.set("at", target.at);
  if (options.expand && target) params.set("expand", "1");
  if (options.file && target?.kind !== "artifact") params.set("file", options.file);
  return "#/task/" + encodeURIComponent(t.task_id) + "/" + view + path + (params.size ? "?" + params : "");
}
function objectLink(t, kind, id, options) {
  return taskLink(t, objectViews[kind], ref(kind,id,options?.at), options);
}
const matches = (term, ...values) => values.join(" ").toLowerCase().includes((term || "").trim().toLowerCase());
const blockedStatus = ["waiting_for_user","waiting_for_dependency","stop_requested"];
const statusStyles = {
  success: ["circle-check","completed","answered","passed","closed_verified","settled","resolved","finished"],
  active: ["loader-circle","running","active","working","discussing"],
  attention: ["circle-pause","waiting_for_user","disputed","accepted_for_fix","fixed_pending_verification"],
  blocked: ["lock-keyhole","waiting_for_dependency","stop_requested","awaiting_host","awaiting_claim","limit_reached","invalidated_input"],
  error: ["warn","failed","unresolved"],
  reserved: ["clock-3","claimed"],
  waiting: ["clock-3","waiting","paused","submitted","collecting","open"],
  released: ["minus","released","stopped","closed","skipped","cancelled","superseded","stale","withdrawn"],
};
function visual(state) {
  const tone = Object.keys(statusStyles).find(key => statusStyles[key].includes(state)) || "idle";
  return [tone, statusStyles[tone]?.[0] || "circle-dashed", label(state)];
}
function badge(state, title) {
  const [tone, glyph, text] = visual(state);
  return `<span class="pill ${tone}">${icon(glyph,13)}${title || text}</span>`;
}
function status(t) {
  if (t.lifecycle !== "active") return badge(t.lifecycle);
  if (t.gate === "awaiting_user") return badge("waiting_for_user");
  if (t.gate === "awaiting_stop") return badge("stop_requested");
  if (["invalidated_input","limit_reached"].includes(t.gate)) return badge(t.gate, "需关注");
  if (t.gate === "awaiting_claim") return badge(t.gate, "待认领");
  if (t.gate === "awaiting_host") return badge(t.gate);
  return badge(t.lifecycle);
}
function executionStatus(e) {
  return badge(e.status, e.status === "submitted" && e.discussion_done ? "已确认讨论" : "");
}
function claimStatus(t, c) {
  return c.status !== "active" ? badge(c.status) : badge("claimed", t.advance.has(c.claim_id) ? "提前认领" : "有效认领");
}
const isWaiting = q => q.status === "waiting_for_user";
const artifactId = m => m.id || m.message_id;
const eventId = m => m.message_id || [m.type, m.decision_id || m.interaction_id || m.execution_id || m.claim_id].filter(Boolean).join("-");
const isResult = m => ["implementation_result","fix_result"].includes(m.type);
const evidenceId = m => "evidence-" + m.message_id;
const hasEvidence = m => m.tests?.length || m.verifications?.length;
function artifactTitle(m) {
  if (m.type === "evidence") return (m.tests?.length ? "测试记录" : "复核证据") + " · " + esc(m.execution_id);
  if (isReport(m)) return reportTitle(m);
  if (isResult(m)) return label(m.type) + " · " + esc(m.execution_id);
  return label(m.type) + (m.version ? " v" + esc(m.version) : "");
}
function eventLink(t, m) {
  if (m.interaction_id) return objectLink(t, "question", m.interaction_id);
  if (isReport(m) || isResult(m)) return objectLink(t, "artifact", m.message_id);
  if (m.claim_id) return objectLink(t, "claim", m.claim_id);
  if (m.execution_id && !m.message_id) return objectLink(t, "execution", m.execution_id);
  return objectLink(t, "event", eventId(m));
}
const eventTypes = {
  open:["folder","创建任务"], claim:["users","认领职责","reserved"], begin:["play","开始执行","active"],
  question:["message","用户确认","attention"], answer:["circle-check","用户答复","success"],
  progress:["pulse","进度更新","active"], notification:["radio","通知"],
  implementation_result:["circle-check","提交实施","success"], fix_result:["circle-check","提交修复","success"],
  review_result:["review","独立审查","reserved"], report:["file","汇总报告","reserved"],
  submit:["file","提交文档","success"], failed:["warn","执行失败","error"], discussion:["messages-square","讨论意见"],
  disagreement:["message","提出异议","attention"], stop_request:["pause","请求停止","blocked"],
  stop_ack:["pause","确认停止"], user_decision:["circle-check","用户决定","success"],
  clarification_request:["message","发起澄清"], clarification_response:["message","回复澄清"],
};
const eventStyle = m => eventTypes[m.type] || ["message", label(m.type)];
const eventAuthor = (t,m) => m.agent_name ? esc(m.agent_name) : who(t, m.participant_id);

// 只索引本次快照允许展示的对象。切换视图或轮询时，状态中只保留任务内的编号。
function taskModel(snapshot) {
  const t = {...snapshot};
  t.rows = executions([snapshot]);
  t.active = t.rows.filter(({e}) => t.active_executions.includes(e.execution_id));
  t.pending = t.interactions.filter(isWaiting);
  t.reports = t.activity.filter(isReport);
  const outputs = t.activity.filter(m => isResult(m) || isReport(m));
  // 结构化证据与所属报告共用同一份公开数据，不从原始执行输出构造文件。
  const evidence = outputs.filter(hasEvidence).map(m => ({
    ...m, id:evidenceId(m), type:"evidence", source:m, body:JSON.stringify(m.tests || m.verifications, null, 2),
  }));
  t.artifacts = [...outputs, ...t.documents.slice().reverse(), ...evidence];
  const claims = t.people.flatMap(p => p.claims.map(c => ({c,p})));
  const index = (rows, id) => new Map(rows.map(item => [id(item),item]));
  t.by = {
    agent:index(t.people, p => p.participant_id), execution:index(t.rows, r => r.e.execution_id),
    claim:index(claims, r => r.c.claim_id), question:index(t.interactions, q => q.interaction_id),
    finding:index(t.findings, f => f.finding_id), artifact:index(t.artifacts,artifactId),
    event:index(t.activity,eventId), batch:index(t.batches,b => b.batch_id),
  };
  t.visits = snapshot.visits.map((v,i) => ({
    ...v, current:i === snapshot.visits.length-1, end:snapshot.visits[i+1]?.at || t.updated_at,
    rows:v.executions.map(id => t.by.execution.get(id)).filter(Boolean),
    reviews:v.batches.map(id => t.by.batch.get(id)).filter(Boolean),
    questions:v.interactions.map(id => t.by.question.get(id)).filter(Boolean),
  }));
  t.current = t.visits.at(-1);
  t.previousAttempt = new Map();
  for (const v of t.visits) {
    const prior = new Map();
    for (const {e} of v.rows) {
      // 审查批次以明确的重试引用为准，其他职责只在同次进入、同一认领下追溯失败尝试。
      const last = prior.get(e.claim_id);
      if (e.retry_of) t.previousAttempt.set(e.execution_id,e.retry_of);
      else if (!e.batch_id && last?.status === "failed" && last.assignment === e.assignment)
        t.previousAttempt.set(e.execution_id,last.execution_id);
      prior.set(e.claim_id,e);
    }
  }
  t.stages = [...new Set([...flowStages(t), "done"])];
  t.advance = new Set(t.stages.filter(key => !t.phase_entries[key]).flatMap(key => t.claim_preview.by_phase[key] || []));
  for (const id of t.claim_preview.later) t.advance.add(id);
  t.related = new Map();
  for (const q of t.interactions) {
    const main = t.by.question.get(q.duplicate_of) || q;
    const visit = t.visits.find(v => v.interactions.includes(q.interaction_id));
    const {kind,ids} = q.scope;
    for (const {e} of t.rows) {
      const direct = kind === "execution" && ids.includes(e.execution_id) ||
        kind === "batch" && ids.includes(e.batch_id) || kind === "wave" && ids.includes(e.wave_id) ||
        q.successor_claim_id && q.successor_claim_id === e.claim_id;
      // 阶段/任务问题只关联实际受阻或时间重叠的执行，不把同阶段所有历史重试算作受阻。
      const overlap = e.waits.some(w => w.status === "waiting_for_user" &&
        w.start <= (main.answered_at || t.updated_at) && (!w.end || w.end >= q.created_at));
      const inScope = kind === "task" || kind === "phase" && visit?.executions.includes(e.execution_id);
      if (!direct && !(inScope && overlap)) continue;
      const related = t.related.get(e.execution_id) || new Set();
      related.add(main);
      if (main !== q) related.add(q);
      t.related.set(e.execution_id, related);
    }
  }
  return t;
}
const questionsFor = (t,e) => Array.from(t.related.get(e.execution_id) || []);
const waitingFor = (t,e) => questionsFor(t,e).find(isWaiting);
const forQuestion = (t,q) => t.rows.filter(({e}) => t.related.get(e.execution_id)?.has(q));
const advanceRows = t => Array.from(t.advance, id => t.by.claim.get(id)).filter(Boolean);
const outputFor = (t,e) => t.by.artifact.get(e.document_id) ||
  t.artifacts.find(m => m.execution_id === e.execution_id && m.type !== "evidence");
const rowVisit = (t,e) => t.visits.findLast(v => v.executions.includes(e.execution_id));
const stageRef = (v,kind="stage") => ref(kind,v.phase,v.seq || "next");
const visitFor = (t,target) => t.visits.find(v => String(v.seq) === target?.at);
function stageVisit(t, target) {
  if (target.at === "next") return placeholder(target.id);
  return visitFor(t,target) || t.visits.findLast(v => v.phase === target.id) || placeholder(target.id);
}
function selectedObject(t,target) {
  if (!target) return null;
  if (["stage","host"].includes(target.kind)) {
    if (!t.stages.includes(target.id) || (target.kind === "host" && !reviewPhase(target.id))) return null;
    return stageVisit(t,target);
  }
  return t.by[target.kind]?.get(target.id);
}
function relatedPerson(t,target) {
  const item = selectedObject(t,target);
  if (!item) return null;
  if (target.kind === "agent") return item;
  if (target.kind === "host") return t.by.agent.get(chair(t,item).person?.participant_id);
  return item.p || t.by.agent.get(item.created_by || item.participant_id || item.source_participant_id);
}
function relatedRow(t,target) {
  const item = selectedObject(t,target);
  if (!item) return null;
  if (item.e) return item;
  if (target.kind === "question") return forQuestion(t,item)[0];
  if (target.kind === "artifact" && item.id && !item.message_id) return t.rows.find(({e}) => e.document_id === item.id);
  return t.by.execution.get(item.execution_id || item.source_execution_id);
}
function reviewVisit(t, item) {
  return t.visits.find(v => item.batch_id ? v.batches.includes(item.batch_id) :
    item.wave_id && v.phase === "code_review" && v.wave_id === item.wave_id);
}
function roundText(t,item) {
  const v = reviewVisit(t,item);
  if (v) return (v.phase === "design_review" ? "设计查漏" : "代码审查") + "第 " + v.number + " 次";
  return item.round ? "修复第 " + item.round + " 轮" : "";
}
function findingRecords(t,f) {
  const reports = t.reports.filter(m => m.execution_id === f.source_execution_id || m.finding_ids?.includes(f.finding_id));
  const fixes = t.artifacts.filter(m => m.type === "fix_result" && (Object.hasOwn(m.fixes,f.finding_id) ||
    (f.fix_execution_ids || [f.fix_execution_id]).includes(m.execution_id)));
  const checks = t.reports.filter(m => m.verifications?.some(v => v.finding_id === f.finding_id));
  return {reports,fixes,checks};
}
function rowMatches(row, term) {
  const {t,e,p} = row, agent = e.agent || p;
  return matches(term,t.title,t.task_id,name(agent),agent.platform,agent.model,agent.reasoning_effort,
    p.participant_id,p.session_id,e.execution_id,e.role,label(e.role),label(e.phase),label(e.status),
    e.batch_id,e.wave_id,e.claim_id,e.failure,e.skip_reason,...(e.paths || []),...(e.write_paths || []));
}
function fieldSearch(id, title) {
  return `<label class="search">${icon("search",15)}<input type="search" id="${id}" placeholder="${title}"
    aria-label="${title}"></label>`;
}
function selectFilter(id,title,choices) {
  return `<select id="${id}" aria-label="${title}" title="${title}"><option value="">${title}</option>${
    choices.map(([key,text]) => `<option value="${esc(key)}">${text}</option>`).join("")
  }</select>`;
}
function toolButton(action, title, glyph) {
  return `<button type="button" class="icon" ${action} title="${title}" aria-label="${title}">${icon(glyph,16)}</button>`;
}
