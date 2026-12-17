import {useEffect,useState} from 'react'
import {api} from '../../lib/api'
type Artifact={id:string,filename:string,mime:string,bytes:number,origin?:string}
export default function Artifacts({task}:{task:string}){
 const [items,setItems]=useState<Artifact[]>([])
 useEffect(()=>{void api<{results:Artifact[]}>('tasks/'+task+'/artifacts/').then(r=>setItems(r.results.filter(a=>a.origin!=="input"))).catch(()=>setItems([]))},[task])
 return items.length?<div><h4>فایل‌های خروجی</h4>{items.map(a=><p key={a.id}><a href={'/ManusAsync/api/v1/artifacts/'+a.id+'/download/'} download>{a.filename}</a> — {a.mime}، {a.bytes} بایت</p>)}</div>:null
}
