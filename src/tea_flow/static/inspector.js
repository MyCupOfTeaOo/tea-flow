"use strict";

function section(title,body) {
  return body ? `<section class="ins-section">${title?`<h3>${title}</h3>`:""}${body}</section>` : "";
}
function properties(rows) {
  return `<dl class="fields">${rows.filter(([,value]) => value || value===0).map(([key,value]) =>
    `<dt>${key}</dt><dd>${value}</dd>`).join("")}</dl>`;
}
function idField(id) {
  if (!id) return "";
  return `<code>${esc(id)}</code><button class="copy" data-copy="${esc(id)}" title="复制" aria-label="复制 ${esc(id)}">${icon("copy",13)}</button>`;
}
function heading(glyph,title,state,id,tone="idle") {
  return `<div class="inspect-name ${tone}"><span class="node-icon">${icon(glyph,19)}</span><h2>${title}</h2></div>
    <div class="inspect-id">${state}${idField(id)}</div>`;
}
function linkRow(href,text,iconName) {
  return `<a class="object-link" href="${href}">${iconName?icon(iconName,15):""}<span>${text}</span>${icon("right",13)}</a>`;
}
function objectRow(t,kind,id,text,glyph) {
  if (!id || !t.by[kind]?.has(id)) return "";
  return linkRow(kind === "event" ? localLink(t,ref(kind,id)) : objectLink(t,kind,id),text,glyph);
}
function fileLink(t, m, prefix="") {
  return m ? objectRow(t,"artifact",artifactId(m),prefix+artifactTitle(m),"file-text") : "";
}
function findingLink(t,id) {
  const f = t.by.finding.get(id);
  return f ? objectRow(t,"finding",id,esc(id)+" · "+esc(f.title),"review") : "";
}
function runLink(t,e) {
  return objectRow(t,"execution",e.execution_id,
    `${label(e.phase)}${e.assignment?" · 分工 "+e.assignment:""} · ${label(e.status)}
      <small>${esc(e.execution_id)} · ${esc(name(e.agent || t.by.execution.get(e.execution_id).p))}</small>`,"pulse");
}
function questionLink(t,q) {
  return `<a class="object-link ${isWaiting(q)?"question-link":""}" href="${objectLink(t,"question",q.interaction_id)}">
    ${icon("message",15)}<span>${esc(q.question)}<small>${label(q.status)} · ${esc(q.interaction_id)}</small></span>${icon("right",13)}</a>`;
}
function personLink(t,p,agent=p) {
  if (!p) return "";
  return `<a class="who" href="${objectLink(t,"agent",p.participant_id)}">${avatar(agent)}${esc(name(agent))}${icon("right",13)}</a>`;
}
function identity(t,p,agent=p,registered=false) {
  if (!p) return "";
  return properties([
    ["Agent",!registered && personLink(t,p,agent)], ["参与者",!registered && idField(p.participant_id)],
    ["平台",esc(agent.platform || "未登记")], ["模型",esc(agent.model || "未登记")],
    ["思考程度",esc(agent.reasoning_effort || "未登记")], ["会话 ID",idField(p.session_id) || "未登记"],
    ["最后登记",registered && timestamp(p.updated_at)],
  ]);
}
function pathsView(paths) {
  return (paths || []).map(path => `<div class="file-path">${icon("file-code",15)}<code>${esc(path)}</code></div>`).join("");
}
function claimLink(t,c) {
  return objectRow(t,"claim",c.claim_id,`${label(c.role)}${c.assignment ? " · 分工 "+c.assignment : ""} ${claimStatus(t,c)}
    <small>${esc(c.claim_id)} · ${label(c.scope)}</small>`,"users");
}
function phaseLink(t,v) {
  const mode = route.view === "graph" && (v.seq || route.mode !== "trace") ? route.mode : "map";
  return taskLink(t,"graph",stageRef(v),{mode});
}
function assignmentDetails(t,parts) {
  return (parts || []).map(part => {
    const name = part.name || (part.finding_ids || []).join("、");
    const owner = part.participant_id ? who(t,part.participant_id) : "待认领";
    return `<div class="part"><div>${part.assignment}. ${esc(name)} ${badge(part.status)}</div>
      ${objectRow(t,"execution",part.execution_id,owner+" · "+esc(part.execution_id)) ||
        objectRow(t,"agent",part.participant_id,owner) || owner}
      ${objectRow(t,"agent",part.original_participant_id,"原实施者 · "+who(t,part.original_participant_id))}
      ${pathsView(part.paths)}${(part.finding_ids || []).map(id => findingLink(t,id)).join("")}</div>`;
  }).join("");
}
function batchDetails(t,batches) {
  const seen = new Set();
  return batches.map(b => {
    const id = b.conclusion?.message_id;
    const conclusion = !seen.has(id) && t.by.event.has(id) ? objectRow(t,"event",id,"查看主持结论","messages-square") : "";
    seen.add(id);
    return `<div class="batch"><strong>${label(b.role)} · ${esc(b.batch_id)}</strong> ${badge(b.state)}
      <p>有效独立提交 ${b.independent}/${b.minimum} · 认领 ${b.claimed} · 提交 ${b.submitted} · 讨论中 ${b.discussing} · 缺 ${b.missing} 人</p>
      <small>推荐 ${b.recommended} · 要求 ${b.expected ?? "未设置"} · 完成 ${b.completed} · 失败 ${b.failed} · 取消 ${b.cancelled} · 取消讨论 ${b.discussion_cancelled}</small>
      ${conclusion}</div>`;
  }).join("");
}
function taskInfo(t) {
  const facts = properties([
    ["工作流",label(t.mode)],
    ["创建时间",date(t.created_at)],["更新时间",date(t.updated_at)],
    ["设计版本",t.design_version ? "v"+t.design_version : "—"],
    ["审批记录",objectRow(t,"question",t.approval_id,esc(t.approval_id)) || esc(t.approval_id) || "—"],
    ["代码快照",esc(t.snapshot_id) || "—"],["完成修复",t.fix_rounds_completed+" 轮"],
    ["已答交互",t.interactions.filter(q => q.status === "answered" && !q.duplicate_of).length+" 轮"],
  ]);
  const stages = `<div class="stage-index"><div><span>阶段</span><span>进入</span><span>启动执行</span></div>${t.stages.map(key => {
    const v = t.visits.findLast(visit => visit.phase===key) || placeholder(key);
    const n = t.claim_preview.by_phase[key]?.length;
    return `<a href="${phaseLink(t,v)}" class="${v.current?"here":""}"><span>${stageTitle(v)}${n&&!v.seq?`<small>提前认领 ${n}</small>`:""}</span>
      <span>${t.phase_entries[key] || 0} 次</span><span>${approval(key) || key==="done" ? "—" : (t.execution_starts[key] || 0)+" 次"}</span></a>`;
  }).join("")}</div>`;
  const limitations = t.risks.map(r => `<div class="notice">${objectRow(t,"execution",r.execution_id,esc(r.execution_id))}
    ${esc(r.test?.command)} · ${label(r.test?.status)}<p>${esc(r.test?.evidence)}</p></div>`).join("");
  return section("",heading("full",esc(t.title),status(t),t.task_id,visual(t.lifecycle)[0]) +
      `<a class="current-stage" href="${phaseLink(t,t.current)}">${icon("git-branch",14)}${phase(t)}${reason(t)}${icon("right",13)}</a>`) +
    section("待确认",t.pending.map(q => questionLink(t,q)).join("")) +
    section("等待认领",claimGap(t)) +
    section("当前执行",t.active.map(({e}) => runLink(t,e)).join("")) +
    section("验证限制",limitations) +
    section("阶段记录",stages) +
    section("任务信息",facts) +
    section("工作范围",pathsView(t.scope) || "按需求及批准设计") +
    section("实施分工",assignmentDetails(t,t.implementation?.assignments)) +
    section("修复分工",assignmentDetails(t,t.repairs)) +
    section("提前认领",advanceRows(t).map(({c}) => claimLink(t,c)).join("")) +
    section("审查批次",batchDetails(t,t.batches.slice().reverse())) +
    section("最新报告",t.reports.slice(0,3).map(m => fileLink(t,m)).join(""));
}
function stageInfo(t,v,host=false) {
  const visits = t.visits.filter(item => item.phase === v.phase);
  const index = t.visits.indexOf(v);
  const {person,msg} = chair(t,v);
  const member = person && t.by.agent.get(person.participant_id);
  const controls = visits.length > 1 ? `<nav class="visit-picker" aria-label="选择进入记录">${
    visits.map(item => `<a href="${phaseLink(t,item)}" ${currentAttr(item===v)}>第 ${item.number} 次</a>`).join("")}</nav>` : "";
  const adjacent = offset => {
    const next = t.visits[index+offset];
    return next ? `<a href="${phaseLink(t,next)}" aria-label="${offset<0?"上一步":"下一步"}">${icon(offset<0?"chevron-left":"right",16)}</a>` : "<span></span>";
  };
  const summary = v.current ? status(t) : v.seq ? badge("finished","历史阶段") :
    badge("pending",visits.length ? "下一次待进入" : "尚未进入");
  const timeline = v.seq ? `<div class="visit-nav">${adjacent(-1)}<span>第 ${index+1} / ${t.visits.length} 步 · 事件 #${v.seq}</span>${adjacent(1)}</div>` : "";
  const review = reviewPhase(v.phase) && (v.reviews.length || v.current && t.discussion);
  const chairInfo = review ? (member ? identity(t,member,person) : "未登记主持人") +
    (msg ? objectRow(t,"event",msg.message_id,"查看主持结论","messages-square") : "") : "";
  const runs = v.rows.map(({e}) => runLink(t,e)+fileLink(t,outputFor(t,e))).join("");
  const claims = phaseClaims(t,v).map(({c}) => claimLink(t,c)).join("");
  return section("",heading(host?"messages-square":"git-branch",stageTitle(v)+(host?" · 联合讨论":""),summary,v.wave_id) +
    properties([["进入次数",visits.length+" 次"],["启动执行",(t.execution_starts[v.phase] || 0)+" 次"],
      ["进入时间",v.at && timestamp(v.at)],["阶段跨度",v.at && duration(Date.parse(v.end)-Date.parse(v.at))],
      ["当前状态",v.current && phase(t)+reason(t)]]) + controls + timeline +
    (v.seq ? "" : '<p class="meta">本次尚未进入，实际路径由审批和执行决定。</p>')) +
    section("等待认领",v.current && claimGap(t)) +
    section("用户交互",v.questions.map(q => questionLink(t,q)).join("")) +
    section("讨论主持",chairInfo) +
    section("审查批次",batchDetails(t,v.reviews)) +
    section("执行与交付物",runs) +
    section(v.seq?"已认领":"提前认领",claims) +
    section("实施分工",v.phase === "implementation" && assignmentDetails(t,t.implementation?.assignments)) +
    section("修复分工",v.phase === "fix" && assignmentDetails(t,t.repairs)) +
    section("任务范围",v.current && claimGap(t) && pathsView(t.scope));
}
function executionInfo(t,{e,p}) {
  const v = visitFor(t,route.target) || rowVisit(t,e);
  const part = t.implementation?.assignments.find(a => a.execution_id === e.execution_id);
  const title = part?.name || labels[e.phase] + (e.assignment ? " · 分工 "+e.assignment : "");
  const messages = t.activity.filter(m => m.execution_id === e.execution_id);
  const progress = messages.find(m => m.type === "progress");
  const c = t.by.claim.get(e.claim_id)?.c;
  const changed = e.agent && ["agent_name","platform","model","reasoning_effort"].some(key => p[key] !== e.agent[key]);
  const questions = questionsFor(t,e);
  const output = outputFor(t,e);
  const previous = t.previousAttempt.get(e.execution_id);
  const details = properties([
    ["所属阶段",v ? linkRow(phaseLink(t,v),label(v.phase)+" · 第 "+v.number+" 次") : label(e.phase)],
    ["职责",label(e.role)],["分工",e.assignment],["审查波次",esc(e.wave_id)],["审查批次",esc(e.batch_id)],
    ["修复轮次",e.round && "第 "+e.round+" 轮" || ""],
    ["开始时间",e.started_at ? timestamp(e.started_at) : "尚未开始"],["结束时间",e.finished_at && timestamp(e.finished_at)],
    ["执行跨度",e.started_at && duration(Date.parse(e.finished_at || t.updated_at)-Date.parse(e.started_at))],
    ["重试来源",objectRow(t,"execution",previous,esc(previous))],
  ]);
  const waits = e.waits.map(w => `<p>${label(w.status)} · ${duration(Date.parse(w.end || t.updated_at)-Date.parse(w.start))}
    <small>${timestamp(w.start)} — ${w.end ? timestamp(w.end) : "快照时刻"}</small></p>`).join("");
  const paths = [...new Set([...(e.write_paths || []),...(e.paths || []),...(part?.paths || [])])];
  return section("",heading("pulse",esc(title),executionStatus(e),e.execution_id,visual(e.status)[0])+details) +
    section("待确认",questions.filter(isWaiting).map(q => questionLink(t,q)).join("")) +
    section("定向澄清",e.dependency_count ? `等待 ${e.dependency_count} 条定向澄清回复，定向消息正文不可见。` : "") +
    section("执行说明",esc(e.failure || e.skip_reason)) +
    section("交付物",fileLink(t,output) + (output && hasEvidence(output) ? fileLink(t,t.by.artifact.get(evidenceId(output))) : "")) +
    section("负责 Agent · "+(e.agent?"启动时":"当前登记"),identity(t,p,e.agent || p) +
      (changed?`<p class="meta">当前登记为 ${esc(name(p))} · ${agentInfo(p)}</p>`:"")) +
    section("最新进度",progress && `<p class="body">${esc(progress.body)}</p>`+objectRow(t,"event",progress.message_id,timestamp(progress.timestamp),"clock")) +
    section("涉及路径",pathsView(paths)) +
    section("认领记录",c && claimLink(t,c)) +
    section("等待记录",waits) +
    section("历史交互",questions.filter(q => !isWaiting(q)).map(q => questionLink(t,q)).join("")) +
    section("关联发现",t.findings.filter(f => f.source_execution_id === e.execution_id || f.fix_execution_ids?.includes(e.execution_id) ||
      output?.verifications?.some(v => v.finding_id === f.finding_id)).map(f => findingLink(t,f.finding_id)).join("")) +
    section("协作记录",messages.filter(m => m.message_id && !isReport(m) && !isResult(m)).map(m =>
      objectRow(t,"event",m.message_id,eventStyle(m)[1]+" · "+timestamp(m.timestamp))).join("")) +
    section("",linkRow(taskLink(t,"graph",ref("execution",e.execution_id,v?.seq),{mode:"trace"}),"定位到按次展开","workflow"));
}
function agentInfoPanel(t,p) {
  const active = p.executions.filter(e => t.active_executions.includes(e.execution_id));
  const history = p.executions.filter(e => !active.includes(e));
  const pending = t.pending.filter(q => q.created_by === p.participant_id || forQuestion(t,q).some(row => row.p===p));
  return section("",heading("bot",esc(name(p)),badge(p.status),p.participant_id,visual(p.status)[0])+
      '<p class="meta">状态以最后登记为准，不表示会话在线。</p>') +
    section("会话信息",identity(t,p,p,true)) +
    section("待确认",pending.map(q => questionLink(t,q)).join("")) +
    section("当前执行",active.map(e => runLink(t,e)).join("") || "无当前执行") +
    section("认领职责",p.claims.map(c => claimLink(t,c)).join("") || "暂无认领") +
    section("历史执行",history.reverse().map(e => runLink(t,e)).join("") || "暂无历史执行");
}
function claimInfo(t,{p,c}) {
  const slots = t.stages.filter(key => t.claim_preview.by_phase[key]?.includes(c.claim_id));
  const later = t.claim_preview.later.includes(c.claim_id);
  const rows = p.executions.filter(e => e.claim_id === c.claim_id);
  const host = t.visits.filter(v => v.reviews.some(b => b.conclusion?.claim_id === c.claim_id) ||
    v.current && t.discussion?.claim_id === c.claim_id);
  const parts = c.role === "implementer" ? t.implementation?.assignments : c.role === "fixer" ? t.repairs : [];
  const part = parts?.find(a => a.assignment === c.assignment && a.participant_id === p.participant_id &&
    (c.status === "active" || rows.some(e => e.execution_id === a.execution_id)));
  const stages = slots.map(key => linkRow(phaseLink(t,key===t.current.phase?t.current:placeholder(key)),label(key))).join("") +
    host.map(v => linkRow(phaseLink(t,v),label(v.phase)+" · 讨论主持")).join("");
  return section("",heading("users",label(c.role),claimStatus(t,c),c.claim_id,"reserved") +
    properties([["职责",esc(c.role)],["范围",label(c.scope)],["分工",c.assignment],
      ["目标批次",c.target!=="current" && label(c.target)],["跳过批次",esc(c.after_batch)],["认领时间",timestamp(c.created_at)]]) +
    (later ? '<p class="notice">后续审查认领，未加入当前批次，不计入本轮审查人数。</p>' : "")) +
    section("认领人 · 当前登记",identity(t,p)+badge(p.status)) +
    section("关联阶段",stages) + section("分工与路径",part && assignmentDetails(t,[part])) +
    section("执行记录",rows.map(e => runLink(t,e)).join("") || "尚无执行记录");
}

