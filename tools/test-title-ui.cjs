// Exercise actual page initialization/progress handling with fresh and old data.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert/strict');
const root=path.resolve(__dirname,'..'),graph=JSON.parse(fs.readFileSync(path.join(root,'converted/graph.json'),'utf8')),engine=require('../runtime/story-engine.cjs');
 const created=[];
 function makePage(progress){
 const code=fs.readFileSync(path.join(root,'tools/ui-script.txt'),'utf8').replace(/<\/?script>/g,'').replace(/^import .*;\r?\n/gm,'').replace('export default','module.exports=');
 const musicCode=fs.readFileSync(path.join(root,'src/common/title-music.js'),'utf8').replace(/export /g,'');
 const autoCode=fs.readFileSync(path.join(root,'src/common/auto-reader.js'),'utf8').replace(/export /g,'');
 const openingCode=fs.readFileSync(path.join(root,'src/common/opening.js'),'utf8').replace(/export /g,'');
 const audio={autoplay:false,loop:false,src:'',currentTime:0,play(){},stop(){}};
 const context={module:{exports:{}},file:{},audio,prompt:{showToast(){}},storage:{get(o){o.success(o.key.endsWith('progress_v1')?JSON.stringify(progress):'');},set(o){o.success();}},graph,...engine,enterTrue:engine.startTrue,console:{log(){},error(){}},setTimeout,clearTimeout};vm.runInNewContext(autoCode+'\n'+musicCode+'\n'+openingCode+'\n'+code,context);const page=context.module.exports;Object.assign(page,page.private);page.onInit();created.push(page);return page;
}
const page=makePage;
assert.equal(page({}).trueUnlocked,false);
assert.equal(page({}).titleBackgroundSrc,'/common/title_bg.jpg');
assert.equal(page({b501:true}).trueUnlocked,false);
assert.equal(page({b601:true}).trueUnlocked,false);
const complete=page({b501:true,b601:true});assert.equal(complete.trueUnlocked,true);
assert.equal(complete.titleBackgroundSrc,'/common/title_bg.jpg');
const cleared=page({b501:true,b601:true,allClear:true});
assert.equal(cleared.trueUnlocked,true);
assert.equal(cleared.titleBackgroundSrc,'/common/title_bg_clear.jpg');
const fresh=page({});fresh.mode='play';fresh.session.progress={b501:true,b601:true,allClear:true};fresh.syncProgress();assert.equal(fresh.trueUnlocked,true);fresh.toTitle();assert.equal(fresh.mode,'title');assert.equal(fresh.titleBackgroundSrc,'/common/title_bg_clear.jpg');
const template=fs.readFileSync(path.join(root,'tools/ui-template.txt'),'utf8');assert(template.includes('if="{{trueUnlocked}}"'));assert(template.indexOf('onclick="startTrue"')<template.indexOf('onclick="startNew"'));assert(template.includes('src="{{titleBackgroundSrc}}"'));
assert(!template.includes('openRoutes')&&!template.includes("mode === 'chapters'"));
let exited=false;complete.$app={exit(){exited=true;}};complete.exitApplication();assert(exited);
for(const p of created)p.onDestroy();
const report={passed:true,freshTitleHidesTrueEnd:true,initialTitleHasNoAtri:true,allClearUnlocksTitleAtri:true,originalGoodAndBadUnlockPreserved:true,completedMainProgressShowsTrueEndOnReturn:true,oldProgressLoads:true};fs.writeFileSync(path.join(root,'reports/title-ui-check.json'),JSON.stringify(report,null,2));console.log('TITLE_UI_PASS',report);
