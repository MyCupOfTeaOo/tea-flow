"use strict";

// 阶段栏和全图使用同一口径。局部入口确认不计入需求分析，补审和重开保留实际经过的阶段。
function flowStages(t) {
  const order = ["entry", ...Object.keys(t.phases)];
  const current = t.entry_confirmed === false ? "entry" : t.phase;
  return order.filter(key => {
    if (key === "done") return false;
    if (t.phase_entries[key]) return true;
    if (key === "requirements" && ["review","bug-review"].includes(t.mode)) return false;
    if (key === "entry" || t.phases[key] === "outside_scope" || t.lifecycle === "completed") return false;
    return order.indexOf(key) > order.indexOf(current);
  });
}

const approval = key => key === "entry" || key.endsWith("_approval");
const hasDiscussion = v => v.reviews.some(b=>b.conclusion || b.state==="discussing" || b.state==="settled");
const blockedStatus = {waiting_for_user:"待答复",waiting_for_dependency:"等待依赖",stop_requested:"等待停止"};

function claimRows(t,ids) {
  if(!ids?.length)return [];
  const rows=new Map();
  for(const p of t.people)for(const c of p.claims)rows.set(c.claim_id,{p,c});
  return ids.map(id=>rows.get(id)).filter(Boolean);
}
function phaseClaims(t,v) {
  if(v.seq && !v.current)return [];
  return claimRows(t,t.claim_preview.by_phase[v.phase]);
}
// 从有效认领读取会话的当前登记值。一个认领可以覆盖多个节点，清单按 claim_id 去重。
function advanceClaims(t) {
  const firstPhase=new Map();
  for(const phase of flowStages(t)) {
    if(t.phase_entries[phase])continue;
    for(const id of t.claim_preview.by_phase[phase] || []) {
      if(!firstPhase.has(id))firstPhase.set(id,phase);
    }
  }
  const rows=claimRows(t,[...firstPhase.keys(),...t.claim_preview.later]);
  if(!rows.length)return "";
  return `<section class="advance-claims" aria-label="提前认领">
    <h3>${icon("users",16)}提前认领 ${count(rows.length)}</h3>
    <div class="claim-cards">${rows.map(({p,c})=>{
      const phase=firstPhase.get(c.claim_id);
      const target=c.target==="next"?"下一批":c.target!=="current"?c.target:phase?"":"后续批次";
      const role=[label(c.role),c.assignment && "分工 "+c.assignment,esc(target)].filter(Boolean).join(" · ");
      return `<button class="claim-card" data-claim="${esc(c.claim_id)}" data-participant="${esc(p.participant_id)}"
        ${phase?`data-visit="${phase}" data-focus="${esc(c.claim_id)}"`:""}>
        <span class="claim-title"><strong>${role}</strong>${icon("right",13)}</span>
        <span>${esc(p.agent_name || p.participant_id)} · ${esc(p.platform || "平台未登记")}</span>
        <span>${esc(p.model || "模型未登记")} · 思考 ${esc(p.reasoning_effort || "未登记")}</span>
        ${sessionInfo(p)}</button>`;
    }).join("")}</div>
  </section>`;
}
function claimDetails(t,{p,c}) {
  const target=c.target==="next" ? "下一批" : c.target==="current" ? "" : c.target;
  const part=c.role==="implementer" && t.implementation?.assignments.find(a=>a.assignment===c.assignment);
  const info=[c.claim_id,c.scope==="once"?"单次认领":"持续认领",target,c.assignment && "分工 "+c.assignment];
  return `<div class="flow-record" data-record="${esc(c.claim_id)}">
    <div class="event"><strong>${label(c.role)} · ${esc(c.role)}</strong>${pill("已认领","violet")}</div>
    <p>${esc(name(p))}</p>
    <p class="meta">${esc(info.filter(Boolean).join(" · "))}</p>
    ${part?`<p>${esc(part.name)} · ${esc(part.paths.join("、"))}</p>`:""}
    <p class="agent-info">${agentInfo(p)}</p>${flowSession(p)}
    <p class="meta">${c.created_at?shortDate(c.created_at)+" 登记":""}${p.status==="paused"?" · 成员已暂停":""}</p>
  </div>`;
}

// 未认领时还没有 Execution，按 Monitor 的关卡和实际分工展示空缺。
function claimGap(t) {
  if(t.lifecycle!=="active" || !t.missing_role)return "";
  if(t.gate==="awaiting_host")return `${label(t.missing_role)}主持人未就位`;
  if(t.gate!=="awaiting_claim")return "";
  const parts=t.phase==="implementation"?t.implementation?.assignments:t.repairs;
  const missing=(parts||[]).filter(p=>p.status==="unclaimed").map(p=>p.assignment);
  const scope=missing.length?"分工 "+missing.join("、"):phase(t);
  return `${scope}无人认领，等待${label(t.missing_role)}（${esc(t.missing_role)}）`;
}

