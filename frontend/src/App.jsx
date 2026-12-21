import { lazy, Suspense } from "react";
import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { ProveedorAutenticacion } from "./autenticacion/ProveedorAutenticacion";
import { useAutenticacion } from "./autenticacion/useAutenticacion";
import {
  ROLES_DISPONIBLES,
  RUTA_ELEGIR_ROL,
  rutaInicial,
} from "./autenticacion/roles";
import { FormularioInicioSesion } from "./components/FormularioInicioSesion";
import { RegistroAutor } from "./pages/RegistroAutor";
import { InicioRol } from "./pages/InicioRol";
import { RegistroArticulo } from "./pages/RegistroArticulo";
import { ConfiguracionConferencia } from "./pages/ConfiguracionConferencia";
import { AgendaEvento } from "./pages/AgendaEvento";
import { AgendaGeneral } from "./pages/AgendaGeneral";
import { CrearUsuario } from "./pages/CrearUsuario";
import { SelectorRol } from "./pages/SelectorRol";
import ListadoArticulos from "./pages/articulos/ListadoArticulos";
import { VersionesArticulo } from "./pages/articulos/VersionesArticulo";
import { EditarArticulo } from "./pages/articulos/EditarArticulo";
import { ListadoUsuarios } from "./pages/usuarios/ListadoUsuarios";
import { AsignacionEvaluadores } from "./pages/evaluadores/AsignacionEvaluadores";
import { MisAsignaciones } from "./pages/evaluadores/MisAsignaciones";
import { DetalleAsignacion } from "./pages/evaluadores/DetalleAsignacion";
import { EvaluacionArticulo } from "./pages/evaluadores/EvaluacionArticulo";
import { RevisionEvaluaciones } from "./pages/comite/RevisionEvaluaciones";
import { ConsultaAvalesComite } from "./pages/comite/ConsultaAvalesComite";
import { RetroalimentacionArticulo } from "./pages/articulos/RetroalimentacionArticulo";
import { RevisionFinalArticulo } from "./pages/comite/RevisionFinalArticulo";
import { EditarAgenda } from "./pages/comite/EditarAgenda";
import { CrearConferencia } from "./pages/CrearConferencia";

const EditarUsuario = lazy(() =>
  import("./pages/EditarUsuario").then(({ EditarUsuario: pagina }) => ({
    default: pagina,
  })),
);

function PaginaInicioSesion() {
  const { sesion, iniciarSesion } = useAutenticacion();
  if (sesion) return <Navigate to={rutaInicial(sesion)} replace />;
  return <FormularioInicioSesion alEnviar={iniciarSesion} />;
}

function RequiereSesion() {
  const { sesion } = useAutenticacion();
  return sesion ? <Outlet /> : <Navigate to="/login" replace />;
}

function PaginaSeleccionRol() {
  const { sesion } = useAutenticacion();
  return sesion.roles.length > 1 ? (
    <SelectorRol />
  ) : (
    <Navigate to={rutaInicial(sesion)} replace />
  );
}

function PaginaAsignacionEvaluadores() {
  const { sesion } = useAutenticacion();

  if (!sesion.rolActivo) {
    return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  }

  if (sesion.rolActivo !== "COMITE") {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }

  return <AsignacionEvaluadores />;
}

// SDGC-212 pantallas del evaluador son solo para el rol activo COMITE.
function PaginaSoloComite({ children }) {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (sesion.rolActivo !== "COMITE")
    return <Navigate to={rutaInicial(sesion)} replace />;
  return children;
}

function PaginaSoloRol({ rol }) {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (sesion.rolActivo !== rol)
    return <Navigate to={rutaInicial(sesion)} replace />;
  return <InicioRol rol={rol} />;
}

function PaginaArticulos() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (!["ADMIN", "COMITE"].includes(sesion.rolActivo)) {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }
  return <ListadoArticulos />;
}

function PaginaMisArticulos() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (sesion.rolActivo !== "AUTOR")
    return <Navigate to={rutaInicial(sesion)} replace />;
  return <ListadoArticulos modo="propios" />;
}

function PaginaRetroalimentacionAutor() {
  const { sesion } = useAutenticacion();

  if (!sesion.rolActivo) {
    return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  }

  if (sesion.rolActivo !== "AUTOR") {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }

  return <RetroalimentacionArticulo />;
}

function PaginaVersionesArticulo() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (sesion.rolActivo !== "AUTOR")
    return <Navigate to={rutaInicial(sesion)} replace />;
  return <VersionesArticulo />;
}

function PaginaEditarArticulo() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (sesion.rolActivo !== "AUTOR")
    return <Navigate to={rutaInicial(sesion)} replace />;
  return <EditarArticulo />;
}

function PaginaRegistroArticulo() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (sesion.rolActivo !== "AUTOR")
    return <Navigate to={rutaInicial(sesion)} replace />;
  return <RegistroArticulo />;
}

function PaginaConfiguracionConferencia() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (!["ADMIN", "COMITE"].includes(sesion.rolActivo)) {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }
  return <ConfiguracionConferencia />;
}

function PaginaAgendaEvento() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (!["ADMIN", "COMITE"].includes(sesion.rolActivo)) {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }
  return <AgendaEvento />;
}

