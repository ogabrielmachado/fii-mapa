import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import type { Carteira } from "./tiposCarteira"

export default function Serie({historico,cor="#2563eb"}:{historico:Carteira["historico"],cor?:string}){
  return (
    <ResponsiveContainer width="100%" height={200}>
      <AreaChart data={historico} margin={{ top: 4, right: 16, left: -20, bottom: 0 }}>
        <defs>
          <linearGradient id="gradImoveis" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor={cor} stopOpacity={0.15}/>
            <stop offset="95%" stopColor={cor} stopOpacity={0}/>
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9"/>
        <XAxis
          dataKey="data_referencia"
          tick={{ fontSize: 10, fill: '#94a3b8' }}
          tickFormatter={(v) => v.slice(0, 7)}
          interval="preserveStartEnd"
        />
        <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} allowDecimals={false}/>
        <Tooltip
          contentStyle={{ fontSize: '12px', borderRadius: '8px', border: '1px solid #e2e8f0' }}
          labelFormatter={(v) => `Trimestre: ${v}`}
          formatter={(v) => [`${v} registros`, 'Portfólio']}
        />
        <Area
          isAnimationActive={false} type="linear"
          dataKey="total_imoveis"
          stroke={cor}
          strokeWidth={2}
          fill="url(#gradImoveis)"
          dot={{r:3}}
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}
