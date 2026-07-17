const BASE="/api/v1";
async function request<T>(path:string, init?:RequestInit):Promise<T>{const r=await fetch(BASE+path,{headers:{"Content-Type":"application/json"},...init});if(!r.ok)throw new Error(await r.text());return r.json()}
export const api={
  profile:(name:string,resume_text:string)=>request<{id:number}>("/profiles",{method:"POST",body:JSON.stringify({name,resume_text})}),
  application:(payload:unknown)=>request<{id:number,status:string}>("/applications",{method:"POST",body:JSON.stringify(payload)}),
  analysis:(id:number)=>request<any>(`/applications/${id}/analysis`), proposal:(id:number)=>request<any>(`/applications/${id}/proposal`),
  cvSeed:()=>request<{text:string}>("/cv-template/seed"), resumeStructure:(id:number)=>request<any>(`/applications/${id}/resume-structure`),
  reanalyze:(id:number,notes:string)=>request<any>(`/applications/${id}/reanalyze`,{method:"POST",body:JSON.stringify({notes})}),
  resumeApproval:(id:number,approved_change_ids:string[],experience_order?:unknown[])=>request<any>(`/applications/${id}/resume-approval`,{method:"POST",body:JSON.stringify({approved_change_ids,experience_order})}),
  brief:(id:number)=>request<any>(`/applications/${id}/cover-brief`), coverApproval:(id:number,approved:boolean,tone?:string,comment?:string)=>request<any>(`/applications/${id}/cover-brief-approval`,{method:"POST",body:JSON.stringify({approved,tone,comment})}),
  artifacts:(id:number)=>request<any[]>(`/applications/${id}/artifacts`)
};
