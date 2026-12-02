import {replay} from './metrics.mjs';
const URL='https://raw.githubusercontent.com/RoarStaze/KingsTrade/paper-state/paper_journal.jsonl';
const $=id=>document.getElementById(id);
const cash=n=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(n);
const signed=n=>(n>0?'+':'')+cash(n);
const pct=n=>n==null?'—':(100*n).toFixed(2)+'%';
const ratio=(n,d)=>d?n/d:null;
const date=n=>n==null?'Start':new Date(n*1000).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
let current=null,page=0,busy=false;
function elem(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e}
function tone(n){return n>0?'positive':n<0?'negative':''}
function render(m){
 const stats=[['Settled balance',cash(m.balance),'Starting balance $2,000'],['Net paper P&L',signed(m.net),pct(m.net/2000)+' return',tone(m.net)],['Forecast accuracy',pct(ratio(m.correct,m.settled)),m.correct+' / '+m.settled+' settled'],['Trade win rate',pct(ratio(m.wins,m.trades)),m.wins+' / '+m.trades+' settled trades'],['Available paper cash',cash(m.available),cash(m.reserved)+' reserved'],['Fees paid',cash(m.fees),'Settled paper trades'],['Maximum drawdown',pct(m.drawdown),'Settled equity only'],['Pending predictions',String(m.pending),m.skipped+' data-skip events']];
 $('stats').replaceChildren(...stats.map(([name,v,sub,c])=>{const el=elem('div',null,'stat');el.append(elem('small',name),elem('strong',v,c),elem('span',sub));return el}));
 const comps=[['KingsTrade',m.modelBrier,false],['Kalshi midpoint',m.marketBrier,true]];
 $('comparison').replaceChildren(...comps.map(([name,v,market])=>{const el=elem('div',null,'metric'),lab=elem('div',null,'metric-label'),bar=elem('div',null,market?'bar market':'bar'),i=elem('i');lab.append(elem('span',name),elem('strong',v==null?'—':v.toFixed(5)));i.style.width=(v==null?0:100*v)+'%';bar.append(i);el.append(lab,bar);return el}));
 const value=[['Expected net profit',m.expected],['Simulated net profit',m.net]];
 $('value').replaceChildren(...value.map(([k,v])=>{const r=elem('div',null,'value-row');r.append(elem('span',k),elem('strong',signed(v),tone(v)));return r}));
 $('model').textContent=m.model?'Frozen model SHA-256: '+m.model:'No model recorded';
}
function chart(){
 if(!current)return;
 let data=current.equity;const range=$('range').value;if(range!=='all')data=data.slice(-Number(range)-1);
 const w=680,h=260,left=76,right=18,top=16,bottom=34,vals=data.map(d=>d.balance),min=vals.reduce((a,b)=>Math.min(a,b),Infinity),max=vals.reduce((a,b)=>Math.max(a,b),-Infinity),pad=Math.max((max-min)*.15,.05),lo=min-pad,hi=max+pad;
 const x=i=>left+(data.length===1?0:i/(data.length-1))*(w-left-right),y=v=>top+(hi-v)/(hi-lo)*(h-top-bottom);
 const ns='http://www.w3.org/2000/svg';function svg(tag,attrs,text){const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(text!=null)e.textContent=text;return e}
 const root=svg('svg',{viewBox:'0 0 '+w+' '+h,role:'img','aria-label':'Settled bankroll history, from '+cash(data[0].balance)+' to '+cash(data.at(-1).balance)});
 for(let j=0;j<5;j++){const v=lo+(hi-lo)*j/4,yy=y(v);root.append(svg('line',{x1:left,x2:w-right,y1:yy,y2:yy,class:'gridline'}),svg('text',{x:left-8,y:yy+4,'text-anchor':'end',class:'axis'},cash(v)))}
 if(data.length>1)root.append(svg('polyline',{points:data.map((d,i)=>x(i)+','+y(d.balance)).join(' '),class:'chartline'}));
 for(let i=0;i<data.length;i++){const d=data[i],dot=svg('circle',{cx:x(i),cy:y(d.balance),r:data.length>100?2:4,class:'point'});if(data.length<=100)dot.setAttribute('tabindex','0');dot.append(svg('title',{},date(d.time)+' · '+cash(d.balance)));root.append(dot)}
 root.append(svg('text',{x:left,y:h-8,class:'axis'},date(data[0].time)));if(data.length>1)root.append(svg('text',{x:w-right,y:h-8,'text-anchor':'end',class:'axis'},date(data.at(-1).time)));
 $('chart').replaceChildren(root);$('chart-caption').textContent='Showing '+(data.length-1)+' completed trade changes. Vertical scale adjusts to the selected period.';
}
function history(){
 if(!current)return;const f=$('filter').value,list=current.history.filter(r=>f==='all'||f==='trade'&&r.trade||f==='skip'&&!r.trade||f==='pending'&&!r.result),size=25;
 page=Math.max(0,Math.min(page,Math.ceil(list.length/size)-1));
 const rows=list.slice(page*size,(page+1)*size).map(r=>{const t=r.trade,tr=elem('tr');const result=r.result?(r.result==='yes'?'UP':'DOWN'):'Pending';const cells=[date(r.close),pct(r.p),pct(r.mid),t?(t.side==='yes'?'UP':'DOWN')+' × '+t.quantity:'No trade',t?cash(t.price):'—',t?pct(t.edge):'—',result,t&&r.pnl!=null?signed(r.pnl):'—'];cells.forEach((c,i)=>{const td=elem('td',c,i===7&&r.pnl!=null?tone(r.pnl):'');if(i===0)td.title=r.ticker;tr.append(td)});return tr});
 if(!rows.length){const tr=elem('tr'),td=elem('td','No matching recorded predictions.');td.colSpan=8;tr.append(td);rows.push(tr)}
 $('rows').replaceChildren(...rows);$('count').textContent=list.length?String(page*size+1)+'–'+Math.min((page+1)*size,list.length)+' of '+list.length+' predictions':'0 predictions';$('prev').disabled=page===0;$('next').disabled=(page+1)*size>=list.length;
}
async function refresh(){
 if(busy)return;busy=true;$('refresh').disabled=true;
 try{const response=await fetch(URL+'?t='+Date.now(),{cache:'no-store',signal:AbortSignal.timeout(15000)});if(!response.ok)throw Error('HTTP '+response.status);const raw=await response.text();if(!raw.trim())throw Error('Empty journal');const next=replay(raw.trim().split('\n').map(JSON.parse));current=next;render(next);chart();history();$('error').hidden=true;const age=next.last==null?Infinity:Math.max(0,(Date.now()/1000-next.last)/60);$('status').textContent='Fetched '+new Date().toLocaleTimeString()+' · '+(next.last==null?'No dated events':'Last dated event '+date(next.last))+(age>130?' · journal may be stale':'');}
 catch(e){$('error').textContent='Journal refresh failed: '+e.message+(current?'. Showing last successful snapshot.':'. No verified data available.');$('error').hidden=false;$('status').textContent=current?'Offline / stale snapshot':'Not connected';}
 finally{busy=false;$('refresh').disabled=false}
}
$('refresh').addEventListener('click',refresh);$('range').addEventListener('change',chart);$('filter').addEventListener('change',()=>{page=0;history()});$('prev').addEventListener('click',()=>{page--;history()});$('next').addEventListener('click',()=>{page++;history()});refresh();setInterval(refresh,30000);
