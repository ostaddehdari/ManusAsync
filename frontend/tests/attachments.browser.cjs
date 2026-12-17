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
  await page.getByRole('heading',{name:'پیوست پیام (آزمایشی آفلاین)'}).waitFor();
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
  await page.locator('textarea').fill('first message with input');
  const res=page.waitForResponse(r=>r.url().endsWith('/api/v1/tasks/')&&r.request().method()==='POST');
  await page.getByRole('button',{name:'ارسال',exact:true}).click();
  const response=await res;assert.equal(response.status(),202);
  const task=await response.json();
  await page.getByText('وضعیت: succeeded',{exact:false}).waitFor();
  const data=await (await page.request.get('http://127.0.0.1:5173/ManusAsync/api/v1/tasks/'+task.id+'/')).json();
  assert.equal(data.status,'succeeded');assert.equal(data.events.find(e=>e.kind==='attachments').payload.count,1);
  // Create a project, search its conversation, and verify output survives selection changes.
  await page.getByLabel('نام پروژه جدید').fill('Browser fixture project')
  await page.getByRole('button',{name:'ساخت پروژه'}).click()
  await page.getByLabel('انتخاب پروژه').locator('option',{hasText:'Browser fixture project'}).waitFor({state:'attached'})
  await page.getByLabel('جستجوی عنوان گفتگو').fill('Browser fixture conversation')
  await page.getByRole('button',{name:'گفتگوی جدید'}).click()
  await page.getByLabel('انتخاب گفتگو').locator('option',{hasText:'Browser fixture conversation'}).waitFor({state:'attached'})
  const selected=await page.getByLabel('انتخاب گفتگو').inputValue()
  assert.ok(selected)
  await page.getByLabel('نوع خروجی').selectOption('file')
  await page.locator('textarea').fill('synthetic output fixture')
  await page.getByRole('button',{name:'ارسال',exact:true}).click()
  await page.getByText('وضعیت: succeeded',{exact:false}).waitFor()
  await page.getByRole('link',{name:'sample.txt'}).waitFor()
  await page.getByLabel('انتخاب گفتگو').selectOption('')
  await page.getByLabel('انتخاب گفتگو').selectOption(selected)
  await page.getByRole('link',{name:'sample.txt'}).waitFor()
  await page.getByRole('link',{name:'خروجی JSON صفحه اول گفتگو'}).waitFor()
  await page.getByLabel('نوع خروجی').selectOption('image')
  await page.locator('textarea').fill('synthetic image fixture')
  await page.getByRole('button',{name:'ارسال',exact:true}).click()
  await page.getByText('وضعیت: succeeded',{exact:false}).waitFor()
  await page.locator('img[src$="/preview/"]').first().waitFor()
  await page.waitForFunction(()=>Array.from(document.querySelectorAll('img[src$="/preview/"]')).some(i=>i.naturalWidth>0))
  await page.getByLabel('نوع خروجی').selectOption('audio')
  await page.locator('textarea').fill('synthetic audio fixture')
  await page.getByRole('button',{name:'ارسال',exact:true}).click()
  await page.getByText('وضعیت: succeeded',{exact:false}).waitFor()
  await page.locator('audio[src$="/preview/"]').first().waitFor()
  await page.setViewportSize({width:1280,height:800});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  console.log('PASS browser: upload, quarantine, refresh, approved first-message attachment, project search, persisted file output, history export, private image/audio preview, mobile and desktop; scanner response mocked');
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exit(1)})