function flowNotices(t) {
  const gap=claimGap(t);
  const active=executions([t]).filter(({e})=>t.active_executions.includes(e.execution_id));
  const blocked=active.filter(({e})=>blockedStatus[e.status]);
  const running=active.filter(({e})=>e.status==="running").length;
  const issues=blocked.map(({e,p})=>{
    const visit=t.visits.findLast(v=>v.executions.includes(e.execution_id));
    const who=e.assignment?"分工 "+e.assignment:label(e.role);
    return `<button data-visit="${visit.seq}" data-focus="${esc(e.execution_id)}" data-participant="${esc(p.participant_id)}">
      ${who} · ${esc(name(p))} · ${blockedStatus[e.status]}${icon("right",14)}</button>`;
  }).join("");
  return `${gap?`<div class="flow-blocked">${icon("warn",16)}<strong>等待负责人</strong>
      <button data-visit="${t.visits.at(-1).seq}" data-focus="vacancy">${gap}${icon("right",14)}</button>
      ${running?`<span>另有 ${running} 项执行中</span>`:""}</div>`:""}
    ${issues?`<div class="flow-blocked">${icon("warn",16)}<strong>${blocked.length} 项执行受阻</strong>
    ${issues}${running?`<span>另有 ${running} 项执行中</span>`:""}</div>`:""}
    ${advanceClaims(t)}`;
}

function flowPage(t) {
  return `<div class="flow-heading"><div>
    <a class="breadcrumb" href="${taskLink(t)}">${icon("back",16)}返回任务进度</a>
    <div class="title-line"><h1>${esc(t.title)}</h1>${status(t)}</div></div>
    <div class="view-mode"><button data-mode="map">全流程</button><button data-mode="trace">按次展开</button></div>
  </div>
  <section class="panel flow-panel">
    <div class="flow-toolbar">
      <h2>${icon("flow",19)}完整流程图</h2>
      <div class="legend"><span>实际流转</span><span>回退与复审</span><span>可能路径</span></div>
      <div class="zoom">
        <button data-zoom="out" aria-label="缩小">−</button><button data-zoom="fit">适应宽度</button>
        <button data-zoom="in" aria-label="放大">+</button><button data-zoom="now">定位当前</button>
      </div>
    </div>
    ${flowNotices(t)}
    <div class="flow-content"><div class="diagram" tabindex="0" aria-label="流程图，可滚动查看"></div>
      <aside class="inspector" aria-live="polite"></aside></div>
  </section>`;
}

function visitData(t) {
  const byId = new Map(executions([t]).map(row=>[row.e.execution_id,row]));
  const batches = new Map(t.batches.map(b=>[b.batch_id,b]));
  const questions = new Map(t.interactions.map(q=>[q.interaction_id,q]));
  return t.visits.map((v,i)=>({
    ...v, current:i===t.visits.length-1,
    rows:v.executions.map(id=>byId.get(id)), reviews:v.batches.map(id=>batches.get(id)),
    questions:v.interactions.map(id=>questions.get(id)),
  }));
}

function chair(t,v) {
  const result = v.reviews.find(b=>b.conclusion)?.conclusion;
  const msg = result && t.activity.find(m=>m.message_id===result.message_id);
  const pid = result?.participant_id || (v.current && t.discussion?.participant_id);
  return {person:msg || t.people.find(p=>p.participant_id===pid),msg};
}

function flowSession(p) {
  if (!p) return "";
  const roles = [...new Set(p.claims.map(c=>c.role))];
  return sessionInfo(p) + (roles.length>1 ?
    `<p class="meta">同一参与者的职责 · ${roles.map(label).join("、")}</p>` : "");
}

