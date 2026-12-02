export function replay(events){
 const base=2000, rows=new Map(), skipped=new Set(), equity=[{time:null,balance:base}]; let balance=base,peak=base,drawdown=0,fees=0,trades=0,wins=0,correct=0,marketCorrect=0,settled=0,modelError=0,marketError=0,expected=0,last=null,model=null,errors=0;
 const close=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<1e-6;
 const prob=p=>Number.isFinite(p)&&p>=0&&p<=1;
 for(const e of events){
   if(Number.isFinite(e.time))last=Math.max(last??e.time,e.time);
   if(e.event==="start"){
     if(!close(e.balance,balance)||(model&&model!==e.model_sha256))throw Error("Journal session mismatch");
     model=e.model_sha256;
   }else if(e.event==="decision"){
     if(rows.has(e.ticker)||skipped.has(e.ticker)||!e.ticker||!Number.isFinite(e.time)||!(e.time<e.close)||!prob(e.p)||!prob(e.mid)||(model&&e.model_sha256!==model))throw Error("Invalid or duplicate decision");
     if(e.trade){const t=e.trade;if(!["yes","no"].includes(t.side)||!Number.isInteger(t.quantity)||t.quantity<=0||!prob(t.price)||!Number.isFinite(t.fee)||t.fee<0||!close(t.quantity*t.price+t.fee,t.cost)||t.cost>balance||!Number.isFinite(t.edge)||[...rows.values()].some(r=>r.trade&&!r.result))throw Error("Invalid or overlapping trade");}
     rows.set(e.ticker,{...e,result:null,pnl:null});
   }else if(e.event==="settlement"){
     const r=rows.get(e.ticker);
     if(!r||r.result||!["yes","no"].includes(e.result)||!Number.isFinite(e.time)||e.time<r.close)throw Error("Invalid or duplicate settlement");
     const y=+(e.result==="yes"),t=r.trade,won=t?+(t.side===e.result):0,pnl=t?t.quantity*won-t.cost:0;
     if(!close(e.pnl,pnl)||!close(e.balance,balance+pnl))throw Error("Settlement accounting mismatch");
     balance+=pnl;peak=Math.max(peak,balance);drawdown=Math.max(drawdown,1-balance/peak);
     if(t){trades++;wins+=won;fees+=t.fee;expected+=t.quantity*t.edge;equity.push({time:e.time,balance});}
     settled++;correct+=+((r.p>=.5)===!!y);marketCorrect+=+((r.mid>=.5)===!!y);modelError+=(r.p-y)**2;marketError+=(r.mid-y)**2;
     Object.assign(r,{result:e.result,pnl,settlementTime:e.time});
   }else if(e.event==="skip"){skipped.add(e.ticker);}
   else if(e.event==="error"){errors++;}
   else if(e.event!=="summary")throw Error("Unknown journal event");
 }
 const history=[...rows.values()].reverse(),pending=history.filter(r=>!r.result),reserved=pending.reduce((a,r)=>a+(r.trade?.cost||0),0);
 return {balance,available:balance-reserved,reserved,net:balance-base,trades,wins,fees,correct,marketCorrect,settled,modelBrier:settled?modelError/settled:null,marketBrier:settled?marketError/settled:null,drawdown,expected,history,pending:pending.length,skipped:skipped.size,equity,last,model,errors};
}
