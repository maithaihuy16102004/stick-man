export async function api<T>(path:string, init?:RequestInit):Promise<T>{
  const response=await fetch(path,init);
  const data=await response.json().catch(()=>({detail:`HTTP ${response.status}`}));
  if(!response.ok) throw new Error(data.detail||data.error||`HTTP ${response.status}`);
  return data as T;
}
export const json=(method:string,body:unknown):RequestInit=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
export const bytes=(n:number)=>n<1024?`${n} B`:n<1048576?`${(n/1024).toFixed(1)} KB`:n<1073741824?`${(n/1048576).toFixed(1)} MB`:`${(n/1073741824).toFixed(1)} GB`;