function flowInspector(t, visits, selected) {
  const same = visits.filter(v=>v.phase===selected.phase);
  const {phase:key,rows,questions,reviews} = selected;
  const index = visits.indexOf(selected);
  const claims=phaseClaims(t,selected).map(row=>claimDetails(t,row)).join("");
  const gap=selected.current && claimGap(t);
  const controls = same.length > 1 ? `<div class="visit-picker">${same.map(v=>
    `<button data-visit="${v.seq}" aria-pressed="${v===selected}">第 ${v.number} 次</button>`).join("")}</div>` : "";
  const timeline = selected.seq ? `<div class="visit-nav">
    <button data-visit="${visits[index-1]?.seq}" ${index===0?"disabled":""} aria-label="上一步">‹</button>
    <span>第 ${index+1} / ${visits.length} 步 · 事件 #${selected.seq}</span>
    <button data-visit="${visits[index+1]?.seq}" ${selected.current?"disabled":""} aria-label="下一步">›</button>
    </div>` : "";
  const execution = rows.map(({p,e,group})=>{
    const person = e.agent || p;
    const output = t.activity.find(m=>m.execution_id===e.execution_id && (isReport(m) || m.tests));
    const progress = t.activity.find(m=>m.execution_id===e.execution_id && m.type==="progress");
    const paths = e.write_paths || e.paths;
    return `<div class="flow-record" data-record="${esc(e.execution_id)}">
      <div class="event"><strong>${label(e.role)}${e.assignment ? " · 分工 "+e.assignment : ""}</strong>${executionStatus({e,group})}</div>
      <a class="more" href="${taskLink(t,"executions",e.execution_id)}">${esc(e.execution_id)} · ${esc(name(person))}${icon("right",13)}</a>
      <p class="agent-info">${e.agent?"启动时":"当前"} · ${agentInfo(person)}</p>
      ${flowSession(p)}
      ${e.batch_id ? `<p class="meta">${esc(e.batch_id)} · ${esc(e.role)}</p>` : ""}
      ${paths?.length ? `<p>${esc(paths.join("、"))}</p>` : ""}
      ${e.failure || e.skip_reason || progress ? `<p>${esc(e.failure || e.skip_reason || progress.body)}</p>` : ""}
      ${e.dependency_count ? `<p>等待 ${e.dependency_count} 条定向澄清回复</p>` : ""}
      ${output ? more(taskLink(t,isReport(output)?"reports":"docs",output.message_id),
        isReport(output)?reportTitle(output):"查看结果和测试证据") : ""}
      ${e.document_id ? more(taskLink(t,"docs",e.document_id),"查看提交文档") : ""}
    </div>`;
  }).join("");
  const {person,msg} = chair(t,selected);
  const host = reviews.length ? `<div class="flow-record" data-record="host">
    <strong>联合讨论 · ${key==="design_review"?"Designer":"Reporter"}</strong>
    <p>${person?esc(name(person)):"未登记主持人"}</p>
    ${person ? `<p class="agent-info">${agentInfo(person)}</p>` : ""}
    ${flowSession(t.people.find(p=>p.participant_id===person?.participant_id))}
    ${reviews.map(b=>`<p class="meta">${label(b.role)} · 有效独立提交 ${b.independent}/${b.minimum} · ${label(b.state)}</p>`).join("")}
    ${msg ? more(eventLink(t,msg),"查看主持结论") : ""}</div>` : "";
  const question = q=>`<a class="flow-record" href="${eventLink(t,q)}">
    <div class="event"><strong>${label(q.kind)}</strong>${pill(label(q.status),q.status==="answered"?"jade":"amber")}</div>
    ${q.scope.kind==="execution"?`<p class="meta">涉及执行 · ${esc(q.scope.ids.join("、"))}</p>`:""}
    <p>${esc(q.question)}</p>${answer(q)}${moreText(q.interaction_id)}</a>`;
  const pending = questions.filter(q=>q.status==="waiting_for_user").map(question).join("");
  const answered = questions.filter(q=>q.status!=="waiting_for_user").map(question).join("");
  return `<div class="inspect-title">
    <div class="event"><h2>${label(key)}</h2>${pill(selected.current ? phase(t)+reason(t) : selected.seq?"历史节点":"未进入",selected.current?"jade":"")}</div>
    <p class="meta">进入 ${same.length} 次${approval(key) || key==="done" ? "" : " · 启动执行 "+(t.execution_starts[key]||0)+" 次"}</p>
    ${controls}${timeline}
    ${selected.at ? `<p class="meta">${date(selected.at)}${selected.wave_id?" · "+esc(selected.wave_id):""}</p>` : ""}
    </div>${gap?`<div class="flow-record vacancy" data-record="vacancy"><strong>${gap}</strong>
      ${t.scope.length?`<p>任务范围 · ${esc(t.scope.join("、"))}</p>`:""}</div>`:""}
    ${pending}${execution}${host}${answered}${claims}
    ${!gap && !execution && !host && !questions.length && !claims ? `<div class="flow-record">${selected.seq ?
      (key==="done" ? "已确认交付" : "本次尚无执行或交互记录") : "此阶段尚未进入，实际路径由任务状态和审批决定。"}</div>` : ""}`;
}

function moreText(id) {
  return `<span class="more">${esc(id)}${icon("right",14)}</span>`;
}


