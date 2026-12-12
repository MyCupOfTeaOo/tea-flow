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

const placeholder = phase => ({phase, rows:[], questions:[], reviews:[]});
const reviewPhase = key => key === "design_review" || key === "code_review";
function phaseClaims(t,v) {
  if (v.seq && !v.current) return [];
  return (t.claim_preview.by_phase[v.phase] || []).map(id => t.by.claim.get(id)).filter(Boolean);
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

function chair(t,v) {
  const result = v.reviews.find(b=>b.conclusion)?.conclusion;
  const msg = result && t.activity.find(m=>m.message_id===result.message_id);
  const pid = result?.participant_id || (v.current && t.discussion?.participant_id);
  return {person:msg || t.people.find(p=>p.participant_id===pid),msg};
}

// 分工是并列分支。同一分工的重试留在同一分支里，逐条记录可在节点详情核对。
function flowCards(t,v,host=false) {
  const key=v.phase;
  const claims=phaseClaims(t,v);
  const claimed=({p,c},title)=>({title,person:p,state:"claimed",record:c.claim_id});
  if (host) {
    const reserved=claims.find(({c})=>c.role==="designer" || c.role==="reporter");
    if(reserved)return [claimed(reserved,key==="design_review"?"设计讨论":"审查讨论")];
    if(v.current && t.discussion && !t.discussion.participant_id)return [{title:"联合讨论",state:"awaiting_host",record:"vacancy",
      subtitle:label(t.missing_role)+"主持人未就位"}];
    const settled = v.reviews.length && v.reviews.every(b=>b.state==="settled");
    const discussing = v.reviews.some(b=>b.state==="discussing");
    return [{title:key==="design_review"?"设计讨论":"审查讨论",record:"host",
      person:chair(t,v).person, state:settled?"completed":discussing?"running":"pending",
      subtitle:settled?"讨论已汇合":discussing?"联合讨论中":"等待独立提交"}];
  }
  if (approval(key) || key==="done") {
    const question = v.questions.filter(q=>["workflow_choice","design_approval","fix_scope_approval","delivery_approval"].includes(q.kind)).at(-1);
    const completed = question?.status === "answered" || key === "done" && v.seq;
    return [{title:stageTitle(v), decision:approval(key), question, subtitle:v.seq ? "已进入" : "尚未进入",
      state:completed ? "completed" : question?.status || "pending"}];
  }
  const branches=new Map();
  const multi=["implementation","fix"].includes(key);
  const review=reviewPhase(key);
  const roles=key==="design_review"?["design-reviewer","design-reviewer"]:t.code_review_roles;
  if (multi && (v.current || !v.seq)) {
    const parts=key==="implementation"?t.implementation?.assignments:t.repairs;
    for (const part of parts || []) {
      branches.set(part.assignment,{title:label(key)+" · "+part.assignment,subtitle:part.name||"待修复",
        person:t.by.agent.get(part.participant_id),state:part.status,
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
    const card={title,person:e.agent||p,state:e.status,record:e.execution_id};
    if(prior?.record && prior.state!=="claimed" && prior.state!=="unclaimed")card.previous=prior;
    branches.set(id,card);
  }
  if (review) {
    for(const b of v.reviews) {
      if(v.current && b.missing)branches.set(b.batch_id,{title:label(b.role),state:"unclaimed",subtitle:`缺 ${b.missing} 名独立审查者`});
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


// 三种布局只决定坐标和连线。节点内容、链接、状态与选择由此处统一生成。
const boxW = 198, boxH = 82;
const graphMode = () => route.mode || "current";
const canvasState = () => ui.canvases[graphMode()];
function graphSelection(t) {
  const target = route.target;
  if (!target) return t.current;
  if (["stage","host"].includes(target.kind)) return stageVisit(t,target);
  const row = relatedRow(t,target);
  if (row) return visitFor(t,target) || rowVisit(t,row.e) || t.current;
  if (target.kind === "claim") {
    const key = target.at || t.stages.find(key => t.claim_preview.by_phase[key]?.includes(target.id));
    if (key) return key === t.current.phase ? t.current : placeholder(key);
  }
  return t.visits.find(v => v.interactions.includes(target.id)) || t.current;
}
function cardForSelection(card) {
  for (let c=card; c; c=c.previous) {
    if (route.target?.kind === "execution" && route.target.id === c.record) return c;
  }
  return card;
}
function nodeData(t,card,v,host) {
  const row = t.by.execution.get(card.record), claim = t.by.claim.get(card.record);
  const agent = card.person;
  const person = t.by.agent.get(agent?.participant_id);
  const part = v.phase === "implementation" && t.implementation?.assignments.find(a =>
    row ? a.execution_id === row.e.execution_id : a.assignment === claim?.c.assignment);
  const title = part?.name ? esc(part.name) : card.title;
  const symbol = host ? "messages-square" : card.decision ? "clipboard-check" : ({
    requirements:"file-text", design:"design", design_revision:"design", implementation:"implement",
    fix:"implement", report:"file", done:"circle-check",
  })[v.phase] || (card.title === label("bug-reviewer") ? "bug-review" : "shield-check");
  const target = row ? ref("execution",card.record,v.seq) : claim ? ref("claim",card.record,v.phase) :
    stageRef(v,host?"host":"stage");
  const question = row ? waitingFor(t,row.e) : card.question;
  let [tone,glyph,text] = visual(card.state);
  if (claim && !v.seq) text = "提前认领";
  if (v.current && card.state === "unclaimed") [tone,glyph,text] = ["blocked","lock-keyhole","无人认领"];
  if (card.state === "waiting_for_dependency") text = "等待澄清";
  if (row?.e.discussion_done && card.state === "submitted") text = "已确认讨论";
  if (host && card.state === "running") text = "联合讨论中";
  if (card.decision && card.question?.answer?.option_id) text = label(card.question.answer.option_id);
  if (card.decision && card.question?.answer?.option_id === "reject") [tone,glyph] = ["attention","back"];
  return {title,agent,person,part,row,target,question,tone,glyph,text,symbol};
}
function drawNode(t,card,v,x,y,host=false,height=boxH) {
  const {title,agent,person,part,row,target,question,tone,glyph,text,symbol} = nodeData(t,card,v,host);
  const duplicate = person && esc(name(agent)) === title;
  const compact = graphMode() === "map";
  const subtitle = person ? (duplicate ? esc([agent.platform,!compact && agent.model].filter(Boolean).join(" · ") || person.participant_id) :
    esc(name(agent)) + (part && !compact ? " · 分工 " + part.assignment : "")) :
    card.decision ? "用户审批" : esc(card.subtitle || "");
  const description = [label(v.phase), title, text, subtitle, person && agentInfo(agent),
    person && esc(person.participant_id),person && "会话 ID " + esc(person.session_id || "未登记")].filter(Boolean).join(" · ");
  const run = row?.e.execution_id || card.question?.interaction_id;
  const meta = graphMode() === "map" ? (v.number > 1 ? "第 " + v.number + " 次" : "") :
    run || (card.state === "claimed" ? card.record : v.seq && !host ? "第 "+v.number+" 次" : "");
  const mark = icon(glyph,13) + text;
  return `<foreignObject x="${x-boxW/2}" y="${y-height/2}" width="${boxW}" height="${height}">
    <div class="graph-card ${tone}${v.current?" current":""}" data-node="${esc(recordKey(target))}"
        data-phase="${v.phase}" data-visit="${v.seq || ""}" data-person="${esc(person?.participant_id)}" title="${description}">
      ${person ? `<a class="node-icon node-agent" href="${objectLink(t,"agent",person.participant_id)}"
        aria-label="查看 Agent · ${esc(name(agent))}" title="查看 Agent · ${esc(name(agent))}">${icon(symbol,17)}</a>`
        : `<span class="node-icon">${icon(symbol,17)}</span>`}
      <div class="node-name"><a class="node-main cut" href="${localLink(t,target)}" aria-label="${description}">${title}</a>
        <span class="node-sub cut">${subtitle}</span></div>
      <div class="node-foot">${question ? `<a class="node-question" href="${objectLink(t,"question",question.interaction_id)}"
          title="${esc(question.question)}">${mark}${icon("arrow-up-right",11)}</a>` : `<span>${mark}</span>`}
        <code>${esc(meta)}</code></div>
    </div></foreignObject>`;
}
function drawing(w,h,edges,nodes) {
  const arrows = ["past","possible","backtrack"].map(type => `<marker id="arrow-${type}" viewBox="0 0 10 10" refX="8" refY="5"
    markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path class="${type}" d="M0 0L10 5 0 10Z"/></marker>`).join("");
  return `<svg class="topology" role="group" aria-label="工作流拓扑" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">
    <defs>${arrows}</defs>${edges.join("")}${nodes.join("")}</svg>`;
}
function edge(d,type="past",arrow=true) {
  return `<path class="edge ${type}" d="${d}" ${arrow ? `marker-end="url(#arrow-${type})"` : ""}/>`;
}
function caption(x,y,text,type="past") {
  return `<text x="${x}" y="${y}" class="edge-text ${type}" text-anchor="middle">${esc(text)}</text>`;
}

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
  // 不同列各自留出前一组节点的高度，避免在并行分工两侧留下整行空白。
  const height=56, pitch=66, bottoms={};
  let baseline=0;
  for (const row of layout) {
    const groups=row.map((id,col)=>{
      const host=id==="design_host"||id==="code_host";
      const key=host?id.replace("_host","_review"):id;
      if (!key || (key!=="done"&&!keys.includes(key)) || points[id]) return null;
      const v=byPhase.get(key)||placeholder(key);
      return {id,v,host,cards:flowCards(t,v,host),x:148+col*244};
    }).filter(Boolean);
    if(!groups.length)continue;
    const y=Math.max(baseline ? baseline+height+25 : 0,...groups.map(g=>{
      const prior=bottoms[g.x];
      const gap=g.id==="design_revision" || g.id==="design_approval" ? 44 : 24;
      return (prior ? prior+gap : 16)+(g.cards.length-1)*pitch/2+height/2;
    }));
    for(const g of groups) {
      const ys=g.cards.map((card,i)=>y+(i-(g.cards.length-1)/2)*pitch);
      g.cards.forEach((card,i)=>nodes.push(drawNode(t,cardForSelection(card),g.v,g.x,ys[i],g.host,height)));
      points[g.id]={x:g.x,y,ys,phase:g.v.phase,top:ys[0]-height/2,bottom:ys.at(-1)+height/2};
      bottoms[g.x]=points[g.id].bottom;
    }
    baseline=y;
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
      // 初次审查和复审各自分叉到所有成员。两条路径错开，避免复审覆盖首审的箭头。
      const mid=kind==="back"?32:14;
      const offset=kind==="back"?8:-8;
      for(const y of a.ys) edges.push(edge(`M${a.x-boxW/2} ${y} H${mid} V${b.y}`,type,false));
      for(const y of b.ys) edges.push(edge(`M${mid} ${b.y} V${y+offset} H${b.x-boxW/2-4}`,type));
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
  if (entry) {
    const next=visits[1]?.phase || keys.find(k=>k!=="entry");
    connect("entry",next,next==="code_review"?"left":"");
  }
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
  return {svg:drawing(1028,Math.max(...Object.values(bottoms))+16,edges,nodes),extra};
}

// 逐次视图只连接相邻的已提交阶段，可追溯同波补审、重开、跳过和任意回退。
function flowTrace(t,visits) {
  const layers=[];
  for(const v of visits) {
    layers.push({v,cards:flowCards(t,v)});
    if(hasDiscussion(v)) {
      layers.push({v,cards:flowCards(t,v,true),host:true});
    }
  }
  const w=196+Math.max(...layers.map(g=>g.cards.length))*226;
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
        nodes.push(drawNode(t,card,v,x,cy,host));
      });
      if(extra>(stack.length-1)*128)edges.push(edge(`M${x} ${y+(stack.length-1)*128+boxH/2} V${y+extra+boxH/2}`,"past",false));
    });
    y+=138+extra;
    previous=xs;
  }
  return drawing(w,y-70,edges,nodes);
}


function upcomingStages(t) {
  if (["closed","completed"].includes(t.lifecycle) || t.phase === "done") return [];
  const current = t.current.phase;
  if (["fix","fix_approval"].includes(current)) {
    const reviews = ["code_review","report","delivery_approval","done"];
    return current === "fix_approval" ? ["fix",...reviews] : reviews;
  }
  return t.stages.slice(t.stages.indexOf(current)+1).filter(k => !["fix_approval","fix"].includes(k));
}
function localColumns(t) {
  const columns = [];
  function add(v,host=false) {
    columns.push({v,host,cards:flowCards(t,v,host).map(cardForSelection)});
  }
  for (const v of t.visits) {
    add(v);
    if (hasDiscussion(v) || (v.current && reviewPhase(v.phase))) add(v,true);
  }
  // 局部窗口仅预览相邻主路径，修复审批等条件分支保留在全流程中。
  for (const key of upcomingStages(t)) {
    const v = placeholder(key);
    add(v);
    if (reviewPhase(key)) add(v,true);
  }
  return columns;
}
function localGraph(t,selected,focus) {
  const columns = localColumns(t);
  const state = canvasState();
  const index = columns.findIndex(({v,host}) => v.seq === selected.seq && v.phase === selected.phase &&
    (route.target?.kind !== "host" || host));
  const anchor = index < 0 ? columns.findIndex(col => col.v.current) : index;
  const outside = anchor < state.start || anchor >= state.start+4;
  if (state.start == null || focus && outside) state.start = anchor-1;
  state.start = Math.max(0,Math.min(state.start,columns.length-4));
  const visible = columns.slice(state.start,state.start+4);
  const h=94, dx=274, dy=124, w=boxW;
  const width=w+(visible.length-1)*dx+48;
  const height=(Math.max(...visible.map(col=>col.cards.length))-1)*dy+h+24;
  const nodes=[], edges=[];
  const y=(col,i)=>height/2+(i-(col.cards.length-1)/2)*dy;
  visible.forEach((col,i)=>{
    const x=24+i*dx, next=visible[i+1];
    col.cards.forEach((item,j)=>{
      const cy=y(col,j);
      nodes.push(drawNode(t,item,col.v,x+w/2,cy,col.host,h));
      for (const side of [0,w]) {
        if (side===0 && !i || side===w && !next) continue;
        nodes.push(`<circle class="port ${visual(item.state)[0]}" cx="${x+side}" cy="${cy}" r="3.5"/>`);
      }
    });
    if(!next)return;
    const a=x+w,b=x+dx,mid=(a+b)/2;
    const pending=!next.v.seq || (next.host && !hasDiscussion(next.v));
    const type=pending?"possible":!next.host && next.v.number>1?"backtrack":"past";
    const curve=(x1,y1,x2,y2)=>{
      const half=(x1+x2)/2;
      edges.push(edge(`M${x1} ${y1} C${half} ${y1} ${half} ${y2} ${x2} ${y2}`, type,false));
    };
    if(col.cards.length===1 || next.cards.length===1) {
      col.cards.forEach((_,j)=>next.cards.forEach((_,k)=>curve(a,y(col,j),b,y(next,k))));
    } else {
      // 多对多先汇合再分岔，不把独立审查者和单份实施分工直接绑定。
      col.cards.forEach((_,j)=>curve(a,y(col,j),mid,height/2));
      next.cards.forEach((_,j)=>curve(mid,height/2,b,y(next,j)));
    }
  });
  const range = `<div class="range">
    <button data-shift="-1" aria-label="前一列" ${state.start===0?"disabled":""}>${icon("chevron-left",15)}</button>
    <span title="当前窗口">${stageTitle(visible[0].v)}${icon("arrow",13)}${stageTitle(visible.at(-1).v)}</span>
    <button data-shift="1" aria-label="后一列" ${state.start+4>=columns.length?"disabled":""}>${icon("right",15)}</button>
  </div>`;
  return {svg:drawing(width,height,edges,nodes),range};
}

function claimsMenu(t) {
  if (!t.advance.size) return "";
  return `<details class="claims-menu"><summary>${icon("clock-3",14)}提前认领 ${t.advance.size}${icon("chevron-down",13)}</summary>
    <div class="claim-cards" data-scroll="claims">${advanceRows(t).map(({c,p}) => {
      const key = t.stages.find(phase => !t.phase_entries[phase] && t.claim_preview.by_phase[phase]?.includes(c.claim_id));
      const target = c.target === "next" ? "下一批" : c.target !== "current" ? esc(c.target) : key ? label(key) : "后续批次";
      return `<a class="claim-card" href="${taskLink(t,"graph",ref("claim",c.claim_id,key),{mode:key?"map":route.mode})}">
        <strong>${esc(name(p))} · ${label(c.role)}${c.assignment?" · 分工 "+c.assignment:""}</strong>
        <span>${target} · ${agentInfo(p)}</span>${sessionInfo(p)}</a>`;
    }).join("")}</div></details>`;
}
function graphTools(t,layout) {
  const modes = [["","当前阶段"],["map","全流程"],["trace","按次展开"]];
  return `<nav class="segmented" aria-label="Graph 展示模式">${modes.map(([key,text]) =>
    `<a data-keep href="${localLink(t,route.target,{mode:key})}" ${route.mode===key?'aria-current="page"':""}>${text}</a>`).join("")}</nav>
    ${layout.extra ? `<a class="path-warning" href="${localLink(t,route.target,{mode:"trace"})}">${icon("git-branch",14)}另有跨阶段流转</a>` : ""}
    ${claimsMenu(t)}${layout.range || ""}`;
}
function graphFooter() {
  return `<div class="canvas-zoom">
    ${toolButton('data-scale="out"',"缩小","minus")}
    <button data-scale="reset" title="原始大小" aria-label="原始大小">100%</button>
    ${toolButton('data-scale="in"',"放大","plus")}
    ${toolButton('data-scale="fit"',"适应画布","scan")}
    ${toolButton('data-scale="now"',"定位当前阶段","focus")}
    </div><div class="legend"><span>实际流转</span><span>回退与复审</span><span>可能路径</span></div>`;
}
function renderGraph(t,focus) {
  const area = $(".stage-area"), mode = graphMode();
  const fresh = !$(".graph-surface") || $(".graph-surface").dataset.mode !== mode;
  if (fresh) {
    area.innerHTML = `<div class="graph-surface" data-mode="${mode}">
      <div class="canvas-bar"></div><div class="canvas-scroll" tabindex="0" aria-label="流程图，可拖动平移或使用方向键滚动"></div>
      <div class="canvas-bar">${graphFooter()}</div></div>`;
    bindCanvas($(".canvas-scroll"));
  }
  const selected = graphSelection(t);
  const layout = mode === "map" ? flowMap(t,t.visits,selected) :
    mode === "trace" ? {svg:flowTrace(t,t.visits)} : localGraph(t,selected,focus);
  const open = $(".claims-menu")?.open;
  paint($(".canvas-bar"),graphTools(t,layout));
  if (open && $(".claims-menu")) $(".claims-menu").open = true;
  const chart = $(".canvas-scroll"), state = canvasState();
  const changed = paint(chart,layout.svg);
  const target = route.target, person = relatedPerson(t,target);
  for (const node of chart.querySelectorAll(".graph-card")) {
    const sameStage = node.dataset.visit === String(selected.seq || "") && node.dataset.phase === selected.phase;
    const picked = sameStage && (target?.kind === "stage" || node.dataset.node === recordKey(target));
    node.classList.toggle("picked",picked);
    node.classList.toggle("same-person",!!person && node.dataset.person === person.participant_id);
    if (picked) node.querySelector(".node-main").setAttribute("aria-current","true");
    else node.querySelector(".node-main").removeAttribute("aria-current");
  }
  if (fresh || changed) {
    resizeCanvas();
    if (state.pos) chart.scrollTo(...state.pos);
  }
  if (!state.pos || focus && (!fresh || state.last !== recordKey(target))) centerCanvas(false);
  state.last = recordKey(target);
  saveCanvas();
}
function saveCanvas() {
  const surface = $(".graph-surface");
  if (!surface || !ui) return;
  const chart = surface.querySelector(".canvas-scroll");
  ui.canvases[surface.dataset.mode].pos = [chart.scrollLeft,chart.scrollTop];
}
function centerCanvas(force) {
  const chart = $(".canvas-scroll");
  const node = chart.querySelector(".picked") || chart.querySelector(".current.active,.current.attention,.current.blocked") ||
    chart.querySelector(".current") || chart.querySelector(".same-person");
  if (!node) return;
  const r = node.getBoundingClientRect(), b = chart.getBoundingClientRect();
  if (force || r.left<b.left || r.right>b.right) chart.scrollLeft += r.left-b.left+(r.width-chart.clientWidth)/2;
  if (force || r.top<b.top || r.bottom>b.bottom) chart.scrollTop += r.top-b.top+(r.height-chart.clientHeight)/2;
}
function resizeCanvas() {
  const svg = $(".topology");
  if (!svg) return;
  const chart = svg.parentElement;
  const {width,height} = svg.viewBox.baseVal;
  const fit = Math.min((chart.clientWidth-6)/width,(chart.clientHeight-6)/height);
  const scale = canvasState().scale;
  const minimum = graphMode() === "current" ? .8 : graphMode() === "trace" ? .95 : .73;
  const ratio = Math.max(.01,scale === "fit" ? fit : scale || Math.max(minimum,Math.min(1.12,fit)));
  svg.setAttribute("width",width*ratio);
  svg.setAttribute("height",height*ratio);
  $('[data-scale="reset"]').textContent = Math.round(ratio*100)+"%";
}
function zoomCanvas(value,clientX,clientY) {
  const svg = $(".topology"), chart = svg.parentElement;
  const before = svg.getBoundingClientRect(), bounds = chart.getBoundingClientRect();
  const x = clientX ?? bounds.left+bounds.width/2, y = clientY ?? bounds.top+bounds.height/2;
  canvasState().scale = value === "fit" ? value : Math.max(.12,Math.min(2.5,value));
  resizeCanvas();
  const after = svg.getBoundingClientRect();
  chart.scrollLeft += after.left-x+(x-before.left)*after.width/before.width;
  chart.scrollTop += after.top-y+(y-before.top)*after.height/before.height;
  saveCanvas();
}
const canvasRatio = () => $(".topology").width.baseVal.value / $(".topology").viewBox.baseVal.width;
function graphAction(t,{scale,shift}) {
  const state = canvasState();
  if (shift) {
    state.start += Number(shift);
    const col = localColumns(t)[state.start+(shift==="1"?3:0)];
    const target = stageRef(col.v,col.host?"host":"stage");
    go(localLink(t,target),true);
    centerCanvas(true);
  } else if (scale === "now") {
    state.start = null;
    state.scale = null;
    go(localLink(t,stageRef(t.current)),true);
    resizeCanvas();
    centerCanvas(true);
  } else zoomCanvas(scale === "fit" ? "fit" : scale === "reset" ? 1 : canvasRatio() + (scale === "in"?.15:-.15));
}
function bindCanvas(chart) {
  const points = new Map();
  let dragged = false;
  const distance = () => {
    const [a,b] = points.values();
    return Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY);
  };
  chart.onpointerdown = event => {
    if (event.button !== 0) return;
    if (!points.size) dragged = false;
    points.set(event.pointerId,event);
  };
  chart.onpointermove = event => {
    const last = points.get(event.pointerId);
    if (!last) return;
    const dx = event.clientX-last.clientX, dy = event.clientY-last.clientY;
    if (!dragged && points.size === 1 && Math.hypot(dx,dy)<5) return;
    dragged = true;
    chart.setPointerCapture(event.pointerId);
    if (points.size === 2) {
      const before = distance();
      points.set(event.pointerId,event);
      const [a,b] = points.values();
      if (before) zoomCanvas(canvasRatio()*distance()/before,(a.clientX+b.clientX)/2,(a.clientY+b.clientY)/2);
    } else {
      chart.scrollBy(-dx,-dy);
      points.set(event.pointerId,event);
    }
  };
  chart.onpointerup = chart.onpointercancel = event => points.delete(event.pointerId);
  chart.onpointerleave = event => { if (!chart.hasPointerCapture(event.pointerId)) points.delete(event.pointerId); };
  chart.ondragstart = () => false;
  chart.onclick = event => {
    if (dragged && event.detail) event.preventDefault();
  };
  chart.onwheel = event => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    zoomCanvas(canvasRatio()*Math.exp(-event.deltaY*.003),event.clientX,event.clientY);
  };
}
