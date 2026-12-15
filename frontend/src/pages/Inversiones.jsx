import { useState, useEffect } from 'react'
import Navbar from '../components/Navbar'
import { pedir, mensajeError, sesion } from '../api'
import { dinero, porcentaje, fechaCorta, roiTexto, claseRoi, ESTADOS, CATEGORIAS } from '../formato'

// Historial del inversor: en qué eventos invirtió, cuánto y cuánto ganó. También permite invertir en un evento abierto.
export default function Inversiones() {
  const [historial, setHistorial] = useState(null)
  const [abiertos, setAbiertos] = useState([])
  const [form, setForm] = useState({ evento: '', porcentaje: '' })
  const [error, setError] = useState('')
  const claveDifuminados = `inversiones_difuminadas_${sesion.usuario()}`
  const [difuminados, setDifuminados] = useState(() => {
    try { return JSON.parse(localStorage.getItem(claveDifuminados) || '[]') } catch { return [] }
  })

  useEffect(() => { leer() }, [])

  async function leer() {
    const [h, a] = await Promise.all([pedir('/mis-inversiones/'), pedir('/eventos-abiertos/')])
    if (h.ok) setHistorial(h.data)
    if (a.ok) setAbiertos(a.data)
  }

  // Solo se ofrecen eventos con costos definidos en los que aún no invirtió.
  const yaInvertidos = new Set((historial?.inversiones || []).map(i => i.evento))
  const disponibles = abiertos.filter(e => Number(e.costo_total) > 0 && !yaInvertidos.has(e.id))
  const elegido = disponibles.find(e => e.id === Number(form.evento))
  const monto = elegido ? (Number(form.porcentaje || 0) / 100) * Number(elegido.costo_total) : 0

  async function invertir(e) {
    e.preventDefault()
    if (!form.evento || !form.porcentaje) { setError('Elige el evento y el porcentaje a invertir.'); return }
    const r = await pedir('/inversiones/', { metodo: 'POST', cuerpo: { evento: Number(form.evento), porcentaje: form.porcentaje } })
    if (!r.ok) { setError(mensajeError(r.data)); return }
    setError('')
    setForm({ evento: '', porcentaje: '' })
    leer()
  }

  async function cancelar(inv) {
    if (!window.confirm(`¿Cancelar tu inversión en ${inv.evento_nombre}?`)) return
    const r = await pedir(`/inversiones/${inv.id}/`, { metodo: 'DELETE' })
    if (!r.ok) { setError(mensajeError(r.data)); return }
    setError('')
    leer()
  }

  function conservarEvento(id) {
    const siguientes = difuminados.filter(x => x !== id)
    setDifuminados(siguientes)
    localStorage.setItem(claveDifuminados, JSON.stringify(siguientes))
  }

  function difuminarEvento(id) {
    if (difuminados.includes(id)) return
    const siguientes = [...difuminados, id]
    setDifuminados(siguientes)
    localStorage.setItem(claveDifuminados, JSON.stringify(siguientes))
  }

  const resumen = historial?.resumen

  return (
    <div className="contenedor ancho">
      <Navbar />
      <h1>Mis inversiones</h1>
      {error && <div className="error">{error}</div>}

      {resumen && (
        <div className="kpis">
          <div className="kpi"><span>Inversiones</span><strong>{resumen.inversiones}</strong></div>
          <div className="kpi"><span>Total invertido</span><strong>{dinero(resumen.total_invertido)}</strong></div>
          <div className="kpi"><span>Ganancia (eventos realizados)</span><strong className={claseRoi(resumen.ganancia_total)}>{dinero(resumen.ganancia_total)}</strong></div>
          <div className="kpi"><span>ROI total</span><strong className={claseRoi(resumen.roi_total)}>{roiTexto(resumen.roi_total)}</strong></div>
          <div className="kpi"><span>Mayor % invertido</span><strong>{resumen.porcentaje_maximo === null ? '-' : porcentaje(resumen.porcentaje_maximo)}</strong></div>
        </div>
      )}

      <h3 className="subtitulo">Nueva inversión</h3>
      <form className="formulario" onSubmit={invertir}>
        <select value={form.evento} onChange={e => setForm({ ...form, evento: e.target.value })}>
          <option value="">Evento abierto...</option>
          {disponibles.map(e => <option key={e.id} value={e.id}>{e.nombre} · {fechaCorta(e.fecha)} · {e.categoria_nombre}</option>)}
        </select>
        <input type="number" min="0.01" max="100" step="0.01" placeholder="% del costo a invertir"
          value={form.porcentaje} onChange={e => setForm({ ...form, porcentaje: e.target.value })} />
        <button type="submit">Invertir</button>
      </form>
      {elegido && (
        <p className="datos">
          Costo del evento: <strong>{dinero(elegido.costo_total)}</strong> · Mínimo: <strong>{Number(elegido.porcentaje_minimo_inversion)} %</strong> ·
          Ya financiado: <strong>{elegido.porcentaje_invertido} %</strong> · Tu aporte: <strong>{dinero(monto, 2)}</strong>
        </p>
      )}
      {disponibles.length === 0 && <p className="vacio">No hay eventos abiertos en los que puedas invertir ahora.</p>}

      <h3 className="subtitulo">Historial</h3>
      {!historial || historial.inversiones.length === 0 ? (
        <p className="vacio">Aún no has invertido en ningún evento.</p>
      ) : (
        <div className="tabla-scroll">
          <table className="tabla">
            <thead>
              <tr>
                <th>Evento</th><th>Fecha</th><th>Categoría</th><th>Estado</th><th className="num">% invertido</th>
                <th className="num">Monto</th><th className="num">Ganancia</th><th className="num">ROI</th><th className="num">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {historial.inversiones.map(i => {
                const estaDifuminado = difuminados.includes(i.id)
                const tieneResultado = i.ganancia !== null && i.roi !== null
                const esPositivo = tieneResultado && i.ganancia >= 0 && i.roi >= 0
                return (
                  <tr key={i.id} className={estaDifuminado ? 'fila-difuminada' : ''}>
                    <td>{i.evento_nombre}</td>
                    <td>{fechaCorta(i.evento_fecha)}</td>
                    <td>{i.categoria}</td>
                    <td><span className={`estado estado-${i.evento_estado}`}>{ESTADOS[i.evento_estado]}</span></td>
                    <td className="num">{porcentaje(i.porcentaje)}</td>
                    <td className="num">{dinero(i.monto_invertido)}</td>
                    <td className={`num ${claseRoi(i.ganancia)}`}>{i.ganancia === null ? '-' : dinero(i.ganancia)}</td>
                    <td className={`num ${claseRoi(i.roi)}`}>{roiTexto(i.roi)}</td>
                    <td className="num acciones">
                      {i.evento_estado === 'programado' && <button className="btn-eliminar" onClick={() => cancelar(i)}>Cancelar</button>}
                      {tieneResultado && (
                        esPositivo
                          ? <button type="button" className="btn-si" onClick={() => conservarEvento(i.id)}>Sí</button>
                          : <button type="button" className="btn-no" disabled={estaDifuminado} onClick={() => difuminarEvento(i.id)}>No</button>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {resumen && Object.keys(resumen.por_categoria).length > 0 && (
        <p className="cambiar">
          ROI promedio por categoría: {Object.entries(resumen.por_categoria).map(([c, r]) => `${CATEGORIAS[c]} ${roiTexto(r)}`).join(' · ')}
        </p>
      )}
      <p className="cambiar">Tu ganancia es tu % de la utilidad del evento (ingresos − costos); solo se calcula cuando el evento ya fue Realizado.</p>
    </div>
  )
}
