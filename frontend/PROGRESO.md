# Progreso del frontend SOMBRA AI

## Estado por módulo

| Front | Estado | Alcance |
| --- | --- | --- |
| 1. Base, diseño y navegación | Aprobado por usuario | Vite/React, cliente API, sistema de diseño, salud del backend, cinco páginas, bienvenida y alias local. |
| 2. SOMBRA MOVE | Aprobado por usuario | Mapa de Cartago, sombras/temperatura, timeline horario, autocompletado, geolocalización, comparación de rutas, puntos cómodos y explicación CORE. |
| 3. SOMBRA VISION | Aprobado por usuario | Reporte guiado en tres pasos, lista/mapa paginados, detalle, evidencia antes/después y verificación de reparación. |
| 4. Impact & Rewards | Aprobado por usuario | Catálogo real de marcas/promociones, filtros, propuesta de patrocinio y estados honestos para perfil/canje no vinculables. |
| 5. SOMBRA EXPLORE | Aprobado por usuario | Asistente de presupuesto, tiempo, intereses y punto de partida; mapa, itinerario y tramos del backend, narrativa, alternativas gratuitas, Oasis Aliados y enlace a MOVE. |
| 6. Analytics & Transparency | Aprobado por usuario | KPIs, gráficas, mapa con capas, comparador antes/después, informe de gestión y descargas CSV/Markdown. |
| 7. Pulido final | Implementado; esperando revisión | Revisión transversal, accesibilidad, rendimiento, documentación y verificaciones finales. |

## Dirección y decisiones

- FRONT 1 es una app cívica móvil primero para residentes y visitantes de Cartago. La entrada presenta una bienvenida de tres pasos, consulta `/api/health` y permite elegir alias local. Después del recorrido, cinco pestañas conservan nombres e iconos solicitados.
- Dirección seleccionada por el usuario: **Cartografía para moverse** (SOMBRA AI se orienta como una red urbana de destinos conectados). La estructura sigue la navegación web estándar solicitada: barra inferior en móvil y lateral compacta en escritorio. El motivo de línea y estaciones se limita a la navegación; no dibuja rutas ni datos geográficos simulados.
- Paleta comprometida por el brief: verde azulado de sombra, ámbar de sol, fondo claro y texto oscuro. Tipografía DM Sans local al paquete; iconos exclusivamente Bootstrap Icons.
- No hay inicio de sesión ni endpoint de usuario en el contrato actual. El alias se conserva en `localStorage` y no se envía al backend.

## Skills, agentes y herramientas revisadas

