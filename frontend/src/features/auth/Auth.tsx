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
  const [reset]=useState(()=>{const p=new URLSearchParams(window.location.search);return {uid:p.get('reset_uid'),token:p.get('reset_token')}})
  const [mode,setMode]=useState(reset.uid&&reset.token?'confirm':'login')
  const [notice,setNotice]=useState('')
  useEffect(()=>{if(reset.uid&&reset.token)window.history.replaceState({},'',window.location.pathname)},[reset])
  async function submit(e:FormEvent){e.preventDefault();setBusy(true);setError('');try{
    if(mode==='request'){await api('auth/password/reset/',{method:'POST',body:JSON.stringify({email})});setNotice('اگر حساب معتبر باشد، پیام بازیابی ارسال می‌شود.');setMode('login')}
    else if(mode==='confirm'){await api('auth/password/reset/confirm/',{method:'POST',body:JSON.stringify({uid:reset.uid,token:reset.token,password})});setPassword('');setNotice('رمز تغییر کرد. وارد شوید.');setMode('login')}
    else {await api('auth/login/',{method:'POST',body:JSON.stringify({email,password})});setPassword('');await onSuccess()}
  }catch(e){setError(e instanceof Error?e.message:'خطا در ورود')}finally{setBusy(false)}}
  return <section className="auth-panel"><p className="eyebrow">فضای کاری هوشمند</p><h1>{mode==='login'?'ورود به ManusAsync':'بازیابی رمز عبور'}</h1>{notice&&<p role="status">{notice}</p>}<form onSubmit={submit}>
    {mode!=='confirm'&&<><label htmlFor="email">ایمیل</label><input id="email" type="email" dir="ltr" autoComplete="username" required value={email} onChange={e=>setEmail(e.target.value)}/></>}
    {mode!=='request'&&<><label htmlFor="password">{mode==='confirm'?'رمز جدید':'رمز عبور'}</label><input id="password" type="password" dir="ltr" autoComplete={mode==='confirm'?'new-password':'current-password'} required value={password} onChange={e=>setPassword(e.target.value)}/></>}
    {error&&<p role="alert" className="error">{error}</p>}<button type="submit" disabled={busy}>{busy?'در حال پردازش…':mode==='login'?'ورود':'ادامه'}</button>
  </form><button className="secondary" onClick={()=>{setMode(mode==='login'?'request':'login');setError('');setNotice('')}}>{mode==='login'?'فراموشی رمز عبور':'بازگشت به ورود'}</button></section>
}
