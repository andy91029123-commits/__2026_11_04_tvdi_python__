const D=window.DATA,A=D.airports,ON=D&&window.CONFIG.charts,X=D.x;
const RK=['M0','SN','SG','ridge','gb','tree'];
const CX=[['M0','預測前一個月等級'],['SN','去年同月等級'],['gb','梯度提升預測後分級'],['rf','隨機森林分類'],['hgb','提升分類']];
const CPLX=['極簡，完全可解釋','極簡，完全可解釋','簡單，可解釋（一個倍數）','中等，可看各特徵係數','較高，需靠特徵重要性解釋','中等，可讀成是非題規則'];
const TAG={guess:'推測（未查證）',ev:'事件已查證，與人數變化的關係為推測',chart:'附圖'};
const tag=k=>`<span class="tag t-${k}">${TAG[k]}</span>`;
const SHORT=A;
const M=['預測前一個月人數','去年同月人數','季節成長算法','線性迴歸','梯度提升（主模型）','決策樹'];
const COL=['#8a8984','#eb6834','#1baf7a','#4a3aa7','#2a78d6','#008300'],GB=4;
const SET={'測試集2':'近期（114/11～115/10）','驗證集':'疫情後・選模型期（114 年 1～10 月）','測試集1':'疫情前歷史回測（106/5～109/1）'};
const fmt=v=>Math.round(v).toLocaleString(),pct=(v,d=1)=>v.toFixed(d)+'%';
const grade=v=>v>=200000?'A':v>=100000?'B':v>=50000?'C':'D';
const avg=a=>a.reduce((s,v)=>s+v,0)/a.length;
const rowsOf=(s,ap)=>D.rows[s].filter(r=>ap==null||r.ap===ap);
const err=(r,k)=>(r.p[k]-r.a)/r.a*100;
const mape=(rows,f)=>avg(rows.map(r=>Math.abs(f(r)-r.a)/r.a*100));
const M_=(s,k,ap)=>mape(rowsOf(s,ap),r=>r.p[k]);
const table=(h,rows)=>`<div class="scroll"><table><tr>${h.map(x=>`<th>${x}</th>`).join('')}</tr>${rows.map(r=>`<tr>${r.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</table></div>`;
const ttable=(h,rows)=>table(h,rows).replace('<table>','<table class="text">');
const numbers=(h,rows)=>`<details><summary>看數字</summary>${table(h,rows)}</details>`;
const legend=s=>`<div class="legend">${s.map(x=>`<span><i style="background:${x.c}"></i>${x.n}</span>`).join('')}</div>`;
const svg=(w,h,body,wide=true,label='')=>`<div class="scroll"><svg class="${wide?'wide':''}" viewBox="0 0 ${w} ${h}" role="img"${label?` aria-label="${label}${body.includes('data-tip')?'（可用左右方向鍵逐一查看數值）':''}"`:''}>${body}</svg></div>`;
const tip=t=>`data-tip="${t}"`;
const ax=(t,x,y)=>`<div class="axes"><span><b>圖表類型</b>：${t}</span><span><b>X 軸（橫軸）</b>：${x}</span><span><b>Y 軸（縱軸）</b>：${y}</span></div>`;
function ticks(lo,hi,n=5){const s0=(hi-lo)/n||1,p=10**Math.floor(Math.log10(s0)),s=[1,2,5,10].map(k=>k*p).find(k=>k>=s0),o=[];for(let v=Math.floor(lo/s)*s;v<=hi+s*.999;v+=s)o.push(+v.toFixed(6));return o}
/* 折線圖 */
function lines(labels,series,shade,marks=[]){
  const W=960,H=300,L=62,R=24,T=10,B=30,all=series.flatMap(s=>s.v).filter(v=>v!=null);
  const tk=ticks(Math.min(...all),Math.max(...all)),lo=tk[0],hi=tk[tk.length-1];
  const x=i=>L+(W-L-R)*i/(labels.length-1||1),y=v=>T+(H-T-B)*(1-(v-lo)/(hi-lo));
  let o=tk.map(v=>`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="#e4e3df"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v/1000}千</text>`).join('');
  if(shade)o+=`<rect x="${x(shade[0])}" y="${T}" width="${x(shade[1])-x(shade[0])}" height="${H-T-B}" fill="#000" opacity=".06"/><text x="${(x(shade[0])+x(shade[1]))/2}" y="${T+14}" text-anchor="middle">疫情期間（不使用）</text>`;
  const step=Math.ceil(labels.length/12);
  labels.forEach((l,i)=>{if(i%step==0)o+=`<text x="${x(i)}" y="${H-8}" text-anchor="middle">${l}</text>`});
  series.forEach(s=>{o+=`<path fill="none" stroke="${s.c}" stroke-width="2" ${s.dash?'stroke-dasharray="5 4"':''} d="${s.v.map((v,i)=>(i?'L':'M')+x(i)+' '+y(v)).join('')}"/>`});
  marks.forEach(([i,n])=>{o+=`<line x1="${x(i)}" x2="${x(i)}" y1="${T}" y2="${H-B}" stroke="#c92f2f" stroke-dasharray="4 3"/><circle cx="${x(i)}" cy="${T+10}" r="9" fill="#c92f2f"/><text x="${x(i)}" y="${T+14}" text-anchor="middle" fill="#fff" font-weight="700">${n}</text>`});
  const w=(W-L-R)/labels.length;
  labels.forEach((l,i)=>{o+=`<rect x="${x(i)-w/2}" y="${T}" width="${w}" height="${H-T-B}" fill="transparent" ${tip(l+'\n'+series.map(s=>s.n+'：'+fmt(s.v[i])).join('\n'))}/>`});
  return legend(series)+svg(W,H,o);
}
/* 橫條圖 */
function bars(items,unit='%',d=2){
  const W=720,L=220,max=Math.max(...items.map(i=>i.hi_!=null?i.hi_:i.v),.0001),sx=v=>(W-L-90)*Math.max(v,0)/max;
  return svg(W,items.length*34+6,items.map((it,i)=>{const w=sx(it.v),y=i*34+6,ci=it.lo_!=null;
    const ex=ci?`<line x1="${L+sx(it.lo_)}" x2="${L+sx(it.hi_)}" y1="${y+11}" y2="${y+11}" stroke="#0b0b0b" stroke-width="1.5"/><line x1="${L+sx(it.lo_)}" x2="${L+sx(it.lo_)}" y1="${y+5}" y2="${y+17}" stroke="#0b0b0b" stroke-width="1.5"/><line x1="${L+sx(it.hi_)}" x2="${L+sx(it.hi_)}" y1="${y+5}" y2="${y+17}" stroke="#0b0b0b" stroke-width="1.5"/>`:'';
    const tx=L+Math.max(w,ci?sx(it.hi_):0)+6;
    return `<text x="${L-8}" y="${y+16}" text-anchor="end" fill="#0b0b0b">${it.n}</text><rect x="${L}" y="${y}" width="${w}" height="22" rx="4" fill="${it.hi?'#2a78d6':'#b9b8b2'}" ${tip(it.n+'：'+it.v.toFixed(d)+unit+(ci?'\n範圍 '+it.lo_.toFixed(d)+' ～ '+it.hi_.toFixed(d)+unit:''))}/>${ex}<text x="${tx}" y="${y+16}">${it.v.toFixed(d)}${unit}</text>`}).join(''),false);
}
function periodPred(ap,s,ks){const r=rowsOf(s,ap);
  return lines(r.map(x=>x.m),[{n:'實際',c:'#0b0b0b',v:r.map(x=>x.a)},...ks.map(k=>({n:M[k],c:COL[k],dash:k==0,v:r.map(x=>x.p[k])}))])+ax('折線圖（實際與預測人數比較）','被預測的月份（民國年/月）','出境人數（單位：千人）')
   +numbers(['月份','實際',...ks.map(k=>M[k])],r.map(x=>[x.m,fmt(x.a),...ks.map(k=>fmt(x.p[k]))]))}
function hist(vals,curve,color='#9ec5f4'){
  const W=960,H=300,L=36,B=34,lo=Math.floor(Math.min(...vals)/5)*5,hi=Math.ceil(Math.max(...vals)/5)*5||5;
  const step=Math.max(2.5,Math.ceil((hi-lo)/24/2.5)*2.5),n=Math.ceil((hi-lo)/step)||1,c=Array(n).fill(0);
  vals.forEach(v=>c[Math.min(n-1,Math.floor((v-lo)/step))]++);
  const mu=avg(vals),sd=Math.sqrt(vals.reduce((s,v)=>s+(v-mu)**2,0)/(vals.length-1));
  const pdf=v=>vals.length*step*Math.exp(-.5*((v-mu)/sd)**2)/(sd*Math.sqrt(2*Math.PI)),top=Math.max(...c,curve?pdf(mu):0);
  const x=v=>L+(W-L-10)*(v-lo)/(n*step),y=v=>10+(H-B-10)*(1-v/top);
  let o=`<line x1="${L}" x2="${W-10}" y1="${H-B}" y2="${H-B}" stroke="#bbb"/>`;
  c.forEach((k,i)=>{const a=lo+i*step;o+=`<rect x="${x(a)+1}" y="${y(k)}" width="${x(a+step)-x(a)-2}" height="${H-B-y(k)}" rx="3" fill="${color}" ${tip('誤差 '+a+'% ～ '+(a+step)+'%\n'+k+' 筆')}/>`});
  ticks(lo,hi,8).filter(v=>v>=lo&&v<=lo+n*step).forEach(v=>o+=`<text x="${x(v)}" y="${H-18}" text-anchor="middle">${v}%</text>`);
  for(const v of ticks(0,top,4).filter(v=>v<=top&&v%1==0))o+=`<text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v}</text>`;
  if(curve){let p='';for(let i=0;i<=120;i++){const v=lo+n*step*i/120;p+=(i?'L':'M')+x(v)+' '+y(pdf(v))}o+=`<path d="${p}" fill="none" stroke="#0b0b0b" stroke-width="2"/>`}
  o+=`<text x="${W/2}" y="${H-2}" text-anchor="middle">預測誤差（正值＝高估，負值＝低估）</text>`;
  const sk=vals.length/((vals.length-1)*(vals.length-2))*vals.reduce((s,v)=>s+((v-mu)/sd)**3,0);
  return svg(W,H,o,false)+`<p class="note">共 ${vals.length} 筆；平均誤差 ${mu.toFixed(1)}%；偏態 ${sk.toFixed(2)}（0 代表左右對稱）。${curve?'黑線是同平均、同標準差的常態分配曲線，僅供比較形狀。':''}</p>`+ax(curve?'直方圖＋常態分配曲線':'直方圖','預測誤差（%）：正值＝高估、負值＝低估','筆數（落在該誤差範圍的月份數）');
}
function box(ap){
  const ks=[0,1,2,3,4,5],W=900,H=300,L=44,groups=['測試集1','測試集2'];
  const all=groups.flatMap(s=>rowsOf(s,ap).flatMap(r=>ks.map(k=>err(r,k))));
  const tk=ticks(Math.min(...all),Math.max(...all)),lo=tk[0],hi=tk[tk.length-1],y=v=>16+(H-60)*(1-(v-lo)/(hi-lo));
  let o=tk.map(v=>`<line x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="${v==0?'#c92f2f':'#e4e3df'}"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v}%</text>`).join(''),rows=[];
  groups.forEach((s,g)=>{const x0=L+20+g*(W-L)/2;
    ks.forEach((k,i)=>{const v=rowsOf(s,ap).map(r=>err(r,k)).sort((a,b)=>a-b),q=p=>{const h=(v.length-1)*p,l=Math.floor(h);return v[l]+((v[l+1]??v[l])-v[l])*(h-l)};
      const q1=q(.25),md=q(.5),q3=q(.75),f=1.5*(q3-q1),inn=v.filter(e=>e>=q1-f&&e<=q3+f),x=x0+i*66;
      o+=`<line x1="${x+20}" x2="${x+20}" y1="${y(inn[0])}" y2="${y(inn[inn.length-1])}" stroke="#52514e"/><rect x="${x}" y="${y(q3)}" width="40" height="${Math.max(1,y(q1)-y(q3))}" fill="${COL[k]}" opacity=".75" ${tip(M[k]+'\n中位數 '+md.toFixed(1)+'%\n中間一半 '+q1.toFixed(1)+'% ～ '+q3.toFixed(1)+'%')}/><line x1="${x}" x2="${x+40}" y1="${y(md)}" y2="${y(md)}" stroke="#fff" stroke-width="2"/>`;
      v.filter(e=>!inn.includes(e)).forEach(e=>o+=`<circle cx="${x+20}" cy="${y(e)}" r="4" fill="none" stroke="#0b0b0b" ${tip('特別大的誤差 '+e.toFixed(1)+'%')}/>`);
      rows.push([s=='測試集1'?'疫情前':'近期',M[k],pct(md),pct(q1),pct(q3)])});
    o+=`<text x="${x0+188}" y="${H-12}" text-anchor="middle" fill="#0b0b0b">${s=='測試集1'?'疫情前歷史回測（33 個月）':'近期（12 個月）'}</text>`});
  return legend(ks.map(k=>({n:M[k],c:COL[k]})))+svg(W,H,o)+`<p class="note">盒子是中間一半的誤差，白線是中位數，圓圈是特別大的誤差；越靠近紅色 0% 線越好。</p>`+ax('盒鬚圖（各方法預測誤差）','預測方法，左右分為疫情前歷史回測與近期兩段','預測誤差（%）：正值＝高估、負值＝低估')+numbers(['期間','方法','中位數','25%','75%'],rows);
}
function histPeople(ap){
  const v=D.history.filter(r=>{const yr=+r[0].split('/')[0];return yr<109||yr>112}).map(r=>r[ap+1]);
  const mn=Math.min(...v),mx=Math.max(...v),tk=ticks(mn,mx,10),step=tk[1]-tk[0],lo=tk[0],n=Math.floor((mx-lo)/step)+1,c=Array(n).fill(0);
  v.forEach(e=>c[Math.min(n-1,Math.floor((e-lo)/step))]++);
  const mu=avg(v),sd=Math.sqrt(v.reduce((s,e)=>s+(e-mu)**2,0)/(v.length-1)),pdf=e=>v.length*step*Math.exp(-.5*((e-mu)/sd)**2)/(sd*Math.sqrt(2*Math.PI));
  const W=960,H=300,L=36,B=34,top=Math.max(...c,pdf(mu)),x=e=>L+(W-L-28)*(e-lo)/(n*step),y=k=>10+(H-B-10)*(1-k/top);
  let o=`<line x1="${L}" x2="${W-10}" y1="${H-B}" y2="${H-B}" stroke="#bbb"/>`;
  c.forEach((k,i)=>{const a=lo+i*step;o+=`<rect x="${x(a)+1}" y="${y(k)}" width="${x(a+step)-x(a)-2}" height="${H-B-y(k)}" rx="3" fill="#9ec5f4" ${tip(fmt(a)+' ～ '+fmt(a+step)+' 人\n'+k+' 個月')}/>`});
  for(let i=0;i<=n;i++){const a=lo+i*step;if(n<=12||i%2==0)o+=`<text x="${x(a)}" y="${H-18}" text-anchor="middle">${a/1000}千</text>`}
  for(const k of ticks(0,top,4).filter(k=>k<=top&&k%1==0))o+=`<text x="${L-6}" y="${y(k)+4}" text-anchor="end">${k}</text>`;
  let pth='';for(let i=0;i<=120;i++){const e=lo+n*step*i/120;pth+=(i?'L':'M')+x(e)+' '+y(pdf(e))}
  o+=`<path d="${pth}" fill="none" stroke="#0b0b0b" stroke-width="2"/><text x="${W/2}" y="${H-2}" text-anchor="middle">每月出境人數</text>`;
  const sk=v.length/((v.length-1)*(v.length-2))*v.reduce((s,e)=>s+((e-mu)/sd)**3,0);
  return svg(W,H,o,false)+`<p class="note">長條越高，代表越多月份落在這個人數範圍。黑線是同平均、同標準差的常態分配曲線，僅供比較形狀。共 ${v.length} 個月（不含 109～112 年疫情期間）；每月平均 ${fmt(mu)} 人；偏態 ${sk.toFixed(2)}（0 代表左右對稱）。</p>`+ax('直方圖＋常態分配曲線（每月出境人數分布）','每月出境人數（分成數個人數區間）','月份數（落在該人數區間的月份有幾個）')}
function boxPeople(ap){
  const ys={};D.history.forEach(r=>{const yr=+r[0].split('/')[0];if(yr>=109&&yr<=112)return;(ys[yr]=ys[yr]||[]).push(r[ap+1])});
  const yrs=Object.keys(ys).map(Number).sort((a,b)=>a-b),all=yrs.flatMap(k=>ys[k]);
  const tk=ticks(Math.min(...all),Math.max(...all)),lo=tk[0],hi=tk[tk.length-1],W=960,H=320,L=62,B=34;
  const y=v=>12+(H-B-12)*(1-(v-lo)/(hi-lo)),cw=(W-L-10)/yrs.length,bw=Math.min(44,cw*.6),rows=[];
  let o=tk.map(v=>`<line x1="${L}" x2="${W-10}" y1="${y(v)}" y2="${y(v)}" stroke="#e4e3df"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v/1000}千</text>`).join('');
  yrs.forEach((yr,i)=>{const v=[...ys[yr]].sort((a,b)=>a-b),q=p=>{const h=(v.length-1)*p,l=Math.floor(h);return v[l]+((v[l+1]??v[l])-v[l])*(h-l)};
    const q1=q(.25),md=q(.5),q3=q(.75),f=1.5*(q3-q1),inn=v.filter(e=>e>=q1-f&&e<=q3+f),x=L+i*cw+cw/2,mu=avg(v);
    o+=`<line x1="${x}" x2="${x}" y1="${y(inn[0])}" y2="${y(inn[inn.length-1])}" stroke="#52514e"/><rect x="${x-bw/2}" y="${y(q3)}" width="${bw}" height="${Math.max(1,y(q1)-y(q3))}" rx="3" fill="#2a78d6" opacity=".75" ${tip(yr+' 年\n最少 '+fmt(v[0])+'\n最多 '+fmt(v[v.length-1])+'\n平均 '+fmt(mu))}/><line x1="${x-bw/2}" x2="${x+bw/2}" y1="${y(md)}" y2="${y(md)}" stroke="#fff" stroke-width="2"/>`;
    v.filter(e=>!inn.includes(e)).forEach(e=>o+=`<circle cx="${x}" cy="${y(e)}" r="4" fill="none" stroke="#0b0b0b" ${tip(yr+' 年特別的月份：'+fmt(e)+' 人')}/>`);
    o+=`<text x="${x}" y="${H-12}" text-anchor="middle">${yr}</text>`;
    rows.push([yr+' 年'+(yr==115?'（1～10 月）':''),fmt(v[0]),fmt(v[v.length-1]),fmt(mu)])});
  return svg(W,H,o)+`<p class="note">每個盒子是一年各月份的出境人數：盒子越高，代表那一年淡旺季差距越大；盒子越往上，代表那一年人越多。圓圈是特別多或特別少的月份。109～112 年受疫情影響不列入；115 年只有 1～10 月。</p>`+ax('盒鬚圖（各年度每月出境人數）','年度（民國年）','每月出境人數')+numbers(['年度','最少的月份','最多的月份','每月平均'],rows)}
function gradeGrid(pred,label){
  const months=rowsOf('測試集2',0).map(r=>r.m);let ok=0;const bad={A:0,B:0,C:0,D:0},cnt={A:0,B:0,C:0,D:0};
  const body=A.map((a,i)=>(gAp!=null&&gAp!=i)?'':`<tr><th>${SHORT[i]}</th>${rowsOf('測試集2',i).map(r=>{const t=grade(r.a),p=pred(r);cnt[t]++;if(t==p)ok++;else bad[t]++;
    const hide=(gOnlyErr&&t==p)||(gGrade&&gGrade!=t);
    return `<td class="${hide?'gX':'g'+t} ${t==p?'':'bad'}" ${tip(a+' '+r.m+'\n實際 '+t+'（'+fmt(r.a)+'）\n預測 '+p)}>${hide?'':(t==p?t:t+'→'+p)}</td>`}).join('')}</tr>`).join('');
  const tot=Object.values(cnt).reduce((s,v)=>s+v,0),nb=tot-ok;
  return `<div class="controls"><button data-gf="all" class="${!gOnlyErr&&!gGrade?'on':''}">全部</button><button data-gf="err" class="${gOnlyErr?'on':''}">只看預測錯誤</button>${[...'ABCD'].map(g=>`<button data-gf="${g}" class="${gGrade==g?'on':''}">只看實際 ${g} 級</button>`).join('')}<select data-s="gap"><option value="">全部航點</option>${A.map((a,i)=>`<option value="${i}" ${gAp===i?'selected':''}>${a}</option>`).join('')}</select></div>
  <p>${label}：${tot} 次中答對 <b>${ok}</b> 次（${pct(ok/tot*100)}），錯 <b>${nb}</b> 次；依實際等級：${[...'ABCD'].filter(g=>cnt[g]).map(g=>`${g} 級 ${cnt[g]} 次錯 ${bad[g]} 次`).join('、')}。</p><div class="scroll"><table class="grid"><tr><th></th>${months.map(m=>`<th>${m}</th>`).join('')}</tr>${body}</table></div>
  <p class="note">格子顏色與字母是實際等級：A 20 萬人以上、B 10～20 萬、C 5～10 萬、D 5 萬以下。紅框代表預測與實際不同，「實際→預測」。</p>`;
}
let gOnlyErr=false,gGrade=null,gAp=null;
const CLF=[['預測前一個月等級',r=>grade(r.p[0])],['梯度提升預測後切等級',r=>grade(r.p[GB])],['隨機森林分類',r=>r.rf],['提升分類',r=>r.hgb]];
const acc=(s,f)=>avg(D.rows[s].map(r=>grade(r.a)==f(r)?100:0));
function nextTable(){const P=X.pi;return table(['航點','115/10 實際','115/11 預測','80% 預測區間','增減','預測等級'],A.map((a,i)=>{const n=D.next[i],p=n.p[GB],c=(p/n.last-1)*100,r=P.rows[i],cross=grade(r.lo80)!=grade(r.hi80);
  return [a,fmt(n.last),`<b>${fmt(p)}</b>`,fmt(r.lo80)+' ～ '+fmt(r.hi80),(c>0?'▲ ':'▼ ')+pct(Math.abs(c)),grade(p)+(cross?'＊':'')]}))+`<p class="note">115 年 11 月尚無實際值可核對。80% 預測區間依過去 ${P.n} 次預測的誤差分布估計（約 ${P.q['80'][0].toFixed(0)}%～+${P.q['80'][1].toFixed(0)}%），代表實際值大約有八成機會落在區間內；上海浦東、吉隆坡過去誤差較大，實際落在區間內的機會較低。＊ 預測區間跨過等級門檻，實際等級可能不同。<button class="link" data-faq="pi">怎麼算的？</button></p>`}
const mapeBars=(s,ks=[0,1,2,3,4,5],ci=false)=>bars(ks.map(k=>{const r=X.reg[s].m[RK[k]];return {n:M[k],v:M_(s,k),hi:k==GB,...(ci?{lo_:r.lo,hi_:r.hi}:{})}}))+ax('橫條圖（各方法平均誤差）'+(ci?'，含 95% 信賴區間':''),'平均誤差 MAPE（%），越短越好','預測方法');
function importance(){const name={si:'往年同月通常增減多少',mom:'最近一個月的變化',lp:'目前的人數規模','航點(10個虛擬變數)':'是哪一個航點',ms:'月份（正弦）',mc:'月份（餘弦）'};
  return bars(X.imp.map(i=>({n:name[i.f]||i.f,v:i.mean,hi:true,lo_:Math.max(0,i.mean-i.sd),hi_:i.mean+i.sd})))+`<p class="note">數字是「把這項資訊打亂後，誤差增加幾個百分點」，越大代表模型越依賴它；黑色線段是重複打亂 30 次的 ±1 標準差。這是模型的依賴程度，不代表因果關係。</p>`+ax('橫條圖（排列特徵重要性），含 ±1 標準差','把該項資訊打亂後，誤差增加的百分點','模型使用的資訊（特徵）')}
const snBars=()=>Object.keys(SET).map(s=>`<h4>${SET[s]}</h4>`+bars([3,6].map(m=>({n:m+' 個月前的人數',v:mape(D.rows[s],r=>r['sn'+m])})).concat({n:'12 個月前（去年同月）',v:M_(s,1),hi:true}))).join('')+ax('橫條圖（直接沿用幾個月前人數的誤差；以上三張圖相同）','平均誤差 MAPE（%），越短越好','沿用的月份');
function heat(){return `<div class="scroll"><table class="grid"><tr><th></th>${rowsOf('測試集2',0).map(r=>`<th>${r.m}</th>`).join('')}</tr>${A.map((a,i)=>`<tr><th>${SHORT[i]}</th>${rowsOf('測試集2',i).map(r=>{const e=err(r,GB),o=Math.min(Math.abs(e)/30,1)*.8;
  return `<td style="background:rgba(${e>0?'227,73,72':'42,120,214'},${o})" ${tip(a+' '+r.m+'\n實際 '+fmt(r.a)+'\n預測 '+fmt(r.p[GB]))}>${e>0?'+':''}${e.toFixed(0)}</td>`}).join('')}</tr>`).join('')}</table></div><p class="note">數字是誤差%。紅色代表高估，藍色代表低估，顏色越深差越多。</p>`}
function overfit(){const k={SG:2,ridge:3,gb:4,tree:5};return table(['方法','訓練時誤差','近期測試誤差','差距'],Object.entries(k).map(([key,i])=>{const a=D.train['測試集2'][key],b=M_('測試集2',i);return [M[i],pct(a,2),pct(b,2),(b-a).toFixed(2)+' 個百分點']}))+'<p class="note">訓練時看過的資料誤差較小是正常的；差距越大，代表越可能「死記」了訓練資料。</p>'}
function confusion(){return '<h4>近期資料各分類方法答對比例</h4>'+bars(CLF.map(([n,f],i)=>({n,v:acc('測試集2',f),hi:i==1})),'%',1)+ax('橫條圖（各分類方法答對比例）','答對比例（%），越長越好','分類方法')+CLF.map(([n,f])=>`<h4>${n}</h4>`+table(['實際＼預測','A','B','C','D'],[...'ABCD'].map(t=>[t,...[...'ABCD'].map(p=>D.rows['測試集2'].filter(r=>grade(r.a)==t&&f(r)==p).length)]))).join('')}
function tree(){const name={mom:'最近一個月增減',lp:'人數規模指標',ms:'月份指標（正弦）',mc:'月份指標（餘弦）',si:'往年同月增減倍數',tw_off:'台灣放假天數',tw_long:'台灣最長連休',tw_cny:'是否春節',tw_hol:'台灣國定假日天數',dst_hol:'目的地假日天數',has_hol:'有假期資料'};
  const node=t=>t.f?`<li>如果「${name[t.f]||t.f}」≤ ${t.th}<ul>${node(t.l)}</ul></li><li>否則（大於 ${t.th}）<ul>${node(t.r)}</ul></li>`:`<li>→ 下月約為本月的 <b>${t.v}</b> 倍（依據 ${t.n} 筆歷史資料）</li>`;
  return `<p>以東京成田為例（為方便閱讀只畫三層）：</p><ul>${node(D.tree)}</ul><div class="axes"><span><b>圖表類型</b>：樹狀圖（決策樹規則）</span><span><b>X／Y 軸</b>：沒有座標軸；由上往下依條件分支，最末端是「下月約為本月幾倍」</span></div>`}
const V6C={gb:['梯度提升（主模型）','#1a8f5a'],lstm:['LSTM（補充驗證）','#8b5cf6'],rf:['隨機森林分類','#2a78d6'],hgb:['提升分類','#eb6834'],M0:['預測前一個月人數','#b45309'],ap:['只看航點（基準）','#8a8984']};
const V6M=['gb','lstm','rf','hgb','M0','ap'];
function v6Axes(o,xl,yl){const y=v=>12+(1-v)*360,x=v=>46+v*360;return [0,.25,.5,.75,1].map(v=>`<line x1="46" x2="406" y1="${y(v)}" y2="${y(v)}" stroke="#e4e3df"/><text x="40" y="${y(v)+4}" text-anchor="end">${v}</text><text x="${x(v)}" y="390" text-anchor="middle">${v}</text>`).join('')+o+`<text x="226" y="410" text-anchor="middle">${xl} →</text><text x="12" y="192" text-anchor="middle" transform="rotate(-90 12 192)">${yl} →</text>`}
function v6Line(ys,c,nm,dash){const x=v=>46+v*360,y=v=>12+(1-v)*360;return `<path fill="none" stroke="${c}" stroke-width="2" ${dash?'stroke-dasharray="6 4"':''} d="${ys.map((v,i)=>(i?'L':'M')+x(i/100)+' '+y(v)).join('')}" ${tip(nm)}/>`}
const ciT=c=>`${c[0].toFixed(3)}～${c[1].toFixed(3)}`;
function roc(){const R=V6,S=R.schemes.abs,M=S.models,base=M.ap.macro,mm=a=>`${Math.min(...a).toFixed(3)}～${Math.max(...a).toFixed(3)}`;
  const diag=`<line x1="46" y1="372" x2="406" y2="12" stroke="#bbb" stroke-dasharray="3 4"/>`;
  const rocSvg=svg(420,416,v6Axes(diag+V6M.map(k=>v6Line(M[k].roc,V6C[k][1],V6C[k][0]+'\nAUC '+M[k].macro,k=='ap')).join(''),'誤判比例','抓對比例'),false);
  const prevA=R.prevA,yb=12+(1-prevA)*360;
  const prSvg=svg(420,416,v6Axes(`<line x1="46" x2="406" y1="${yb}" y2="${yb}" stroke="#bbb" stroke-dasharray="3 4"/>`+V6M.map(k=>v6Line(M[k].A_pr,V6C[k][1],V6C[k][0]+'\nPR-AUC '+M[k].A_ap,k=='ap')).join(''),'抓到 A 級的比例（Recall）','判 A 級的準確度（Precision）'),false);
  const lg=legend(V6M.map(k=>({n:V6C[k][0],c:V6C[k][1]})));
  const SC=['abs','merge','rel'];
  const G=M.gb,FS=R.folds,fc=['#c7e9c0','#a1d99b','#74c476','#41ab5d','#238b45','#006d2c','#00441b'];
  const foldSvg=svg(420,416,v6Axes(diag+G.fold_roc.map((ys,i)=>v6Line(ys,fc[i],FS[i]+'\nAUC '+G.fold_macro[i])).join(''),'誤判比例','抓對比例'),false);
  const oldL=[['rf','隨機森林分類','#2a78d6'],['hgb','提升分類','#eb6834'],['ap','只看航點（比較基準）','#8a8984']];
  const oldSvg=svg(420,416,v6Axes(diag+oldL.map(([k,n,c])=>{const r=D.roc[k],x=v=>46+v*360,y=v=>12+(1-v)*360;return `<path fill="none" stroke="${c}" stroke-width="2" ${k=='ap'?'stroke-dasharray="6 4"':''} d="${r.fpr.map((v,i)=>(i?'L':'M')+x(v)+' '+y(r.tpr[i])).join('')}" ${tip(n+'\nAUC '+r.auc)}/>`}).join(''),'誤判比例','抓對比例'),false);
  const appx=`<details class="det"><summary>附錄：逐段 ROC（穩健性佐證，非主要結果）</summary>
   <h4>附錄 A　梯度提升 7 段各自的 ROC 曲線</h4>${legend(FS.map((f,i)=>({n:f+'　AUC '+G.fold_macro[i].toFixed(3),c:fc[i]})))}<div style="max-width:520px">${foldSvg}</div>
   ${ax('ROC 曲線（每段各畫一條，顏色越深越近期）','誤判比例（偽陽性率 FPR）','抓對比例（真陽性率 TPR）')}
   ${table(['預測期間',...V6M.map(k=>V6C[k][0])],FS.map((f,i)=>[f,...V6M.map(k=>M[k].fold_macro[i].toFixed(3))]))}
   <p class="cap"><b>附錄 A 圖說</b>：每段只用之前的資料訓練、預測該段後各自繪製。梯度提升 7 段 AUC 介於 ${Math.min(...G.fold_macro).toFixed(3)}～${Math.max(...G.fold_macro).toFixed(3)}，各段都很穩定，佐證併池結果不是被某一段拉高。單段樣本少（每段 100～130 筆、A 級 7～12 筆），曲線較容易跳動，因此只作為穩健性佐證，不作為主要結論。</p>
   <h4>附錄 B　原版：只用近期 12 個月的單段 ROC（第 1 版呈現方式）</h4>${legend(oldL.map(([k,n,c])=>({n:n+'　AUC '+D.roc[k].auc,c})))}<div style="max-width:520px">${oldSvg}</div>
   <p class="cap"><b>附錄 B 圖說</b>：第 1 版網站原本的呈現方式，只用近期 114/11～115/10 的 120 筆、A 級 9 筆，且未納入梯度提升主模型。保留作為對照，說明改用併池 ROC 的原因。</p></details>`;
  return `<p class="note">本節以「併池 ROC」為正式結果、A 級以「PR 曲線」為主要參考，逐段 ROC 移至附錄作為穩健性佐證。模型、參數與資料都沒有更動，只改變評估樣本的彙整方式。</p>
  <h3>一、主圖：併池 ROC（7 段逐年滾動結果合併，${R.n} 筆）</h3>${lg}<div style="max-width:520px">${rocSvg}</div>
  ${ax('ROC 曲線（7 段合併，A～D 各等級一對其餘再取平均），對角虛線代表亂猜','誤判比例（偽陽性率 FPR）：不是該等級卻被判成該等級的比例','抓對比例（真陽性率 TPR）：是該等級且被抓到的比例')}
  ${table(['方法','併池平均 AUC','95% 信賴區間','比只看航點高','單段 AUC 範圍（7 段）','A 級','B 級','C 級','D 級'],V6M.map(k=>{const r=M[k];return [k=='gb'?`<b>${V6C[k][0]}</b>`:V6C[k][0],k=='gb'?`<b>${r.macro.toFixed(3)}</b>`:r.macro.toFixed(3),ciT(r.ci),k=='ap'?'（基準）':'+'+(r.macro-base).toFixed(3),mm(r.fold_macro),...['A','B','C','D'].map(c=>r.per[c].toFixed(3))]}))}
  <p class="cap"><b>圖 1　併池 ROC 曲線（主要結果）</b>：將 7 段逐年滾動驗證（104～115 年）中「每段只用之前資料訓練、預測該段」的結果合併，共 ${R.n} 筆；A～D 各等級分別計算「一對其餘」的 ROC 後取 macro 平均。原先只用近期 12 個月（120 筆）繪製時，A 級只有 7～9 筆，少數幾筆判斷就會讓曲線大幅跳動；併池後 A 級累積到 ${S.count.A} 筆，曲線穩定。梯度提升平均 AUC ${G.macro.toFixed(3)}（95% 信賴區間 ${ciT(G.ci)}，以月份為單位 bootstrap 2,000 次），7 段各自介於 ${Math.min(...G.fold_macro).toFixed(3)}～${Math.max(...G.fold_macro).toFixed(3)}；ROC 的隨機基準為 AUC 0.5（對角虛線）。人數模型的等級機率由前一段的實際誤差估計，不看當段答案；模型、參數與資料都沒有更動。</p>
  <h3>二、A 級：PR 曲線（A 級樣本少，以 PR 為主要參考）</h3>${lg}<div style="max-width:520px">${prSvg}</div>
  ${ax('PR 曲線（A 級：20 萬人以上），水平虛線為「全部猜 A」的精確率 '+(prevA*100).toFixed(1)+'%','抓到 A 級的比例（Recall）：實際是 A 級、被判為 A 級的比例','判 A 級的準確度（Precision）：被判為 A 級、實際也是 A 級的比例')}
  ${table(['方法','併池 PR-AUC（AP）','95% 信賴區間','只用近期 12 個月','併池 A 級 ROC-AUC','95% 信賴區間'],V6M.map(k=>{const r=M[k];return [V6C[k][0],r.A_ap.toFixed(3),ciT(r.A_ap_ci),r.A_ap_last.toFixed(3),r.A_auc.toFixed(3),ciT(r.A_auc_ci)]}))}
  <p class="cap"><b>圖 2　A 級 PR 曲線（A 級主要參考）</b>：A 級（20 萬人以上）在併池的 ${R.n} 筆中占 ${(prevA*100).toFixed(1)}%（A 級比例會隨評估期間變動），且 ${S.count.A} 筆全部是香港。類別稀少時，ROC 的偽陽性率分母由大量非 A 級樣本組成，對誤判不敏感、容易顯得過於樂觀；PR 曲線只看「判為 A 級的有多少正確」與「實際 A 級抓到多少」，較能反映少數類的表現，因此 A 級以 PR 為主要參考。梯度提升併池 PR-AUC ${G.A_ap.toFixed(3)}（95% 信賴區間 ${ciT(G.A_ap_ci)}），約為隨機基準 ${(prevA*100).toFixed(1)}% 的 ${Math.round(G.A_ap/prevA)} 倍；若只用近期 12 個月則為 ${G.A_ap_last.toFixed(3)}，各方法在 0.58～0.95 間跳動，顯示先前的偏離來自樣本過少的抽樣波動，而非模型失準。水平虛線為「全部猜 A 級」的精確率 ${(prevA*100).toFixed(1)}%。</p>
  <h3>三、等級定義的比較</h3>${ul(SC.map((sk,i)=>{const x=R.schemes[sk];return `<b>${'①②③'[i]} ${x.name}</b>：${x.cls.map(c=>c+' '+x.count[c]+' 筆').join('、')}`}))}
  ${table(['方法',...SC.map((sk,i)=>'①②③'[i]+' 平均 AUC'),...SC.map((sk,i)=>'①②③'[i]+' 答對率')],V6M.map(k=>[V6C[k][0],...SC.map(sk=>R.schemes[sk].models[k].macro.toFixed(3)),...SC.map(sk=>pct(R.schemes[sk].models[k].acc))]))}
  ${ul(['<b>合併高流量</b>（A＋B）：稀有的 A 級併入後，各類至少 132 筆；各方法排名不變','<b>相對門檻</b>：每筆用「前 12 個月 10 航點實際人數的四分位數」切 4 級，預測當下就知道門檻，每類約 190～230 筆，不受旅運量逐年成長影響','相對門檻下主模型答對 '+pct(R.schemes.rel.models.gb.acc)+'，預測前一個月只有 '+pct(R.schemes.rel.models.M0.acc)+'：固定門檻下「看不出贏簡單方法」，主要是因為等級很少跨級；換成會隨規模調整的門檻，差距就很明顯','隨機森林分類、提升分類在相對門檻下已用相對等級重新訓練（同樣的特徵與參數）'])}
  <h3>四、bootstrap 信賴區間：差距是真的還是運氣？</h3>${table(['梯度提升 減去','固定門檻 A～D','合併高流量','相對門檻'],V6M.slice(1).map(k=>[V6C[k][0],...SC.map(sk=>{const c=R.schemes[sk].diff[k],f=v=>(v<0?'−':'+')+Math.abs(v).toFixed(3);return (c[0]>0?'<b>':'')+f(c[0])+'～'+f(c[1])+(c[0]>0?'</b>':'')})]))}
  <p class="note">以「月份」為單位重抽 2,000 次（同一個月的 10 個航點一起抽，保留同月互相影響），表中為併池平均 AUC 差距的 95% 區間。<b>粗體</b>＝整個區間都大於 0，代表梯度提升確實較好；梯度提升與 LSTM 的區間包含 0，兩者相當。</p>
  <h3>五、固定標籤與平均方式</h3>${table(['預測期間','A','B','C','D'],R.folds.map((f,i)=>[f,...['A','B','C','D'].map(c=>S.fold_count[i][c])]))}
  ${ul(['標籤順序固定為 A、B、C、D；7 段每段四類都有出現（A 級每段 7～12 筆）','多類別 AUC 一律用 <b>macro 平均</b>（各等級「一對其餘」AUC 的簡單平均），不混用 micro','分類模型的機率欄位依 A、B、C、D 對齊；某段訓練資料缺某一級時該欄補 0'])}
  ${appx}`}
function gbRidge(){const RI=3,rows=A.map((a,i)=>{const g=M_('測試集2',GB,i),l=M_('測試集2',RI,i),d=g-l;
  return [a,pct(g,2),pct(l,2),Math.abs(d)<0.1?'相近':d>0?'線性迴歸':'<b>梯度提升</b>']});
  return table(['航點','梯度提升','線性迴歸','誤差較低者'],rows)+`<p class="note">近期（114/11～115/10）各航點 12 個月的平均誤差；兩者相差不到 0.1 個百分點標為「相近」。全部航點平均：梯度提升 ${pct(M_('測試集2',GB),2)}、線性迴歸 ${pct(M_('測試集2',RI),2)}。</p>`}
/* 補充分析（回應專題評論） */
function rankTable(){const rows=A.map((a,i)=>{const r=rowsOf('測試集2',i);return {a,i,m:M_('測試集2',GB,i),mx:Math.max(...r.map(x=>Math.abs(err(x,GB)))),m0:M_('測試集2',0,i),cv:X.pi.cover['80'].ap[a]}}).sort((x,y)=>x.m-y.m),av=avg(rows.map(r=>r.m));
  return `<div class="scroll"><table class="rank"><tr><th>排名</th><th>航點</th><th>梯度提升平均誤差</th><th>最大單月誤差</th><th>預測前一個月人數</th><th>落在 80% 預測區間的比例</th></tr>${rows.map((r,k)=>`<tr class="${r.m>av?'above':''}"><td>${k+1}</td><td>${r.a}</td><td><b>${pct(r.m)}</b></td><td>${pct(r.mx)}</td><td>${pct(r.m0)}</td><td>${pct(r.cv,0)}</td></tr>`).join('')}</table></div><p class="note">近期（114/11～115/10），每個航點 12 個月。底色標示高於 10 航點平均（${pct(av)}）的航點。「落在 80% 預測區間的比例」是用選模型期的誤差建立區間，再檢查近期實際值落在區間內的比例，理想值約 80%。</p>`}
let moreReg=false,moreCls=false;
const moreBtn=(k,on)=>`<div class="controls"><button data-more="${k}" aria-expanded="${on}">${on?'收合指標':'展開更多指標'}</button></div>`;
const pick=(h,rows,keep)=>[h.filter((_,i)=>keep.includes(i)),rows.map(r=>r.filter((_,i)=>keep.includes(i)))];
function regTable(s){const R_=X.reg[s],m=R_.m,best=R_.best,col=f=>Math.min(...RK.map(k=>m[k][f]));
  const b=(f,k,v)=>m[k][f]==col(f)?`<b>${v}</b>`:v;
  const [h_,r_]=pick(['方法','平均誤差 MAPE','95% 信賴區間','依人數加權 WAPE','平均絕對誤差 MAE','RMSE','與誤差最低者相比','複雜度／可解釋性'],RK.map((k,i)=>[M[i],b('mape',k,pct(m[k].mape,2)),pct(m[k].lo,1)+' ～ '+pct(m[k].hi,1),b('wape',k,pct(m[k].wape,2)),b('mae',k,fmt(m[k].mae)+' 人'),b('rmse',k,fmt(m[k].rmse)+' 人'),k==best?'<b>最低</b>':(m[k].tie?'≈ 差距不顯著':'較差（差距顯著）'),CPLX[i]]),moreReg?[0,1,2,3,4,5,6,7]:[0,1,2,6]);
  return moreBtn('reg',moreReg)+table(h_,r_)
   +`<p class="note">粗體為各欄最佳。信賴區間以月份為單位重抽 5,000 次（同一個月的 10 個航點一起抽）。「≈ 差距不顯著」代表與誤差最低者的差距可能只是運氣。MAPE 每個航點權重相同；WAPE 依人數加權，較能代表桃園機場整體。</p>`}
function clsTable(s){const C=X.cls[s],m=C.m,col=f=>Math.max(...CX.map(([k])=>m[k][f]));
  const b=(f,k,v)=>m[k][f]==col(f)?`<b>${v}</b>`:v;
  const rec2=s=='測試集2',V=X.cls.vsM0,RA=X.cls.recallA,cmp=k=>{if(k=='M0')return '基準';if(!rec2)return '—';const v=V[k].f1;return v[1]<=0&&v[2]>=0?'≈ 無顯著差異':(v[0]>0?'顯著較好':'顯著較差')};
  const [h_,r_]=pick(['方法','答對率','Macro-F1','平衡準確率','Kappa','Macro-F1 與預測前一個月相比','A 級 Recall','B 級 Recall','C 級 Recall','D 級 Recall'],CX.map(([k,n])=>[n,b('acc',k,pct(m[k].acc)),b('f1',k,m[k].f1.toFixed(3)),b('ba',k,m[k].ba.toFixed(3)),b('kappa',k,m[k].kappa.toFixed(3)),rec2&&k!='M0'?`<span ${tip('差距 '+(V[k].f1[0]>0?'+':'')+V[k].f1[0].toFixed(3)+'\n95% 區間 '+V[k].f1[1].toFixed(3)+' ～ '+V[k].f1[2].toFixed(3))}>${cmp(k)}</span>`:cmp(k),rec2?`${pct(m[k].recall.A*100,0)}（${RA[k].k}/${RA[k].n}）`:pct(m[k].recall.A*100,0),...[...'BCD'].map(g=>pct(m[k].recall[g]*100,0))]),moreCls?[0,1,2,3,4,5,6,7,8,9]:[0,2,3,4,5]);
  let h=moreBtn('cls',moreCls)+table(h_,r_)
   +`<p class="note">此期間實際等級：${[...'ABCD'].map(g=>`${g} 級 ${C.support[g]} 筆`).join('、')}。等級分布不平均，答對率容易被 B、C 級主導；Macro-F1 與平衡準確率讓四個等級同等重要；Kappa 扣除「碰巧預測成功」的部分；Recall 是該等級被正確抓到的比例。</p>`;
  if(s=='測試集2'){const v=X.cls.gbVsM0,da=+m.gb.acc.toFixed(1)-+m.M0.acc.toFixed(1),df=+m.gb.f1.toFixed(3)-+m.M0.f1.toFixed(3);h+=`<p class="note">主模型與「預測前一個月等級」的差距（近期）：答對率 ${da>0?'+':''}${da.toFixed(1)} 個百分點（以月份重抽 5,000 次的 95% 區間 ${v.acc[1].toFixed(1)}～${v.acc[2].toFixed(1)}）；Macro-F1 ${df>0?'+':''}${df.toFixed(3)}（${v.f1[1].toFixed(3)}～${v.f1[2].toFixed(3)}）。兩者區間都包含 0，<b>主模型的等級判斷沒有證明比預測前一個月等級好</b>。四種方法與預測前一個月相比，Macro-F1 差距的 95% 區間都包含 0。A 級只有 ${RA.rf.n} 筆：隨機森林 ${RA.rf.k}/${RA.rf.n}（95% 區間約 ${RA.rf.ci[0].toFixed(0)}%～${RA.rf.ci[1].toFixed(0)}%）、主模型 ${RA.gb.k}/${RA.gb.n}（約 ${RA.gb.ci[0].toFixed(0)}%～${RA.gb.ci[1].toFixed(0)}%），區間大幅重疊，不能說哪個方法最好。門檻法中答對率與 Kappa 最高的是「去年同月等級」。</p>`}
  return h}
function rollTable(){const F_=X.roll,win={};F_.forEach(f=>{const k=RK.reduce((a,b)=>f.m[a]<=f.m[b]?a:b);win[k]=(win[k]||0)+1});
  return table(['預測期間','訓練筆數',...M],F_.map(f=>{const mn=Math.min(...RK.map(k=>f.m[k]));return [f.fold,f.ntr,...RK.map(k=>f.m[k]==mn?`<b>${pct(f.m[k],2)}</b>`:pct(f.m[k],2))]}))
   +`<p class="note">每一段只用該段之前的資料訓練，再預測該段（特徵與參數固定為本站選定的設定）。${F_.length} 段中誤差最低的次數：${RK.filter(k=>win[k]).map(k=>M[RK.indexOf(k)]+' '+win[k]+' 次').join('、')}。梯度提升每段的誤差都低於預測前一個月與去年同月，但和線性迴歸、季節成長算法互有勝負，沒有一種方法每段都最好。部分期間與測試期重疊，這是穩定性檢查，不是新的測試。</p>`}
function lcChart(){const L_=X.lc.slice().sort((a,b)=>a.n-b.n),W=720,H=280,Lm=50,Rm=20,T=14,Bm=40,xs=L_.map(d=>d.n),ys=L_.flatMap(d=>[d.val,d.train,d.sg]);
  const x=v=>Lm+(W-Lm-Rm)*(v-Math.min(...xs))/(Math.max(...xs)-Math.min(...xs)),tk=ticks(0,Math.max(...ys)),y=v=>T+(H-T-Bm)*(1-v/tk[tk.length-1]);
  let o=tk.map(v=>`<line x1="${Lm}" x2="${W-Rm}" y1="${y(v)}" y2="${y(v)}" stroke="#e4e3df"/><text x="${Lm-6}" y="${y(v)+4}" text-anchor="end">${v}%</text>`).join('');
  L_.forEach(d=>o+=`<text x="${x(d.n)}" y="${H-Bm+16}" text-anchor="middle">${d.n}</text>`);o+=`<text x="${(W+Lm)/2}" y="${H-6}" text-anchor="middle">訓練筆數</text>`;
  const S=[['val','梯度提升：選模型期誤差','#2a78d6',''],['train','梯度提升：訓練資料誤差','#2a78d6','5 4'],['sg','季節成長算法：選模型期誤差','#1baf7a','']];
  S.forEach(([k,n,c,d])=>{o+=`<path fill="none" stroke="${c}" stroke-width="2" ${d?`stroke-dasharray="${d}"`:''} d="${L_.map((p,i)=>(i?'L':'M')+x(p.n)+' '+y(p[k])).join('')}"/>`+L_.map(p=>`<circle cx="${x(p.n)}" cy="${y(p[k])}" r="4" fill="${c}" ${tip(n+'\n'+p.n+' 筆：'+p[k].toFixed(2)+'%')}/>`).join('')});
  return legend(S.map(([k,n,c])=>({n,c})))+svg(W,H,o,false,'學習曲線')+ax('折線圖（學習曲線）','訓練資料筆數（從只用近年到加入更早年份）','平均誤差 MAPE（%）')+numbers(['疫情前資料起點','訓練筆數','訓練資料誤差','選模型期誤差','季節成長算法'],L_.map(d=>[d.start+' 年',d.n,pct(d.train,2),pct(d.val,2),pct(d.sg,2)]))}
function piCover(){const C=X.pi.cover;return table(['航點','80% 區間命中率','95% 區間命中率'],[['全部 120 筆',pct(C['80'].all),pct(C['95'].all)],...A.map(a=>[a,pct(C['80'].ap[a],0),pct(C['95'].ap[a],0)])])+`<p class="note">只用選模型期 100 次預測的誤差建立區間，檢查近期 120 筆實際值落在區間內的比例。理想值分別約為 80% 與 95%；每個航點只有 12 筆，比例只是粗略參考。</p>`}
function cutTable(){return table(['切點','實際 A／B／C／D 筆數','方法','答對率','Macro-F1','平衡準確率'],Object.entries(X.sens).flatMap(([n,v])=>[['M0','預測前一個月等級'],['SN','去年同月等級'],['gb','梯度提升預測後分級']].map(([k,m],j)=>[j?'':n,j?'':[...'ABCD'].map(g=>v.support[g]).join('／'),m,pct(v.m[k].acc),v.m[k].f1.toFixed(3),v.m[k].ba.toFixed(3)])))+`<p class="note">近期 120 筆。隨機森林與提升分類是用原切點訓練的，所以不列入。「較高」切點下近期沒有 A 級。</p>`}
const LSTMR={香港:[4.32,3.99],東京成田:[2.92,3.2],大阪關西:[4.17,3.54],首爾仁川:[5.33,4.29],曼谷蘇凡納布:[4.67,4.48],新加坡:[4.91,5.57],上海浦東:[11.74,5.26],胡志明市:[7.84,7.98],馬尼拉:[6.11,9.51],吉隆坡:[9.73,5.09]};
function lstmTable(){return table(['航點','梯度提升（本站）','LSTM（補充實驗）'],A.map(a=>[a,pct(LSTMR[a][0],1),LSTMR[a][1]<LSTMR[a][0]-0.1?`<b>${pct(LSTMR[a][1],1)}</b>`:pct(LSTMR[a][1],1)]).concat([['三期間平均誤差','選模型期 7.43%｜疫情前 5.63%｜近期 6.18%','選模型期 8.05%｜疫情前 6.31%｜近期 5.29%']]))+`<p class="note">近期（114/11～115/10）各航點平均誤差，粗體為 LSTM 明顯較低的航點。LSTM 為補充實驗（一層 LSTM、64 個神經元，讀取前 13 個月的人數），沿用本站相同的資料切分；它在選模型期與疫情前都不如梯度提升，且近期結果已被看過，因此未納入本站模型。</p>`}
const EVENTS=[['100/3',[1,2],'東日本大地震（2011/3/11）'],['100/10',[4],'泰國大水災（2011/10～11；廊曼機場淹水停用，蘇凡納布機場持續營運）'],['104/6',[3],'南韓 MERS 疫情（2015/5～7）'],['107/9',[2],'燕子颱風，關西機場關閉（2018/9/4）'],['108/8',[0],'香港社會運動，機場集會導致航班取消（2019/8）'],['115/2',[6],'春節（2026/2/17，日期每年不同）'],['115/10',null,'薔琵颱風，桃園機場 10/23 截至下午 5 時取消 563 架次（中央社）']];

const TH=[200000,100000,50000],nearTh=a=>Math.min(...TH.map(t=>Math.abs(a/t-1)));
function gbErrs(){const E=D.rows['測試集2'].filter(r=>grade(r.a)!=grade(r.p[GB]));return {n:E.length,near10:E.filter(r=>nearTh(r.a)<.1).length,near3:E.filter(r=>nearTh(r.a)<.03).length,aps:[...new Set(E.map(r=>A[r.ap]))]}}
const CN={M0:'預測前一個月等級',SN:'去年同月等級',gb:'梯度提升預測後分級',rf:'隨機森林分類',hgb:'提升分類'};
function rollClsTable(){const F_=X.roll,ks=['M0','SN','gb','rf','hgb'],win={};let ge=0;
  F_.forEach(f=>{const b=ks.reduce((a,c)=>f.c[a].f1>=f.c[c].f1?a:c);win[b]=(win[b]||0)+1;if(f.c.gb.f1>f.c.M0.f1)ge++});
  return table(['預測期間',...ks.map(k=>CN[k])],F_.map(f=>{const mx=Math.max(...ks.map(k=>f.c[k].f1));return [f.fold,...ks.map(k=>{const v=f.c[k].f1.toFixed(3);return `<span ${tip(CN[k]+'\n答對率 '+f.c[k].acc.toFixed(1)+'%\nMacro-F1 '+v)}>${f.c[k].f1==mx?'<b>'+v+'</b>':v}</span>`})]}))
   +`<p class="note">數字為 Macro-F1（越高越好），游標移上去可看答對率。每一段只用該段之前的資料訓練。${F_.length} 段中，梯度提升預測後分級有 ${ge} 段高於預測前一個月等級；Macro-F1 最高的次數：${ks.filter(k=>win[k]).map(k=>CN[k]+' '+win[k]+' 次').join('、')}。部分期間與測試期重疊、參數是依選模型期選定的，這是穩定性檢查，不是新的測試。</p>`}
let showErr=false;
function errChart(ap){const segs=[['測試集1','疫情前歷史回測'],['驗證集','選模型期'],['測試集2','近期測試']],rs=segs.flatMap(([s])=>rowsOf(s,ap).map(r=>({...r,s,e:err(r,GB)})));
  const W=960,H=280,L=44,Rm=12,T=14,B=40,mx=Math.max(10,...rs.map(r=>Math.abs(r.e))),tk=ticks(-mx,mx,6),lo=tk[0],hi=tk[tk.length-1];
  const bw=(W-L-Rm)/rs.length,x=i=>L+i*bw,y=v=>T+(H-T-B)*(1-(v-lo)/(hi-lo));
  let o=tk.map(v=>`<line x1="${L}" x2="${W-Rm}" y1="${y(v)}" y2="${y(v)}" stroke="${v==0?'#0b0b0b':'#e4e3df'}"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v}%</text>`).join('');
  rs.forEach((r,i)=>{o+=`<rect x="${x(i)+1}" y="${Math.min(y(r.e),y(0))}" width="${Math.max(1,bw-2)}" height="${Math.abs(y(r.e)-y(0))}" fill="${r.e>0?'#e34948':'#2a78d6'}" ${tip(r.m+'\n實際 '+fmt(r.a)+'\n預測 '+fmt(r.p[GB])+'\n誤差 '+(r.e>0?'+':'')+r.e.toFixed(1)+'%')}/>`;if(i==0||r.s!=rs[i-1].s)o+=`<line x1="${x(i)}" x2="${x(i)}" y1="${T}" y2="${H-B}" stroke="#8a8984" stroke-dasharray="3 3"/>`});
  segs.forEach(([s,n])=>{const ii=rs.map((r,i)=>r.s==s?i:-1).filter(i=>i>=0);if(!ii.length)return;const c=(x(ii[0])+x(ii[ii.length-1]+1))/2;o+=`<text x="${c}" y="${H-22}" text-anchor="middle" fill="#0b0b0b">${n}</text><text x="${c}" y="${H-6}" text-anchor="middle">平均誤差 ${pct(M_(s,GB,ap))}</text>`});
  return svg(W,H,o,true,A[ap]+'每月預測誤差')+`<p class="note">梯度提升的每月預測誤差：紅色為高估、藍色為低估，越接近 0 越好。疫情期間沒有預測，因此三段之間不連續。</p>`+ax('長條圖（每月預測誤差）','被預測的月份，依疫情前歷史回測、選模型期、近期三段排列','梯度提升的預測誤差（%）：正值（紅）＝高估、負值（藍）＝低估')}

const PN={M0:'預測前一個月人數',SN:'去年同月人數',SG:'季節成長算法',ridge:'線性迴歸',gb:'梯度提升',tree:'決策樹'};
const pstr=p=>p?Object.entries(p).map(([k,v])=>k+'='+v).join('、'):'';
function preTable(){const P=X.pre,ks=['M0','SN','SG','ridge','gb','tree'],mn=Math.min(...ks.map(k=>P.reg[k].new[0]));
  const r=table(['方法','原本','重新調參','重新調參 95% 區間','當時選模型期誤差','重新選出的設定'],ks.map(k=>{const R_=P.reg[k],v=pct(R_.new[0],2);return [PN[k]+(k==P.pick?'（當時會選）':''),pct(R_.orig[0],2),R_.new[0]==mn?`<b>${v}</b>`:v,pct(R_.new[1],1)+' ～ '+pct(R_.new[2],1),pct(P.ival[k],2),R_.same?'不需調參':R_.fs+'；'+pstr(R_.p)]}));
  const cn={M0:'預測前一個月等級',SN:'去年同月等級',gb:'梯度提升預測後分級',rf:'隨機森林分類',hgb:'提升分類'};
  const c=table(['分類方法','原本（答對率／Macro-F1）','重新調參（答對率／Macro-F1）'],Object.keys(cn).map(k=>{const C_=P.cls[k];return [cn[k],pct(C_.orig.acc)+'／'+C_.orig.f1.toFixed(3),pct(C_.new.acc)+'／'+C_.new.f1.toFixed(3)]}));
  const g=P.reg.gb;
  return r+c+`<p class="note">「原本」＝方法與參數用 114 年選模型期挑選；「重新調參」＝只用 106/4 以前資料挑選。做法：把 106/4 以前的資料再切一次，100/3～105/4 當訓練（${P.ntr} 筆）、105/5～106/4 當選模型期（${P.nva} 筆），用和本站相同的特徵組與參數候選重新挑選，再用 106/4 以前全部資料訓練，回測 106/5～109/1（${P.n} 筆）。結果分兩層：<b>① 方法選擇不變</b>：當時的選模型期仍會選${PN[P.pick]}（誤差 ${pct(P.ival[P.pick],2)}，最低），梯度提升自身誤差 ${pct(g.orig[0],2)} → ${pct(g.new[0],2)}，幾乎不變。<b>② 疫情前回測的排名不完全不變</b>：線性迴歸重新調參後 ${pct(P.reg.ridge.new[0],2)}，略低於梯度提升，但兩者 95% 信賴區間重疊。所以疫情前梯度提升的成績不是靠「用未來調參」得來的，但這段仍屬歷史回測，不能據此說哪個方法最好。</p>`}

/* ===== 10 分鐘報告版 ===== */
const sec=(n,t,min,body)=>`<section class="card slide" id="s${n}"><div class="shead"><span class="snum">${n}</span><h2>${t}</h2><span class="stime">約 ${min}</span></div>${body}</section>`;
const say=t=>`<p class="say">${t}</p>`;
function timeline(){const W=960,H=150,L=10,Rm=10,N=190,x=i=>L+(W-L-Rm)*i/N,ix=(y,m)=>(y-100)*12+m-1;
  const seg=[[ix(100,1),ix(106,4),'訓練','#9ec5f4','#0b0b0b'],[ix(106,5),ix(109,1),'疫情前歷史回測','#f6c28b','#0b0b0b'],[ix(109,2),ix(112,3),'疫情期間（不使用）','#e4e3df','#5d5c58'],[ix(112,4),ix(113,12),'訓練','#9ec5f4','#0b0b0b'],[ix(114,1),ix(114,10),'選模型期','#b7e3c8','#0b0b0b'],[ix(114,11),ix(115,10),'近期測試','#2a78d6','#fff']];
  let o=seg.map(([a,b,n,c,tc],k)=>{const w=x(b+1)-x(a);return `<rect x="${x(a)}" y="30" width="${w-2}" height="44" rx="4" fill="${c}" ${tip(n+'：'+D.history[a][0]+'～'+D.history[b][0])}/>`+(w>70?`<text x="${x(a)+w/2}" y="57" text-anchor="middle" fill="${tc}">${n}</text>`:`<text x="${x(a)+w/2}" y="${k==4?20:96}" text-anchor="middle" fill="#0b0b0b">${n}</text>`)}).join('');
  [100,103,106,109,112,115].forEach(y=>{o+=`<line x1="${x(ix(y,1))}" x2="${x(ix(y,1))}" y1="78" y2="86" stroke="#8a8984"/><text x="${x(ix(y,1))}" y="${116}" text-anchor="${y==100?'start':'middle'}">${y} 年</text>`});
  return svg(W,H-20,o,true,'資料切分時間軸')+ax('時間軸（資料怎麼切分）','時間（民國 100 年 1 月～115 年 10 月）','沒有數值軸；顏色代表資料用途')}
function f1Bars(){const c=X.cls['測試集2'].m,L=[['SN','去年同月等級'],['M0','預測前一個月等級'],['gb','梯度提升（主模型）'],['rf','隨機森林分類'],['hgb','提升分類']];
  return bars(L.map(([k,n])=>({n,v:c[k].f1,hi:k=='gb'})),'',3)+ax('橫條圖（近期分級 Macro-F1）','Macro-F1（0～1，越長越好；兼顧 A～D 四個等級）','分類方法')}
function present(){const R_=X.reg['測試集2'].m,g=R_.gb,m0=R_.M0,sg=R_.SG,c=X.cls['測試集2'].m,E=gbErrs(),P=X.pre,RC=X.roll,cov=X.pi.cover['80'].all;
  let gr=0;RC.forEach(f=>{if(f.m.gb<f.m.M0)gr++});let ge=0;RC.forEach(f=>{if(f.c.gb.f1>f.c.M0.f1)ge++});
  return `<section class="card hero"><div class="shead"><h2>一句話結論</h2><span class="stime" style="color:#C9CDD4">約 20 秒（開場）</span></div><p class="big">預測下個月人數，<b>比直接預測前一個月準</b>（誤差 ${pct(m0.mape)} → ${pct(g.mape)}）；<br>但判斷 A～D 等級，<b>沒有明顯贏過簡單方法</b>，而且我們知道原因。</p></section>`
  +sec(1,'我們想回答什麼','45 秒',`<ul class="pts"><li><b>對象</b>：桃園機場出境人數最多的 10 個航點</li><li><b>任務一（預測）</b>：下個月各航點會有多少人出境？</li><li><b>任務二（分級）</b>：下個月屬於哪一級？A : 20 萬以上、B : 10 萬~20萬、C : 5 萬~10萬、D : 5 萬以下</li><li><b>用途</b>：提早安排櫃檯、人力與航班資源</li></ul>`)
  +sec(2,'資料與切分','1 分 15 秒',`<ul class="pts"><li>民航局《民航統計月報》每月出境人數，民國 100/1～115/10，共 190 個月 × 10 個航點</li><li><b>依時間切分</b>，模型只能用「過去」預測「未來」，不偷看答案</li><li>疫情期間（109/2～112/3）人數幾乎歸零，<b>不拿來訓練也不拿來評分</b></li></ul>`+timeline())
  +sec(3,'方法：3 個簡單基準 vs. 3 個機器學習模型','1 分 10 秒',ttable(['類別','方法','怎麼預測'],[['簡單基準','預測前一個月人數','下個月＝這個月'],['簡單基準','去年同月人數','下個月＝去年同一個月'],['簡單基準','季節成長算法','這個月 × 往年同月的平均增減倍數'],['機器學習','線性迴歸','用各項資訊加權相加'],['機器學習','<b>梯度提升（主模型）</b>','很多棵小決策樹逐步修正誤差'],['機器學習','決策樹','一連串是非題規則'],['補充驗證','LSTM','神經網路依序讀前 13 個月人數，預測下月人數']])
    +`<p class="note"><b>模型看的資訊</b>：最近一個月的增減、目前人數規模、月份、往年同月通常增減多少、是哪個航點（另試過假期資料）。<b>預測目標</b>是「下月是本月的幾倍」，再換算成人數；等級由預測人數套門檻得出，另外也試了兩種直接分類的模型。</p>`)
  +sec(4,'結果一：人數預測','2 分鐘',`<div class="kpis kpi3"><div class="card">主模型平均誤差<b>${pct(g.mape,2)}</b><span class="note">近期 12 個月 × 10 航點，共 120 筆</span></div><div class="card">比預測前一個月人數<b>少 ${(m0.mape-g.mape).toFixed(2)} 個百分點</b><span class="note">${pct(m0.mape,2)} → ${pct(g.mape,2)}，差距在統計上明顯</span></div><div class="card">和季節成長算法<b>差異不顯著</b><span class="note">${pct(sg.mape,2)} vs ${pct(g.mape,2)}，可能只是運氣</span></div></div>`
    +mapeBars('測試集2',undefined,true)+`<h3>實際 vs 預測（可切換航點與期間）</h3><div class="controls">${sel()}${per()}</div>`+periodPred(ap,period,[0,4]))
  +sec(5,'結果二：等級分類','1 分 30 秒',f1Bars()+`<ul class="pts"><li>近期主模型 Macro-F1 ${c.gb.f1.toFixed(3)}，<b>略低於</b>預測前一個月 ${c.M0.f1.toFixed(3)}、去年同月 ${c.SN.f1.toFixed(3)}；差距的 95% 區間都包含 0</li><li><b>原因</b>：等級主要由航點規模決定，很少跨級；主模型近期 ${E.n} 次錯誤<b>全部</b>發生在實際人數離門檻不到 10% 的月份（${E.aps.join('、')}）</li><li>較長期的逐年滾動驗證 ${RC.length} 段中，主模型分級${ge==RC.length?'每一段':'有 '+ge+' 段'}的 Macro-F1 都高於預測前一個月，近期 12 個月是例外</li></ul>`)
  +sec(6,'執行後的信賴度驗證方法','1 分 15 秒',`<div class="kpis kpi3"><div class="card">逐年滾動驗證<b>${gr}／${RC.length} 段</b><span class="note">每段只用之前的資料訓練；梯度提升的誤差都低於預測前一個月</span></div><div class="card">疫情前只用當時資料重新調參<b>${pct(P.reg.gb.orig[0],2)} → ${pct(P.reg.gb.new[0],2)}</b><span class="note">當時仍會選梯度提升；線性迴歸重調後略低，但區間重疊</span></div><div class="card">80% 預測區間實際命中<b>${pct(cov)}</b><span class="note">接近 80%，區間可信；上海浦東、吉隆坡命中較低</span></div></div>`)
  +sec(7,'下個月（115 年 11 月）預測','45 秒',nextTable().replace(/<button class="link" data-faq[^<]*<\/button>/g,'')+`<p class="note"><span class="disclaimer">※ 依機器學習所提供數據進行數據建模預測之分析，僅提供做為參考。</span></p>`)
  +sec(8,'限制與下一步','1 分鐘',`<ul class="pts"><li><b>無法預測突發事件</b>：疫情、颱風、政策；沒有票價、匯率、航班數資料</li><li><b>分級樣本少</b>：A 級近期只有 9 筆，各方法區間重疊，不能說誰最好</li><li><b>上海浦東、吉隆坡誤差較大</b>（約 10%～12%），使用時要更保守</li><li><b>下一步</b>：持續加入新月份重新驗證；針對接近門檻的月份改善分級</li></ul><p class="say">結語：模型在人數預測上有用；分級沒有贏過簡單基準，但我們知道為什麼。</p>`)
  +`<section class="card"><p class="note">完整分析（模型比較、常見問題、資料字典、模型卡）請見完整版網站：<a href="https://airport-project-theta.vercel.app" target="_blank" rel="noopener">airport-project-theta.vercel.app</a></p></section>`}
/* 頁面 */
let tab='10 分鐘報告版',ap=0,period='測試集2',shown=[0,4],openFaq=null;
const sel=()=>`<select data-s="ap">${A.map((a,i)=>`<option value="${i}" ${i==ap?'selected':''}>${a}（近期誤差 ${pct(M_('測試集2',GB,i))}）</option>`).join('')}</select>`;
const per=()=>`<select data-s="period">${Object.entries(SET).map(([k,v])=>`<option value="${k}" ${k==period?'selected':''}>${v}</option>`).join('')}</select>`;
const cardC=(id,title,desc,body)=>ON[id]===false?'':`<section class="card fold"><details><summary><h2>${title}</h2><span class="note">（點擊展開）</span></summary><p class="note">${desc}</p>${body()}</details></section>`;
const card=(id,title,desc,body)=>ON[id]===false?'':`<section class="card"><h2>${title}</h2><p class="note">${desc}</p>${body()}</section>`;
function overview(){const R_=X.reg['測試集2'].m,g=R_.gb,m=R_.M0,sg=R_.SG,c=X.cls['測試集2'].m,RA=X.cls.recallA,E=gbErrs(),RC=X.roll;let ge=0;RC.forEach(f=>{if(f.c.gb.f1>f.c.M0.f1)ge++});
 return `<section class="card concl"><h2>結論</h2><p>依近期（114/11～115/10）120 筆回測：<b>人數預測比「直接預測前一個月人數」準</b>（平均誤差 ${pct(m.mape)} → ${pct(g.mape)}），但<b>和簡單的季節成長算法差異不顯著</b>；<b>分級任務未明顯超越簡單基準</b>；簡單的「去年同月等級」在近期反而最高（答對率 ${pct(c.SN.acc)}、Kappa ${c.SN.kappa.toFixed(3)}）。</p>
 <p class="note"><b>為什麼分級沒贏：</b>等級主要由航點的人數規模決定，月與月之間很少跨級，所以「預測前一個月等級」近期就能答對 ${pct(c.M0.acc)}。主模型近期 ${E.n} 次錯誤全部發生在實際人數距等級門檻不到 10% 的月份（其中 ${E.near3} 次不到 3%），集中在${E.aps.join('、')}。較長期的逐年滾動驗證中，主模型分級${ge==RC.length?`全部 ${RC.length} 段`:`在 ${RC.length} 段中有 ${ge} 段`} Macro-F1 都高於預測前一個月，近期 12 個月是例外。<button class="link" data-faq="clfbase">詳細說明</button></p></section>
 <div class="kpis kpi3"><div class="card">預測誤差（近期）<b>${pct(g.mape,2)} MAPE</b><span class="note">比預測前一個月少 ${(m.mape-g.mape).toFixed(2)} 個百分點；與季節成長算法（${pct(sg.mape,2)}）差異不顯著。依人數加權 WAPE ${pct(g.wape,2)}</span></div>
 <div class="card">分級表現（近期）<b>Macro-F1 ${c.gb.f1.toFixed(3)}</b><span class="note"><em class="em">沒有明顯優於基準：</em>預測前一個月等級 ${c.M0.f1.toFixed(3)}、去年同月等級 ${c.SN.f1.toFixed(3)}。答對率分別為 ${pct(c.gb.acc)}、${pct(c.M0.acc)}、${pct(c.SN.acc)}</span></div>
 <div class="card">少數類別：A 級（20 萬人以上）<b>僅 ${RA.gb.n} 筆</b><span class="note"><em class="em">所有方法的 95% 區間重疊</em>，不能據此判斷哪個方法最好。A 級抓到比例的區間：主模型約 ${RA.gb.ci[0].toFixed(0)}%～${RA.gb.ci[1].toFixed(0)}%、預測前一個月約 ${RA.M0.ci[0].toFixed(0)}%～${RA.M0.ci[1].toFixed(0)}%、隨機森林約 ${RA.rf.ci[0].toFixed(0)}%～${RA.rf.ci[1].toFixed(0)}%</span></div></div>
 <section class="card limits"><h2>已知限制</h2><ul>
 <li>近期測試只有 12 個月，方法之間的小差距可能只是運氣。</li>
 <li>「往年同月增減幅度」這項資訊是看過初步結果後才加入的，近期測試並非完全公正。<button class="link" data-faq="fair">說明</button></li>
 <li>等級判斷沒有證明比「預測前一個月等級」好。<button class="link" data-faq="clfbase">說明</button></li>
 <li>疫情前（106/5～109/1）的成績屬於歷史回測：方法與參數是用 114 年選的。只用當時資料重新調參後，當時仍會選${PN[X.pre.pick]}（方法選擇不變），梯度提升自身誤差 ${pct(X.pre.reg.gb.orig[0],2)} → ${pct(X.pre.reg.gb.new[0],2)}，幾乎不變；但疫情前回測的排名不完全相同：線性迴歸重新調參後 ${pct(X.pre.reg.ridge.new[0],2)}，略低於梯度提升，兩者 95% 區間重疊。<button class="link" data-faq="pretune">說明</button></li>
 <li>模型無法預測疫情、颱風、政策等突發事件；上海浦東、吉隆坡的誤差明顯較大。<button class="link" data-faq="pvgkul">說明</button></li></ul></section>`
+card('next','① 下個月（115 年 11 月）預測','依梯度提升模型。<span class="disclaimer">※ 依機器學習所提供數據進行數據建模預測之分析，僅提供做為參考。</span>',nextTable)
 +card('series','② 預測和實際差多少','黑線是實際人數；藍線越貼近黑線越準。虛線是直接預測前一個月人數。',()=>`<div class="controls">${sel()}${per()}</div>`+periodPred(ap,period,[0,4]))}
function airport(){return card('rank','10 個航點近期誤差排名','由低到高排列，方便一次比較所有航點。',rankTable)
 +`<div class="card"><div class="controls">${sel()}</div><p>${A[ap]}近期平均誤差 <b>${pct(M_('測試集2',GB,ap))}</b>；直接用本月人數為 ${pct(M_('測試集2',0,ap))}。</p></div>`
 +card('history','歷年出境人數','民國 100 年 1 月～115 年 10 月。紅色虛線是可能影響人數的事件。',()=>{const lab=D.history.map(r=>r[0]),ev=EVENTS.filter(e=>!e[1]||e[1].includes(ap));const sw=`<div class="controls"><button data-err="1" class="${showErr?'on':''}">${showErr?'隱藏':'顯示'}誤差百分比</button></div>`+(showErr?errChart(ap):'');
   return lines(lab,[{n:'實際',c:'#2a78d6',v:D.history.map(r=>r[ap+1])}],[lab.indexOf('109/2'),lab.indexOf('112/3')],ev.map((e,k)=>[lab.indexOf(e[0]),k+1]))+ax('折線圖（歷年每月出境人數）','月份（民國 100/1～115/10），灰色區塊為疫情期間','出境人數（單位：千人）')
   +(ev.length?`<ol class="events">${ev.map(e=>`<li>${e[0]}：${e[2]}</li>`).join('')}</ol><p class="note">${tag('ev')} 事件本身與日期已查證；人數變化是否由該事件造成，資料沒有記錄，屬於推測。</p>`:'<p class="note">此航點沒有標記事件。</p>')+sw})
 +card('airportPred','預測與實際','可切換期間。',()=>`<div class="controls">${per()}</div>`+periodPred(ap,period,[0,4]))
 +card('hist',`${A[ap]}每月出境人數直方圖與常態分配`,'看各月份出境人數多集中在哪個範圍。可用下方選單切換機場；不同機場的刻度不同。',()=>`<div class="controls">${sel()}</div>`+histPeople(ap))
 +card('box',`${A[ap]}每年出境人數盒鬚圖`,'看每年各月份出境人數的高低範圍。可用下方選單切換機場；不同機場的縱軸刻度不同。',()=>`<div class="controls">${sel()}</div>`+boxPeople(ap))}
function compare(){return card('compareLine','切換不同方法比較','勾選要顯示的方法。這裡僅供比較，建議不要依單一航點挑模型。',()=>`<div class="controls">${sel()}${per()}</div><div class="controls">${M.map((n,k)=>`<button data-k="${k}" class="${shown.includes(k)?'on':''}">${n}</button>`).join('')}</div>`+periodPred(ap,period,shown))
 +card('regMetrics','各方法誤差指標與信賴區間','可切換期間。',()=>`<div class="controls">${per()}</div>`+regTable(period))
 +card('clsMetrics','等級分類指標','可切換期間。答對率之外，加上兼顧少數等級的指標。',()=>`<div class="controls">${per()}</div>`+clsTable(period))
 +card('mape','各方法的平均誤差（近期）','越短越好。藍色是本站採用的主模型；黑色線段是 95% 信賴區間，區間重疊越多，差距越可能只是運氣。',()=>mapeBars('測試集2',undefined,true)+'<p class="note">線性迴歸近期略低，但主模型是依疫情後・選模型期（114 年）的結果挑選的，沒有看著近期結果改選。梯度提升和「季節成長算法」的差距在統計上無法區分。</p>')
 +card('importance','模型主要參考哪些資訊','',importance)
 +card('grades','等級分類預測（逐航點、逐月）','每一格是一個航點的一個月份。<span class="explain">（此分類的等級是依據交通部民用航空局統計月報中，各航點民國 100 年起的出境載客人數（不含疫情期間），由梯度提升模型參考本月人數、本月比上月的增減、預測月份、航點，以及往年同月的平均增減幅度，先推估下月出境人數，再依人數分級：A 20 萬人以上、B 10～20 萬、C 5～10 萬、D 5 萬以下。結果僅供參考。實際結果會受當月實際產出數據影響而有些微差異，可待實際數據公布後，作為事後補充與判定修正的依據。）</span>',()=>gradeGrid(CLF[1][1],'梯度提升預測後切等級'))
 +cardC('preTune','疫情前歷史回測：只用當時可得資料重新調參','回應「疫情前的參數是用之後資料選的」：模擬 106 年 4 月當時的情況重新挑選方法與參數。',preTable)
 +cardC('roll','逐年滾動驗證（rolling-origin）：人數預測','檢查「哪個方法比較好」在不同年份是否穩定。數字為平均誤差 MAPE。',rollTable)
 +cardC('rollCls','逐年滾動驗證（rolling-origin）：等級分類','同樣的 7 段期間，比較各分類方法的 Macro-F1。',rollClsTable)
 +`<section class="card fold"><details><summary><h2>各期間、各航點平均誤差與分類答對比例</h2><span class="note">（點擊展開）</span></summary><h2>各方法平均誤差</h2><p class="note">越小越好，粗體為各期間最低。</p>${table(['方法',...Object.values(SET)],M.map((n,k)=>[n,...Object.keys(SET).map(s=>{const v=M_(s,k),mn=Math.min(...M.map((_,j)=>M_(s,j)));return v==mn?`<b>${pct(v,2)}</b>`:pct(v,2)})]))}
 <h2>各航點（近期）</h2>${table(['航點',...M],A.map((a,i)=>[a,...M.map((n,k)=>pct(M_('測試集2',k,i)))]))}
 <h2>分類答對比例</h2>${table(['方法',...Object.values(SET)],CLF.map(([n,f])=>[n,...Object.keys(SET).map(s=>pct(acc(s,f)))]))}</details></section>`
 +cardC('modelBars','各模型的平均誤差（三個期間）','越短越好，藍色是主模型。梯度提升和線性迴歸在三個期間都低於三種簡單算法（差距有大有小）；梯度提升有兩個期間最低，近期則是線性迴歸略低。',()=>['測試集2','驗證集','測試集1'].map(s=>`<h4>${SET[s]}</h4>`+mapeBars(s)).join(''))}
const F=(id,q,a,chart,fn,tg,open)=>({id,q,a,chart,fn,tg,open});
const FAQ=()=>[
['一定要看',[F('fair','近期測試是否完全公正？','不完全。「往年同月增減幅度」這項資訊是看過初步結果後才加入的，所以近期測試的成績可能偏樂觀。主模型與參數仍只依疫情後・選模型期挑選；之後可用新月份的資料再檢驗。',null,null,null,1),
 F('pretune','疫情前的成績是公平的測試嗎？','不完全是。疫情前（106/5～109/1）的模型只用 106/4 以前的資料訓練，但「用哪種方法、哪組參數」是用 114 年的選模型期決定的，等於用未來的資訊回頭預測過去，所以稱為「歷史回測」，不和近期測試同等看待。為了確認影響，另外模擬當時的情況：只用 106/4 以前的資料重新挑選方法與參數。結果分兩層：① 方法選擇不變：當時的選模型期仍會選梯度提升，梯度提升自身誤差 '+pct(X.pre.reg.gb.orig[0],2)+' → '+pct(X.pre.reg.gb.new[0],2)+'，幾乎不變。② 疫情前回測的排名不完全不變：線性迴歸重新調參後 '+pct(X.pre.reg.ridge.new[0],2)+'，略低於梯度提升，但兩者 95% 區間重疊，不能說線性迴歸較好。','preTune',preTable,null,1),
 F('clfbase','主模型的分級為什麼沒有贏過「預測前一個月等級」？（Macro-F1 反而較低）',(()=>{const c=X.cls['測試集2'].m,E=gbErrs();return '白話：近期沒有明顯比較好，而且原因很清楚。近期主模型答對 '+pct(c.gb.acc)+'、預測前一個月等級 '+pct(c.M0.acc)+'、去年同月等級 '+pct(c.SN.acc)+'；改看兼顧少數等級的 Macro-F1，主模型 '+c.gb.f1.toFixed(3)+' 反而低於預測前一個月 '+c.M0.f1.toFixed(3)+'。差距的 95% 區間都包含 0，可能只是運氣。原因：等級主要由人數規模決定，月與月之間很少跨級；主模型近期 '+E.n+' 次錯誤全部發生在實際人數距門檻不到 10% 的月份（'+E.near3+' 次不到 3%），也就是預測人數只差一點就落到另一級。較長期的逐年滾動驗證中，主模型分級 7 段的 Macro-F1 都高於預測前一個月，近期 12 個月是例外，所以分級的價值會隨期間改變，需要更多新月份資料確認。主模型較穩定的價值在人數預測。'})(),'clsMetrics',()=>clsTable('測試集2')+'<h4>逐年滾動驗證（Macro-F1）</h4>'+rollClsTable(),null,1),
 F('season','梯度提升比簡單的季節成長算法好嗎？','白話：近期兩者的差距可能只是運氣，不能說梯度提升真的比較好。技術說明：近期 '+pct(M_('測試集2',GB),2)+' 對 '+pct(M_('測試集2',2),2)+'，以月份重抽 5,000 次，差距的 95% 區間包含 0；但在疫情後・選模型期與疫情前，梯度提升都明顯較好；逐年滾動驗證中兩者互有勝負。','roll',rollTable,null,1),
 F('pvgkul','為什麼上海浦東、吉隆坡誤差特別大？有改善方向嗎？','近期上海浦東平均誤差 '+pct(M_('測試集2',GB,6))+'、吉隆坡 '+pct(M_('測試集2',GB,9))+'，遠高於其他航點。可能原因：上海浦東 115 年 2、3 月一高估、一低估約 34%，時間與春節吻合；吉隆坡人數最少，同樣的人數變動換算成比例較大。改善方向：補充實驗中，LSTM 直接參考前 13 個月的人數，近期在這兩個航點的誤差降到約 5%，但在其他期間不如梯度提升；也可考慮加入春節日期、為個別航點單獨建模，或加入航班數等外部資料。','lstm',lstmTable,'guess')]],
['資料',[F('src','資料哪裡來？','交通部民用航空局《民航統計月報》表 33-1「臺灣桃園國際機場國際及兩岸定期航線班機載客率－按航點分」的出境載客人數。'),
 F('def','人數代表什麼？','從桃園機場搭定期航班出境、飛往該航點的人次。不含包機，也不是該機場的總旅客數。曼谷蘇凡納布只計蘇凡納布機場，不含廊曼機場。'),
 F('ten','為什麼是這 10 個航點？','以 115 年 10 月桃園出境前 20 大航點為範圍，挑 10 個亞洲知名機場。不代表前 10 名，早年也不一定熱門。'),
 F('covid','為什麼拿掉 109/2～112/3？','疫情期間人數異常，不能代表平常的旅遊行為。是依事件排除，不是依預測好壞挑月份；因此模型無法預測這類突發事件。')]],
['方法',[F('grade','A～D 怎麼分？切點的依據是什麼？','每月出境 20 萬人以上 A、10～20 萬 B、5～10 萬 C、5 萬以下 D。切點是本專題自訂、便於溝通的整數級距，不是官方標準；115 年 10 月時，香港為 A，成田、大阪、首爾、曼谷為 B，新加坡、上海浦東、胡志明市、馬尼拉為 C，吉隆坡為 D。換成其他切點時，主模型與預測前一個月等級的優劣會改變，代表分類結論對切點敏感。','cut',cutTable),
 F('how','模型怎麼預測？','先預測「下個月是本月的幾倍」，再乘上本月人數。主要參考往年同月的增減幅度、目前人數和最近一個月的變化。'),
 F('why','為什麼選梯度提升？','在疫情後・選模型期（114 年）的資料上誤差最小。近期資料上線性迴歸略低，但看過測試結果再換，等於看著答案選。','valid',()=>mapeBars('驗證集')),
 F('gbridge','近期線性迴歸的誤差比較低，為什麼還是選梯度提升？','主模型是在「疫情後・選模型期」（114 年 1～10 月）選出的：當時梯度提升誤差 '+pct(M_('驗證集',GB),2)+'，線性迴歸 '+pct(M_('驗證集',3),2)+'，梯度提升較低。近期（114/11～115/10）是最後的考試，看了考試成績再換模型，等於看著答案選，測試結果就不公正了。近期兩者只差 '+(M_('測試集2',GB)-M_('測試集2',3)).toFixed(2)+' 個百分點，且只有 12 個月，不足以判斷誰較好；疫情前則是梯度提升較低（'+pct(M_('測試集1',GB),2)+' 對 '+pct(M_('測試集1',3),2)+'）。下表逐航點比較：線性迴歸較低的航點較多，但差距都不大，整體來說兩者表現相近。','gbRidge',gbRidge),
 F('sn','為什麼看去年同月，不是 3 或 6 個月前？','3、6 個月前通常是不同的旅遊季節，整體誤差更大。','sn',snBars),
 F('hol','有考慮假期、颱風、機票價格等因素嗎？','假期資料有試過，但加入主模型後在疫情後・選模型期沒有比較好，所以沒用。颱風、機票價格、匯率、航班數本專題沒有收集；第一階段整理過每公升油價，但目前模型未使用。另有 LSTM 補充實驗，未納入本站模型。'),
 F('pi','預測區間怎麼算？準嗎？','把過去的預測誤差（實際 ÷ 預測，取對數）排序，取中間 80% 與 95% 的範圍，套用到 115/11 的預測值。檢查方法是否可靠：只用選模型期的誤差建立區間，近期 120 筆有 '+pct(X.pi.cover['80'].all)+' 落在 80% 區間內，接近 80%；但上海浦東、吉隆坡明顯偏低，這兩個航點的區間應視為偏窄。','piCover',piCover),
 F('lc','訓練資料越多越好嗎？（學習曲線）','不一定。保留疫情後資料、逐步加入更早的疫情前年份，選模型期的誤差沒有穩定下降：只用 105 年以後的資料時誤差最低。可能原因（推測）：較早年份的旅遊型態與近期差異較大。訓練資料誤差隨資料增加而上升、與選模型期誤差的差距縮小，屬正常現象。此結果僅供參考，未用來修改本站模型。','lc',lcChart),
 F('tree','決策樹是怎麼判斷的？','一連串「是／否」的問題，最後給出一個倍數。它不是主模型，放在這裡幫助理解。','tree',tree)]],
['準確度',[F('acc','預測準不準？','近期平均誤差約 '+M_('測試集2',GB).toFixed(0)+'%。這是「誤差」，越小越好，不能換算成「準確率 94%」。'),
 F('dist','誤差大多落在什麼範圍？','近期約 '+pct(avg(D.rows['測試集2'].map(r=>Math.abs(err(r,GB))<=10?100:0)),0)+' 的預測誤差在 ±10% 內，但最大可超過 30%。','dist',()=>hist(D.rows['測試集2'].map(r=>err(r,GB)),false)),
 F('histall','各航點的「預測誤差」分布（直方圖與常態分配）','用來看主模型在每個航點通常差多少、比較常高估還是低估。疫情前（33 筆）與近期（12 筆）的模型使用不同範圍的訓練資料，所以分成兩張：藍色為疫情前、橘色為近期。越集中在 0% 附近越好；黑線是同平均、同標準差的常態分配曲線，筆數很少（尤其近期 n＝12），只供形狀參考。這和「機場分析」頁的人數直方圖不同：那張看人數，這張看預測差多少。各圖刻度不同。','histAll',()=>A.map((a,i)=>`<h4>${a}</h4><p class="note">疫情前（106/5～109/1）</p>`+hist(rowsOf('測試集1',i).map(r=>err(r,GB)),true)+`<p class="note">近期（114/11～115/10，n＝12）</p>`+hist(rowsOf('測試集2',i).map(r=>err(r,GB)),true,'#f2b28f')).join('')),
 F('boxall','各航點、各方法的「預測誤差」比較（盒鬚圖）','用來比較 6 種方法在每個航點的預測穩不穩定：盒子越扁、越貼近紅色 0% 線，代表誤差越小越穩定；圓圈是特別大的誤差。分疫情前和近期兩段。這和「機場分析」頁的人數盒鬚圖不同：那張看人數，這張看預測差多少。各圖刻度不同。','boxAll',()=>A.map((a,i)=>`<h4>${a}</h4>`+box(i)).join('')),
 F('over','有沒有過擬合？','有輕度過擬合：訓練時誤差比測試時小。','overfit',overfit),
 F('clf','分類方法差多少？（答對比例與混淆矩陣）','近期各方法答對比例很接近，不能說哪個明顯較好。混淆矩陣的列是實際等級、欄是預測等級，對角線是預測成功的次數。完整的 Macro-F1、平衡準確率與各級 Recall 請見「模型比較」頁。','confusion',confusion),
 F('roc','分類能力評估（併池 ROC、A 級 PR 曲線）','用 7 段逐年滾動結果合併，比較各方法分辨 A～D 等級的能力。','roc',roc)]],
['看起來奇怪的地方',[
 F('pvg','上海浦東 115 年 2、3 月為什麼一高估一低估約 34%？','2 月人數沒有像預期增加，3 月反而大增。115 年春節是 2 月 17 日，可能和春節日期每年不同有關，但資料沒有記錄原因。',null,null,'guess'),
 F('kix','大阪 107 年 9 月為什麼掉一半？','燕子颱風於 2018 年 9 月 4 日造成關西機場關閉，時間點吻合，但資料沒有記錄人數下降的原因。模型高估約一倍，因為它不知道突發事件。',null,null,'ev'),
 F('drop','其他大幅下跌的月份？','首爾 104 年 6 月（南韓 MERS 疫情期間）、成田與大阪 100 年 4 月（東日本大地震後）、曼谷蘇凡納布 100 年 11 月（泰國大水災期間）、香港 108 年 9 月（社會運動期間）。各事件的發生與日期已查證；人數下降是否由這些事件造成，資料沒有記錄，屬於推測。「機場分析」頁的折線圖已標出這些事件。',null,null,'ev'),
 F('norm','成田預測很準，為什麼誤差不像常態分配？','「準不準」看誤差大小；「是不是常態分配」看誤差的分布形狀，兩者不同。本模型也不需要誤差符合常態。'),
 F('few','為什麼誤差直方圖不平滑？','每個航點的測試資料只有 45 筆，近期更只有 12 筆。')]],
['使用限制',[F('far','可以預測半年或一年後嗎？','不行，只做下一個月。'),F('use','可以拿來決定機票或行程嗎？','不建議，這是學習專題。'),
 F('upd','資料多久更新？月報修訂怎麼辦？','目前固定到民國 115 年 10 月（網站版本 115 年 12 月）。之後取得新月報時加入新月份，並核對先前的預測；舊的預測保留原版本，不會事後改寫。若民航局修訂已公布月份的數字，以最新月報為準重新計算，並在網站註明版本日期。')]]];
function faq(){return FAQ().map(([g,l],gi)=>`<section class="card${gi==0?' must':''}"><h2>${g}</h2>${gi==0?'<p class="note">最重要的限制與結論，預設展開前三題。</p>':''}${l.map(f=>{const hasC=f.chart&&ON[f.chart]!==false;return `<details id="q-${f.id}" data-q="${f.id}" ${openFaq==f.id||(openFaq==null&&f.open)?'open':''}><summary>${f.q}${hasC?' '+tag('chart'):''}${f.tg?' '+tag(f.tg):''}</summary><p>${f.a}</p>${hasC?'<div class="chart"></div>':''}</details>`}).join('')}</section>`).join('')}
function about(){const C=X.card,B=C.best,ps=o=>Object.entries(o).map(([k,v])=>k+' '+v).join('、');
 return `<section class="card"><h2>資料與切分</h2>${table(['用途','期間','說明'],[['訓練','100/1～106/4、112/4～113/12','讓模型學習'],['疫情後・選模型期','114/1～114/10','選擇方法和參數'],['疫情前歷史回測','106/5～109/1','只用 106/4 以前的資料訓練；但方法與參數是用 114 年選的，屬於歷史回測，不是獨立測試（見下方「疫情前歷史回測的限制」）'],['測試（近期）','114/11～115/10','主要結論依據'],['不使用','109/2～112/3','疫情期間']])}
