import {useEffect,useState} from 'react'
import type {FormEvent} from 'react'
import {api} from '../../lib/api'
import Keys from '../keys/Keys'
import Chat from '../chat/Chat'
export type Account={id:string,label:string,provider:string,state:string,workspace_id:string,last_checked_at?:string|null,capability?:{outputs?:string[],synthetic?:boolean,verified_live?:boolean}}
export default function Accounts({workspace}:{workspace:string}){
 const [items,setItems]=useState<Account[]>([]),[label,setLabel]=useState(''),[provider,setProvider]=useState('manus'),[error,setError]=useState('')
 async function refresh(){try{const r=await api<{results:Account[]}>('accounts/');setItems(r.results.filter(a=>a.workspace_id===workspace))}catch(e){setError((e as Error).message)}}
 useEffect(()=>{void refresh()},[workspace])
 async function create(e:FormEvent){e.preventDefault();try{await api('accounts/',{method:'POST',body:JSON.stringify({workspace_id:workspace,label,provider})});setLabel('');await refresh()}catch(e){setError((e as Error).message)}}
 async function action(a:Account,op:string,key?:string){try{await api('accounts/'+a.id+'/'+op+'/',{method:'POST',body:JSON.stringify(key?{api_key:key}:{})});await refresh()}catch(e){setError((e as Error).message)}}
 return <div><h2>حساب‌های متصل</h2><form onSubmit={create}><label htmlFor="account-label">نام حساب</label><input id="account-label" value={label} onChange={e=>setLabel(e.target.value)} required/><label htmlFor="provider">ارائه‌دهنده</label><select id="provider" value={provider} onChange={e=>setProvider(e.target.value)}><option value="manus">Manus</option><option value="mock">نمونه آفلاین</option></select><button>افزودن حساب</button></form>
 {error&&<p role="alert">{error}</p>}<ul>{items.map(a=><li key={a.id}><strong>{a.label}</strong> — {a.provider} / {a.state} <small>{a.capability?.synthetic?"آزمایشی آفلاین":a.capability?.verified_live?"اتصال بررسی‌شده":"پذیرش نشده"}؛ {a.capability?.outputs?.join(" / ")||"قابلیت نامشخص"}؛ آخرین بررسی: {a.last_checked_at?new Date(a.last_checked_at).toLocaleString("fa-IR"):"نامشخص"}</small>{a.state!=='revoked'&&<><CredentialForm account={a} onConnect={key=>action(a,'connect',key)}/><button className="secondary" onClick={()=>void action(a,'check')}>بررسی</button> <button className="secondary" onClick={()=>void action(a,'disconnect')}>قطع اتصال</button></>}{a.state==='active'&&<><Keys account={a.id}/><Chat account={a.id} workspace={workspace} provider={a.provider} outputs={a.capability?.outputs||["text"]}/></>}</li>)}</ul></div>
}
function CredentialForm({account,onConnect}:{account:Account,onConnect:(key?:string)=>Promise<void>}){
 const [key,setKey]=useState('')
 return <form onSubmit={e=>{e.preventDefault();void onConnect(key||undefined).finally(()=>setKey(''))}}>{account.provider==='manus'&&<><label htmlFor={'key-'+account.id}>کلید رسمی Manus</label><input id={'key-'+account.id} type="password" value={key} onChange={e=>setKey(e.target.value)} required autoComplete="off"/></>}<button>اتصال</button></form>
}
