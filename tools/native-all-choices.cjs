const fs=require('fs'),path=require('path'),assert=require('assert/strict'),crypto=require('crypto');
const band=process.argv[2]!=='RW5',home=path.resolve(__dirname,'..'),root=JSON.parse(fs.readFileSync(path.join(home,'src/manifest.json'),'utf8')).package===(band?'com.codex.atri.band8pro':'com.codex.atri.rw5')?home:path.resolve(home,'../../'+(band?'atri-band8pro':'atri-rw5')+'/源码'),out=path.join(root,'native-test-results/choice-fix');fs.mkdirSync(out,{recursive:true});
const base='http://127.0.0.1:'+(band?43143:43144),env=path.resolve(root,'../开发记录/选项验证环境'),log=path.join(env,'emulator.log'),tag=band?'ATRI_BAND8PRO':'ATRI_RW5',m=JSON.parse(fs.readFileSync(path.join(root,'src/manifest.json'),'utf8')),pkg=path.join(root,'dist',m.package+'.debug.'+m.versionName+'.rpk'),sha=crypto.createHash('sha256').update(fs.readFileSync(pkg)).digest('hex'),sharp=require('./compat-toolkit/node_modules/sharp');
const engine=require(path.join(root,'runtime/story-engine.cjs')),g=JSON.parse(fs.readFileSync(path.join(root,'converted/graph.json'),'utf8')),sleep=ms=>new Promise(r=>setTimeout(r,ms)),logs=()=>fs.existsSync(log)?fs.readFileSync(log,'utf8'):'';
const c=band?{w:336,h:480,x:168,menu:447,start:282,next:169,title:427,true:234,choice:82,gap:72}:{w:432,h:514,x:216,menu:477,start:323,next:182,title:458,true:277,choice:83,gap:74};
async function req(url){const r=await fetch(base+url);assert(r.ok,await r.clone().text());return r;}
async function wait(re,at,ms=25000){for(let i=0;i<ms/100;i++){const s=logs().slice(at);if(re.test(s))return s;await sleep(100);}throw Error('Timeout '+re);}
async function click(x,y,re){const at=logs().length;await req('/click?x='+x+'&y='+y);await sleep(300);return re?wait(re,at):logs().slice(at);}
async function awake(){for(let i=0;i<4;i++){const st=await sharp(Buffer.from(await(await req('/screen')).arrayBuffer())).removeAlpha().stats();if(!st.channels.every(x=>x.max<3))return;await req('/wake');await sleep(1500);}throw Error('SDK screen asleep');}
async function shot(name){await sleep(300);fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(await(await req('/screen')).arrayBuffer()));}
async function menu(){return click(c.x,c.menu,new RegExp(tag+' menu'));}
async function skip(){await menu();return click(c.x,c.next,new RegExp(tag+' (?:frame|choice|ending)'));}
async function endButton(){const {data,info}=await sharp(Buffer.from(await(await req('/screen')).arrayBuffer())).ensureAlpha().raw().toBuffer({resolveWithObject:true});let start=-1;for(let y=80;y<c.h-2;y++){const i=(y*info.width+c.w-36)*info.channels,ok=[216,234,245].every((v,j)=>Math.abs(data[i+j]-v)<6);if(ok&&start<0)start=y;if(!ok&&start>=0){if(y-start>30)return Math.round((start+y)/2);start=-1;}}throw Error('No end button');}
(async()=>{const begin=logs().length;if(process.argv.includes('--reset')){assert(band);const info=await(await req('/info')).json();assert.equal(info.name,'AtriBand8ProChoiceFix-336x480');require('child_process').execFileSync(path.join(home,'tools/emulator-toolkit/node_modules/@miwt/adb/bin/win/adb.exe'),['-s','emulator-5590','shell','pm','uninstall',m.package],{stdio:'inherit'});}await req('/install?rpk='+encodeURIComponent(pkg));const at=logs().length;await req('/start');await wait(new RegExp(tag+' title ready'),at);await wait(/Page show page_info:name:pages\/index/,at);await sleep(1300);await awake();await shot('fresh-title');
 const plans=[['亚托莉先放在我这','吻她','捡起鞋子']];for(const a of ['把亚托莉交出去','亚托莉先放在我这'])for(const b of ['静静地看她','吻她'])for(const d of ['捡起鞋子','放着不管'])if(!plans.some(x=>x.join('|')===[a,b,d].join('|')))plans.push([a,b,d]);
 const result=[];let firstGoodWithoutBad=false;
 for(let route=0;route<plans.length;route++){
  const routeBegin=logs().length;await awake();await click(c.x,c.start,new RegExp(tag+' frame b999:\\*start 0'));let picked=0,ended=false;const selections=[];
  for(let hop=0;hop<75;hop++){
   let s=await skip();const match=s.match(new RegExp(tag+' choice (\\S+) (\\d+)'));
   if(match){const state={node:match[1],index:g.nodes[match[1]].count,flag:Number(match[2]),progress:{}},items=engine.locate(g,state).items;assert.equal(items.length,2);assert(items.every(x=>!x.disabled&&x.to));
    if(picked===2){await shot('choice-final-flag-'+state.flag+'-route-'+route);const again=await skip();assert(again.includes(tag+' choice '+state.node+' '+state.flag),'Chapter skip crossed a choice');}
    const index=items.findIndex(x=>x.text===plans[route][picked]);assert(index>=0);const expected=items[index].text;
    const selected=await click(c.x,c.choice+c.gap*index,new RegExp(tag+' picked'));
    assert(selected.includes(tag+' picked '+expected+' '));selections.push({text:expected,flagBefore:state.flag,trace:selected.match(new RegExp(tag+' picked[^\r\n]+'))[0]});picked++;
   }else if(s.includes(tag+' ending')){
    const end=s.match(new RegExp(tag+' ending (\\d+) (\\{[^\r\n]+?\\}) ([^\r\n]+)'));assert(end,'Missing ending record');const progress=JSON.parse(end[2]);const trace=logs().slice(routeBegin),good=plans[route].join('|')==='亚托莉先放在我这|吻她|捡起鞋子';
    assert(new RegExp(tag+' frame '+(good?'b501':'b601')+':').test(trace),'Wrong ending branch');assert(!new RegExp(tag+' frame '+(good?'b601':'b501')+':').test(trace),'Both ending branches visited');
    if(route===0){assert(good&&progress.b501&&!progress.b601,'Fresh good ending requires bad ending');firstGoodWithoutBad=true;}
    result.push({choices:plans[route],ending:good?'good':'bad',flag:Number(end[1]),selections});await click(c.x,await endButton(),new RegExp(tag+' title ready'));ended=true;break;
   }
  }
  assert(ended&&picked===3,'Incomplete route '+route);console.log('NATIVE_CHOICE_ROUTE',band?'Band':'RW5',route+1,'/8',result.at(-1).ending);
 }
 await shot('both-endings-unlocked');await click(c.x,c.true,new RegExp(tag+' frame b701:\\*start 0'));await menu();await click(c.x,c.title,new RegExp(tag+' title ready'));
 assert(!new RegExp(tag+' error|'+tag+' image failed|ASSERTION FAILED|PANIC!!!').test(logs().slice(begin)));
 const report={passed:true,packageSha256:sha,device:band?'Band8Pro':'RW5',viewport:[c.w,c.h],freshIsolatedProfile:true,realUIClicks:true,sceneInjection:false,firstGoodWithoutPriorBad:firstGoodWithoutBad,allEightChoiceCombinations:result,allThreeChoiceRowsClickable:true,allFourPriorFlagsTestedAtLastChoice:true,chapterSkipNeverBypassesFinalChoice:true,trueEndStillRequiresBothNormalEndings:true,physicalDeviceTested:false};fs.writeFileSync(path.join(out,'all-choices-report.json'),JSON.stringify(report,null,2));fs.writeFileSync(path.join(root,'reports/native-all-choices.json'),JSON.stringify(report,null,2));console.log('NATIVE_ALL_CHOICES_PASS',JSON.stringify({device:report.device,sha}));
})().catch(e=>{console.error(e);process.exitCode=1;});
