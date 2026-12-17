const BASE = '/ManusAsync/api/v1/'
let csrfToken = ''
export async function api<T>(path:string, options:RequestInit = {}):Promise<T> {
  const method=options.method??'GET'
  if (!['GET','HEAD'].includes(method) && !csrfToken) {
    const csrf=await api<{csrfToken:string}>('auth/csrf/')
    csrfToken=csrf.csrfToken
  }
  const r=await fetch(BASE+path,{...options,credentials:'same-origin',headers:{...(options.body instanceof FormData?{}:{'Content-Type':'application/json'}),...(csrfToken?{'X-CSRFToken':csrfToken}:{}),...options.headers}})
  const data=await r.json().catch(()=>({}))
  if(!r.ok)throw new Error(data?.error?.message??'خطا در ارتباط با سامانه')
  if(data.csrfToken)csrfToken=data.csrfToken
  return data as T
}
export function clearSession(){ csrfToken='' }