<h2>方法一覽</h2>${ttable(['方法','英文原名','白話說明','複雜度／可解釋性'],[['預測前一個月人數','Persistence (Naive Forecast)','下月＝本月',CPLX[0]],['去年同月人數','Seasonal Naive (12 months)','下月＝去年同一個月',CPLX[1]],['季節成長算法','Seasonal Growth Ratio','本月人數 × 往年同期平均增減倍數',CPLX[2]],['線性迴歸','Ridge Regression','每個航點用一條加權公式',CPLX[3]],['梯度提升（主模型）','Gradient Boosting Regressor','很多棵小決策樹逐步修正誤差',CPLX[4]],['決策樹','Decision Tree Regressor','一連串是非題',CPLX[5]],['隨機森林分類','Random Forest Classifier','直接預測下月等級 A～D','較高，需靠特徵重要性解釋'],['提升分類','Histogram-based Gradient Boosting Classifier','直接預測下月等級 A～D','較高，需靠特徵重要性解釋'],['LSTM（補充驗證）','Long Short-Term Memory（長短期記憶網路）','神經網路依序讀前 13 個月人數，預測下月人數','高，屬深度學習，內部難以解釋']])}</section>
<section class="card"><h2>資料字典</h2>${ttable(['資料','欄位','意義','單位','來源','處理方式'],[
 ['出境人數','年度、月份','被統計的年月','民國年、月','—','民國 100/1～115/10，共 190 個月'],
 ['出境人數','10 個航點欄位','從桃園機場搭定期航班出境、飛往該航點的人次','人次','交通部民用航空局《民航統計月報》表 33-1 出境載客人數','不含包機；曼谷只計蘇凡納布。無缺漏、重複、負值；唯一 0 值為胡志明市 109/4（疫情期間，已排除）。108/8、114/10、115/10 共 30 筆與月報逐筆核對相符，其他月份未逐筆核對'],
 ['假期','日期、狀態、類型、假期名稱、地點','每天是否放假、假期種類與所在地','日','行政院人事行政總處辦公日曆表、各國假期資料、中央選舉委員會公告','2015 年（民國 104 年）起才有，之前的月份以 has_hol＝0 標示'],
 ['版本','—','資料固定至 115/10；網站版本 115 年 12 月','—','—','更新與修訂方式見常見問題「資料多久更新？」']])}</section>
