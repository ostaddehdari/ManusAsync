const {chromium} = require('playwright');
const assert = require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),headless:true,args:['--no-sandbox','--disable-gpu','--no-zygote','--single-process']});
 try{
  const page=await browser.newPage({viewport:{width:360,height:800}});
  page.setDefaultTimeout(8000)
  await page.goto('http://127.0.0.1:5173/ManusAsync/');
  await page.getByRole('heading',{name:'ورود به ManusAsync'}).waitFor();
  assert.equal(await page.locator('html').getAttribute('dir'),'rtl');
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'No horizontal viewport overflow');
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(()=>document.activeElement.id),'email');
  await page.locator('#email').fill('browser@example.test');
  await page.locator('#password').fill('incorrect');
  await page.getByRole('button',{name:'ورود',exact:true}).click();
  await page.getByRole('alert').waitFor();
  await page.locator('#password').fill('Temporary-test-123!');
  await page.getByRole('button',{name:'ورود',exact:true}).click();
  await page.getByRole('heading',{name:'نمای کلی'}).waitFor();
  assert.equal(await page.getByLabel('انتخاب فضای کاری').locator('option:checked').textContent(),'Browser workspace');
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'No horizontal viewport overflow');
  await page.getByRole('button',{name:'حساب‌ها و کلیدها'}).click();
  await page.getByRole('heading',{name:'حساب‌های متصل'}).waitFor();
  await page.setViewportSize({width:1280,height:800});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'No horizontal viewport overflow');
  await page.getByRole('button',{name:'خروج',exact:true}).click();
  await page.getByRole('heading',{name:'ورود به ManusAsync'}).waitFor();
  console.log('PASS: 360px RTL, keyboard focus, invalid login, real CSRF login and logout');
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exit(1)});
