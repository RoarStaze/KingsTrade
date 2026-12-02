import {replay} from '../../docs/metrics.mjs';
import {readFileSync} from 'node:fs';
function tests(replay, fixture){
 const check=(v,m)=>{if(!v)throw Error(m)};
 const approx=(a,b)=>Math.abs(a-b)<1e-7;
 const d={event:"decision",ticker:"x",time:10,close:20,p:.8,mid:.6,trade:{side:"yes",quantity:2,price:.5,fee:.04,cost:1.04,edge:.28}};
 const s={event:"settlement",ticker:"x",time:21,result:"yes",pnl:.96,balance:2000.96};
 const raises=(e)=>{try{replay(e)}catch{return true}return false};
 check(approx(replay([]).balance,2000),"empty ledger");
 check(replay([d]).pending===1 && replay([d]).available===1998.96,"pending cost reserved");
 const r=replay([d,s]);check(r.trades===1&&r.wins===1&&r.correct===1&&approx(r.balance,2000.96)&&approx(r.expected,.56),"settlement accounting");
 check(raises([d,d]),"duplicate decision");
 check(raises([d,s,s]),"duplicate settlement");
 check(raises([d,{...s,pnl:3}]),"tampered pnl");
 check(raises([d,{...s,time:19}]),"early settlement");
 check(raises([{...d,p:1.2}]),"invalid probability");
 const actual=replay(fixture.trim().split("\n").map(JSON.parse));check(approx(actual.balance,2000.99)&&actual.settled===5&&actual.trades===3&&actual.correct===5&&approx(actual.fees,.41),"real journal reconciliation");
 return 9;
}
console.log(tests(replay,readFileSync(new URL('./fixture.jsonl',import.meta.url),'utf8'))+' test groups passed');