- Skill `frontend-design`: dirección visual específica de Cartago, jerarquía sencilla y decisiones tipográficas antes del código.
- Skill `impeccable`: revisión de contexto y del modo Operate; flujo de concepto y página de decisión para fijar el lenguaje visual; criterios de contraste, responsive y estados aplicados al build.
- Agente **UI Designer**: propuso la paleta teal/ámbar, navegación para móvil/escritorio y una lista de verificación de accesibilidad. La dirección final se eligió después como “Cartografía para moverse”.
- Herramienta de decisiones local de Impeccable: se abrió para elegir la dirección. La página se cerró antes de guardar respuesta; se usó la pregunta estructurada como respaldo y la elección recibida quedó registrada en esta entrega.
- Herramientas disponibles consultadas: `open_in_codex` para abrir la página de decisión; Node 24/npm 11 para el stack. No hay plugin de Figma conectado ni herramienta de generación de imágenes habilitada en esta sesión.
- El comando `impeccable world` no pudo crear el seed de diseño porque requiere una cuenta de Impeccable. Se documentará el sistema desde el código realmente entregado, no desde un seed que no pudo generarse.
- `frontend/DESIGN.md` registra los tokens y patrones que sí existen en CSS/componentes; no es un seed generado por Impeccable.
- Para FRONT 2 se aplicaron `frontend-design` e `impeccable` en modo Operate: el mapa conserva controles familiares y la cartografía se expresa con rutas segmentadas y conectadas; el contrato de superficie está en `../.impeccable/surfaces/front-2.md`.
- El agente **Backend Architect** auditó en solo lectura los schemas, routers y servicios para fijar los contratos de MOVE/CORE y la brecha del mapa de calor. El agente **UI Designer** revisó la jerarquía móvil/desktop, capas y estados sin editar código.
- La captura visual de esta entrega no fue posible por la misma indisponibilidad del navegador descrita en Verificación; las decisiones finales de layout se basan en el brief, tokens actuales y revisión de código.
- Para FRONT 3 se aplicaron `frontend-design` e `impeccable` (modo Operate) conservando la cartografía y tokens existentes. El agente **UI Designer** recomendó un flujo de tres pasos, resultados honestos, alternancia lista/mapa y evidencia antes/después; el agente **Backend Architect** verificó multipart, formas de respuesta, errores, paginación y las brechas de identidad/puntos. Ambos revisaron en solo lectura.
- El contrato de superficie de VISION está en `../.impeccable/surfaces/front-3.md`. No se cambió la identidad global ni se añadieron datos de muestra.
- Para FRONT 4 se usaron `frontend-design` e `impeccable` en modo Operate, manteniendo la identidad y la cartografía. El agente **Backend Architect** auditó los endpoints y la ausencia de vínculo alias→ID/listado de patrocinios; el agente **UI Designer** revisó el flujo del catálogo, cuenta y propuestas, ambos en modo de solo lectura.
- El contrato de superficie de Impact & Rewards está en `../.impeccable/surfaces/front-4.md`. El catálogo y las propuestas se conectan a la API; no se carga un usuario de demostración ni se fabrican saldos, promociones o patrocinios.
- Para FRONT 5 se aplicaron `frontend-design` e `impeccable` (modo Operate) para extender la dirección “Cartografía para moverse” a un asistente corto y un itinerario lineal legible en móvil. Se reutiliza Leaflet, tokens y componentes existentes; los números y geografías se muestran desde la respuesta del backend.
- El contrato de superficie de EXPLORE está en `../.impeccable/surfaces/front-5.md`. No se contó con una revisión visual renderizada durante este módulo; lint/build y revisión del código sí se ejecutaron y sus resultados se anotan abajo.
- FRONT 6 aplica `frontend-design` e `impeccable` en modo Operate para extender la cartografía a una lectura cívica de datos: KPIs compactos, gráficas jerarquizadas, puntos sobre el mapa y comparaciones fotográficas con controles accesibles.
- El agente **Backend Architect** auditó schemas, router, servicio y tests de Analytics en solo lectura. El agente **UI Designer** revisó de forma independiente el orden de lectura, el alcance real de filtros, las etiquetas de la serie mensual y los límites de mapa y evidencia; ambos aportaron recomendaciones sin editar archivos.
- El contrato de superficie de Analytics está en `../.impeccable/surfaces/front-6.md`. La revisión renderizada del navegador se anota con el resultado de esta entrega.

## API y verificación

