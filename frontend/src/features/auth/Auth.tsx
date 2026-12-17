import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {api, clearSession} from '../../lib/api'

export type Profile = {id:string,email:string,display_name:string,is_staff:boolean,is_admin:boolean}
type Session = {user:Profile,workspaces:{id:string,name:string}[]}
export function useSession(){
  const [session,setSession]=useState<Session|null>(null)
  const [loading,setLoading]=useState(true)
  async function refresh(){try{setSession(await api<Session>('me/'))}catch{setSession(null)}finally{setLoading(false)}}
  useEffect(()=>{void refresh()},[])
  async function signOut(){await api('auth/logout/',{method:'POST'});clearSession();setSession(null)}
  return {session,loading,refresh,signOut}
}
export default function Login({onSuccess}:{onSuccess:()=>Promise<void>}){
  const [email,setEmail]=useState('')
  const [password,setPassword]=useState('')
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  async function submit(e:FormEvent){e.preventDefault();setBusy(true);setError('');try{
    await api('auth/login/',{method:'POST',body:JSON.stringify({email,password})});setPassword('');await onSuccess()
  }catch(e){setError(e instanceof Error?e.message:'خطا در ورود')}finally{setBusy(false)}}
  return <section className="auth-panel"><p className="eyebrow">فضای کاری هوشمند</p><h1>ورود به ManusAsync</h1><form onSubmit={submit}>
    <label htmlFor="email">ایمیل</label><input id="email" type="email" dir="ltr" autoComplete="username" required value={email} onChange={e=>setEmail(e.target.value)}/>
    <label htmlFor="password">رمز عبور</label><input id="password" type="password" dir="ltr" autoComplete="current-password" required value={password} onChange={e=>setPassword(e.target.value)}/>
    {error&&<p role="alert" className="error">{error}</p>}<button type="submit" disabled={busy}>{busy?'در حال ورود…':'ورود'}</button>
  </form></section>
}
