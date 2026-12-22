const { chromium }=require('playwright');
const fs=require('node:fs');
const env=Object.fromEntries(fs.readFileSync('.env','utf8').trim().split('\n').map(x=>x.split('=',2)));
const marker='audit-regex-'+JSON.parse(fs.readFileSync('results/integration.json','utf8')).suffix;
(async()=>{
 let browser; const rows=[];
 const record=(name,ok,detail='')=>{rows.push({test:name,passed:ok,detail});console.log((ok?'PASS':'FAIL')+' '+name+' '+detail)};
 try {
  browser=await chromium.launch({headless:true});
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  page.setDefaultTimeout(6000);
  const errors=[];
  page.on('response',r=>{if(r.url().includes(':18302/') && !r.url().includes('/auth/')) console.log('API',r.request().method(),new URL(r.url()).pathname,r.status())});
  page.on('pageerror',e=>errors.push(e.name));
  await page.goto('http://127.0.0.1:18380/login');
  await page.locator('input[type=email]').fill('audit@logarys.local');
  await page.locator('input[type=password]').fill(env.ADMIN_PASSWORD);
  await page.getByRole('button',{name:'Login',exact:true}).click();
  await page.waitForURL('**/admin/users');
  await page.reload();
  await page.getByText('Allowed pipeline IDs').first().waitFor();
  const exposed=await page.evaluate(()=>Boolean(localStorage.getItem('logarys_token')) || document.cookie.includes('logarys_session='));
  if(exposed) throw new Error('JavaScript-readable session');
  record('Browser login, admin redirect and HttpOnly session restore',true);
  await page.goto('http://127.0.0.1:18380/logs');
  await page.getByPlaceholder('Search message or source').fill(process.env.BROWSER_RSQL ? 'message=contains='+marker : marker);
  await page.getByRole('button',{name:'Search',exact:true}).click();
  await page.waitForTimeout(1000); await page.screenshot({path:'results/browser-search.png'});
  await page.locator('td').getByText(marker,{exact:true}).first().waitFor({state:'visible'});
  record('Browser log search displays real ingested event',true);
  await page.screenshot({path:'results/browser-search.png'});
  await page.getByRole('button',{name:'Logout', exact:true}).click();
  await page.waitForURL('**/login');
  await page.reload();
  await page.locator('input[type=email]').waitFor();
  record('Browser logout and reload',true);
  record('Browser JS errors',errors.length===0,'count='+errors.length); if(errors.length)process.exitCode=1;
 } catch(e) {record('Browser flow',false,e.name); process.exitCode=1;}
 finally {if(browser)await browser.close();fs.writeFileSync('results/browser.json',JSON.stringify(rows,null,2));}
})();
