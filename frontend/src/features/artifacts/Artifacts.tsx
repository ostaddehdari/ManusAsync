import {useEffect,useState} from 'react'
import {api} from '../../lib/api'
type Artifact={id:string,filename:string,mime:string,bytes:number,origin?:string}
export default function Artifacts({task}:{task:string}){
 const [items,setItems]=useState<Artifact[]>([]),[error,setError]=useState('')
 useEffect(()=>{let active=true;setItems([]);void api<{results:Artifact[]}>('tasks/'+task+'/artifacts/').then(r=>{if(active)setItems(r.results.filter(a=>a.origin!=="input"))}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[task])
 async function remove(a:Artifact){if(!window.confirm('دسترسی به این فایل قطع شود؟ حذف فیزیکی طبق سیاست نگهداری است.'))return;try{await api('artifacts/'+a.id+'/delete/',{method:'POST'});setItems(old=>old.filter(x=>x.id!==a.id))}catch(e){setError((e as Error).message)}}
 return items.length||error?<div><h4>فایل‌های خروجی</h4>{error&&<p role="alert">{error}</p>}{items.map(a=>{
 const path='/ManusAsync/api/v1/artifacts/'+a.id+'/'
 return <div key={a.id} className="artifact-preview">
 {['image/png','image/jpeg'].includes(a.mime)&&<img src={path+'preview/'} alt={a.filename} loading="lazy"/>}
 {['audio/wav','audio/mpeg'].includes(a.mime)&&<audio src={path+'preview/'} controls preload="none" aria-label={a.filename}/>}
 <p><a href={path+'download/'} download>{a.filename}</a> — {a.mime}، {a.bytes} بایت <button className="secondary" type="button" onClick={()=>void remove(a)}>حذف منطقی</button></p>
 </div>
 })}</div>:null
}