function answerDetails(q,answer) {
  if (!answer) return "";
  const {text,option_id,...rest} = answer;
  return `<p class="body">${answerText(q,answer)}</p>${Object.keys(rest).length ? `<pre>${esc(JSON.stringify(rest,null,2))}</pre>` : ""}`;
}
function questionInfo(t,q) {
  const visit = t.visits.find(v => v.questions.includes(q.interaction_id));
  const answers = q.decisions.map(d => `<div class="decision">${answerDetails(q,d.answer)}
    <small>${timestamp(d.timestamp)} · ${who(t,d.recorded_by)} · ${esc(d.decision_id)}</small>
    ${d.supersedes ? `<small>修订 ${esc(d.supersedes)}</small>` : ""}
    ${objectRow(t,"question",d.confirmed_by,"查看修订确认")}</div>`).join("") || answerDetails(q,q.answer);
  const links = t.interactions.filter(item => item.duplicate_of === q.interaction_id || item.interaction_id === q.duplicate_of);
  const choices = q.options.map(o => esc(o.label) || label(o.id)).join("、");
  return section("",heading("messages-square",label(q.kind),badge(q.status),q.interaction_id,visual(q.status)[0]) +
    `<p class="question-body">${esc(q.question)}</p>` +
    (isWaiting(q) ? '<p class="notice">等待用户确认，请在原会话中答复。</p>' : "") +
    properties([
      ["发起人",personLink(t,t.by.agent.get(q.created_by)) || who(t,q.created_by)],
      ["发起时间",timestamp(q.created_at)], ["关联阶段",visit ? linkRow(phaseLink(t,visit),label(visit.phase)) : label(q.phase)],
      ["影响范围",label(q.scope.kind)+" · "+q.scope.ids.map(id => q.scope.kind === "phase" ? label(id) : esc(id)).join("、")],
      ["备选项",choices],["建议",esc(q.recommendation)],["取消人",q.cancelled_by && who(t,q.cancelled_by)],
    ])) +
    section("答复与审批记录",answers + (q.apply_on_resume?"<p>将在任务恢复时应用。</p>":"")) +
    section(q.duplicate_of?"已合并至":"合并记录",links.map(item => questionLink(t,item)).join("")) +
    section("关联执行",forQuestion(t,q).map(({e}) => runLink(t,e)).join("")) +
    section("接续认领",objectRow(t,"claim",q.successor_claim_id,esc(q.successor_claim_id))) +
    section("关联发现",(q.answer?.finding_ids || []).map(id => findingLink(t,id)).join(""));
}
function findingInfo(t,f) {
  const source = t.by.execution.get(f.source_execution_id);
  const {reports,fixes,checks} = findingRecords(t,f);
  const verifications = checks.flatMap(m => m.verifications.filter(v => v.finding_id === f.finding_id)
    .map(v => `<div class="evidence">${badge(v.outcome)}<p class="body">${esc(v.evidence)}</p>
      ${fileLink(t,t.by.artifact.get(evidenceId(m)))}${fileLink(t,m)}${objectRow(t,"execution",m.execution_id,"执行 · "+esc(m.execution_id))}</div>`));
  const evidence = f.evidence.map(item => typeof item === "string" ? `<p class="body">${esc(item)}</p>` :
    `<pre>${esc(JSON.stringify(item,null,2))}</pre>`).join("");
  const related = [f.duplicate_of,...f.merged_from].filter(Boolean);
  return section("",heading("review",esc(f.title),severity(f)+badge(f.status),f.finding_id,"attention") +
    properties([["审查者",personLink(t,t.by.agent.get(f.source_participant_id))],
      ["审查轮次",roundText(t,f)],["波次 / 批次",[f.wave_id,f.batch_id].filter(Boolean).map(esc).join(" · ")],
      ["分类",label(f.category)+" · "+label(f.scope)],["代码快照",esc(f.snapshot_id)],
      ["设计版本",f.design_version && "v"+f.design_version || ""],["争议编号",esc(f.conflict_id)]])) +
    section("触发条件",esc(f.scenario)) +
    section("实际行为",esc(f.actual)) + section("预期行为",esc(f.expected)) +
    section("影响",esc(f.impact)) + section("修复建议",esc(f.suggestion)) +
    section("证据",evidence) + section("待核实项",f.uncertainties?.length && esc(JSON.stringify(f.uncertainties))) +
    section("验证方法",esc(f.verification)) +
    section("修复记录",fixes.map(m => `<p class="body">${esc(m.fixes[f.finding_id] || f.fix_evidence)}</p>` +
      fileLink(t,m)+fileLink(t,t.by.artifact.get(evidenceId(m)))+objectRow(t,"execution",m.execution_id,"修复执行 · "+esc(m.execution_id))).join("") || esc(f.fix_evidence)) +
    section("复核结果",verifications.join("") || (f.verification_evidence || []).map(v => badge(v.outcome)+esc(v.evidence)).join("")) +
    section("来源与关联报告",(source ? runLink(t,source.e) : "") + reports.map(m => fileLink(t,m)).join("") +
      f.source_message_ids.filter(id => !t.by.artifact.has(id)).map(id => objectRow(t,"event",id,"讨论 · "+esc(id))).join("")) +
    section("合并记录",related.map(id => findingLink(t,id)).join("") + esc(f.merge_reason));
}
function artifactInfo(t,m) {
  const row = relatedRow(t,ref("artifact",artifactId(m)));
  const person = t.by.agent.get(m.participant_id);
  const source = m.source || m;
  const findings = t.findings.filter(f => source.execution_id && (f.source_execution_id === source.execution_id ||
    source.finding_ids?.includes(f.finding_id) || source.fixes?.[f.finding_id] || source.verifications?.some(v => v.finding_id === f.finding_id)));
  const related = findings.map(f => findingLink(t,f.finding_id) + t.reports.filter(report => report !== source &&
    report.verifications?.some(v => v.finding_id === f.finding_id)).map(report => fileLink(t,t.by.artifact.get(evidenceId(report)))).join("")).join("");
  return section("",heading("file-text",artifactTitle(m),m.status ? badge(m.status) : "",artifactId(m),"reserved") +
    properties([["类型",m.type === "evidence"?"验证证据":label(m.type)],["版本",m.version && "v"+m.version],
      ["提交时间",m.timestamp && timestamp(m.timestamp)],["阶段",m.phase && label(m.phase)],
      ["审查轮次",roundText(t,source)],["波次",esc(m.wave_id)],["批次",esc(m.batch_id)],
      ["报告编号",esc(m.report_id)],["修复轮次",m.review_round>0 && "第 "+m.review_round+" 轮"]])) +
    section("提交时身份",identity(t,person,m)) +
    section("关联执行",row && runLink(t,row.e)) +
    section("关联发现与证据",related) +
    section("关联文档",m.source ? fileLink(t,m.source) : hasEvidence(m) ? fileLink(t,t.by.artifact.get(evidenceId(m))) : "") +
    section("",linkRow(objectLink(t,"artifact",artifactId(m),{expand:true}),"专注阅读","scan"));
}
function eventInfo(t,m) {
  const [glyph,text,tone] = eventStyle(m);
  const row = t.by.execution.get(m.execution_id);
  const q = t.by.question.get(m.interaction_id);
  const person = t.by.agent.get(m.participant_id);
  const output = t.by.artifact.get(m.message_id) || (row && m.type==="submit" && outputFor(t,row.e));
  return section("",heading(glyph,text,"",eventId(m),tone) +
    properties([["发生时间",timestamp(m.timestamp)],["参与者",personLink(t,person) || eventAuthor(t,m)],
      ["阶段",m.phase && label(m.phase)],["职责",m.role && label(m.role)],["审查批次",esc(m.batch_id)]])) +
    section("事件内容",!output && m.body && `<p class="body">${esc(m.body)}</p>`) +
    section("关联对象",(q ? questionLink(t,q) : "") + fileLink(t,output) + (row ? runLink(t,row.e) : "") +
      objectRow(t,"claim",m.claim_id,"认领 · "+esc(m.claim_id)));
}
const inspectors = {
  stage:["阶段记录",stageInfo], host:["联合讨论",(t,v) => stageInfo(t,v,true)],
  execution:["执行详情",executionInfo], agent:["Agent 详情",agentInfoPanel], claim:["认领详情",claimInfo],
  question:["用户交互",questionInfo], finding:["审查发现",findingInfo], artifact:["文档信息",artifactInfo], event:["协作事件",eventInfo],
};
function inspectContent(t) {
  const item = selectedObject(t,route.target);
  return (item ? inspectors[route.target.kind][1](t,item) : taskInfo(t)) + visibilityNote(t);
}
function renderInspector(t) {
  const title = route.target ? inspectors[route.target.kind][0] : "任务概况";
  const expand = route.target && route.target.kind !== "artifact" ?
    `<a class="icon" href="${localLink(t,route.target,{expand:true})}" title="展开到中央工作区" aria-label="展开到中央工作区">${icon("scan",16)}</a>` : "";
  paint($(".ins-head"),`${icon("panel-right",16)}<strong>${title}</strong>${expand}
    ${toolButton('data-toggle="inspector"',"关闭检查器","x")}`);
  if (paint($(".ins-content"),inspectContent(t)) && !ui.positions.inspector) $(".ins-content").scrollTop = 0;
}
function renderExpanded(t) {
  paint($(".stage-area"),`<article class="full-record">
    <div class="reader-tools"><a class="back-link" href="${localLink(t,route.target)}">${icon("back",16)}返回${workViews.find(([key]) => key===route.view)[2]}</a>
      <h2>${inspectors[route.target.kind][0]}</h2></div>
    <div class="reading-area" data-scroll="expanded-${esc(recordKey(route.target))}" tabindex="0">
      <div class="record-body">${inspectContent(t)}</div>
    </div></article>`);
}
