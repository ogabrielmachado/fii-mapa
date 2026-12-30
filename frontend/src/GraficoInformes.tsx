import {BarChart,Bar,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts'
import type {evolucao} from './evolucao'

export default function GraficoInformes({informes,area}:{informes:ReturnType<typeof evolucao>['informes'],area:boolean}){
  return <ResponsiveContainer width="100%" height={220}>
    <BarChart data={informes} margin={{top:12,right:14,left:0,bottom:4}}>
      <CartesianGrid vertical={false} stroke="#e5edf1"/>
      <XAxis dataKey="data_referencia" tickFormatter={v=>v.slice(5,7)+'/'+v.slice(0,4)}
        tick={{fontSize:11,fill:'#465f73'}} interval="preserveStartEnd" minTickGap={18}/>
      <YAxis width={60} allowDecimals={area} tick={{fontSize:11,fill:'#465f73'}}
        tickFormatter={v=>Number(v).toLocaleString('pt-BR',{notation:'compact'})}/>
      <Tooltip cursor={{fill:'#eef4f7'}} filterNull={false}
        labelFormatter={v=>String(v).split('-').reverse().join('/')}
        formatter={(v,_,item)=>[v==null?'Indisponível':Number(v).toLocaleString('pt-BR')+(item.payload.parcial?' (parcial)':''),area?'Área (m²)':'Registros']}/>
      <Bar dataKey="valor" fill={area?'#2864b1':'#00775e'} maxBarSize={52} radius={[4,4,0,0]} isAnimationActive={false}/>
    </BarChart>
  </ResponsiveContainer>
}
