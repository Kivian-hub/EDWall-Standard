const {chromium}=require("playwright-core"),assert=require("node:assert/strict"),path=require("node:path");
const {pathToFileURL}=require("node:url");
(async()=>{
 const browser=await chromium.launch({channel:process.env.EDWALL_BROWSER||"msedge"});
 try {
 const page=await browser.newPage({offline:true,serviceWorkers:'block',viewport:{width:1366,height:768}});
 page.setDefaultTimeout(6000);
 const errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.log(e.message)});
 const clock=Date.now();
 const asset=pathToFileURL(process.argv[2]).href;
 await page.goto(asset);
 console.log('open ms',Date.now()-clock);
 const pick=async(id,key="End")=>{await page.locator(id).press(key);await page.keyboard.press("Enter")};
 await pick('#portableInterface');
 await page.reload();
 assert.equal(await page.getAttribute('html','data-interface'),'studio');
 await page.click('#portable-sample');
 const pane=page.frameLocator('iframe');
 await pane.locator('#sampleDismiss').click({timeout:40000});
 console.log('editor ready ms',Date.now()-clock);
 assert.equal(await pane.locator('html').getAttribute('data-interface'),'studio');
 await pane.locator('#studioDensity').click();
 assert.equal(await pane.locator('html').getAttribute('data-density'),'compact');
 await page.keyboard.press('Control+k');
 await pane.locator('#paletteInput:focus').waitFor();
 await page.keyboard.press('Escape');
 console.log(await pane.locator('#bar').innerText());
 const toggle=pane.locator('#studioInspector');
 await toggle.click();
 assert(!await pane.locator('#inspector').isVisible());
 await toggle.press('Enter');
 assert(await pane.locator('#inspector').isVisible());
 for(const [width,height] of [[1440,900],[1366,768],[1024,768],[800,700],[683,384]]){
 await page.setViewportSize({width,height});
 if(width>900) {
   const tools=pane.locator('#rail button:visible');
   assert.ok(await tools.count()>=5);
   for(const tool of await tools.all()){
     assert.ok(await tool.locator('svg').isVisible());
     assert.ok((await tool.boundingBox()).width>=32);
   }
 }
 const metrics=await pane.locator('html').evaluate(n=>[n.scrollWidth,n.clientWidth]);
 console.log(width, metrics);
 if(process.env.SNAP)await page.screenshot({path:path.join(process.env.SNAP,width+'.png')});
 assert.ok(metrics[0]<=metrics[1]+1);
 }
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