// 分工是并列分支。同一分工的重试留在同一分支里，逐条记录可在节点详情核对。
function flowCards(t,v,host=false) {
  const key=v.phase;
  const claims=phaseClaims(t,v);
  const claimed=({p,c},title)=>({title,person:p,state:"claimed",record:c.claim_id});
  if (host) {
    const reserved=claims.find(({c})=>c.role==="designer" || c.role==="reporter");
    if(reserved)return [claimed(reserved,key==="design_review"?"设计讨论":"审查讨论")];
    if(v.current && t.gate==="awaiting_host")return [{title:"联合讨论",state:"awaiting_host",record:"vacancy",
      subtitle:label(t.missing_role)+"主持人未就位"}];
    const settled = v.reviews.length && v.reviews.every(b=>b.state==="settled");
    const discussing = v.reviews.some(b=>b.state==="discussing");
    return [{title:key==="design_review"?"设计讨论":"审查讨论",record:"host",
      person:chair(t,v).person, state:settled?"completed":discussing?"running":"pending",
      subtitle:settled?"讨论已汇合":discussing?"联合讨论中":"等待独立提交"}];
  }
  if (approval(key) || key==="done") {
    const question = v.questions.filter(q=>["workflow_choice","design_approval","fix_scope_approval","delivery_approval"].includes(q.kind)).at(-1);
    return [{title:label(key), decision:approval(key), subtitle:question ?
      label(question.answer?.option_id || question.status) : v.seq ? "已进入" : "尚未进入",
      state:question?.status==="waiting_for_user"?"waiting_for_user":v.seq?"completed":"pending"}];
  }
  const branches=new Map();
  const multi=["implementation","fix"].includes(key);
  const review=reviewPhase(key);
  const roles=key==="design_review"?["design-reviewer","design-reviewer"]:t.code_review_roles;
  if (multi && (v.current || !v.seq)) {
    const parts=key==="implementation"?t.implementation?.assignments:t.repairs;
    for (const part of parts || []) {
      branches.set(part.assignment,{title:label(key)+" · "+part.assignment,subtitle:part.name||"待修复",
        person:t.people.find(p=>p.participant_id===part.participant_id),state:part.status,
        record:part.status==="unclaimed"?"vacancy":null});
    }
  }
  for(const row of claims) {
    const {c}=row;
    if(review && !roles.includes(c.role))continue;
    const id=review?c.claim_id:c.assignment || key;
    const title=review?label(c.role):label(key)+(c.assignment?" · "+c.assignment:"");
    branches.set(id,claimed(row,title));
  }
  const branchOf=new Map();
  for (const {e,p} of v.rows) {
    const id=review ? branchOf.get(e.retry_of) || e.execution_id : e.assignment || key;
    branchOf.set(e.execution_id,id);
    const title=review ? label(e.role) : label(key)+(e.assignment?" · "+e.assignment:"");
    const prior=branches.get(id);
    const card={title,person:e.agent||p,state:e.status,subtitle:label(e.status),record:e.execution_id};
    if(prior?.record && prior.state!=="claimed" && prior.state!=="unclaimed")card.previous=prior;
    branches.set(id,card);
  }
  if (review) {
    for(const b of v.reviews) {
      if(v.current && b.missing)branches.set(b.batch_id,{title:label(b.role),state:"pending",subtitle:`缺 ${b.missing} 名独立审查者`});
    }
    if(!v.seq) {
      const assigned=claims.map(({c})=>c.role);
      for(const role of roles) {
        const index=assigned.indexOf(role);
        if(index>=0)assigned.splice(index,1);
        else branches.set(branches.size+"-open",{title:label(role),state:"unclaimed",subtitle:"独立审查"});
      }
    }
  }
  if (!branches.size) {
    const missing=v.current && t.gate==="awaiting_claim" && t.missing_role;
    branches.set(key,missing ? {title:label(key),state:"unclaimed",record:"vacancy",subtitle:"缺少"+label(missing)} :
      {title:label(key),state:"pending",subtitle:v.seq?"尚无执行":"尚未进入"});
  }
  return [...branches.values()];
}

