function segment(name,text,limits) {
 const lines=text.split(/\r?\n/), result=[];
 let start=-1, source='', pages='',field='';
 function close(end){
   if(start<0)return;
   while(end>start+1&&!lines[end-1].trim())end--;
   const body=lines.slice(start+1,end).join('').replace(/[\s。；，、]/g,'');
   const key=source==="增訂天官五星集腋"?"增訂天官五星":Object.keys(limits).find(k=>k.replace(/[：·—]/g,'')===source.replace(/[：·—]/g,''));
   const valid=pages.split('、').every(pair=>{
     const m=pair.match(/^(\d+)(?:[—–至\-](\d+))?$/);
     return m&&+m[1]>0&&+(m[2]||m[1])>=+m[1]&&+(m[2]||m[1])<=limits[key];
   });
   let status='可搜尋';
   if(!source)status='引文邊界待核';
   else if(!body||/^(原文未提及|無|原文以圖表呈現)+$/.test(body))status=body.includes('圖表')?'圖表待核對':'無實文';
   else if(source==='楊國正七政四餘彙編'){
     const m=lines[start].match(/》第(\d+)(?:—(\d+))?段〈(.+)〉：$/);
     status='段號待核';
     if(m&&+m[1]>0&&+(m[2]||m[1])>=+m[1]&&+(m[2]||m[1])<=253){
       pages=m[0].slice(1,-1);
       if(!body.includes('原文以圖表呈現'))status='可搜尋';
     }
   }
   else if(!pages)status='缺頁待核';
   else if(!key)status='書名待核';
   else if(!valid)status='頁碼待核';
   else if(body.includes('原文以圖表呈現'))status='圖文混合待核';
   result.push([name,field,start+1,end,source,pages,status]);
   start=-1;
 }
 lines.forEach((l,i)=>{
   if(l.startsWith('## ')){close(i);field=l.slice(3).trim();return}
   if(!l.startsWith('《'))return;
   close(i);
   const m=l.match(/^《([^》]+)》(?:第([\d—–至\-、]+)頁)?.*：$/);
   source=m?.[1]||'';pages=m?.[2]||'';start=i;
 });
 close(lines.length);
 return result;
}
import fs from 'node:fs';
const read=p=>fs.readFileSync(p,'utf8');
const limits=Object.fromEntries(read('docs/來源清單.md').split('\n').filter(l=>l.startsWith('|')).map(l=>[l.split('|')[1],Number(l.split('|')[4])]));
const names=read('docs/階段2試跑/卡片分類.tsv').trim().split('\n').slice(1).map(l=>l.split('\t')[0]);
if(names.length!==65||new Set(names).size!==65)throw Error('僅供單本試跑');
const rows=names.flatMap(n=>segment(n,read('qi-zheng-si-yu/knowledge/'+n),limits));
console.log(['卡片\t欄位\t起行\t迄行\t書名\t頁碼或節題段號\t段落狀態',...rows.map(r=>r.join('\t'))].join('\n'));
