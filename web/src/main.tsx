import {useEffect,useState} from "react";
import {createRoot} from "react-dom/client";
import {api} from "./api";
import "./style.css";
type Step="intake"|"review"|"brief"|"ready";
function guessLanguage(text:string):"en"|"de"{
 const sample=text.toLowerCase();
 const deHits=(sample.match(/\b(und|der|die|das|mit|für|sie|wir|ein|eine|unser|ihre|kenntnisse|erfahrung|unternehmen|bewerbung|studium|praktikum|werkstudent|arbeiten|jahre)\b/g)||[]).length+(sample.match(/[äöüß]/g)||[]).length;
 const enHits=(sample.match(/\b(and|the|with|for|you|we|our|experience|company|team|role|position|years|working)\b/g)||[]).length;
 return deHits>enHits?"de":"en";
}
function App(){
 const [step,setStep]=useState<Step>("intake"),[name,setName]=useState(""),[resume,setResume]=useState(""),[job,setJob]=useState(""),[company,setCompany]=useState(""),[notes,setNotes]=useState(""),[resumeType,setResumeType]=useState<"fulltime"|"workstudent">("fulltime"),[language,setLanguage]=useState<"en"|"de">("en"),[languageTouched,setLanguageTouched]=useState(false),[availability,setAvailability]=useState(""),[id,setId]=useState<number>(),[analysis,setAnalysis]=useState<any>(),[proposal,setProposal]=useState<any>(),[structure,setStructure]=useState<any>(),[brief,setBrief]=useState<any>(),[coverTone,setCoverTone]=useState(""),[coverApproach,setCoverApproach]=useState(""),[artifacts,setArtifacts]=useState<any[]>([]),[error,setError]=useState(""),[busy,setBusy]=useState(false),[busyLabel,setBusyLabel]=useState("");
 useEffect(()=>{api.cvSeed().then(s=>setResume(r=>r||s.text)).catch(()=>{})},[]);
 const violationMap=(p:any):Record<string,string>=>Object.fromEntries((p?.violations||[]).map((v:string)=>{const i=v.indexOf(":");return [v.slice(0,i),v.slice(i+1).trim()]}));
 const withDefaults=(p:any)=>{const vmap=violationMap(p);return {...p,changes:p.changes.map((c:any)=>vmap[c.id]?{...c,selected:false}:c)}};
 const run=async()=>{try{setBusy(true);setError("");setBusyLabel("Saving your profile…");const p=await api.profile(name,resume);setBusyLabel("Analyzing job match against your resume…");const a=await api.application({profile_id:p.id,job_description:job,company,notes,resume_type:resumeType,language,availability:availability||undefined});setId(a.id);setBusyLabel("Loading match report and resume proposal…");const [x,y,s]=await Promise.all([api.analysis(a.id),api.proposal(a.id),api.resumeStructure(a.id)]);setAnalysis(x);setProposal(withDefaults(y));setStructure(s);setStep("review")}catch(e){setError(String(e))}finally{setBusy(false);setBusyLabel("")}};
 const addNotes=async()=>{if(!id)return;try{setBusy(true);setError("");setBusyLabel("Re-analyzing with your notes…");const next=await api.reanalyze(id,notes);setAnalysis(next.analysis);setProposal(withDefaults(next.proposal))}catch(e){setError(String(e))}finally{setBusy(false);setBusyLabel("")}};
 const toggleChange=(cid:string)=>setProposal({...proposal,changes:proposal.changes.map((c:any)=>c.id===cid?{...c,selected:!c.selected}:c)});
 const toggleExperience=(eid:string)=>setProposal({...proposal,experience_order:proposal.experience_order.map((d:any)=>d.experience_id===eid?{...d,include:!d.include}:d)});
 const moveExperience=(eid:string,dir:number)=>{
  const sorted=[...proposal.experience_order].sort((a:any,b:any)=>a.order-b.order);
  const idx=sorted.findIndex((d:any)=>d.experience_id===eid), swap=idx+dir;
  if(swap<0||swap>=sorted.length)return;
  const a=sorted[idx].order; sorted[idx]={...sorted[idx],order:sorted[swap].order}; sorted[swap]={...sorted[swap],order:a};
  setProposal({...proposal,experience_order:sorted});
 };
 const approveResume=async()=>{if(!id)return;try{setBusy(true);setBusyLabel("Rendering resume and compiling PDF…");const selected=proposal.changes.filter((c:any)=>c.selected).map((c:any)=>c.id);const next=await api.resumeApproval(id,selected,proposal.experience_order);setBrief(next.cover_brief);setCoverTone(next.cover_brief.tone);setCoverApproach(next.cover_brief.approach);setStep("brief")}catch(e){setError(String(e))}finally{setBusy(false);setBusyLabel("")}};
 const approveBrief=async()=>{if(!id)return;try{setBusy(true);setBusyLabel("Drafting cover letter and compiling PDF…");await api.coverApproval(id,true,coverTone,coverApproach);setBusyLabel("Loading artifacts…");setArtifacts(await api.artifacts(id));setStep("ready")}catch(e){setError(String(e))}finally{setBusy(false);setBusyLabel("")}};
 const vmap=violationMap(proposal),flaggedSelected=proposal?proposal.changes.filter((c:any)=>c.selected&&vmap[c.id]).length:0;
 const summaryChange=proposal?.changes.find((c:any)=>c.kind==="summary");
 const skillChanges=proposal?proposal.changes.filter((c:any)=>c.kind==="skill"):[];
 const bulletChangeFor=(bulletId:string)=>proposal?.changes.find((c:any)=>c.kind==="bullet"&&c.id===bulletId);
 const newBulletsFor=(experienceId:string,knownIds:Set<string>)=>proposal?proposal.changes.filter((c:any)=>c.kind==="bullet"&&c.category===experienceId&&!knownIds.has(c.id)):[];
 const orderedExperience=(structure&&proposal)?[...proposal.experience_order].sort((a:any,b:any)=>a.order-b.order).map((d:any)=>({...d,entry:structure.experiences.find((e:any)=>e.id===d.experience_id)})).filter((d:any)=>d.entry):[];
 const ChangeRow=({c}:{c:any})=><label className="change" key={c.id}><input type="checkbox" checked={c.selected} onChange={()=>toggleChange(c.id)} /><span>{c.after}{vmap[c.id]&&<small className="warn"> ⚠ {vmap[c.id]} — flagged for your awareness; selecting it includes it anyway</small>}</span></label>;
 return <main><header><h1>Job Application Tailor</h1><p>Evidence-led tailoring — nothing changes without your approval.</p></header>{error&&<p className="error">{error}</p>}{busy&&<p className="status"><span className="spinner"/>{busyLabel}</p>}
 {step==="intake"&&<section><h2>Start an application</h2><label>Your name<input value={name} onChange={e=>setName(e.target.value)} /></label><label>Your comprehensive resume (pre-filled from your cv/ template)<textarea value={resume} onChange={e=>setResume(e.target.value)} placeholder="SUMMARY: / SKILLS: / EXPERIENCE:" /><small className="muted">Add any experience, bullet, or skill you have that isn't in the template below — the tailoring step can select and reorder from everything here, not just what's currently in your CV.</small></label><label>Company (optional)<input value={company} onChange={e=>setCompany(e.target.value)} /></label>
 <label>Position type<div className="segmented"><button type="button" className={resumeType==="fulltime"?"active":""} onClick={()=>setResumeType("fulltime")}>Full-time</button><button type="button" className={resumeType==="workstudent"?"active":""} onClick={()=>setResumeType("workstudent")}>Working student</button></div></label>
 {resumeType==="workstudent"&&<label>Availability (optional)<input value={availability} onChange={e=>setAvailability(e.target.value)} placeholder="e.g. 20h/week, available from March 2026" /></label>}
 <label>Job description<textarea value={job} onChange={e=>{const v=e.target.value;setJob(v);if(!languageTouched)setLanguage(guessLanguage(v))}} placeholder="Paste the full job description" /></label>
 <label>Resume &amp; letter language<div className="segmented"><button type="button" className={language==="en"?"active":""} onClick={()=>{setLanguage("en");setLanguageTouched(true)}}>English</button><button type="button" className={language==="de"?"active":""} onClick={()=>{setLanguage("de");setLanguageTouched(true)}}>Deutsch</button></div><small className="muted">Auto-detected from the job description above — switch manually if it guessed wrong.</small></label>
 <label>Notes for the tailoring AI (optional)<textarea value={notes} onChange={e=>setNotes(e.target.value)} placeholder="Any experience or context not already in your resume text" /></label><button disabled={busy||resume.length<20||job.length<20||!name} onClick={run}>Analyze match</button></section>}
 {step==="review"&&structure&&<section>
  <h2>Match report: {analysis.score}%</h2><p className="muted">{analysis.formula}</p>
  <div className="columns"><article><h3>Supported</h3><ul>{analysis.strengths.map((x:string)=><li key={x}>{x}</li>)}</ul></article><article><h3>Not proven</h3><ul>{analysis.gaps.map((x:string)=><li key={x}>{x}</li>)}</ul></article></div>
  <h2>Add notes for missed experience</h2><p className="muted">Mention experience the analysis missed, e.g. "I used Kubernetes on the Acme Corp project." Notes become citable evidence, then feed a fresh analysis.</p>
  <textarea value={notes} onChange={e=>setNotes(e.target.value)} placeholder="Add experience or context you think was missed" /><button disabled={busy||!notes.trim()} onClick={addNotes}>Re-analyze with notes</button>
  <h2>Summary</h2>{summaryChange?<ChangeRow c={summaryChange} />:<p className="muted">{structure.summary}</p>}
  <h2>Skills</h2>{structure.skills.map((c:any)=><p key={c.category}><b>{c.category}:</b> {c.items.join(", ")}</p>)}
  {skillChanges.length>0&&<><p className="muted">Proposed additions:</p>{skillChanges.map((c:any)=><label className="change" key={c.id}><input type="checkbox" checked={c.selected} onChange={()=>toggleChange(c.id)} /><span>+ {c.after} <small>({c.category||"new category"})</small>{vmap[c.id]&&<small className="warn"> ⚠ {vmap[c.id]} — flagged for your awareness; selecting it includes it anyway</small>}</span></label>)}</>}
  <h2>Experience</h2><p className="muted">Include, exclude, or reorder which roles appear on the tailored resume.</p>
  {orderedExperience.map((d:any,i:number)=>{const knownIds=new Set<string>(d.entry.bullets.map((b:any)=>b.id));return <div className="experience-card" key={d.experience_id}>
    <div className="experience-head"><label><input type="checkbox" checked={d.include} onChange={()=>toggleExperience(d.experience_id)} /> <b>{d.entry.title}</b>, {d.entry.company} <small>({d.entry.start} – {d.entry.end})</small></label>
    <span className="reorder"><button type="button" disabled={i===0} onClick={()=>moveExperience(d.experience_id,-1)}>↑</button><button type="button" disabled={i===orderedExperience.length-1} onClick={()=>moveExperience(d.experience_id,1)}>↓</button></span></div>
    <ul>{d.entry.bullets.map((b:any)=>{const change=bulletChangeFor(b.id);return <li key={b.id}>{change?<ChangeRow c={change} />:b.text}</li>})}
    {newBulletsFor(d.experience_id,knownIds).map((c:any)=><li key={c.id}><label className="change"><input type="checkbox" checked={c.selected} onChange={()=>toggleChange(c.id)} /><span>+ {c.after}{vmap[c.id]&&<small className="warn"> ⚠ {vmap[c.id]} — flagged for your awareness; selecting it includes it anyway</small>}</span></label></li>)}</ul>
  </div>})}
  {flaggedSelected>0&&<p className="warn">{flaggedSelected} selected item(s) are flagged by the automatic guard. Your selection is final — they'll be included as shown.</p>}
  <button disabled={busy} onClick={approveResume}>Approve selected resume changes</button>
 </section>}
 {step==="brief"&&<section><h2>Approve cover-letter brief</h2><label>Tone<input value={coverTone} onChange={e=>setCoverTone(e.target.value)} /></label><label>Approach<textarea value={coverApproach} onChange={e=>setCoverApproach(e.target.value)} /></label><p className="muted">Edit either field to steer the letter — for example a warmer tone, or an approach that leads with a specific project.</p><h3>Key messages</h3><ul>{brief.key_messages.map((x:string)=><li key={x}>{x}</li>)}</ul><h3>Cautions</h3><ul>{brief.cautions.map((x:string)=><li key={x}>{x}</li>)}</ul><button disabled={busy} onClick={approveBrief}>Approve brief and generate letter source</button></section>}
 {step==="ready"&&<section><h2>Artifacts ready</h2><p>Both approvals are recorded. Download the rendered PDFs or their reviewable LaTex sources below.</p><ul>{artifacts.map(a=><li key={a.id}><a href={`/api/v1/artifacts/${a.id}/download`}>{a.kind}</a> <small>{a.checksum.slice(0,12)}</small></li>)}</ul><button onClick={()=>location.reload()}>Start another application</button></section>}
 </main>}
createRoot(document.getElementById("root")!).render(<App/>);