- Fuente del contrato: `../backend/docs/API_CONTRATO.md` y `../backend/app/main.py`.
- FRONT 1 consume `GET /api/health` desde la bienvenida y la cabecera de escritorio/móvil. Las otras páginas son estados vacíos y no llaman endpoints todavía.
- FRONT 2 consume `GET /api/move/lugares`, `POST /api/move/ruta`, `GET /api/move/alertas`, `GET /api/move/oasis-cercanos`, `GET /api/core/sombras`, `GET /api/core/comodidad`, `GET /api/core/comodidad/linea-tiempo`, `GET /api/core/comodidad/mapa`, `GET /api/core/sol` y `POST /api/core/explicar`.
- Brecha del contrato: `/api/core/comodidad/mapa` no acepta `bbox`; entrega una cuadrícula fija. Se solicita solo al activar “Ver calor”, se cachea y el mapa solo renderiza sus puntos visibles. `/api/core/sombras` sí acepta bbox y se consulta con retardo al cambiar viewport.
- Ruta: `POST /api/move/ruta` espera `peaton|moto|carro`, y los presets `rapida|equilibrada|fresca|segura`; los campos y geometrías vienen del backend. Se manda `incluir_segura` solo para preferencia segura.
- La auditoría de contratos fue de solo lectura sobre `backend/docs/API_CONTRATO.md`, routers, schemas y servicios. MOVE usa exclusivamente esos campos. El mapa usa teselas públicas de OpenStreetMap con atribución.
- El control temporal admite intervalos de 30 minutos (incluye 12:30), el filtro de hora espera 180 ms, la búsqueda 260 ms y la actualización de viewport 320 ms. TanStack Query comparte caché y pasa `AbortSignal` al cliente para cancelar solicitudes obsoletas.
- No se inventan lugares, índices, rutas ni geometrías. El color por tramo se aplica como presentación al `pct_sombra` devuelto por cada segmento. El mapa de calor usa las propiedades `color` y `categoria` del backend.
- La petición real a `http://localhost:8000/api/health` no se pudo verificar en este entorno: el acceso al socket local fue rechazado por el sandbox. El frontend sí incluye la consulta, proxy, estado de error y reintento.
- `npm run build`: correcto; Vite 6.4.6 transformó 102 módulos y generó el bundle de producción.
- `npm run lint`: correcto; ESLint terminó sin errores ni advertencias.
- `npm test`: sin verificar correctamente. Vitest 3.2.7 no inicia las suites: falla al resolver `@vite/env` como `Cannot find module '/@vite/env'` en la ruta de Windows que contiene `#`. No se cuentan tests como aprobados.
- Revisión visual renderizada a 375 px y escritorio: sin verificar. El navegador integrado no está disponible para este chat y la captura de Impeccable no pudo iniciar Chrome/Chromium (`Failed to launch the browser process`).
- El arranque real de Vite sí se verificó: disponible en `http://127.0.0.1:5173/` durante esta revisión.
- `git status` no estuvo disponible: el ejecutable de Git respondió `fatal: cannot change to 'C:/Users/ASUS'`; por ello el estado/diff de Git queda sin verificar.
- FRONT 2 `npm run lint`: correcto, sin errores ni advertencias.
- FRONT 2 `npm run build` (repetido tras el ajuste final): correcto; Vite 6.4.6 transformó 153 módulos, generó un chunk diferido de Mover de 194.76 kB (57.81 kB gzip), y completó la compilación en 5.50 s.
- FRONT 2 `npm test`: sin casos ejecutados; Vitest 3.2.7 terminó con 4 errores de inicialización, `Cannot find module '/@vite/env'`. El fallo ocurre antes de colectar tests, por la configuración/ruta de Windows usada en este entorno.
- Se mantuvo iniciado el servidor Vite de desarrollo y su proceso informó listo en `http://127.0.0.1:5173/`; la petición HTTP desde la consola fue bloqueada con “acceso a un socket no permitido”.
- El backend `/api/health` tampoco pudo consultarse: el mismo bloqueo de socket local. No se verificaron datos reales, geolocalización, teselas ni llamadas a los endpoints.
- Al reintentar con permiso de red, `localhost:8000` respondió conexión rechazada. Intenté iniciar FastAPI con el Python del workspace, pero este entorno no tiene instalado `uvicorn` (`No module named uvicorn`), así que la app backend no arrancó y su startup no modificó la base de datos. No se verificaron datos reales.
- Inspección visual del mapa móvil/escritorio: sin verificar; navegador integrado no disponible y Chrome/Chromium no inició en la herramienta de captura en este chat.
- La instalación npm informó 5 vulnerabilidades en dependencias (2 moderadas, 1 alta y 2 críticas). `npm audit` no pudo consultar el registro desde este entorno, así que faltan detalles y clasificación por paquete; no se ejecutó un arreglo automático.
- FRONT 3 consume `POST /api/vision/reportes` (multipart `archivo`, `lat`, `lon`, `descripcion` opcional), `GET /api/vision/reportes` (filtros `estado`, `categoria`, `barrio`; `limite` y `offset`), `GET /api/vision/reportes/{id}` y `POST /api/vision/reportes/{id}/resolucion` (multipart `archivo`). El proxy de desarrollo también enruta `/uploads` al backend para mostrar fotos existentes.
- El listado carga páginas de 50 y usa `total/limite/offset` del servidor. Lista y mapa representan las páginas ya cargadas y ofrecen “Cargar más”. Los filtros del contrato se aplican al endpoint.
- El alta permite enviar sin `usuario_id`: la API lo hace opcional, pero no ofrece crear/obtener usuario ni resolver el alias local. No se envía un ID inventado y no hay autenticación ciudadana. El backend devuelve `puntos_otorgados: 0` y `recompensa_habilitada: false`; el resultado solo muestra puntos cuando la API devuelve un valor positivo.
- Diferenciación confirmada: el mismo hash perceptual abierto retorna `409`; un problema igual activo a menos de 40 m puede retornar `duplicado: true`, aumentando confirmaciones y prioridad. La UI muestra ambos casos de forma distinta.
- Foto inicial y resolución aceptan hasta 8 MiB en el backend; la UI admite JPEG/PNG/WEBP y valida el tamaño antes del envío. Aunque el backend también recibe MP4, la interfaz limita el flujo a fotos para evitar exigir ffmpeg/ffprobe que pueden faltar. El backend puede usar GPS EXIF y sustituir la coordenada manual cuando exista.
- `PATCH /api/vision/reportes/{id}/estado` se reserva para administración y requiere `x-admin-token`; no forma parte del flujo ciudadano y la app no expone ese token.
- FRONT 3 `npm run lint`: correcto, sin errores ni advertencias.
- FRONT 3 `npm run build` (repetido al final): correcto; Vite 6.4.6 transformó 155 módulos y terminó en 4.72 s. El chunk diferido de Reportar es 23.84 kB (7.47 kB gzip); CSS global 154.48 kB (32.06 kB gzip), chunk principal 219.33 kB (70.55 kB gzip).
- FRONT 3 `npm test`: cinco archivos no pudieron iniciar y cero pruebas se ejecutaron. Vitest falló antes de recolectar con 5 errores `Cannot find module '/@vite/env'`; los cuatro tests nuevos del adaptador de Vision están escritos pero sin verificar.
- La API sigue sin servidor en `localhost:8000` (`uvicorn` no está instalado en el Python disponible); por eso no se pudieron enviar fotos, comprobar clasificación real de Gemini, probar duplicados, cargar los reportes del backend ni verificar resolución.
- La revisión visual en navegador de 375 px y escritorio sigue sin verificar: el navegador integrado no estuvo disponible y la herramienta de captura de Impeccable no pudo iniciar Chrome/Chromium. El checklist visual final requiere un navegador activo.
- `git status` sigue sin poder consultarse; Git informa `fatal: cannot change to 'C:/Users/ASUS'` en este entorno.
- FRONT 4 consume `GET /api/impact/marcas`, `GET /api/impact/promociones` y `POST /api/impact/patrocinios`. Los filtros de marca, tipo y costo usan el catálogo real; cercanía usa lat/lon/radio enviados al endpoint y distancia calculada por backend. El formulario de patrocinio envía `marca_id`, `descripcion`, `arboles`, `lat` y `lon`.
- FRONT 4 `POST /api/impact/canjear` requiere `{usuario_id, promocion_id}` y `GET /api/impact/usuarios/{uid}` requiere el ID. No existe alta/búsqueda de usuario por alias, por eso el saldo, perfil, historial y canjes se señalan como no disponibles y “Canjear” permanece deshabilitado con explicación. El seed `sombra_demo` no expone una ID estable en API; no se reutiliza ni se asume ID 1.
- No existe `GET /api/impact/patrocinios`. La sección registra nuevas propuestas con `POST`; la interfaz conserva solo las respuestas confirmadas por este dispositivo en localStorage y las identifica como propuestas locales, sin presentarlas como lista global. No expone el `PATCH` de cambio de estado administrativo.
- `POST /api/impact/canjear` y `GET /api/impact/usuarios/{uid}` están implementados en `src/api/impact.js` para facilitar el adaptador cuando haya una fuente real de usuario, pero la página no los invoca mientras no se pueda resolver el ID.
- FRONT 4 `npm run lint`: correcto, sin errores ni advertencias.
- FRONT 4 `npm run build`: correcto; Vite 6.4.6 transformó 156 módulos y terminó en 6.88 s. El chunk diferido de Premios es 14.95 kB (4.80 kB gzip); CSS global 165.76 kB (33.64 kB gzip), chunk principal 219.40 kB (70.60 kB gzip).
- FRONT 4 `npm test`: sin pruebas ejecutadas. Vitest 3.2.7 falla antes de recolectar con 6 errores `Cannot find module '/@vite/env'`; los tres tests del adaptador Impact están escritos pero sin verificar.
- No hubo comprobación contra backend vivo ni render en navegador para este módulo; `localhost:8000` no estaba disponible en la última verificación y el navegador visual no está habilitado en este chat. La ruta de canje, datos de catálogo, propuesta, perfil y patrocinios quedan sin verificación integrada.
- FRONT 5 consume `GET /api/move/lugares` para sugerencias de partida y `POST /api/explore/itinerario` con `presupuesto_cop`, `tiempo_min`, `intereses`, `hora_inicio` ISO 8601 con zona `-05:00`, `punto_inicio {lat,lon}` y `movilidad: peaton`. Presenta `paradas`, `tramos`, `resumen`, `narrativa`, `alternativas_gratuitas`, `sugerencias_oasis`, `sin_resultados` y `es_demo` devueltos por el backend; no calcula rutas ni tarifas en el cliente.
- “Ir a esta parada” y “Ir a este Oasis” pasan nombre y coordenadas confirmadas a MOVE mediante el estado de navegación. MOVE completa el punto de destino y enfoca el mapa; el usuario todavía debe elegir el origen y pulsar “Buscar ruta”.
- Límite del catálogo de seed observado en el código: existe `Taller de bordado tradicional`, pero no un sitio de gastronomía. La opción Gastronomía envía el término `gastronomía` real y puede producir cero resultados si el catálogo local no contiene coincidencias. El frontend informa que las paradas dependen del catálogo y ofrece alternativas gratuitas que responda el backend.
- La respuesta incluye `techado` y `sombra`, pero no un campo que explique que una parada fue elegida por estar cubierta durante horas de sol fuerte. Se muestra “Lugar techado” sin atribuirle ese motivo.
- FRONT 5 `npm run lint`: correcto; ESLint terminó sin errores ni advertencias.
- FRONT 5 `npm run build`: correcto; Vite 6.4.6 transformó 159 módulos y terminó en 4.71 s. El chunk diferido de EXPLORE pesa 20.39 kB (6.48 kB gzip); CSS global 177.83 kB (35.95 kB gzip) y chunk principal 219.40 kB (70.61 kB gzip).
- FRONT 5 `npm test`: sin pruebas ejecutadas. Vitest 3.2.7 terminó antes de recolectar: 7 errores `Cannot find module '/@vite/env'` en el camino del proyecto que contiene `#`. El test del adaptador EXPLORE está escrito pero sin verificar.
- Backend vivo: sin verificar; no había respuesta de `localhost:8000`. El navegador de escritorio tampoco pudo abrir `127.0.0.1:5173/explorar` (`ERR_CONNECTION_TIMED_OUT`), así que el flujo API y la inspección visual a 375 px/escritorio quedan pendientes de la máquina del usuario.
- `git status --short`: sin verificar; Git respondió `fatal: cannot change to 'C:/Users/ASUS'` en este entorno. Se revisaron manualmente los archivos afectados.
- FRONT 6 consume `GET /api/analytics/kpis`, `/series`, `/mapa-calor` y `/antes-despues`, `POST /api/analytics/informe`, además de `GET /api/analytics/exportar/reportes.csv` y `/exportar/kpis.csv`. Todos reciben filtros `desde`, `hasta`, `barrio`, `categoria`. El informe Markdown se arma desde la respuesta completa de `/informe`, pues el endpoint Markdown separado omite barrios críticos y recomendaciones.
- El contrato no aplica filtros de fecha/barrio/categoría a los árboles, canjes ni cálculo térmico del KPI; se rotulan como acumulados globales. Los reportes/series, antes-después e informe sí usan los filtros enviados.
- `/series` agrupa los reportes por fecha de creación y `resueltos` significa que tienen fecha de cierre, no que se resolvieron durante ese mes. La gráfica lo etiqueta así y lo explica.
- `/mapa-calor` devuelve puntos de demostración, no polígonos barriales ni centroides. La capa es de círculos y explica que sus ubicaciones son representativas. El estrés repite por barrio el mismo `100 - índice CORE actual` y se muestra como referencia, no como medición local.
- `/antes-despues` devuelve un texto de estado, pero no la verificación Gemini. La galería presenta “Estado de evidencia” y documenta que la respuesta de Gemini no está expuesta por este endpoint.
- FRONT 6 `npm run lint`: correcto; ESLint terminó sin errores ni advertencias.
- FRONT 6 `npm run build`: correcto; Vite 6.4.6 transformó 574 módulos y terminó en 11.68 s. El chunk diferido de Analytics mide 446.10 kB (121.08 kB gzip); CSS global 190.89 kB (38.17 kB gzip), chunk principal 219.64 kB (70.70 kB gzip). El dashboard sigue bajo carga diferida por la ruta de Impacto.
- FRONT 6 `npm test`: sin pruebas ejecutadas. Vitest 3.2.7 falló antes de recolectar los 8 archivos, con 8 errores `Cannot find module '/@vite/env'` por la ruta del proyecto que incluye `#`. Los dos tests nuevos del adaptador Analytics están escritos pero sin verificar.
- Integración con API real: sin verificar; la consulta a `http://localhost:8000/api/health` fue bloqueada por el sandbox (`Intento de acceso a un socket no permitido`). El estado del backend queda desconocido.
- Inspección visual FRONT 6: sin verificar; Chrome mostró `ERR_CONNECTION_TIMED_OUT` al abrir `http://127.0.0.1:5173/impacto`. No se pudo evaluar el layout renderizado a 375 px ni escritorio.
- `git status --short`: sin verificar; Git respondió `fatal: cannot change to 'C:/Users/ASUS'`. Se revisaron manualmente los archivos modificados.
- FRONT 7 revisó navegación entre las cinco pestañas, carga diferida de páginas, estados de carga/error/vacío, etiquetas accesibles de controles, foco de teclado y estilos `prefers-reduced-motion` existentes. No modificó la lógica de negocio de los módulos.
- FRONT 7 `npm run lint`: correcto; ESLint finalizó sin errores ni advertencias.
- FRONT 7 `npm run build`: correcto; Vite 6.4.6 transformó 574 módulos y finalizó en 7.87 s. Chunk principal 219.64 kB (70.70 kB gzip); MOVE 32.80 kB (10.27 kB gzip), EXPLORE 20.42 kB (6.50 kB gzip), VISION 21.24 kB (6.53 kB gzip), PREMIOS 15.02 kB (4.84 kB gzip), Analytics 446.10 kB (121.08 kB gzip). Impacto se mantiene bajo carga diferida.
- FRONT 7 `npm test`: sin ejecutar de nuevo. El intento de FRONT 6 falló antes de recolectar los 8 archivos por `Cannot find module '/@vite/env'` en la ruta que incluye `#`; tests e integración de ciclo completo quedan sin verificar.
- FRONT 7 inspección visual: sin verificar. Chrome no pudo conectarse al servidor local Vite (`ERR_CONNECTION_TIMED_OUT`); no se inspeccionó el render a 375 px/escritorio ni el ciclo completo.
- FRONT 7 API real: sin verificar; el acceso a `localhost:8000` fue bloqueado por el sandbox. No se declara integración comprobada.
- FRONT 7 `git status`: sin verificar por el fallo del ejecutable (`fatal: cannot change to 'C:/Users/ASUS'`); se revisaron manualmente las áreas del frontend afectadas.

