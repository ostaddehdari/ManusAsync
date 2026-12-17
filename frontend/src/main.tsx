import {createRoot} from 'react-dom/client'
import Login,{useSession} from './features/auth/Auth'
import Dashboard from './features/dashboard/Dashboard'
import './style.css'
function App(){
 const {session,loading,refresh,signOut}=useSession()
 if(loading)return <main><section aria-live="polite">در حال بررسی نشست…</section></main>
 if(session)return <Dashboard user={session.user} workspaces={session.workspaces} onLogout={signOut}/>
 return <main><header><strong>ManusAsync</strong><span>فضای کاری هوشمند</span></header><Login onSuccess={refresh}/></main>
}
createRoot(document.getElementById('root')!).render(<App/>)