const boxW=192, boxH=76, pitch=92;
function shorten(value,limit=24) {
  let text="",length=0;
  for (const ch of String(value)) {
    length+=ch.charCodeAt(0)>255?2:1;
    if (length>limit) return text+"…";
    text+=ch;
  }
  return text;
}
function drawNode(t,card,v,x,y,selected,trace) {
  const active = v.current && !["closed","completed"].includes(t.lifecycle);
  const blocked=active && !card.decision && (blockedStatus[card.state] ||
    (card.state==="unclaimed" && "无人认领") || (card.state==="awaiting_host" && "缺主持人"));
  const tone = blocked ? "blocked" : card.state==="claimed" ? "claimed"
    : ["failed","stale","stopped","skipped","cancelled"].includes(card.state) ? "interrupted"
    : ["waiting_for_user","waiting_for_dependency","stop_requested","paused"].includes(card.state) ? "waiting"
    : card.state==="completed" ? "finished" : active && card.state!=="pending" ? "running" : "future";
  const person=card.person;
  const member=person && t.people.find(p=>p.participant_id===person.participant_id);
  const session=member ? ` · ${esc(member.participant_id)} · 会话 ID ${esc(member.session_id || "未登记")}` : "";
  const sub=person ? [person.platform,person.agent_name || person.participant_id].filter(Boolean).join(" · ") : card.subtitle;
  const model=person ? (person.model || "模型未登记")+" · "+(person.reasoning_effort || "思考未登记")
    : card.decision ? "用户决定" : label(card.state);
  const badge=blocked || (card.state==="claimed" ? (v.seq?"已认领":"提前认领") :
    card.record==="host" ? (v.phase==="design_review"?"Designer":"Reporter") :
    active && card.state==="running" ? "执行中" :
    active && person && card.state==="pending" ? "待开始" :
    trace ? label(card.state) : (t.phase_entries[v.phase]||0)+" 次");
  const key=v.seq || v.phase;
  return `<g role="button" tabindex="0" class="flow-node ${tone} ${selected===v?"chosen":""}" data-visit="${key}" data-focus="${esc(card.record)}"
    data-participant="${esc(member?.participant_id)}" aria-label="${card.title} · ${badge} · ${esc(sub)} · ${esc(model)}${session}" transform="translate(${x-boxW/2} ${y-boxH/2})">
    <title>${card.title} · ${esc(sub)} · ${esc(model)}${session} · ${label(card.state)}</title>
    <rect class="node-bg" width="${boxW}" height="${boxH}" rx="11"/>
    <g transform="translate(0 ${member?-6:0})">
    ${card.decision?'<path d="M17 12l6 6-6 6-6-6z"/>':'<circle cx="17" cy="19" r="4.5"/>'}
    <text x="29" y="24" class="node-title">${card.title}</text>
    <text x="180" y="24" text-anchor="end" class="node-count">${badge}</text>
    <text x="13" y="${member?41:45}" class="node-agent">${esc(shorten(sub))}</text>
    <text x="13" y="${member?57:64}" class="node-model">${esc(shorten(model,27))}</text>
    </g>
    ${member ? `<g class="node-identity ${participantColor(member)}">
      <rect x="11" y="55" width="60" height="16" rx="4"/>
      <text x="41" y="67" text-anchor="middle" class="node-participant">${esc(member.participant_id)}</text>
      <text x="77" y="67" class="node-session">${esc(shortSession(member.session_id))}</text>
    </g>` : ""}
  </g>`;
}
function drawing(w,h,edges,nodes) {
  const arrows=["past","possible","backtrack"].map(type=>`<marker id="arrow-${type}" viewBox="0 0 10 10" refX="8" refY="5"
    markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path class="${type}" d="M0 0L10 5 0 10Z"/></marker>`).join("");
  return `<svg class="flow-graph" role="group" aria-label="Tea Flow 任务流程图" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">
    <defs>${arrows}</defs>${edges.join("")}${nodes.join("")}</svg>`;
}
function edge(d,type="past",arrow=true) {
  return `<path class="edge ${type}" d="${d}" ${arrow ? `marker-end="url(#arrow-${type})"` : ""}/>`;
}
function caption(x,y,text,type="past") {
  return `<text x="${x}" y="${y}" class="edge-text ${type}" text-anchor="middle">${esc(text)}</text>`;
}
const placeholder=phase=>({phase,rows:[],questions:[],reviews:[]});
function reviewPhase(key) {return key==="design_review" || key==="code_review";}