## Ajuste mayor MOVE · Fase A (antes de BioMap)

- Medición guardada antes de la Fase B: 30 parejas disjuntas de nodos OSM reales de la red peatonal en la cabecera urbana, distancia recta 600–2.000 m, semilla reproducible `20261214`, hora `2026-12-14 12:30` Colombia. Se ejecutaron 60 `POST /api/move/ruta` contra una instancia temporal del mismo backend (`127.0.0.1:8001`), con Gemini desactivado para no generar llamadas externas; se usaron la lógica y datos locales reales.
- Resultado “antes”: `preferencia=0` dio rutas rápida/recomendada iguales en 30/30; `preferencia=1` cambió la geometría en 7/30. Diferencia media sobre los 30 pares: **+3,0 m** y **+1,1 puntos porcentuales de sombra**; desvío medio +0,2 %, máximo 2,5 %.
- `fraccion_sombra_por_arista` a 12:30 sobre 12.538 aristas: min 0, mediana 0, p90 0, max 1; 12.190 (97,22 %) con 0 y 348 (2,78 %) positivas; media 0,0146.
- Edificios locales: 702; `height` OSM en 0; `building:levels` en 4 (0,57 %); 698 alturas estimadas (99,43 %).
- Mapa anterior a resolución 0,012°: 154 puntos y un único índice por hora: 08:00 = 74,1; 12:30 = 39,4; 16:00 = 57,4. Procede del clima y sombra puntual, no de una capa térmica; CORE trunca los minutos, por lo que 12:30 se evalúa como 12:00.
- Unión de sombras: 281.131 m² (1,53 %) en una ventana analítica explícita de ~18,4 km²; la respuesta efectiva era 12:00. No representa el porcentaje de toda Cartago.
- Causa observada: 97,22 % de aristas sin sombra calculada, alturas OSM ausentes casi por completo y mapa sin dato térmico espacial. La preferencia llegó al backend (respuesta reflejó 0/1) y no se encontró caché de rutas que la mezclara. La caché de fracciones de sombra incluye hora redondeada e identidad/tamaño del grafo.
- BioMap: falta `referencias/biomap-cartago-main` en la raíz; la copia compartida existe en `C:\Users\ASUS\Downloads\biomap-cartago-main\biomap-cartago-main` y se consultó sin modificarla.

