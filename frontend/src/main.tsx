import QueryState from './QueryState'
import {lazy, Suspense, useState, type FormEvent} from 'react'
import {createRoot} from 'react-dom/client'
import {BrowserRouter, NavLink, Route, Routes} from 'react-router-dom'
import {QueryClient, QueryClientProvider, useQuery} from '@tanstack/react-query'
import './style.css'

const client = new QueryClient()
const base = (import.meta.env.VITE_API_URL || '') + '/api/v1'
type Point = {date:string; demand:number}
type Analytics = {total_sales:number; products:number; observations:number; trend:Point[]; anomalies:Record<string,string|number>[]}
type Series = {product:string; store:string}
type Forecast = {model:string; coverage:number; points:Point[]; history:Point[]; comparisons:{model:string;test:{mae:number;rmse:number;wape:number|null}}[]}
type Row = Record<string,string|number|null>
const number = new Intl.NumberFormat()
const freePortfolio = import.meta.env.VITE_FREE_PORTFOLIO === 'true'
const pages = [['/','Overview'],['/datasets','Datasets'],['/forecast','Forecasts'],['/inventory','Inventory'],['/anomalies','Anomalies'],['/scenario','What-if'],['/studio','ML Studio'],['/knowledge','Knowledge'],['/copilot','Copilot'],['/gateway','Gateway traces'],['/account','Account']]

