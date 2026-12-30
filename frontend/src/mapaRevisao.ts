import {circleMarker, latLng, map, tileLayer, type LatLng} from 'leaflet'
import 'leaflet/dist/leaflet.css'
import './mapaRevisao.css'

function iniciar(){
  const form=document.querySelector<HTMLFormElement>('form#revisao')
  if(!form)return
  const campo=(nome:string)=>form.elements.namedItem(nome) as HTMLInputElement
  const lat=campo('lat'),lon=campo('lon'),conferido=campo('confirmar')
  const abrir=document.querySelector<HTMLButtonElement>('#abrirMapa')!
  const painel=document.querySelector<HTMLElement>('#painelMapa')!
  const aviso=document.querySelector<HTMLElement>('#avisoMapa')!
  const desfazer=document.querySelector<HTMLButtonElement>('#desfazerPonto')!
  function ler(s:string){
    const valor=s.trim().replace(',','.').replace('−','-')
    return /^-?\d{1,3}(\.\d{1,12})?$/.test(valor)?Number(valor):NaN
  }
  function atual(){
    const a=ler(lat.value),b=ler(lon.value)
    return lat.value.trim() && lon.value.trim() && a>=-34 && a<=6 && b>=-74 && b<=-28 ? latLng(a,b):null
  }
  function alterar(a:string,b:string){
    lat.value=a
    lon.value=b
    conferido.checked=false
  }
  for(const entrada of [lat,lon])entrada.addEventListener('input',()=>{conferido.checked=false})
  const dialogo=document.querySelector<HTMLDialogElement>('#conferencia')
  if(dialogo && typeof dialogo.showModal==='function'){
    const enviar=dialogo.querySelector<HTMLButtonElement>('#confirmarPonto')!
    const motivo=campo('motivo')
    dialogo.querySelector('#editarPonto')!.addEventListener('click',()=>dialogo.close())
    form.addEventListener('submit',evento=>{
      if(evento.submitter===enviar && dialogo.open){
        dialogo.close()
        return
      }
      evento.preventDefault()
      const restaurar=(evento.submitter as HTMLButtonElement|null)?.value==='restaurar'
      const ponto=atual()
      if(!restaurar && !ponto){
        const a=ler(lat.value)
        const entrada=a>=-34 && a<=6?lon:lat
        entrada.setCustomValidity(entrada===lat?'Informe uma latitude entre −34 e 6.':'Informe uma longitude entre −74 e −28.')
        entrada.reportValidity()
        entrada.setCustomValidity('')
        return
      }
      if(motivo.value.trim().length<5){
        motivo.setCustomValidity('Informe pelo menos cinco caracteres além dos espaços nas extremidades.')
        motivo.reportValidity()
        motivo.setCustomValidity('')
        return
      }
      dialogo.querySelector('#fontePonto')!.textContent=motivo.value.trim()
      dialogo.querySelector('#destinoPonto')!.textContent=restaurar
        ? 'Usar o dado automático. O endereço pode ficar sem coordenadas.'
        : ponto!.lat+', '+ponto!.lng+' (manual)'
      enviar.value=restaurar?'restaurar':'salvar'
      enviar.textContent=restaurar?'Confirmar retorno ao automático':'Confirmar coordenadas'
      dialogo.showModal()
    })
  }
  abrir.hidden=false
  abrir.addEventListener('click',()=>{
    painel.hidden=false
    abrir.hidden=true
    const inicial=atual()
    const mapa=map('mapaRevisao',{maxBounds:[[-42,-85],[15,-18]],minZoom:3,maxZoom:19})
      .setView(inicial || [-15,-51],inicial?17:4)
    const falha=document.querySelector<HTMLElement>('#erroMosaico')!
    const camada=tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
      attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      referrerPolicy:'origin',maxZoom:19
    })
    camada.on('tileerror',()=>{falha.hidden=false})
    camada.on('load',()=>{
      const imagens=camada.getContainer()?.querySelectorAll('img')
      falha.hidden=!!imagens?.length && [...imagens].every(img=>img.naturalWidth>0)
    })
    camada.addTo(mapa)
    const cancelar=document.querySelector<HTMLButtonElement>('#cancelarPrevia')!
    const usar=document.querySelector<HTMLButtonElement>('#usarPonto')!
    const centralizar=document.querySelector<HTMLButtonElement>('#centralizar')!
    const centro=document.querySelector<HTMLButtonElement>('#marcarCentro')!
    const anterior=circleMarker([0,0],{color:'#102c3d',fillOpacity:1,radius:9,interactive:false})
    const proposta=circleMarker([0,0],{color:'#fff',fillColor:'#008459',weight:3,fillOpacity:1,radius:8,interactive:false})
    let escolha:LatLng|null=null
    function limpar(){
      escolha=null
      proposta.remove()
      usar.disabled=true
      cancelar.hidden=true
      lat.setCustomValidity('')
    }
    function atualizar(){
      limpar()
      anterior.remove()
      const p=atual()
      if(p)anterior.setLatLng(p).addTo(mapa)
      centralizar.disabled=!p
      desfazer.disabled=lat.value===lat.defaultValue && lon.value===lon.defaultValue
      aviso.textContent=p?'O círculo azul indica as coordenadas do formulário.':'Amplie até o imóvel ou digite as coordenadas abaixo.'
    }
    function selecionar(p:LatLng){
      limpar()
      if(mapa.getZoom()<16){
        aviso.textContent='Aproxime o mapa até o nível 16 para escolher o ponto.'
        return
      }
      if(p.lat < -34 || p.lat > 6 || p.lng < -74 || p.lng > -28){
        aviso.textContent='Ponto fora dos limites aceitos. Escolha outra posição.'
        return
      }
      if(!falha.hidden || camada.isLoading()){
        aviso.textContent='Aguarde o mapa completo ou informe as coordenadas manualmente.'
        return
      }
      escolha=p
      cancelar.hidden=false
      lat.setCustomValidity('Use o ponto escolhido ou descarte a prévia antes de salvar.')
      proposta.setLatLng(p).addTo(mapa)
      usar.disabled=false
      aviso.textContent='Prévia em verde · '+p.lat.toFixed(7)+', '+p.lng.toFixed(7)
    }
    mapa.on('click',e=>selecionar(e.latlng))
    mapa.on('movestart',()=>{if(escolha)atualizar()})
    cancelar.onclick=atualizar
    centro.onclick=()=>selecionar(mapa.getCenter())
    centralizar.onclick=()=>{
      const p=atual()
      if(p)mapa.setView(p,17,{animate:false})
    }
    usar.onclick=()=>{
      if(!escolha)return
      alterar(escolha.lat.toFixed(7),escolha.lng.toFixed(7))
      atualizar()
      aviso.textContent='Coordenadas preenchidas. Confira os registros antes de salvar.'
    }
    desfazer.onclick=()=>{
      alterar(lat.defaultValue,lon.defaultValue)
      atualizar()
      const p=atual()
      mapa.setView(p || [-15,-51],p?17:4,{animate:false})
    }
    for(const entrada of [lat,lon])entrada.addEventListener('input',atualizar)
    atualizar()
    mapa.getContainer().focus()
  },{once:true})
}
iniciar()
