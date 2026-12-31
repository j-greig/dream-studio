// Every button of the website once, in a real browser: python3 build.py serve &  then  node tests/web.js PICTURE.png (needs playwright)
const {chromium}=require('playwright'),fs=require('fs');(async()=>{const b=await chromium.launch(process.env.HTTPS_PROXY?{proxy:{server:process.env.HTTPS_PROXY,bypass:'127.0.0.1,localhost'}}:{});const c=await b.newContext({ignoreHTTPSErrors:true,acceptDownloads:true,viewport:{width:1440,height:900}});const p=await c.newPage();
p.on('console',m=>console.log('C',m.text().slice(0,400)));p.on('pageerror',e=>console.log('E',e.message));p.on('dialog',d=>d.dismiss());
const says=[];await p.exposeFunction('note_',w=>says.push(w));
const dl=[];p.on('download',async d=>{const f='/tmp/dl-'+d.suggestedFilename();await d.saveAs(f);dl.push(d.suggestedFilename()+' '+fs.statSync(f).size)});
const go=async()=>{await p.goto('http://127.0.0.1:8590/');await p.waitForFunction(()=>S?.ready,null,{timeout:60000})};await go();
const A=(v,a={})=>p.evaluate(async([v,a])=>{try{return await LINK.ask(v,a)}catch(e){return 'ERR '+e.message}},[v,a]);const idle=()=>p.waitForFunction(()=>!S.busy,null,{timeout:200000});
await A('dial',{name:'care',value:4});
let t=Date.now();const pic='data:image/png;base64,'+fs.readFileSync(process.argv[2]).toString('base64');console.log('picture',await A('picture',{source:pic}),Date.now()-t);
await A('dream');await p.waitForTimeout(1500);t=Date.now();console.log('stop',await A('stop'));await idle();console.log('stopped after',Date.now()-t,await p.evaluate(()=>S.offers.map(o=>o?.state)));
await A('dream',{slot:1});await idle();console.log(await p.evaluate(()=>S.offers.map(o=>o?.state+' '+o?.took+' '+o?.why)));
for(const v of ['save','film','monodraw'])console.log(v,await A(v,{what:'1'}));
console.log('take',await A('take',{what:'1'}));console.log('doubt',await A('doubt'));await p.waitForFunction(()=>S.hole.some(r=>r.includes('#')),null,{timeout:30000});console.log('hole',await p.evaluate(()=>S.said));
await A('words',{text:'HELLO',x:10,y:20});await A('net',{net:'small',slot:2});await A('dream',{slot:2});await idle();console.log(await p.evaluate(()=>S.offers.map(o=>o?.state+' '+o?.took+' '+o?.why)));
console.log('url',await A('picture',{source:'https://example.com/x.png'}));console.log('@',await A('picture',{source:'@wibandwob'}));console.log('undo',await A('undo'));
await A('live',{on:true});await A('face');await p.waitForFunction(()=>S.busy,null,{timeout:5000});await idle();console.log('live ok',await p.evaluate(()=>S.offers[0].draft));await A('live',{on:false});
console.log('look',(await A('look',{what:'all'})).png?.length,'saved',await A('saved'),'open',await A('open',{file:(await A('saved'))[0]}),'colours',await A('colours',{surprise:true}),'cross',await A('cross',{a:'1',b:'canvas'}));await A('stop');
console.log('bad',await A('dial',{name:'zz',value:3}));await p.waitForTimeout(4000);const was=await p.evaluate(()=>[S.base.length,S.nets.join(),S.base_id,S.offers.map(o=>o?.n)]);await go();console.log('back again',JSON.stringify(was),JSON.stringify(await p.evaluate(()=>[S.base?.length,S.nets.join(),S.base_id,S.offers.map(o=>o?.n)])));
console.log(dl);await p.screenshot({path:'/tmp/s4.png'});await b.close()})()