## Limitaciones

- Para ver el estado conectado se debe iniciar el backend en el puerto 8000 o ajustar `VITE_API_URL`.
- No se pudo hacer verificación integrada con un backend vivo: `uvicorn` no está instalado en el entorno Python disponible y localhost:8000 rechazó la conexión. Instala los requisitos del backend en su entorno Python antes de iniciarlo.
- En este entorno Vitest no puede arrancar por la ruta de proyecto con `#`; ejecutar las pruebas en una ruta local sin `#` o corregir la resolución Vite/Vitest antes de considerar esta comprobación satisfecha.
- La interfaz no se pudo inspeccionar en navegador en esta sesión; la vista móvil/escritorio requiere revisión visual en el equipo del usuario.
- El servidor FastAPI y el servicio de teselas deben ser accesibles desde el navegador local del usuario para probar el comportamiento integrado. La consulta de health no fue posible desde el sandbox.
- Los tests de Vitest de FRONT 1 y los nuevos helpers de MOVE siguen sin poder ejecutarse por el arranque fallido de `@vite/env`; el build y lint no reemplazan esa comprobación.
- La inspección visual final y el ciclo end-to-end requieren iniciar Vite y FastAPI en un entorno accesible desde el navegador.
- Datos personales: el alias queda en este navegador/dispositivo; no se sincroniza ni autentica.