<section class="card"><h2>特徵定義</h2>${ttable(['特徵','意思','計算方式'],[
 ['mom','最近一個月的變化','本月人數 ÷ 上月人數 − 1'],['lp','人數規模','ln（本月人數）'],['ms、mc','預測月份','sin、cos（2π × 被預測月份 ÷ 12），讓 12 月與 1 月相鄰'],['A_航點','是哪一個航點','是該航點為 1，否則為 0（共 10 欄）'],
 ['si','往年同月增減倍數','該航點在訓練資料中，同一個被預測月份的「下月 ÷ 本月」平均；只用當時已有的資料，不會用到被預測期間的答案。預測 115/11 時用 115/10 以前全部資料'],
 ['tw_off','台灣放假天數','被預測月份台灣放假天數（含週末）'],['tw_long','台灣最長連休','被預測月份最長連續放假天數'],['tw_cny','是否春節','被預測月份有春節或除夕為 1'],['tw_hol','台灣國定假日天數','放假、補假、調整放假天數'],['dst_hol','目的地放假天數','被預測月份目的地的放假日數'],['has_hol','有無假期資料','2015 年起為 1'],
 ['預測目標','成長倍數','下月人數 ÷ 本月人數；預測人數 ＝ 預測倍數 × 本月人數']])}</section>
