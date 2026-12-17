import {useEffect,useState} from 'react'
import {api} from '../../lib/api'
type User={id:string,email:string,display_name:string,is_active:boolean,is_admin:boolean}
type Audit={id:string,action:string,target_type:string,result:string,created_at:string}
type Quota={id:string,name:string,quota:{daily_limit:number,monthly_limit:number,concurrency:number,max_bytes:number}|null}
type Overview={users:number,active_users:number,accounts:number,tasks:number}
export default function Admin(){
 const [users,setUsers]=useState<User[]>([]),[audit,setAudit]=useState<Audit[]>([]),[quotas,setQuotas]=useState<Quota[]>([]),[overview,setOverview]=useState<Overview|null>(null),[error,setError]=useState(''),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[name,setName]=useState('')
 async function refresh(){try{const [u,a,q,o]=await Promise.all([api<{results:User[]}>('admin/users/'),api<{results:Audit[]}>('admin/audit/'),api<{results:Quota[]}>('admin/quotas/'),api<Overview>('admin/overview/')]);setUsers(u.results);setAudit(a.results);setQuotas(q.results);setOverview(o)}catch(e){setError((e as Error).message)}}
 useEffect(()=>{void refresh()},[])
 async function toggle(u:User){try{await api('admin/users/'+u.id+'/',{method:'PATCH',body:JSON.stringify({is_active:!u.is_active})});await refresh()}catch(e){setError((e as Error).message)}}
 async function create(e:React.FormEvent){e.preventDefault();try{await api('admin/users/',{method:'POST',body:JSON.stringify({email,password,display_name:name})});setEmail('');setPassword('');setName('');await refresh()}catch(e){setError((e as Error).message)}}
 return <><div className="page-title"><p className="eyebrow">مدیریت مرکز</p><h1>پنل مدیرکل</h1></div>{error&&<p role="alert">{error}</p>}<div className="metrics">{[['کاربران',overview?.users],['فعال',overview?.active_users],['حساب‌ها',overview?.accounts],['وظایف',overview?.tasks]].map(([label,n])=><article key={String(label)} className="metric"><span>{label}</span><strong>{n??'—'}</strong></article>)}</div>
 <article className="panel"><h2>کاربران</h2><form onSubmit={create}><label>نام<input value={name} onChange={e=>setName(e.target.value)}/></label><label>ایمیل<input type="email" value={email} onChange={e=>setEmail(e.target.value)} required/></label><label>رمز اولیه<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required autoComplete="new-password"/></label><button>ایجاد کاربر و فضای کاری</button></form><ul>{users.map(u=><li key={u.id}>{u.display_name||u.email} — {u.is_active?'فعال':'معلق'} {!u.is_admin&&<button className="secondary" onClick={()=>void toggle(u)}>{u.is_active?'تعلیق':'فعال‌سازی'}</button>}</li>)}</ul></article>
 <article className="panel"><h2>سهمیه فضاهای کاری</h2>{quotas.map(q=><QuotaEditor key={q.id} item={q} onSaved={refresh}/>)}</article><article className="panel"><h2>رویدادهای مدیریتی</h2><ul>{audit.map(a=><li key={a.id}>{a.action} — {a.result} — {new Date(a.created_at).toLocaleString('fa-IR')}</li>)}</ul></article></>
}
function QuotaEditor({item,onSaved}:{item:Quota,onSaved:()=>Promise<void>}){
 const [values,setValues]=useState(item.quota??{daily_limit:100,monthly_limit:1000,concurrency:2,max_bytes:10485760}),[error,setError]=useState('')
 return <form onSubmit={e=>{e.preventDefault();void api('admin/quotas/',{method:'POST',body:JSON.stringify({workspace_id:item.id,...values})}).then(onSaved).catch(e=>setError(e.message))}}><h3>{item.name}</h3>{Object.entries(values).map(([k,v])=><label key={k}>{k}<input type="number" min="0" value={v} onChange={e=>setValues({...values,[k]:Number(e.target.value)})}/></label>)}<button>ذخیره سهمیه</button>{error&&<p role="alert">{error}</p>}</form>
}
