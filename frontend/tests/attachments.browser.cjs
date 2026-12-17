const {chromium}=require('playwright');const assert=require('node:assert/strict');
if(!process.env.SYNTHETIC_BROWSER_PASSWORD)throw new Error('Synthetic fixture password is required');
(async()=>{
 const browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),headless:true,args:['--no-sandbox','--disable-gpu','--no-zygote','--single-process']});
 try{
  const page=await browser.newPage({viewport:{width:360,height:800}});
  page.setDefaultTimeout(12000);
  await page.goto('http://127.0.0.1:5173/ManusAsync/');
  await page.locator('#email').fill('attachment-browser@example.test');
  await page.locator('#password').fill(process.env.SYNTHETIC_BROWSER_PASSWORD);
  await page.getByRole('button',{name:'ورود',exact:true}).click();
  await page.getByRole('heading',{name:'نمای کلی'}).waitFor();
  await page.getByRole('button',{name:'گفتگوها',exact:true}).click();
  await page.getByRole('button',{name:'گفتگوی جدید'}).click();
  await page.locator('textarea').fill('synthetic anchor');
  await page.getByRole('button',{name:'ارسال',exact:true}).click();
  await page.getByRole('heading',{name:'پیوست پیام بعدی (آزمایشی آفلاین)'}).waitFor();
  await page.getByLabel('افزودن پیوست').setInputFiles({name:'fixture.txt',mimeType:'text/plain',buffer:Buffer.from('inert browser test fixture')});
  await page.getByText('fixture.txt — در قرنطینه',{exact:false}).waitFor();
  assert.equal(await page.getByRole('button',{name:'ارسال',exact:true}).isDisabled(),true);
  for(let i=0;i<15;i++){
   await page.getByRole('button',{name:'بررسی وضعیت اسکن'}).click();
   if(await page.getByText('fixture.txt — تأیید شده',{exact:false}).count())break;
   await page.waitForTimeout(500);
  }
  await page.getByText('fixture.txt — تأیید شده',{exact:false}).waitFor();
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'Mobile overflow');
  await page.locator('textarea').fill('follow-up with input');
  const res=page.waitForResponse(r=>r.url().endsWith('/api/v1/tasks/')&&r.request().method()==='POST');
  await page.getByRole('button',{name:'ارسال',exact:true}).click();
  const response=await res;assert.equal(response.status(),202);
  const task=await response.json();
  await page.getByRole('heading',{name:'پیوست پیام بعدی (آزمایشی آفلاین)'}).waitFor();
  const data=await (await page.request.get('http://127.0.0.1:5173/ManusAsync/api/v1/tasks/'+task.id+'/')).json();
  assert.equal(data.status,'succeeded');assert.equal(data.events.find(e=>e.kind==='attachments').payload.count,1);
  await page.setViewportSize({width:1280,height:800});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  console.log('PASS browser: upload, quarantine, refresh, approved attachment follow-up, mobile and desktop; scanner response mocked');
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exit(1)})
