// Azalea | issuer research client. No server-side searches or LLM calls.
'use strict';
if(location.pathname==='/reliance'&&!location.hash)
 history.replaceState(null,'','/#lang=en&year=2026&cik=861884&basis=pay&view=find&metric=margin&k=10&audit=1');
const $ = id => document.getElementById(id);
const packed = Boolean($("az-index"));
const host = 'https://www.sec.gov/Archives/edgar/data/';
const number = x => Number(x).toLocaleString('en-US');
const escapeHTML = x => String(x ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const h = escapeHTML;
const norm = x => String(x).toUpperCase().replace(/[^A-Z0-9\u3400-\u9fff]+/gu,'');
const one = (x,d=1) => x==null||!Number.isFinite(x)?'—':x.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
const P = x => x==null?'—':'P'+one(x,1);
const round = x => Math.round(x*10)/10;
const icons = {
  right:'<path d="M5 12h14m-6-6 6 6-6 6"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.8"/><path d="m16 16 5 5"/>',
  group:'<rect x="4" y="5" width="16" height="16" rx="2"/><path d="M9 3h6v4H9zM8 12h8M8 16h5"/>',
  compare:'<path d="M4 20V10h4v10zM10 20V4h4v16zM16 20v-7h4v7z"/>',
  cross:'<path d="m6 6 12 12M6 18 18 6"/>',
  plus:'<path d="M5 12h14M12 5v14"/>',check:'<path d="m4 13 5 5L20 6"/>',
  down:'<path d="m6 9 6 6 6-6"/>',calendar:'<rect x="3.5" y="5" width="17" height="16" rx="2"/><path d="M8 3v5m8-5v5M4 10h16M8 14h2m4 0h2m-8 3h2"/>',
  list:'<path d="M4 6h1m4 0h11M4 12h1m4 0h11M4 18h1m4 0h11"/>',
  file:'<path d="M5 3h9l5 5v13H5zM14 3v6h5M9 13h6M9 17h4"/>',
  method:'<path d="M3 4q6-1 9 2 3-3 9-2v15q-6-1-9 2-3-3-9-2zM12 6v14"/>',
  pin:'<path d="M6 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17l-6-4-6 4z"/>',
  remove:'<path d="M5 12h14"/>',swap:'<path d="M3 7h18v10H3zM9 7v10M15 7v10"/>',
  copy:'<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M15 5V3H4v13h1"/>',
  results:'<path d="M5 5v14h15M9 15v-4m5 4V5m5 10V9"/>',
  more:'<circle cx="5" cy="12" r="1.1"/><circle cx="12" cy="12" r="1.1"/><circle cx="19" cy="12" r="1.1"/>',
  help:'<circle cx="12" cy="12" r="9"/><path d="M9 9c0-4 6-4 6 0 0 2-3 2-3 5M12 17h.1"/>',
  globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  bars:'<path d="M4 5h10m-10 7h16m-16 7h7"/>',
  building:'<path d="M4 21V4h10v17M14 10h6v11M2 21h20M8 8h2m-2 4h2m-2 4h2"/>',
  sliders:'<path d="M3 7h5m4 0h9M3 17h9m4 0h5"/><circle cx="10" cy="7" r="2.2"/><circle cx="14" cy="17" r="2.2"/>'
};
function icon(id,size=18){
 return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">${icons[id]||''}</svg>`;
}
const mark=`<svg width="33" height="32" viewBox="0 0 33 32" aria-hidden="true"><path fill="#d3112b" d="M0 30V19h8v11zm11 0V11h8v19zm11 0V2h8v28z"/></svg>`;
const topicZH='云计算 网络安全 人工智能 机器人与自动化 半导体 软件 互联网服务 电商 视频游戏 虚拟现实 流媒体与传媒 社交媒体 数据基础设施 电信 网络设备 数字支付 金融科技 区块链 汽车 电动汽车 电池与材料 清洁能源 太阳能 风能 核能 氢能 电网 公共事业 水务 油气生产 油田服务 能源管道 炼油 金属与采矿 铜 钢铁 黄金开采 化工 基础材料 基础设施 工业 航空航天与国防 太空技术 运输 航空公司 航运 住宅建筑 建筑与工程 食品与饮料 农业 零售 餐饮 旅游与休闲 博彩 日常消费 非必需消费 生物技术 制药 基因组学 癌症治疗 医疗器械 医疗服务 数字医疗 健康与健身 生命科学 科技 医疗健康 供应链 创新 3D打印 量子计算 气候解决方案 废弃物处理 体育 林业'.split(' ');
const factorZH=['','主题用词','段落语义','风险与经营讨论','规模与披露篇幅','综合检索分','整体业务相似度','财务与行业','目标公司背景','业务与主题共同匹配'];
const partsZH=['业务描述','风险与经营讨论','行业代码','财务结构','经营规模','流通市值与员工数','神经网络调整'];
const companyZH={320193:'苹果',789019:'微软',1018724:'亚马逊',1652044:'谷歌',1326801:'脸书',1045810:'英伟达',1318605:'特斯拉',1065280:'奈飞',1713445:'红迪',2488:'超威半导体',51143:'国际商业机器'};
let S={lang:'en',year:2026,cik:1018724,basis:'whole',metric:'margin',k:10,view:'find',other:'pay',group:[],src:'custom',proof:false};
let U=null, C=[], F=null, I=-1, D=null, L=null, M=null, Audit=null;
let lastTicket=0,modalSession=0,pageFocus='',prevAction=null,combo=null,toastTimer,busy=false;
const t=(cn,en)=>S.lang==='zh'?cn:en;
const l=()=>S.lang==='zh';
const isTopic=(k=S.basis)=>U?.topics.some(x=>x.key===k);
const topicNo=k=>U.topics.findIndex(r=>r.key===k);
const groupKey=()=>S.year+'/'+S.cik;
const workbook=new Map(),memory=new Map();
const whole=['whole','pay','return','market','classic'];
const allNames=k=>{
  let main={
   whole:t('整体业务与规模','Business & size'),classic:t('经典筛选','Classic screen'),pay:t('薪酬对标','Pay peers'),return:t('资产回报','Return on assets'),
   market:t('股价联动','Stock co-movement'),sector:t('同一行业代码','Industry code'),
   custom:t('我的名单','My group'),prior:t('上次披露名单','Prior pay group'),estimate:t('模型估计','Model estimate'),
   history:t('历史对标公司','Past pay peers'),expand:t('补全名单','Find additions')
  };
  let x=U?topicNo(k):-1;
  if(k==='business_lookup')return t('最新业务同行','Latest business peers');
  return main[k]||(x<0?'':l()?topicZH[x]:U.topics[x].title);
};
const metricName=(key=S.metric)=>({margin:t('营业利润率','Operating margin'),roa:t('资产回报率','Return on assets'),rev:t('营业收入','Revenue')})[key];
const money=x=>{
 if(x==null)return '—';
 const sign=x<0?'−':'';let v=Math.abs(x);
 if(l())return sign+'$'+(v>=1e12?one(v/1e12,2)+'万亿':v>=1e8?one(v/1e8,v>=1e10?0:2)+'亿':one(v/1e4,0)+'万');
 return sign+'$'+(v>=1e12?one(v/1e12,2)+'T':v>=1e9?one(v/1e9,2)+'B':v>=1e6?one(v/1e6,1)+'M':number(Math.round(v)));
};
const val=(v,k=S.metric,d=2)=>v==null?'—':k==='rev'?money(v):one(v,d)+'%';
const clsShort=s=>s.length<2||/[a-z]/.test(s)||/^(IBM|HP|AT&T|GE|EPAM|WPP|AMD|AIG|HHH|AT&T INC)$/.test(s)?s:s.toLowerCase().replace(/(^|[ (./-])([a-z])/g,(_,a,b)=>a+b.toUpperCase()).replace(/\b(Llc|Plc|Usa|Lp|Ag|Cdw|Ibm|Eos|Epam|Nvidia|Dxc|Hp|At&T|Cisco Iot)\b/gi,k=>k.toUpperCase());
function company(j){
 let name=clsShort(C[j]?.name||'');
 return name.replace(/\/(?:De|Md|Ca|Nv|Ny|Ms|Pa|Fl)\/?$/i,'').replace(/\s+$/,'');
}
const shortName=j=>company(j).replace(/,?\s+(Inc\.?|Corporation|Corp\.?|Ltd\.?|Holdings?,? Inc\.?)$/i,'').trim();
const ticker=j=>C[j]?.ticker?.split(' ')[0]||'CIK '+C[j].cik;
function dateName(y=S.year){return t(y+' 年 3 月 31 日','Mar 31, '+y)}
function sec(u,label='10-K',term=''){
 if(!u)return '';
 let url=u.startsWith('https:')?u:host+u;
 if(!url.startsWith('https://www.sec.gov/Archives/')||url.includes('..'))return '';
 if(term)url+='#:~:text='+encodeURIComponent(term).replace(/-/g,'%2D');
 return `<a class="sec" rel="noopener noreferrer" target="_blank" href="${h(url)}">${h(label)}${icon('file',15)}</a>`;
}
function action(act,label,opt={}){
 const {v='',c='btn',ico='',tip='',disabled=false,selected=null,html=false}=opt;
 return `<button type="button" data-act="${act}" data-id="${h(v)}" class="${c}"${tip?' aria-label="'+h(tip)+'" title="'+h(tip)+'"':''}${selected!=null?' aria-pressed="'+selected+'"':''}${disabled?' disabled':''}>${ico?icon(ico):''}${html?label:h(label)}</button>`;
}
function notify(msg){
 clearTimeout(toastTimer);$('notice').textContent=msg;$('notice').hidden=false;
 toastTimer=setTimeout(()=>{$('notice').hidden=true},3500);
}
function recordStage(){
 let active=document.activeElement;
 if(active?.dataset?.act&&active.closest('#main,#top'))pageFocus=active.dataset.act+'|'+active.dataset.id;
}
function restoreStage(){
 if(!pageFocus)return;
 let btn=Array.from(document.querySelectorAll('#main button,#top button')).find(q=>q.dataset.act+'|'+q.dataset.id===pageFocus);
 if(btn)btn.focus({preventScroll:true});pageFocus='';
}
function loadError(msg=''){
 $('warn').innerHTML=`<div class="wrap line">${h(msg||t('未能读取这一组资料。请检查连接后重试。','Could not load this view. Check your connection and try again.'))} ${action('retry',t('重试','Retry'))} ${action('home',t('返回示例','Open example'),{c:'link'})}</div>`;$('warn').hidden=false;
}
function modal(title,content,opt={}){
 closePicker(false);
 const d=$('dialog');modalSession++;combo=null;
 if(!d.open){prevAction=document.activeElement}
 d.className=opt.className||'';
 $('panel').innerHTML=`<div class="modalhead"><h2 id="dialogTitle">${h(title)}</h2>${action('close','',{c:'ico',ico:'cross',tip:t('关闭','Close')})}</div><div id="modalBody">${content}</div>`;
 if(!d.open)d.showModal();
 d.scrollTop=0;
 if(opt.focus)$(opt.focus)?.focus({preventScroll:true});
 else $('panel').querySelector('button')?.focus({preventScroll:true});
 return modalSession;
}
function dismiss(){closePicker(false);modalSession++;combo=null;if($('dialog').open)$('dialog').close();if($('panel').querySelector('#look'))$('panel').replaceChildren()}
$('dialog').addEventListener('close',()=>{if(!$('dialog').open&&prevAction?.isConnected)prevAction.focus({preventScroll:true})});
$('dialog').addEventListener('click',e=>{if(e.target===$('dialog')){
 let b=$('dialog').getBoundingClientRect();
 if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)dismiss();
}});
async function loadAsset(path){
 // Include the response body in the deadline, since headers may arrive first.
 for(let attempt=0;attempt<2;attempt++){
   const ctrl=new AbortController();
   const timer=setTimeout(()=>ctrl.abort(),attempt?10500:6500);
   try {
     const resp=await fetch(path,{signal:ctrl.signal,credentials:'same-origin',cache:attempt?'reload':'default',referrerPolicy:'no-referrer'});
     if(!resp.ok)throw Error('Asset unavailable');
     const data=new Uint8Array(await resp.arrayBuffer());
     if(data[0]!==31||data[1]!==139)throw Error('Unexpected asset format');
     return data;
   }catch(e){if(attempt)throw e}
   finally{clearTimeout(timer)}
 }
}
async function bytes(url){
 let blob;
 const node=$('z-'+url);
 if(node||packed){
    if(!node)throw Error('Unknown local data block');
    const data=atob(node.textContent);let v=new Uint8Array(data.length);
    for(let i=0;i<v.length;i++)v[i]=data.charCodeAt(i);
    blob=new Blob([v]);
 }else{
    blob=new Blob([await loadAsset('./data/'+url+'.bin')]);
 }
 if(typeof DecompressionStream!=='function')throw Error('Browser update required');
 return await new Response(blob.stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
function block(y,k,bin=false){
 if(![2025,2026].includes(y)||!/^(?:[rabted]\d+|firms|audit|funds|screen|return|market|biz|why\d+)$/.test(k))throw Error('Unknown record');
 const url=y+'/'+k;
 if(memory.has(url))return memory.get(url);
 let pending=bytes(url).then(v=>bin?v:JSON.parse(new TextDecoder().decode(v))).catch(err=>{memory.delete(url);throw err});
 memory.set(url,pending);
 while(memory.size>112)memory.delete(memory.keys().next().value);
 return pending;
}
function median(a){
 const b=a.slice().sort((x,y)=>x-y),n=b.length;
 return n?(n%2?b[n>>1]:(b[n/2-1]+b[n/2])/2):null;
}
// Ranks are calculated on the unrounded dated observations. Zero denotes missing.
function stats(ids,metric=S.metric){
 const ix=['margin','roa','rev'].indexOf(metric);
 const anchor=C[I].r[ix];const rows=ids.filter(j=>j!==I&&C[j].r[ix]);
 const n=rows.length,below=rows.filter(j=>C[j].r[ix]<anchor).length,tied=rows.filter(j=>C[j].r[ix]===anchor).length;
 const md=n>=3?median(rows.map(j=>C[j][metric])):null;
 return {ids,rows,n,below,tied,p:n>=3&&anchor?100*(below+.5*tied)/n:null,md,gap:md!=null&&anchor?C[I][metric]-md:null};
}
function historySet(rec=F){return [...new Set(rec.past.flatMap(x=>x.ids))].sort((a,b)=>a-b)}
function prior(m=S.metric){return F.past.find(x=>stats(x.ids,m).n>=3)}
function sector(){
 let s=C[I].sic.slice(0,3);
 return C.map((c,i)=>c.sic.slice(0,3)===s&&i!==I?i:-1).filter(i=>i>=0);
}
function topicOrder(u,i,x,b){
 let n=u.n,view=new DataView(b);
 if(view.byteLength!==86*n)throw Error('Inconsistent topic');
 const take=(k,off)=>Array.from({length:k},(_,j)=>view.getUint16(off+2*(k*i+j),true));
 return {rank:take(20,0),ref:take(10,40*n),index:x,
  near:j=>view.getUint16(60*n+2*j,true)/10,
  semantic:j=>view.getUint16(62*n+2*j,true)/10,
  words:j=>view.getUint16(64*n+2*j,true)/10,
  tag:r=>view.getUint8(66*n+20*i+r)};
}
async function businessOrder(u,f,i){
 const b=await block(u.y,'biz',true);
 if(b.byteLength!==u.n*44)throw Error('Wrong business release');
 const view=new DataView(b,i*44,44),rank=[],named=new Set();
 if(view.getUint32(0,true)!==Number(u.companies[i].cik))throw Error('Mismatched business issuer');
 for(let k=0;k<20;k++){
    const bits=view.getUint16(4+2*k,true),idx=bits&32767;
    if(idx===i||idx>=u.n||rank.includes(idx))throw Error('Bad peer list');
    rank.push(idx);
    if(bits>=32768)named.add(idx);
 }
 return {rank,ref:f.ref.slice(0,20),named};
}
async function rankingEvidence(u,i,layer,j){
 const row=(await block(u.y,'why'+Math.floor(i/u.rows)))[i%u.rows];
 const k=layer.rank.indexOf(j),item=row?.[1]?.[k];
 if(row?.[0]!==Number(u.companies[i].cik)||item?.[0]!==j||(item.length===10)!==layer.named.has(j))throw Error('Evidence and ranking versions differ');
 return item;
}
function pastExcerpt(r){
 if(!r||r.length!==10)return '';
 const [date,acc,term,excerpt]=r.slice(5);
 const clean=excerpt.replace(/^…[^\s]+\s+/, '… ');
 const passage=clean.includes(term)?clean:excerpt;
 if(!/^\d{18}$/.test(acc)||date>S.year+'-03-31')return '';
 const p=passage.indexOf(term),a=acc.slice(0,10)+'-'+acc.slice(10,12)+'-'+acc.slice(12);
 if(p<0)return '';
 const link=C[I].cik+'/'+acc+'/'+a+'-index.htm';
 return '<section class="bizQuote"><div class="line"><strong>'+h(ticker(I))+' · '+h(date)+'</strong>'+sec(link,t('历史年报','SEC filing'))+'</div><blockquote>'+h(passage.slice(0,p))+'<mark>'+h(term)+'</mark>'+h(passage.slice(p+term.length))+'</blockquote><small>'+t('由名称匹配提取。请结合原文确认业务关系。','Matched by name in a competition passage. Check the context in the filing.')+'</small></section>';
}
function rankChanges(r,pos){
 if(!r)return '';
 const labels=[t('学习模型','LightGBM'),t('语义向量','BGE semantic term'),t('行业加分','Industry bonus'),t('基础规模扣分','Base size penalty')];
 return '<div class="bizImpact"><strong>'+t('单独移除这一项之后','Rank with one term removed')+'</strong>'+labels.map((name,k)=>{
  const actual=pos+1,alt=r[k+1],d=alt-actual;
  return '<div class="bizShift"><span>'+name+'</span><span>#'+actual+' → <b>#'+alt+'</b></span><small class="'+(d>0?'lower':d<0?'higher':'flat')+'">'+(d>0?'↓ '+d:d<0?'↑ '+(-d):t('不变','Same'))+'</small></div>';
 }).join('')+'<small>'+t('保持候选、分组和额外规模约束不变。每次只去掉最终分数的一项，其他项仍可能使用相关信息。','Same candidates, allocation and additional size constraint. Removing one final score term leaves related information in the other terms.')+'</small></div>';
}

function businessChart(r){
 if(!r)return '';
 const ranks=r[r.length-1],n=U.n-1;
 const terms=[t('业务用词','Filing words'),t('产品描述','Product terms'),t('语义相似','Semantics')];
 if(!Array.isArray(ranks)||ranks.length!==3)return '';
 const body=ranks.map((p,i)=>{
   const share=100*(n-p+1)/n;
   return '<div class="signalRow"><span>'+terms[i]+'</span><div><i style="width:'+share.toFixed(1)+'%"></i></div><strong>#'+number(p)+'</strong></div>';
 }).join('');
 return '<div class="bizSignals"><div class="line"><strong>'+t('三种业务匹配','Business similarity')+'</strong><small>'+t('候选共 '+number(n)+' 家',number(n)+' candidates')+'</small></div>'+body+'<small>'+t('每项单独排名，条越长代表名次越靠前。','Each bar shows a separate ranking. Longer bars indicate a closer match.')+'</small></div>';
}
function businessText(r,j,doc1,doc2,named){
 const words=doc1.terms.filter(x=>doc2.terms.includes(x)&&!weak.has(x)&&x.length>2).slice(0,3);
 if(named)return t(ticker(I)+' 的历史年报在竞争相关段落提到了 '+ticker(j),ticker(I)+' mentioned '+ticker(j)+' in a competition passage');
 if(words.length)return t('共同业务词 · ','Shared terms · ')+words.join(' · ');
 const tie=C[I].sic.slice(0,3)===C[j].sic.slice(0,3);
 if(tie)return t('同一行业组 · SIC ','Same industry group · SIC ')+C[I].sic.slice(0,3);
 if(r){
   const ranks=r[r.length-1],i=ranks.indexOf(Math.min(...ranks));
   return [t('年报用词','Filing language'),t('产品描述','Product descriptions'),t('业务语义','Business meaning')][i]+t('相似度排名第 ',' similarity ranks #')+number(ranks[i])+t(' 位','');
 }
 return t('年报业务与公司规模','Business descriptions and company size');
}


async function rankFor(u,f,i,basis){
 if(basis==='pay')return {rank:f.rank,ref:f.ref};
 if(basis==='whole')return businessOrder(u,f,i);
 if(basis==='classic')return {rank:f.ref,ref:f.rank};
 if(basis==='market'||basis==='return'){
   if(basis==='market'&&u.y!==2025)return null;
   let other=(await block(u.y,basis))[i];
   return other||null;
 }
 const x=u.topics.findIndex(t=>t.key===basis);
 return x<0?null:topicOrder(u,i,x,await block(u.y,'t'+x,true));
}
async function addOrder(u,f,i,ids){
 if(!ids.length)return null;
 const {n,block:step,y}=u;
 const sorted=[...ids].sort((a,b)=>a-b);
 async function line(k,id){
   let slice=await block(y,k+Math.floor(id/step),true);
   let base=(id%step)*2*n;
   if(base+n*2>slice.byteLength)throw Error('Bad set row');
   let view=new DataView(slice,base,n*2);
   return j=>view.getInt16(j*2,true);
 }
 const [head,...rows]=await Promise.all([line('a',i),...sorted.map(j=>line('b',j))]);
 const banned=new Set([i,...sorted]);const values=new Int32Array(n);
 for(let j=0;j<n;j++){
  let sum=head(j)*sorted.length;
  for(const row of rows)sum+=row(j);
  values[j]=sum;
 }
 const rank=Array.from({length:n},(_,j)=>j).filter(j=>!banned.has(j)).sort((a,b)=>values[b]-values[a]||a-b).slice(0,20);
 const ref=f.rank.filter(j=>!banned.has(j));
 const explain=j=>{
    let best=0;for(let k=1;k<rows.length;k++)if(rows[k](j)>rows[best](j))best=k;
    const focal=head(j)/256,total=values[j]/(256*sorted.length);
    return {near:sorted[best],focal,total,context:total-focal,share:rows[best](j)/(256*sorted.length)};
 };
 return {rank,ref,explain};
}

// Views are keyed by issuer and date. Later data never enter the ranking path.
function parseLocation(){
 const v=new URLSearchParams(location.hash.slice(1));
 const changes={};
 for(const k of ['year','cik','k'])if(v.has(k))changes[k]=Number(v.get(k));
 for(const k of ['basis','metric','view','other','lang','src'])if(v.has(k))changes[k]=v.get(k);
 if(v.has('group'))changes.memberCIKs=v.get('group').split(',').slice(0,100).map(Number);
 if(v.has('audit'))changes.proof=v.get('audit')==='1';
 return changes;
}
function makeHash(){
 const v=new URLSearchParams();
 for(const k of ['lang','year','cik','basis','view','k','metric','other','src'])v.set(k,S[k]);
 if(S.src==='custom'&&S.group.length)v.set('group',S.group.map(j=>C[j].cik).join(','));
 if(S.proof)v.set('audit','1');
 return '#'+v.toString();
}
const presets={
  apple:{cik:320193,basis:'cloud',other:'software'},
  rs:{cik:861884,basis:'pay',other:'prior',src:'prior'},
  reddit:{cik:1713445,basis:'pay',other:'custom',src:'history',view:'expand'},
  epam:{cik:1352010,basis:'pay',other:'custom',src:'history',view:'expand'},
  amzn:{cik:1018724,basis:'cloud',other:'ecommerce'}
};
const startPreset=p=>{
 const selected=presets[p]||presets.apple;
 const saved=workbook.get('2026/'+selected.cik);
 const restore=saved&&p!=='reddit'&&p!=='epam'?{group:saved.group,src:saved.src}:{};
 return visit({year:2026,metric:'margin',view:'find',k:10,group:[],src:'custom',proof:false,...selected,...restore},{jump:true,reset:true});
};
let recover;
let pendingTimer;
function pendingCompany(s){
 clearPending();
 const target=Scope.byId(s.cik);
 const alias=target?.tickers?.[0]||target?.name||'';
 const msg=s.view==='compare'?t('正在比较同行组','Comparing peer groups'):
   s.cik!==S.cik||s.year!==S.year||s.basis!==S.basis?t('正在查找同行','Finding peers'):
   t('正在更新对标结果','Updating benchmark');
 const label=alias?msg+' · '+alias:msg;
 $('wait').setAttribute('aria-label',label);
 pendingTimer=setTimeout(()=>{
   const note=document.createElement('div');
   note.id='requestStatus';note.setAttribute('role','status');
   note.textContent=label+'…';
   document.body.append(note);
   $('main').classList.add('changing');
 },150);
}
function clearPending(){
 clearTimeout(pendingTimer);
 $('requestStatus')?.remove();$('main').classList.remove('changing');
}
function showUpdate(){
 $('main').firstElementChild?.classList.add('freshResults');
}
function cancelUnfinished(){
 if(!busy)return;
 ++lastTicket;busy=false;recover=null;
 $('wait').hidden=true;$('main').setAttribute('aria-busy','false');clearPending();
}
async function visit(change={},opts={}){
 const ticket=++lastTicket;
 recordStage();dismiss();$('warn').hidden=true;busy=true;$('wait').hidden=false;
 $('main').setAttribute('aria-busy','true');
 const s={...S,...change,reader:''};
 const refreshing=!!$('companyField')&&(Scope.active()||['cik','year','basis','other','metric','view','k'].some(k=>s[k]!==S[k]));
 if(refreshing)pendingCompany(s);else clearPending();
 recover=()=>visit(change,opts);
 try{
   s.year=[2025,2026].includes(s.year)?s.year:2026;
   s.lang=['zh','en'].includes(s.lang)?s.lang:'zh';
   s.k=[5,10,20].includes(s.k)?s.k:10;
   s.metric=['margin','roa','rev'].includes(s.metric)?s.metric:'margin';
   s.view=['find','edit','expand','compare'].includes(s.view)?s.view:'find';
   const u=await block(s.year,'firms');
   if(ticket!==lastTicket)return;
   if(u.y!==s.year||u.v!=='1.0'||u.topics.length!==topicZH.length||u.n!==u.companies.length)throw Error('Inconsistent data');
   let cs=u.companies;
   // Avoid double rounding the three-decimal summary for the two-decimal display.
   for(const c of cs)if(c.margin!=null&&c.op!=null&&c.rev>0){
      const exact=100*c.op/c.rev;
      if(Math.abs(c.margin-exact)<0.000501)c.margin=exact;
   }

   let ix=cs.findIndex(r=>r.cik===s.cik);
   let msg='';
   if(ix<0){
      if(U){loadError(t('这个日期没有该公司的可用年报，保留了原来的选择。','The company is not in that snapshot. Your selection is unchanged.'));return}
      ix=cs.findIndex(r=>r.cik===320193);s.cik=cs[ix].cik;
      msg=t('链接中的公司不在资料范围内，已加载 Apple 示例。','Company unavailable. Showing the Apple example.');
   }
   const valid=k=>whole.includes(k)||u.topics.some(v=>v.key===k);
   if(!valid(s.basis))s.basis='whole';
   if(!valid(s.other)&&!['prior','custom','sector'].includes(s.other))s.other='sector';
   const row=(await block(s.year,'r'+Math.floor(ix/u.rows)))[ix%u.rows];
   if(ticket!==lastTicket)return;
   if(!row||row.i!==ix)throw Error('Inconsistent ranking');
   const changed=Scope.active()||!U||s.year!==S.year||s.cik!==S.cik;
   if(changed&&!opts.reset&&(U||Scope.active())&&!('group' in change)&&!change.memberCIKs&&!('src' in change)){
     let b=workbook.get(s.year+'/'+s.cik);
     s.src=b?.src||'custom';s.group=b?.group||[];
   }
   if(changed||s.basis!==S.basis||s.view!==S.view)s.proof=change.proof===true;
   if(opts.restore&&change.src==='custom'&&!change.memberCIKs)s.group=[];
   if(change.memberCIKs)s.group=change.memberCIKs.map(k=>cs.findIndex(c=>c.cik===k));
   delete s.memberCIKs;
   if(!['history','prior','custom','received','model'].includes(s.src))s.src='custom';
   if(s.src==='history')s.group=historySet(row);
   if(s.src==='prior')s.group=(row.past.find(x=>x.ids.filter(j=>cs[j].margin!=null).length>=3)||row.past[0])?.ids||[];
   if(s.src==='received')s.group=row.incoming.map(v=>v[0]);
   if(s.src==='model')s.group=row.rank.slice(0,10);
   s.group=[...new Set(s.group)].filter(j=>j>=0&&j!==ix&&j<u.n&&Number.isInteger(j)).slice(0,100);
   if(s.view==='expand'&&!s.group.length)s.view='edit';
   if(s.view==='expand')s.basis='pay';
   if(s.view==='edit')s.proof=false;
   if(s.view==='compare'&&s.other===s.basis)s.other='sector';
   if(s.other==='prior'&&!row.past.some(z=>z.ids.length))s.other='sector';
   if(s.other==='custom'&&!s.group.length)s.other='sector';
   const [base,other,extension]=await Promise.all([
      rankFor(u,row,ix,s.basis),
      s.view==='compare'&&valid(s.other)?rankFor(u,row,ix,s.other):null,
      s.view==='expand'?addOrder(u,row,ix,s.group):null
   ]);
   if(ticket!==lastTicket)return;
   if(!base){
      if(U&&change.basis==='market'){
        loadError(t('股价联动仅覆盖 2025 年部分公司。请保留当前选择或更换公司。','Stock co-movement covers a subset of companies in 2025. Your view is unchanged.'));return;
      }
      s.basis='whole';msg=t('这里没有股价联动数据，已切换为整体业务与规模。','No market coverage here. Showing business and size.');
   }
   if(s.view==='compare'&&valid(s.other)&&!other){s.other='sector';msg=t('对比组不可用，改用同一行业。','Using the industry group because the comparison is unavailable.')}
   let main=base||await rankFor(u,row,ix,s.basis);
   const topic=u.topics.findIndex(x=>x.key===s.basis);
   let post=null;
   if(s.proof&&['find','expand'].includes(s.view)){
     if(topic>=0){
       const matches=(await block(s.year,'funds'))[topic].filter(x=>x.ids.includes(ix));
       post={funds:matches,ids:[...new Set(matches.flatMap(x=>x.ids))].filter(j=>j!==ix)};
     }else if(s.basis==='pay'){
       const raw=(await block(s.year,'audit'))[ix];
       post=raw?{...raw,ids:raw.ids||[]}:{ids:[]};
     }else s.proof=false;
   }else s.proof=false;
   if(ticket!==lastTicket)return;
   const commitNav=!opts.restore&&(opts.route||Scope.active()||!!U&&(S.cik!==s.cik||S.year!==s.year));
   Scope.leave();
   S=s;C=cs;I=ix;F=row;U=u;D=main;L=extension;M=other;Audit=post;
   workbook.set(groupKey(),{group:S.group.slice(),src:S.src});
   if(!['find','compare'].includes(S.view))Audit=S.view==='expand'?post:null;
   document.documentElement.lang=l()?'zh-Hans':'en';
   document.title='Azalea · '+shortName(I)+' · '+allNames(S.basis);
   commitHash(makeHash(),commitNav);
   render();
   if(refreshing)showUpdate();
   if(opts.jump){window.scrollTo({top:0,behavior:'instant'});focusInput(opts.focus||'company')}else restoreStage();
   $('live').textContent=shortName(I)+', '+allNames(S.basis)+', '+dateName();
   if(opts.msg||msg)notify(msg||opts.msg);
 }catch(err){
   if(ticket===lastTicket){
      console.warn('View not loaded',err);
      loadError(err.message==='Browser update required'?t('请使用较新版本的 Safari、Chrome 或 Edge。','Please use a recent version of Safari, Chrome or Edge.'):'');
   }
 }finally{
   if(ticket===lastTicket){clearPending();busy=false;recover=$('warn').hidden?null:recover;$('wait').hidden=true;$('main').setAttribute('aria-busy','false')}
 }
}
function activeList(){return S.view==='expand'?L.rank.slice(0,S.k):S.view==='edit'?S.group:D.rank.slice(0,S.k)}
function compareList(){
 if(S.other==='sector')return sector();
 if(S.other==='custom')return S.group;
 if(S.other==='prior')return (prior()||F.past[0])?.ids||[];
 return M.rank.slice(0,S.k);
}
const matchId=j=>S.proof&&Audit?.ids?.includes(j);
const newId=j=>S.proof&&Audit?.explicit?.ids?.includes(j);
const stage=()=>S.view==='expand'?'edit':S.view;
const labelStage=k=>({find:t('找同行','Find peers'),edit:t('我的名单','My group'),compare:t('比较表现','Compare')})[k];
function header(){
 const nav=['find','edit','compare'].map((k,u)=>action('stage',labelStage(k)+(k==='edit'&&S.group.length?' · '+S.group.length:''),{v:k,c:'navitem',ico:['search','group','compare'][u],selected:stage()===k,disabled:!!S.reader&&k!=='find'&&!Scope.studyYear(),tip:S.reader&&k!=='find'&&!Scope.studyYear()?t('仅当有历史财务排名时可用','Requires historical financial data'):''})).join('');
 $('top').innerHTML=`<div class="wrap headbar">
 ${action('home',mark+'<span>Azalea</span>',{html:true,c:'brand',tip:t('Azalea 首页','Azalea home')})}
 <nav aria-label="${t('功能','Workspace')}">${nav}</nav>
 <div class="headtools">
 ${action('results',t('评估结果','Results'),{c:'headBtn',ico:'results'})}
 ${action('language',t('EN','中文'),{c:'headBtn langBtn',tip:t('Switch to English','切换为中文')})}
 ${action('help','',{ico:'help',c:'headBtn',tip:t('怎么用','How to use')})}
 </div></div>`;
 $('skip').textContent=t('跳到结果','Skip to results');
}
function selector(kind,label,content,ico){
 return `<button class="selector" data-act="${kind}" aria-haspopup="${['company','choose'].includes(kind)?'listbox':'dialog'}" ${['company','choose'].includes(kind)?'aria-expanded="false"':''}><span class="inputicon">${icon(ico,22)}</span><span class="field"><span>${h(label)}</span><strong>${h(content)}</strong></span>${icon('down')}</button>`;
}
function topFields(){
 let cm=S.view==='edit'||S.view==='expand';
 let companyTitle=S.reader?Scope.title():company(I);
 if(S.cik===1018724)companyTitle='Amazon.com, Inc.';
 let companyCode=S.reader?Scope.ticker():C[I].ticker?ticker(I):'';
 let companyLabel=t('目标公司','Company')+(companyCode?' · '+companyCode:'');
 let second=S.reader?Scope.second():cm?selector('groupType',t('现有同行','Current group'),sourceLabel()+'  ·  '+S.group.length,'group'):selector('choose',t('按什么找同行','Comparison basis'),allNames(S.basis),'sliders');
 const selectedName=(S.reader?companyTitle:shortName(I)).replace(/,?\s+(?:Inc\.?|Corporation|Corp\.?|Ltd\.?)$/i,'').trim()||companyTitle;
 let desc=t('同行对标','Peer Benchmarking');
 if(S.reader&&(S.reader==='gap'||!Scope.byId(S.cik)?.peerCount))desc=t(selectedName+' 的数据覆盖情况',selectedName+' · Coverage');
 if(S.view==='compare')desc=t('同行组对比','Compare peer groups');
 if(S.view==='expand')desc=t('哪些公司值得补进薪酬对标名单？','Which pay peers could you add?');
 if(S.view==='edit')desc=t('添加或移除公司，查看对标结果的变化。','Change the companies to see how the benchmark moves.');
 return `<section class="pickers" aria-label="${t('设置条件','Choose inputs')}">
 <div class="line prompt"><h1 data-current="${S.cik}">${h(desc)}</h1>${dateTabs()}</div>
 <div class="fields"><div class="anchorControl" id="companyField">${selector('company',companyLabel,companyTitle,'search')}</div><div class="anchorControl" id="basisField">${second}</div></div>
 ${!cm&&S.view!=='compare'?`<details class="demoList"><summary>${t('查看示例','See examples')}</summary><div class="examples">${[['apple',t('苹果 · 云计算','Apple · Cloud')],['circle',t('Circle · 业务同行','Circle · Business')],['rs',t('Reliance · 薪酬对标','Reliance · Pay')],['reddit',t('Reddit · 补全名单','Reddit · Additions')]].map(([key,label])=>key==='circle'?action('businessExample',label,{v:1876042,c:'example',selected:S.reader==='latest'&&S.cik===1876042}):action('preset',label,{v:key,c:'example',selected:!S.reader&&presets[key].cik===S.cik&&presets[key].basis===S.basis})).join('')}</div></details>`:''}
 </section>`;
}
function metricSelect(){
 return `<label class="selectlabel"><select aria-label="${t('对比指标','Financial measure')}" id="metric">${['margin','roa','rev'].map(k=>`<option value="${k}"${S.metric===k?' selected':''}>${metricName(k)}</option>`).join('')}</select>${icon('down',16)}</label>`;
}
function sourceLabel(){
 return ({custom:t('自选名单','My picks'),history:t('历年披露并集','All past pay peers'),prior:t('最近可用名单','Latest usable set'),received:t('曾选过本公司的企业','Firms that named us'),model:t('薪酬推荐前十家','Top ten pay peers')})[S.src];
}
function resultText(a,j=I){
 if(!C[j].r[['margin','roa','rev'].indexOf(S.metric)])return t('该公司的这个指标暂缺。','This measure is unavailable for the company.');
 if(a.n<3)return t('至少需要三家同行有可比数据。','At least three peers must report this measure.');
 if(a.tied)return t('高于 '+a.below+' 家，持平 '+a.tied+' 家，共 '+a.n+' 家有数据。','Above '+a.below+' and tied with '+a.tied+' of '+a.n+' reporting peers.');
 return t('高于 '+a.n+' 家同行中的 '+a.below+' 家','Above '+a.below+' of '+a.n+' peers');
}
function delta(v,k=S.metric){
 if(v==null)return '—';
 if(!v)return k==='rev'?money(0):t('0 个百分点','0 pp');
 return (v>0?'+':'−')+(k==='rev'?money(Math.abs(v)):one(Math.abs(v),2)+t(' 个百分点',' pp'));
}
function metricScale(ids){
 const vals=[I,...ids].map(j=>C[j][S.metric]).filter(Number.isFinite);
 const lo=Math.min(0,...vals),hi=Math.max(0,...vals);
 return {lo,hi,pos:v=>100*(v-lo)/(hi-lo||1)};
}
function metricLine(data,which='a',scale=metricScale(data.rows)){
 const a=data.rows.filter(j=>C[j][S.metric]!=null),v=j=>C[j][S.metric],target=v(I);
 if(target==null||a.length<3)return '';
 const rank=['margin','roa','rev'].indexOf(S.metric);
 const cells=[I,...a].sort((x,y)=>C[x].r[rank]-C[y].r[rank]||x-y);
 const {lo,hi,pos}=scale;
 const near=a.reduce((x,y)=>Math.abs(v(x)-target)<=Math.abs(v(y)-target)?x:y);
 const read=(j)=>h(ticker(j))+' · '+val(v(j));
 const intro=t('指标最接近','Closest value')+'  '+read(near);
 const axis=v=>S.metric==='rev'?money(v):one(v,2)+'%';
 return `<div class="distribution ${cells.length>11?'dense':''} ${cells.length>21?'many':''}" role="group" aria-label="${h(metricName()+' · '+resultText(data))}">
 <div class="chartKey"><span>${t('同行中位数','Peer median')} ${S.view==='compare'?val(data.md):''}</span><span class="readout" data-rest="${intro}">${intro}</span></div>
 <div class="plot" style="--zero:${pos(0)}%;--med:${pos(data.md)}%">
 <span class="axis axisMax">${axis(hi)}</span>${lo!==hi?`<span class="axis axisMin">${axis(lo)}</span>`:''}
 <div class="cols">${cells.map((j,n)=>{
 const x=v(j),name=ticker(j),focus=j===I;
 const label=company(j)+' · '+val(x);
 return `<button class="dot ${j===near?"nearest":""} ${focus?'focal':''} ${n===0||n===cells.length-1?'end':''}" data-act="${which==='b'?'detailB':'detail'}" data-id="${j}" data-read="${read(j)}" aria-label="${h(label)}"><i class="${x<0?'negative':''}" style="bottom:${pos(Math.min(x,0))}%;height:${Math.abs(pos(x)-pos(0))}%"></i><span>${h(name)}</span></button>`
 }).join('')}</div></div></div>`;
}
function cellBar(v,scale){
 if(v==null||scale.lo===scale.hi)return '';
 const x=scale.pos(v),z=scale.pos(0),f=C[I][S.metric];
 return `<span aria-hidden="true" class="meter" style="--base:${z}%"><i class="${x<z?'negative':''}" style="left:${Math.min(x,z)}%;width:${Math.abs(x-z)}%"></i>${f==null?'':`<b style="left:${scale.pos(f)}%"></b>`}</span>`;
}
function lightPeer(btn,on){
 const j=btn.dataset.id??btn.dataset.j;
 const dist=btn.closest('.distribution')||document.querySelector('#summary .distribution');
 if(!dist||j==null)return;
 if(dist.closest('.cases')){
   for(const chart of document.querySelectorAll('.cases .distribution')){
     const peer=chart.querySelector('.dot[data-id="'+j+'"]');
     const label=chart.querySelector('.readout');
     label.textContent=on?(peer?peer.dataset.read:t('该组无此数据','Not in this chart')):label.dataset.rest;
     peer?.classList.toggle('lit',on);
   }
   return;
 }
 const bar=dist.querySelector('.dot[data-id="'+j+'"]');
 if(!bar)return;
 const read=dist.querySelector('.readout');
 read.textContent=on?bar.dataset.read:read.dataset.rest;
 bar.classList.toggle('lit',on);
 document.querySelector('#peers tr[data-j="'+j+'"]')?.classList.toggle('lit',on);
}
for(const ev of ['pointerover','pointerout','focusin','focusout']){
 document.addEventListener(ev,e=>{
   if(e.pointerType==='touch')return;
   const item=e.target.closest?.('.distribution .dot,#peers tr[data-j]');
   if(item&&!item.contains(e.relatedTarget))lightPeer(item,ev==='pointerover'||ev==='focusin');
 });
}
function rankBridge(a,b,d){
 if(d==null)return '';
 const rows=[[a,S.basis,'A'],[b,S.other,'B']];
 return `<section class="rankBridge"><div class="bridgeTitle"><strong>${h(ticker(I))} · ${t('组内百分位','Percentile rank')}</strong><b>A → B &nbsp; ${d===0?t('持平','Unchanged'):(d>0?'+':'−')+one(Math.abs(d),Number.isInteger(d)?0:1)+t(' 个百分位',' percentile points')}</b></div>
 ${rows.map(([stat,key,k])=>`<div class="trackRow"><span class="trackName"><b>${k}</b>${h(allNames(key))}</span><div class="track"><i style="width:${stat.p}%"></i></div><strong>${P(stat.p)}</strong></div>`).join('')}
 <div class="trackRow ticks"><div></div><div><span>0</span><span>25</span><span>50</span><span>75</span><span>100</span></div></div></section>`;
}
function summary(ids){
 const a=stats(ids);
 return `<section class="card summary ${a.p==null?'noPlot':''}" id="summary">
 <div class="line focusrow"><div class="line"><span class="eyetag">${h(ticker(I))}</span>${metricSelect()}</div>
 ${action('metricInfo',t('怎么算的','How it works'),{c:'link calc',ico:'help'})}</div>
 <div class="summarygrid">
 <div class="answer"><div class="figure" id="metricNumber">${val(C[I][S.metric])}</div><strong id="headline">${resultText(a)}</strong></div>
 <div class="barslot">${metricLine(a)}</div>
 <div class="pair"><div><span>${t('同行中位数','Peer median')}</span><b id="groupMedian">${val(a.md)}</b></div><div><span>${t('差值','Gap')}</span><b class="${a.gap<0?'rust':'teal'}" id="groupGap">${delta(a.gap)}</b></div></div>
 </div>
 <div class="line subline">
 <small>${S.view==='find'&&isTopic()?t('指标取自整家公司，未拆分单项业务','Figures cover the whole company.'):S.view==='expand'?t('按现有名单计算，未加入下方建议','Based on your current group, before additions.'):t('公司整体','Company-wide')}${a.n!==ids.length?' · '+t('仅 '+a.n+'/'+ids.length+' 家数据可用',a.n+' of '+ids.length+' peers report'):''}</small>
 ${S.view==='find'?action('compareNow',t('换一组比较','Compare groups'),{c:'link',ico:'compare'}):action('editList',t('管理名单','Manage group'),{c:'link',ico:'group'})}
 </div></section>`;
}
// Score explanations are independent of the later-disclosure check.
function positiveParts(j){
 const n=F.rank.indexOf(j);
 if(n<0||n>=20)return [];
 return F.parts.slice(n*7,n*7+7).map((v,k)=>({n:l()?partsZH[k]:U.pieces[k],v:v/100})).sort((a,b)=>b.v-a.v);
}
function drivers(j,list=D){
 let pos=list.rank.indexOf(j);
 if(pos<0||list.index==null)return [];
 let a=list.tag(pos);return [a>>4,a&15].filter(Boolean).map(n=>l()?factorZH[n]:U.drivers[n]);
}
function ratio(j,k='rev'){
 if(C[j][k]==null||!C[I][k])return '';
 const r=C[j][k]/C[I][k];
 return r<.01?'<0.01×':one(r,2)+'×';
}
function hint(j,expanded=false){
 const shared=C[I].terms.filter(x=>C[j].terms.includes(x)).slice(0,3);
 const words=shared.length?shared.join(' · '):'';
 if(expanded&&L?.rank.includes(j)){
   let b=L.ref.indexOf(j);
   let x=L.explain(j);
   return [t('组内贡献最高 ','Top contributor · ')+ticker(x.near),b<0?t('单公司排序未进前 100','Outside top 100 without group'):t('仅看目标公司时排第 '+(b+1),'Issuer alone #'+(b+1))];
 }
 if(S.view==='edit')return [F.past.some(r=>r.ids.includes(j))?t('在早期薪酬名单中','Previously named'):t('当前名单成员','Included in this group'),t('移除后 ','If removed · ')+P(stats(S.group.filter(k=>j!==k)).p)];
 if(isTopic()){
   const ds=drivers(j);
   const tier=D.semantic(j);
   // Report a topic search fact separately from the leading learned signal.
   const cue=tier>=50?t('业务段落相似度超过约 ','Passage ranks above ~')+one(Math.min(99.9,tier),1)+t('% 的公司','% of firms'):t('业务段落相似度偏低','Low passage relevance');
   return [cue,ds[0]?t('主要加分项 · ','Top signal · ')+ds[0]:t('综合匹配','Combined match')];
 }
 if(S.basis==='pay'){
   const top=positiveParts(j).filter(x=>x.v>0);
   return [top[0]?.n||t('综合匹配','Combined match'),top[0]?.n===(l()?partsZH[4]:U.pieces[4])?t('营收比 ','Sales ratio ')+ratio(j):top[1]?.n||words];
 }
 if(S.basis==='whole'&&D.named?.has(j))return [t('竞争段落中有名称匹配','Name in competition passage'),words||t('营收比 ','Sales ratio ')+ratio(j)];
 if(S.basis==='return')return [t('资产回报可比组','Asset return peer'),t('资产比 ','Assets ')+ratio(j,'assets')];
 if(S.basis==='market')return [t('股价联动模型','Co-movement model'),t('2025 年 3 月','March 2025')];
 return [words||t('业务描述与规模','Business text & size'),t('营收比 ','Sales ratio ')+ratio(j)];
}
function budget(){
 return `<div class="budget" role="group" aria-label="${t('推荐数量','List length')}">${[5,10,20].map(k=>action('k',k,{v:k,c:'',selected:k===S.k})).join('')}</div>`;
}
function pill(x,c=''){return `<span class="tag ${c}">${h(x)}</span>`}
function groupBtn(j){
 const has=S.group.includes(j);
 const title=has?t('从我的名单移除 ','Remove from my group · '):t('加入我的名单 ','Add to my group · ');
 return action('toggle','',{v:j,c:'ico add '+(has?'saved':''),ico:has?(S.view==='edit'?'remove':'check'):'plus',selected:has,tip:title+company(j),disabled:!has&&S.group.length>=100});
}
function rowHTML(j,p,expand,scale){
 const name=company(j),k=C[j],expl=hint(j,expand);
 const mainKey=S.metric==='rev'?'margin':'rev';
 const flag=S.view==='find'&&S.basis==='whole'&&D.named?.has(j)?'<span class="bizSource">'+t('历史点名','Filing match')+'</span>':newId(j)?pill(t('明确新增','Named addition'),'hit'):matchId(j)?pill(Audit?.funds?t('共同持仓','Co-held'):t('名单命中','Listed'),'hit'):'';
 let alt=expand?P(stats([...S.group,j]).p):val(k[mainKey],mainKey,1);
 let notes=expl[1]&&expl[1]!==expl[0]?`<small>${h(expl[1])}</small>`:'';
 return `<tr data-j="${j}" data-peer="${k.cik}" class="${matchId(j)||newId(j)?'matched':''}">
 <td class="index">${String(p+1).padStart(2,'0')}</td>
 <td class="identity"><button class="firm" data-act="detail" data-id="${j}"><span>${h(name)}</span></button>
 <div class="subid">${h(ticker(j))} ${flag}</div></td>
 <td class="why"><button class="reason" data-act="detail" data-id="${j}">${icon('file',15)} ${h(expl[0])}</button>${notes}</td>
 <td class="amount dim">${alt}</td><td class="amount metric">${val(k[S.metric])}${cellBar(k[S.metric],scale)}</td>
 <td class="option">${groupBtn(j)}</td></tr>`;
}
function listPanel(){
 const expand=S.view==='expand',edit=S.view==='edit',ids=activeList();
 let title=expand?t('补充建议','Suggestions'):edit?t('已选公司','Selected companies'):t('推荐同行','Recommended peers');
 let other=expand?t('加入后的分位','Rank if added'):metricName(S.metric==='rev'?'margin':'rev');
 let helpful=expand?t('不重复推荐已有的 '+S.group.length+' 家公司。','Excludes the '+S.group.length+' companies in your group.'):edit?t('移除一家，组内对比会重新计算。','The comparison updates when you remove a company.'):t('点开公司名查看推荐依据和年报原文。','Select a company for evidence from both filings.');
 if(edit&&!ids.length)return emptyGroup();
 const scale=metricScale(ids);
 let canProve=!edit&&(isTopic()||S.basis==='pay');
 return `<section class="listSec">
 <div class="line listHead"><h2>${title} ${edit?'<span class="count">'+ids.length+'</span>':''}</h2>
 <div class="line">${!edit?budget():action('editList',t('添加公司','Add companies'),{c:'btn',ico:'plus'})}
 ${action('tools','',{ico:'more',c:'ico bordered',tip:t('导出或复制链接','Export or copy link')})}</div></div>
 <div class="line listNote" ${!edit&&!expand&&!canProve?'hidden':''}>${edit||expand?`<p>${helpful}</p>`:''}${canProve?action('proof',S.proof?t('关闭核验','Hide check'):isTopic()?t('核对基金持仓','Check holdings'):t('核对后续披露','Check later filing'),{c:'link',ico:'check',selected:S.proof}):''}</div>
 ${S.proof?verification(ids):''}
 <div class="card tablebox"><table id="peers"><thead><tr><th class="index">#</th><th class="identity">${t('公司','Company')}</th><th class="why">${edit?t('来源及影响','Source & impact'):t('推荐依据','Why this peer')}</th><th class="amount dim">${other}</th><th class="amount metric">${metricName()}${C[I][S.metric]!=null&&scale.lo!==scale.hi?`<small class="meterLegend">${h(ticker(I))} ${val(C[I][S.metric])}</small>`:''}</th><th class="option"><span class="sr">${labelStage('edit')}</span></th></tr></thead>
 <tbody>${ids.map((j,n)=>rowHTML(j,n,expand,scale)).join('')}</tbody></table>
 <div class="line tableFoot">${action('csv',t('导出 CSV','Export CSV'),{c:'link',ico:'file'})}
 ${edit?action('expand',t('查找薪酬对标新成员','Suggest pay peers'),{c:'btn solid'}):action('inspect',t('查看数据与模型','Data & method'),{c:'link',ico:'method'})}</div></div></section>`;
}
function verification(ids){
 let post=Audit;
 if(!post)return '';
 if(post.funds){
   if(!post.funds.length)return `<div class="audit dimnote">${t('没有找到既符合该主题又持有目标公司的合格基金。这个查询无法计分。','No eligible fund under this topic held the focal company. This query is unscored.')}</div>`;
   const hits=ids.filter(matchId).length;
   return `<div class="audit"><div class="line"><strong>${t('有 '+hits+' 家出现在相关持仓里',hits+' peers co-held with '+ticker(I))}</strong>${action('auditDetails',t('逐只查看','Inspect funds'),{c:'link'})}</div>
   <div>${t(post.funds.length+' 只相关基金的并集。主实验对每只基金分别计分。',post.funds.length+' matching funds pooled here. The study scores each separately.')}</div></div>`;
 }
 if(!post.date&&!post.explicit)return `<div class="audit dimnote">${t('没有找到可核验的后续薪酬名单，不能根据缺失名单判断推荐正误。','No eligible later pay group in the archive. This search cannot be scored.')}</div>`;
 const excluding=S.view==='expand'?new Set(S.group):new Set();
 const valid=post.ids.filter(k=>!excluding.has(k));let hits=valid.filter(k=>ids.includes(k)).length;
 const explicit=post.explicit;
 let head=valid.length?t('在 '+valid.length+' 家可核对的同行里，前 '+ids.length+' 名找回 '+hits+' 家。',hits+' of '+valid.length+' eligible disclosed peers found in '+ids.length+' slots.'):t('没有其他可核验的名字。','No additional names to score.');
 if(explicit&&S.view==='expand'){
   const add=explicit.ids.filter(k=>!excluding.has(k));let good=add.filter(j=>ids.includes(j)).length;
   head=add.length?t('披露明确提及的 '+add.length+' 家池内新增公司，找回 '+good+' 家。',good+' of '+add.length+' in-pool stated additions recovered.'):explicit.kind==='example'&&S.cik===861884?t('企业确认名单未变。','The issuer reported no changes.'):t('没有额外的可核验新增公司。','No additional coded changes to check.');
 }
 let measured=stats(post.ids);
 return `<div class="audit"><div class="line"><strong>${head}</strong>${action('auditDetails',t('查看原始披露','Inspect source'),{c:'link'})}</div>
 ${post.date&&measured.n>=5&&measured.p!=null?`<div>${t('用后来披露的同行重算，结果为 ','Applying that group to March figures gives ')}<b>${P(measured.p)}</b> · ${t(measured.n+' 家数据可用',measured.n+' reporting peers')}</div>`:''}
 ${exampleText(explicit)}</div>`;
}
function exampleText(x){
 if(!x||x.kind!=='example')return '';
 let cn={1713445:'披露中新增 4 家。Cloudflare 和 The Trade Desk 在候选池内，Zoom 与 Robinhood 不在。Match 和 Zillow 在旧文件里使用过简称。',861884:'公司说明这一期的薪酬对标名单未变。',1352010:'公司增加了 Gartner，移除了 Workday。可切换到 20 家查看 Gartner 的位置。'};
 return `<p>${h(t(cn[S.cik]||x.note,x.note))}</p>`;
}
function auditDetails(){
 if(!Audit)return;
 const ids=activeList();
 let box='';
 function disclosed(values,excluded=[]){
   return `<div class="chips">${values.map(j=>action('detail',ticker(j)+(ids.includes(j)?' ✓':''),{v:j,c:'chip '+(ids.includes(j)?'done':excluded.includes(j)?'less':'')})).join('')}</div>`;
 }
 if(Audit.funds){
    box=`<p>${t('逐只基金对照，✓ 表示出现在这次推荐里。持仓可以支持主题关联，但不证明两家公司直接竞争。','A check marks a recommendation. Co-holding supports a theme, not necessarily direct competition.')}</p>`+Audit.funds.map(f=>{
       let actual=f.ids.filter(j=>j!==I);let hits=actual.filter(j=>ids.includes(j));
       return `<section class="section"><h3>${h(f.name)}</h3><p>${f.date} · ${t('命中 '+hits.length+' / '+actual.length+' 家可查同行',hits.length+' / '+actual.length+' eligible peers found')} · ${sec(f.u,'N-PORT')}</p>${disclosed(actual)}${f.exception?'<small>'+h(f.exception)+'</small>':''}</section>`;
    }).join('');
 }else{
    if(Audit.ids.length){
      let a=stats(Audit.ids);
      box+=`<section class="section"><h3>${t('披露名单','Disclosed group')}</h3><p>${Audit.date} · ${sec(Audit.u,'DEF 14A')}</p>
      <p>${t('识别到 '+Audit.mapped+' 家，候选池内 '+Audit.ids.length+' 家，可算指标 '+a.n+' 家。',Audit.mapped+' identified, '+Audit.ids.length+' in the pool, '+a.n+' reporting.')} ${t('✓ 为本次命中。','Checks indicate matches.')}</p>
      ${disclosed(Audit.ids,S.view==='expand'?S.group:[])}</section>`;
    }
    const v=Audit.explicit;
    if(v)box+=`<section class="section"><h3>${t('披露文字明确提及的新增','Additions identified in the text')}</h3>
    ${exampleText(v)}${disclosed(v.ids)}<p>${sec(v.u,t('本次披露','Current filing'))} ${sec(v.prior,t('前次披露','Earlier filing'))}</p>
     <small>${t('AI 辅助核对原文。可能存在漏识别和更名，请以披露为准。','AI-assisted reading, subject to omissions and name changes. Check the filing.')}</small></section>`;
 }
 modal(t('事后核验','Later evidence'),box+`<p class="fine">${t('后续文件仅用于核验，排名不随核验开关变化。','Later records are used for this check only. They do not alter the order.')}</p>`);
}
function payInsight(){
 if(S.view!=='find'||S.basis!=='pay')return '';
 const hist=prior(),est=F.est[S.metric];
 if(!est&&!hist)return '';
 let cells=[];
 if(hist&&C[I][S.metric]!=null)cells.push(`<span>${t('上次披露组','Prior group')} <b>${P(stats(hist.ids).p)}</b></span>`);
 if(est)cells.push(`<span>${t('年报模型估计','Filing estimate')} <b>${P(est.x)}</b></span>`);
 return `<div class="aux line"><div class="line">${cells.join('')}</div>${action('payInfo',t('查看排名依据','Inspect estimates'),{c:'link',ico:'file'})}</div>`;
}
function emptyGroup(){
 return `<section class="card empty"><div class="emb">${icon('group',27)}</div><h2>${t('先选择几家同行','Start your peer group')}</h2>
 <p>${t('从推荐名单或公开披露开始，也可以直接输入股票代码。','Start from the recommendations or a disclosed group, or enter tickers.')}</p>
 <div class="line center">${action('seed',t('使用当前推荐','Use recommendations'),{v:'active',c:'btn solid'})}${action('editList',t('输入名单','Enter companies'),{ico:'plus'})}
 ${F.past.length?action('seed',t('使用最近披露','Use prior group'),{v:'prior'}):''}</div></section>`;
}
function editRibbon(){
 if(!S.group.length||stage()!=='edit')return '';
 const exp=S.view==='expand';
 const chips=S.group.slice(0,6).map(j=>action('detail',ticker(j),{v:j,c:'chip'})).join('');
 return `<div class="ribbon"><div class="line"><b>${t('现有 '+S.group.length+' 家',S.group.length+' selected')}</b><div class="chips">${chips}${S.group.length>6?action('editList','+'+(S.group.length-6),{c:'chip'}):''}</div></div>
 <div class="line">${action('editList',t('编辑','Edit'),{c:'btn small'})}${exp?action('stage',t('查看名单','See members'),{v:'edit',c:'btn small'}):action('expand',t('补全薪酬对标名单','Suggest pay peers'),{c:'btn solid small'})}</div></div>`;
}
function pairCard(k,a,which,scale){
 let editable=which==='b';
 return `<article class="card casecard ${editable?'caseb':''}">
 <div class="line">${action(editable?'alternative':'choose',allNames(k),{c:'selectcase',ico:'down'})}<span class="eyetag">${which.toUpperCase()}</span></div>
 <div class="casevalue">${a.p==null?'—':P(a.p)}</div><strong>${resultText(a)}</strong>
 ${metricLine(a,which,scale)}

 <div class="statline"><span>${t('与同行中位数相差','Gap vs. median')}</span><b>${delta(a.gap)}</b></div>
 <details class="namesList"><summary>${t('查看组内公司','View group')} · ${a.ids.length}</summary><div class="chips memberChips">${a.ids.slice(0,12).map(j=>action(editable?'detailB':'detail',ticker(j),{v:j,c:'chip'})).join('')}${a.ids.length>12?action('fullset','+'+(a.ids.length-12),{v:which,c:'chip'}):''}</div></details>
 </article>`;
}
function comparePanel(){
 let a=stats(activeList()),b=stats(compareList()),d=b.p!=null&&a.p!=null?round(b.p-a.p):null;
 let conclusion=C[I][S.metric]==null?t('这家公司的指标缺失，无法比较。','This measure is missing for the focal company.'):d==null?t('每组至少三家同行有数据才能计算分位。','At least three measured peers are needed per group.'):d===0?t('这两组的分位相同。','The percentile is the same in both groups.'):t('从'+allNames(S.basis)+'换到'+allNames(S.other)+'，排名'+(d>0?'上升 ':'下降 ')+one(Math.abs(d),Number.isInteger(d)?0:1)+' 个百分位。','From '+allNames(S.basis)+' to '+allNames(S.other)+', the rank moves '+(d>0?'up ':'down ')+one(Math.abs(d),Number.isInteger(d)?0:1)+' percentile points.');
 const scale=metricScale([...a.rows,...b.rows]);
 let overlap=a.ids.filter(j=>b.ids.includes(j)).length;
 return `<section class="comparearea">
 <div class="line dual"><div class="line">${metricSelect()}<b>${val(C[I][S.metric])}</b><small class="focalKey">${h(ticker(I))} · ${t('公司整体','Company-wide')}</small></div>${budget()}</div>
 ${d==null?`<h2>${conclusion}</h2>`:rankBridge(a,b,d)}<div class="cases">${pairCard(S.basis,a,'a',scale)}${pairCard(S.other,b,'b',scale)}</div>
 <div class="line compfoot"><span>${t('两组有 '+overlap+' 家相同。公司财务数据保持不变。',overlap+' companies appear in both. The financial figures are unchanged.')}</span>${action('metricInfo',t('分位怎么算','About percentiles'),{c:'link'})}${action('csv',t('导出对比','Export comparison'),{c:'link',ico:'file'})}</div>
 </section>`;
}
function paperCase(){
 if(S.view!=='find'||S.year!==2026||S.cik!==861884||S.basis!=='pay'||S.metric!=='margin'||S.k!==10||!S.proof)return '';
 return `<aside class="paperCase"><strong>${t('论文案例 · Reliance','Paper example · Reliance')}</strong>
 <div>${t('3 月模型估计','March estimate')} <b>32.72</b> &nbsp;→&nbsp; ${t('4 月披露组对应的百分位','April peer percentile')} <b>27.27</b></div>
 ${t('模型对七种名单长度的百分位取平均。下方显示单独使用前 10 家的结果。4 月披露的同行中，11 家有可用数据，其中 3 家的利润率低于 Reliance 的 7.08%。','The model averages percentiles across seven list sizes. The panel below uses the top ten alone. Of the 11 disclosed peers with available margins, three earned less than Reliance’s 7.08%.')}</aside>`;
}
function render(){
 header();
 const output=S.view==='compare'?comparePanel():editRibbon()+((S.view!=='edit'||S.group.length)?summary(S.view==='expand'?S.group:activeList()):'')+payInsight()+listPanel();
 $('main').innerHTML=`<div class="wrap">${topFields()}${paperCase()}${output}</div>`;
 $('foot').innerHTML=`<div class="wrap line foot"><span>${t('基于美国上市公司公开文件','Public company filings')} · ${number(U.n)} ${t('家公司','companies')}</span><div class="line">${action('inspect',t('数据和算法','Data & models'),{c:'link'})}${action('results',t('效果评估','Evaluation'),{c:'link'})}${action('tools',t('导出','Export'),{c:'link'})}</div></div>`;
}

// Source evidence. The highlighted spans are literal tokens, never generated prose.
const anchors={
 cloud:'cloud clouds icloud',cyber:'cybersecurity cyber infosec',ai:'ai artificial intelligence generative',chips:'semiconductor semiconductors chips microchip',
 software:'software saas',ecommerce:'ecommerce e-commerce online',net:'internet',games:'games gaming videogames',
 electric:'electric ev evs',solar:'solar photovoltaic',autos:'automobile automotive automobiles car cars',
 digitalpay:'payments payment',data:'datacenter datacenters',robotics:'robotics robots automation',quantum:'quantum',
 stream:'streaming',social:'social',network:'network networking networks',communications:'telecommunications telecom wireless',
 pharma:'pharmaceuticals pharmaceutical',medical:'healthcare medical',oilgas:'petroleum oil gas',grid:'grid electrical',vr:'virtual vr',
 print:'printing additive',technology:'technology technologies',farmingtech:'timber forestry',providers:'healthcare hospital hospitals',
 defense:'aerospace defense',devices:'medical device devices',digitalhealth:'telemedicine telehealth',food:'food beverage beverages'
};
const weak=new Set('of in and the or at a as for has are other business sector substantial development part products product technology market operational financial new global group companies an to with from can company income based technologies services service industry operations'.split(' '));
const tokens=x=>(String(x||'').toLowerCase().match(/[a-z0-9]{2,}(?:-[a-z0-9]+)?/g)||[]);
function cues(basis,doc,mate){
 let topic=U.topics.find(r=>r.key===basis);
 if(topic){
   let words=tokens(anchors[basis]||topic.title).filter(w=>!['and','for','the','with'].includes(w));
   if(!anchors[basis])for(const w of [...words])if(w.length>4&&w.endsWith('s'))words.push(w.slice(0,-1));
   let related=tokens(topic.desc).filter(w=>w.length>3&&!weak.has(w));
   return [new Set(words),new Set(related)];
 }
 const a=doc.terms||[],b=mate?.terms||[];
 return [new Set(a.filter(w=>b.includes(w)&&!weak.has(w))),new Set(a.slice(0,12).filter(w=>!weak.has(w)))];
}
function showQuote(j,doc,mate,basis){
 if(!doc||doc.c!==C[j].cik)return '';
 let x=topicNo(basis),src=x>=0?doc.q[doc.at[x]]:doc.base;
 let kind=x>=0?doc.r[x]:-1;
 const [strong,related]=cues(basis,doc,mate);
 if(x<0&&mate){
   // For non-theme searches prefer a stored context with
   // a shared high-weight term. Never rewrite a passage or invent a match.
   const contexts=[doc.base,...doc.q].filter(Boolean);
   const pool=new Set([mate.base,...mate.q].filter(Boolean).flatMap(q=>tokens(q[2])));
   const relevance=s=>[...new Set(tokens(s[2]))].reduce((p,w)=>p+(strong.has(w)?(pool.has(w)?6:2):(related.has(w)?0.13:0)),0);
   let best=src?relevance(src):0;
   for(const q of contexts){let n=relevance(q);if(n>best&&n>=2){src=q;best=n}}
 }
 const msg=t('该条未保留合适的短引文。可在年报中核对。','No suitable short quotation was retained. Check the original filing.');
 let section='<p>'+msg+'</p>',jump='';
 if(src){
    let [first,last,text]=src;
    let parts=text.split(/([A-Za-z0-9]+(?:-[A-Za-z0-9]+)?)/);
    let hits=0,loose=0,start=0;
    let highlighted=parts.map((v,k)=>{
       let w=v.toLowerCase(),match=strong.has(w)||w.split('-').some(u=>strong.has(u));
       if(match){if(hits===0)start=k;hits++;return '<mark>'+h(v)+'</mark>'}
       if(related.has(w)){loose++;return '<mark class="related">'+h(v)+'</mark>'}
       return h(v);
    }).join('');
    // An anchor is a convenience. The stored, normalized excerpt is authoritative.
    const firstWord=parts.slice(0,start).join('').split(/\s+/).length-1;
    const words=text.split(' ');
    const span=Math.max(0,Math.min(firstWord-1,words.length-7));
    let phrase=words.slice(span,span+7).join(' ').replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9]+$/g,'');
    if(phrase.length>=12&&!C[j].fyCheck)jump=phrase;
    let flag='';
    if(x>=0&&kind===2)flag=t('这段可能在说客户、供应商或市场，请核对公司的实际角色。','This may describe a customer, supplier or market. Check who performs the activity.');
    else if(x>=0&&!hits)flag=loose?t('只找到相关词，不能单凭这段确认公司经营该业务。','Related terms only. This excerpt does not establish that the company offers this service.'):t('语义检索结果，这一段没有明确的主题词。','The selected passage contains no direct topic term.');
    else if(x<0&&!hits&&loose)flag=t('浅色标出该公司自己的业务用词。','Light marks indicate terms specific to this company.');
    else if(x<0&&!hits)flag=t('此处只展示业务背景。','This excerpt gives business context only.');
    section=`<blockquote lang="en">${highlighted}</blockquote>${flag?'<div class="caution">'+flag+'</div>':''}
    <details class="cite"><summary>${t('核对原文位置','Locate excerpt')}</summary>
    <p>10-K · Item 1 · Business · ${h(C[j].available)}<br>${h(doc.a)} · ${number(first)}–${number(last)}</p>
    <small>${t('位置基于抽取后的章节文本，从零开始，不含终点。空格已整理。若原网页没有定位，可复制短语后搜索。','Offsets in the extracted section start at zero and exclude the final position. Whitespace is normalized. If the link cannot scroll to the text, search for the quoted words.')}</small>
    ${jump?action('copyWord',t('复制定位短语','Copy phrase'),{c:'link',ico:'copy',v:jump}):''}</details>`;
 }
 return `<article class="quotecard"><div class="line"><strong>${h(company(j))}</strong>${sec(C[j].u,'10-K',jump)}</div><small>Item 1 · Business · ${h(C[j].fyCheck?C[j].month:C[j].period)}</small>${section}</article>`;
}
async function filing(j){
 let items=await block(S.year,'e'+Math.floor(j/U.rows));
 const line=items[j%U.rows];
 if(line.i!==j||line.c!==C[j].cik)throw Error('Wrong issuer');
 return line;
}
function financials(j){
 let rows=[
  [t('报告期末','Fiscal year-end'),c=>c.fyCheck?c.month+' *':c.period],
  [t('可取得日期','Available by'),c=>c.available],
  [t('营业收入','Revenue'),c=>money(c.rev)],
  [t('营业利润','Operating income'),c=>money(c.op)],
  [t('营业利润率','Operating margin'),c=>val(c.margin,'margin')],
  [t('净利润','Net income'),c=>money(c.ni)],
  [t('总资产','Assets'),c=>money(c.assets)],
  [t('资产回报率','Return on assets'),c=>val(c.roa,'roa')],
  [t('员工数估计','Staff estimate'),c=>c.staff?number(c.staff):'—'],
  [t('行业代码','SIC'),c=>c.sic],
  [t('公司标识','CIK'),c=>c.cik]
 ];
 let ids=j===I?[I]:[I,j];
 return `<table class="facts"><thead><tr><th>${t('财务及档案','Filing facts')}</th>${ids.map(k=>'<th>'+h(ticker(k))+'</th>').join('')}</tr></thead>
 <tbody>${rows.map(([name,f])=>'<tr><td>'+h(name)+'</td>'+ids.map(k=>'<td>'+h(f(C[k]))+'</td>').join('')+'</tr>').join('')}</tbody></table>
 <div class="line">${ids.map(k=>sec(C[k].u,ticker(k)+' 10-K')).join('')}</div>${ids.some(k=>C[k].fyCheck)?'<p class="caution">'+t('* 文件索引和报表的日期不一致，只显示财务数据的报告月份。请核对原文。','* Filing metadata and the statement period differ. Only the statement month is shown. Check the source.')+'</p>':''}<p class="fine">${t('数据是整家公司口径。财年结束日期可能不同，缺失值不按零计。','Company-wide figures. Fiscal year-ends may differ. Missing values are omitted.')}</p>`;
}
function attribution(j,share,layer,basis,sideB,doc1,doc2,record){
 if(I===j)return '';
 const pos=layer?.rank.indexOf(j)??-1,idx=L?.rank.indexOf(j)??-1;
 const diff=S.view==='expand'?L?.ref.indexOf(j):layer?.ref.indexOf(j)??-1;
 const expansion=S.view==='expand'&&idx>=0;
 const scope2=S.view==='compare'&&sideB;
 const rankText=(idx,n)=>idx>=0?'#'+(idx+1):t('未进前 '+n,'Outside top '+n);
 if(S.view==='edit'||(S.view==='expand'&&!expansion)||pos<0&&!expansion){
    let label=scope2?allNames(basis):S.view==='edit'||S.group.includes(j)?t('已选成员','Selected member'):t('核验名单成员','Reference member');
    let s=F.past.find(q=>q.ids.includes(j));
    return `<div class="explain"><b>${label}</b>${s?'<p>'+t('曾被本公司列为薪酬对标对象。','Previously disclosed as a pay peer.')+' '+sec(s.u,s.date)+'</p>':''}</div>`;
 }
 let reason='',bars='',detail='',baseline='',context='';
 if(expansion){
   const v=L.explain(j);
   reason=t('已有公司中，对它加分最多的是 ','The largest contribution from your list comes from ')+company(v.near);
   if(v.share<=0)reason=t('组内贡献相对最高的是 ','The least negative member signal comes from ')+company(v.near);
   detail=t('按目标公司给出的分量 ','Focal component ')+one(v.focal,3)+t('，整组平均分量 ',' · Average group component ')+one(v.context,3)+t('，合计 ',' · Combined ')+one(v.total,3)+'. '+t('两个分量使用相同的分数尺度。分数用于排序。','Both use the same ranking scale.');
   baseline=t('同样排除已有成员后，单看目标公司时的名次 ','With the same exclusions, issuer-only rank ')+rankText(diff,100);
 }else if(isTopic(basis)){
   const names=drivers(j,layer);
   const sem=layer.semantic(j);
   const kw=layer.words(j);
   const label=allNames(basis);
   const [strong]=cues(basis,doc1,doc2),x=topicNo(basis);
   const direct=doc=>{
     let set=tokens(doc.q[doc.at[x]]?.[2]).flatMap(v=>[v,...v.split('-')]);
     return new Set(set.filter(w=>strong.has(w)&&!weak.has(w)));
   };
   const words1=direct(doc1),words2=direct(doc2);
   const both=[...words1].filter(k=>words2.has(k)).slice(0,2);
   const note2=names.length?t('主要加分项是','Top positive signals · ')+names.join(t('和',' and ')):t('多类信号综合排序','Multiple signals contribute to this ranking');
   if(both.length){
     reason=t('两家公司的业务介绍都提到 “'+both.join('” 和 “')+'”','Both business descriptions mention “'+both.join('” and “')+'”');
   }else{
     reason=t('按“'+label+'”检索得到的对标候选','Candidate for '+label.toLowerCase());
   }
   if(doc1.r[x]===2||doc2.r[x]===2)reason=t('提及的可能是客户或市场，需确认业务角色','Check whether the passage refers to a customer or market');
   context=t('按“'+label+'”检索年报时，'+ticker(j)+' 的业务段落语义相关度约在第 '+one(sem)+' 百分位，关键词匹配约在第 '+one(kw)+' 百分位。','For '+label.toLowerCase()+', '+ticker(j)+' scores '+P(sem)+' for passage relevance and '+P(kw)+' for keyword matching among firms in this snapshot.');
   if(sem<50&&kw<50)context+=t(' 这两项都低于中位数，建议核对实际业务。',' Both are below the median. Verify the company’s role.');
   const note=share>0&&names.length?t('其中“'+names[0]+'”占本条所有正向贡献的约 '+share+'%。','“'+names[0]+'” contributes about '+share+'% of this pair’s positive adjustments. '):'';
   detail=note2+t('。','. ')+note+t('基于树模型对本次打分的贡献分解。这个比例不代表入选概率或业务营收占比。','Grouped tree contributions to this score. The share is neither a probability nor a revenue percentage.');
   baseline=t('固定规则排名 ','Fixed screen ')+rankText(diff,layer.ref.length);
   bars=`<div class="duo"><div><small>${t('业务段落语义相似度','Passage relevance')}</small><b>${P(layer.semantic(j))}</b></div><div><small>${t('关键词相似度','Keyword relevance')}</small><b>${P(layer.words(j))}</b></div></div><small>${t('分别与当天候选池中的公司比较。','Percentiles within this filing snapshot.')}</small>`;
 }else if(basis==='pay'){
   const parts=positiveParts(j);
   let best=parts.filter(x=>x.v>0).slice(0,2);
   reason=best.length?t('主要加分项是','Leading signals · ')+best.map(f=>f.n).join(t('和',' and ')):t('综合匹配','Overall match');
   const max=Math.max(.01,...parts.map(q=>Math.abs(q.v)));
   context=t(ticker(j)+' 的年营收为 '+money(C[j].rev)+'，'+ticker(I)+' 为 '+money(C[I].rev)+'。',ticker(j)+' reports '+money(C[j].rev)+' in sales, compared with '+money(C[I].rev)+' for '+ticker(I)+'.')+t(C[j].sic.slice(0,3)===C[I].sic.slice(0,3)?' 两家公司的三位行业代码相同。':' 两家公司的三位行业代码不同。',C[j].sic.slice(0,3)===C[I].sic.slice(0,3)?' The three-digit industries match.':' The three-digit industries differ.');
   bars=parts.map(q=>`<div class="driver"><span>${h(q.n)}</span><div><b class="${q.v<0?'negative':''}" style="width:${100*Math.abs(q.v)/max}%"></b></div><b>${q.v>0?'+':''}${one(q.v,2)}</b></div>`).join('');
   detail=t('每项以该公司的全体可选同行均值为零点。负值会拉低相对分数。分项四舍五入，不能当成概率。','Centered on the focal firm’s candidate pool. Negative components lower the relative score. Rounded values are not probabilities.');
   baseline=t('固定规则排名 ','Fixed screen ')+rankText(diff,layer.ref.length);
 }else if(basis==='whole'){
   const known=layer.named.has(j);
   reason=businessText(record,j,doc1,doc2,known);
   context=known?'':t('这家公司来自业务检索。先比较年报，再结合行业和规模排序。','Selected through business similarity, with industry and company size taken into account.');
   baseline=t('原版 ','Classic ')+rankText(diff,layer.ref.length);
   detail=t('历史提及与业务检索各提一名，综合业务分数较高者排前。基于 28 项公司对特征的 LightGBM 负责调整业务分数。','Each step compares one prior match with one business candidate, placing the stronger business score first. A LightGBM model with 28 pair features adjusts that score.');
   bars=rankChanges(record,pos);
 }else if(basis==='classic'){
   reason=t('先比较年报语言，再考虑行业与规模差异。','Business language, adjusted for industry and size.');
   detail=t('固定规则比较业务描述、风险和管理层讨论，行业相同会加分，营收和资产相差大时减分。','A fixed screen combines business language, risk and management discussion, rewards matching sectors and penalizes sales and asset gaps.');
 }else if(basis==='return'){
   reason=t('对照资产和经营结构相近的公司。','Operating and asset profiles inform this match.');
   detail=t('按历史数据学习财务上的可比性，挑选时不读目标公司当期利润。年报摘录仅提供背景。','The model learns financial comparability from earlier observations, excluding current focal profits. Excerpts supply context.');
 }else{
   reason=t('财报特征与过去股价的共同变化。','Filing features and past co-movement.');
   detail=t('用历史回报和财报特征学习共同波动。年报摘录只提供业务背景。','Prior price relationships and filing features inform this ordering. The extracts give business context.');
 }
 let shareText=basis==='pay'&&F.incoming.find(z=>z[0]===j);
 return `<div class="explain"><div class="line"><b class="em">#${(expansion?idx:pos)+1} &nbsp; ${h(reason)}</b></div>
 ${context?'<p>'+h(context)+'</p>':''}
 <div class="line scales"><span>${t('营收比 ','Sales ')}${h(ratio(j))}</span><span>${t('资产比 ','Assets ')}${h(ratio(j,'assets'))}</span>${baseline?'<span>'+h(baseline)+'</span>':''}</div>
 ${shareText?'<p>'+t('这家公司也曾在早期披露中选过目标公司。','This issuer also named the focal company earlier.')+' '+sec(shareText[2],shareText[1])+'</p>':''}
 ${basis==='whole'?(record?pastExcerpt(record)+businessChart(record):'<p>'+t('缺少本条解释，仍可核对年报。','Rank details unavailable. Check the filing excerpts below.')+'</p>'):''}
 <details><summary>${t('模型如何打分','What shaped the score')}</summary><p>${h(detail)}</p>${bars}</details></div>`;
}
async function detail(j,sideB=false){
 if(!C[j])return;
 const basis=sideB?S.other:S.view==='expand'||S.view==='edit'?'pay':S.basis;
 const layer=sideB?M:D;
 const title=(j===I?t('公司资料','Company record'):S.view==='edit'||(sideB&&!layer)||(S.view==='expand'&&!L?.rank.includes(j))?t('查看成员','Group member'):t('为什么选它','Why this company'))+' · '+ticker(j)+(S.view==='compare'?' · '+allNames(basis):'');
 const token=modal(title,`<p>${t('正在读取原文…','Reading filing evidence…')}</p>`,{className:'wide'});
 try{
   const [focus,peer,share,record]=await Promise.all([filing(I),filing(j),isTopic(basis)&&layer?.rank.includes(j)?block(S.year,'d'+layer.index,true):null,basis==='whole'&&layer?.rank.includes(j)&&j!==I?rankingEvidence(U,I,layer,j).catch(()=>null):null]);
   if(token!==modalSession)return;
   const w=share?new Uint8Array(share)[I*20+layer.rank.indexOf(j)]:null;

   const common=focus.terms.filter(x=>peer.terms.includes(x)&&!weak.has(x)).slice(0,5);
   let extra=j===I?'':`<div class="line modalfoot">${action('swapCompany',t('研究这家公司','Research company'),{v:j})}${action('toggle',S.group.includes(j)?t('移出我的名单','Remove from group'):t('加入我的名单','Add to group'),{v:j,c:'btn solid',ico:S.group.includes(j)?'remove':'plus'})}</div>`;
   $('modalBody').innerHTML=attribution(j,w,layer,basis,sideB,focus,peer,record)+`<section class="qsection"><h3>${t('年报里怎么说','What the filings say')}</h3>
    <div class="quotes ${I===j?'single':''}">${showQuote(I,focus,j===I?null:peer,basis)}${j!==I?showQuote(j,peer,focus,basis):''}</div>
    <small>${topicNo(basis)>=0?t('亮色为主题词，浅色为相关词。摘录来自检索到的业务段落，提及某项业务不等于主要靠它盈利。','Strong marks indicate topic terms, pale marks related words. A mention in the retrieved passage does not establish a major revenue source.'):t('亮色表示两家公司的高权重共同用词。原文用于核实业务背景。','Strong marks indicate shared filing vocabulary. The text supplies context.')}</small>
    ${j!==I&&common.length?'<p class="fine">'+t('年报共同用词 · ','Shared business terms · ')+h(common.join(' · '))+'</p>':''}
    </section><details class="section"><summary>${t('查看财务数据与报告期','Check figures and filing dates')}</summary>${financials(j)}</details>
    ${extra}`;
 }catch(e){if(token===modalSession)$('modalBody').innerHTML='<p>'+t('原文暂时无法加载，请重试。','Filing evidence unavailable. Try again.')+'</p>'+sec(C[j].u)+action(sideB?'detailB':'detail',t('重试','Retry'),{v:j})}
}
function metricInfo(){
 const ids=S.view==='expand'?S.group:activeList(),a=stats(ids);
 let formulas={margin:t('营业利润 ÷ 营业收入','Operating income ÷ revenue'),roa:t('净利润 ÷ 期初期末平均总资产','Net income ÷ average opening and closing assets'),rev:t('年报营业收入，单位为美元。','Annual revenue in US dollars.')};
 modal(metricName(),`<p>${formulas[S.metric]}</p>
 <div class="explain"><strong>${h(company(I))} · ${val(C[I][S.metric])}</strong><p>${resultText(a)}${a.p==null?'':' · '+P(a.p)}</p></div>
 ${S.basis==='whole'&&S.view==='find'?'<details class="section"><summary>'+t('同行怎么选','How peers are chosen')+'</summary><p>'+businessMethod()+'</p>'+action('compareClassic',t('对照经典筛选','Compare with Classic'),{c:'link'})+'</details>':''}
 <p>${t('低于目标公司的同行计 1 分，持平计半分，再除以有数据的同行数。至少需要 3 家。分位按未四舍五入的数字计算。','Count one for each lower peer and half for a tie, then divide by the reporting count. Requires three reporting peers. Ranks use unrounded data.')}</p>
 <p>${t('按主题筛选改变比较的公司，不拆分单项业务的利润。柱形按指标从低到高排列，红柱代表目标公司。虚线表示同行中位数。表格红线是目标公司数值。点柱形可查看公司资料。','A topic changes the comparison group. All financials cover the whole company. Bars run from lowest to highest. The red bar marks the selected company. The dashed line shows the peer median. The red tick in each table row marks the selected company. Select a bar to inspect the filing.')}</p>
 ${financials(I)}`);
}
function payInfo(){
 let past=prior(),e=F.est[S.metric],a=past?stats(past.ids):null,b=stats(sector()),z=stats(D.rank.slice(0,S.k));
 const line=(title,num,extra)=>`<div class="entry"><div><b>${title}</b><small>${h(extra)}</small></div><b class="teal">${P(num)}</b></div>`;
 modal(t('同一项指标，四种参照','Four ways to benchmark the same figure'),`<p>${h(ticker(I))} · ${metricName()} · ${val(C[I][S.metric])}</p>
 ${line(t('当前推荐名单','Visible recommendations'),z.p,t(z.n+' 家有数据',z.n+' reporting'))}
 ${line(t('同行业代码','Same three-digit industry'),b.p,'SIC '+C[I].sic.slice(0,3)+' · '+b.n)}
 ${a?line(t('最近可用披露组','Prior reported group'),a.p,past.date+' · '+a.n):''}
 ${e?line(t('只看年报，估算披露组排名','Filing-only estimate'),e.x,t('历史参考范围 ','Historical range ')+P(Math.max(0,e.x-e.width))+' – '+P(Math.min(100,e.x+e.width))):''}
 <p>${t('已知名单时先用已披露成员按最新财报重算。如果不知道名单，模型综合前 5、10、20、40、80、100 家及全市场的分位。权重在 2023 年确定。参考范围取自 2023 年的历史误差，不保证未来覆盖。','Use the prior group first when available. Filing-only estimates combine ranks at 5, 10, 20, 40, 80 and 100 peers and the market, with weights chosen in 2023. The range uses past errors and has no guaranteed coverage.')}</p>
 ${past?`<div class="line">${sec(past.u,'DEF 14A')}${action('seed',t('查看该组成员','Inspect prior members'),{v:'prior'})}</div>`:''}
 <p class="fine">${t('这是一种基于薪酬对标组的财务比较。企业自行披露的其他口径排名可能不同。','This estimates financial standing in a pay group. A company may report a different metric or definition.')}</p>`);
}
// Member lookup is dated. The focal company picker also includes the issuer directory.
function findCompanies(q,excludeTarget=false){
 const s=norm(q),matches=[];
 const alias=['苹果','微软','亚马逊','谷歌','英伟达','特斯拉','奈飞'];
 for(let j=0;j<C.length;j++){
    if(excludeTarget&&j===I)continue;
    const c=C[j],words=c.ticker.split(' ').filter(Boolean).map(norm),name=norm(c.name);
    const zh=companyZH[c.cik]||'';
    let n=s===''?(alias.includes(zh)?1:3):
       s.replace(/^0+/,'')===String(c.cik)||words.includes(s)||name===s||zh===s?0:
       name.startsWith(s)||zh.startsWith(s)?1:words.some(k=>k.startsWith(s))?2:
       name.includes(s)||zh.includes(s)?3:10;
    if(n<10)matches.push({j,n,name});
 }
 return matches.sort((a,b)=>a.n-b.n||a.name.localeCompare(b.name)).map(x=>x.j);
}
function basisItems(other=false){
 let list=[
   ['whole',t('年报点名与业务相似度，结合行业和规模','Filing mentions, business similarity and company size')],
   ['pay',t('寻找企业薪酬委员会可能采用的对标对象','Companies an issuer might use for pay comparisons')],
   ['return',t('根据经营和资产结构寻找可比公司','Compare firms with similar operating profiles')]];
 if((Scope.studyYear()||S.year)===2025)list.push(['market',t('部分公司 · 对比共同股价波动','Common stock movements for covered firms')]);
 if(other){
   list.push(['classic',t('对照原有的文本、行业与规模规则','Original text, industry and size rules')]);
   list.unshift(['sector',t('相同的三位行业代码','All firms with the same SIC prefix')]);
   if(S.group.length)list.unshift(['custom',t('已选的 ','Your ')+S.group.length+t(' 家公司',' selected companies')]);
   if(F.past.length)list.unshift(['prior',t('上次公开的薪酬对标名单','Revalue an earlier compensation group')]);
 }
 if(other)list=list.filter(([k])=>k!==S.basis);
 if(!other&&S.view==='find'&&Scope.byId(S.cik)?.peerCount)list.push(['business_lookup',t('使用最新收录的业务说明','Compare the latest business filings')]);
 const topics=U.topics.map((r,x)=>[r.key,l()?r.title:r.desc,x]).filter(([k])=>!other||k!==S.basis);
 return {list,topics};
}
function runCombo(){
 const q=$('look').value.trim(),v=norm(q),o=combo;
 if(o.type==='company'&&o.lastInput===q&&$('choices').childElementCount)return;
 o.lastInput=q;
 let incoming=[],prefix='';
 if(o.type==='company'&&Scope.rows()){
   incoming=Scope.options(q,S.year,S.basis==='market').map(row=>[row[0],row[1],row[2],+row[0].slice(1)===S.cik]);
   if(!q)prefix=t('常查公司','Popular companies');
 }else if(o.type==='company'||o.type==='member'){
   incoming=findCompanies(q,o.type==='member').slice(0,30).map(j=>[j,company(j),[ticker(j),'CIK '+C[j].cik].join(' · '),j===I||o.type==='member'&&S.group.includes(j)]);
   if(!v)prefix=t('可按名称、股票代码或 CIK 查找','Search company names, tickers or CIKs');
 }else{
   const {list,topics}=basisItems(o.type==='alternative');
   const extra=o.type==='alternative'?S.other:S.reader==='latest'?'business_lookup':S.basis;
   const test=([key,sub,x])=>[allNames(key),key,sub,U.topics[x]?.title||'',topicZH[x]||''].some(s=>norm(s).includes(v));
   const weighted=topics.filter(test).sort(([,a,x],[,b,y])=>{
     const grade=k=>norm(allNames(k))===v||norm(U.topics[topicNo(k)].title)===v?-20:k===extra?-9:k==='cloud'?-8:k==='software'?-7:k==='ecommerce'?-6:0;
     return grade(U.topics[x].key)-grade(U.topics[y].key)||x-y;
   });
   incoming=[...list.filter(test),...weighted].map(([k,sub,x])=>[k,allNames(k),sub,extra===k,x!=null]);
   if(!v)prefix=t('常用方式','Common comparisons');
 }
 o.items=incoming;o.idx=0;
 let firstTopic=true;
 const rows=incoming.map(([key,main,sub,sel,topic],index)=>{
   let divider='';
   if(firstTopic&&topic&&!v){
      divider=`<div class="catLabel">${t('按业务主题搜索 · 75 个预设主题','Search within a business topic · 75 topics')}</div>`;firstTopic=false;
   }
   if(o.type==='company'&&/^[me]\d+$/.test(String(key))){
     const id=Number(key.slice(1)),year=Scope.matchYear(Scope.byId(id),S.year);
     const route=new URLSearchParams({lang:S.lang,year:String(key[0]==='e'?S.year:year),[key[0]==='e'?'explore':'cik']:String(id),basis:'whole',view:'find'});
     return `<a class="resultRow companyOption" href="#${h(route.toString())}" id="choice${index}" data-company="${h(key)}" role="option" aria-selected="${sel}">
       <span><b>${h(main)}</b><small>${h(sub)}</small></span>${icon(sel?'check':'right',18)}</a>`;
   }
   return divider+`<button type="button" class="resultRow" id="choice${index}" data-act="pick" data-id="${h(key)}" role="option" aria-selected="${sel}">
      <span><b>${h(main)}</b><small>${h(sub)}</small></span>${sel?icon('check'):o.type==='member'?icon('plus'):''}</button>`;
 }).join('');
 $('choices').innerHTML=(prefix?'<div class="catLabel">'+prefix+'</div>':'')+(rows||`<p class="noMatches">${o.type==='company'||o.type==='member'?h(supportText(q,o.type)):t('没有匹配的主题。请从现有 75 个主题里选择。','No matching topic. This view supports the 75 listed topics.')}</p>`);
 $('choices').scrollTop=0;
 if($('clearLookup'))$('clearLookup').hidden=!q;
 syncLookupButton();
 if(incoming.length){$('look').setAttribute('aria-activedescendant','choice0');$('choice0').classList.add('hot')}
 else $('look').removeAttribute('aria-activedescendant');
}
function choose(which){
 if(which==='company'||which==='basis')return inlineChooser(which);
 let co=which==='company'||which==='member',add=which==='member';
 let title=add?t('管理我的名单','Edit my group'):co?t('选择目标公司','Choose a company'):which==='alternative'?t('选择第二组','Choose the second group'):t('想按什么找同行？','How should we find peers?');
 let placeholder=co?t('公司、股票代码或 CIK','Name, ticker or CIK'):t('搜索主题，例如软件、云计算','Search topics such as software or cloud');
 modal(title,`<div class="searchbox">${icon('search',21)}<input type="search" autocomplete="off" id="look" aria-label="${placeholder}" placeholder="${placeholder}" role="combobox" aria-autocomplete="list" aria-expanded="true" aria-controls="choices"></div>
 ${add?`<div class="line pickaction"><span>${S.group.length} / 100</span>${action('pasteList',t('批量输入','Paste tickers'),{c:'link'})}${action('groupType',t('换一份名单','Change source'),{c:'link'})}${action('close',t('完成','Done'),{c:'btn small solid'})}</div>
 <div class="chips edits">${S.group.map(j=>action('memberRemove',ticker(j)+' ×',{c:'chip',v:j,tip:t('移除 ','Remove ')+company(j)})).join('')}</div>`:''}
 <div class="options" id="choices" role="listbox" aria-label="${title}"></div>
 ${co&&!add?`<div class="lookupNote">${Scope.rows()?t('可查 '+number(Scope.rows())+' 家 · '+number(Scope.count())+' 家有业务同行',number(Scope.rows())+' issuers · '+number(Scope.count())+' with business matches'):t('当前仅显示本期研究样本','Showing the current research sample')} ${action('inspect',t('覆盖范围','Coverage'),{c:'link'})}</div>`:''}`,{className:'lookup',focus:'look'});
 combo={type:which,idx:0,items:[]};
 runCombo();
}
function selectItem(id){
 if(!combo)return;
 const key=combo.type;
 if(key==='company'&&/^[me]\d+$/.test(String(id))){dismiss();return Scope.select(String(id),S.year)}
 if(key==='company'&&C[+id])return moveToStudy(C[+id].cik,S.year,{basis:'whole',other:'pay'});
 if(key==='member')return toggleMember(+id,true);
 if(id==='business_lookup'){dismiss();return Scope.open(S.cik,S.year)}
 if(Scope.active())return moveToStudy(S.cik,Scope.studyYear(),{basis:id,other:id==='whole'?'pay':'sector',metric:id==='return'?'roa':S.metric==='roa'&&S.basis==='return'?'margin':S.metric});
 if(key==='alternative')return visit({other:id,view:'compare',proof:false});
 const c={basis:id,proof:false};
 if(S.view==='compare'&&S.other===id)c.other=S.basis;
 if(id==='return')c.metric='roa';
 if(S.basis==='return'&&id!=='return'&&S.metric==='roa')c.metric='margin';
 if(S.view!=='compare')c.other=alternate(id);
 return visit(c);
}
function alternate(k){
 return k==='cloud'?(S.cik===1018724?'ecommerce':'software'):k==='pay'&&F.past.length?'prior':k==='whole'?'pay':k==='software'||k==='ecommerce'?'cloud':'sector';
}
function groupType(){
 const list=[['custom',t('从空名单开始','Start empty'),t('选择公司或粘贴股票代码','Add companies or paste tickers')],['active',t('从当前推荐开始','Start from recommendations'),t('按当前比较角度','Using the current comparison basis')+' · '+S.k]];
 const kept=historySet(),pv=(prior('margin')||F.past[0]);
 if(pv?.ids.length)list.push(['prior',allNames('prior'),pv.date+' · '+pv.ids.length]);
 if(kept.length)list.push(['history',allNames('history'),t('合并可查的早期名单并去重','Deduplicated earlier groups')+' · '+kept.length]);
 if(F.incoming.length)list.push(['received',t('谁曾经选过它','Who named this company'),t('来自其他公司的历史披露','Other issuers’ earlier disclosures')+' · '+F.incoming.length]);
 modal(t('选择一份起始名单','Start a group'),`<p>${t('选定后会替换当前名单。每份最多 100 家。','Choosing a source replaces this group. Up to 100 companies.')}</p>
 ${list.map(([key,n,s])=>action('seed',`<span><b>${h(n)}</b><small>${h(s)}</small></span>`,{v:key,c:'resultRow',html:true})).join('')}
 ${F.past.length?'<details class="section"><summary>'+t('历史文件','Prior filings')+'</summary>'+F.past.map(q=>'<p>'+sec(q.u,q.date)+' · '+q.ids.length+' '+t('家可查','in pool')+' · '+q.unavailable+' '+t('家不可查','outside pool')+'</p>').join('')+'</details>':''}`);
}
async function seed(src){
 const chosen={src,view:'edit',proof:false};
 if(src==='active'){chosen.group=D.rank.slice(0,S.k);chosen.src='custom'}
 if(src==='custom')chosen.group=[];
 await visit(chosen,{jump:true});
 if(src==='custom')choose('member');
}
async function toggleMember(j,stay=false){
 if(!Number.isInteger(j)||!C[j]||j===I)return;
 let present=S.group.includes(j);
 if(!present&&S.group.length>=100){notify(t('最多 100 家公司。','Maximum 100 companies.'));return}
 let arr=present?S.group.filter(k=>k!==j):S.group.concat([j]);
 const msg=present?t('已移除 ','Removed ')+ticker(j):t('已加入我的名单 · ','Added to my group · ')+ticker(j);
 await visit({group:arr,src:'custom',proof:false},{msg:stay?'':msg});
 if(stay)choose('member');
}
function pasteList(){
 modal(t('输入对标公司','Enter peer companies'),`<p>${t('使用股票代码或公司 CIK，以空格、逗号或换行分隔。最多 100 家。','Enter up to 100 tickers or CIKs separated by spaces, commas or new lines.')}</p>
 <textarea rows="4" id="batch" maxlength="1600" aria-label="${t('待加入的股票代码','Tickers to add')}" placeholder="MSFT, AMZN, GOOGL"></textarea>
 <div id="batchState" class="fine" role="status"></div><div class="line modalfoot">${action('editList',t('返回','Back'))}${action('batchAdd',t('加入名单','Add to group'),{c:'btn solid',disabled:true})}</div>`,{focus:'batch'});
}
function resolveBatch(){
 const words=$('batch').value.trim().split(/[\s,;，、；]+/).filter(Boolean);
 const group=[...S.group],errs=[];let n=0;
 for(const x of words){
   const key=x.toUpperCase();
   const opts=C.map((c,j)=>[c,j]).filter(([c])=>/^\d{1,10}$/.test(key)?Number(key)===c.cik:c.ticker.toUpperCase().split(' ').includes(key));
   const j=opts[0]?.[1];
   const state=opts.length===0?t('未找到','unknown'):opts.length>1?t('有歧义','ambiguous'):j===I?t('目标公司','focal'):group.includes(j)?t('重复','duplicate'):group.length>=100?t('超出上限','limit'):'';
   if(state)errs.push(x+' ('+state+')');else{group.push(j);n++}
 }
 $('batchState').textContent=t('可添加 '+n+' 家。',n+' can be added. ')+(errs.length?t(' 已跳过 ',' Skipped ')+errs.join(' · '):'');
 document.querySelector('[data-act="batchAdd"]').disabled=!n;
 return {group,n};
}
function fullset(key){
 let ids=key==='a'?activeList():compareList();
 modal(allNames(key==='a'?S.basis:S.other),`<p>${ids.length} ${t('家公司','companies')}</p>${ids.map(j=>`<button data-act="${key==='b'?'detailB':'detail'}" data-id="${j}" class="resultRow"><span><b>${h(company(j))}</b><small>${h(ticker(j))}</small></span><b>${val(C[j][S.metric])}</b></button>`).join('')}`);
}
function toolsModal(){
 modal(t('保存与复查','Keep this view'),`<div class="tiles">
 ${action('csv',t('导出 CSV','Export CSV'),{c:'tile',ico:'file'})}${action('copyView',t('复制当前视图链接','Copy view link'),{c:'tile',ico:'copy'})}
 ${action('detail',t('查看目标公司年报与指标','Company filing & metrics'),{v:I,c:'tile',ico:'method'})}${action('results',t('查看历史评估','See evaluation'),{c:'tile',ico:'results'})}
 ${action('screen',t('查看低利润率公司','Screen lower margins'),{c:'tile',ico:'list'})}</div>
 <p class="fine">${packed?t('离线文件链接只适用于同一路径的文件。','Offline view links require the same file path.'):t('链接不会扩大访问权限，包含所选的公开公司编号。','The link includes selected public company IDs. It does not grant access.')}</p>`);
}
async function screen(){
 const token=modal(t('需要复核的低利润率公司','Lower-margin review list'),`<p>${t('读取中…','Loading…')}</p>`);
 try{
 const s=await block(S.year,'screen');
 if(token!==modalSession)return;
 let idx=s.methods.indexOf('archive_model'),top=Math.ceil(s.rows.length/5);
 let rows=s.rows.filter(r=>r.rank[idx]<=top).sort((a,b)=>a.rank[idx]-b.rank[idx]);
 $('modalBody').innerHTML=`<p>${t('在 '+s.rows.length+' 家符合条件的 12 月财年公司中，按对标分位从低到高列出前 20%。先重算已有名单，没有名单时用年报估计。','Lowest 20% from '+number(s.rows.length)+' eligible December filers by estimated margin percentile. Prior list first, filing estimate otherwise.')}</p>
 ${rows.map(r=>`<button data-act="screenPick" data-id="${r.i}" class="resultRow"><span><b>${h(company(r.i))}</b><small>${h(ticker(r.i))} · ${r.measured?t('上次名单','Prior list'):t('模型','Model')}</small></span><b>${P(r.v[idx])}</b></button>`).join('')}`;
 }catch{if(token===modalSession)$('modalBody').textContent=t('读取失败，请再试一次。','Could not load the screen. Please retry.')}
}

// Evaluation is optional. It never participates in scoring.
function info(){
 modal(t('如何使用 Azalea','How to use Azalea'),`<p class="lead">${t('选谁来比，会改变你怎么看一家公司的表现。','Your choice of peers can change the way you interpret the same result.')}</p>
 <section class="guide">${icon('search',22)}<div><h3>${labelStage('find')}</h3><p>${t('选公司和比较角度。云计算是一个可切换的主题，不是系统给公司的行业分类。','Choose a company and a comparison basis. Cloud is an optional topic, not an industry label assigned to the company.')}</p></div></section>
 <section class="guide">${icon('calendar',22)}<div><h3>${t('选择日期','Choose a date')}</h3><p>${t('2025 和 2026 看当年 3 月 31 日的历史排名。「最新」用收录到 2026 年 12 月 15 日的业务文件找同行。点开一行能对照双方原文。只有历史排名支持财务比较和自选名单。','2025 and 2026 show the March 31 study for each year. Latest compares business filings collected through Dec 15, 2026. Expand any row to read both sources. Groups and financial comparisons require a historical ranking.')}</p></div></section>
 <section class="guide">${icon('group',22)}<div><h3>${labelStage('edit')}</h3><p>${t('用加号留下一家公司。也可以直接粘贴股票代码，让系统提出薪酬对标组的新成员。','Use the plus control to save peers, or paste tickers. The addition model can then suggest new pay peers.')}</p></div></section>
 <section class="guide">${icon('compare',22)}<div><h3>${labelStage('compare')}</h3><p>${t('同样的利润率，放到不同名单里重新排一次。','Compare the same margin across two sets of companies.')}</p></div></section>
 <div class="tiles">${action('appleCompare',t('试一试 · 苹果的云计算和软件对比','Try Apple across cloud and software'),{c:'tile'})}${action('preset',t('试一试 · 补全 Reddit 的薪酬同行','Try adding Reddit pay peers'),{v:'reddit',c:'tile'})}</div>`);
}
function inspect(){
 modal(t('数据与方法','Data and methods'),`<p class="lead">${t('选对参照组，再解读财务数据。','Choose a reference group before interpreting the numbers.')}</p>
 <h3>${t('两种资料范围','Two kinds of results')}</h3>
 <p>${t('公司目录可以跨年度查找。业务同行单独使用最新纳入的 10-K、20-F、40-F 业务附件或招股文件。金融机构先按业务分组，再按原文相似度排列。它不套用历史模型的评估结果。','Company search spans both years. The broader business view uses the latest included 10-K, 20-F, 40-F business exhibits or offering documents. Finance firms are compared within business groups. This view is outside the historical model evaluations.')}</p>
 <h3>${t('历史研究样本','Historical study sample')}</h3>
 <p>${t('截至 ','As of ')}${dateName()} · ${number(S.reader?Scope.studyCount(S.year):U.n)} ${t('家公司。向前一年内可获得的最近一份原始 10-K。美国业务地址，非金融类，单一注册主体，营收和资产都至少 1,000 万美元，业务介绍至少 100 个词。','issuers. Latest original 10-K available within one year, US business address, nonfinancial, single registrant, at least $10M in sales and assets and 100 words in Item 1.')}</p>
 <p>${t('股票代码只用于查找。未能匹配不表示不存在可比公司。主题按预设词表选择，不支持任意提问。','Tickers are for lookup only. A missing link does not prove irrelevance. Topics come from a fixed catalog. The site does not accept arbitrary research questions.')}</p>
 ${[
   [t('业务主题','Business topics'),t('75 个预设主题。用关键词和 BGE 语义向量在年报里找段落，合并多种方法找到的候选。LightGBM 结合目标公司、主题、规模与财务特征排序。2024 年用公开基金持仓训练，按主题分组验证。','For 75 preset topics, combine lexical search with BGE passage retrieval. A LightGBM reranker uses the focal company, topic, size and financial features. Development uses 2024 fund positions and validation grouped by topic.')],
   [allNames('whole'),businessMethod()+' '+t('LightGBM 用 2021–2023 快照与后续竞争段落提供的弱标签训练，综合 28 项公司对特征。名称未遮挡。','LightGBM uses 28 pair features learned from 2021–23 snapshots and later competition mentions as weak labels. Names remain in filing text.')],
   [allNames('classic'),t('把业务、风险、经营讨论按固定权重合并，加入行业代码和规模差距。它也是薪酬实验中一条可复现的比较基线。','Fixed weights for business, risks and management discussion with industry matches and scale gaps. This is the fixed comparator in the pay study.')],
   [allNames('pay'),t('用企业历史披露的薪酬对标名单训练。22 项两两比较信号加上 PyTorch 双塔网络，允许两家公司相互选择的倾向不同。排名不使用本期名单。','A 22-signal score plus an asymmetric PyTorch two-tower model learns from earlier disclosed pay groups. The current group is withheld.')],
   [t('补全名单','Group additions'),t('补全只适用于薪酬对标。排除已有成员，综合目标公司和所选成员，学习过去哪些新名字后来出现。只用你选的成员重新排序。任意自选名单没有单独验证。','For pay peers, exclude current members and combine a focal score with a component averaged over the supplied firms. Training targets previously unseen names. Arbitrary user lists have not been validated separately.')],
   [t('其他比较角度','Other comparisons'),t('资产回报组使用经营结构，选同行时不读目标公司的当期利润。股价联动组使用财报和历史回报特征，仅在 2025 年部分公司可用。','The return-on-assets model omits current focal profits. Stock co-movement uses filings and prior return features for a subset of 2025 issuers.')],
   [t('披露与限制','Limitations'),t('名称匹配会遗漏简称、更名和并购。基金持仓还受规模和流动性影响。薪酬对标对象也可能是希望追赶的公司。AI 协助开发、核查样例和解读新增披露。没有独立人工偏好研究。','Name changes and acquisitions can impair matching. Fund positions reflect liquidity and size. Pay peers can be aspirational. AI assisted development, audits and reading additions. There is no independent human preference study.')]
 ].map(([label,desc])=>`<details class="section"><summary>${label}</summary><p>${desc}</p></details>`).join('')}
 <div class="line modalfoot">${S.reader?Scope.sourceLink():sec(C[I].u,t('本公司年报','Company 10-K'))}${action('results',t('看评估结果','Evaluation'),{c:'btn solid'})}</div>`);
}
function businessMethod(){
 return t('两条线索共同选出这组同行。先查 2021 年起、截至所选日期可用的年报，找出竞争段落中匹配到的公司。其余公司按年报用词、产品描述和 BGE 语义这三项的名次中位数筛出 100 家，再结合业务、行业和规模排序。两组各出一名，业务分数高的排前面。一组用完就从另一组补齐。',
 'We look for names in competition passages from the available annual filings since 2021, through the selected date. Among other firms, we take the 100 with the strongest median rank across filing language, product descriptions and BGE semantic similarity. We then account for business, industry and scale. Each group nominates one firm at a time. The higher business score goes first in each pair. When one group runs out, the other fills the list.');
}
function bizReport(){
 const y=S.year===2025?2025:2026;
 const a={"2025":{"n":450,"links":1052,"later":[0.4237207792207792,0.9111203302869969],"lo":0.4469317861151194,"hi":0.5264458132916467,"nNew":79,"novel":[0.2748040988547318,0.35307414104882456],"industry":[0.510061531759645,0.5280160091480847],"indN":318,"marginN":2345,"margin":[9.779,8.954999999999998],"tail":[0.07626582278481013,0.08670886075949366],"lookup":0.9178294853294853,"noTree":0.8975806477473144},"2026":{"n":70,"links":170,"later":[0.3507544836116264,0.8951329622758194],"lo":0.44279236239950526,"hi":0.6473084415584417,"nNew":16,"novel":[0.2833333333333333,0.3614583333333333],"industry":[0.49822643343051504,0.5184118885649498],"indN":294,"marginN":2126,"margin":[9.685749999999999,8.647250000000001],"tail":[0.08006993006993006,0.08859265734265734],"lookup":0.8758534322820037,"noTree":0.8652628324056896}}[y], p=x=>one(x*100,1)+'%';
 const metrics=[
  [t('后续点名','Later mentions'),t(a.n+' 家公司',number(a.n)+' issuers'),a.later],
  [t('历史未点名','No prior match'),t(a.nNew+' 家公司',a.nNew+' issuers'),a.novel],
  [t('同一细分行业','Same sub-industry'),t(a.indN+' 家公司',a.indN+' issuers'),a.industry],
  [t('利润率差距','Margin gap'),t(number(a.marginN)+' 家 · 百分点',number(a.marginN)+' issuers · pp'),a.margin,true],
  [t('规模相差超十倍','Over 10× apart'),t('营收或资产','Sales or assets'),a.tail]
 ];
 const row=([name,n,v,decimal])=>'<tr><td>'+name+'<small>'+n+'</small></td><td>'+(decimal?one(v[0],2):p(v[0]))+'</td><td>'+(decimal?one(v[1],2):p(v[1]))+'</td></tr>';
 return '<details class="section resultBlock bizResults" '+(S.basis==='whole'||S.basis==='classic'?'open':'')+'><summary>'+allNames('whole')+' · '+y+' <span class="kpicue">'+p(a.later[0])+' → '+p(a.later[1])+'</span></summary>'+
 '<p>'+t('前十名中能找到多少后来披露的竞争者？每家公司先算找回比例，再对公司取平均。','How many later-named competitors appear in the first ten? We calculate recall for each issuer and average across issuers.')+'</p>'+
 '<table class="bizCompare"><thead><tr><th>'+t('前十名','Top 10')+'</th><th>'+t('原版','Classic')+'</th><th>Azalea</th></tr></thead><tbody>'+metrics.map(row).join('')+'</tbody></table>'+
 '<p>'+t('优先放入历史点名、再用原版补足就能达到 '+p(a.lookup)+'。保留分组和规模约束，只去掉最终的 LightGBM 调整项，找回率为 '+p(a.noTree)+'。','Placing historical matches first and filling with Classic reaches '+p(a.lookup)+'. Removing only the final LightGBM term while keeping the allocation and size adjustment fixed gives '+p(a.noTree)+'.')+'</p>'+
 '<details><summary>'+t('口径与不确定性','Definitions and uncertainty')+'</summary><p>'+
 t('前三行是各自参照名单的平均找回率。第一行共 '+a.links+' 对，增幅的配对 95% 区间为 '+one(100*a.lo,1)+' 到 '+one(100*a.hi,1)+' 个百分点。名字通过规则提取，可能误认或遗漏。历史未点名只表示在可用的竞争段落中没匹配到。'+(y===2026?'2026 年只覆盖已收集到 12 月中旬的后续文件，新关系的样本很小。':'2025 年为开发样本。')+'方案调整时已看过评测结果。', 'The first three rows use mean recall against separate reference sets. The first covers '+number(a.links)+' pairs. Its paired 95% interval for improvement is '+one(100*a.lo,1)+' to '+one(100*a.hi,1)+' percentage points. Name matching can miss or misidentify firms. No prior match means no detected competition mention in the available history. '+(y===2026?'Follow-up is partial through mid-December 2026. The new-pair sample is small.':'2025 is a development sample.')+' These checks informed product design.')+
 '</p><p>'+t('利润率差距为目标公司与前十名同行中位数的绝对差，再对公司取中位数。两种方法均须有至少五家同行有数据。规模差距按公司对计算。自选名单、主题与最新文件目录另行处理。','Margin gap is the median absolute difference between each issuer and its peer median, requiring five or more reported margins in both lists. Size differences use issuer–peer pairs. These results concern dated business lists only.')+'</p></details>'+
 (!S.reader?'<div class="bizIntro">'+action('compareClassic',t('对照原版','Compare with Classic'),{c:'btn',ico:'compare'})+action('openClassic',t('查看原版名单','View Classic'),{c:'link'})+'</div>':'')+'</details>';
}

function results(){
 let examples=[
 [t('薪酬对标','Pay peers'),'3.32','4.67',t('每 10 个推荐平均找回几家企业披露的同行。2024–26 年，共 1,501 份名单。','Matches in ten suggestions against 1,501 pay groups from 2024–26.'),t('从固定的文本、行业和规模规则换成学习排序，平均召回率从 26.73% 提升到 37.47%。差 10.74 个百分点，按企业抽样的 95% 区间为 9.65 到 11.80。固定规则需推荐 18 家才能达到模型推荐 10 家时的平均命中数。网页可逐条核对 2025 和 2026 年的记录，论文另含 2024 年。','Mean list recall rose from 26.73% to 37.47% relative to the fixed text, industry and scale rule. Gain of 10.74 points, paired 95% issuer interval 9.65 to 11.80. The fixed screen needed 18 slots to reach the mean matches of the model’s ten. The explorer shows 2025 and 2026. The full study also includes 2024.')],
 [t('业务主题','Business topics'),'4.85','5.63',t('每 10 个推荐平均与同一主题基金的其他持仓重合几家。2025–26 年，59 个主题，11,679 次查询。','Other positions in the same thematic fund, per ten. 11,679 queries across 59 topics in 2025–26.'),t('固定规则和本系统的平均召回率分别为 23.23% 和 27.33%。差 4.10 个百分点，按主题抽样的 95% 区间为 2.67 到 5.75。只用主题、不用目标公司的学习模型平均命中 5.15 家。先按基金、年份汇总，再对主题等权。对比另一个学习得到的混合排序，召回率优势为 0.35 个百分点。','Mean recall was 23.23% for a fixed topic and firm blend and 27.33% after learning. Gain of 4.10 points, 95% topic interval 2.67 to 5.75. A trained topic-only model gets 5.15 hits. Fund and year means are aggregated with equal topic weights. The gain over a separate learned hybrid is 0.35 recall points.')],
 [t('补全已有名单','Pay group additions'),'38.92%','46.01%',t('后来出现的新名字中，前 10 条建议找回的比例。871 个有新增名字的案例。','Share of newly mapped names recovered in ten slots across 871 cases with additions.'),t('在相同排除条件下，单公司模型为 38.92%。专门学习新增任务后为 44.41%，加入名单相似度后为 46.01%。包括未变公司的全部 1,393 个案例里，每 10 条只命中 0.87 家新增。名称变化可能被当成新增。','With identical exclusions, issuer-only search recovered 38.92%. Retraining for additions gave 44.41%, and including group similarity gave 46.01%. Across all 1,393 cases, including unchanged groups, only 0.87 new names were found in ten suggestions. Renames can mimic additions.')],
 [t('财务对标误差','Financial rank error'),'13.16','9.92',t('营业利润率排名平均相差几个百分位，越小越好。1,481 次比较。','Mean absolute error in margin percentile points across 1,481 cases. Lower is better.'),t('不用旧名单时，学习排序相比固定规则减少 3.24 个百分位的误差，95% 区间为 2.59 到 3.89。另有 523 个案例，同一个财务模型加一个同行指标后，误差从 14.15 降为 11.33。优先沿用可用旧名单，主样本误差为 5.21，用固定规则填补缺口则为 5.30，差异不明确。','Without prior membership, learned search lowers error by 3.24 points, 95% interval 2.59 to 3.89. In a separate 523-case sample, adding one peer feature to an otherwise identical financial model reduced error from 14.15 to 11.33. With available prior groups first, main-sample errors of 5.21 vs 5.30 were not clearly different.')]
 ];
 if(isTopic())examples.unshift(examples.splice(1,1)[0]);
 modal(t('推荐效果怎么样？','How well does it work?'),`<p>${t('用当时可见的信息排序。点开各项，查看它用了什么参照、覆盖多少家公司。','Each comparison uses information available at the cutoff. Open a row to see the reference set and sample size.')}</p>
 ${!S.reader&&(S.basis==='whole'||S.basis==='classic')?bizReport():''}
 ${examples.map(([title,a,b,s,detail])=>`<details class="section resultBlock"><summary>${title} <span class="kpicue">${a} → ${b}</span></summary>
 <div class="resultBody"><div class="twonums"><span>${t('基线','Baseline')} <b>${a}</b></span><span>Azalea <b>${b}</b></span></div>
 <p>${h(s)}</p></div><p>${h(detail)}</p></details>`).join('')}
 ${!S.reader&&S.basis!=='whole'&&S.basis!=='classic'?bizReport():''}
 <p class="fine">${t('主结果用程序对照 SEC 披露，评估范围限于可匹配、可检索的名字。公司自选名单和基金持仓只是不同用途的参照。未证明未来利润预测更准，也未与聊天机器人直接对测。','Programmatic scoring against SEC disclosures, limited to linked, eligible firms. Issuer choices and fund positions serve different purposes. These results do not show superior earnings forecasts or compare against a chatbot.')}</p>
 <div class="line modalfoot">${action('inspect',t('数据和模型','Data & models'),{c:'link',ico:'method'})}${action('preset',t('看一次真实补全','Review a real case'),{v:'reddit',c:'btn solid'})}</div>`);
}
async function copyText(value){
 try{await navigator.clipboard.writeText(value);dismiss();notify(t('已复制','Copied'))}
 catch{modal(t('选择并复制','Select and copy'),'<textarea id="copyManual" readonly rows="4">'+h(value)+'</textarea>');$('copyManual').select()}
}
function dump(){
 const data=[['as_of','focal_cik','focal','focal_10k','measure','focal_value','basis','method','position','peer_cik','company','ticker','available','period_end','annual_sales_usd','peer_value','peer_10k','group_n','measured_n','issuer_percentile','peer_median','later_observed','later_check','group_inputs_cik','business_version','business_source']];
 const log=(ids,key,order,check)=>{
   let group=key==='expand'?S.group:ids;
   let a=stats(group);
   ids.forEach((j,ix)=>{
      let f=C[j];let evidence='';
      if(check&&Audit)evidence=Audit.funds?Audit.funds.filter(x=>x.ids.includes(j)).map(z=>z.u).join(' '):Audit.u?host+Audit.u:'';
      data.push([U.cutoff,C[I].cik,C[I].name,host+C[I].u,S.metric,C[I][S.metric],key,order,ix+1,f.cik,f.name,f.ticker,f.available,f.period,f.rev,f[S.metric],host+f.u,group.length,a.n,a.p,a.md,check&&Audit?.ids.length?+matchId(j):'',evidence,key==='expand'?S.group.map(id=>C[id].cik).join(' '):'',key==='whole'?'Azalea B7':key==='classic'?'Classic':'',key==='whole'?((S.basis===key?D:M)?.named?.has(j)?'competition_mention':'business_retrieval'):'']);
   });
 };
 if(S.view==='expand'){log(S.group,'custom','provided',false);log(activeList(),'expand','contextual',true)}
 else if(S.view==='edit')log(S.group,'custom','provided',false);
 else{
   log(activeList(),S.basis,'ranked',S.proof);
   if(S.view==='compare')log(compareList(),S.other,['sector','prior','custom'].includes(S.other)?'unranked':'ranked',false);
 }
 const cell=x=>{let value=String(x??'');if(typeof x==='string'&&/^\s*[=+@\-]/.test(value))value="'"+value;return '"'+value.replaceAll('"','""')+'"'};
 const csv='\ufeff'+data.map(r=>r.map(cell).join(',')).join('\r\n')+'\r\n';
 let link=document.createElement('a');
 link.download='Azalea-'+C[I].cik+'-'+S.year+'-'+S.view+'.csv';
 link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(link.href),8000);
 dismiss();notify(t('已准备 '+(data.length-1)+' 条记录','Prepared '+(data.length-1)+' records'));
}
async function handle(act,v){
 if(act==='retry')return recover?.();
 if(act==='home')return visit({year:2026,cik:1018724,basis:'whole',other:'pay',metric:'margin',view:'find',proof:false,k:10,group:[],src:'custom'},{jump:true,reset:true});
 if(act==='close')return dismiss();
 if(busy&&['company','choose'].includes(act))cancelUnfinished();
 if(busy&&!['company','pick','year','latest','preset','businessExample','clearLookup','cancelLookup'].includes(act))return;
 switch(act){
   case 'help':return info();
   case 'language':return Scope.active()?Scope.language():visit({lang:l()?'en':'zh'});
   case 'stage':return Scope.active()?Scope.goStage(v):visit({view:v,proof:false},{jump:true});
   case 'preset':return startPreset(v);
   case 'businessExample':return Scope.open(+v,S.year);
   case 'appleCompare':return visit({year:2026,...presets.apple,k:10,metric:'margin',view:'compare',proof:false},{jump:true});
   case 'company':return choose('company');
   case 'choose':return choose('basis');
   case 'alternative':return choose('alternative');
   case 'scopeInfo':return Scope.info();
   case 'latest':
     if(!busy&&S.reader==='latest'){dismiss();return focusInput('latest')}
     return Scope.open(S.cik,S.year,{focus:'latest'});
   case 'clearLookup':if($('look')){$('look').value='';$('look').focus();runCombo()}return;
   case 'cancelLookup':return closePicker(true);
   case 'year':return checkDate(+v);
   case 'filings':{dismiss();return Scope.open(S.cik,S.year)}
   case 'pick':return selectItem(v);
   case 'showCompany':if(combo?.type==='company'&&combo.items[combo.idx])return selectItem(combo.items[combo.idx][0]);return;
   case 'k':return visit({k:+v});
   case 'compareNow':return visit({view:'compare',proof:false},{jump:true});
   case 'toggle':return toggleMember(+v);
   case 'memberRemove':return toggleMember(+v,true);
   case 'detail':return detail(+v);
   case 'detailB':return detail(+v,true);
   case 'swapCompany':return moveToStudy(C[+v].cik,S.year,{basis:'whole',other:'pay'});
   case 'fullset':return fullset(v);
   case 'groupType':return groupType();
   case 'editList':return choose('member');
   case 'pasteList':return pasteList();
   case 'seed':return seed(v);
   case 'batchAdd':{let r=resolveBatch();if(r.n)return visit({group:r.group,src:'custom',view:'edit',proof:false},{msg:t('已添加 '+r.n+' 家',r.n+' added'),jump:true});return}
   case 'expand':return visit({view:'expand',basis:'pay',proof:false},{jump:true});
   case 'proof':return visit({proof:!S.proof});
   case 'auditDetails':return auditDetails();
   case 'metricInfo':return metricInfo();
   case 'payInfo':return payInfo();
   case 'inspect':return inspect();
   case 'compareClassic':return visit({basis:'whole',other:'classic',view:'compare',proof:false},{jump:true});
   case 'openClassic':return visit({basis:'classic',other:'whole',view:'find',proof:false},{jump:true});
   case 'results':return results();
   case 'tools':return toolsModal();
   case 'csv':return dump();
   case 'screen':return screen();
   case 'screenPick':return visit({cik:C[+v].cik,basis:'pay',metric:'margin',other:'sector',view:'find',proof:false},{jump:true});
   case 'copyWord':return copyText(v);
   case 'copyCurrent':return copyText(location.href);
   case 'copyView':return copyText(location.href.split('#')[0]+makeHash());
 }
}
document.addEventListener('click',e=>{
 let target=e.target.closest('button[data-act]');
 if(!target){let row=e.target.closest('tr[data-j]');if(row&&!busy)detail(+row.dataset.j);return}
 if(target.disabled)return;
 handle(target.dataset.act,target.dataset.id).catch(err=>{console.warn('Action not completed',err);notify(t('请再试一次。','Please try again.'))});
});
document.addEventListener('input',e=>{
 if(e.target.id==='look'&&combo)runCombo();
 if(e.target.id==='batch')resolveBatch();
});
document.addEventListener('change',e=>{if(e.target.id==='metric')visit({metric:e.target.value})});
document.addEventListener('keydown',e=>{
 if(e.isComposing||e.keyCode===229)return;
 if(e.key==='Escape'&&$('inlinePicker')){e.preventDefault();closePicker(true);return}
 if(e.key==='Escape'&&$('dialog').open){e.preventDefault();dismiss();return}
 if(e.target.id==='look'&&combo&&combo.items.length){
   if(e.key==='Enter'){e.preventDefault();selectItem(combo.items[combo.idx][0]);return}
   if(!['ArrowDown','ArrowUp'].includes(e.key))return;
   e.preventDefault();$('choice'+combo.idx)?.classList.remove('hot');
   combo.idx=(combo.idx+(e.key==='ArrowDown'?1:-1)+combo.items.length)%combo.items.length;
   syncLookupButton();let row=$('choice'+combo.idx);row.classList.add('hot');row.scrollIntoView({block:'nearest'});$('look').setAttribute('aria-activedescendant',row.id);
 }else if(!$('dialog').open&&((e.key==='/'&&e.target.id!=='look')||((e.metaKey||e.ctrlKey)&&e.key==='k'))&&(U||Scope.active())){
   cancelUnfinished();
   if(combo?.type==='company'){e.preventDefault();$('look').focus();$('look').select();return}
   e.preventDefault();choose('company');
 }
});
// The dated research rank blocks are read only by the host. This separate, later
// directory owns lookups and fresh business comparisons in both clients.
function createDirectory(o) {
 const g=k=>document.getElementById(k), root=g('main');
 const t=(z,en)=>o.cn()?z:en;
 const h=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const number=x=>x.toLocaleString('en-US');
 const key=x=>String(x??'').normalize('NFKD').toUpperCase().replace(/[^A-Z0-9\u3400-\u9FFF]+/g,'');
 const trimSuffix=x=>x.replace(/(?:INCORPORATED|CORPORATION|LIMITED|HOLDINGSINC|HOLDINGSCORP|GROUPINC|PLC|INC|CORP|LTD|LLC|HOLDINGS)$/,'');
 const aliases={1876042:['Circle','Circle Internet','Circle USDC'],1679788:['Coinbase','Coinbase Global','币库'],1783879:['Robinhood','Robinhood Markets','罗宾汉'],731766:['United Health','United Healthcare','UnitedHealth Group','联合健康','联合健康集团','联合医疗','聯合健康'],
  1755672:['Corteva Agriscience','科迪华','科迪華'],1045810:['英伟达','英偉達','辉达','輝達'],
  1046179:['TSMC','Taiwan Semiconductor','Taiwan Semi','台积电','台積電','台湾积体电路制造','台灣積體電路製造'],
  2023554:['SanDisk','San Disk','闪迪','閃迪'],1289419:['晨星','晨星公司'],2021728:['Cerebras','Cerebras Systems'],
  320193:['苹果','蘋果'],789019:['微软','微軟'],1018724:['亚马逊','亞馬遜'],1652044:['Google','谷歌'],
  1326801:['Facebook','脸书'],1318605:['特斯拉'],1065280:['奈飞'],1713445:['红迪'],2488:['超威半导体'],51143:['国际商业机器'],
  723125:['Micron','美光','美光科技'],19617:['JP Morgan','JPMorgan','摩根大通'],50863:['英特尔'],1067983:['伯克希尔','Berkshire'],
  1065088:['eBay'],1730168:['Broadcom','博通'],1341439:['甲骨文'],93410:['雪佛龙'],200406:['强生']};
 aliases[320187]=['耐克','Nike']; aliases[1065280].push('网飞','網飛','Netflix');aliases[1018724].push('Amazon','亚马逊');
 const intro=[320193,1018724,1065280,320187,1045810,1876042,1679788,1783879,731766,2023554,1755672,1046179,1289419,2021728,789019,1652044,1326801,19617,1318605,723125];
 let meta,records=[],map=new Map(),bucketCache=new Map(),ticket=0,current=null,stack=[],pairs=[],readyPromise,origin=2026;
 const dataUri=(s)=>{const q=atob(s),b=new Uint8Array(q.length);for(let i=0;i<q.length;i++)b[i]=q.charCodeAt(i);return b};
 async function inflate(raw){return await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).json()}
 async function preload(){
   const packet=await inflate(dataUri(g('issuerIndex').textContent.trim()));
   meta=packet.meta;
   if(!/^[a-f0-9]{12}$/.test(meta.signature)||meta.total!==packet.entries.length)throw Error('Issuer index mismatch');
   for(const row of packet.entries){
     const [id,name,tickers,old,sic,desc,d25,d26,market,doc,family,section,peerCount,joint,bucket]=row;
     const names=[name,...(aliases[id]||[])].map(key).filter(Boolean);
     const r={id,name,tickers,old,sic,desc,dates:{2025:d25,2026:d26},market,doc,family,section,peerCount,joint,bucket,
       words:names,alt:old.map(key),codes:tickers.map(key),simple:names.map(trimSuffix).filter(v=>v.length>=3)};
     records.push(r);map.set(id,r);
   }
   return true;
 }
 function init(){return readyPromise||(readyPromise=preload().catch(()=>false))}
 const byId=id=>map.get(+id);
 const included=(r,y)=>r?.dates[y]?.[0]==='ok';
 const matchYear=(r,y)=>included(r,y)?y:included(r,4051-y)?4051-y:0;
 const label=r=>r.tickers[0]||('CIK '+r.id);
 const brand={731766:'UnitedHealth Group Inc.',1045810:'NVIDIA Corp.',2023554:'SanDisk Corp.',1046179:'Taiwan Semiconductor Manufacturing Co.',1876042:'Circle Internet Group, Inc.',1783879:'Robinhood Markets, Inc.',1679788:'Coinbase Global, Inc.',2021728:'Cerebras Systems, Inc.'};
 const cleanName=r=>{
   if(brand[r.id])return brand[r.id];
   let n=o.pretty(r.name).replace(/\/(De|Md|Nv|Ny|Ca|Pa|Fl)\/?$/i,'').trim().replace(/^Bitgo\b/i,'BitGo');
   const code=r.tickers[0]||'';
   if(/^[A-Z]{2,5}$/.test(code)&&n.split(/[\s.,]/)[0].toUpperCase()===code&&r.name.startsWith(code))n=code+n.slice(code.length);
   return n;
 };
 const secLink=r=>'https://www.sec.gov/edgar/browse/?CIK='+r.id;
 function safeUri(r,doc=r.doc) {
    if(!doc||!/^\d{10}-\d{2}-\d{6}$/.test(doc[2]))return secLink(r);
    const page=/^[a-z0-9_-][a-z0-9_.-]*\.(?:htm|html|txt)$/i.test(doc[3]||'')&&!doc[3].includes('..')?doc[3]:doc[2]+'-index.htm';
    return 'https://www.sec.gov/Archives/edgar/data/'+r.id+'/'+doc[2].replace(/-/g,'')+'/'+page;
 }
 const external=(url,caption)=>`<a href="${h(url)}" target="_blank" rel="noopener noreferrer">${h(caption)}</a>`;
 const group=r=>meta.groupDefs[r.family]||null;
 const groupTitle=r=>{let a=group(r);return a?t(a[2],a[1]):r.family?'SIC '+r.sic:t('非金融企业','Operating companies')};
 const dec=(r,y)=>r.dates[y];
 function reason(r,y,short=false){
   const [flag,date,field]=dec(r,y),code=field||r.sic;
   const why={
    ok:t('可查看当期排名','Available in this study'),
    sic:short?t('当期排除 SIC '+code,'SIC '+code+' excluded'):t('本期行业代码为 SIC '+code+'。原研究未纳入行业代码以 6 开头的公司。','The filing uses SIC '+code+'. The historical study excluded companies with SIC codes starting with 6.'),
    joint:short?t('多家企业联合申报','Joint filing'):t('同一份 10-K 含多个申报主体。原研究只取单一主体，避免混用财务数字。','This 10-K covers multiple registrants. The study required a single issuer to keep financial statements separate.'),
    address:short?t('非美国业务地址','Non-US business address'):t('年报的业务地址在美国之外，不符合原研究范围。','The business address was outside the US scope of the study.'),
    amount:short?t('缺少可比财务字段','Missing financial fields'):t('没有取到可比的美元营收或资产字段。缺值没有按零计。','A comparable USD revenue or asset value could not be matched. Missing values were not treated as zero.'),
    small:short?t('未达金额门槛','Below size cutoff'):t('当年营收或资产低于 1,000 万美元的研究门槛。','Annual revenue or assets fell below the study’s $10M threshold.'),
    archive:short?t('原资料库缺业务正文','Item 1 missing in archive'):t('公司已提交 10-K，但原文本库没有可用的 Item 1 业务正文。','A 10-K was filed. Its Item 1 business text was unavailable in the study archive.'),
    short:short?t('原业务正文不足 100 词','Short Item 1 text'):t('原文本库里的业务正文不足 100 词。','The original Item 1 extract contained fewer than 100 words.'),
    foreign:short?t('按 '+field+' 申报','Files '+field):t('这家公司按 '+field+' 申报。原研究只接收 10-K。','The issuer files '+field+'. The historical study used US 10-Ks.'),
    later:short?t('10-K 晚于截止日','10-K filed after cutoff'):t('在当期窗口没有符合条件的 10-K。后续一份提交于 '+date+'。','No eligible 10-K in this window. A later one was filed on '+date+'.'),
    ipo:short?t('招股书晚于截止日','Prospectus after cutoff'):t('在截止日之前未匹配到当期 10-K。招股书提交于 '+date+'。','No eligible 10-K was matched before the cutoff. The prospectus was filed on '+date+'.'),
    old:short?t('10-K 在时间窗外','Older filing'):t('这份 10-K 早于当期一年窗口。','The matched 10-K predates this one-year window.'),
    outside:t('10-K 未通过当期报表筛选','10-K outside the statement sample'),
    records:t('报表缺少年度标记或行业信息','Missing annual or industry fields'),
    none:t('本期未匹配到合格 10-K','No eligible 10-K matched for this period')
   };
   return why[flag]||why.none;
 }
 function find(q,limit=22){
   let val=key(q); if(!val&&String(q).trim())return [];
   if(!val)return intro.map(byId).filter(Boolean).slice(0,limit);
   let res=[],digits=val.replace(/^CIK/,'').replace(/^0+/,'');
   for(let r of records){
     let p=r.codes.includes(val)||String(r.id)===digits?-3:r.words.includes(val)?-2:r.simple.includes(val)?-1:
      r.words.some(n=>n.startsWith(val))?0:r.codes.some(n=>n.startsWith(val))?1:
      val.length>=3&&r.alt.includes(val)?2:r.words.some(n=>n.includes(val))?3:
      val.length>=3&&r.alt.some(n=>n.includes(val))?4:9;
     if(p<9)res.push([p,r]);
   }
   return res.sort((a,b)=>a[0]-b[0]||(b[1].peerCount>0)-(a[1].peerCount>0)||a[1].name.length-b[1].name.length||a[1].id-b[1].id).slice(0,limit).map(x=>x[1]);
 }
 function options(q,year,market=false,limit=30){
   return find(q,limit).map(r=>{
     const y=matchYear(r,year);
     const business=(S.reader==='latest'&&S.manualLatest&&r.peerCount)||!y;
     let detail=business?(r.peerCount?t('最新业务同行','Latest business peers'):t('仅有收录信息','Coverage only')):
       y!==year?t('切换至 '+y,'Switch to '+y):
       included(r,4051-year)?t('2025、2026 可用','2025 & 2026'):t('仅 '+year,year+' only');
     if(!business&&market&&(y!==2025||!r.market))detail+=' · '+t('整体业务与规模','Business & size');
     return [(business?'e':'m')+r.id,cleanName(r),label(r)+' · '+detail,false];
   });
 }
 function select(code,y){
   let r=byId(code.slice(1));
   if(!r)return;
   if(code[0]==='e'||!matchYear(r,y))return open(r.id,y,{manualLatest:S.reader==='latest'&&S.manualLatest,changes:{basis:'whole',other:'pay'}});
   const changes=r.id!==S.cik||S.reader?{basis:'whole',other:'pay'}:{};
   return o.toStudy(r.id,matchYear(r,y),changes);
 }
 async function readPeers(r){
   if(!r.peerCount)return [];
   const n=r.bucket;
   if(!Number.isInteger(n)||n<0)throw Error('Bad block');
   if(!bucketCache.has(n)){
      const b=g('ext-'+n);
      let data;
      if(b)data=dataUri(b.textContent.trim());
      else{
        if(location.protocol==='file:')throw Error('Missing embedded content');
        data=await loadAsset('./coverage/'+meta.signature+'/p'+n+'.bin');
      }
      let v=await inflate(data);
      if(!v[r.id])throw Error('Unmatched block');
      bucketCache.set(n,v);if(bucketCache.size>6)bucketCache.delete(bucketCache.keys().next().value);
   }
   const list=bucketCache.get(n)[r.id];
   if(!list||list.length!==r.peerCount||list.some(z=>!map.has(z[0])||z[0]===r.id||map.get(z[0]).family!==r.family))throw Error('Inconsistent research list');
   return list;
 }
 const btn=(act,text,id='',cl='')=>`<button type="button" class="xact ${cl}" data-lookup="${act}" data-who="${h(id)}">${h(text)}</button>`;
 function modelRows(r){
   return [2026,2025].map(year=>{
      let dy=dec(r,year), ready=included(r,year);
      let link=dy[3]&&dy[1]&&+dy[1].replaceAll('-','')<=year*10000+331?external(safeUri(r,['','',dy[3],'']),dy[1]):'';
      return `<div class="xdate"><strong>${year}-03-31</strong><div>${ready?btn('model',t('打开历史排名','Open study results'),year):h(reason(r,year))} ${link}</div></div>`;
   }).join('');
 }
 function about(r){
   let a=group(r), note= r.family?t('只比较同组公司，组外即使有相似业务也不会入选。','Only firms in this group qualify, even when other groups offer similar products.'):t('这里比较 SIC 不以 6 开头的企业。不同代码的公司只要业务描述足够相似，也可以入选。','This group covers issuers outside SIC 6xxx. Similar products can connect companies with different industry codes.');
   if(a)note+=" "+t(a[4],a[3])+' · SIC '+a[0].replaceAll(' ', ', ');
   let why=t('存款是银行的资金来源，保险公司用保费承担赔付，投资服务公司可能靠管理费或订阅费经营。直接比较杠杆和利润率容易误导，所以先在业务模式相近的组里比较。','Banks fund lending with deposits. Health insurers collect premiums and pay claims. Investment services can earn advisory or subscription fees. Leverage and margins have different meanings across these businesses.');
   return `<details class="xguide"><summary>${h(groupTitle(r))} <span>${t('为什么这样分组？','Why this group?')}</span></summary>
   <p>${h(note)}</p>${r.family?'<p>'+why+'</p>':''}
   <p>${t('按业务单词、短语和产品服务描述的 TF-IDF 余弦相似度排序，同业代码相近会加分。原研究里的主题和薪酬模型没有参与这份排名。','Matches use TF-IDF cosine similarity for words, phrases and operating descriptions, with a bonus for similar SIC codes. The historical topic and pay models do not rank this list.')}</p>
   <p>${t('业务同行范围','Business peer coverage')} · ${number(meta.withPeers)} ${t('家公司有业务同行，使用截至','companies with matches from filings collected through')} ${meta.asOf}${t(' 的资料。不同公司报告期可能不同。','. Reporting periods vary.')}</p></details>`;
 }
 function support(r,y,expanded=false){
   const years=[2025,2026].filter(year=>included(r,year));
   const when=years.length===2?t('2025、2026','2025 & 2026'):years.length?t(years[0]+' 年',String(years[0])):t('暂无','Unavailable');
   const heading=S.reader==='gap'?t('查看两个年份的收录详情','Check coverage for both years'):t('历史排名','Historical study')+' · '+when;
   return `<details class="xavailability" ${expanded?'open':''}><summary>${h(heading)}</summary>
    ${modelRows(r)}
    <p>${t('每年 3 月 31 日重新取过去一年的报告，两年各有 2,531 和 2,291 家，2,100 家两年都有。','Each March 31 cutoff uses the previous year of filings. The study covers 2,531 issuers in 2025 and 2,291 in 2026, with 2,100 in both.')}</p>
    </details>`;
 }


 function passage(r,key,text){
    text=text.replace(/[\u0080-\u009F]/g,c=>c==='\u0095'?'•':' ');
    let lower=text.toLowerCase(),word=key.toLowerCase(),start=lower.indexOf(word);
    while(start>=0&&(/[a-z0-9]/.test(lower[start-1]||'')||/[a-z0-9]/.test(lower[start+word.length]||'')))start=lower.indexOf(word,start+1);
    let snippet=start<0?h(text):h(text.slice(0,start))+'<mark>'+h(text.slice(start,start+key.length))+'</mark>'+h(text.slice(start+key.length));
    let url=safeUri(r),fragment=text.split(' ').slice(2,12).join(' ');
    return `<div class="xsource"><div><strong>${h(label(r))}</strong> ${external(url+'#:~:text='+encodeURIComponent(fragment).replaceAll('-','%2D'),r.doc[1]+' · '+r.section)} <span>${r.doc[0]}</span></div><blockquote lang="en">…${snippet}…</blockquote></div>`;
 }
 function specialNote(r,c){
    if(!((r.id===1876042&&c.id===1679788)||(r.id===1679788&&c.id===1876042)))return '';
    const u='https://www.sec.gov/Archives/edgar/data/1876042/000187604226000062/crcl-20251231.htm#:~:text=Collaboration%20Agreement%2C%20dated%20August%2018%2C%202023';
    return `<p class="xcaveat">${t('两家公司签过 USDC 合作协议，共同用词也可能来自合作。','The companies have a USDC collaboration agreement. Shared language can also reflect that relationship.')} ${external(u,t('Circle 年报 · 附件 10.1','Circle 10-K · Exhibit 10.1'))}</p>`;
 }
 function rows(r,list){
   return list.map(([id,words,u,v,values],i)=>{
     const c=byId(id);
     const sic=values[3]===1000?t('同一四位行业代码','Same four-digit SIC'):values[3]===400?t('同一三位行业代码','Same three-digit SIC'):t('跨行业代码','Different SIC prefixes');
     return `<details class="xpair"><summary>
       <span class="xno">${String(i+1).padStart(2,'0')}</span>
       <span class="xfname"><b>${h(cleanName(c))}</b><small>${h(label(c))} · SIC ${h(c.sic)}</small></span>
       <span class="xterms" lang="en">${words.slice(0,3).map(w=>`<span>${h(w)}</span>`).join('')}</span>
       <span class="xarrow" aria-hidden="true">${icon('down',18)}</span>
      </summary><div class="xinside">
       ${specialNote(r,c)}<div class="xquote">${passage(r,words[0],u)}${passage(c,words[0],v)}</div>
       <div class="xmore"><span>${sic} · ${t('共同用词','Shared terms')} · ${h(words.join(', '))}</span> ${btn('other',t('查看 ','Explore ')+label(c),id)}</div>
      </div></details>`;
   }).join('');
 }
 const studyYear=()=>current?matchYear(current,origin):0;
 const studyCount=y=>meta.byYear?.[String(y)]?.ok||(y===2025?2531:2291);
 const title=()=>cleanName(current);
 const question=()=>S.reader==='gap'?t('这家公司有哪些可用结果？','Which results are available?'):
   current.peerCount?t('哪些公司的业务与它相近？','Which companies have similar businesses?'):t('查看公司收录情况。','Check company coverage.');
 const sourceLink=()=>current.doc?external(safeUri(current),current.doc[1]+' · '+current.doc[0]):external(secLink(current),t('SEC 档案','SEC filings'));
 function second(){
   const label0=t('按什么找同行','Comparison basis');
   const description=S.reader==='gap'?t('历史排名','Historical study'):current.peerCount?t('业务同行','Business peers'):t('收录说明','Coverage');
   if(studyYear()&&U)return selector('choose',label0,description,'sliders');
   const name=current.peerCount&&S.reader==='latest'?groupTitle(current):t('查看年度收录情况','Check date coverage');
   return `<button type="button" class="selector scopeSelector" data-act="scopeInfo" aria-expanded="false" aria-controls="scopeDetails">
     <span class="inputicon">${icon('sliders',22)}</span><span class="field"><span>${h(description)}</span><strong>${h(name)}</strong></span>${icon('help',18)}</button>`;
 }
 function info(){
   const node=root.querySelector(S.reader==='latest'&&current.peerCount?'.xguide':'.xavailability');
   if(node){node.open=!node.open;syncInfo();if(node.open)node.scrollIntoView({block:'nearest'})}
 }
 function syncInfo(){
   const b=root.querySelector('.scopeSelector');
   if(b)b.setAttribute('aria-expanded',String(!!root.querySelector(S.reader==='latest'&&current?.peerCount?'.xguide[open]':'.xavailability[open]')));
 }
 root.addEventListener('toggle',ev=>{if(current&&ev.target.closest?.('#scopeDetails'))syncInfo()},true);
 function goStage(v){
   if(v==='find'){window.scrollTo({top:0,behavior:'instant'});return}
   if(studyYear())return o.toStudy(current.id,studyYear(),{view:v});
 }
 function currentLink(id,yr,dated=S.reader==='gap'){
   let v=new URLSearchParams([['lang',o.cn()?'zh':'en'],['year',String(yr)],[dated?'cik':'explore',String(id)]]);
   if(dated)v.set('dated','1');
   if(S.basis!=='whole')v.set('basis',S.basis);
   if(S.other!=='sector')v.set('other',S.other);
   if(S.k!==10)v.set('k',String(S.k));
   if(S.metric!=='margin')v.set('metric',S.metric);
   return '#'+v.toString();
 }
 function leave(){
   ticket++;
   current=null;stack=[];pairs=[];
 }
 function language(){
   const pinned=root.querySelector('.xpair[open]')?.querySelector('[data-lookup="other"]')?.dataset.who;
   return open(current.id,origin,{lang:o.cn()?'en':'zh',dated:S.reader==='gap',language:true,pinned,scroll:window.scrollY,focus:'language'});
 }
 function datedView(r,y) {
   const opposite=4051-y,other=included(r,opposite);
   const when=dec(r,y),valid=when[3]&&when[1]&&when[1]<=y+'-03-31';
   const filing=valid?external(safeUri(r,['','',when[3],'']),t('当期文件 ','Filing ')+when[1]):external(secLink(r),t('SEC 档案','SEC filings'));
   const quick=other?btn('model',t('查看 '+opposite+' 年排名','See '+opposite+' results'),opposite,'filled'):'';
   const fresh=r.peerCount?btn('latest',t('查看最新业务同行','See latest business peers'),r.id,other?'outlined':'filled'):'';
   return `<section class="card gapPanel" aria-labelledby="issuerName">
      <div class="xsub"><b class="eyetag">${h(label(r))}</b> <span>${h(dateName(y))}</span>${filing}</div>
      <h2 id="issuerName">${h(cleanName(r))}</h2>
      <p class="gapCopy"><strong>${t('本期没有历史排名。','No historical ranking for this date. ')}</strong>${h(reason(r,y))}</p>
      <div class="gapOptions">${quick}${fresh}${!quick&&!fresh?btn('search',t('查找其他公司','Find another company'),'','outlined'):''}</div>
      <div class="xbrief" id="scopeDetails">${support(r,y)}</div>
   </section>`;
 }
 function body(r,year){
    const file=sourceLink();
   let none=!r.section?t('目录里有这家公司，暂时没有足够的业务正文用来可靠比较。','This issuer is in the directory. There is too little usable business text for this comparison.'):t('在同一范围内没找到达到文本要求的同行。','No eligible match met the text threshold within this group.');
   if(!r.section){
      if(['6770','6189','6726'].includes(r.sic))none=t('该类申报主体未纳入业务比较，仍可查看 SEC 记录。','This type of filing entity is outside the business comparison.');
      else if(!r.doc||r.doc[0]<'2025-04-01')none=t('没有找到 2025-04-01 至 '+meta.asOf+' 的可用年报或招股文件。','No usable annual or offering document was found from April 1, 2025 through '+meta.asOf+'.');
      else if(r.doc[1]==='40-F')none=t('已找到 40-F 年报，但没有可靠识别出可比的业务附件内容。','A 40-F was found, but a suitable business exhibit could not be verified.');
      else if(r.joint)none=t('这份联合申报没有可单独用于该主体的业务正文。','This joint filing lacks a separate business comparison for this registrant.');
   }
   let note=!r.section?'':r.joint?t('这份年报含多个申报主体，仅用业务介绍，不混合财务数字。','This joint report is used only for business text. Financial statements are kept separate.'):r.doc&&['424B4','S-1','F-1','10-12B','10-12G'].includes(r.doc[1])?t('这里用的是招股或注册文件，尚未使用年度 10-K。','This comparison uses a prospectus or registration statement.'):r.doc&&r.doc[1]==='40-F'?t('业务原文来自 40-F 的年度信息表附件。','Business descriptions are drawn from the annual information form attached to this 40-F.'):r.doc&&r.doc[1]==='20-F'?t('业务原文来自境外发行人的 20-F 年报。','Source material comes from the issuer’s 20-F.'):'';
   const gap=!r.peerCount;
   let tag=r.sic&&r.sic!=='0000'?'SIC '+h(r.sic):'CIK '+r.id;
   return `<section class="card coverageSummary" aria-labelledby="issuerName">
    <div class="xsub xhead"><b class="eyetag">${h(label(r))}</b>
      <h2 id="issuerName">${h(cleanName(r))}</h2>
      <span>${tag}</span> ${file}
    </div>
    ${note?'<p class="xnote">'+h(note)+'</p>':''}
    <div class="xbrief" id="scopeDetails">${!gap?about(r):''}${support(r,year)}</div>
   </section>
   <section id="pairContent" class="listSec" aria-live="polite">
    ${!gap?'<p class="xwait" role="status">'+t('正在读取同行…','Loading business peers…')+'</p>':'<div class="card xnone">'+none+' '+external(secLink(r),t('查看 SEC 记录','Open SEC records'))+'</div>'}
   </section>`;
 }
 async function open(id,year=o.year(),opts={}){
   const r=byId(id);if(!r)return;
   const y=year===2025?2025:2026,dated=!!opts.dated&&!included(r,y);
   const tok=++ticket,transition=++lastTicket;
   const navigating=!!(current||U)&&!opts.restore&&!opts.language&&!opts.retry;
   const before=current;
   const lang=opts.lang==='en'||opts.lang==='zh'?opts.lang:S.lang;
   const settings=opts.changes||{};
   const nextStudy=matchYear(r,y);
   const k=[5,10,20].includes(settings.k)?settings.k:S.k;
   const metric=['margin','roa','rev'].includes(settings.metric)?settings.metric:S.metric;
   const whitelisted=s=>typeof s==='string'&&/^[a-z0-9_-]{1,40}$/.test(s);
   const basis=whitelisted(settings.basis)?settings.basis:opts.restore?'whole':S.basis;
   const other=whitelisted(settings.other)?settings.other:opts.restore?'sector':S.other;
   dismiss();clearPending();busy=false;
   g('wait').hidden=true;g('warn').hidden=true;g('notice').hidden=true;
   if(opts.peer&&before&&before.id!==id){
      stack.push({id:before.id,year:origin,scroll:window.scrollY,pinned:String(id)});
      if(stack.length>20)stack.shift();
   }else if(!opts.back&&!opts.language&&!opts.retry)stack=[];
   current=r;origin=y;pairs=[];
   const manualLatest=!!(opts.focus==='latest'||opts.manualLatest||(!dated&&(opts.language||opts.retry||opts.peer||opts.back)&&S.manualLatest));
   S={cik:r.id,year:y,lang,manualLatest,reader:dated?'gap':'latest',view:'find',basis,k,metric,other,group:[],src:'custom',proof:false};
   C=[];I=-1;F=null;D=null;M=null;L=null;Audit=null;
   if(!nextStudy||U?.y!==nextStudy)U=null;
   const stale=()=>tok!==ticket||transition!==lastTicket||current!==r;
   document.documentElement.lang=o.cn()?'zh-Hans':'en';
   const name=dated?t('历史排名','Historical study'):r.peerCount?t('业务同行','Business peers'):t('收录说明','Coverage');
   document.title='Azalea · '+cleanName(r)+' · '+(dated?y+' · ':'')+name;
   commitHash(currentLink(id,y,dated),navigating);
   header();
   root.innerHTML=`<div class="wrap">${topFields()}<div id="filingView" data-cik="${r.id}" data-scope="${S.reader}">
      ${stack.length?'<div class="peerTrail">'+btn('back',t('返回 ','Back to ')+label(byId(stack[stack.length-1].id)))+'</div>':''}
      ${dated?datedView(r,y):body(r,y)}
    </div></div>`;
   if(!opts.language)showUpdate();
   root.setAttribute('aria-busy','false');
   g('foot').innerHTML=`<div class="wrap line foot"><span>${t('SEC 公开文件','Public SEC filings')}</span><div class="line">
     ${action('inspect',t('数据和算法','Data & models'),{c:'link'})}
     ${location.protocol==='file:'?'':action('copyCurrent',t('复制链接','Copy link'),{c:'link'})}</div></div>`;
   g('live').textContent=cleanName(r)+', '+name+', '+(dated?dateName(y):meta.asOf);
   if(!opts.language&&!opts.retry)window.scrollTo({top:0,behavior:'instant'});
   focusInput(opts.focus||'company');
   if(nextStudy&&!U){
     block(nextStudy,'firms').then(u=>{
       if(stale()||u.y!==nextStudy)return;
       U=u;
       const b=g('basisField');
       if(b&&!b.querySelector('#inlinePicker'))b.innerHTML=second();
     }).catch(()=>{});
   }
   if(dated||!r.peerCount)return;
   try{
     const results=await readPeers(r);if(stale())return;
     pairs=results;
     g('pairContent').innerHTML=`<div class="xresults"><div><h2>${t('业务同行','Business peers')} <span class="count">${pairs.length}</span></h2>
       <p>${t('点开一行，对照双方文件中的高亮词。','Open a row to compare the highlighted term in both filings.')}</p></div>
       ${btn('export',t('导出 CSV','Export CSV'),'','outlined')}</div>
       <div class="xpairs card readyPeers"><div class="xcolumns" aria-hidden="true"><span>#</span><span>${t('公司','Company')}</span><span>${t('共同用词','Shared terms')}</span><span></span></div>${rows(r,pairs)}</div>
       <p class="xdisclaimer">${t('合作伙伴也可能用相似的业务描述，建议结合原文判断竞争关系。','Partners can use similar language. Check the filings before inferring direct competition.')}</p>`;
     if(opts.pinned)root.querySelector('[data-lookup="other"][data-who="'+Number(opts.pinned)+'"]')?.closest('details')?.setAttribute('open','');
     if(opts.scroll)window.scrollTo({top:opts.scroll,behavior:'instant'});
   }catch(_){
     if(!stale())g('pairContent').innerHTML=`<div class="card xnone">${t('未能读取证据，请重试。','Evidence unavailable. Please retry.')} ${btn('retry',t('重试','Retry'))}</div>`;
   }
 }
 function exportPairs(){
    const r=current;
    if(!r||!pairs.length)return;
    const safe=v=>{let s=String(v??'');return '"'+(/^[\s]*[=+@-]/.test(s)?"'":'')+s.replace(/"/g,'""')+'"'};
    let cells=[['scope','through','issuer','issuer_cik','issuer_ticker','issuer_sic','issuer_form','issuer_date','issuer_section','issuer_url','rank','peer','peer_cik','peer_ticker','peer_sic','peer_form','peer_date','peer_section','peer_url','shared_words','issuer_excerpt','peer_excerpt']];
    function company(x){return [x.name,x.id,x.tickers.join(' '),x.sic,x.doc[1],x.doc[0],x.section,safeUri(x)]}
    pairs.forEach(([id,keys,u,v],i)=>cells.push(['Business text / '+groupTitle(r),meta.asOf,...company(r),i+1,...company(byId(id)),keys.join(' | '),u,v]));
    const csv='\uFEFF'+cells.map(a=>a.map(safe).join(',')).join('\r\n')+'\r\n';
    let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.download='Azalea-business-'+r.id+'.csv';root.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
 }
 root.addEventListener('click',async e=>{
   const pair=e.target.closest('.xpair>summary')?.parentElement;
   if(pair&&!pair.open)requestAnimationFrame(()=>{
      if(!pair.open||!pair.isConnected)return;
      const box=pair.getBoundingClientRect();
      const delta=Math.min(box.top-14,box.bottom-window.innerHeight+14);
      if(delta>0)window.scrollBy({top:delta,behavior:'instant'});
   });
   const b=e.target.closest('button[data-lookup]');if(!b||!current)return;
   const id=current.id;
   switch(b.dataset.lookup){
    case 'search':choose('company');break;
    case 'model':o.toStudy(id,+b.dataset.who,{},{date:true});break;
    case 'latest':open(id,origin,{focus:'latest'});break;
    case 'retry':open(id,origin,{retry:true});break;
    case 'back':{const p=stack.pop();if(p)open(p.id,p.year,{back:true,scroll:p.scroll,pinned:p.pinned});break}
    case 'other':open(+b.dataset.who,origin,{peer:true});break;
    case 'export':exportPairs();break;
   }
 });
 function fromUrl(){return Number(new URLSearchParams(location.hash.slice(1)).get('explore'))||0}
 return {init,find,byId,select,matchYear,open,leave,options,reason,included,fromUrl,rows:()=>records.length,
   active:()=>!!current,count:()=>meta?.withPeers||0,studyYear,studyCount,language,question,title,ticker:()=>label(current),second,goStage,info,sourceLink};
}
// The header, date control, search and primary result surface share one route.
// Only the historical view can access financial or model-dependent actions.
const Scope=createDirectory({cn:l,year:()=>S.year,pretty:clsShort,toStudy:moveToStudy});
function commitHash(hash,push=false){
  try{if(location.hash!==hash)history[push?'pushState':'replaceState'](null,'',hash)}catch{}
}
function focusInput(key){
  const el=key==='year'?document.querySelector('#main [data-act="year"][aria-pressed="true"]'):
    document.querySelector('#main [data-act="'+key+'"]');
  pageFocus='';(el||$('main')).focus({preventScroll:true});
}
function dateTabs(){
 const latest=S.reader==='latest';
 const r=Scope.byId(S.cik);
 const dates=[2025,2026].map(y=>action('year',String(y),{v:y,c:'datePill',selected:!latest&&S.year===y,tip:dateName(y)})).join('');
 const additional=(S.view==='find'&&(r?.peerCount||S.reader))?action('latest',t('最新','Latest'),{
   c:'datePill newest',selected:latest,tip:t('最新业务文件 · 2026 年 12 月 15 日','Latest filings · Dec 15, 2026')}):'';
 return `<div class="cutoff" role="group" aria-label="${t('数据截止日','As of')}">
    <span class="cutLabel">${icon('calendar',17)}${t('数据截至','As of')}</span>
    <div class="dateSwitch">${dates}${additional}</div>
    <span class="cutDay">${latest?t('2026/12/15','Dec 15, 2026'):t(S.year+'/03/31','Mar 31, '+S.year)}</span>
  </div>`;
}
function closePicker(restore=true){
 const p=$('inlinePicker');if(!p)return;
 const owner=p.parentElement.querySelector('button.selector');
 owner?.setAttribute('aria-expanded','false');
 owner?.removeAttribute('aria-controls');p.remove();combo=null;
 if(restore)owner?.focus({preventScroll:true});
}
function syncLookupButton(){
 const btn=$('showCompany');
 if(!btn||combo?.type!=='company')return;
 const row=combo.items[combo.idx];
 const q=$('look').value.trim();
 btn.hidden=!q||!row;
 if(!row||!q)return;
 const r=Scope.byId(String(row[0]).slice(1));
 const label=r?.tickers?.[0]||row[1];
 btn.textContent=t('查看 ','View ')+label;
 btn.setAttribute('aria-label',t('切换至 ','Switch to ')+row[1]);
}
function inlineChooser(which){
 const co=which==='company',anchor=$(co?'companyField':'basisField');
 if(!anchor)return;
 if(combo?.type===which&&$('inlinePicker'))return closePicker(true);
 dismiss();
 let text=co?t('公司、股票代码或 CIK','Name, ticker or CIK'):t('输入业务主题或比较方式','Search topics or comparisons');
 let label=co?t('选择目标公司','Choose a company'):t('选择比较方式','Choose comparison basis');
 let box=document.createElement('div');box.id='inlinePicker';
 let caption=co?(Scope.rows()?t('可查 '+number(Scope.rows())+' 家公司','Search '+number(Scope.rows())+' issuers'):t('当前研究样本','Current study sample')):
   S.reader&&Scope.studyYear()?t('历史排名截止于 ','Study as of ')+dateName(Scope.studyYear()):'';
 box.innerHTML=`<div class="compactInput">${icon('search',19)}
   <input type="search" id="look" aria-label="${text}" placeholder="${text}" role="combobox" aria-autocomplete="list" aria-expanded="true" aria-controls="choices" autocomplete="off" spellcheck="false" autocorrect="off" autocapitalize="none">
   <button id="clearLookup" type="button" data-act="clearLookup" class="clearBtn" aria-label="${t('清空搜索','Clear search')}" hidden>${icon('cross',17)}</button></div>
   <div class="options" id="choices" role="listbox" aria-label="${label}"></div>
   <div class="dropFoot"><span>${h(caption)}</span>${co?'<button type="button" class="confirmCompany" data-act="showCompany" id="showCompany" hidden></button>':''}${action('cancelLookup',t('取消','Cancel'),{c:'link'})}</div>`;
 // A company result is a real destination. Apply the selection inside the picker
 // so a lost focus event or a document-level handler cannot steal it.
 if(co)box.addEventListener('click',event=>{
    const row=event.composedPath().find(el=>el?.dataset?.company);
    if(!row||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    const code=row.dataset.company;
    if(!Scope.byId(code.slice(1)))return;
    const route=row.hash;
    try{
      const switched=Scope.select(code,S.year);
      event.preventDefault();
      Promise.resolve(switched).catch(()=>{if(location.hash!==route)location.hash=route;else resolveDirect()});
    }catch{ /* retain native navigation */ }
 },true);
 anchor.append(box);
 const control=anchor.querySelector('button.selector');
 control.setAttribute('aria-expanded','true');control.setAttribute('aria-controls','choices');
 combo={type:which,idx:0,items:[]};
 runCombo();$('look').focus({preventScroll:true});
 const a=anchor.getBoundingClientRect();
 if(a.top<0||a.bottom+175>(window.visualViewport?.height||window.innerHeight))anchor.scrollIntoView({block:'start'});
}
document.addEventListener('pointerdown',e=>{
 if(e.pointerType==='mouse'&&e.button===0&&e.target.closest?.('#inlinePicker button,#inlinePicker a.companyOption'))e.preventDefault();
},true);
for(const evt of ['pointerdown','focusin'])document.addEventListener(evt,e=>{
 // WebKit focuses the enclosing main before dispatching a tap's click.
 // Only dismiss on an outside press or when focus moves to another control.
 if(evt==='focusin' && e.target===$('main'))return;
 const p=$('inlinePicker');if(p&&!p.parentElement.contains(e.target))closePicker(false);
},true);
function supportText(q,type){
 let v=Scope.find(q,1)[0];
 if(type==='member'){
    if(v&&v.id===S.cik)return t('目标公司不能加入自己的同行名单。','The target cannot be added as its own peer.');
    if(v&&!Scope.included(v,S.year))return v.name+' · '+Scope.reason(v,S.year)+' '+t('自选名单只接受同一期的公司。','Groups use one cutoff date.');
    return t('自选名单只接受当期公司，试试股票代码或 CIK。','Use a ticker or CIK from this study date.');
 }
 return t('没有匹配的公司。试试英文名、股票代码或 SEC 的 CIK。','No match. Try a company name, ticker or SEC CIK.');
}
function moveToStudy(id,y,changes={},opts={}){
 if(!y)return;
 const b=changes.basis||S.basis,marketMiss=b==='market'&&(y!==2025||!Scope.byId(id)?.market);
 const change={cik:id,year:y,view:'find',proof:false,manualLatest:false,...changes};
 if(marketMiss)Object.assign(change,{basis:'whole',other:'pay'});
 const msg=marketMiss?t('该公司没有当期股价联动数据，已选整体业务与规模。','No market data for this date. Showing business and size.'):
    y!==S.year&&!opts.date?t('已切换至 '+dateName(y),'Switched to '+dateName(y)):'';
 return visit(change,{jump:true,msg,focus:opts.date?'year':'company',...opts});
}
function checkDate(y){
 if(y!==2025&&y!==2026)return;
 if(!busy&&S.year===y&&S.reader!=='latest'){dismiss();focusInput('year');return}
 const c=Scope.byId(S.cik);
 if(c&&!Scope.included(c,y))return Scope.open(c.id,y,{dated:true,focus:'year'});
 if(Scope.active())return moveToStudy(S.cik,y,{},{date:true});
 return visit({year:y,proof:false},{jump:true,focus:'year'});
}
let routeGeneration=0;
async function resolveDirect(){
 const gen=++routeGeneration;
 const changes=parseLocation(),extra=Scope.fromUrl();
 const y=[2025,2026].includes(changes.year)?changes.year:S.year;
 const has=await Scope.init();
 if(gen!==routeGeneration)return;
 const x=extra||changes.cik||0;
 const company=x?Scope.byId(x):null;
 const lang=changes.lang==='en'?'en':changes.lang==='zh'?'zh':S.lang;
 if(has&&x&&!company){
    if(!U&&!S.reader)await visit({year:y,lang,basis:'whole'},{restore:true});
    choose('company');
    $('look').value=String(x);runCombo();return;
 }
 if(company&&(extra||!Scope.included(company,y))){
    const gap=new URLSearchParams(location.hash.slice(1)).get('dated')==='1';
    return Scope.open(x,y,{lang,dated:!extra&&gap,restore:true,changes});
 }
 if(x&&!changes.basis)changes.basis='whole';
 if(!x&&S.reader)return visit({lang,year:2026,cik:320193,basis:'whole',other:'pay',view:'find',proof:false},{restore:true});
 return visit(changes,{restore:true});
}
window.addEventListener('hashchange',()=>{if(location.hash!=='#main')resolveDirect()});
resolveDirect();