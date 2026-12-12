"use strict";

const projectKey = () => route.section+"/"+route.filter;
const projectTerm = () => projectUI.terms[route.section] || "";
function progressBar(t) {
  const current = t.entry_confirmed === false ? "entry" : t.phase;
  return `<div class="segments">${flowStages(t).map(key => {
    const state = current === key ? "current" : t.phases[key] === "completed" ? "completed" : t.phase_entries[key] ? "visited" : "";
    const detail = approval(key) ? "用户确认" : "启动执行 "+(t.execution_starts[key]||0)+" 次";
    return `<i class="${state}" title="${label(key)} · 进入 ${t.phase_entries[key] || 0} 次 · ${detail}"></i>`;
  }).join("")}</div>`;
}
function taskList(tasks) {
  const items = tasks.filter(t => (!route.filter || t.lifecycle === route.filter) && matches(projectTerm(),t.title,t.task_id));
  if (projectUI.ascending) items.reverse();
  if (!items.length) return empty(tasks.length ? "没有符合条件的任务" : "当前项目还没有 Tea Flow 任务");
  return `<div class="task-grid columns"><span>任务名称</span><span>状态</span><span>当前阶段</span><span>参与成员</span>
    <button id="order" title="切换时间排序">最近更新 ${projectUI.ascending?"↑":"↓"}</button><span></span></div>
    ${items.map(t => `<a class="task-grid row" href="${taskLink(t)}">
      <div class="task-name"><span class="type ${esc(t.mode)}" title="${label(t.mode)}">${icon(t.mode,17)}</span>
        <div><h3 title="${esc(t.title)}">${esc(t.title)}</h3><code>${esc(t.task_id)}</code></div></div>
      <div>${status(t)}</div><div class="stage">${phase(t)}${progressBar(t)}</div>
      <div class="stack">${t.people.slice(0,3).map(avatar).join("") || "—"}${t.people.length>3?`<span class="avatar">+${t.people.length-3}</span>`:""}</div>
      ${time(t.updated_at)}${icon("right",15)}</a>`).join("")}`;
}
function executionRows(tasks) {
  const rows = executions(tasks).filter(row => (!route.filter || row.group[0] === route.filter) && rowMatches(row,projectTerm()));
  if (!rows.length) return empty(projectTerm() ? "没有匹配的执行" : "暂无执行记录");
  return `<div class="execution-grid columns"><span>任务与执行编号</span><span>Agent / 职责与会话</span>
    <span>阶段与批次</span><span>执行状态</span><span>开始时间</span><span></span></div>
    ${rows.map(({t,e,p}) => {
      const agent = e.agent || p;
      return `<a class="execution-grid row" href="${objectLink(t,"execution",e.execution_id)}">
        <div><h3>${esc(t.title)}</h3><code>${esc(e.execution_id)}</code></div>
        <div class="assignee">${avatar(agent)}<div><h3>${esc(name(agent))} · ${label(e.role)}</h3>
          <p class="meta">${agentInfo(agent)}</p>${sessionInfo(p,true)}</div></div>
        <div>${label(e.phase)}<p class="meta">${esc(e.batch_id || e.assignment && "分工 "+e.assignment)}</p></div>
        <div>${executionStatus(e)}</div><time title="${timestamp(e.started_at)}">${e.started_at?shortDate(e.started_at):"尚未开始"}</time>
        ${icon("right",15)}</a>`;
    }).join("")}`;
}
function libraryRows(tasks) {
  const pending = route.section === "pending";
  const items = tasks.flatMap(t => t[route.section].map(m => ({
    task:t,event:m,title:pending?esc(m.question):reportTitle(m),at:pending?m.created_at:m.timestamp,
  }))).filter(({task:t,event:m,title}) => matches(projectTerm(),t.title,t.task_id,title,m.question,m.report_id,m.message_id,
    m.execution_id,m.interaction_id,m.batch_id,m.wave_id,who(t,m.created_by||m.participant_id),label(m.phase)))
    .sort((a,b) => b.at.localeCompare(a.at));
  if (!items.length) return empty(projectTerm() ? "没有匹配的记录" : pending ? "没有待确认的问题" : "暂无公开审查报告");
  return items.map(({task:t,event:m,title,at}) => `<a class="entry row" href="${eventLink(t,m)}">
    <span class="type ${pending?"pending":"review"}">${icon(pending?"inbox":"file",17)}</span>
    <div><h3>${title}</h3><p class="meta">${esc(t.title)} · ${label(m.phase)} · ${who(t,m.created_by || m.participant_id)}
      ${m.batch_id?" · "+esc(m.batch_id):""}</p></div>
    ${pending?badge("waiting_for_user"):`<code>${esc(m.wave_id || m.batch_id)}</code>`}
    ${time(at)}${icon("right",15)}</a>`).join("");
}
function renderProjectResults(data) {
  const renderer = {overview:taskList,executions:executionRows,pending:libraryRows,reports:libraryRows}[route.section];
  paint($("#results"),renderer(data.tasks));
}
function recentActivity(tasks) {
  const events = tasks.flatMap(t => t.activity.map(m => [t,m]))
    .sort((a,b) => b[1].timestamp.localeCompare(a[1].timestamp)).slice(0,7);
  if (!events.length) return empty("暂无协作动态");
  return `<h2>${icon("radio",15)}近期动态</h2>${events.map(([t,m]) => {
    const [symbol,text,tone] = eventStyle(m);
    return `<a href="${eventLink(t,m)}"><span class="type ${tone || "idle"}">${icon(symbol,14)}</span>
      <div><strong>${eventAuthor(t,m)}</strong> · ${text}<small>${esc(t.title)}</small></div>${time(m.timestamp)}</a>`;
  }).join("")}`;
}
function projectHeading(tasks) {
  const active = tasks.filter(t => t.lifecycle === "active").length;
  const pending = tasks.flatMap(t => t.pending).length;
  const completed = tasks.filter(t => t.lifecycle === "completed").length;
  const reports = tasks.flatMap(t => t.reports).length;
  const metrics = [["active","进行中",active],["pending","待确认",pending],["completed","已完成",completed],["reports","公开报告",reports]];
  const rows = route.section === "executions" ? executions(tasks) : null;
  const [title,total,hint] = {
    overview:["项目总览",tasks.length,"搜索任务或 ID"],
    executions:["执行情况",rows?.length,"搜索任务、成员或会话 ID"],
    pending:["待确认",pending,"搜索任务或问题"],
    reports:["报告中心",reports,"搜索任务、报告或批次"],
  }[route.section];
  const summary = `<nav class="metrics" aria-label="项目统计">${metrics.map(([key,title,n]) =>
    `<a href="#/${key}">${title}<b>${n}</b></a>`).join("")}</nav>`;
  const subtitle = {
    overview:summary,executions:"按状态和开始时间排列，成员身份以启动时的登记为准。",
    pending:"在原会话中答复，登记后可在对应任务查看决定。",reports:"按提交时间排列，包含已公开的独立审查和历版汇总报告。",
  }[route.section];
  const options = rows ? [["","全部",rows.length],...executionGroups.map(([key,text]) =>
    [key,text,rows.filter(row => row.group[0] === key).length])] : route.section === "overview" ?
    [["","全部",tasks.length],...lifecycleFilters.map(key => [key,label(key),tasks.filter(t => t.lifecycle===key).length])] : [];
  const url = key => rows ? "#/executions" + (key?"/"+key:"") : "#/"+(key||"overview");
  return `<div class="project-title"><h1>${title} ${count(total)}</h1>${fieldSearch("search",hint)}</div>
    <div class="project-desc">${subtitle}</div>${options.length ? `<nav class="filters" aria-label="筛选状态">${
      options.filter(([key,,n]) => !key || n || key===route.filter).map(([key,text,n]) =>
        `<a href="${url(key)}" ${currentAttr(key===route.filter)}>${text} ${n}</a>`).join("")}</nav>` : ""}`;
}
function renderProject(data,navigate) {
  const restore = rememberFocus();
  const overview = route.section === "overview";
  if ($(".project-page")?.dataset.section !== route.section) {
    page.innerHTML = `<section class="project-page" data-section="${route.section}">
      <div class="project-head"></div><div class="project-body"><div id="results"></div>${overview?'<aside class="recent"></aside>':""}</div>
    </section>`;
  }
  paint($(".project-head"),projectHeading(data.tasks));
  if ($("#search").value !== projectTerm()) $("#search").value = projectTerm();
  if (overview) paint($(".recent"),recentActivity(data.tasks));
  renderProjectResults(data);
  if (navigate) window.scrollTo(0,projectUI.positions[projectKey()] || 0);
  restore();
}
