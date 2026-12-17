const {chromium} = require('playwright');
const assert = require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:360,height:800}});
  await page.goto('http://127.0.0.1:5173/ManusAsync/');
  await page.getByRole('heading',{name:'ورود به ManusAsync'}).waitFor();
  assert.equal(await page.locator('html').getAttribute('dir'),'rtl');
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(()=>document.activeElement.id),'email');
  await page.locator('#email').fill('browser@example.test');
  await page.locator('#password').fill('incorrect');
  await page.getByRole('button',{name:'ورود',exact:true}).click();
  await page.getByRole('alert').waitFor();
  await page.locator('#password').fill('Temporary-test-123!');
  await page.getByRole('button',{name:'ورود',exact:true}).click();
  await page.getByText('Browser workspace',{exact:true}).waitFor();
  await page.getByRole('button',{name:'خروج',exact:true}).click();
  await page.getByRole('heading',{name:'ورود به ManusAsync'}).waitFor();
  console.log('PASS: 360px RTL, keyboard focus, invalid login, real CSRF login and logout');
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exit(1)});