<section class="card"><h2>模型卡</h2>${ttable(['方法','使用的特徵組','選出的參數','固定設定','參數候選','挑選依據'],[
 ['線性迴歸',B.ridge[0],ps(B.ridge[1]),'特徵標準化；每個航點一個模型','alpha 1、3、10、30、100','選模型期 MAPE'],
 ['梯度提升（主模型）',B.gb[0],ps(B.gb[1]),'learning_rate 0.03；10 個航點一起訓練','n_estimators 100、200、400；max_depth 2、3；min_samples_leaf 1、8、20','選模型期 MAPE'],
 ['決策樹',B.tree[0],ps(B.tree[1]),'每個航點一棵','max_depth 2、3、4；min_samples_leaf 5、8、12、20','選模型期 MAPE'],
 ['隨機森林分類',B.rf[0],ps(B.rf[1]),'n_estimators 300','max_depth 3、4、6；min_samples_leaf 5、10','選模型期 Macro-F1'],
 ['提升分類',B.hgb[0],ps(B.hgb[1]),'learning_rate 0.03；early_stopping 關閉','max_leaf_nodes 3、7、15；min_samples_leaf 10、20；max_iter 100、200','選模型期 Macro-F1']])}
<p class="note">特徵組：基本＝mom、lp、ms、mc、10 個航點欄位；假期＝tw_off、tw_long、tw_cny、tw_hol、dst_hol、has_hol；季節指數＝si。每種模型都比較 4 組特徵 × 參數候選，只依疫情後・選模型期挑選。環境：Python、scikit-learn ${C.sk}、NumPy ${C.np}、pandas ${C.pd}；隨機種子 ${C.seed}。訓練筆數：選模型期 ${C.ntrain['驗證集']}、疫情前歷史回測 ${C.ntrain['測試集1']}、近期測試 ${C.ntrain['測試集2']}。</p></section>
<section class="card"><h2>疫情前歷史回測的限制</h2><p>疫情前（106/5～109/1）的模型只用 106/4 以前的資料訓練，但方法與參數是依 114 年選模型期挑選的，屬於「用之後資料選參數、回頭預測過去」的歷史回測，因此不和近期測試同等看待。補充檢查：以 105/5～106/4 為當時的選模型期、只用 106/4 以前資料重新挑選，當時仍會選${PN[X.pre.pick]}（方法選擇不變），梯度提升自身誤差 ${pct(X.pre.reg.gb.orig[0],2)} → ${pct(X.pre.reg.gb.new[0],2)}，幾乎不變；但疫情前回測的排名不完全相同：線性迴歸重新調參後 ${pct(X.pre.reg.ridge.new[0],2)}，略低於梯度提升，兩者 95% 區間重疊。詳見「模型比較」頁。</p></section>
<section class="card"><h2>分類任務的基準比較</h2>${(()=>{const c=X.cls['測試集2'].m,E=gbErrs();return `<p>本專題的分級（A～D）是由預測人數套用門檻得出，或由分類模型直接預測。和兩個簡單基準相比：</p><ul><li><b>近期（114/11～115/10）沒有穩定勝出</b>：主模型 Macro-F1 ${c.gb.f1.toFixed(3)}，預測前一個月等級 ${c.M0.f1.toFixed(3)}、去年同月等級 ${c.SN.f1.toFixed(3)}；各方法與預測前一個月的差距，95% 區間都包含 0。</li><li><b>原因</b>：等級主要由人數規模決定，月與月之間很少跨級；主模型近期 ${E.n} 次錯誤全部發生在實際人數距門檻不到 10% 的月份。</li><li><b>較長期</b>：逐年滾動驗證 7 段中，主模型分級的 Macro-F1 都高於預測前一個月（但只有部分期間是所有方法中最高），代表分級的價值會隨期間改變。</li><li><b>結論</b>：目前不宜宣稱分級模型優於簡單基準；分級結果應搭配預測人數與預測區間一起看，特別是接近門檻的航點。</li><li><b>後續</b>：持續加入新月份資料，以時間序列交叉驗證與信賴區間再確認；也可針對接近門檻的月份改善分類。</li></ul>`})()}</section>
<section class="card"><h2>評估方法</h2><ul>
<li><b>迴歸</b>：MAPE（各航點等權）、WAPE（依人數加權）、MAE、RMSE。</li>
<li><b>分類</b>：答對率、Macro-F1、平衡準確率、Cohen's Kappa、各級 Recall、混淆矩陣、ROC。</li>
<li><b>信賴區間</b>：以月份為單位重抽 5,000 次（同一個月的 10 個航點一起抽，保留航點間的相關）。</li>
<li><b>預測區間</b>：依過去預測誤差的實際分布（實際 ÷ 預測取對數）取 80%、95% 範圍；先用選模型期建立區間、檢查近期的命中率。</li>
<li><b>穩定性</b>：逐年滾動驗證（rolling-origin）與學習曲線。</li></ul></section>
<section class="card"><h2>重現步驟</h2><ol>
<li>取得交通部民用航空局《民航統計月報》表 33-1，整理民國 100/1～115/10 這 10 個航點的出境載客人數。</li>
<li>整理 2015 年起的台灣與各目的地假期資料。</li>
<li>建立樣本：一列＝一個航點 × 一個被預測月份；本月或上月落在 109/2～112/3 的樣本排除。</li>
<li>依「資料與切分」表，按被預測月份分成訓練、選模型期與兩段測試。</li>
<li>依「特徵定義」計算特徵；季節指數只用各段的訓練資料計算。</li>
<li>依「模型卡」的參數候選，在選模型期挑出每種模型的特徵組與參數。</li>
<li>用各段對應的訓練範圍重新訓練，評估三個期間；信賴區間以月份重抽 5,000 次。</li>
<li>預測 115/11：用 115/10 以前全部可用資料重新訓練。</li></ol>
<p class="note">程式與原始資料檔未公開；依上述步驟與公開的民航統計月報即可重現。不同套件版本或電腦，數值可能有極小差異。</p></section>`}
let PAGES={'10 分鐘報告版':present};
function fill(d){const f=FAQ().flatMap(x=>x[1]).find(x=>x.id==d.dataset.q),c=d.querySelector('.chart');if(c&&!c.innerHTML)c.innerHTML=f.fn()}
function render(){document.getElementById('nav').innerHTML=Object.keys(PAGES).map(n=>`<button data-t="${n}" class="${n==tab?'on':''}">${n}</button>`).join('');
  const m=document.getElementById('main');m.innerHTML=PAGES[tab]();
  m.querySelectorAll('details[data-q]').forEach(d=>{d.addEventListener('toggle',()=>{if(d.open)fill(d)});if(d.open)fill(d)})}
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
  if(b.dataset.t){tab=b.dataset.t;openFaq=null;render();scrollTo(0,0)}
  else if(b.dataset.faq){tab='常見問題';openFaq=b.dataset.faq;render();document.getElementById('q-'+openFaq).scrollIntoView()}
  else if(b.dataset.more){if(b.dataset.more=='reg')moreReg=!moreReg;else moreCls=!moreCls;const y=scrollY;render();scrollTo(0,y)}
  else if(b.dataset.err){showErr=!showErr;const y=scrollY;render();scrollTo(0,y)}
  else if(b.dataset.gf){const v=b.dataset.gf;if(v=='all'){gOnlyErr=false;gGrade=null}else if(v=='err'){gOnlyErr=!gOnlyErr}else{gGrade=gGrade==v?null:v}const y=scrollY;render();scrollTo(0,y)}
  else if(b.dataset.k){const k=+b.dataset.k;shown=shown.includes(k)?shown.filter(x=>x!=k):[...shown,k].sort();render()}});
document.addEventListener('change',e=>{const s=e.target.dataset.s;if(!s)return;const y=scrollY;if(s=='ap')ap=+e.target.value;else if(s=='gap')gAp=e.target.value===''?null:+e.target.value;else period=e.target.value;render();scrollTo(0,y)});
const T_=document.getElementById('tip');
document.addEventListener('pointermove',e=>{const t=e.target.closest&&e.target.closest('[data-tip]');if(!t){T_.style.display='none';return}
  T_.textContent=t.getAttribute('data-tip');T_.style.display='block';T_.style.left=Math.min(e.clientX+12,innerWidth-T_.offsetWidth-6)+'px';T_.style.top=Math.min(e.clientY+12,innerHeight-T_.offsetHeight-6)+'px'});
function kbPrep(){document.querySelectorAll('svg,table.grid').forEach(c=>{if(c.querySelector('[data-tip]')){c.tabIndex=0;c.dataset.kb='1';if(c.tagName=='TABLE')c.setAttribute('aria-label','等級表（可用方向鍵逐格查看）')}});
  document.querySelectorAll('[data-tip]').forEach(t=>{if(!t.closest('[data-kb]'))t.tabIndex=0})}
let kbI=-1,kbC=null;
function showAt(t){const r=t.getBoundingClientRect();T_.textContent=t.getAttribute('data-tip');T_.style.display='block';T_.style.left=Math.max(6,Math.min(r.left,innerWidth-T_.offsetWidth-6))+'px';T_.style.top=(r.bottom+8+T_.offsetHeight>innerHeight?r.top-T_.offsetHeight-8:r.bottom+8)+'px';document.querySelectorAll('.kbOn').forEach(x=>x.classList.remove('kbOn'));t.classList.add('kbOn')}
document.addEventListener('keydown',e=>{const c=document.activeElement;if(!c||!c.dataset||!c.dataset.kb)return;const it=[...c.querySelectorAll('[data-tip]')];if(!it.length)return;
  if(c!==kbC){kbC=c;kbI=-1}const step={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[e.key];if(e.key=='Escape'){T_.style.display='none';return}if(!step&&e.key!='Home'&&e.key!='End')return;e.preventDefault();
  kbI=e.key=='Home'?0:e.key=='End'?it.length-1:(kbI+step+it.length)%it.length;showAt(it[kbI])});
document.addEventListener('focusin',e=>{const t=e.target;if(t.dataset&&t.dataset.tip!==undefined&&!t.dataset.kb)showAt(t)});
document.addEventListener('focusout',()=>{T_.style.display='none';document.querySelectorAll('.kbOn').forEach(x=>x.classList.remove('kbOn'))});
new MutationObserver(kbPrep).observe(document.getElementById('main'),{childList:true,subtree:true});

/* ===== B／C／D／E 版：版面重整 ===== */
const V=(window.CONFIG&&(window.CONFIG.variant||(window.CONFIG.charts||{}).variant))||'B';
const detOpen=new Set();
// 把一段 HTML 依 <section class="card..."> 切開，以 h2 標題為鍵
function secs(html){const out={};html.split(/(?=<section class="card)/).forEach(s=>{s=s.replace(/<details><summary>(<h2>[^<]*<\/h2>)<span class="note">（點擊展開）<\/span><\/summary>/,'$1').replace(/<\/details><\/section>\s*$/,'</section>');const m=s.match(/<h2>([^<]*)<\/h2>/);if(m)out[m[1]]=s});return out}
// 細節：B 收合、C 移到常見問題、D 刪除
const DETAILS=[];
function detail(key,title,fn){
  if(V=='D')return '';
  if(V=='C'){return ''}
  const o=detOpen.has(key);
  return `<details class="det" data-det="${key}" ${o?'open':''}><summary>展開看細節：${title}</summary>${o?fn():''}</details>`}
function cNote(n){return V=='C'?`<p class="note">更多細節（${n}）請見「常見問題」的「進階細節」。</p>`:''}
const ul=a=>`<ul class="pts">${a.map(x=>`<li>${x}</li>`).join('')}</ul>`;
const lead=t=>`<p class="lead2">${t}</p>`;
function hero(){const R_=X.reg['測試集2'].m,g=R_.gb,m0=R_.M0;return `<section class="card hero"><h2>一句話結論</h2><p class="big">預測下個月人數，<b>比直接預測前一個月準</b>（誤差 ${pct(m0.mape)} → ${pct(g.mape)}）；<br>但判斷 A～D 等級，<b>沒有明顯贏過簡單方法</b>，而且我們知道原因。</p></section>`}
function kpi3(){const R_=X.reg['測試集2'].m,g=R_.gb,m0=R_.M0,sg=R_.SG,c=X.cls['測試集2'].m,cov=X.pi.cover['80'].all;
  return `<div class="kpis kpi3"><div class="card">人數預測誤差（近期）<b>${pct(g.mape,2)}</b><span class="note">比預測前一個月 ${pct(m0.mape,2)} 少 ${(m0.mape-g.mape).toFixed(2)} 點；和季節成長算法 ${pct(sg.mape,2)} 差異不顯著</span></div>
  <div class="card">等級分類 Macro-F1（近期）<b>${c.gb.f1.toFixed(3)}</b><span class="note">未明顯優於預測前一個月 ${c.M0.f1.toFixed(3)}、去年同月 ${c.SN.f1.toFixed(3)}</span></div>
  <div class="card">80% 預測區間實際命中<b>${pct(cov)}</b><span class="note">接近 80%，區間可信；上海浦東、吉隆坡較低</span></div></div>`}
const nextT=()=>nextTable().replace(/<p class="note">115 年 11 月尚無[\s\S]*?<\/p>/,'');
const nextCard=()=>`<section class="card"><h2>下個月（115 年 11 月）預測</h2>${nextT()}${ul(['＊＝80% 預測區間（約 ±10%）跨過等級門檻，實際可能落到另一級','香港、首爾仁川、曼谷蘇凡納布最接近門檻，要搭配預測人數一起看'])}<p class="note"><span class="disclaimer">※ 依機器學習所提供數據進行數據建模預測之分析，僅提供做為參考。</span></p></section>`;
const methodTable=()=>ttable(['類別','方法','怎麼預測'],[['簡單基準','預測前一個月人數','下個月＝這個月'],['簡單基準','去年同月人數','下個月＝去年同一個月'],['簡單基準','季節成長算法','這個月 × 往年同月的平均增減倍數'],['機器學習','線性迴歸','用各項資訊加權相加'],['機器學習','<b>梯度提升（主模型）</b>','很多棵小決策樹逐步修正誤差'],['機器學習','決策樹','一連串是非題規則'],['直接分類','隨機森林、提升分類','直接預測下月等級 A～D'],['補充驗證','LSTM','神經網路依序讀前 13 個月人數，預測下月人數']]);
function limitsCard(){return `<section class="card"><h2>限制</h2>${ul(['<b>無法預測突發事件</b>：疫情、颱風、政策','<b>沒有外部資料</b>：票價、匯率、航班數','<b>分級樣本少</b>：A 級近期只有 9 筆，不能說哪個方法最好','<b>上海浦東、吉隆坡誤差較大</b>（約 10%～12%）','<b>疫情前成績是歷史回測</b>：參數用 114 年選；只用當時資料重新調參後，結論幾乎不變'])}</section>`}
function dmInner(AB){return `   <h3>資料</h3>${ul(['交通部民用航空局《民航統計月報》，民國 100/1～115/10','出境人數最多的 10 個航點，每月一筆','疫情期間（109/2～112/3）人數幾乎歸零，<b>不訓練也不評分</b>'])}
   <h3>切分：只用過去預測未來</h3>${timeline()}
   <h3>方法：3 個簡單基準 vs. 機器學習</h3>${methodTable()}
   <h3>模型看的資訊</h3>${ul(['最近一個月的增減、目前人數規模','月份、往年同月通常增減多少','是哪一個航點','預測「下月是本月幾倍」，再換算成人數；等級＝預測人數套門檻（A : 20 萬以上、B : 10 萬~20萬、C : 5 萬~10萬、D : 5 萬以下 ）'])}
   <h3>怎麼評分</h3>${ul(['人數：平均誤差 MAPE（越低越好），並用 95% 信賴區間看差距是否只是運氣','等級：Macro-F1（兼顧 A～D 四級，越高越好）','主模型只依「選模型期」（114/1～10）挑選，最後用從沒看過的近期 12 個月評分'])}
   ${detail('ab_method','方法一覽（含英文原名、複雜度）',()=>AB['資料與切分'])}
   ${detail('ab_dict','資料字典與特徵定義',()=>(AB['資料字典']||'')+(AB['特徵定義']||''))}
   ${detail('ab_card','模型卡與評估方法',()=>(AB['模型卡']||'')+(AB['評估方法']||''))}
   ${detail('ab_pre','疫情前歷史回測的限制、分類任務的基準比較',()=>(AB['疫情前歷史回測的限制']||'')+(AB['分類任務的基準比較']||''))}
   ${detail('ab_rep','重現步驟',()=>AB['重現步驟']||'')}
   ${cNote('方法一覽、資料字典、模型卡、重現步驟')}`}
function page1(){const AB=secs(about());
  return hero()+kpi3()+nextCard()
  +`<section class="card"><h2>資料與方法</h2>${dmInner(AB)}</section>`
  +limitsCard()}
function page2(){const R_=X.reg['測試集2'].m,c=X.cls['測試集2'].m,E=gbErrs(),RC=X.roll;let ge=0;RC.forEach(f=>{if(f.c.gb.f1>f.c.M0.f1)ge++});
  const CP=()=>secs(compare());
  return `<h2 class="pagehead">A　各航點分析</h2>`+airport()
  +`<h2 class="pagehead">B　模型比較</h2>`
  +`<section class="card"><h2>人數預測：各方法的平均誤差（近期）</h2>${ul([`主模型 ${pct(R_.gb.mape,2)}，<b>比預測前一個月 ${pct(R_.M0.mape,2)} 準</b>，差距在統計上明顯`,`和季節成長算法 ${pct(R_.SG.mape,2)}、線性迴歸 ${pct(R_.ridge.mape,2)} <b>差異不顯著</b>（區間重疊）`,'主模型依選模型期挑選，沒有看近期結果改選'])}${mapeBars('測試集2',undefined,true)}
   ${detail('cp_reg','完整誤差指標（WAPE、MAE、RMSE、顯著性）',()=>CP()['各方法誤差指標與信賴區間'])}
   ${detail('cp_mb','三個期間的平均誤差',()=>CP()['各模型的平均誤差（三個期間）']||'')}
   ${detail('cp_tab','各期間、各航點平均誤差表',()=>CP()['各期間、各航點平均誤差與分類答對比例']||'')}</section>`
  +`<section class="card"><h2>等級分類：沒有明顯贏過簡單基準</h2>${f1Bars()}${ul([`近期主模型 Macro-F1 ${c.gb.f1.toFixed(3)}，略低於預測前一個月 ${c.M0.f1.toFixed(3)}、去年同月 ${c.SN.f1.toFixed(3)}；差距的 95% 區間都包含 0`,`<b>原因</b>：等級主要由航點規模決定、很少跨級；主模型 ${E.n} 次錯誤<b>全部</b>發生在離門檻不到 10% 的月份`,`較長期的逐年滾動驗證 ${RC.length} 段中，主模型分級${ge==RC.length?'每一段':'有 '+ge+' 段'}都高於預測前一個月，近期是例外`])}
   ${detail('cp_cls','完整分類指標（答對率、Kappa、各級 Recall）',()=>CP()['等級分類指標'])}
   ${detail('cp_grid','逐航點、逐月的等級對照表',()=>CP()['等級分類預測（逐航點、逐月）'])}</section>`
  +card('importance','模型主要參考哪些資訊','',importance)
  +`<section class="card"><h2>可信度檢查</h2><div class="kpis kpi3"><div class="card">逐年滾動驗證<b>${RC.filter(f=>f.m.gb<f.m.M0).length}／${RC.length} 段</b><span class="note">每段只用之前資料訓練，人數誤差都低於預測前一個月</span></div><div class="card">疫情前重新調參<b>${pct(X.pre.reg.gb.orig[0],2)} → ${pct(X.pre.reg.gb.new[0],2)}</b><span class="note">當時仍會選梯度提升</span></div><div class="card">80% 預測區間命中<b>${pct(X.pi.cover['80'].all)}</b><span class="note">接近 80%</span></div></div>
   ${detail('cp_pre','疫情前重新調參',()=>CP()['疫情前歷史回測：只用當時可得資料重新調參']||'')}
   ${detail('cp_roll','逐年滾動驗證（人數與分級）',()=>(CP()['逐年滾動驗證（rolling-origin）：人數預測']||'')+(CP()['逐年滾動驗證（rolling-origin）：等級分類']||''))}
   ${cNote('完整指標、逐月等級表、疫情前重新調參、滾動驗證')}</section>`}
// 常見問題：答案條列化
function bl(a){const p=a.split('。').map(x=>x.trim()).filter(Boolean);if(p.length<2)return `<p>${a}</p>`;let h='',rest=p;
  if(/^白話：/.test(p[0])){h=`<p class="lead2"><b>${p[0].replace(/^白話：/,'')}</b></p>`;rest=p.slice(1)}
  return h+`<ul class="pts">${rest.map(x=>`<li>${x}</li>`).join('')}</ul>`}
const DROP_D=['pretune','lc','over','roc','histall','boxall','norm','few','tree','dist'];
function FAQV(){let G=FAQ();
  if(V=='D')G=G.map(([g,l])=>[g,l.filter(f=>!DROP_D.includes(f.id))]).filter(([g,l])=>l.length);
  if(V=='C'){const AB=()=>secs(about()),CP=()=>secs(compare());
    G=G.concat([['進階細節',[
      F('x_reg','完整誤差指標（WAPE、MAE、RMSE、顯著性）','各方法在不同期間的完整誤差指標與信賴區間。','x_reg',()=>CP()['各方法誤差指標與信賴區間']),
      F('x_cls','完整分類指標（答對率、Kappa、各級 Recall）','各分類方法的完整指標，以及與預測前一個月相比是否顯著。','x_cls',()=>CP()['等級分類指標']),
      F('x_grid','逐航點、逐月的等級對照表','每一格是一個航點的一個月份，可篩選答錯的格子。','x_grid',()=>CP()['等級分類預測（逐航點、逐月）']),
      F('x_mb','三個期間的平均誤差與各航點誤差表','疫情前歷史回測、選模型期、近期三段的比較。','x_mb',()=>(CP()['各模型的平均誤差（三個期間）']||'')+(CP()['各期間、各航點平均誤差與分類答對比例']||'')),
      F('x_pre','疫情前只用當時資料重新調參','當時仍會選梯度提升，誤差幾乎不變。','x_pre',()=>CP()['疫情前歷史回測：只用當時可得資料重新調參']||''),
      F('x_roll','逐年滾動驗證（人數與分級）','每段只用之前的資料訓練，檢查結論在不同年份是否穩定。','x_roll',()=>(CP()['逐年滾動驗證（rolling-origin）：人數預測']||'')+(CP()['逐年滾動驗證（rolling-origin）：等級分類']||'')),
      F('x_method','方法一覽（含英文原名、複雜度）','所有方法的英文原名、白話說明與可解釋性。','x_method',()=>AB()['資料與切分']),
      F('x_dict','資料字典與特徵定義','每個欄位與特徵的定義。','x_dict',()=>(AB()['資料字典']||'')+(AB()['特徵定義']||'')),
      F('x_card','模型卡與評估方法','主模型的設定、訓練資料、用途與限制。','x_card',()=>(AB()['模型卡']||'')+(AB()['評估方法']||'')+(AB()['疫情前歷史回測的限制']||'')+(AB()['分類任務的基準比較']||'')),
      F('x_rep','重現步驟','如何重新產生本站的結果。','x_rep',()=>AB()['重現步驟']||'')]]])}
  return G}
function faqV(){return FAQV().map(([g,l],gi)=>`<section class="card${gi==0?' must':''}"><h2>${g}</h2>${l.map(f=>{const hasC=f.chart&&ON[f.chart]!==false,o=detOpen.has('q-'+f.id)||(openFaq==f.id)||(openFaq==null&&f.open&&!detOpen.has('c-'+f.id));return `<details id="q-${f.id}" data-q="${f.id}" ${o?'open':''}><summary>${f.q}${hasC&&!f.id.startsWith('x_')?' '+tag('chart'):''}${f.tg?' '+tag(f.tg):''}</summary>${bl(f.a)}${hasC?'<div class="chart"></div>':''}</details>`}).join('')}</section>`).join('')}
/* E 版：一頁式（以 10 分鐘報告版為底） */
function pageE(){const R_=X.reg['測試集2'].m,g=R_.gb,m0=R_.M0,sg=R_.SG,c=X.cls['測試集2'].m,E=gbErrs(),P=X.pre,RC=X.roll,cov=X.pi.cover['80'].all;let gr=0,ge=0;RC.forEach(f=>{if(f.m.gb<f.m.M0)gr++;if(f.c.gb.f1>f.c.M0.f1)ge++});
  const S=(id,n,t,b)=>`<section class="card slide" id="${id}"><div class="shead"><span class="snum">${n}</span><h2>${t}</h2></div>${b}</section>`;
  const nav=`<nav class="jump">${[['e1','結論'],['e2','下月預測'],['e3','人數預測'],['e4','等級分類'],['e5','資料與方法'],['e6','可信度'],['e7','限制']].map(([i,n])=>`<a href="#${i}">${n}</a>`).join('')}</nav>`;
  return nav+`<div id="e1">${hero()}</div>`+kpi3()
  +S('e2',1,'下個月（115 年 11 月）預測',nextT()+ul(['＊＝80% 預測區間（約 ±10%）跨過等級門檻，實際可能落到另一級'])+`<p class="note"><span class="disclaimer">※ 依機器學習所提供數據進行數據建模預測之分析，僅提供做為參考。</span></p>`)
  +S('e3',2,'人數預測：比預測前一個月準',ul([`主模型平均誤差 <b>${pct(g.mape,2)}</b>，比預測前一個月 ${pct(m0.mape,2)} 少 ${(m0.mape-g.mape).toFixed(2)} 點（差距明顯）`,`和季節成長算法 ${pct(sg.mape,2)} 差異不顯著`])+mapeBars('測試集2',undefined,true)+`<h3>實際 vs 預測（可切換航點與期間）</h3><div class="controls">${sel()}${per()}</div>`+periodPred(ap,period,[0,4]))
  +S('e4',3,'等級分類：沒有明顯贏過簡單基準',f1Bars()+ul([`主模型 Macro-F1 ${c.gb.f1.toFixed(3)}，略低於預測前一個月 ${c.M0.f1.toFixed(3)}、去年同月 ${c.SN.f1.toFixed(3)}`,`<b>原因</b>：${E.n} 次錯誤全部發生在離門檻不到 10% 的月份（${E.aps.join('、')}）`,`逐年滾動驗證 ${RC.length} 段中，主模型分級${ge==RC.length?'每一段':'有 '+ge+' 段'}都高於預測前一個月，近期是例外`]))
  +S('e5',4,'資料與方法',ul(['民航局《民航統計月報》，民國 100/1～115/10，10 個航點','依時間切分，只用過去預測未來；疫情期間不訓練也不評分'])+timeline()+methodTable())
  +S('e6',5,'執行後的信賴度驗證方法',`<div class="kpis kpi3"><div class="card">逐年滾動驗證<b>${gr}／${RC.length} 段</b><span class="note">人數誤差每段都低於預測前一個月</span></div><div class="card">疫情前重新調參<b>${pct(P.reg.gb.orig[0],2)} → ${pct(P.reg.gb.new[0],2)}</b><span class="note">當時仍會選梯度提升</span></div><div class="card">80% 預測區間命中<b>${pct(cov)}</b><span class="note">接近 80%，區間可信</span></div></div>`)
  +S('e7',6,'限制與下一步',ul(['無法預測疫情、颱風、政策等突發事件；沒有票價、匯率、航班數資料','A 級近期只有 9 筆，分級結果僅供參考','上海浦東、吉隆坡誤差較大（約 10%～12%）','下一步：持續加入新月份重新驗證；針對接近門檻的月份改善分級']))}

/* F 版：一頁式＋圖表收進「展開看細節」 */
const fq=id=>{const f=FAQ().flatMap(x=>x[1]).find(x=>x.id==id);return f&&f.fn?f.fn():''};
function pageF(full){const R_=X.reg['測試集2'].m,g=R_.gb,m0=R_.M0,sg=R_.SG,c=X.cls['測試集2'].m,E=gbErrs(),P=X.pre,RC=X.roll,cov=X.pi.cover['80'].all;let gr=0;RC.forEach(f=>{if(f.m.gb<f.m.M0)gr++});
  const S=(id,n,t,b)=>`<section class="card slide" id="${id}"><div class="shead"><span class="snum">${n}</span><h2>${t}</h2></div>${b}</section>`;
  const AP=()=>secs(airport()),CP=()=>secs(compare()),AB=()=>secs(about());
  const nav=`<nav class="jump">${[['f1','結論'],['f2','下月預測'],['f3','人數預測'],['f4','等級分類'],['f5','資料與方法'],['f6','可信度'],['f7','限制']].map(([i,n])=>`<a href="#${i}">${n}</a>`).join('')}</nav>`;
  const heroF=`<section class="card hero" id="f1"><h2>一句話結論</h2><p class="big"><b>人數預測比較準</b>：最簡單的預測法「下個月＝這個月」平均預測失誤 ${pct(m0.mape)}，我們的模型平均預測失誤 ${pct(g.mape)}。</p><p class="big" style="margin-top:10px"><b>等級判斷沒有明顯贏</b>：多數航點每個月都在同一級，照本月等級預測就能預測成功 ${pct(c.M0.acc,0)}；模型預測失誤的 ${E.n} 次，實際人數都卡在門檻邊。</p></section>`;
  const heroH=`<section class="card hero" id="f1"><h2>一句話結論</h2><p class="big">此次專題建模以多個模型方法分別進行人數預測與等級分類，綜合相關分析結果的數據來看以<b>梯度提升</b>表現最佳，其平均誤差值較低，且能同時完成預測與分類兩項任務，因此可作為常態數據分析評估使用。</p><p class="note" style="color:#C9CDD4;margin-top:8px">各模型詳細數據見頁尾「總結論」。</p></section>`;
  const parts=[S('f2',1,'下個月（115 年 11 月）預測',nextT()+ul(['＊＝實際人數可能落到另一級（預測區間跨過門檻）'])+`<p class="note"><span class="disclaimer">※ 依機器學習所提供數據進行數據建模預測之分析，僅提供做為參考。</span></p>`
    +detail('f_pi','預測區間準不準（各航點命中率）',()=>`<section class="card"><h2>預測區間命中率</h2>${piCover()}</section>`)),
  S('f3',2,'人數預測：比預測前一個月準',ul([`模型平均預測失誤 <b>${pct(g.mape,2)}</b>，「下個月＝這個月」預測失誤 ${pct(m0.mape,2)}`,`和季節成長算法（${pct(sg.mape,2)}）差不多，準確度主要來自季節規律`])+mapeBars('測試集2',undefined,true)
    +`<h3>實際 vs 預測（可切換航點與期間）</h3><div class="controls">${sel()}${per()}</div>`+periodPred(ap,period,[0,4])
    +detail('f_rank','10 個航點誤差排名',()=>AP()['10 個航點近期誤差排名'])
    +detail('f_hist','歷年出境人數與事件（可看每月誤差）',()=>AP()['歷年出境人數'])
    +detail('f_dist','各航點每月人數分布（直方圖、盒鬚圖）',()=>`<div class="controls">${sel()}</div>`+histPeople(ap)+boxPeople(ap))
    +detail('f_err','預測誤差分布（直方圖、盒鬚圖）',()=>`<section class="card"><h2>誤差直方圖</h2>${fq('histall')}</section><section class="card"><h2>誤差盒鬚圖</h2>${fq('boxall')}</section>`)
    +detail('f_reg','完整誤差指標與各期間比較',()=>(CP()['各方法誤差指標與信賴區間']||'')+(CP()['各模型的平均誤差（三個期間）']||'')+(CP()['各期間、各航點平均誤差與分類答對比例']||''))),
  S('f4',3,'等級分類：沒有明顯贏過簡單方法',f1Bars()+ul([`照本月等級預測就能預測成功 ${pct(c.M0.acc,0)}，模型很難再贏`,`模型預測失誤的 ${E.n} 次，實際人數都卡在門檻邊（${E.aps.join('、')}）`])
    +detail('f_grid','逐航點、逐月的等級對照表',()=>CP()['等級分類預測（逐航點、逐月）'])
    +detail('f_cls','完整分類指標',()=>CP()['等級分類指標'])
    +detail('f_conf','各分類方法答對比例與混淆矩陣',()=>`<section class="card"><h2>答對比例與混淆矩陣</h2>${confusion()}</section>`)
    +detail('f_roc','分類能力評估：併池 ROC、A 級 PR 曲線、信賴區間',()=>`<section class="card"><h2>ROC 曲線</h2>${roc()}</section>`)),
  S('f5',4,'資料與方法',(full?dmInner(secs(about())):ul(['民航局《民航統計月報》，民國 100/1～115/10，10 個航點','只用過去預測未來；疫情期間不訓練也不評分'])+timeline()+methodTable())
    +detail('f_imp','模型主要參考哪些資訊',()=>`<section class="card"><h2>特徵重要性</h2>${importance()}</section>`)
    +detail('f_tree','決策樹是怎麼判斷的',()=>`<section class="card"><h2>決策樹</h2>${tree()}</section>`)
    +detail('f_lc','訓練資料越多越好嗎（學習曲線）',()=>`<section class="card"><h2>學習曲線</h2>${lcChart()}</section>`)
    +(full?'':detail('f_ab','方法一覽、資料字典、模型卡、重現步驟',()=>{const a=AB();return ['資料與切分','資料字典','特徵定義','模型卡','評估方法','重現步驟'].map(k=>a[k]||'').join('')}))),
  S('f6',5,'執行後的信賴度驗證方法',`<div class="kpis kpi3"><div class="card">逐年滾動驗證<b>${gr}／${RC.length} 段</b><span class="note">每一年都比「下個月＝這個月」準</span></div><div class="card">疫情前重新調參<b>${pct(P.reg.gb.orig[0],2)} → ${pct(P.reg.gb.new[0],2)}</b><span class="note">換成當時的資料重選，結果幾乎一樣</span></div><div class="card">80% 預測區間命中<b>${pct(cov)}</b><span class="note">說八成會落在區間內，實際也差不多</span></div></div>`
    +detail('f_roll','逐年滾動驗證（人數與分級）',()=>(CP()['逐年滾動驗證（rolling-origin）：人數預測']||'')+(CP()['逐年滾動驗證（rolling-origin）：等級分類']||''))
    +detail('f_pre','疫情前重新調參',()=>CP()['疫情前歷史回測：只用當時可得資料重新調參']||'')
    +detail('f_over','有沒有過擬合',()=>`<section class="card"><h2>過擬合檢查</h2>${overfit()}</section>`)),
  S('f7',6,'限制與下一步',ul(['<b>突發事件預測不到</b>：模型只看過去的人數，不知道會有颱風、疫情或新政策，也沒有票價、匯率資料','<b>A 級太少</b>：近一年只有 9 次是 A 級，次數太少，看不出哪個方法比較會預測','<b>兩個航點比較難預測</b>：上海浦東、吉隆坡人數起伏大，平均會差 10% 左右，參考時要保守','<b>下一步</b>：每個月有新資料就再驗證一次；接近門檻的航點，改成標示「可能是兩個等級之一」']))];
  if(full){const m=parts.splice(3,1)[0];parts.unshift(m)}
  const names={f2:'下月預測',f3:'人數預測',f4:'等級分類',f5:'資料與方法',f6:'可信度',f7:'限制'};let k=0;
  const ord=parts.map(x=>x.match(/id="(f\d)"/)[1]);
  const body=parts.map(x=>x.replace(/<span class="snum">\d+<\/span>/,()=>`<span class="snum">${++k}</span>`)).join('');
  const nav2=`<nav class="jump"><a href="#f1">結論</a>${ord.map(i=>`<a href="#${i}">${names[i]}</a>`).join('')}</nav>`;
  const sup=full?lstmCard(parts.length+1)+finalCard(parts.length+2):'';
  return nav2.replace('</nav>',full?'<a href="#f8">LSTM 補充</a><a href="#f9">總結論</a><a href="#f11">評估修正</a></nav>':'</nav>')+(full?heroH:heroF)+kpi3()+body+sup}

/* G 版：一頁式＋B 版完整內容 */
function pageG(){const A_=(id)=>`<div id="${id}" class="anchor"></div>`;
  const nav=`<nav class="jump">${[['g1','結論'],['g2','下月預測'],['g3','資料與方法'],['g4','各航點分析'],['g5','模型比較'],['g6','可信度'],['g7','限制'],['g8','常見問題']].map(([i,n])=>`<a href="#${i}">${n}</a>`).join('')}</nav>`;
  let p1=page1(),p2=page2();const lim=limitsCard();
  p1=p1.replace(lim,'').replace('<section class="card hero">',A_('g1')+'<section class="card hero">').replace('<section class="card"><h2>下個月（115 年 11 月）預測</h2>',A_('g2')+'<section class="card"><h2>下個月（115 年 11 月）預測</h2>').replace('<section class="card"><h2>資料與方法</h2>',A_('g3')+'<section class="card"><h2>資料與方法</h2>');
  p2=p2.replace('<h2 class="pagehead">A　各航點分析</h2>',A_('g4')+'<h2 class="pagehead">各航點分析</h2>').replace('<h2 class="pagehead">B　模型比較</h2>',A_('g5')+'<h2 class="pagehead">模型比較</h2>').replace('<section class="card"><h2>可信度檢查</h2>',A_('g6')+'<section class="card"><h2>可信度檢查</h2>');
  return nav+`<h2 class="pagehead">總覽與方法</h2>`+p1+p2+A_('g7')+lim+A_('g8')+`<h2 class="pagehead">常見問題</h2>`+faqV()}

/* R 版：10 分鐘報告版＋方法與特徵收合 */
function presentR(){let h=present();const AB=secs(about());
  const dets=detail('r_feat','模型看的資訊與怎麼評分',()=>`<h3>模型看的資訊</h3>${ul(['最近一個月的增減、目前人數規模','月份、往年同月通常增減多少','是哪一個航點','預測「下月是本月幾倍」，再換算成人數；等級＝預測人數套門檻 （ A : 20 萬以上、B : 10 萬~20萬、C : 5 萬~10萬、D : 5 萬以下 ）'])}<h3>怎麼評分</h3>${ul(['人數：平均誤差 MAPE（越低越好），並用 95% 信賴區間看差距是否只是運氣','等級：Macro-F1（兼顧 A～D 四級，越高越好）','主模型只依「選模型期」（114/1～10）挑選，最後用從沒看過的近期 12 個月評分'])}`)
   +detail('ab_method','方法一覽（含英文原名、複雜度）',()=>AB['資料與切分'])
   +detail('ab_dict','資料字典與特徵定義',()=>(AB['資料字典']||'')+(AB['特徵定義']||''))
   +detail('ab_card','模型卡與評估方法',()=>(AB['模型卡']||'')+(AB['評估方法']||''))
   +detail('r_imp','模型主要參考哪些資訊（特徵重要性）',()=>`<section class="card"><h2>特徵重要性</h2>${importance()}</section>`)
   +detail('r_tree','決策樹是怎麼判斷的',()=>`<section class="card"><h2>決策樹</h2>${tree()}</section>`)
   +detail('ab_rep','重現步驟',()=>AB['重現步驟']||'');
  const a='<section class="card slide" id="s4">';h=h.replace(a,'<!--s3end-->'+a).replace(/<\/section><!--s3end-->/,dets+'</section>');
  const z='<section class="card"><p class="note">完整分析';return h.replace(z,lstmCard(9)+z)}

/* 補充驗證：LSTM（數字來自 LSTM補充實驗結果_plan8.xlsx） */
const LS={per:['選模型期（114/1～10）','疫情前歷史回測（106/5～109/1）','近期測試（114/11～115/10）'],
 mape:[['預測前一個月人數',10.94,10.04,8.44],['去年同月人數',8.60,8.10,8.23],['季節成長算法',8.01,5.93,6.54],['線性迴歸',7.57,5.91,6.01],['梯度提升（主模型）',7.43,5.63,6.18],['決策樹',8.00,5.97,6.56],['LSTM',8.05,6.31,5.29]],
 r2:[['預測前一個月人數',.887,.937,.935,-.005,-.009,-.001],['去年同月人數',.945,.968,.955,.326,.397,.069],['季節成長算法',.951,.981,.973,.479,.565,.251],['線性迴歸',.954,.980,.975,.524,.557,.346],['梯度提升（主模型）',.959,.982,.975,.543,.630,.307],['決策樹',.948,.978,.970,.462,.557,.300],['LSTM',.950,.973,.980,.533,.524,.557]],
 acc:[[88,93],[91.8,92.7],[93.3,89.2]]};
const LSROLL=[{"fold": "104/1～104/12", "ntr": 350, "m": 8.29, "f1": 0.912, "acc": 90.8}, {"fold": "105/1～105/12", "ntr": 470, "m": 6.91, "f1": 0.931, "acc": 91.7}, {"fold": "106/1～106/12", "ntr": 590, "m": 6.89, "f1": 0.889, "acc": 89.2}, {"fold": "107/1～107/12", "ntr": 710, "m": 6.22, "f1": 0.938, "acc": 95.0}, {"fold": "108/1～109/1", "ntr": 830, "m": 7.3, "f1": 0.867, "acc": 92.3}, {"fold": "114/1～114/12", "ntr": 1040, "m": 6.46, "f1": 0.88, "acc": 91.7}, {"fold": "115/1～115/10", "ntr": 1160, "m": 5.08, "f1": 0.933, "acc": 94.0}];
function lstmSupp(){const b=(v,col,lo)=>{const xs=(lo?LS.mape:LS.r2).map(r=>r[col]);const best=lo?Math.min(...xs):Math.max(...xs);return v==best?`<b>${v}</b>`:v};
  return `<h3>做法</h3>${ul(['一層 LSTM（64 個神經元），讀取前 13 個月的人數，預測下月是本月的幾倍','資料切分和本站完全相同；3 個亂數種子取平均，結果穩定','神經元數依「選模型期」挑選（16、32、64 中 64 最低）'])}
  <h3>平均誤差 MAPE（%，越低越好）</h3>${table(['方法',...LS.per],LS.mape.map(r=>[r[0]=='LSTM'?'<b>LSTM</b>':r[0],b(r[1],1,1).toString(),b(r[2],2,1).toString(),b(r[3],3,1).toString()].map((x,i)=>i?String(x).replace(/[\d.]+/,m=>(+m).toFixed(2))+'%':x)))}
  ${ul(['<b>選模型期</b>：LSTM 8.05%，高於梯度提升 7.43% → 依事先規則<b>不採用</b>','<b>疫情前歷史回測</b>：LSTM 6.31%，也高於梯度提升 5.63%','<b>近期測試</b>：LSTM 5.29% 最低；但這是看過測試成績才知道的，不能因此改選','等級答對率：選模型期 LSTM 88% vs 梯度提升 93%；近期 LSTM 93.3% vs 梯度提升 89.2%'])}
  <h3>R²（越接近 1 越好）</h3>${table(['方法','R² 人數：選模型期','疫情前','近期','R² 成長倍數：選模型期','疫情前','近期'],LS.r2.map(r=>[r[0]=='LSTM'?'<b>LSTM</b>':r[0],...[1,2,3,4,5,6].map(i=>b(r[i],i,0).toFixed?b(r[i],i,0).toFixed(3):b(r[i],i,0).replace(/[\d.-]+/,m=>(+m).toFixed(3)))]))}
  ${ul(['<b>R²（人數）</b>：每個方法都在 0.93 以上，因為航點規模差很多（香港約 20 萬、吉隆坡約 4 萬），光是「哪個航點」就解釋了大部分差異，所以分不出好壞','<b>R²（成長倍數）</b>：改看「下月 ÷ 本月」，排除規模差異，比較能分出好壞；預測前一個月約 0，代表它完全沒預測到增減','近期 LSTM 的 R²（成長倍數）0.557 最高；選模型期與疫情前則是梯度提升最高'])}
  <h3>逐年滾動驗證（7 段，每段只用之前的資料訓練）</h3>${(()=>{const R=X.roll;let lw=0,gw=0;const rows=R.map((f,i)=>{const l=LSROLL[i],v={M0:f.m.M0,ridge:f.m.ridge,gb:f.m.gb,L:l.m},mn=Math.min(...Object.values(v)),c=k=>v[k]==mn?`<b>${pct(v[k],2)}</b>`:pct(v[k],2);if(l.m<f.m.gb)lw++;else gw++;
   return [f.fold,l.ntr,c('M0'),c('ridge'),c('gb'),c('L'),l.m<f.m.gb?'LSTM':'梯度提升',f.c.gb.f1.toFixed(3),l.f1.toFixed(3)]});
  const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
  return table(['預測期間','LSTM 訓練筆數','預測前一個月','線性迴歸','梯度提升','LSTM','兩者誤差較低','梯度提升 F1','LSTM F1'],rows)
   +ul([`人數誤差：7 段中<b>梯度提升 ${gw} 段較低、LSTM ${lw} 段較低</b>；LSTM 只在最近兩段（114、115 年）贏`,`7 段平均誤差：梯度提升 ${pct(mean(R.map(f=>f.m.gb)),2)}、LSTM ${pct(mean(LSROLL.map(l=>l.m)),2)}、預測前一個月 ${pct(mean(R.map(f=>f.m.M0)),2)}；LSTM 每一段都比預測前一個月準`,'LSTM 的訓練筆數從 350 筆增加到 1,160 筆，資料越多表現越好；早期資料少時明顯不如梯度提升（推測：神經網路需要較多資料）','每段 3 個亂數種子取平均，種子之間差距多在 0.3 個百分點以內，結果穩定'])
   +`<p class="note">數字為平均誤差 MAPE，粗體為該段最低。LSTM 設定與上方相同（64 個神經元、讀前 13 個月），沒有依各段重新調參；LSTM 需要連續 13 個月的歷史，跨到疫情期的資料不能用來訓練，所以訓練筆數比主模型少。</p>`})()}
  <h3>近期各航點平均誤差</h3>${table(['航點','梯度提升（本站）','LSTM'],A.map(a=>[a,pct(LSTMR[a][0],1),LSTMR[a][1]<LSTMR[a][0]-0.1?`<b>${pct(LSTMR[a][1],1)}</b>`:pct(LSTMR[a][1],1)]))}
  <p class="note">粗體為 LSTM 明顯較低的航點：上海浦東、吉隆坡改善最多；馬尼拉、新加坡則變差。</p>
  <h3>結論</h3>${ul(['LSTM 在近期表現最好，但在選模型期與疫情前都不如梯度提升，依事先規則不採用','逐年滾動驗證也一樣：梯度提升 7 段中 5 段較好，LSTM 只在最近兩年較好','值得作為下一步：持續加入新月份，若 LSTM 在新的選模型期也較好，再考慮替換'])}`}

/* 總結論（LSTM 補充驗證之後） */
function finalCard(n){
  const regT=table(['方法','選模型期','疫情前歷史回測','近期測試','逐年滾動 7 段平均','7 段中最低的段數'],[
    ['<b>梯度提升（主模型）</b>','<b>7.43%</b>','<b>5.63%</b>','6.18%','<b>5.94%</b>','2'],
    ['線性迴歸','7.57%','5.91%','<b>6.01%</b>','6.01%','<b>4</b>'],
    ['季節成長算法','8.01%','5.93%','6.54%','6.15%','1'],
    ['決策樹','8.00%','5.97%','6.56%','6.31%','0'],
    ['去年同月人數','8.60%','8.10%','8.23%','9.82%','0'],
    ['預測前一個月人數','10.94%','10.04%','8.44%','10.04%','0'],
    ['LSTM（補充驗證）','8.05%','6.31%','<b>5.29%</b>','6.74%','和梯度提升比：2 段較低']]);
  const clsT=table(['方法','選模型期','疫情前歷史回測','近期測試','近期 A 級預測成功','逐年滾動 7 段平均 F1','7 段中最高的段數'],[
    ['<b>梯度提升預測後分級</b>','<b>93.0%／0.883</b>','<b>92.7%／0.916</b>','89.2%／0.873','67%（6/9）','<b>0.908</b>','<b>6</b>'],
    ['預測前一個月等級','86.0%／0.765','86.7%／0.827','88.3%／0.881','78%（7/9）','0.849','0'],
    ['去年同月等級','85.0%／0.717','88.5%／0.858','90.0%／0.889','67%（6/9）','0.818','1'],
    ['隨機森林分類','83.0%／0.802','81.2%／0.807','89.2%／<b>0.901</b>','<b>100%（9/9）</b>','0.779','0'],
    ['提升分類','90.0%／0.756','89.7%／0.874','85.8%／0.839','56%（5/9）','0.831','0'],
    ['LSTM（補充驗證）','88.0%／—','91.8%／—','<b>93.3%</b>／—','—','0.907','和梯度提升比：3 段較高']]);
  const body=()=>`<h3>一、使用的方法（共 9 種）</h3>${ul(['<b>人數預測模型</b>：梯度提升（主模型）、線性迴歸、決策樹；先預測人數，再依門檻換成 A～D 等級','<b>直接分類模型</b>：隨機森林分類、提升分類；直接預測下月等級','<b>深度學習驗證模型</b>：LSTM，用於最後驗證','<b>簡單基準</b>：預測前一個月人數、去年同月人數、季節成長算法；作為對照組'])}
   <h3>二、預測任務：平均誤差 MAPE（越低越好）</h3>${regT}
   ${ul(['<b>梯度提升</b>：4 個比較欄位中 3 個最低，整體最穩定；很多棵小決策樹逐步修正誤差，能抓到「航點 × 季節」的組合規律','<b>線性迴歸</b>：與梯度提升差距在 0.3 個百分點以內，近期與滾動驗證段數略勝；結構簡單、不易學過頭','<b>季節成長算法</b>：與梯度提升差異不顯著，代表出境人數的季節性很強','<b>LSTM</b>：近期誤差最低，但其他期間不如梯度提升','預測任務上，梯度提升與線性迴歸表現相當，梯度提升平均誤差略低'])}
   <h3>三、分類任務：答對率／Macro-F1（越高越好）</h3>${clsT}
   ${ul(['<b>梯度提升</b>：選模型期、疫情前與逐年滾動驗證都是最高，7 段中 6 段第一；分級由預測人數換算，人數穩定、分級也穩定','<b>隨機森林分類</b>：近期分數最高，A 級 9 筆全部預測成功，但其他期間較低，且 A 級樣本少','近期 12 個月各方法差距不顯著：等級很少跨級，梯度提升的預測失誤都卡在門檻邊','LSTM 只算了三個固定期間的答對率，Macro-F1 以「—」表示'])}
   <h3>四、LSTM 最後驗證</h3>${ul(['近期人數誤差最低（5.29%），但選模型期、疫情前不如梯度提升','逐年滾動驗證：梯度提升 7 段中 5 段誤差較低，平均 5.94% vs 6.74%；分級兩者相當','LSTM 資料越多表現越好，驗證結果支持以梯度提升作為主模型'])}
   <h3>五、最終選用：梯度提升</h3>${ul(['依事先規則選出，選模型期誤差最低','疫情前、近期、逐年滾動驗證都穩定，平均誤差最低','分類長期驗證分數最高','一個模型同時完成人數預測與等級分類，結果一致','接近門檻的航點標示＊，搭配預測人數與預測區間判斷'])}
   <h3>六、驗證參考模型（差距小，適合後續交叉檢查）</h3>${ul(['<b>線性迴歸</b>：準確度與梯度提升相當、簡單好解釋；兩者預測差很多時，代表該月可能有特殊狀況','<b>LSTM</b>：近期最好、資料越多越強，是未來最有潛力的候選模型','<b>隨機森林分類</b>：檢查 A 級等少數等級','<b>季節成長算法</b>：確認預測沒有偏離正常的季節規律'])}`;
  return `<section class="card slide" id="f9"><div class="shead">${n?`<span class="snum">${n}</span>`:''}<h2>總結論</h2></div>${ul(['<b>預測任務</b>：梯度提升與線性迴歸表現相當，梯度提升平均誤差略低（逐年滾動平均 5.94%）','<b>分類任務</b>：梯度提升長期最穩定，選模型期、疫情前、逐年滾動驗證都是最高','<b>LSTM 驗證</b>：近期最好，但整體不如梯度提升穩定，支持主模型的選擇','<b>最終選用梯度提升</b>：平均誤差較低，且能同時完成預測與分類兩項任務','<b>驗證參考</b>：線性迴歸、LSTM、隨機森林分類、季節成長算法'])}${detail('final','總結論細節（各模型數據與原因）',body)}</section>`+v6Card()}
const v6Card=()=>{const R=V6,A=R.schemes.abs.models,Rl=R.schemes.rel.models;return `<section class="card slide" id="f11"><div class="shead"><h2>評估修正：少數類別（A 級）</h2></div>${ul([`<b>問題</b>：近期 12 個月 A 級只有 7～9 筆，單段 ROC、PR 很不穩定，看起來像「嚴重偏離」`,`<b>併池</b>：7 段逐年滾動結果合併成 ${R.n} 筆、A 級 ${R.schemes.abs.count.A} 筆；梯度提升平均 AUC ${A.gb.macro.toFixed(3)}（95% 區間 ${ciT(A.gb.ci)}），7 段各自都在 ${Math.min(...A.gb.fold_macro).toFixed(3)} 以上`,`<b>A 級 PR 曲線</b>：梯度提升 PR-AUC ${A.gb.A_ap.toFixed(3)}（${ciT(A.gb.A_ap_ci)}）；A 級全部是香港，本身好分，先前的偏離是樣本太少的波動`,`<b>信賴區間</b>：梯度提升確實優於隨機森林分類、提升分類、預測前一個月與只看航點；與 LSTM 相當`,`<b>相對門檻</b>：改用前 12 個月四分位數切等級後，主模型答對 ${pct(Rl.gb.acc)}、預測前一個月 ${pct(Rl.M0.acc)}，分級價值變得明顯`,'<b>呈現方式</b>：正式結果改用併池 ROC，A 級以 PR 曲線為主要參考，逐段 ROC 移到附錄作為穩健性佐證','只用現有資料，模型與參數都沒有改；細節見「等級分類 → 分類能力評估」'])}</section>`};
const lstmCard=(n)=>`<section class="card slide" id="f8"><div class="shead">${n?`<span class="snum">${n}</span>`:''}<h2>補充驗證：LSTM 模型</h2></div>${ul(['另外試了深度學習的 LSTM 模型，作為驗證補充','近期誤差最低（5.29%），但選模型期與疫情前都不如梯度提升，因此不採用'])}${detail('lstm','LSTM 補充驗證結果（MAPE、R²、逐年滾動驗證、各航點比較）',lstmSupp)}</section>`;
/* 套用版本 */
if(V=='R'){PAGES={'10 分鐘報告版':presentR};tab='10 分鐘報告版';document.body.classList.add('one')}
else if('EFGH'.includes(V)){PAGES={'一頁式':V=='F'?()=>pageF(false):V=='H'?()=>pageF(true):V=='G'?pageG:pageE};tab='一頁式';document.body.classList.add('one')}
else{PAGES={'總覽與方法':page1,'分析與模型':page2,'常見問題':faqV};tab='總覽與方法'}
fill=function(d){const f=FAQV().flatMap(x=>x[1]).find(x=>x.id==d.dataset.q),c=d.querySelector('.chart');if(f&&c&&!c.innerHTML)c.innerHTML=f.fn()};
document.addEventListener('toggle',e=>{const d=e.target;if(!d.dataset)return;
  if(d.dataset.det){if(d.open){detOpen.add(d.dataset.det);if(d.children.length<2){const y=scrollY;render();scrollTo(0,y)}}else detOpen.delete(d.dataset.det)}
  else if(d.dataset.q){if(d.open){detOpen.add('q-'+d.dataset.q);detOpen.delete('c-'+d.dataset.q)}else{detOpen.delete('q-'+d.dataset.q);detOpen.add('c-'+d.dataset.q)}}},true);

render();
