import {Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis} from 'recharts'
type Point = {date:string; demand:number}
export default function SalesChart({points}:{points:Point[]}) {
  return <div role="img" aria-label="Daily unit demand chart"><ResponsiveContainer width="100%" height={300}>
    <AreaChart data={points} margin={{top:16,right:20,left:0,bottom:10}}>
      <CartesianGrid vertical={false} stroke="var(--line)"/><XAxis dataKey="date" tickFormatter={value=>value.slice(5)} minTickGap={35}/><YAxis width={55}/><Tooltip/>
      <Area type="monotone" dataKey="demand" name="Units" stroke="#14a69a" fill="#14a69a" fillOpacity={.18}/>
    </AreaChart>
  </ResponsiveContainer></div>
}
