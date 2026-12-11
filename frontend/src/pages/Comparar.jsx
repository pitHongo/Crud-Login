import { useState, useEffect } from 'react'
import Navbar from '../components/Navbar'
import { pedir, mensajeError } from '../api'
import { dinero, porcentaje, fechaCorta, roiTexto, claseRoi } from '../formato'

// Filas de la tabla. Las que tienen "campo" resaltan en verde el mejor (mayor) valor.
const FILAS = [
  { etiqueta: 'Fecha', valor: e => fechaCorta(e.fecha) },
  { etiqueta: 'Recinto', valor: e => `${e.recinto} (${e.ciudad})` },
  { etiqueta: 'Aforo', valor: e => e.aforo.toLocaleString('en-US') },
  { etiqueta: 'Asistencia', campo: 'asistencia', valor: e => e.asistencia.toLocaleString('en-US') },
  { etiqueta: 'Ocupación', campo: 'ocupacion', valor: e => porcentaje(e.ocupacion) },
  { etiqueta: 'Nivel', valor: e => <span className={`nivel nivel-${e.nivel.toLowerCase()}`}>{e.nivel}</span> },
  { etiqueta: 'Ingresos por entradas', campo: 'ingresos_entradas', valor: e => dinero(e.ingresos_entradas) },
  { etiqueta: 'Ingresos por merchandising', campo: 'ingresos_merch', valor: e => dinero(e.ingresos_merch) },
  { etiqueta: 'Ingresos totales', campo: 'ingresos_totales', valor: e => dinero(e.ingresos_totales) },
  { etiqueta: 'Ingreso por asistente', campo: 'ingreso_por_asistente', valor: e => dinero(e.ingreso_por_asistente, 2) },
  { etiqueta: 'Categoría', valor: e => e.categoria },
  { etiqueta: 'Costo total', valor: e => dinero(e.costo_total) },
  { etiqueta: 'Utilidad', campo: 'utilidad', valor: e => dinero(e.utilidad) },
  { etiqueta: 'ROI', campo: 'roi', valor: e => <span className={claseRoi(e.roi)}>{roiTexto(e.roi)}</span> },
  { etiqueta: 'Inversores', campo: 'inversores', valor: e => e.inversores },
  { etiqueta: '% del costo financiado', campo: 'porcentaje_invertido', valor: e => porcentaje(e.porcentaje_invertido) },
]

export default function Comparar() {
  const [disponibles, setDisponibles] = useState([])   // eventos Realizados que se pueden comparar
  const [elegidos, setElegidos] = useState(['', '', ''])
  const [resultado, setResultado] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => { cargarDisponibles() }, [])

  async function cargarDisponibles() {
    const r = await pedir('/rendimiento/')
    if (r.ok) setDisponibles([...r.data.eventos].sort((a, b) => a.fecha.localeCompare(b.fecha)))
  }

  function elegir(posicion, valor) {
    const copia = [...elegidos]
    copia[posicion] = valor
    setElegidos(copia)
  }

  async function comparar(e) {
    e.preventDefault()
    const r = await pedir(`/comparar/?ids=${elegidos.filter(Boolean).join(',')}`)
    if (!r.ok) { setError(mensajeError(r.data)); setResultado(null); return }
    setError('')
    setResultado(r.data)
  }

  // Conclusión: qué evento tuvo mejor ROI (solo cuentan los que tienen costos cargados).
  const conRoi = (resultado || []).filter(ev => ev.roi !== null).sort((a, b) => b.roi - a.roi)
  const conclusion = conRoi.length ? { mejor: conRoi[0], peor: conRoi.length > 1 ? conRoi[conRoi.length - 1] : null } : null

  return (
    <div className="contenedor ancho">
      <Navbar />
      <h1>Comparar eventos</h1>
      {error && <div className="error">{error}</div>}
      {disponibles.length < 2 && <p className="vacio">Se necesitan al menos 2 eventos realizados para comparar.</p>}

      <form className="filtros" onSubmit={comparar}>
        {elegidos.map((valor, i) => (
          <label key={i}>Evento {i + 1}{i === 2 ? ' (opcional)' : ''}
            <select value={valor} onChange={e => elegir(i, e.target.value)}>
              <option value="">Elegir...</option>
              {disponibles.map(ev => (
                <option key={ev.id} value={ev.id}
                  disabled={elegidos.some((otro, j) => j !== i && otro === String(ev.id))}>
                  {ev.nombre} - {fechaCorta(ev.fecha)}
                </option>
              ))}
            </select>
          </label>
        ))}
        <button type="submit">Comparar</button>
      </form>

      {resultado && (
        <>
          <div className="tabla-scroll">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Métrica</th>
                  {resultado.map(ev => <th key={ev.id} className="num">{ev.nombre}</th>)}
                </tr>
              </thead>
              <tbody>
                {FILAS.map(fila => {
                  const valores = fila.campo ? resultado.map(ev => ev[fila.campo]).filter(v => v !== null) : []
                  const mejor = valores.length ? Math.max(...valores) : null
                  return (
                    <tr key={fila.etiqueta}>
                      <td>{fila.etiqueta}</td>
                      {resultado.map(ev => (
                        <td key={ev.id} className={`num ${fila.campo && ev[fila.campo] === mejor ? 'mejor' : ''}`}>
                          {fila.valor(ev)}
                        </td>
                      ))}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          {conclusion && (
            <div className="panel">
              <h3 className="subtitulo">Conclusión para el inversor</h3>
              <p className="datos">
                Mejor retorno: <strong>{conclusion.mejor.nombre}</strong> con un ROI de <strong>{roiTexto(conclusion.mejor.roi)}</strong>
                {' '}(utilidad de {dinero(conclusion.mejor.utilidad)} sobre {dinero(conclusion.mejor.costo_total)} de costos).
                {conclusion.peor && <> Menor retorno: <strong>{conclusion.peor.nombre}</strong> ({roiTexto(conclusion.peor.roi)}).</>}
              </p>
              <p className="datos">
                Un evento puede llenar más el recinto y aun así rendir menos si sus costos son altos:
                el ROI compara lo que se ganó contra lo que costó producirlo.
              </p>
            </div>
          )}
          <p className="cambiar">Verde: mejor valor entre los eventos comparados.</p>
        </>
      )}
    </div>
  )
}