// 将真实经过的边叠在模式图上。主路线向下折返，右侧分支交付，左侧分支返回复审。
function flowMap(t,visits,selected) {
  const keys=flowStages(t);
  const points={},nodes=[],edges=[];
  const byPhase=new Map(visits.map(v=>[v.phase,v]));
  byPhase.set(selected.phase,selected);
  const used=new Map();
  for(let i=1;i<visits.length;i++){
    const pair=visits[i-1].phase+">"+visits[i].phase;
    used.set(pair,(used.get(pair)||0)+1);
  }
  const entry=keys.includes("entry"), design=keys.includes("design_review"), code=keys.includes("code_review");
  const early=keys.includes("requirements");
  const layout=[];
  if (entry && (early || !design)) layout.push(["entry"]);
  if (early || design || keys.includes("design")) layout.push([early?"requirements":"entry","design","design_review","design_host"]);
  if (design || keys.includes("implementation") || keys.includes("design_approval"))
    layout.push([code?"implementation":"delivery_approval","design_approval","design_revision"]);
  if (code) {
    layout.push(["code_review","code_host","report","delivery_approval"]);
    layout.push(["fix",null,"fix_approval","done"]);
  } else layout.push(["done"]);
  let top=28;
  for (const row of layout) {
    const groups=row.map((id,col)=>{
      const host=id==="design_host"||id==="code_host";
      const key=host?id.replace("_host","_review"):id;
      if (!key || (key!=="done"&&!keys.includes(key)) || points[id]) return null;
      const v=byPhase.get(key)||placeholder(key);
      return {id,v,cards:flowCards(t,v,host),x:148+col*244};
    }).filter(Boolean);
    if(!groups.length)continue;
    const height=Math.max(...groups.map(g=>g.cards.length))*pitch;
    for(const g of groups) {
      const y=top+height/2;
      const ys=g.cards.map((card,i)=>y+(i-(g.cards.length-1)/2)*pitch);
      g.cards.forEach((card,i)=>nodes.push(drawNode(t,card,g.v,g.x,ys[i],selected,false)));
      points[g.id]={x:g.x,y,ys,phase:g.v.phase,top:ys[0]-boxH/2,bottom:ys.at(-1)+boxH/2};
    }
    top+=height+52;
  }
  const mapped=new Set();
  function connect(from,to,kind="",text="") {
    const a=points[from],b=points[to];
    if (!a || !b) return;
    const n=used.get(a.phase+">"+b.phase);
    if (a.phase!==b.phase) mapped.add(a.phase+">"+b.phase);
    const actual=reviewPhase(from) ? visits.some(v=>v.phase===a.phase && hasDiscussion(v)) : n;
    const type=!actual?"possible":kind==="back"?"backtrack":"past";
    const note=text+(n>1?" ×"+n:"");
    if(kind==="resume") {
      const x=a.x-116;
      edges.push(edge(`M${a.x-55} ${a.bottom} V${a.bottom+20} H${x} V${b.top-18} H${b.x} V${b.top-4}`,"backtrack"));
      edges.push(caption(x-26,a.bottom+14,note,"backtrack"));
    } else if (kind==="return") {
      // 审批退回时从两节点上方绕回，避免掩盖正向边。
      const y=a.top-23;
      edges.push(edge(`M${a.x+42} ${a.top} V${y} H${b.x-42} V${b.top-4}`,actual?"backtrack":"possible"));
      if(note) edges.push(caption((a.x+b.x)/2,y-7,note,actual?"backtrack":"possible"));
    } else if (a.y===b.y) {
      const dir=Math.sign(b.x-a.x);
      const x1=a.x+dir*boxW/2,x2=b.x-dir*(boxW/2+4),mid=(a.x+b.x)/2;
      for(const y of a.ys) edges.push(edge(`M${x1} ${y} H${mid} V${b.y}`,type,false));
      for(const y of b.ys) edges.push(edge(`M${mid} ${b.y} V${y} H${x2}`,type));
      if(note)edges.push(caption(mid,b.y-9,note,type));
    } else if (kind==="left" || kind==="back"&&a.x===148) {
      const mid=20;
      for(const y of a.ys) edges.push(edge(`M${a.x-boxW/2} ${y} H${mid} V${b.y}`,type,false));
      for(const y of b.ys) edges.push(edge(`M${mid} ${b.y} V${y} H${b.x-boxW/2-4}`,type));
      if (note) edges.push(caption(82,(a.top+b.bottom)/2+4,note,type));
    } else if (from==="design_host") {
      edges.push(edge(`M${a.x} ${a.bottom} V${b.y} H${b.x+boxW/2+4}`,type));
    } else {
      const down=b.y>a.y, y1=down?a.bottom:a.top, y2=down?b.top-4:b.bottom+4;
      const via=(y1+y2)/2;
      edges.push(edge(`M${a.x} ${y1} V${via} H${b.x} V${y2}`,type));
      if(note)edges.push(caption((a.x+b.x)/2+38,via+4,note,type));
    }
  }
  if (entry) connect("entry",visits[1]?.phase || keys.find(k=>k!=="entry"));
  connect("requirements","design");
  connect("design",design?"design_review":"design_approval");
  connect("design_review","design_host");
  connect("design_host","design_revision");
  connect("design_revision","design_approval");
  connect("design_revision","design_review","back","再查漏");
  connect("design_approval","design_revision","return","退回");
  connect("design_approval",code?"implementation":"delivery_approval");
  connect("implementation","code_review","left");
  connect("code_review","code_host");
  connect("code_host","report");
  connect("report","delivery_approval");
  connect("report","fix_approval","","需修复");
  connect("fix_approval","fix","","批准");
  connect("fix","code_review","back","复审");
  if(used.has("fix_approval>report"))connect("fix_approval","report","back","退回");
  if(used.has("report>fix"))connect("report","fix","resume","续修");
  if(used.has("delivery_approval>report"))connect("delivery_approval","report","return","退回");
  connect("delivery_approval","done");
  // 重开、需求变更、跨阶段补审可能走出常规模式图，保留逐次视图中的全部实际连接。
  const extra=[...used.keys()].some(pair=>!mapped.has(pair));
  return {svg:drawing(1028,top-24,edges,nodes),extra};
}

