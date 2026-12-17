import {useEffect,useState} from 'react'
import type {FormEvent} from 'react'
import {api} from '../../lib/api'
import Artifacts from '../artifacts/Artifacts'
type Conversation={id:string,title:string,account_id:string}
type Message={id:string,role:string,content:string}
type Task={id:string,status:string,events?:{kind:string,payload:{text?:string,state?:string}}[]}
export default function Chat({account}:{account:string}){
 const [items,setItems]=useState<Conversation[]>([]),[selected,setSelected]=useState(''),[messages,setMessages]=useState<Message[]>([]),[prompt,setPrompt]=useState(''),[task,setTask]=useState<Task|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[output,setOutput]=useState("text")
 async function reload(){const r=await api<{results:Conversation[]}>('conversations/');setItems(r.results.filter(c=>c.account_id===account))}
 async function history(id:string){setMessages((await api<{messages:Message[]}>('conversations/'+id+'/')).messages)}
 useEffect(()=>{setSelected('');setMessages([]);setTask(null);void reload().catch(e=>setError(e.message))},[account])
 useEffect(()=>{if(!task||!['queued','running'].includes(task.status))return;const timer=setInterval(()=>{void api<Task>('tasks/'+task.id+'/').then(t=>{setTask(t);if(!['queued','running'].includes(t.status))void history(selected)}).catch(e=>setError(e.message))},1500);return()=>clearInterval(timer)},[task,selected])
 async function newChat(){try{const c=await api<Conversation>('conversations/',{method:'POST',body:JSON.stringify({account_id:account,title:'گفتگوی جدید'})});await reload();setSelected(c.id);setMessages([]);setTask(null)}catch(e){setError((e as Error).message)}}
 async function send(e:FormEvent){e.preventDefault();setBusy(true);setError('');try{const t=await api<Task>('tasks/',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({conversation_id:selected,prompt,output_types:[output]})});setTask(t);setPrompt('')}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 return <div className="chat"><h3>گفتگوها</h3><button onClick={()=>void newChat()}>گفتگوی جدید</button><select aria-label="انتخاب گفتگو" value={selected} onChange={e=>{setSelected(e.target.value);setTask(null);if(e.target.value)void history(e.target.value);else setMessages([])}}><option value="">انتخاب گفتگو</option>{items.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select><div aria-live="polite">{messages.map(m=><p key={m.id} className={'message '+m.role}>{m.content}</p>)}
 {task?.status==='succeeded'&&<Artifacts task={task.id}/>} {task&&<p>وضعیت: {task.status} {['queued','running'].includes(task.status)&&task.events?.filter(x=>x.kind==='delta').map(x=>x.payload.text).join('')}</p>}</div>
 {selected&&<form onSubmit={send}><label htmlFor={'prompt-'+account}>پیام</label><textarea id={'prompt-'+account} value={prompt} required onChange={e=>setPrompt(e.target.value)}/><label>نوع خروجی<select value={output} onChange={e=>setOutput(e.target.value)}>{["text","image","audio","file"].map(x=><option key={x}>{x}</option>)}</select></label><button disabled={busy||!!task&&['queued','running'].includes(task.status)}>ارسال</button></form>}{error&&<p role="alert">{error}</p>}</div>
}