## Ajuste mayor MOVE · Fase B — corrección puntual de ruta duplicada

- Cuando las geometrías de `ruta_rapida` y `ruta_recomendada` coinciden, el mapa dibuja una sola línea, la leyenda no presenta dos rutas y la comparación muestra una tarjeta. La comparación conserva el mensaje honesto que devuelve el backend.
- `routesAreIdentical` compara coordenadas de los tramos con precisión de seis decimales. Se añadió un test para igualdad, diferencia y ausencia de una ruta.
- El script `npm test` ahora usa el lanzador Windows del proyecto para resolver la carpeta con `#`; Vitest pasa 22 tests en 8 archivos. `npm run lint` pasó sin errores ni advertencias. `npm run build` pasó: 574 módulos, compilación Vite 6.4.6 en 7.25 s.
- El test también detectó que `MedidorComodidad` trataba `null` como cero. Se corrigió el nombre accesible para expresar “Comodidad no disponible”; los valores válidos se anuncian como el entero que se muestra visualmente.
- Verificación del helper de igualdad: ejecutada también directamente con Node, caso igual y distinto aprobado. No se hizo inspección visual de navegador para este cambio.
- Implementación paralela de la Fase B coordinada con los agentes de datos BioMap, CORE y MOVE (`biomap_data`, `thermal_core`, `thermal_router`); la UI visual de capas queda para Fase C.
- La limitación antigua de Vitest por el carácter `#` queda resuelta por el lanzador y la ejecución confirmada; el bloqueo anterior de navegador/inspección visual sigue vigente.