// 逐次视图只连接相邻的已提交阶段，可追溯同波补审、重开、跳过和任意回退。
function flowTrace(t,visits,selected) {
  const layers=[];
  for(const v of visits) {
    layers.push({v,cards:flowCards(t,v)});
    if(hasDiscussion(v)) {
      layers.push({v,cards:flowCards(t,v,true),host:true});
    }
  }
  const w=Math.max(820,200+Math.max(...layers.map(g=>g.cards.length))*216);
  const center=(w+142)/2, nodes=[],edges=[];
  let previous, y=70;
  for(const {v,cards,host} of layers) {
    const xs=cards.map((_,j)=>center+(j-(cards.length-1)/2)*216);
    const revisit=!host&&v.number>1;
    if(previous) {
      const split=y-64;
      const type=revisit?"backtrack":"past";
      for(const x of previous)edges.push(edge(`M${x} ${y-138+boxH/2} V${split-8} H${center} V${split}`,type,false));
      for(const x of xs)edges.push(edge(`M${center} ${split} H${x} V${y-boxH/2-4}`,type));
      if(revisit || v.reopened)edges.push(caption(92,split+4,v.reopened?"重开":"再次进入","backtrack"));
    }
    nodes.push(`<g class="layer-label"><text x="24" y="${y-9}">${host?"讨论汇合":label(v.phase)}</text>
      <text x="24" y="${y+13}">${host?label(cards[0].state):"第 "+v.number+" 次 · #"+v.seq}</text></g>`);
    // 失败后重新开工沿原分工向下延伸，不会把同一个人的重试画成并行分工。
    const attempts=cards.map(card=>{
      const stack=[];
      for(let c=card;c;c=c.previous)stack.push(c);
      return stack.reverse();
    });
    const extra=(Math.max(...attempts.map(stack=>stack.length))-1)*128;
    attempts.forEach((stack,j)=>{
      const x=xs[j];
      stack.forEach((card,k)=>{
        const cy=y+k*128;
        if(k) {
          edges.push(edge(`M${x} ${cy-128+boxH/2} V${cy-boxH/2-4}`,"backtrack"));
          edges.push(caption(x+27,cy-60,"重试","backtrack"));
        }
        nodes.push(drawNode(t,card,v,x,cy,selected,true));
      });
      if(extra>(stack.length-1)*128)edges.push(edge(`M${x} ${y+(stack.length-1)*128+boxH/2} V${y+extra+boxH/2}`,"past",false));
    });
    y+=138+extra;
    previous=xs;
  }
  return drawing(w,y-70,edges,nodes);
}

