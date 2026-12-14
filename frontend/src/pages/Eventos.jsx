import { useState, useEffect } from 'react'
import Navbar from '../components/Navbar'
import EventoDetalle from '../components/EventoDetalle'
import { pedir, mensajeError } from '../api'
import { dinero, fechaCorta, ESTADOS, CATEGORIAS } from '../formato'

const VACIO = {
  nombre: '', fecha: '', recinto: '', categoria: 'profesional',
  costo_peleadores: '', costo_recinto: '', costo_publicidad: '', porcentaje_minimo_inversion: '10',
}

export default function Eventos() {
  const [eventos, setEventos] = useState([])
  const [recintos, setRecintos] = useState([])
  const [form, setForm] = useState(VACIO)
  const [ciudad, setCiudad] = useState('')   // filtro: el recinto depende de la ciudad elegida
  const [seleccionado, setSeleccionado] = useState(null)   // id del evento que se está gestionando
  const [error, setError] = useState('')

  useEffect(() => {
    leer()
    leerRecintos()
  }, [])

  async function leer() {
    const r = await pedir('/eventos/')
    if (r.ok) setEventos(r.data)
  }

  async function leerRecintos() {
    const r = await pedir('/recintos/')
    if (r.ok) setRecintos(r.data)
  }

  const cambiar = e => setForm({ ...form, [e.target.name]: e.target.value })

  // Dropdowns en cascada: la ciudad filtra los recintos; al cambiar de ciudad se reinicia el recinto.
  const ciudades = [...new Set(recintos.map(r => r.ciudad))].sort()
  const recintosDeCiudad = recintos.filter(r => r.ciudad === ciudad)
  const elegirCiudad = e => { setCiudad(e.target.value); setForm({ ...form, recinto: '' }) }

  async function crear(e) {
    e.preventDefault()
    if (!form.nombre.trim() || !form.fecha || !form.recinto) { setError('Completa todos los campos.'); return }
    const r = await pedir('/eventos/', {
      metodo: 'POST',
      cuerpo: {
        nombre: form.nombre.trim(), fecha: form.fecha, recinto: Number(form.recinto), categoria: form.categoria,
        costo_peleadores: form.costo_peleadores || 0, costo_recinto: form.costo_recinto || 0,
        costo_publicidad: form.costo_publicidad || 0, porcentaje_minimo_inversion: form.porcentaje_minimo_inversion || 10,
      },
    })
    if (!r.ok) { setError(mensajeError(r.data)); return }
    setError('')
    setForm(VACIO)
    setCiudad('')
    leer()
  }

  async function eliminar(ev) {
    if (!window.confirm(`¿Eliminar ${ev.nombre} y sus ventas?`)) return
    await pedir(`/eventos/${ev.id}/`, { metodo: 'DELETE' })
    if (seleccionado === ev.id) setSeleccionado(null)
    leer()
  }

  const elegido = eventos.find(ev => ev.id === seleccionado)
  const aforo = elegido ? recintos.find(r => r.id === elegido.recinto)?.aforo : null

  return (
    <div className="contenedor ancho">
      <Navbar />
      <h1>Eventos</h1>
      {error && <div className="error">{error}</div>}

      <form className="formulario" onSubmit={crear}>
        <input name="nombre" placeholder="Nombre del evento" value={form.nombre} onChange={cambiar} />
        <input name="fecha" type="date" value={form.fecha} onChange={cambiar} />
        <select value={ciudad} onChange={elegirCiudad}>
          <option value="">Ciudad...</option>
          {ciudades.map(c => <option key={c} value={c}>{c}</option>)}
        </select>
        <select name="recinto" value={form.recinto} onChange={cambiar} disabled={!ciudad}>
          <option value="">Recinto...</option>
          {recintosDeCiudad.map(r => <option key={r.id} value={r.id}>{r.nombre}</option>)}
        </select>
        <select name="categoria" value={form.categoria} onChange={cambiar}>
          {Object.entries(CATEGORIAS).map(([valor, texto]) => <option key={valor} value={valor}>{texto}</option>)}
        </select>
        <input name="costo_peleadores" type="number" min="0" step="0.01" placeholder="Costo peleadores ($)" value={form.costo_peleadores} onChange={cambiar} />
        <input name="costo_recinto" type="number" min="0" step="0.01" placeholder="Costo recinto ($)" value={form.costo_recinto} onChange={cambiar} />
        <input name="costo_publicidad" type="number" min="0" step="0.01" placeholder="Costo publicidad ($)" value={form.costo_publicidad} onChange={cambiar} />
        <input name="porcentaje_minimo_inversion" type="number" min="1" max="100" step="0.01" placeholder="% mínimo de inversión" value={form.porcentaje_minimo_inversion} onChange={cambiar} />
        <button type="submit">Crear evento</button>
      </form>

      {eventos.length === 0 ? (
        <p className="vacio">No hay eventos registrados aún.</p>
      ) : (
        <div className="tabla-scroll">
          <table className="tabla">
            <thead>
              <tr>
                <th>Evento</th><th>Creado por</th><th>Fecha</th><th>Recinto</th><th>Categoría</th><th>Estado</th>
                <th className="num">Costo total</th><th className="num">Inversores</th><th className="num">Asistencia</th><th className="num">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {eventos.map(ev => (
                <tr key={ev.id}>
                  <td>{ev.nombre}</td>
                  <td>{ev.es_mio ? 'Tú' : ev.creador_nombre || 'Administrador'}</td>
                  <td>{fechaCorta(ev.fecha)}</td>
                  <td>{ev.recinto_nombre}</td>
                  <td>{ev.categoria_nombre}</td>
                  <td><span className={`estado estado-${ev.estado}`}>{ESTADOS[ev.estado]}</span></td>
                  <td className="num">{dinero(ev.costo_total)}</td>
                  <td className="num">{ev.inversores} ({ev.porcentaje_invertido} %)</td>
                  <td className="num">{ev.asistencia.toLocaleString('en-US')}</td>
                  <td className="num acciones">
                    {/* Solo el dueño del evento (o el administrador) puede gestionarlo; el servidor también lo exige. */}
                    {ev.puede_gestionar ? (
                      <>
                        <button className="btn-estado" onClick={() => setSeleccionado(ev.id)}>Gestionar</button>
                        <button className="btn-eliminar" onClick={() => eliminar(ev)}>Eliminar</button>
                      </>
                    ) : (
                      <span className="vacio">Solo lectura</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {elegido && (
        <EventoDetalle evento={elegido} aforo={aforo} alCambiar={leer} alCerrar={() => setSeleccionado(null)} />
      )}
    </div>
  )
}
