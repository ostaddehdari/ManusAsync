import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

function App() {
  const [status,setStatus]=useState('در حال بررسی')
  useEffect(()=>{
    const controller=new AbortController()
    fetch('/ManusAsync/api/health/',{signal:controller.signal,credentials:'same-origin'})
      .then(r=>{if(!r.ok)throw Error('Unavailable');return r.json()})
      .then(data=>setStatus(data.status==='ok'?'سالم':'در دسترس نیست'))
      .catch(()=>{if(!controller.signal.aborted)setStatus('در دسترس نیست')})
    return ()=>controller.abort()
  },[])
  return <main><header><strong>ManusAsync</strong><span>محیط توسعه</span></header><section><p className="eyebrow">فضای کاری هوشمند</p><h1>ساختار پایه آمادهٔ توسعه است.</h1><p>مدیریت حساب‌ها، گفت‌وگوها و اجرای وظایف در مراحل بعدی فعال می‌شود.</p><div className="status" aria-live="polite"><span>سلامت API</span><strong>{status}</strong></div></section></main>
}
createRoot(document.getElementById('root')!).render(<App/>)
