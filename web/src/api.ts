const BASE="/api/v1";
async function request<T>(path:string, init?:RequestInit):Promise<T>{const r=await fetch(BASE+path,{headers:{"Content-Type":"application/json"},...init});if(!r.ok)throw new Error(await r.text());return r.json()}
export const api={
  profile:(resume_text:string)=>request<{id:number,identity:Record<string,string>,missing_identity:string[]}>("/profiles",{method:"POST",body:JSON.stringify({resume_text})}),
  updateIdentity:(id:number,identity:Record<string,string>)=>request<{identity:Record<string,string>,missing_identity:string[]}>(`/profiles/${id}/identity`,{method:"POST",body:JSON.stringify({identity})}),
  application:(payload:unknown)=>request<{id:number,status:string,job_facts:Record<string,string>}>("/applications",{method:"POST",body:JSON.stringify(payload)}),
  analysis:(id:number)=>request<any>(`/applications/${id}/analysis`), proposal:(id:number)=>request<any>(`/applications/${id}/proposal`),
  cvSeed:()=>request<{text:string}>("/cv-template/seed"), resumeStructure:(id:number)=>request<any>(`/applications/${id}/resume-structure`),
  reanalyze:(id:number,notes:string)=>request<any>(`/applications/${id}/reanalyze`,{method:"POST",body:JSON.stringify({notes})}),
  updateCompanyFacts:(id:number,facts:Record<string,string>)=>request<{job_facts:Record<string,string>}>(`/applications/${id}/company-facts`,{method:"POST",body:JSON.stringify({facts})}),
  resumeApproval:(id:number,approved_change_ids:string[],experience_order?:unknown[])=>request<any>(`/applications/${id}/resume-approval`,{method:"POST",body:JSON.stringify({approved_change_ids,experience_order})}),
  resumeRefine:(id:number,feedback:string)=>request<any>(`/applications/${id}/resume-refine`,{method:"POST",body:JSON.stringify({feedback})}),
  resumeFinalize:(id:number)=>request<any>(`/applications/${id}/resume-finalize`,{method:"POST"}),
  brief:(id:number)=>request<any>(`/applications/${id}/cover-brief`), coverApproval:(id:number,approved:boolean,tone?:string,comment?:string)=>request<any>(`/applications/${id}/cover-brief-approval`,{method:"POST",body:JSON.stringify({approved,tone,comment})}),
  coverRefine:(id:number,feedback:string)=>request<any>(`/applications/${id}/cover-refine`,{method:"POST",body:JSON.stringify({feedback})}),
  coverFinalize:(id:number)=>request<any>(`/applications/${id}/cover-finalize`,{method:"POST"}),
  artifacts:(id:number)=>request<any[]>(`/applications/${id}/artifacts`),
  applications:()=>request<any[]>("/applications"),
  updateTracker:(id:number,payload:{applied:boolean,status:string,note?:string})=>request<{tracker_applied:boolean,tracker_status:string,tracker_note:string|null}>(`/applications/${id}/tracker`,{method:"POST",body:JSON.stringify(payload)})
};