## Ajuste mayor MOVE · Fase C — Mover simple y capas BioMap

- Estado: implementado; esperando `APRUEBO AJUSTE C`.
- Se simplificó el estado inicial de Mover a mapa, destino, origen asumido “Mi ubicación”, acción “Buscar ruta”, hora compacta y accesos discretos a “Cambiar hora”, “Capas” y “Más opciones”. Modos, preferencias, intercambio y limpieza permanecen en opciones avanzadas. La ubicación se solicita al buscar la ruta y se puede cambiar manualmente.
- “Capas” consulta `GET /api/core/capas` y los límites `GET /api/core/capas/{id}/limites`. El calor muestra la imagen raster coloreada servida por `GET /api/core/capas/calor/imagen.png`; se usa `ImageOverlay` con los límites geográficos de BioMap. Vegetación y arbolado consultan sus imágenes y límites del backend. Sombras se consultan desde el endpoint existente solo al activar esa capa. Las capas comienzan apagadas.
- Se presenta la nota “Calor del suelo según satélite; no es la temperatura del aire” y el control “Información y fuentes” muestra las atribuciones del backend. Las métricas adicionales de las rutas están detrás de “Ver detalles”; la explicación se limita a dos frases y las rutas idénticas se dibujan como una sola.
- Endpoints consumidos por Mover en esta fase: `GET /api/core/capas`, `GET /api/core/capas/{id}/limites`, `GET /api/core/capas/{id}/imagen.png`; además, los endpoints existentes de sombras, timeline, solar, lugares, comodidad puntual, explicación y rutas. El PNG es servido como recurso de imagen por Leaflet, no convertido a GeoJSON.
- Dirección y revisión visual: se usó la skill `impeccable` para respetar Cartografía para moverse y revisar los archivos cambiados; `impeccable detect --json` devolvió `[]` (sin hallazgos). Se inspeccionó la app con Chrome y DevTools en emulación responsive de 375 × 608, y en escritorio de 1536 × 816. A 375 px se vio cabecera con backend conectado, tarjeta compacta con destino/origen/búsqueda/hora, mapa detrás y navegación inferior de cinco pestañas; el panel de capas ofrece calor, vegetación, sombras y fuentes. En escritorio se vio la barra lateral compacta y el mismo planificador sobre el mapa amplio de Cartago. Las teselas OSM se vieron cargadas. No se guardaron archivos de captura; estas son descripciones de inspección visual real.
- El navegador confirmó que `/api/core/capas` ya respondía desde el backend reiniciado y presentó metadata de calor BioMap, rango 34.2725–42.8844 °C superficial, URL de imagen y límites; también informó vegetación/arbolado y atribuciones. El proceso backend que estaba corriendo inicialmente era antiguo y respondía 404; al reiniciar el backend actualizado desapareció ese 404. La llamada adicional por PowerShell a `localhost:8000` quedó sin verificar porque el sandbox denegó el acceso al socket.
- `npm run lint`: ejecutado y correcto, sin errores ni advertencias.
- `npm run build`: ejecutado y correcto con Vite 6.4.6 (574 módulos, 8.05 s) usando salida temporal `frontend/.phase-c-build`, porque el sandbox bloqueó la escritura/reemplazo de `dist`. La compilación produjo los chunks del frontend; no se hizo un build convencional sobre `dist`.
- Pruebas Vitest: no ejecutadas en esta fase. El PNG se conectó mediante `ImageOverlay` y la metadata/URL se comprobó; una captura independiente del mapa con el overlay térmico activado no quedó verificada visualmente.
- El navegador reportó dos avisos informativos de React Router sobre flags de transición y resolución de rutas para v7; sin errores de consola visibles después de reiniciar el backend y cargar la app.

## Ajuste de mapa · capa de arbolado

- Corrección solicitada: el selector queda dentro del menú “Mapa” del resultado de ruta (Normal, Calor, Arbolado); se quitó el botón flotante. “Arbolado” usa la imagen raster BioMap de cobertura arbórea con opacidad 58 %, sin superponer NDVI ni desactivarse de noche (representa cobertura fija, no sombra horaria).
- Quité del flujo visible el bloque “Información y fuentes” y sus atribuciones desplegables. No cambié la metadata ni los endpoints del backend.
- `npm run lint`: pasó. `npm run build`: sin verificar por error `EPERM` de Vite al escribir su temporal en `S:\frontend\node_modules\.vite-temp\vite.config.js.timestamp-1797310817856-be47cf6485b2f.mjs`. Inspección visual de la capa y del selector: sin verificar en navegador.
