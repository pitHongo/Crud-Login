import { useState, useEffect } from 'react'
import Navbar from '../components/Navbar'
import { pedir, mensajeError } from '../api'
import { dinero, fechaCorta, roiTexto, claseRoi } from '../formato'

// Compara el historial del inversor con los eventos abiertos y sugiere en cuáles invertir (y por qué no en otros).
export default function Recomendaciones() {
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => { leer() }, [])

  async function leer() {
    const r = await pedir('/recomendaciones/')
    if (r.ok) setDatos(r.data)
    else setError(mensajeError(r.data))
  }

  async function invertir(ev) {
    const r = await pedir('/inversiones/', { metodo: 'POST', cuerpo: { evento: ev.id, porcentaje: ev.porcentaje_sugerido } })
    if (!r.ok) { setError(mensajeError(r.data)); return }
    setError('')
    leer()
  }

  const resumen = datos?.historial

  return (
    <div className="contenedor ancho">
      <Navbar />
      <h1>Recomendaciones para ti</h1>
      {error && <div className="error">{error}</div>}

      {resumen && (
        <p className="datos">
          {resumen.por_categoria && Object.keys(resumen.por_categoria).length > 0
            ? <>Según tu historial: ROI total <strong className={claseRoi(resumen.roi_total)}>{roiTexto(resumen.roi_total)}</strong>,
                inviertes en promedio <strong>{resumen.porcentaje_promedio} %</strong> (máximo {resumen.porcentaje_maximo} %).</>
            : 'Aún no tienes inversiones en eventos ya realizados, así que no hay historial para comparar.'}
        </p>
      )}

      <h3 className="subtitulo">Te sugerimos invertir en</h3>
      {datos && datos.recomendaciones.length === 0 && <p className="vacio">No hay eventos abiertos que encajen con tu historial por ahora.</p>}
      <div className="tarjetas">
        {datos?.recomendaciones.map(ev => (
          <div className="tarjeta" key={ev.id}>
            <h3>{ev.nombre}</h3>
            <p className="datos">{fechaCorta(ev.fecha)} · {ev.recinto} ({ev.ciudad}) · {ev.categoria}</p>
            <p className="datos">
              Costo del evento: <strong>{dinero(ev.costo_total)}</strong> · Mínimo: <strong>{ev.porcentaje_minimo} %</strong> ·
              Cupo libre: <strong>{ev.porcentaje_disponible} %</strong>
              {ev.roi_categoria !== null && <> · ROI histórico de la categoría: <strong className={claseRoi(ev.roi_categoria)}>{roiTexto(ev.roi_categoria)}</strong></>}
            </p>
            <ul>{ev.razones.map(r => <li key={r}>{r}</li>)}</ul>
            {ev.avisos.map(a => <div className="aviso" key={a}>⚠ {a}</div>)}
            <div className="acciones">
              <button onClick={() => invertir(ev)}>Invertir {ev.porcentaje_sugerido} % ({dinero(ev.monto_sugerido)})</button>
            </div>
          </div>
        ))}
      </div>

      {datos && datos.descartados.length > 0 && (
        <>
          <h3 className="subtitulo">No te los sugerimos porque</h3>
          <div className="tabla-scroll">
            <table className="tabla">
              <thead><tr><th>Evento</th><th>Fecha</th><th>Categoría</th><th>Motivo</th></tr></thead>
              <tbody>
                {datos.descartados.map(ev => (
                  <tr key={ev.id}><td>{ev.nombre}</td><td>{fechaCorta(ev.fecha)}</td><td>{ev.categoria}</td><td>{ev.motivo}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <p className="cambiar">Se comparan la categoría y el porcentaje que ya has invertido con los eventos Programados abiertos.</p>
    </div>
  )
}
