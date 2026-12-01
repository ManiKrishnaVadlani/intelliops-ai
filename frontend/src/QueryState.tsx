export default function QueryState({pending,error}:{pending:boolean;error:Error|null}) {
  if(pending) return <p role="status">Loading…</p>
  if(error) return <p role="alert">{error.message}</p>
  return null
}
