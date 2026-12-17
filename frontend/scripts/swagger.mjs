import {mkdir,copyFile,writeFile} from 'node:fs/promises'
import {createRequire} from 'node:module'
import path from 'node:path'
const require=createRequire(import.meta.url)
const src=path.dirname(require.resolve('swagger-ui-dist/package.json')),dest='public/swagger-ui'
await mkdir(dest,{recursive:true})
for(const f of ['swagger-ui.css','swagger-ui-bundle.js'])await copyFile(path.join(src,f),path.join(dest,f))
await writeFile(path.join(dest,'init.js'),"SwaggerUIBundle({url:'/ManusAsync/api/schema/',dom_id:'#swagger-ui',persistAuthorization:false,requestInterceptor:r=>{if(!['GET','HEAD'].includes(r.method)){const v=document.cookie.split('; ').find(x=>x.startsWith('csrftoken='));if(v)r.headers['X-CSRFToken']=decodeURIComponent(v.split('=')[1]);}return r;}});")