async function api<T>(path:string, token:string, init:RequestInit={}):Promise<T> {
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization','Bearer '+token)
  const response = await fetch(base+path,{...init,headers}).catch(error=>{
    if(freePortfolio) throw new Error('The free demo API may be waking up or suspended. Refresh in a minute.')
    throw error
  })
  if (!response.ok) {
    const body = await response.json().catch(()=>null)
    if(typeof body?.detail === 'string') throw new Error(body.detail)
    if(freePortfolio && [502,503,504].includes(response.status)) {
      throw new Error('The free demo API may be waking up or suspended. Refresh in a minute.')
    }
    throw new Error('Request failed ('+response.status+')')
  }
  return response.json()
}
function useData<T>(path:string,token:string,enabled=true) {
  return useQuery({queryKey:[path,token],queryFn:()=>api<T>(path,token),enabled,retry:false})
}
function Table({rows}:{rows:Row[]}) {
  if (!rows.length) return <p>No records found.</p>
  const columns=Array.from(new Set(rows.flatMap(Object.keys)))
  return <div className="scroll"><table><thead><tr>{columns.map(key=><th key={key}>{key.replaceAll('_',' ')}</th>)}</tr></thead><tbody>
    {rows.map((row,index)=><tr key={index}>{columns.map(key=><td key={key}>{row[key]??'—'}</td>)}</tr>)}
  </tbody></table></div>
}
const SalesChart=lazy(()=>import('./SalesChart'))
function Chart({points}:{points:Point[]}) {
  return <Suspense fallback={<p role="status">Loading chart...</p>}><SalesChart points={points}/></Suspense>
}
function Overview({path,token,anomalies=false}:{path:string;token:string;anomalies?:boolean}) {
  const query=useData<Analytics>(path+'/analytics',token)
  if (!query.data) return <QueryState pending={query.isPending} error={query.error}/>
  const {total_sales,products,observations,trend}=query.data
  if (anomalies) return <><h1>Sales anomalies</h1><section><Table rows={query.data.anomalies}/></section></>
  return <><h1>Retail overview</h1><div className="stats">
    {[[total_sales,'Units sold'],[products,'Products'],[observations,'Observations']].map(([value,label])=>
      <section key={label}><span>{label}</span><strong>{number.format(Number(value))}</strong></section>)}
    </div><section><h2>Daily sales</h2><Chart points={trend}/></section></>
}
function SeriesView({path,token,scenario=false}:{path:string;token:string;scenario?:boolean}) {
  const series=useData<Series[]>(path+'/series',token)
  const [index,setIndex]=useState(0)
  const [horizon,setHorizon]=useState('7')
  const [settings,setSettings]=useState({change:'0',delay:'0',stock:'0'})
  const row=series.data?.[index]??series.data?.[0]
  const params=new URLSearchParams(row ? {...row,...(scenario?settings:{horizon})} : {})
  const lookup=useData<Forecast|{baseline:Row;scenario:Row}>(path+(scenario?'/scenario?':'/forecast?')+params,token,!!row)
  const [message,setMessage]=useState('')
  async function propose() {
    if (!row) return
    try {
      await api(path+'/proposals?'+new URLSearchParams(row),token,{method:'POST'})
      setMessage('Simulated proposal submitted for approval.')
    } catch (error) {setMessage(String(error))}
  }
  return <><h1>{scenario?'What-if simulator':'Demand forecasts'}</h1><section className="controls">
    <label>Product and store<select value={index} onChange={event=>{setIndex(+event.target.value);setMessage('')}}>
      {series.data?.map((item,i)=><option key={i} value={i}>{item.product} · {item.store}</option>)}
    </select></label>
    {scenario ? (Object.keys(settings) as (keyof typeof settings)[]).map(key=><label key={key}>{key==='change'?'Demand change (%)':key==='delay'?'Extra lead days':'Stock adjustment'}
      <input type="number" value={settings[key]} onChange={event=>setSettings({...settings,[key]:event.target.value})}/></label>) :
      <label>Forecast horizon<select value={horizon} onChange={event=>setHorizon(event.target.value)}>{[7,14,30].map(days=><option key={days}>{days}</option>)}</select></label>}
    {token && !scenario && <button onClick={propose}>Propose simulated reorder</button>}
    {message && <p role="status">{message}</p>}</section>
    <QueryState pending={series.isPending || (!!row && lookup.isPending)} error={series.error||lookup.error}/>
    {lookup.data && ('points' in lookup.data ? <section><h2>{lookup.data.model}</h2><Chart points={[...lookup.data.history,...lookup.data.points]}/>
      <p>Held-out interval coverage {Math.round(lookup.data.coverage*100)}%</p>
      <Table rows={lookup.data.comparisons.map(({model,test})=>({model,...test}))}/></section> :
      <section><Table rows={[{case:'Baseline',...lookup.data.baseline},{case:'Scenario',...lookup.data.scenario}]}/></section>)}</>
}
function Inventory({path,token}:{path:string;token:string}) {
  const query=useData<Row[]>(path+'/inventory',token)
  const proposals=useData<{id:string;status:string;evidence:Row}[]>('/proposals',token,!!token)
  const [error,setError]=useState('')
  async function review(id:string,status:string) {
    setError('')
    try {await api('/proposals/'+id+'?status='+status,token,{method:'PATCH'});await proposals.refetch()}
    catch (err) {setError(String(err))}
  }
  return <><h1>Inventory intelligence</h1><section><QueryState pending={query.isPending} error={query.error}/>{query.data && <Table rows={query.data}/>}</section>
    {token && <section><h2>Simulated reorder approvals</h2><QueryState pending={proposals.isPending} error={proposals.error}/>
      {error && <p role="alert">{error}</p>}{proposals.data?.length===0 && <p>No proposals submitted.</p>}
      {proposals.data?.map(item=><div className="proposal" key={item.id}>
        <span>{item.evidence.product} · {item.evidence.store} · {item.evidence.reorder_qty} units · {item.status}</span>
        {item.status==='pending' && <><button onClick={()=>review(item.id,'approved')}>Approve</button><button onClick={()=>review(item.id,'rejected')}>Reject</button></>}
      </div>)}</section>}</>
}
function Datasets({path,token,onImported}:{path:string;token:string;onImported:(id:string)=>void}) {
  const preview=useData<Row[]>(path+'/preview',token)
  const profile=useData<{statistics:Record<string,Row>;missing:Record<string,number>;first_day:string;last_day:string}>(path+'/profile',token)
  const [message,setMessage]=useState('')
  const [busy,setBusy]=useState(false)
  async function upload(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setBusy(true);setMessage('')
    try {
      const result=await api<{id:string;observations:number}>('/datasets',token,{method:'POST',body:new FormData(event.currentTarget)})
      await client.invalidateQueries({queryKey:['/datasets',token]})
      onImported(result.id);setMessage('Imported '+number.format(result.observations)+' observations.')
    } catch(error) {setMessage(String(error))} finally {setBusy(false)}
  }
  async function download() {
    try {
      const response=await fetch(base+path+'/export',{headers:token?{Authorization:'Bearer '+token}:{}})
      if (!response.ok) throw new Error('Could not export dataset')
      const href=URL.createObjectURL(await response.blob())
      const link=document.createElement('a');link.href=href;link.download='retail.csv';link.click()
      setTimeout(()=>URL.revokeObjectURL(href),1000)
    } catch(error) {setMessage(String(error))}
  }
  return <><h1>Datasets</h1><section>{token ? <form onSubmit={upload} className="controls">
    <label>Dataset title<input name="title" required maxLength={100}/></label>
    <label>Retail data<input name="file" type="file" accept=".csv,.xlsx" required/></label>
    <button disabled={busy}>{busy?'Importing…':'Import dataset'}</button>
  </form> : <p>Sign in to import data into your workspace.</p>}
    <button onClick={download}>Export CSV</button>{message && <p role="status">{message}</p>}</section>
    <section><h2>Dataset profile</h2><QueryState pending={profile.isPending} error={profile.error}/>
      {profile.data && <><p>{profile.data.first_day} to {profile.data.last_day}</p>
        <Table rows={Object.entries(profile.data.statistics).map(([field,stats])=>({field,missing:profile.data!.missing[field],...stats}))}/></>}
    </section>
    <section><h2>Recent observations</h2><QueryState pending={preview.isPending} error={preview.error}/>{preview.data && <Table rows={preview.data}/>}</section></>
}
function Account({token,onToken}:{token:string;onToken:(value:string)=>void}) {
  const [register,setRegister]=useState(false)
  const [message,setMessage]=useState('')
  const [busy,setBusy]=useState(false)
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setMessage('');setBusy(true)
    try {
      const payload=Object.fromEntries(new FormData(event.currentTarget))
      const result=await api<{access_token:string}>('/auth/'+(register?'register':'login'),'',{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
      onToken(result.access_token)
    } catch(error) {setMessage(String(error))} finally {setBusy(false)}
  }
  return <><h1>Account</h1><section>{token ? <button onClick={()=>onToken('')}>Sign out</button> : <form onSubmit={submit}>
    <label>Email<input type="email" name="email" required autoComplete="email"/></label>
    <label>Password<input type="password" name="password" required minLength={12} maxLength={128} autoComplete={register?'new-password':'current-password'}/></label>
    <button disabled={busy}>{register?'Create workspace':'Sign in'}</button>
    {!freePortfolio && <button type="button" onClick={()=>{setRegister(!register);setMessage('')}}>{register?'Use existing account':'Register'}</button>}
    {message && <p role="alert">{message}</p>}</form>}</section></>
}
type CopilotAnswer = {answer:string;model:string;reason:string;conversation_id:string;traces?:{tool:string;status:string}[];sources:{id:string;source:number;title:string;excerpt:string}[]}
type ModelVersion = {id:string;dataset:string;product:string;store:string;status:string;promoted_at:string|null;evaluation?:{model:string;scores:Row[];monitoring?:{statistic:number;recent_count:number}}}
function PortfolioBenchmark() {
  const result = useData<{product:string;store:string;classical:{scores:Row[]};lstm:Row}>('/demo/benchmark','')
  return <section><h2>Recorded model comparison</h2>
    <p>Measured offline on one synthetic series. Public forecasts are computed live by the baseline engine.</p>
    <p><a href="https://github.com/ManiKrishnaVadlani/intelliops-ai/blob/main/docs/ARCHITECTURE.md">IntelliOps architecture and technology stack</a></p>
    <QueryState pending={result.isPending} error={result.error}/>
    {result.data && <><p>{result.data.product} / {result.data.store}</p>
      <Table rows={[...result.data.classical.scores,result.data.lstm]}/></>}
  </section>
}
function Intelligence({path,token,mode}:{path:string;token:string;mode:'studio'|'knowledge'|'copilot'}) {
  const options=useData<Series[]>(path+'/series',token,mode!=='knowledge')
  const documents=useData<Row[]>('/documents',token,mode==='knowledge' && !!token)
  const segments=useData<{profiles:{product:string;store:string;average_sales:number;cluster:number;unusual_profile:boolean}[];silhouette:number}>(path+'/segments',token,mode==='studio'&&!freePortfolio)
  const [index,setIndex]=useState(0)
  const [job,setJob]=useState('')
  const [explanation,setExplanation]=useState<{baseline:number;prediction_before_nonnegative_clip:number;features:Row[]}|null>(null)
  async function showExplanation() {
    setBusy(true);setMessage('')
    try {
      const result=await api<{explanation:NonNullable<typeof explanation>}>('/models/'+job+'?explain=true',token)
      setExplanation(result.explanation)
    } catch(error) {setMessage(String(error))} finally {setBusy(false)}
  }
  const [message,setMessage]=useState('')
  const [busy,setBusy]=useState(false)
  const [answer,setAnswer]=useState<CopilotAnswer|null>(null)
  const [thread,setThread]=useState('')
  const threads=useData<{id:string;dataset:string;product:string;store:string}[]>('/conversations',token,mode==='copilot'&&!!token)
  const history=useData<{question:string;response:CopilotAnswer}[]>('/conversations/'+thread,token,!!thread)
  const versions=useData<ModelVersion[]>('/model-versions',token,mode==='studio'&&!!token)
  async function promote(id:string) {
    setBusy(true);setMessage('')
    try {
      await api('/model-versions/'+id+'/promote',token,{method:'POST'})
      await versions.refetch()
    } catch(error) {setMessage(String(error))} finally {setBusy(false)}
  }
  const model=useQuery({
    queryKey:['model',token,job],
    queryFn:()=>api<{status:string;prediction?:Forecast;evaluation?:{scores:Row[]}}>('/models/'+job,token),
    enabled:!!job,
    refetchInterval:query=>['finished','failed','stopped','canceled'].includes(query.state.data?.status??'')?false:1500,
    retry:false,
  })
  const [sources,setSources]=useState<{id:string;title:string;excerpt:string}[]>([])
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setBusy(true);setMessage('')
    const form=event.currentTarget
    const data=new FormData(form)
    try {
      if(mode==='knowledge') {
        if(data.has('file')) {
          const result=await api<{chunks:number}>('/documents',token,{method:'POST',body:data})
          await documents.refetch();setMessage('Indexed '+result.chunks+' chunks.')
          form.reset()
        } else {
          const hits=await api<typeof sources>('/documents/search?'+new URLSearchParams({q:String(data.get('q'))}),token)
          setSources(hits);if(!hits.length)setMessage('No excerpts found.')
        }
      } else {
        const item=options.data?.[index]
        if(!item) throw new Error('Select a product and store')
        const query=new URLSearchParams(item)
        if(mode==='studio') {
          query.set('algorithm',String(data.get('algorithm')??'classical')); const result=await api<{id:string}>(path+'/models?'+query,token,{method:'POST'}); await versions.refetch()
          setExplanation(null);setJob(result.id)
        } else {
          setAnswer(null)
          if(thread) data.set('conversation_id',thread)
          const reply=await api<CopilotAnswer>(path+'/copilot?'+query,token,{method:'POST',body:data})
          setAnswer(reply);setThread(reply.conversation_id)
          await Promise.all([threads.refetch(),client.invalidateQueries({queryKey:['/conversations/'+reply.conversation_id,token]})])
        }
      }
    } catch(error) {setMessage(String(error))} finally {setBusy(false)}
  }
  return <><h1>{mode==='studio'?'ML Studio':mode==='knowledge'?'Knowledge base':'Decision copilot'}</h1>
    {mode==='studio' && freePortfolio && <PortfolioBenchmark/>}
    {mode==='studio' && !freePortfolio && <section><h2>Product and store segments</h2><QueryState pending={segments.isPending} error={segments.error}/>
      {segments.data && <><p>Silhouette score {segments.data.silhouette.toFixed(3)}</p><Table rows={segments.data.profiles.map(profile=>({...profile,unusual_profile:profile.unusual_profile?'Yes':'No'}))}/></>}</section>}
    <section>{freePortfolio && mode!=='copilot' ? <p>Training and document indexing are available in the full local application.</p> : !token ? <p>{freePortfolio ? 'Live AI is reserved for the demo operator. Explore the retail dashboard without an account.' : 'Sign in from Account to use this workspace.'}</p> : <>
      {mode==='knowledge' ? <>
        <form onSubmit={submit}><label>Document<input name="file" type="file" accept=".txt,.md,.pdf,.docx" required/></label><button disabled={busy}>Index document</button></form>
        <form onSubmit={submit}><label>Find excerpts<input name="q" minLength={2} maxLength={1000} required/></label><button disabled={busy}>Search</button></form>
        <QueryState pending={documents.isPending} error={documents.error}/>{documents.data?.length ? <Table rows={documents.data.map(({title})=>({title}))}/> : null}
      </> : <form onSubmit={submit}>
        <label>Product and store<select value={index} onChange={event=>{setIndex(+event.target.value);setThread('');setAnswer(null)}}>
          {options.data?.map((item,i)=><option key={i} value={i}>{item.product} · {item.store}</option>)}
        </select></label>
        {mode==='studio' && <label>Training algorithm<select name="algorithm"><option value="classical">Classical comparison</option><option value="lstm">CPU LSTM</option></select></label>}
        {mode==='copilot' && <><label>Question<input name="question" required minLength={2} maxLength={freePortfolio?400:2000}/></label>
          <label>Evidence workflow<select name="directed"><option value="false">Deterministic evidence + provider answer</option><option value="true">Provider-directed tools</option></select></label><label>Routing policy<select name="policy"><option value="auto">Automatic</option><option value="always-cheap">Always fast</option><option value="always-strong">Always strong</option></select></label></>}
        <button disabled={busy || options.isPending}>{mode==='studio'?'Train models':'Ask copilot'}</button>
      </form>}
    </>}{message && <p role="status">{message}</p>}</section>
    {token && mode==='copilot' && <section><h2>Conversation history</h2>
      <QueryState pending={threads.isPending} error={threads.error}/>
      <label>Saved conversation<select value={thread} onChange={event=>{
        const id=event.target.value
        const item=threads.data?.find(row=>row.id===id)
        if(item) {
          const at=options.data?.findIndex(row=>row.product===item.product&&row.store===item.store)
          if(at!==undefined&&at>=0)setIndex(at)
        }
        setThread(id);setAnswer(null)
      }}><option value="">New conversation</option>{threads.data?.filter(row=>'/datasets/'+row.dataset===path).map(row=><option key={row.id} value={row.id}>{row.product} / {row.store} / {row.id.slice(0,8)}</option>)}</select></label>
      {thread && <QueryState pending={history.isPending} error={history.error}/>}
      {history.data?.map((turn,i)=><article key={i}><h3>{turn.question}</h3><p>{turn.response.answer}</p>
        {turn.response.traces?.length ? <Table rows={turn.response.traces}/> : null}
        {turn.response.sources.map(source=><p key={source.id}>[{source.source}] {source.title} — {source.excerpt}</p>)}
      </article>)}
    </section>}
    {token && mode==='studio' && !freePortfolio && <section><h2>Model registry</h2>
      <QueryState pending={versions.isPending} error={versions.error}/>
      <button onClick={()=>void versions.refetch()}>Refresh registry</button>
      {versions.data?.length===0 && <p>No model versions in this workspace.</p>}
      {versions.data?.map(version=><article key={version.id}>
        <h3>{version.product} / {version.store}</h3>
        <p>{version.status}{version.promoted_at?' · Promoted':''}</p>
        {version.evaluation && <Table rows={version.evaluation.scores}/>}{version.evaluation?.monitoring && <p>Sales distribution KS statistic {version.evaluation.monitoring.statistic.toFixed(3)} across the latest {version.evaluation.monitoring.recent_count} days.</p>}
        <button onClick={()=>{setExplanation(null);setJob(version.id)}}>Open run</button>
        <button disabled={busy||version.status!=='finished'||!!version.promoted_at} onClick={()=>void promote(version.id)}>Promote version</button>
      </article>)}
    </section>}
    {job && <section><h2>Training run</h2><QueryState pending={model.isPending} error={model.error}/>
      {model.data && <p>Job status {model.data.status}</p>}
      {model.data?.prediction && <Chart points={model.data.prediction.points}/>}
      {model.data?.evaluation && <><Table rows={model.data.evaluation.scores}/>
        <button disabled={busy} onClick={showExplanation}>Explain first prediction</button></>}
      {explanation && <><h2>SHAP contributions</h2><p>Reference demand {explanation.baseline.toFixed(2)} units. First estimate before clipping {explanation.prediction_before_nonnegative_clip.toFixed(2)} units.</p>
        <Table rows={explanation.features}/></>}</section>}
    {answer && <section><h2>{answer.model}</h2><p>{answer.reason}</p><p className="whitespace-pre-wrap">{answer.answer}</p></section>}
    {(answer?.sources??sources).map(item=><section key={item.id}><h2>{'source' in item?String(item.source)+'. ':''}{item.title}</h2><p>{item.excerpt}</p></section>)}
  </>
}
function GatewayTraces({token}:{token:string}) {
  const traces=useData<Row[]>('/gateway/traces',token,!!token)
  return <><h1>Gateway traces</h1><section>{token ? <>
    <QueryState pending={traces.isPending} error={traces.error}/>
    <button onClick={()=>void traces.refetch()}>Refresh traces</button>
    {traces.data && <Table rows={traces.data}/>}
  </> : <p>Sign in to view traces for your workspace.</p>}</section></>
}
function App() {
  const [token,setToken]=useState('')
  const [dataset,setDataset]=useState('demo')
  const [dark,setDark]=useState(()=>matchMedia('(prefers-color-scheme: dark)').matches)
  const choices=useData<{id:string;title:string}[]>('/datasets',token)
  const path='/datasets/'+dataset
  return <div className={dark?'shell dark':'shell'}>
    <aside><div className="brand"><span>IO</span> IntelliOps AI</div><nav aria-label="Workspace">
      {pages.map(([url,label])=><NavLink key={url} to={url} end>{label}</NavLink>)}
    </nav></aside><div className="body"><header>
      <label>Active dataset<select value={dataset} onChange={event=>setDataset(event.target.value)}>
        {(choices.data??[{id:'demo',title:'Synthetic retail demo'}]).map(item=><option key={item.id} value={item.id}>{item.title}</option>)}
      </select></label><button onClick={()=>setDark(!dark)}>{dark?'Light theme':'Dark theme'}</button>
    </header><main><Routes>
      <Route path="/" element={<Overview path={path} token={token}/>}/>
      <Route path="/datasets" element={<Datasets path={path} token={token} onImported={setDataset}/>}/>
      <Route path="/forecast" element={<SeriesView key={path} path={path} token={token}/>}/>
      <Route path="/scenario" element={<SeriesView key={path+'scenario'} path={path} token={token} scenario/>}/>
      <Route path="/inventory" element={<Inventory path={path} token={token}/>}/>
      <Route path="/anomalies" element={<Overview path={path} token={token} anomalies/>}/>
      <Route path="/studio" element={<Intelligence key={path+token+'studio'} path={path} token={token} mode="studio"/>}/>
      <Route path="/knowledge" element={<Intelligence key={token+'knowledge'} path={path} token={token} mode="knowledge"/>}/>
      <Route path="/copilot" element={<Intelligence key={path+token+'copilot'} path={path} token={token} mode="copilot"/>}/>
      <Route path="/gateway" element={<GatewayTraces token={token}/>}/>
      <Route path="/account" element={<Account token={token} onToken={value=>{setToken(value);setDataset('demo');if(!value)client.clear()}}/>}/>
      <Route path="*" element={<h1>Page not found</h1>}/>
    </Routes></main></div>
  </div>
}
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter><App/></BrowserRouter></QueryClientProvider>)
