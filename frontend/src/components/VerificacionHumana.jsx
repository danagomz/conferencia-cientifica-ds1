import { forwardRef, useImperativeHandle, useRef, useState } from 'react'
import { Turnstile } from '@marsidev/react-turnstile'

const CLAVE_SITIO = import.meta.env.VITE_TURNSTILE_SITE_KEY

// Con VITE_TURNSTILE_SITE_KEY definida se muestra el widget real de Cloudflare
// Turnstile. Sin ella (desarrollo local) se usa la casilla simulada, que el
// backend solo acepta con DEBUG activo y sin TURNSTILE_SECRET_KEY.
export const VerificacionHumana = forwardRef(function VerificacionHumana(
  { alCambiar, deshabilitada = false },
  referencia,
) {
  const [verificado, establecerVerificado] = useState(false)
  const referenciaTurnstile = useRef(null)

  function reiniciar() {
    establecerVerificado(false)
    alCambiar(null)
    referenciaTurnstile.current?.reset()
  }

  useImperativeHandle(referencia, () => ({ reiniciar }))

  if (CLAVE_SITIO) {
    return (
      <div className="flex justify-center">
        <Turnstile
          ref={referenciaTurnstile}
          siteKey={CLAVE_SITIO}
          options={{ language: 'es', theme: 'light' }}
          onSuccess={(token) => alCambiar(token)}
          onExpire={() => alCambiar(null)}
          onError={() => alCambiar(null)}
        />
      </div>
    )
  }

  function verificar() {
    establecerVerificado(true)
    alCambiar('token-de-prueba')
  }

  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={verificado}
      disabled={deshabilitada || verificado}
      onClick={verificar}
      className="flex w-full items-center gap-3 rounded-xl border-2 border-highlight bg-panel px-4 py-3 text-left disabled:cursor-default"
    >
      <span
        className={`grid h-7 w-7 place-items-center rounded-md border-2 ${
          verificado ? 'border-brand bg-brand text-brand-fg' : 'border-highlight bg-page'
        }`}
      >
        {verificado && '✓'}
      </span>
      <span className="font-medium">No soy un robot</span>
      <span className="ml-auto text-xs text-muted">Simulación</span>
    </button>
  )
})
