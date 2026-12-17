import {useEffect,useState} from 'react'
import {api} from '../../lib/api'
type Key={id:string,name:string,prefix:string,status:string,scopes:string[]}
export default function Keys({account}:{account:string}){
 const [items,setItems]=useState<Key[]>([]),[name,setName]=useState(''),[scope,setScope]=useState('tasks:read'),[raw,setRaw]=useState(''),[error,setError]=useState('')
 async function refresh(){try{setItems((await api<{results:Key[]}>('accounts/'+account+'/keys/')).results)}catch(e){setError((e as Error).message)}}
 useEffect(()=>{void refresh()},[account])
 async function create(e:React.FormEvent){e.preventDefault();setRaw('');try{const r=await api<{key:string}>('accounts/'+account+'/keys/',{method:'POST',body:JSON.stringify({name,scopes:[scope]})});setRaw(r.key);setName('');await refresh()}catch(e){setError((e as Error).message)}}
 async function revoke(id:string){try{await api('keys/'+id+'/revoke/',{method:'POST'});await refresh()}catch(e){setError((e as Error).message)}}
 return <div><h3>کلیدهای API</h3><form onSubmit={create}><label>نام کلید<input value={name} onChange={e=>setName(e.target.value)} required/></label><label>مجوز<select value={scope} onChange={e=>setScope(e.target.value)}>{['tasks:read','tasks:write','artifacts:read','files:write'].map(x=><option key={x}>{x}</option>)}</select></label><button>ایجاد کلید</button></form>
 {error&&<p role="alert">{error}</p>}{raw&&<div role="status"><p>کلید فقط همین یک بار نمایش داده می‌شود.</p><code dir="ltr" style={{overflowWrap:'anywhere'}}>{raw}</code><button onClick={()=>setRaw('')}>بستن</button></div>}<ul>{items.map(k=><li key={k.id}>{k.name} — {k.prefix} — {k.status} {k.status==='active'&&<button className="secondary" onClick={()=>void revoke(k.id)}>لغو</button>}</li>)}</ul></div>
}