function mountFlow(t,key) {
  const visits=visitData(t);
  const chart=$(".diagram"), inspector=$(".inspector"), panel=$(".flow-panel");
  let selected=visits.filter(v=>v.phase===key).at(-1) || (flowStages(t).includes(key)?placeholder(key):visits.at(-1));
  let mode=key==="trace"?"trace":"map",scale=null;
  function resize() {
    const svg=chart.querySelector("svg");
    const {width,height}=svg.viewBox.baseVal;
    const widthRatio=(chart.clientWidth-4)/width;
    const ratio=scale===null?Math.max(.76,widthRatio):scale || widthRatio;
    svg.setAttribute("width",width*ratio);
    svg.setAttribute("height",height*ratio);
  }
  function focusSelection() {
    const node=chart.querySelector(".focused") || chart.querySelector(".chosen");
    if(!node)return;
    const r=node.getBoundingClientRect(), b=chart.getBoundingClientRect();
    chart.scrollTop+=r.top-b.top+(r.height-chart.clientHeight)/2;
    chart.scrollLeft+=r.left-b.left+(r.width-chart.clientWidth)/2;
  }
  function paint(focus,initial=false,participant=null) {
    const map=mode==="map" ? flowMap(t,visits,selected) : null;
    if(initial && map?.extra && selected.seq)mode="trace";
    chart.innerHTML=mode==="map"?map.svg:flowTrace(t,visits,selected);
    if(mode==="map" && map.extra)chart.insertAdjacentHTML("afterbegin",
      '<p class="notice">本任务还有跨阶段流转，切换到“按次展开”查看完整路径。</p>');
    for(const text of chart.querySelectorAll(".node-model,.node-agent,.node-session")) {
      const limit=text.classList.contains("node-session")?104:166;
      if(text.getComputedTextLength()>limit) {
        text.setAttribute("textLength",limit);
        text.setAttribute("lengthAdjust","spacingAndGlyphs");
      }
    }
    inspector.innerHTML=flowInspector(t,visits,selected);
    for(const card of panel.querySelectorAll(".claim-card"))card.classList.remove("picked");
    // 从阶段链接直接进入时，只有该阶段唯一对应一名参与者才自动联动。
    const participants=new Set(Array.from(chart.querySelectorAll(".chosen"),node=>node.dataset.participant).filter(Boolean));
    const id=participant || (participants.size===1 && [...participants][0]);
    if(id)for(const node of chart.querySelectorAll(".flow-node")){
      if(node.dataset.participant===id)node.classList.add("same-person");
    }
    inspector.scrollTop=0;
    for(const btn of document.querySelectorAll("[data-mode]"))btn.setAttribute("aria-pressed",btn.dataset.mode===mode);
    resize();
    if(focus)focusSelection();
  }
  function select(button) {
    const {visit:id,focus,participant}=button.dataset;
    selected=visits.find(v=>String(v.seq)===id) || placeholder(id);
    if(!selected.seq && mode==="trace") {
      mode="map";
      scale=null;
    }
    paint(!chart.contains(button),false,participant);
    let target=inspector;
    if(focus){
      const record=Array.from(inspector.querySelectorAll("[data-record]")).find(el=>el.dataset.record===focus);
      const node=Array.from(chart.querySelectorAll(".chosen")).find(el=>el.dataset.focus===focus);
      node?.classList.add("focused");
      const card=Array.from(panel.querySelectorAll(".claim-card")).find(el=>el.dataset.claim===focus);
      card?.classList.add("picked");
      if(button.dataset.claim)focusSelection();
      if(record){
        record.classList.add("focused");
        target=record;
        if(record.getBoundingClientRect().bottom>inspector.getBoundingClientRect().bottom)
          inspector.scrollTop+=record.getBoundingClientRect().top-inspector.getBoundingClientRect().top-8;
      }
    }
    if(matchMedia("(max-width: 820px)").matches)target.scrollIntoView({block:"nearest"});
  }
  for(const btn of document.querySelectorAll("[data-mode]"))btn.onclick=()=>{
    mode=btn.dataset.mode;
    if(mode==="trace"&&!selected.seq)selected=visits.at(-1);
    scale=null;
    paint(true);
  };
  panel.onclick=event=>{
    const later=event.target.closest(".claim-card:not([data-visit])");
    if(later) {
      // 指定批次和跳过本批的认领只展示登记信息，不在当前批次画出虚构的执行。
      const [row]=claimRows(t,[later.dataset.claim]);
      for(const card of panel.querySelectorAll(".claim-card"))card.classList.remove("picked");
      for(const node of chart.querySelectorAll(".flow-node"))node.classList.remove("chosen","focused","same-person");
      later.classList.add("picked");
      inspector.scrollTop=0;
      inspector.innerHTML=`<div class="inspect-title"><h2>后续审查认领</h2>
        <p class="meta">未加入当前批次，不计入本轮审查人数。</p></div>${claimDetails(t,row)}`;
      if(matchMedia("(max-width: 820px)").matches)inspector.scrollIntoView({block:"nearest"});
      return;
    }
    const node=event.target.closest("[data-visit]");
    if(node)select(node);
    const action=event.target.closest("[data-zoom]")?.dataset.zoom;
    if(!action)return;
    if(action==="now"){selected=visits.at(-1);paint(true);return;}
    const svg=chart.querySelector("svg");
    const ratio=svg.width.baseVal.value/svg.viewBox.baseVal.width;
    scale=action==="fit"?0:Math.min(2.2,Math.max(.25,ratio+(action==="in" ? .2 : -.2)));
    resize();
    focusSelection();
  };
  chart.onkeydown=event=>{
    if(["Enter"," "].includes(event.key)&&event.target.hasAttribute("data-visit")){
      event.preventDefault();
      select(event.target);
      chart.querySelector(".chosen")?.focus();
    }
  };
  paint(Boolean(key) || chart.clientWidth<800,true);
  window.onresize=()=>{if(chart.isConnected)resize();};
}