// SDGC-293 (CA-165 y CA-172): solo el comité científico edita la agenda.
function PaginaEditarAgenda() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (sesion.rolActivo !== "COMITE") {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }
  return <EditarAgenda />;
}

function PaginaCrearUsuario() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (!["ADMIN", "COMITE"].includes(sesion.rolActivo)) {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }
  return <CrearUsuario />;
}

function PaginaCrearConferencia() {
  const { sesion } = useAutenticacion();
  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  if (!["ADMIN", "COMITE"].includes(sesion.rolActivo)) {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }
  return <CrearConferencia />;
}

// Cualquier usuario autenticado puede editar sus propios datos.
function PaginaEditarPerfil() {
  return <EditarUsuario />;
}

// La edición de otras cuentas requiere ADMIN o COMITE.
function PaginaEditarOtroUsuario() {
  const { sesion } = useAutenticacion();

  if (!sesion.rolActivo) {
    return <Navigate to={RUTA_ELEGIR_ROL} replace />;
  }

  if (!["ADMIN", "COMITE"].includes(sesion.rolActivo)) {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }

  return <EditarUsuario />;
}

function PaginaUsuarios() {
  const { sesion } = useAutenticacion();

  if (!sesion.rolActivo) return <Navigate to={RUTA_ELEGIR_ROL} replace />;

  if (!["ADMIN", "COMITE"].includes(sesion.rolActivo)) {
    return <Navigate to={rutaInicial(sesion)} replace />;
  }

  return <ListadoUsuarios />;
}

function RedireccionInicial() {
  const { sesion } = useAutenticacion();
  return <Navigate to={sesion ? rutaInicial(sesion) : "/login"} replace />;
}

function Aplicacion() {
  return (
    <ProveedorAutenticacion>
      <Suspense
        fallback={
          <div role="status" aria-live="polite" className="p-8 text-center">
            Cargando pantalla...
          </div>
        }
      >
        <Routes>
          <Route path="/login" element={<PaginaInicioSesion />} />
          <Route path="/registro-autor" element={<RegistroAutor />} />

          <Route element={<RequiereSesion />}>
            <Route path="/agenda" element={<AgendaGeneral />} />
            <Route path={RUTA_ELEGIR_ROL} element={<PaginaSeleccionRol />} />
            <Route
              path="/autor/articulos/nuevo"
              element={<PaginaRegistroArticulo />}
            />
            <Route
              path="/configuracion-conferencia"
              element={<PaginaConfiguracionConferencia />}
            />
            <Route path="/gestion/agenda" element={<PaginaAgendaEvento />} />
            <Route
              path="/gestion/agenda/editar"
              element={<PaginaEditarAgenda />}
            />
            <Route path="/perfil/editar" element={<PaginaEditarPerfil />} />
            <Route
              path="/gestion/usuarios/:id/editar"
              element={<PaginaEditarOtroUsuario />}
            />
            <Route
              path="/gestion/usuarios/nuevo"
              element={<PaginaCrearUsuario />}
            />
            <Route
              path="/gestion/conferencias/nueva"
              element={<PaginaCrearConferencia />}
            />
            <Route
              path="/autor/articulos/:id/retroalimentacion"
              element={<PaginaRetroalimentacionAutor />}
            />
            <Route path="/gestion/usuarios" element={<PaginaUsuarios />} />
            <Route path="/gestion/articulos" element={<PaginaArticulos />} />
            <Route path="/autor/articulos" element={<PaginaMisArticulos />} />
            <Route
              path="/autor/articulos/:id/versiones"
              element={<PaginaVersionesArticulo />}
            />
            <Route
              path="/autor/articulos/:id/editar"
              element={<PaginaEditarArticulo />}
            />
            <Route
              path="/gestion/evaluadores/asignar/:idArticulo"
              element={<PaginaAsignacionEvaluadores />}
            />
            <Route
              path="/comite/evaluaciones"
              element={
                <PaginaSoloComite>
                  <MisAsignaciones />
                </PaginaSoloComite>
              }
            />
            <Route
              path="/comite/evaluaciones/:idArticulo"
              element={
                <PaginaSoloComite>
                  <DetalleAsignacion />
                </PaginaSoloComite>
              }
            />
            <Route
              path="/comite/evaluaciones/:idArticulo/evaluar"
              element={
                <PaginaSoloComite>
                  <EvaluacionArticulo />
                </PaginaSoloComite>
              }
            />
            <Route
              path="/comite/articulos/:idArticulo/evaluaciones"
              element={
                <PaginaSoloComite>
                  <RevisionEvaluaciones />
                </PaginaSoloComite>
              }
            />
            <Route
              path="/comite/articulos/:idArticulo/avales"
              element={
                <PaginaSoloComite>
                  <ConsultaAvalesComite />
                </PaginaSoloComite>
              }
            />
            {Object.entries(ROLES_DISPONIBLES).map(([rol, informacion]) => (
              <Route
                key={rol}
                path={informacion.rutaInicio}
                element={<PaginaSoloRol rol={rol} />}
              />
            ))}
            <Route
              path="/comite/articulos/:idArticulo/revision-final"
              element={
                <PaginaSoloComite>
                  <RevisionFinalArticulo />
                </PaginaSoloComite>
              }
            />
          </Route>

          <Route path="*" element={<RedireccionInicial />} />
        </Routes>
      </Suspense>
    </ProveedorAutenticacion>
  );
}

export default Aplicacion;
