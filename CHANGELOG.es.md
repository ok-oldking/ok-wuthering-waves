# Changelog

El historial comienza en v3.0.0.

## v4.0.8 (2027-01-02)
- Se movió Square Up: Game of Fate (duelo de dados) de tareas automáticas a una tarea manual única de evento situada justo debajo de Tarea Diaria. Pulsa Ejecutar y abre la página del desafío o entra en una partida para que la tarea tome el control y termine tras los resultados.
- Se añadió el manejo de los avisos del tutorial de curiosidades durante las partidas de Square Up.
- Limitación conocida: la configuración automática puede seguir sin leer qué conjunto está en uso durante la preparación; si ocurre, entra manualmente en la partida para que la tarea tome el control.

## v4.0.7 (2027-01-02)
- Se añadió una tarea automática para el evento de dados de la versión 4.0 (Square Up: Game of Fate (duelo de dados)) en clientes en chino simplificado e inglés. Gestiona los avisos del tutorial, equipa la configuración, elige la dificultad (incluido Difícil y luego Duelo, con aviso de confirmación antes de volver a apostar tras un Duelo perdido o interrumpido) y juega con todos los emblemas (#1977).
- Se corrigió la detección de la barra de vida de jefes en ventanas de PC más estrechas que 16:9 anclando la zona de búsqueda al borde superior de la ventana (#2014).
- Se corrigió la selección de jefes de Eco de coste 4 verificando el desplazamiento de la lista de retratos y escalando las coordenadas de la Guía según la resolución (#2020).
- Nido de Pesadilla ahora retoma los nidos con nombre completados parcialmente y vuelve a comprobar una vez el progreso faltante antes de continuar (#2019).
- En el juego en la nube, los diálogos de recompensa ahora comprueban un fotograma nuevo antes de reintentar ESC (#2009).
- Se añadió 3840x2160 a las opciones de tamaño de la ventana del juego.
- Se actualizó ok-script a 3.0.40. Verifica la elevación y disponibilidad del agente de sesión secundaria de Windows antes de iniciar o reanudar tareas, y omite las comprobaciones automáticas de actualización al iniciar en copias locales del código fuente explicando los entornos de actualización no compatibles.

## v4.0.6 (2027-01-01)
- Se añadieron instaladores experimentales para Mac con Apple Silicon (macOS 15 o posterior). Arrastra la aplicación del DMG a Aplicaciones, expulsa la imagen y ábrela. La ventana ejecuta las funciones en primer plano ya existentes: entrar al juego, leer el estado diario y la Tarea Diaria con protecciones. Abrir la aplicación no inicia el juego.
- La versión para Mac se actualiza desde GitHub, o desde MirrorChyan con el paquete China. China y Global son rutas de descarga y actualización: ambas admiten solo el cliente global en chino simplificado, servidor Asia, pantalla principal a 1920×1080 en pantalla completa, con la sesión iniciada y el juego en primer plano.
- La aplicación para Mac no está firmada ni notarizada por Apple, por lo que macOS puede bloquear la primera apertura.

## v4.0.5 (2027-01-01)
- Se corrigió que el Jardín se detuviera con un error de reconocimiento al leer un pequeño texto decorativo debajo de los puntos semanales en la guía (#2008).
- El combate automático ya no falla cuando el personaje actual no se reconoce por un momento (#2016).
- Se añadió compatibilidad experimental en primer plano con el cliente global en Mac con Apple Silicon, ejecutando desde el código fuente: entrar al juego, leer el estado diario y una Tarea Diaria con protecciones. Requiere chino simplificado, el servidor Asia, la pantalla principal a 1920×1080 en pantalla completa y una sesión ya iniciada. No hay instalador para Mac y el juego debe permanecer en primer plano. Consulta docs/development/mac-foreground.md.
- Se eliminaron las finas separaciones en los bordes de botones, tarjetas de opciones y filas de tareas.

## v4.0.4 (2026-12-31)
- Se corrigió el cierre del navegador del juego en la nube justo después de abrirse en la v4.0.3 (#2005).
- Si no se llega al cofre de recompensa de un dominio tras dos intentos, ahora se sale del dominio y se reintenta dentro del límite existente, en lugar de terminar la tarea con un error (#2001).
- Cuando no se puede ejecutar Objetivo de mejora, el aviso indica si no se detectó chino simplificado en el título de la ventana del juego o si no se cargó la tarea. La Tarea Diaria sigue usando Supresión Tácita en su lugar.

## v4.0.3 (2026-12-30)
- La Misión Principal Automática te avisa y te cede el control si se atasca. Cuando superas el obstáculo, se reanuda automáticamente y te avisa una sola vez.
- Con el juego en chino simplificado puedes elegir jefes de coste 4 por retrato. La selección se conserva al reiniciar. Con la aplicación en chino simplificado también puedes elegir varios nidos o un Campo Tácito por icono y nombre.
- En la nube puedes elegir el modo de bloqueo del ratón. Al farmear Ecos de coste 4 con teletransporte, puedes permitir que el navegador se reinicie tras un error. La opción está desactivada por defecto.
- La fusión estándar manual con el juego en chino simplificado permite procesar varios lotes y permanecer en la pantalla de fusión. Bloquea primero todos los Ecos que quieras conservar. Los demás pueden consumirse aunque no estén marcados para descartar.
- Se corrigió el tiempo de espera agotado tras elegir el atributo principal de un Eco. La mejora por lotes conserva las demás capturas de pantalla.
- Se corrigieron la selección de jefes semanales y Campos Tácitos en F2, la lectura del progreso semanal y la ubicación de la quinta recompensa de cultivo cuando la última carta se ve recortada.
- Se corrigió un fallo que impedía reintentar la conexión del agente cuando el escritorio de la sesión secundaria ya estaba conectado.

## v4.0.2 (2026-12-27)
- La Tarea Diaria reclama uno por uno los regalos de inicio de sesión de siete días pendientes, en lugar de omitir la página cuando hay dos o más (#1974).
- La Tarea Diaria cierra el aviso con el resultado de las recompensas del pase de batalla y ya no indica como omitidas las recompensas reclamadas (#1972).
- En los dominios se detecta mejor el icono del cofre de recompensa a 2560×1440 (#1938). Si aun así no se llega al cofre, se sale del dominio y se reintenta con un límite, sin terminar la Tarea Diaria (#1668).
- El farmeo de materiales de resonadores ya no se detiene cuando el mismo nombre se lee en caracteres simplificados y tradicionales (#1937). Confirma el aviso de zonas abiertas antes de tiempo en la historia (#1976) y encuentra Ecos con nombres de dos líneas o al final de una lista larga (#1975).
- Tras iniciar sesión, se sigue buscando la tarjeta mensual durante un minuto para reclamarla aunque aparezca tarde (#1936).
- El combate automático lee bien el anillo de Concierto lleno en resoluciones inferiores a 1080p, por lo que los personajes de apoyo salen con su habilidad de salida (#1971).
- Se corrigió el diseño comprimido de la ventana de configuración multicuenta (#1979).
- El paso de las cajas de Eco reconoce la pestaña «Valuables» de la mochila en el cliente en inglés. Los pasos posteriores aún no se han comprobado en inglés (#1922).
- Se actualizó ok-script a 3.0.35. Corrige un cierre al iniciar con versiones antiguas de Visual C++ Runtime (#1948), capturas recortadas en sesiones secundarias de Windows con escalado de pantalla, sesiones secundarias que no conectaban porque el agente se iniciaba con la cuenta del sistema y páginas que agrandaban la ventana principal más allá de la pantalla.

## v4.0.1 (2026-12-23)
- Cuando su único compañero es un sanador, Aemeath ahora permanece en el campo y ataca tanto si activa su habilidad de Intro como si no.
- Se corrigió un fallo que podía cerrar la aplicación al reiniciar Windows Graphics Capture (WGC).

## v4.0.0 (2026-12-23)
- La Tarea Diaria cierra el aviso de recompensa gratuita con «Confirmar» y comprueba que se haya vuelto al pase de batalla antes de continuar. La vía de pago permanece bloqueada.

## v3.8.39 (2026-12-22)
- El combate automático reconoce a Anna y usa su rotación de apoyo de Fusión.
- El inicio de sesión espera a que terminen las actualizaciones largas y se reanuda cuando el juego se reinicia, sin abrir una segunda instancia.
- Al iniciar cada Tarea Diaria se comprueban los regalos de inicio de sesión y se recogen los adjuntos del correo. Puedes desactivar «Reclamar recompensas de versión», que viene activado de forma predeterminada.
- Se eliminaron las tareas de los eventos ya finalizados GalGame y Rahai Blocks de la versión 3.8.

## v3.8.38 (2026-12-22)
- Al obtener Ecos del Explorador sin nombre en el desafío de F2, la tarea confirma el reintento y espera a que aparezca el jefe antes de acercarse. Si la arena sigue vacía, se detiene.
- En el navegador del juego en la nube se oculta el cursor sobre el juego y ya no se mueve al centrar la cámara. Puedes desactivar cada opción por separado en los ajustes del juego en la nube.
- Se añadió un módulo para transferir la configuración local con copias de seguridad. Exportar e importar los datos de inicio de sesión del navegador requiere permisos independientes. Aún no hay un botón en la interfaz.

## v3.8.37 (2026-12-21)
- La ventana del navegador del juego en la nube se ajusta una vez para compensar los bordes y la barra de herramientas. Después puedes cambiar su tamaño manualmente.
- En el navegador, las tareas diarias comprueban el título y el nivel del pase de batalla para evitar que la barra de experiencia impida recoger las recompensas.
- Al obtener materiales de Resonadores en chino simplificado, si no se pueden leer los detalles de la recompensa, se comprueban las existencias en la página de objetivos de desarrollo. La tarea se detiene si no se puede confirmar el aumento.

## v3.8.36 (2026-12-20)
- Al cambiar el atributo principal de los Ecos en el juego en chino simplificado, OK-WW distingue la probabilidad de crítico del daño crítico y se detiene si no puede verificar la selección.
- En el navegador, las tareas diarias abren el pase de batalla desde el terminal y omiten la recogida de recompensas si no se puede verificar la página.

## v3.8.35 (2026-12-19)
- Al iniciar en la nube se comprueba el tamaño de la página aunque la ventana sea más pequeña. En PC se busca un proceso o una ventana del juego antes de volver a iniciarlo.
- La obtención de materiales sigue la fila seleccionada, comprueba los intentos semanales y se detiene si se abre el mapa en lugar del desafío.
- La mejora de Ecos admite un segundo grupo opcional de atributos secundarios. Basta con que un grupo cumpla los requisitos por sí solo. Se conserva la configuración anterior.
- Las tareas diarias avisan si se omite la recogida de recompensas porque no se detectó la página del pase de batalla.
- Al obtener Ecos de coste 4, se espera durante reconexiones breves y se comprueban la instancia y el botón de repetir el desafío antes de reintentar.

## v3.8.34 (2026-12-18)
- Tras revivir, OK-WW espera a volver al mundo abierto antes de buscar un punto de teletransporte para curarse. Si el mapa no se abre, vuelve a intentarlo una vez desde la guía.
- En los nidos de pesadilla se limitan los combates repetidos tras la recogida, los teletransportes de regreso y las visitas sin progreso. Al alcanzar el límite, se omite ese nido durante el resto de la sesión.
- Si desaparece la ventana de PC seleccionada y no hay dispositivos conectados, se mantiene la selección de PC. Para ocultar el navegador, desactiva «Activar el juego en la nube» en los ajustes del juego en la nube y reinicia OK-WW.
- Si el juego está en chino tradicional, el inicio de sesión automático ahora reconoce «點擊連線» incluso cuando el OCR lo convierte en «点击联线».

## v3.8.33 (2026-12-18)
- Tras revivir, OK-WW espera a volver al mundo abierto antes de buscar un punto de teletransporte para curarse. Si el mapa no se abre, vuelve a intentarlo una vez desde la guía.
- En los nidos de pesadilla se limitan los combates repetidos tras la recogida, los teletransportes de regreso y las visitas sin progreso. Al alcanzar el límite, se omite ese nido durante el resto de la sesión.
- Si desaparece la ventana de PC seleccionada y no hay dispositivos conectados, se mantiene la selección de PC. Para ocultar el navegador, desactiva «Activar el juego en la nube» en los ajustes del juego en la nube y reinicia OK-WW.
- Si el juego está en chino tradicional, el inicio de sesión automático ahora reconoce «點擊連線» incluso cuando el OCR lo convierte en «点击联线».

## v3.8.32 (2026-12-18)
- Si el juego está en chino tradicional, el inicio de sesión automático ahora reconoce «點擊連線» incluso cuando el OCR lo convierte en «点击联线».

## v3.8.31 (2026-12-16)
- Se añadieron instaladores sin conexión que terminan en `-http-update.exe`. Se actualizan con paquetes ZIP sin Git ni pip. Los instaladores originales siguen disponibles.
- Los paquetes portátiles incluyen `ok-ww.exe` y `ok-ww.cmd`. Si actualizas una versión que solo tenía el CMD, ejecútalo una vez para añadir el EXE.
- El juego en la nube desde el navegador admite 1080p, 900p y 720p. El modo de compatibilidad opcional limita las pulsaciones repetidas de Esc al salir de los menús.
- Al cambiar de cuenta, se comprueba el aviso de conexión antes de hacer clic y se cierran las ventanas del pase mensual y de recompensas que pueden impedir el cierre de sesión.

## v3.8.30 (2026-12-13)
- Se actualizó ok-script a 3.0.27b2. En una sesión secundaria de Windows el juego ya no se trae al frente cada medio segundo; solo pasa al frente cuando una tarea hace clic o pulsa una tecla, así que puedes usar la ventana de OK-WW mientras espera disparadores u observa la pantalla.

## v3.8.29 (2026-12-13)
- Selección de jefes semanales y Desafío de Forja: tras el primer desplazamiento de la lista de la Guía, se confirma la fila objetivo antes de pulsar, por lo que ya no se elige por error una fila más abajo (como la quinta) (#1894, #1895).
- Canje de códigos de la transmisión: espera 3 segundos entre códigos, por lo que el segundo y el tercero ya no se envían seguidos (#1929).
- Tarea diaria multicuenta: en una sesión secundaria de Windows ya no busca la ventana de inicio de sesión en tu propio escritorio y deja que el paso de inicio de sesión normal entre en la cuenta, por lo que ya no se detiene tras cambiar de cuenta. Si falla el clic en una cuenta de la lista, la selecciona con las teclas de flecha (#1921).

## v3.8.28 (2026-12-12)
- Nueva tarea «Canje de códigos de la transmisión 4.0» (aparece en segundo lugar hasta que los códigos caducan el 2026-12-14 00:00 UTC+8): canjea NEWFEDERATION, CHAPTEROFTHEYEAR y MECHREADY en Terminal > Ajustes > Otros ajustes > Cuenta y recoge las recompensas del correo. La tarea diaria y la tarea diaria multicuenta con configuración por cuenta la ejecutan una vez por cuenta (según el UID) y lo recuerdan; al ejecutar la tarea directamente siempre se canjea.
- Se actualizó ok-script a 3.0.27b1. El juego en la nube ahora controla Chrome o Edge mediante el protocolo DevTools, por lo que ya no se instalan Playwright ni su entorno Node.js, y se prefiere Chrome a Edge (#1905).
- Paquete más pequeño: OpenCV y OpenVINO usan ahora versiones mínimas con solo los módulos que necesita ok-ww.
- Bloques de Rahai: vuelve a pulsar la ventana de recompensa (hasta 4 veces) mientras siga visible, en lugar de fallar tras un clic (#1893).

## v3.8.26 (2026-12-11)
- Se actualizó ok-script a 3.0.26. Al cerrar ok-ww, ahora solo se cierra la sesión secundaria de Windows si la inició ok-ww, por lo que ya no termina una sesión secundaria compartida con OK-Manager ni el juego que se ejecuta en ella. Las etiquetas de pestañas que no caben, como las pestañas de filtro de tareas en inglés, ahora se acortan con puntos suspensivos y muestran el nombre completo al pasar el ratón, en lugar de cortarse.
- README y documentación: se recomienda OK-Manager para descargar y gestionar ok-ww, y se muestra un recorrido animado de la interfaz actual.

## v3.8.25 (2026-12-10)
- Se actualizó ok-script a 3.0.24. Las comprobaciones de posprocesamiento del controlador de GPU ahora omiten las sesiones RDP y se ejecutan de forma asíncrona, y se corrigió una condición de carrera en el respaldo de captura WGC al cambiar de clase de ventana.
- Tareas diarias: sale correctamente de un dominio tras volver a iniciar sesión antes de abrir la página diaria, evitando fallos cuando el reinicio de sesión deja al personaje dentro de un dominio.
- OCR de tiempo de reutilización de habilidades: recurre a un umbral para texto tenue cuando los dígitos de reutilización no se pueden leer, y corrige la relectura cruzada entre ranuras durante ese respaldo.

## v3.8.24 (2026-12-09)
- 3.8 GalGame: reintenta entrar en el viaje hasta 3 veces hasta salir del vestíbulo del evento, evitando clics repetidos en las páginas de recompensas y falsos errores de regreso al vestíbulo cuando un clic no se registra.
- Farmeo de Ecos 4C: omite la teletransportación al jefe de mundo abierto para Fenrico al farmear dentro de un dominio para que los reinicios continuos funcionen normalmente.
- Objetivo de cultivo: omite las filas ausentes o ya completadas de Materiales de habilidad en lugar de detenerse cuando la fila o los intentos semanales no aparecen.
- Detección YOLO de Ecos: recurre a OpenVINO con una advertencia cuando `onnxruntime` no está disponible con `use_openvino` desactivado, y ajusta las opciones de sesión de DirectML y el preprocesamiento float32 en `OnnxYolo8Detect`.

## v3.8.21 (2026-12-07)
- Se actualizó ok-script a 3.0.19. Los registros exportados ahora se limitan al último día y a 20 MB, y la escritura de registros se ejecuta fuera de los hilos que la invocan.
- Se corrigió el reenfoque de enemigos para esperar brevemente tras pulsar el bloqueo y comprobar un fotograma nuevo antes de reintentar, evitando alternar repetidamente entre bloquear y desbloquear y la recursión de comprobación del pase mensual.
- Se corrigió el OCR del tiempo de reutilización de habilidades cuando el texto detectado cruza los límites entre las ranuras de Habilidad de Resonancia, Eco y Liberación de Resonancia.

## v3.8.20 (2026-12-04)
- Se actualizó ok-script a 3.0.18. Las sesiones secundarias de Windows ahora admiten inicio de sesión sin contraseña, usan entrada Pynput y mantienen la ventana del juego en primer plano.
- Se mejoraron los diálogos de descripción de tareas con un mejor diseño, desplazamiento para textos largos y formato de texto enriquecido y enlaces adaptados al tema.

## v3.8.19 (2026-12-01)
- El farmeo de Ecos en el mundo abierto se reanuda cuando revive el equipo. El diálogo automático deja abierto el aviso de reanimación para que la tarea pueda gestionarlo.
- La Tarea Diaria reconoce valores de actividad superiores a 100. Si seleccionas Objetivo de mejora y la aplicación está en un idioma distinto del chino simplificado, se usará Supresión Tácita.
- La configuración de varias cuentas abre el panel de cuentas desde la pantalla de título del juego.
- Se corrigió un error que confundía el correo del juego con el aviso de la tarjeta mensual.
- Se actualizó ok-script a 3.0.17. Se corrigió un fallo que a veces impedía mostrar la superposición, se evitó abrir sesiones secundarias de Windows dentro de otras y se mantiene el tamaño de ventana indicado por `--resize` durante toda la ejecución.

## v3.8.18 (2026-11-27)
- Tareas diarias: se añadió la opción «Usar cajas de Eco para las actividades diarias» (desactivada por defecto) para usar una caja de Eco de la mochila cuando la actividad diaria siga por debajo de 100 y luego reclamar las recompensas diarias (compatible con interfaces en chino simplificado, chino tradicional e inglés).
- Combate automático: se corrigieron bloqueos al cambiar tras el estado de sueño de Lily, cambios de vuelta a una Lily dormida al terminar el combate, el manejo de ambas formas de ataque cargado y casos límite de picos de Concierto o comprobaciones de combate obsoletas al cambiar de personaje.
- «3.8 拉海洛方块·逆转»: se limitó la búsqueda de jugadas en fases de cuatro bandejas con un tope de 3 segundos para evitar que se quede colgada al elegir movimiento.

## v3.8.17 (2026-11-27)
- Sesión secundaria: se corrigió que la vista del juego tapara ventanas emergentes y descripciones, las reconexiones son más fiables y el juego se silencia cuando la ventana está en segundo plano (ok-script 3.0.15b2).

## v3.8.16 (2026-11-26)
- Nueva opción: ejecutar el juego de PC en una sesión secundaria de Windows, para que las tareas nunca muevan tu propio ratón ni teclado (ok-script 3.0.15b1, beta).
- Los instaladores y los archivos portátiles ocupan menos.

## v3.8.15 (2026-11-25)
- Se corrigieron los errores repetidos de OCR y se restauró la conversión a chino simplificado al usar la interfaz en chino tradicional.
- Las ejecuciones programadas se cierran si se agota el tiempo de inicio de sesión. Tras revivir, se espera más a que termine el viaje a la baliza.
- El farmeo de dominios puede volver a entrar desde la guía si, al repetir el desafío, no aparece el aviso para iniciar la siguiente ronda.
- El combate automático lee con mayor precisión el medidor de Concierto y reduce las esperas al intentar usar habilidades y los cambios entre personajes de apoyo. Se corrigió un cambio adicional después de la habilidad de resonancia de Suisui.
- El combate automático tiene en cuenta la duración del sueño de Lily al elegir a quién cambiar y conserva las asignaciones personalizadas de los botones del ratón al detectar atajos con OCR.

## v3.8.14 (2026-11-24)

- Juego en la nube: los fotogramas se leen directamente del vídeo del juego en lugar de capturar la ventana del navegador, así que la captura sigue funcionando con el navegador minimizado (ok-script 3.0.13).
- Juego en la nube: tras un fallo al abrir el navegador, volver a iniciar funciona sin reiniciar ok-ww (ok-script 3.0.12).
- Cuando una tarea se detiene por un error, la captura se guarda aunque el error ocurra justo después de una espera, en `screenshots/error/` con un nombre como `error_DailyTask_CannotFindException` (ok-script 3.0.11).
- «3.8 拉海洛方块·逆转» ya no guarda una captura cada vez que falla la vista previa de colocación; sigue reintentando y registra una advertencia.

## v3.8.13 (2026-11-23)

- «3.8 拉海洛方块·逆转»: ya no se detiene cuando una fase elimina más bloques de los previstos (bloques explosivos y averiados).
- «3.8 拉海洛方块·逆转»: cierra las explicaciones de mecánicas que aparecen sobre el tablero en las nuevas fases y reconoce tableros con cuatro bandejas de piezas.
- «3.8 拉海洛方块·逆转»: reconoce el tablero aunque su borde superior esté unos píxeles más arriba o más abajo.

## v3.8.12 (2026-11-22)

- La tarea diaria vuelve a estar al principio de la lista de tareas.
- La documentación de la línea de comandos ahora inicia las tareas por nombre de clase (por ejemplo, `-t DailyTask -e`) en lugar de por posición en la lista, e incluye los nombres de clase de las tareas habituales.

## v3.8.11 (2026-11-22)

- Publica los cambios de v3.8.10 indicados abajo; la compilación v3.8.10 no se publicó. Sin otros cambios visibles para el usuario.

## v3.8.10 (2026-11-22)

- Se añadió la tarea manual “Farmeo de recursos de mejora”, que sigue el objetivo de mejora de la Guía: limpia el Nido de Pesadilla del set de ecos (sin gastar Ondaplacas), farmea primero los materiales de ascensión y de habilidad del resonador (respetando los 3 cobros semanales de materiales de habilidad) y luego gasta las Ondaplacas restantes en la Supresión Tacet del set de ecos. Solo admite la interfaz del juego en chino simplificado a 16:9.
- Se añadió “Objetivo de mejora” a la opción “Qué farmear” de “📅 Tarea diaria”; farmea con los ajustes de la tarea Farmeo de recursos de mejora.
- Se añadió un botón Exportar registros a la pestaña de registro (ok-script 3.0.10).

## v3.8.9 (2026-11-20)

- Se corrigió que la tarea «3.8 GalGame» se atascara en otros tutoriales iniciales, incluido el aviso de guardado («点击【档案存储】»), las ventanas de ayuda de varias páginas («疲劳») y el tutorial de encargos especiales que aparece al cambiar de pestaña en la agenda.

## v3.8.8 (2026-11-20)

- Se corrigió que la tarea «3.8 GalGame» se atascara en el tutorial inicial de descanso de la agenda («执行【休息】类行为后，会【减少】疲劳») y ahora cierra la pantalla de gestión de guardados («档案管理») si bloquea la apertura de las páginas de recompensas del evento.

## v3.8.7 (2026-11-20)

- Se corrigió el fallo de la tarea «3.8 GalGame» al abrir o volver desde las páginas de recompensas del evento durante las transiciones de menú.
- Se actualizó la tarea diaria para ejecutar el Nido de Pesadilla después de gastar resistencia, reclamando primero las recompensas diarias si se obtuvieron recompensas de Supresión Tácita.
- Se mejoró Supresión Tácita para reanudar el combate cuando la recompensa aún no está disponible durante una pelea activa, y para localizar el botón Reintentar mediante reconocimiento de texto con posición de respaldo.

## v3.8.6 (2026-11-20)

- Se añadió la tarea «3.8 GalGame» a Actividades diarias para el cliente en chino simplificado. Iníciala desde la página del evento «第二索拉：未名之梦» para avanzar el semestre y reclamar las recompensas disponibles.

## v3.8.5 (2026-11-20)

- Se añadió la tarea «3.8 拉海洛方块·逆转» al inicio de Actividades diarias para el cliente de Windows en chino simplificado. Abre la lista de niveles del evento y mantén el juego en primer plano. La tarea intenta superar las dificultades desbloqueadas y pendientes, y vuelve a la lista después de cada victoria.
- Compatible con tableros de dos y tres bandejas, incluida la fase de 4500 puntos con bloques grises fijos en las esquinas. La tarea comprueba la vista previa antes de soltar cada pieza.
- Se corrigió la interrupción del teletransporte de recuperación cuando se superponen los iconos del mapa. Si el punto más cercano está bloqueado, la tarea prueba otros puntos cercanos.

## v3.8.5-beta.2 (2026-11-18)

- Versión de mantenimiento: se actualizó la generación de notas de lanzamiento en GitHub; sin cambios adicionales para el usuario.

## v3.8.4 (2026-11-18)

- Se ha restablecido el juego en la nube a 1080p, con preferencia por Edge y colores de captura corregidos en pantallas HDR.
- Se ha mejorado la detección de objetivos y barras de salud en el combate en la nube, incluidas las barras de acciones largas y las barras de salud baja afectadas por la compresión.
- Se ha añadido la recuperación ante los avisos de desconexión del juego en la nube (errores 1020 y 4012).

## v3.8.3 (2026-11-15)

- Se añadió Pynput como método de entrada seleccionable; PostMessage sigue siendo el predeterminado.

## v3.8.2 (2026-11-15)

- Se actualizó el reconocimiento de texto al modelo PP-OCRv6 small.

## v3.8.1 (2026-11-14)

- Se corrigió que las tareas iniciadas desde la línea de comandos (`-t`/`-e`) no se ejecutaran tras iniciar el juego.
- Menús desplegables y filtrado de la lista de tareas más fluidos.

## v3.8.0-beta.1 (2026-11-12)

- Se añadió la automatización del combate de Lily.
- Se añadió el reconocimiento del aspecto alternativo de Hiyuki.
- Se cierran automáticamente las introducciones opcionales de personajes al reiniciar un desafío del Abismo.
- Las notas se muestran en el idioma seleccionado de la interfaz, o en inglés si no hay traducción.
- Se añadió el gestor independiente de actualizaciones PyAppify.

## v3.7.20 (2026-11-11)

- Se añadieron los archivos portátiles de la aplicación.
- Se limitan los repositorios de actualización a las 30 versiones más recientes.
- Se añadieron las opciones por cuenta en la interfaz multicuenta integrada.
- Se corrigieron problemas con la automatización del combate de Zani.
- Se corrigieron problemas con el inicio de desafíos desde la pantalla de equipo.
- Las versiones portátiles se distribuyen sin instaladores ni firma de código.

## v3.7.20-beta.8 (2026-11-11)

- Las versiones portátiles se distribuyen sin instaladores ni firma de código.

## v3.7.20-beta.7 (2026-11-11)

- Los archivos portátiles del servidor chino se distribuyen mediante MirrorChyan.

## v3.7.20-beta.6 (2026-11-11)

- Se añadieron las opciones por cuenta en la interfaz multicuenta integrada.
- Se corrigieron problemas con la automatización del combate de Zani.
- Se corrigieron problemas con el inicio de desafíos desde la pantalla de equipo.

## v3.7.20-beta.5 (2026-11-10)

- Se limitan los repositorios de actualización a las 30 versiones más recientes.

## v3.7.20-beta.4 (2026-11-10)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.20-beta.3 (2026-11-10)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.20-beta.2 (2026-11-10)

- Se añadieron los archivos portátiles de la aplicación.

## v3.7.20-beta.1 (2026-11-06)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.19 (2026-11-05)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.18 (2026-11-04)

- Las actualizaciones de la aplicación se comprueban solo después de cerrar el juego.

## v3.7.17 (2026-11-04)

- Se eliminó la pestaña antigua de configuración multicuenta.
- Se eliminaron los enlaces de patrocinio.

## v3.7.16 (2026-11-04)

- Se eliminaron los enlaces de descarga y comunidad de la interfaz.
- Se actualizaron las instrucciones de instalación desde el código fuente.

## v3.7.15 (2026-11-04)

- Se eliminó la pestaña antigua de código de personajes.

## v3.7.14 (2026-11-04)

- Se mejoró la automatización del combate de personajes.
- Se mejoró el reconocimiento de personajes.
- Se corrigieron problemas con evitar interacciones con Llaves del Corazón al recoger objetos.
- Se actualizaron los enlaces de descarga.
- Se añadió la interfaz Qt con tareas agrupadas e iconos del juego adaptados al tema.
- Se actualizó el icono para omitir diálogos.

## v3.7.14-beta.7 (2026-11-03)

- Se actualizó el icono para omitir diálogos.

## v3.7.14-beta.6 (2026-11-03)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.14-beta.5 (2026-11-03)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.14-beta.4 (2026-11-03)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.14-beta.3 (2026-11-03)

- Se añadió la interfaz Qt con tareas agrupadas e iconos del juego adaptados al tema.

## v3.7.14-beta.2 (2026-11-01)

- Se actualizaron los enlaces de descarga.

## v3.7.14-beta.1 (2026-11-01)

- Se mejoró la automatización del combate de personajes.
- Se mejoró el reconocimiento de personajes.
- Se corrigieron problemas con evitar interacciones con Llaves del Corazón al recoger objetos.

## v3.7.13 (2026-10-30)

- Se añadió el desafío automático de la final de Eliminación Tácita para mejorar la puntuación.
- Se corrigieron problemas con la detección de combate en el Abismo tras desaparecer el aviso inicial.

## v3.7.13-beta.1 (2026-10-29)

- Se corrigieron problemas con la detección de combate en el Abismo tras desaparecer el aviso inicial.

## v3.7.12 (2026-10-28)

- Se añadió la automatización de Eliminación Tácita.
- Se corrigieron problemas con el reconocimiento de la interfaz de Suisui en pantallas ultrapanorámicas.
- Se corrigieron problemas con el reinicio del estado de tareas de combate único antes de repetirlas.
- Se corrigieron problemas con evitar interacciones con Llaves del Corazón al recoger objetos.
- Se añadió la consulta de descripciones de equipos tras importarlos.
- Se añadió la detección y exportación del equipo actual.
- Se mejoró la automatización del combate de Roccia.

## v3.7.12-beta.2 (2026-10-28)

- Se corrigieron problemas con el reinicio del estado de tareas de combate único antes de repetirlas.
- Se corrigieron problemas con evitar interacciones con Llaves del Corazón al recoger objetos.
- Se añadió la consulta de descripciones de equipos tras importarlos.
- Se añadió la detección y exportación del equipo actual.
- Se mejoró la automatización del combate de Roccia.

## v3.7.12-beta.1 (2026-10-27)

- Se añadió la automatización de Eliminación Tácita.
- Se corrigieron problemas con el reconocimiento de la interfaz de Suisui en pantallas ultrapanorámicas.

## v3.7.11 (2026-10-25)

- Se añadió la detección automática de calidad de los recursos del juego.
- Se corrigieron problemas con la selección del atacante principal en equipos con dos sanadores.
- Se añadió la configuración de tareas por cuenta.
- Se añadió la automatización del combate de Lingyang, Aalto, Lumi, Yangyang.
- Se corrigieron problemas con los iconos de salto tintados y las confirmaciones de misiones en pantallas ultrapanorámicas.

## v3.7.11-beta.3 (2026-10-25)

- Se corrigieron problemas con los iconos de salto tintados y las confirmaciones de misiones en pantallas ultrapanorámicas.

## v3.7.11-beta.2 (2026-10-24)

- Se añadió la configuración de tareas por cuenta.
- Se añadió la automatización del combate de Lingyang, Aalto, Lumi, Yangyang.

## v3.7.11-beta.1 (2026-10-23)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.10 (2026-10-23)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.9 (2026-10-23)

- Se corrigieron problemas con los errores de acceso al Taller y los enlaces obsoletos.

## v3.7.8 (2026-10-23)

- Se actualizó el Taller de equipos personalizados.

## v3.7.7 (2026-10-22)

- Se añadió la automatización del combate de Suoming.

## v3.7.6 (2026-10-21)

- Se añadieron los métodos de captura HDR y Auto HDR.
- Se mejoró la liberación del ataque cargado mejorado de Buling según la barra de adivinación.
- Se corrigieron problemas con el reinicio del estado de combate automático al desactivar o reiniciar.
- Se actualizaron las traducciones de personajes y tareas.
- Se mejoró el tiempo en campo y la prioridad de cambio de los sanadores.
- Se añadió el desplazamiento de descripciones largas de equipos.

## v3.7.5 (2026-10-08)

- Se mejoró el centrado de cámara antes de moverse para recoger Ecos.
- Se corrigieron problemas con la entrada de Aemeath sin Intro en equipos con dos apoyos.
- Se corrigieron problemas con la confusión del vuelo de Mornye con un derribo.
- Se mejoró la selección de objetivos, los tiempos de reutilización y los cambios en combate.
- Se mejoró la automatización del combate de Hsin.

## v3.7.4 (2026-10-05)

- Se corrigieron problemas con el farmeo de Ecos de jefes de coste 4.
- Se añadió la automatización del combate de la forma Electro de Rover.
- Se corrigieron problemas con las estadísticas de Ecos por hora tras las tareas diarias.

## v3.7.3 (2026-10-03)

- Se actualizó la mejora de Ecos por lotes.
- Se corrigieron problemas con la reanudación del farmeo tras morir un personaje.
- Se añadió la teleportación directa a jefes de Pesadilla especiales.
- Se corrigieron problemas con el farmeo de asentamientos de Pesadilla.

## v3.7.2 (2026-10-03)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.7.1 (2026-10-01)

- Se actualizaron los argumentos de inicio del juego configurados.
- Se actualizó el farmeo de Campos Tácitos.
- Se añadió la automatización del combate de Hsin.

## v3.7.0 (2026-10-01)

- Se actualizó la compatibilidad con la versión 3.7 del juego.
- Se corrigieron problemas con el inicio de sesión y cambio de varias cuentas.
- Se corrigieron problemas con la automatización del combate de Ciaccona.
- Se añadió el cambio entre código de equipo importado e integrado.
- Se corrigieron problemas con la detección de botones de confirmación.
- Se añadió la exploración, búsqueda e importación de equipos del Taller.
- Se corrigieron problemas con el estado final tras completar las tareas diarias de todas las cuentas.

## v3.6.9-beta.1 (2026-09-25)

- Se corrigieron problemas con la detección de botones de confirmación.
- Se añadió la exploración, búsqueda e importación de equipos del Taller.
- Se corrigieron problemas con el estado final tras completar las tareas diarias de todas las cuentas.

## v3.6.8 (2026-09-11)

- Se añadió la automatización del combate de Jingran.
- Se actualizó la automatización del combate de Zani, Phoebe, Rover.

## v3.6.7 (2026-09-06)

- Se mejoró la automatización del combate de Lucy, Rebecca, Mornye.
- Se corrigieron problemas con la apertura y navegación de la Guía.
- Se mejoró la prevención de movimientos no deseados del ratón.
- Se añadió la automatización del combate de Lingyang.
- Se añadió el reconocimiento de personajes.
- Se mejoró el inicio de sesión automático.

## v3.6.7-beta.2 (2026-09-05)

- Se añadió la automatización del combate de Lingyang.
- Se añadió el reconocimiento de personajes.

## v3.6.7-beta.1 (2026-08-29)

- Se mejoró la automatización del combate de Lucy, Rebecca, Mornye.
- Se corrigieron problemas con la apertura y navegación de la Guía.
- Se mejoró la prevención de movimientos no deseados del ratón.

## v3.6.6 (2026-08-27)

- Se corrigieron problemas con el manejo de enlaces de equipos del Taller.

## v3.6.6-beta.1 (2026-08-25)

- Se corrigieron problemas con el manejo de enlaces de equipos del Taller.

## v3.6.5 (2026-08-24)

- Se corrigieron problemas con la apertura y navegación de la Guía.
- Se mejoró la automatización del combate de Qingxiao, Zani, Phoebe, Rover.

## v3.6.4 (2026-08-21)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.6.3 (2026-08-21)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.6.2 (2026-08-20)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.6.1 (2026-08-20)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.6.0 (2026-08-20)

- Se actualizó la compatibilidad con la versión 3.6 del juego.
- Se añadió la automatización del combate de Qingxiao.
- Se mejoró la gestión de equipos personalizados.
- Se añadió la eliminación de equipos personalizados.
- Se corrigieron problemas con las carpetas ilegibles de equipos personalizados.
- Se corrigieron problemas con la inicialización de la forma Aero de Rover.
- Se actualizó la fusión de Ecos por lotes.
- Se mejoró el inicio de desafíos desde la pantalla de equipo.

## v3.5.32 (2026-08-18)

- Se añadió el Taller de equipos personalizados.
- Se añadió el reintento de asentamientos de Pesadilla si no se recoge el Eco.
- Se actualizaron los enlaces de descarga.
- Se mejoró la gestión de equipos personalizados.
- Se corrigieron problemas con los fallos de inicio por DLL ausentes.

## v3.5.32-beta.2 (2026-08-18)

- Se mejoró la gestión de equipos personalizados.

## v3.5.32-beta.1 (2026-08-18)

- Se añadió el Taller de equipos personalizados.
- Se añadió el reintento de asentamientos de Pesadilla si no se recoge el Eco.
- Se actualizaron los enlaces de descarga.

## v3.5.31 (2026-08-17)

- Se actualizó el lanzador.
- Se corrigieron problemas con el inicio de la aplicación.

## v3.5.30 (2026-08-17)

- Se mejoró la interfaz de la aplicación.

## v3.5.29 (2026-08-17)

- Se dejan de comprobar actualizaciones a través del lanzador antiguo.

## v3.5.28 (2026-08-17)

- Se añadió la selección de jefes semanales de nivel 90.
- Se mejoró la automatización del combate de Zani, Phoebe, Rover.
- Se añadió la mejora de Ecos con varias resoluciones.
- Se añadió la fusión de Ecos en pantallas 21:9.
- Se corrigieron problemas con el bloqueo de Aemeath al esperar la Intro de un sanador.
- Se añadieron las tareas personalizadas activadas por defecto.
- Se actualizaron los enlaces de descarga.
- Se actualizaron las instrucciones de instalación desde el código fuente.
- Se mejoró la automatización del combate de Zani, Phoebe.
- Se mejoró el tamaño de descarga de la versión portátil.
- Se añadió el enlace web del lanzador.

## v3.5.28-beta.9 (2026-08-16)

- Se añadió el enlace web del lanzador.

## v3.5.28-beta.8 (2026-08-16)

- Se mejoró el tamaño de descarga de la versión portátil.

## v3.5.28-beta.7 (2026-08-16)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.28-beta.6 (2026-08-16)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.28-beta.5 (2026-08-10)

- Se mejoró la automatización del combate de Zani, Phoebe.

## v3.5.28-beta.4 (2026-08-09)

- Se añadieron las tareas personalizadas activadas por defecto.
- Se actualizaron los enlaces de descarga.
- Se actualizaron las instrucciones de instalación desde el código fuente.

## v3.5.28-beta.3 (2026-08-08)

- Se corrigieron problemas con el bloqueo de Aemeath al esperar la Intro de un sanador.

## v3.5.28-beta.2 (2026-08-08)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.28-beta.1 (2026-08-08)

- Se añadió la selección de jefes semanales de nivel 90.
- Se mejoró la automatización del combate de Zani, Phoebe, Rover.
- Se añadió la mejora de Ecos con varias resoluciones.
- Se añadió la fusión de Ecos en pantallas 21:9.

## v3.5.27 (2026-08-06)

- Se añadió la automatización del Jardín en pantallas ultrapanorámicas.
- Se mejoró la automatización del combate de Aemeath, Denia, Chisa.
- Se mejoró la automatización del combate de Aemeath, Denia, Suisui.
- Se añadió el cambio a un sanador antes del combate.

## v3.5.27-beta.5 (2026-08-05)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.27-beta.4 (2026-08-05)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.27-beta.3 (2026-08-05)

- Se añadió la automatización del Jardín en pantallas ultrapanorámicas.
- Se mejoró la automatización del combate de Aemeath, Denia, Chisa.
- Se mejoró la automatización del combate de Aemeath, Denia, Suisui.
- Se añadió el cambio a un sanador antes del combate.

## v3.5.26-beta.1 (2026-08-04)

- Se añadió la automatización del Jardín en pantallas ultrapanorámicas.
- Se mejoró la automatización del combate de Aemeath, Denia, Chisa.

## v3.5.25 (2026-08-03)

- Se mejoró la automatización del combate de Suisui.
- Se añadió la compatibilidad con pantallas 21:9.
- Se mejoró la compatibilidad con pantallas 21:9.
- Se añadió el inicio de sesión en pantallas 21:9.
- Se corrigieron problemas con los bucles de ataque cargado de Aemeath por mantener pulsado el cambio.
- Se mejoró la automatización del combate de la nueva forma de Yangyang.
- Se mejoró la interfaz de la aplicación.

## v3.5.25-beta.11 (2026-08-02)

- Se mejoró la automatización del combate de la nueva forma de Yangyang.

## v3.5.25-beta.10 (2026-08-02)

- Se corrigieron problemas con los bucles de ataque cargado de Aemeath por mantener pulsado el cambio.

## v3.5.25-beta.9 (2026-08-02)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.25-beta.8 (2026-08-02)

- Se añadió el inicio de sesión en pantallas 21:9.

## v3.5.25-beta.7 (2026-08-01)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.25-beta.6 (2026-08-01)

- Se mejoró la compatibilidad con pantallas 21:9.

## v3.5.25-beta.5 (2026-07-31)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.25-beta.4 (2026-07-31)

- Se mejoró la automatización del combate de Suisui.
- Se añadió la compatibilidad con pantallas 21:9.

## v3.5.24-beta.3 (2026-07-31)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.24-beta.2 (2026-07-31)

- Se añadió la compatibilidad con pantallas 21:9.

## v3.5.24-beta.1 (2026-07-30)

- Se mejoró la automatización del combate de Suisui.

## v3.5.23 (2026-07-30)

- Se mejoró la automatización del combate de Suisui.
- Se mejoró la automatización del combate de la nueva forma de Yangyang.

## v3.5.22 (2026-07-30)

- Se corrigieron problemas con el farmeo de Campos Tácitos.

## v3.5.21 (2026-07-30)

- Se corrigieron problemas con la automatización del combate de la nueva forma de Yangyang.
- Se añadió la automatización del combate de Suisui.
- Se mejoró la automatización del combate de Suisui.
- Se mejoró el farmeo de Nidos de Pesadilla.

## v3.5.20 (2026-07-29)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.19 (2026-07-27)

- Se corrigieron problemas con las ventanas emergentes que impedían entrar a desafíos.
- Se añadieron los avisos de configuración diaria no válida.
- Se corrigieron problemas con la tarea semanal del Jardín.
- Se eliminó la tarea automática antigua de modo roguelike.

## v3.5.19-beta.1 (2026-07-26)

- Se corrigieron problemas con las ventanas emergentes que impedían entrar a desafíos.
- Se añadieron los avisos de configuración diaria no válida.

## v3.5.18 (2026-07-26)

- Se actualizó el lanzador.
- Se mejoró la ejecución de tareas diarias.

## v3.5.17 (2026-07-25)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.5.16 (2026-07-25)

- Se añadió el inicio del juego al ejecutar la aplicación por primera vez.

## v3.5.15 (2026-07-25)

- Se añadió el farmeo de jefes de coste 4 tras las tareas diarias.
- Los Nidos de Pesadilla se ejecutan antes de gastar la energía diaria.
- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.5.15-beta.2 (2026-07-24)

- Los Nidos de Pesadilla se ejecutan antes de gastar la energía diaria.

## v3.5.15-beta.1 (2026-07-24)

- Se añadió el farmeo de jefes de coste 4 tras las tareas diarias.

## v3.5.14 (2026-07-24)

- Se añadió la fusión automática de más de 1.000 Ecos descartados.

## v3.5.13 (2026-07-24)

- Se corrigieron problemas con el icono de la aplicación en el lanzador.

## v3.5.12 (2026-07-23)

- Se añadió el icono de la aplicación en el lanzador.

## v3.5.11 (2026-07-23)

- Se mejoró la salida de instancias de Pesadilla al cumplir el objetivo diario de Ecos.
- Se corrigieron problemas con la automatización del combate de Phoebe, Zani.
- Se actualizaron los nombres de formas y variantes de personajes.
- Se corrigieron problemas con el salto de diálogos y misiones.
- Se corrigieron problemas con el farmeo diario con menos de 240 de energía.
- Se mejoró la interfaz de la aplicación.
- Se corrigieron problemas con los nombres de formas y variantes de personajes.
- Se mejoró la tarea semanal del Jardín.

## v3.5.11-beta.3 (2026-07-22)

- Se mejoró la salida de instancias de Pesadilla al cumplir el objetivo diario de Ecos.
- Se corrigieron problemas con la automatización del combate de Phoebe, Zani.
- Se actualizaron los nombres de formas y variantes de personajes.
- Se corrigieron problemas con el salto de diálogos y misiones.
- Se corrigieron problemas con el farmeo diario con menos de 240 de energía.
- Se mejoró la interfaz de la aplicación.

## v3.5.10-beta.2 (2026-07-22)

- Se corrigieron problemas con el salto de diálogos y misiones.
- Se corrigieron problemas con el farmeo diario con menos de 240 de energía.

## v3.5.10-beta.1 (2026-07-20)

- Se mejoró la salida de instancias de Pesadilla al cumplir el objetivo diario de Ecos.
- Se corrigieron problemas con la automatización del combate de Phoebe, Zani.
- Se actualizaron los nombres de formas y variantes de personajes.

## v3.5.9 (2026-07-18)

- Se mejoró la automatización del combate de Zani, Phoebe, Shorekeeper.

## v3.5.8 (2026-07-17)

- Se mejoró la teleportación directa a un jefe de coste 4 seleccionado.
- Se mejoró el farmeo de Nidos de Pesadilla.

## v3.5.7 (2026-07-14)

- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.5.6 (2026-07-14)

- Se actualizó el farmeo de Nidos de Pesadilla.
- Se actualizó el farmeo de asentamientos de Pesadilla.

## v3.5.5 (2026-07-12)

- Se mejoró el inicio de desafíos desde la pantalla de equipo.

## v3.5.4 (2026-07-12)

- Se añadió el reconocimiento de aspectos de personajes del juego 3.5.

## v3.5.3 (2026-07-12)

- Se añadieron los ejecutables de Windows firmados.

## v3.5.2 (2026-07-11)

- Se mejoró la apertura y navegación de la Guía.
- Se mejoró el inicio de desafíos desde la pantalla de equipo.
- Se corrigieron problemas con el reconocimiento de personajes.

## v3.5.1 (2026-07-11)

- Se actualizó el farmeo de Nidos de Pesadilla.
- Se actualizaron las traducciones de personajes y tareas.
- Se mejoró el inicio de sesión automático.

## v3.5.0 (2026-07-10)

- Se añadió la automatización del combate de la nueva forma de Yangyang.
- Se actualizó el farmeo de Campos Tácitos.
- Se corrigieron problemas con el uso de energía almacenada.
- Se mejoró el regreso tras fallar un desafío del Jardín.
- Se mejoró el cambio de personajes.

## v3.4.18-beta.1 (2026-07-07)

- Se mejoró el regreso tras fallar un desafío del Jardín.
- Se mejoró el cambio de personajes.

## v3.4.17 (2026-07-01)

- Se mejoró la automatización del combate de Hiyuki, Lucilla, Verina, Lucy, Rebecca.
- Se corrigieron problemas con la automatización del combate de Zani, Phoebe.
- Se corrigieron problemas con la tarea semanal del Jardín.

## v3.4.16 (2026-06-30)

- Se mejoró la navegación de tareas diarias.
- Se mejoró la tarea semanal del Jardín.

## v3.4.15 (2026-06-28)

- Se corrigieron problemas con el inicio de sesión y cambio de varias cuentas.
- Se mejoró la automatización del combate de Hiyuki, Lucilla.

## v3.4.14 (2026-06-26)

- Se corrigieron problemas con la automatización del combate de Rebecca.
- Se mejoró la automatización del combate de Verina.

## v3.4.13 (2026-06-25)

- Se corrigieron problemas con la detección errónea de combate al escalar.
- Se mejoró la tarea semanal del Jardín.

## v3.4.12 (2026-06-25)

- Se corrigieron problemas con la automatización del combate de Lynae.
- Se mejoró la automatización del combate de Hiyuki, Lucilla.
- Se corrigieron problemas con la selección de recompensas del Jardín.

## v3.4.11 (2026-06-24)

- Se mejoró la tarea semanal del Jardín.
- Se mejoró la apertura del mapa antes de teleportarse para revivir.
- Se mejoró la automatización del combate de Lynae, Buling.
- Se actualizaron las traducciones de personajes y tareas.

## v3.4.10 (2026-06-22)

- Se añadió la automatización del combate de Rebecca.
- Se mejoró la automatización del combate de Lucy, Lucilla.
- Se corrigieron problemas con los ajustes de teclas de utilidad de personajes.

## v3.4.10-beta.1 (2026-06-21)

- Se añadió la automatización del combate de Rebecca.
- Se mejoró la automatización del combate de Lucy, Lucilla.

## v3.4.9 (2026-06-21)

- Se corrigieron problemas con la detección del estado de combate.
- Se actualizaron las traducciones de personajes y tareas.

## v3.4.8 (2026-06-19)

- Se mejoró la automatización del combate de Lucilla.
- Se mejoró el cambio de personajes.
- Se mejoró la automatización del combate de Lucilla, Hiyuki.
- Se añadió una tecla configurable para la Guía.
- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.
- Se corrigieron problemas con la tarea semanal del Jardín.
- Se corrigieron problemas con la apertura del mapa antes de teleportarse para revivir.
- Se añadió la automatización del combate de Lucy.
- Se mejoró la automatización del combate de personajes.
- Se corrigieron problemas con el reconocimiento de personajes.

## v3.4.8-beta.4 (2026-06-18)

- Se corrigieron problemas con la tarea semanal del Jardín.
- Se corrigieron problemas con la apertura del mapa antes de teleportarse para revivir.

## v3.4.8-beta.3 (2026-06-18)

- Se añadió una tecla configurable para la Guía.
- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.4.8-beta.2 (2026-06-18)

- Se mejoró el cambio de personajes.
- Se mejoró la automatización del combate de Lucilla, Hiyuki.

## v3.4.8-beta.1 (2026-06-18)

- Se mejoró la automatización del combate de Lucilla.

## v3.4.7 (2026-06-16)

- Se corrigieron problemas con el farmeo de Campos Tácitos.
- Se corrigieron problemas con la ejecución de tareas diarias.
- Se añadió la automatización del combate de Lucilla.
- Se corrigieron problemas con la reanudación del farmeo tras morir un personaje.
- Se corrigieron problemas con la apertura y navegación de la Guía.
- Se añadió la tarea semanal del Jardín.
- Se actualizó el salto de mensajes del juego.
- Se añadió el guardado del modo de código de personajes seleccionado.
- Se mejoró la automatización del combate de Aemeath, Hiyuki.
- Se mejoró la automatización del combate de Phrolova, Shorekeeper.
- Se añadió la automatización del combate de Lucilla.
- Se mejoró la automatización del combate de Verina, Cartethyia, Lynae.
- Se añadió el gasto de energía restante tras las tareas diarias.

## v3.4.7-beta.9 (2026-06-16)

- Se añadió el gasto de energía restante tras las tareas diarias.

## v3.4.7-beta.8 (2026-06-16)

- Se añadió la automatización del combate de Lucilla.
- Se mejoró la automatización del combate de Verina, Cartethyia, Lynae.

## v3.4.7-beta.7 (2026-06-15)

- Se añadió la tarea semanal del Jardín.
- Se mejoró la automatización del combate de Phrolova, Shorekeeper.

## v3.4.7-beta.6 (2026-06-15)

- Se actualizó el salto de mensajes del juego.
- Se añadió el guardado del modo de código de personajes seleccionado.
- Se mejoró la automatización del combate de Aemeath, Hiyuki.

## v3.4.7-beta.5 (2026-06-14)

- Se mejoró la tarea semanal del Jardín.

## v3.4.7-beta.4 (2026-06-14)

- Se añadió la tarea semanal del Jardín.

## v3.4.7-beta.3 (2026-06-14)

- Se corrigieron problemas con la apertura y navegación de la Guía.

## v3.4.7-beta.2 (2026-06-14)

- Se añadió la automatización del combate de Lucilla.
- Se corrigieron problemas con la reanudación del farmeo tras morir un personaje.

## v3.4.7-beta.1 (2026-06-12)

- Se corrigieron problemas con el farmeo de Campos Tácitos.
- Se corrigieron problemas con la ejecución de tareas diarias.

## v3.4.6 (2026-06-11)

- El lanzador se cierra automáticamente al iniciar la aplicación.

## v3.4.5-beta.2 (2026-06-11)

- El lanzador se cierra automáticamente al iniciar la aplicación.

## v3.4.5-beta.1 (2026-06-11)

- El lanzador se cierra automáticamente al iniciar la aplicación.

## v3.4.4 (2026-06-10)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.4.3 (2026-06-10)

- Se corrigieron problemas con la ejecución de tareas diarias.

## v3.4.2 (2026-06-09)

- Se corrigieron problemas con la recogida de recompensas de actividad diaria.

## v3.4.1 (2026-06-09)

- Se corrigieron problemas con la ejecución de tareas diarias.
- Se corrigieron problemas con la teleportación a desafíos.
- Se actualizó la apertura y navegación de la Guía.

## v3.4.0 (2026-06-09)

- Se actualizó la compatibilidad con la versión 3.4 del juego.
- Se actualizó la apertura y navegación de la Guía.
- Se corrigieron problemas con las ventanas de inicio de sesión del servidor global.

## v3.3.81-beta.1 (2026-06-06)

- Se corrigieron problemas con las ventanas de inicio de sesión del servidor global.

## v3.3.80 (2026-06-06)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.79 (2026-06-06)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.78 (2026-06-06)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.77 (2026-06-06)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.76 (2026-06-06)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.75 (2026-06-06)

- Se corrigieron problemas con las ventanas de inicio de sesión del servidor global.
- Se corrigieron problemas con la ejecución de tareas diarias.
- Se actualizó el lanzador.
- Se mejoró el editor de código de personajes personalizados.
- Se mejoraron las traducciones de personajes y tareas.
- Se corrigieron problemas con la teleportación durante eventos de recompensas dobles.
- Se corrigieron problemas con el inicio cuando falta la variable de entorno PATH.

## v3.3.75-beta.6 (2026-06-05)

- Se corrigieron problemas con el inicio cuando falta la variable de entorno PATH.

## v3.3.75-beta.5 (2026-06-05)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.75-beta.4 (2026-06-05)

- Se mejoró el editor de código de personajes personalizados.
- Se mejoraron las traducciones de personajes y tareas.
- Se corrigieron problemas con la teleportación durante eventos de recompensas dobles.

## v3.3.75-beta.3 (2026-06-05)

- Se actualizó el lanzador.

## v3.3.75-beta.2 (2026-06-05)

- Se corrigieron problemas con la ejecución de tareas diarias.

## v3.3.75-beta.1 (2026-06-05)

- Se corrigieron problemas con las ventanas de inicio de sesión del servidor global.

## v3.3.74 (2026-06-05)

- Se actualizaron los ejecutables de Windows firmados.

## v3.3.73 (2026-06-04)

- Se añadieron los ejecutables de Windows firmados.

## v3.3.72 (2026-06-03)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.71 (2026-06-03)

- Se añadió el editor de código de personajes personalizados.

## v3.3.70 (2026-06-03)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.69 (2026-06-01)

- Se mejoró la automatización del combate de Chisa.
- Se mejoró la interfaz de la aplicación.

## v3.3.68 (2026-06-01)

- Se corrigieron problemas con la tarea semiautomática de modo roguelike.

## v3.3.67 (2026-06-01)

- Se corrigieron problemas con el inicio de sesión automático.
- Se mejoró la ejecución de tareas diarias.

## v3.3.66 (2026-05-31)

- Se corrigieron problemas con la gestión de recompensas del pase mensual.
- Se corrigieron problemas con el inicio de sesión automático.

## v3.3.65 (2026-05-30)

- Se corrigieron problemas con la automatización del combate de Hiyuki.
- Se mejoró el farmeo de Ecos de jefes de coste 4.

## v3.3.64 (2026-05-30)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.63 (2026-05-30)

- Se actualizó el lanzador.

## v3.3.62 (2026-05-30)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.61 (2026-05-30)

- Se añadió la visualización de notas de actualización.

## v3.3.60 (2026-05-30)

- Se corrigieron problemas con la navegación de tareas diarias.
- Se mejoró la automatización del combate de Iuno.
- Se corrigieron problemas con el cierre tras terminar las tareas diarias.

## v3.3.59 (2026-05-28)

- Se mejoró la automatización del combate de Lynae.

## v3.3.58 (2026-05-28)

- Se corrigieron problemas con la automatización del combate de Phrolova.

## v3.3.57 (2026-05-28)

- Se corrigieron problemas con el cambio de personajes.
- Se mejoró la selección de objetivos, los tiempos de reutilización y los cambios en combate.

## v3.3.56 (2026-05-26)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.55 (2026-05-26)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.54 (2026-05-26)

- Se mejoró la automatización del combate de Phrolova.

## v3.3.53 (2026-05-26)

- Se corrigieron problemas con el inicio de la aplicación.

## v3.3.52 (2026-05-26)

- Se añadió la ocultación del UID del juego en Ajustes.

## v3.3.51 (2026-05-25)

- Se actualizaron las indicaciones de configuración gráfica NVIDIA.
- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.3.50 (2026-05-24)

- Se actualizaron las indicaciones de configuración gráfica NVIDIA.
- Se mejoró la automatización del combate de personajes.

## v3.3.49 (2026-05-24)

- Se mejoró la automatización del combate de personajes.
- Se corrigieron problemas con el farmeo del Explorador Sin Nombre.

## v3.3.48 (2026-05-24)

- Se añadió la teleportación directa a un jefe de coste 4 seleccionado.
- Se añadieron las opciones agrupadas de tareas diarias.
- Se mejoró la teleportación a desafíos.
- Se mejoró la automatización del combate de Aemeath.
- Se mejoró la automatización del combate de Aemeath, Denia, Chisa.

## v3.3.47-beta.1 (2026-05-23)

- Se añadió la teleportación directa a un jefe de coste 4 seleccionado.
- Se añadieron las opciones agrupadas de tareas diarias.
- Se mejoró la teleportación a desafíos.
- Se mejoró la automatización del combate de Aemeath.

## v3.3.46 (2026-05-22)

- Se corrigieron problemas con la automatización del combate de personajes.

## v3.3.45 (2026-05-22)

- Se mejoró la automatización del combate de personajes.
- Se añadió la reanudación del farmeo tras morir un personaje.

## v3.3.44 (2026-05-22)

- Se corrigieron problemas con la automatización del combate de personajes.

## v3.3.43 (2026-05-21)

- Se corrigieron problemas con la automatización del combate de personajes.

## v3.3.42 (2026-05-21)

- Se actualizó el cambio de personajes.

## v3.3.41 (2026-05-21)

- Se añadió la automatización del combate de Denia.

## v3.3.40 (2026-05-21)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.39 (2026-05-21)

- Se corrigieron problemas con la reanudación de tareas pausadas y la exportación de registros.

## v3.3.38 (2026-05-20)

- Se mejoraron las tareas diarias de varias cuentas.
- Se mejoró la mejora de Ecos por lotes.

## v3.3.37 (2026-05-20)

- Se añadió el inicio de sesión y cambio de varias cuentas.
- Se mejoró la navegación y las indicaciones sobre filtros gráficos.

## v3.3.36 (2026-05-18)

- Se mejoraron las tareas diarias de varias cuentas.

## v3.3.35 (2026-05-18)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.34 (2026-05-18)

- Se corrigieron problemas con la mejora de Ecos por lotes.

## v3.3.33 (2026-05-17)

- Se corrigieron problemas con la prevención de movimientos no deseados del ratón.

## v3.3.32 (2026-05-17)

- Se corrigieron problemas con el inicio de sesión y cambio de varias cuentas.

## v3.3.31 (2026-05-17)

- Se corrigieron problemas con las plantillas de reconocimiento ausentes.

## v3.3.30 (2026-05-17)

- Se mejoraron las tareas diarias de varias cuentas.

## v3.3.29 (2026-05-17)

- Se corrigieron problemas con las tareas diarias de varias cuentas.
- Se actualizó el salto de mensajes del juego.

## v3.3.28 (2026-05-16)

- Se corrigieron problemas con las tareas diarias de varias cuentas.

## v3.3.27 (2026-05-15)

- Se mejoró la apertura y navegación de la Guía.

## v3.3.26 (2026-05-14)

- Se corrigieron problemas con el uso de energía almacenada.
- Se actualizó la teleportación durante eventos de recompensas dobles.

## v3.3.25 (2026-05-13)

- Se corrigieron problemas con la reanudación del farmeo tras morir un personaje.
- Se mejoró la automatización del combate de Phoebe, Roccia.

## v3.3.23 (2026-05-09)

- Se corrigieron problemas con el farmeo del Explorador Sin Nombre.

## v3.3.22 (2026-05-09)

- Se corrigieron problemas con el uso de energía almacenada.

## v3.3.21 (2026-05-08)

- Se añadió la pausa tras mejorar un Eco con éxito.
- Se añadió el cambio a un sanador tras luchar contra un jefe.

## v3.3.20 (2026-05-08)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.19 (2026-05-08)

- Se mejoró la automatización del combate de Cartethyia.

## v3.3.18 (2026-05-07)

- Se mejoraron las tareas diarias de varias cuentas.
- Se mejoró la automatización del combate de Mornye, Hiyuki, Sigrika.
- Se actualizaron los enlaces de descarga.

## v3.3.17 (2026-05-06)

- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.3.16 (2026-05-06)

- Se corrigieron problemas con la ejecución de tareas diarias.
- Se corrigieron problemas con la teleportación a desafíos.

## v3.3.15 (2026-05-06)

- Se añadió el reconocimiento del aspecto alternativo de Mornye.

## v3.3.14 (2026-05-04)

- Se corrigieron problemas con los ataques cargados de los personajes.

## v3.3.13 (2026-05-04)

- Se mejoró la automatización del combate de Hiyuki.

## v3.3.12 (2026-05-04)

- Se añadió la automatización del combate de Hiyuki.
- Se añadieron las comprobaciones del controlador gráfico para reconocimiento de texto con GPU.

## v3.3.11 (2026-05-03)

- Se corrigieron problemas con el cambio de personaje tras el combate para recoger Ecos.

## v3.3.10 (2026-05-03)

- Se actualizó el farmeo de Nidos de Pesadilla.

## v3.3.9 (2026-05-03)

- Se actualizó la mejora de Ecos por lotes.

## v3.3.8 (2026-05-03)

- Se corrigieron problemas con el reconocimiento de texto.

## v3.3.7 (2026-05-03)

- Se actualizó el salto de diálogos y misiones.
- Se corrigieron problemas con la gestión de recompensas del pase mensual.

## v3.3.6 (2026-05-02)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.5 (2026-05-02)

- Se corrigieron problemas con la fusión de Ecos por lotes.

## v3.3.4 (2026-05-02)

- Se corrigieron problemas con el inicio de sesión y cambio de varias cuentas.

## v3.3.3 (2026-04-30)

- Se corrigieron problemas con los ataques cargados de los personajes.

## v3.3.2 (2026-04-30)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.3.1 (2026-04-30)

- Se actualizó la compatibilidad con la versión 3.3 del juego.

## v3.2.12 (2026-04-25)

- Se actualizaron los enlaces de descarga.

## v3.2.11 (2026-04-23)

- Se mejoró el reconocimiento de texto con NPU.

## v3.2.10 (2026-04-21)

- Se mejoró la automatización del combate de Sigrika.

## v3.2.9 (2026-04-21)

- Se corrigieron problemas con el inicio de sesión y cambio de varias cuentas.

## v3.2.8 (2026-04-14)

- Se mejoró el salto de mensajes del juego.
- Se actualizaron las traducciones de la interfaz al coreano.

## v3.2.7 (2026-04-12)

- Se añadieron las indicaciones para actualizar el controlador NPU.

## v3.2.6 (2026-04-12)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.2.5 (2026-04-09)

- Se añadió el salto de mensajes del juego.

## v3.2.4 (2026-04-08)

- Se corrigieron problemas con el salto de diálogos y misiones.

## v3.2.3 (2026-04-08)

- Se mejoró la fusión de Ecos por lotes.
- Se añadió la fusión de Ecos en chino tradicional.

## v3.2.2 (2026-04-07)

- Se corrigieron problemas con los interruptores de tareas activadas por eventos.

## v3.2.1 (2026-04-06)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.2.0 (2026-04-06)

- Se mejoró el reconocimiento de personajes.

## v3.1.94 (2026-04-04)

- Se eliminó el soporte de juego en la nube.
- Se corrigieron problemas con la teleportación a desafíos.
- Se mejoró la automatización del combate de Aemeath, Lynae, Mornye.

## v3.1.93 (2026-04-01)

- Se mejoró el inicio de sesión y cambio de varias cuentas.
- Se mejoró la automatización del combate de Luuk Herssen.

## v3.1.92 (2026-03-30)

- Se corrigieron problemas con la automatización del combate de Sigrika.

## v3.1.91 (2026-03-30)

- Se mejoró la espera del reinicio del juego tras actualizarlo.
- Se mejoró la automatización del combate de Mornye.

## v3.1.90 (2026-03-26)

- Se añadió el cierre tras terminar las tareas diarias.
- Se añadió la configuración de tareas por cuenta.
- Se mejoró el inicio de sesión automático.

## v3.1.89 (2026-03-24)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.88 (2026-03-24)

- Se corrigieron problemas con el inicio de sesión automático.
- Se añadió el inicio de sesión y cambio de varias cuentas.

## v3.1.87 (2026-03-24)

- Se corrigieron problemas con la detección del estado de combate.
- Se mejoró la recogida de recompensas de Campos Tácitos.
- Se mejoró la selección de objetivos, los tiempos de reutilización y los cambios en combate.

## v3.1.86 (2026-03-23)

- Se corrigieron problemas con la automatización del combate de personajes.

## v3.1.85 (2026-03-23)

- Se añadió el inicio de sesión del cliente Bilibili.

## v3.1.84 (2026-03-22)

- Se añadió la interacción con la ventana de inicio de sesión del servidor chino.

## v3.1.83 (2026-03-21)

- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.1.82 (2026-03-20)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.81 (2026-03-20)

- Se corrigieron problemas con el farmeo de Campos Tácitos.

## v3.1.80 (2026-03-20)

- Se añadió la automatización del combate de Sigrika.

## v3.1.79 (2026-03-20)

- Se corrigieron problemas con el farmeo de Campos Tácitos.
- Se añadió la ejecución de tareas programadas.
- Se corrigieron problemas con la recogida de recompensas de actividad diaria.

## v3.1.78 (2026-03-18)

- Se actualizaron los enlaces de descarga.

## v3.1.77 (2026-03-18)

- Se mejoró la automatización del combate de Augusta.

## v3.1.76 (2026-03-18)

- Se añadió el farmeo del Explorador Sin Nombre.
- Se mejoró el inicio de sesión automático.
- Se mejoró la teleportación a desafíos.

## v3.1.75 (2026-03-17)

- Se corrigieron problemas con el reconocimiento y filtrado de atributos de Ecos.

## v3.1.74 (2026-03-17)

- Se corrigieron problemas con el reconocimiento y filtrado de atributos de Ecos.

## v3.1.73 (2026-03-17)

- Se mejoró la mejora de Ecos por lotes.
- Se corrigieron problemas con la recogida de recompensas de Campos Tácitos.
- Se corrigieron problemas con la gestión de recompensas del pase mensual.

## v3.1.72 (2026-03-16)

- Se corrigieron problemas con el cambio de personaje tras el combate para recoger Ecos.
- Se mejoró el salto de diálogos y misiones.

## v3.1.71 (2026-03-14)

- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.1.70 (2026-03-13)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.69 (2026-03-13)

- Se mejoró la automatización del combate de Aemeath, Lynae.

## v3.1.68 (2026-03-13)

- Se mejoró la automatización del combate de Aemeath, Lynae.

## v3.1.67 (2026-03-13)

- Se actualizó la gestión de recompensas del pase mensual.

## v3.1.66 (2026-03-13)

- Se actualizó la gestión de recompensas del pase mensual.
- Se corrigieron problemas con los errores de captura al cambiar la ventana del juego.

## v3.1.65 (2026-03-11)

- Se mejoró el reconocimiento de texto con NPU.
- Se corrigieron problemas con la mejora de Ecos por lotes.

## v3.1.63 (2026-03-10)

- Se mejoró el reconocimiento de texto con NPU.

## v3.1.62 (2026-03-09)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.61 (2026-03-09)

- Se añadió la ejecución de tareas programadas.
- Se actualizaron las traducciones de personajes y tareas.
- Se mejoró la automatización del combate de Verina.

## v3.1.59 (2026-03-09)

- Se añadió la ejecución de tareas programadas.

## v3.1.58 (2026-03-09)

- Se corrigieron problemas con la selección automática de la NPU Intel Ultra.
- Se mejoró la automatización del combate de Chisa.

## v3.1.57 (2026-03-07)

- Se corrigieron problemas con el reconocimiento de texto con NPU.
- Se añadió la automatización del combate de Chisa.

## v3.1.56 (2026-03-06)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.55 (2026-03-06)

- Se mejoró la selección automática de la NPU Intel Ultra.

## v3.1.54 (2026-03-05)

- Se añadió la selección automática de la NPU Intel Ultra.

## v3.1.53 (2026-03-03)

- La tarea de mejora de Ecos se muestra solo cuando la interfaz está en chino.

## v3.1.52 (2026-03-03)

- Se mejoró la apertura y navegación de la Guía.

## v3.1.51 (2026-03-02)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.50 (2026-03-02)

- Se corrigieron problemas con la automatización del combate de Augusta.

## v3.1.49 (2026-03-02)

- Se mejoró la selección de objetivos, los tiempos de reutilización y los cambios en combate.
- Se mejoró la automatización del combate de Aemeath.

## v3.1.48 (2026-03-02)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.47 (2026-03-02)

- Se corrigieron problemas con la selección de objetivos, los tiempos de reutilización y los cambios en combate.
- Se corrigieron problemas con el farmeo de Campos Tácitos.

## v3.1.46 (2026-03-01)

- Se mejoraron las comprobaciones del Levitador en combate.
- Se corrigieron problemas con la automatización del combate de Shorekeeper, Verina.

## v3.1.45 (2026-02-28)

- Se mejoró la automatización del combate de Shorekeeper, Verina.

## v3.1.44 (2026-02-28)

- Se añadió el aviso de activar la afinación sincronizada antes de mejorar Ecos.

## v3.1.43 (2026-02-28)

- Se corrigieron problemas con la ejecución de tareas diarias.
- Se corrigieron problemas con el farmeo de Ecos de jefes de coste 4.

## v3.1.42 (2026-02-28)

- Se mejoró la ejecución de tareas diarias.
- Se mejoró el inicio de sesión automático.
- Se mejoró la automatización del combate de Rover.

## v3.1.41 (2026-02-27)

- Se mejoró la automatización del combate de Lynae.

## v3.1.40 (2026-02-27)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.39 (2026-02-27)

- Se corrigieron problemas con las tareas diarias atascadas en la pantalla de Convocación.

## v3.1.38 (2026-02-27)

- Se corrigieron problemas con los ataques normales que continuaban tras el combate.

## v3.1.37 (2026-02-27)

- Se corrigieron problemas con el soporte de juego en la nube.

## v3.1.36 (2026-02-26)

- Se mejoró el reconocimiento y filtrado de atributos de Ecos.

## v3.1.35 (2026-02-26)

- Se mejoraron las comprobaciones de atributos críticos de Ecos.

## v3.1.34 (2026-02-26)

- Se corrigieron problemas con la permanencia en el inventario de Ecos tras una mejora.

## v3.1.33 (2026-02-26)

- Se añadió el cambio del método de captura en Ajustes.

## v3.1.32 (2026-02-26)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.31 (2026-02-26)

- Se añadió la automatización del combate de Luuk Herssen.

## v3.1.30 (2026-02-26)

- Se añadió la versión de depuración de la aplicación.

## v3.1.29 (2026-02-25)

- Se mejoró la captura de pantalla.

## v3.1.28 (2026-02-25)

- Se corrigieron problemas con los ataques normales que continuaban tras el combate.

## v3.1.27 (2026-02-25)

- Se mejoró el reconocimiento de personajes.

## v3.1.26 (2026-02-25)

- Se corrigieron problemas con los tiempos de espera al iniciar.

## v3.1.25 (2026-02-24)

- Se corrigieron problemas con el inicio con silencio en segundo plano y sin dispositivo de audio.

## v3.1.24 (2026-02-24)

- Se corrigieron problemas con los tiempos de espera al iniciar.
- Se mejoró el salto de diálogos y misiones.

## v3.1.23 (2026-02-24)

- Se corrigieron problemas con el reconocimiento de personajes.

## v3.1.22 (2026-02-24)

- Se mejoraron las comprobaciones de atributos críticos de Ecos.

## v3.1.21 (2026-02-24)

- Se mejoró la fusión de Ecos por lotes.
- Se actualizó el reconocimiento y filtrado de atributos de Ecos.
- Se corrigieron problemas con los ataques normales que continuaban tras el combate.
- Se corrigieron problemas con la mejora de Ecos por lotes.

## v3.1.20 (2026-02-23)

- Se corrigieron problemas con los ataques normales que continuaban tras el combate.

## v3.1.19 (2026-02-19)

- Se actualizó la automatización del combate de Mornye.
- Se corrigieron problemas con la ejecución de tareas diarias.

## v3.1.18 (2026-02-18)

- Se añadió la captura HDR en juego en la nube.

## v3.1.17 (2026-02-18)

- Se corrigieron problemas con el soporte de juego en la nube.
- Se mejoró el reconocimiento y gasto de energía.

## v3.1.16 (2026-02-18)

- Se añadió el cambio de atributos principales de Ecos por lotes.

## v3.1.15 (2026-02-18)

- Se corrigieron problemas con la conservación del bloqueo de Ecos al mejorarlos.

## v3.1.14 (2026-02-18)

- Se corrigieron problemas con la conservación del bloqueo de Ecos al mejorarlos.

## v3.1.13 (2026-02-18)

- Se corrigieron problemas con el farmeo de Ecos de jefes de coste 4.

## v3.1.12 (2026-02-17)

- Se corrigieron problemas con la mejora de Ecos por lotes.
- Se mejoró la navegación de tareas diarias.

## v3.1.11 (2026-02-16)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.1.10 (2026-02-16)

- Se mejoró el tiempo en campo y la prioridad de cambio de los sanadores.
- Se mejoró la automatización del combate de Aemeath.

## v3.1.9 (2026-02-16)

- Se mejoró la automatización del combate de Aemeath.
- Se mejoró el tiempo en campo y la prioridad de cambio de los sanadores.
- Se mejoró el farmeo de Ecos de jefes de coste 4.

## v3.1.8 (2026-02-15)

- Se corrigieron problemas con la fusión de Ecos por lotes.
- Se corrigieron problemas con la automatización del combate de Aemeath.

## v3.1.7 (2026-02-15)

- Se corrigieron problemas con la mejora de Ecos por lotes.

## v3.1.6 (2026-02-15)

- Se mejoró la automatización del combate de Aemeath.

## v3.1.5 (2026-02-14)

- Se mejoró la automatización del combate de Aemeath.
- Se actualizó la automatización del combate de Mornye.

## v3.1.4 (2026-02-13)

- Se mejoró la automatización del combate de Aemeath.

## v3.1.3 (2026-02-13)

- Se mejoró la automatización del combate de Aemeath.

## v3.1.2 (2026-02-13)

- Se mejoró la automatización del combate de Aemeath, Mornye.

## v3.1.1 (2026-02-12)

- Se mejoró la mejora de Ecos por lotes.

## v3.1.0 (2026-02-12)

- Se añadió la mejora de Ecos por lotes.

## v3.0.35 (2026-02-12)

- Se eliminó el cambio automático de la rueda de utilidades.
- Se mejoró la prevención de movimientos no deseados del ratón.
- Se corrigieron problemas con el cambio de personaje tras el combate para recoger Ecos.

## v3.0.34 (2026-02-11)

- Se mejoró la detección del estado de combate.

## v3.0.33 (2026-02-11)

- Se mejoró el inicio de la aplicación.
- Se mejoró el cambio de personaje tras el combate para recoger Ecos.
- Se mejoró el farmeo de Nidos de Pesadilla.

## v3.0.32 (2026-02-11)

- Se corrigieron problemas con la detección del estado de combate.

## v3.0.31 (2026-02-11)

- Se añadió el tema claro.
- Se corrigieron problemas con la visualización correcta de la ventana del lanzador.

## v3.0.30 (2026-02-11)

- Se corrigieron problemas con el soporte de juego en la nube.

## v3.0.29 (2026-02-09)

- Se mejoró la automatización del combate de Aemeath.

## v3.0.28 (2026-02-08)

- Se mejoró el farmeo de Nidos de Pesadilla.

## v3.0.27 (2026-02-07)

- Se actualizó el farmeo de Campos Tácitos.
- Se mejoró la automatización del combate de Lynae, Mornye.
- Se mejoró el farmeo de Nidos de Pesadilla.
- Se mejoró la detección del estado de combate.

## v3.0.26 (2026-02-06)

- Se añadió la automatización del combate de Aemeath.
- Se mejoró la automatización del combate de Chisa.
- Se añadió el ajuste automático de la ventana a 16:9.

## v3.0.25 (2026-01-30)

- Se eliminó el soporte de juego en la nube en versiones antiguas de Windows.

## v3.0.24 (2026-01-30)

- Se eliminó el ajuste automático de la ventana a 16:9.

## v3.0.23 (2026-01-29)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.0.22 (2026-01-29)

- Se mejoró el soporte de juego en la nube.
- Se corrigieron problemas con la visualización correcta de la ventana del lanzador.

## v3.0.21 (2026-01-21)

- Se mejoró la espera del reinicio del juego tras actualizarlo.

## v3.0.20 (2026-01-20)

- Se corrigieron problemas con la detención de tareas durante el combate.

## v3.0.19 (2026-01-20)

- Se mejoró la detección del estado de combate.
- Se mejoró el manejo de la tecla de interacción en combate.
- Se mejoró el farmeo de Nidos de Pesadilla.
- Se mejoró la automatización del combate de Sanhua, Zani.
- Se mejoró el momento de Liberación de Resonancia.

## v3.0.18 (2026-01-16)

- Se mejoró el cambio de personaje tras el combate para recoger Ecos.

## v3.0.17 (2026-01-16)

- Se mejoró la automatización del combate de Mornye.

## v3.0.16 (2026-01-15)

- Se añadió la automatización del combate de Mornye.

## v3.0.15 (2026-01-13)

- Se mejoró el cambio de personaje tras el combate para recoger Ecos.

## v3.0.14 (2026-01-11)

- Se actualizaron las instrucciones de juego en la nube.

## v3.0.13 (2026-01-10)

- Se añadió el farmeo del jefe Hyvatia.
- Se mejoró el reconocimiento y gasto de energía.

## v3.0.12 (2026-01-09)

- Se mejoró la automatización del combate de Lupa.

## v3.0.11 (2026-01-08)

- Se mejoró el manejo de ventanas con varios monitores.
- Se mejoró el reinicio automático del juego tras actualizarlo.

## v3.0.10 (2026-01-07)

- Se añadió el reinicio automático del juego tras actualizarlo.

## v3.0.9 (2026-01-07)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.0.8 (2026-01-01)

- Se mejoró el manejo de la tecla de interacción en combate.
- Se mejoró la ejecución de tareas diarias.

## v3.0.7 (2025-12-29)

- Se mejoró el manejo de la tecla de interacción en combate.
- Se añadió 15 repeticiones del Desafío de Forja.

## v3.0.6 (2025-12-29)

- Se actualizó ejecutar Nidos de Pesadilla antes de gastar la energía diaria.

## v3.0.5 (2025-12-28)

- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.0.4 (2025-12-28)

- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.0.3 (2025-12-28)

- Se corrigieron problemas con el farmeo de Nidos de Pesadilla.

## v3.0.2 (2025-12-27)

- Versión de mantenimiento; no se registraron cambios adicionales visibles para el usuario.

## v3.0.1 (2025-12-27)

- Se mejoró el farmeo de Nidos de Pesadilla.
- Se mejoró el farmeo de asentamientos de Pesadilla.

## v3.0.0 (2025-12-27)

- Se actualizaron los Nidos y asentamientos de Pesadilla en el grupo de tareas diarias.
- Se mejoró el farmeo de Nidos de Pesadilla.
- Se mejoró el farmeo de asentamientos de Pesadilla.
