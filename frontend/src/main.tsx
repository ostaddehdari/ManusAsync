import { useState } from 'react'
import { createRoot } from 'react-dom/client'
import Login,{useSession} from './features/auth/Auth'
import Accounts from './features/accounts/Accounts'
import './style.css'
function App() {
  const {session,loading,refresh,signOut}=useSession()
  const [error,setError]=useState('')
  return <main><header><strong>ManusAsync</strong>{session?<button className="secondary" onClick={()=>{void signOut().catch(e=>setError(e.message))}}>خروج</button>:<span>فضای کاری</span>}</header>
    {loading?<section aria-live="polite">در حال بررسی نشست…</section>:session?<section><p className="eyebrow">خوش آمدید</p><h1>{session.user.display_name||session.user.email}</h1><h2>فضاهای کاری</h2>{session.workspaces.length? <ul>{session.workspaces.map(w=><li key={w.id}>{w.name}</li>)}</ul>:<p>هنوز فضای کاری در اختیار ندارید.</p>}{session.workspaces[0]&&<Accounts workspace={session.workspaces[0].id}/>} {error&&<p role="alert">{error}</p>}</section>:<Login onSuccess={refresh}/>}</main>
}
createRoot(document.getElementById('root')!).render(<App/>)
