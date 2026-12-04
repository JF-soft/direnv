# Plan de implementación: runtime POSIX para direnv

**Estado:** propuesta de diseño\
**Alcance:** incorporar un runtime POSIX alternativo sin modificar ni
degradar el runtime tradicional basado en Bash.

## 1. Objetivo

Añadir a direnv un modo de ejecución basado en el estándar POSIX `sh`,
capaz de evaluar archivos `.envrc` escritos en shell POSIX y ofrecer una
biblioteca de funciones equivalente ---en la medida razonable--- a las
funciones de `stdlib.sh` que forman parte del contrato de direnv.

El modo POSIX debe poder ejecutarse con intérpretes como **Dash** y
**BusyBox Ash**, y no debe depender de Bash para evaluar el `.envrc` ni
para implementar su biblioteca estándar.

La motivación principal es la **portabilidad y la existencia de un
contrato de shell más pequeño y estandarizado**. La reducción del tiempo
de arranque y del consumo de recursos es un beneficio potencial que
deberá medirse, no una premisa de diseño.

## 2. Principios y decisiones de arquitectura

1.  **Compatibilidad tradicional intacta.** El modo Bash sigue siendo el
    modo predeterminado y conserva el `stdlib.sh` upstream y su
    semántica.
2.  **Modo POSIX explícito.** El runtime no se selecciona
    silenciosamente según el intérprete instalado. El usuario elige el
    modo POSIX mediante configuración o una opción explícita.
3.  **Core compartido.** Autorización, hashes, watches, estado, cálculo
    de diferencias de entorno y generación de exportaciones permanecen
    en Python y son independientes del shell.
4.  **Runtime intercambiable.** La evaluación del `.envrc` se delega a
    un adaptador de runtime. El core no debe conocer detalles de Bash,
    Dash o Ash.
5.  **Bibliotecas separadas, contrato común.** `stdlib.sh` y la futura
    biblioteca POSIX no tienen que compartir código. Deben implementar
    un conjunto documentado de comportamientos equivalentes.
6.  **POSIX real, no Bash restringido.** La biblioteca POSIX debe
    utilizar sintaxis y comportamiento especificados por POSIX. No se
    aceptarán extensiones de Dash o Ash como dependencias del contrato.
7.  **Sin cambios de comportamiento implícitos.** Activar el modo POSIX
    debe ser una decisión visible y persistente, incluida en el contexto
    de autorización.
8.  **Portabilidad por capas.** La conformidad del lenguaje shell no
    garantiza que las utilidades externas (`readlink`, `realpath`,
    `stat`, `find`, etc.) tengan opciones idénticas entre sistemas.
    Estas dependencias se deben identificar y tratar por separado.

## 3. Fuera de alcance

La primera implementación no debería:

-   Reemplazar Bash como runtime tradicional.
-   Interpretar `.envrc` Bash desde Python.
-   Implementar un parser o intérprete de shell propio.
-   Garantizar compatibilidad de scripts Bash existentes con el modo
    POSIX.
-   Reescribir todo `stdlib.sh` en Python.
-   Introducir un sistema declarativo de configuración o un gestor
    genérico de entornos.
-   Añadir funcionalidades nuevas que no sean necesarias para establecer
    el contrato POSIX.
-   Optimizar prematuramente mediante un proceso shell persistente.

## 4. Arquitectura propuesta

``` text
                    CLI / integración con shell
                               |
                               v
                     Core Python compartido
             +-----------------------------------+
             | configuración y selección runtime |
             | autorización / hashes             |
             | watches / estado                  |
             | evaluación y diff de entorno      |
             | exportación para shell interactivo |
             +-----------------------------------+
                               |
                      Runtime interface
                         /           \
                        v             v
                 Bash runtime    POSIX runtime
                      |                |
                 bash +           sh compatible
                 stdlib.sh        + posix-stdlib.sh
                      |                |
                      +-------+--------+
                              |
                         .envrc
```

### 4.1 Responsabilidades del core

El core Python debe encargarse de:

-   Resolver la configuración efectiva y el runtime seleccionado.
-   Resolver el `.envrc` aplicable y sus dependencias.
-   Aplicar el modelo de autorización existente.
-   Calcular y verificar hashes.
-   Gestionar watches y estado.
-   Preparar el entorno inicial de evaluación.
-   Invocar el runtime seleccionado.
-   Recuperar el entorno resultante y calcular el diff.
-   Producir la salida que consume la integración del shell interactivo.
-   Gestionar errores, códigos de salida y diagnóstico.

El core no debe implementar quoting específico de un shell ni generar
directamente fragmentos Bash cuando la salida solicitada corresponde a
Fish, Xonsh, PowerShell u otro shell interactivo.

### 4.2 Interfaz del runtime

Definir un contrato interno pequeño para los runtimes. Como mínimo debe
especificar:

-   Identificador y versión del runtime.
-   Ejecutable y argumentos de invocación.
-   Forma de cargar la biblioteca estándar correspondiente.
-   Variables de entorno y datos de entrada que recibe.
-   Cómo se ejecuta el `.envrc`.
-   Cómo se captura el entorno final.
-   Cómo se comunican errores y diagnósticos.
-   Código de salida y tratamiento de fallos.
-   Directorio de trabajo y comportamiento ante cambios de directorio.

Evitar abstraer características que no se necesiten todavía. La interfaz
debe reflejar el flujo real de evaluación y permitir añadir otro
intérprete POSIX sin modificar el core.

### 4.3 Selección del runtime

Propuesta inicial:

-   `bash`: runtime tradicional, predeterminado.
-   `posix`: runtime POSIX, experimental al principio.

La selección debe tener una única fuente de verdad y ser visible en los
diagnósticos. Debe definirse si se configura globalmente, por proyecto o
por invocación; no conviene introducir varios mecanismos redundantes en
la primera versión.

**Importante:** el runtime efectivo debe formar parte de la identidad
del contexto autorizado. Un `.envrc` autorizado bajo Bash no debe
considerarse automáticamente autorizado bajo POSIX, ni viceversa. El
hash o metadata de autorización debe distinguir al menos el runtime y la
versión de la biblioteca que afectan a la evaluación.

## 5. Especificación funcional de la biblioteca POSIX

Antes de portar funciones, elaborar un inventario de `stdlib.sh`
upstream. Cada función debe clasificarse en una matriz:

  -----------------------------------------------------------------------
  Categoría               Significado             Tratamiento
  ----------------------- ----------------------- -----------------------
  POSIX directo           Ya utiliza              Reutilizar con cambios
                          construcciones POSIX    mínimos y pruebas

  Adaptable               Su objetivo puede       Reescribir la
                          expresarse en POSIX,    implementación
                          pero usa extensiones    
                          Bash                    

  Bash específico         Su semántica depende de Definir alternativa,
                          Bash o de sus           limitación documentada
                          extensiones             o exclusión
  -----------------------------------------------------------------------

Para cada función registrar:

-   Nombre y propósito.
-   Dependencias de otras funciones.
-   Características Bash utilizadas.
-   Dependencias de utilidades externas.
-   Comportamiento observable que debe conservarse.
-   Casos límite.
-   Estado de implementación.
-   Tests asociados.

### 5.1 Características Bash que requieren atención

El análisis preliminar identificó estas áreas como posibles puntos de
trabajo:

  -----------------------------------------------------------------------
  Característica Bash     Problema al portar      Posible estrategia
                                                  POSIX
  ----------------------- ----------------------- -----------------------
  `[[ ... ]]`             Condicionales y         `[ ... ]`, `case` y
                          patrones no POSIX       lógica explícita

  `source`                No es el nombre POSIX   Usar `.`

  `local`                 No está estandarizado   Rediseñar el uso de
                          por POSIX               variables; evitar
                                                  depender de extensiones

  Arrays indexados        No existen en POSIX     Manipular listas con
                          `sh`                    parámetros, `IFS` y
                                                  bucles, cuidando
                                                  espacios y valores
                                                  vacíos

  `${!var}`               Expansión indirecta     Rediseñar la interfaz o
                          Bash                    usar una operación
                                                  explícita

  `=~` / `BASH_REMATCH`   Regex Bash              `case` para patrones
                                                  simples; herramienta
                                                  externa solo si es
                                                  necesario

  `shopt`, `nullglob`,    Opciones y patrones     Evitar depender de
  `extglob`               Bash                    expansión de glob no
                                                  portable; tratar los
                                                  patrones explícitamente

  `<<<`                   Here-string             Here-document, pipe o
                                                  redirección temporal
                                                  según el caso

  `read -a`               Arrays en `read`        `read` POSIX y parsing
                                                  explícito

  `(( ... ))`             Sintaxis aritmética no  Expansión aritmética
                          POSIX                   `$((...))` cuando
                                                  alcance

  `printf %q`             No es formato POSIX     Evitar serializar
                                                  comandos para `eval`;
                                                  preferir datos
                                                  estructurados y
                                                  protocolos delimitados

  `&>`                    Redirección Bash        `>archivo 2>&1`
  -----------------------------------------------------------------------

No asumir que todas estas características son imprescindibles para cada
función. El inventario real debe confirmar dónde aparecen y si se pueden
eliminar localmente.

### 5.2 Prioridad especial: quoting y `eval`

El uso de `printf %q` junto con `eval` merece tratamiento específico. No
se debe reemplazar por concatenación de strings ni por quoting
improvisado.

Preferencias:

1.  Evitar `eval` cuando el diseño pueda transportar datos sin
    reconstruir código.
2.  Mantener separados los datos y el código ejecutable.
3.  Usar argumentos posicionales y mecanismos POSIX de quoting solo
    donde su semántica esté bien definida.
4.  Añadir tests con espacios, comillas, barras invertidas, saltos de
    línea, cadenas vacías y caracteres especiales.
5.  Documentar cualquier limitación inevitable.

## 6. Contrato de compatibilidad

El modo POSIX debe definir explícitamente qué significa ser compatible.

Se propone un **contrato funcional común** para las operaciones de
biblioteca que tengan sentido en ambos runtimes. No es necesario que las
implementaciones internas sean idénticas; sí debe ser equivalente el
resultado observable para los casos incluidos en el contrato.

El contrato debe cubrir, según corresponda:

-   Modificación y eliminación de variables de entorno.
-   Adición y eliminación de entradas de `PATH`.
-   Carga de otros archivos de entorno.
-   Carga de archivos dotenv.
-   Layouts de entornos de desarrollo soportados.
-   Descubrimiento de `.envrc` y comportamiento al salir de un proyecto.
-   Manejo de errores y propagación de códigos de salida.
-   Watches y dependencias de archivos.
-   Autorización y reautorización.

No prometer compatibilidad con extensiones Bash arbitrarias (`direnvrc`,
plugins o `.envrc` existentes). El modo POSIX acepta scripts POSIX y
extensiones escritas para la biblioteca POSIX.

Debe existir documentación clara sobre:

-   Diferencias entre ambos runtimes.
-   Cómo seleccionar el modo.
-   Cómo comprobar qué runtime está activo.
-   Qué funciones están disponibles.
-   Cómo migrar un `.envrc` Bash a POSIX cuando sea posible.
-   Qué construcciones no están soportadas.

## 7. Plan de trabajo por fases

### Fase 0 --- Estabilizar la base y modularizar el core

**Objetivo:** reducir el acoplamiento antes de añadir un segundo
runtime.

Tareas:

-   Revisar el estado actual del módulo principal y sus
    responsabilidades.
-   Separar incrementalmente core, runtimes, integraciones de shell y
    comandos.
-   Mantener las interfaces públicas y el comportamiento actual.
-   Añadir o consolidar tests de regresión antes de mover código.
-   Establecer benchmarks reproducibles del runtime Bash actual.
-   Evitar refactors masivos combinados con cambios funcionales.

**Criterio de salida:** el runtime Bash sigue pasando la suite existente
y el core puede invocar una implementación de runtime a través de una
interfaz definida.

### Fase 1 --- Inventario de `stdlib.sh` y especificación

**Objetivo:** conocer el alcance real del port.

Tareas:

-   Fijar la versión upstream de `stdlib.sh` que se tomará como
    referencia.
-   Enumerar funciones y dependencias entre ellas.
-   Clasificar cada uso de Bash como POSIX directo, adaptable o Bash
    específico.
-   Identificar dependencias de GNU/BSD y otras utilidades externas.
-   Definir el contrato funcional común.
-   Identificar qué funciones quedan fuera del primer alcance.
-   Crear tests de comportamiento a partir de la implementación Bash
    actual.

**Criterio de salida:** matriz de portabilidad revisada y contrato
funcional aprobado antes de implementar la biblioteca alternativa.

### Fase 2 --- Contrato del runtime y selección explícita

**Objetivo:** incorporar el segundo runtime sin cambiar el
comportamiento predeterminado.

Tareas:

-   Definir la interfaz mínima de runtime.
-   Adaptar el runtime Bash actual a esa interfaz, sin cambiar su
    semántica.
-   Implementar selección explícita `bash` / `posix`.
-   Incorporar runtime y versión de biblioteca a la identidad de
    autorización.
-   Definir errores claros cuando el intérprete requerido no esté
    instalado.
-   Añadir tests de selección, fallback prohibido y autorización
    cruzada.

**Criterio de salida:** Bash continúa siendo el default y el core puede
seleccionar un runtime POSIX todavía mínimo, sin selección automática ni
ambigua.

### Fase 3 --- Implementación inicial de `posix-stdlib.sh`

**Objetivo:** implementar un subconjunto útil y probado de la
biblioteca.

Orden sugerido:

1.  Funciones auxiliares y manejo de errores.
2.  Operaciones básicas de entorno (`export`, `unset` y helpers).
3.  Manipulación de `PATH`.
4.  Carga de archivos de entorno.
5.  Funciones de dotenv.
6.  Layouts de uso frecuente que puedan implementarse de forma portable.
7.  Watches y otras operaciones según el contrato y el diseño del core.

La lista definitiva debe salir de la matriz de portabilidad y del uso
real, no de una traducción mecánica línea por línea.

**Criterio de salida:** subconjunto documentado de funciones disponible
en Dash y cubierto por tests funcionales.

### Fase 4 --- Integración y pruebas con Dash y BusyBox Ash

**Objetivo:** demostrar que el modo no está accidentalmente acoplado a
un shell concreto.

Tareas:

-   Ejecutar la suite POSIX con Dash.
-   Ejecutar la misma suite con BusyBox Ash.
-   Añadir tests para variables vacías, espacios, globbing, subshells,
    errores y códigos de salida.
-   Verificar preservación de cambios de entorno y comportamiento de
    `PATH`.
-   Verificar que la biblioteca no usa extensiones de Dash/Ash.
-   Probar ausencia del intérprete y mensajes de error.
-   Probar autorización, cambio de runtime y modificación de `.envrc`.

**Criterio de salida:** el subconjunto declarado funciona en ambos
intérpretes sin depender de extensiones particulares.

### Fase 5 --- Portabilidad entre sistemas

**Objetivo:** comprobar la portabilidad real, más allá de la sintaxis
POSIX.

Matriz mínima sugerida:

  -----------------------------------------------------------------------
  Plataforma              Runtime tradicional     Runtime POSIX
  ----------------------- ----------------------- -----------------------
  Linux                   Bash                    Dash y BusyBox Ash

  macOS                   Bash disponible en el   `/bin/sh` y, si
                          entorno de prueba       procede, Dash

  BSD                     Bash                    `/bin/sh` del sistema

  Windows/MSYS2           Bash                    Dash o Ash disponible
                                                  en el entorno
  -----------------------------------------------------------------------

Tareas:

-   Separar problemas del lenguaje shell de diferencias en utilidades
    externas.
-   Evitar opciones GNU no disponibles en BSD/macOS, o encapsularlas.
-   Probar rutas con espacios, symlinks, diferencias de mayúsculas y
    minúsculas y directorios montados.
-   Documentar dependencias externas y requisitos por plataforma.

**Criterio de salida:** matriz de plataformas ejecutada y limitaciones
documentadas; no declarar portabilidad de una plataforma que no haya
sido probada.

### Fase 6 --- Rendimiento y decisión de estabilización

**Objetivo:** medir el beneficio real y decidir si el modo puede dejar
de ser experimental.

Medir por separado:

-   Arranque del intérprete sin configuración.
-   Carga de la biblioteca estándar.
-   Evaluación de un `.envrc` mínimo.
-   Evaluación de un `.envrc` representativo.
-   Cambio entre proyectos.
-   Salida de un proyecto y restauración del entorno.
-   Overhead total percibido desde cada shell interactivo.

Comparar Bash y POSIX en las mismas condiciones y plataformas. No
optimizar solo el tiempo de arranque del intérprete si el coste
dominante está en procesos externos o en la integración con el shell
interactivo.

**Criterio de salida:** resultados reproducibles, limitaciones conocidas
y decisión explícita sobre mantenerlo experimental, estabilizarlo o
descartar partes que no aporten suficiente valor.

## 8. Estrategia de testing

Mantener suites separadas para que las diferencias entre runtimes sean
visibles.

``` text
tests/
  unit/
    core/
    runtime/
  integration/
    bash/
    posix/
  acceptance/
    upstream/
    posix/
  portability/
    dash/
    busybox-ash/
    linux/
    macos/
    bsd/
    msys2/
```

### 8.1 Suites

-   **Core:** autorización, hashes, watches, estado y diff de entorno.
    Independiente del shell.
-   **Bash:** regresión del comportamiento tradicional y aceptación
    upstream.
-   **POSIX:** contrato de la biblioteca POSIX.
-   **Cross-runtime:** casos equivalentes que deben producir el mismo
    resultado observable.
-   **Portabilidad:** diferencias de intérprete, sistema operativo y
    utilidades externas.

### 8.2 Casos límite obligatorios

-   Variables no definidas frente a variables definidas como cadena
    vacía.
-   Valores con espacios, tabs, comillas y barras invertidas.
-   Entradas de `PATH` vacías, duplicadas o con espacios.
-   Directorios y archivos con espacios en el nombre.
-   Globs sin coincidencias y con múltiples coincidencias.
-   Fallos al cargar archivos secundarios.
-   Cambios de directorio durante la evaluación.
-   Errores parciales y códigos de salida.
-   `.envrc` modificado después de autorizar.
-   Cambio de runtime después de autorizar.
-   Diferencias entre entorno heredado y entorno final.

## 9. Riesgos y mitigaciones

  -----------------------------------------------------------------------
  Riesgo                  Impacto                 Mitigación
  ----------------------- ----------------------- -----------------------
  Portar mecánicamente    Errores sutiles de      Especificar
  Bash a POSIX            quoting y expansión     comportamiento y probar
                                                  resultados

  `eval` y serialización  Corrupción de           Eliminar `eval` donde
  insegura                argumentos o ejecución  sea posible y probar
                          inesperada              casos adversos

  Diferencias entre Dash  Portabilidad aparente   Ejecutar la misma suite
  y Ash                   pero incompleta         en ambos

  Dependencia de          Fallos en macOS/BSD     Inventario y
  utilidades GNU                                  abstracción de
                                                  utilidades no portables

  Divergencia entre       Comportamiento distinto Contrato común y tests
  bibliotecas             entre runtimes          cross-runtime

  Autorización no         Reutilización           Incluir runtime y
  vinculada al runtime    incorrecta de           versión de biblioteca
                          autorizaciones          en el contexto
                                                  autorizado

  Aumento excesivo del    Retraso y complejidad   Subconjunto inicial,
  alcance                 de mantenimiento        fases y criterios de
                                                  salida

  Optimización prematura  Complejidad sin         Benchmarks antes de
                          beneficio demostrado    optimizar
  -----------------------------------------------------------------------

## 10. Decisiones pendientes

Estas decisiones deben resolverse antes de estabilizar la interfaz
pública:

1.  ¿La selección POSIX será global, por proyecto o ambas? Para el
    prototipo, preferir un único mecanismo explícito.
2.  ¿Qué intérprete se usa por defecto dentro del modo POSIX?
    Recomendación inicial: permitir configurar la ruta y usar Dash en
    plataformas donde esté disponible; no asumir que existe en todos los
    sistemas.
3.  ¿Se admite cualquier `sh` POSIX o se certifican inicialmente Dash y
    Ash? Recomendación: contrato POSIX, certificación inicial con Dash y
    Ash.
4.  ¿Qué funciones de `stdlib.sh` forman el subconjunto mínimo de
    primera versión?
5.  ¿Cómo se versiona la biblioteca POSIX y cómo afecta a la
    autorización?
6.  ¿Qué dependencias externas se consideran aceptables y cómo se
    detectan?
7.  ¿Qué nivel de compatibilidad se exige para `direnvrc` y bibliotecas
    de usuario en modo POSIX?

## 11. Orden recomendado

No empezar escribiendo `posix-stdlib.sh` inmediatamente. El orden con
menor riesgo es:

1.  Estabilizar y modularizar el core sin cambiar comportamiento.
2.  Inventariar `stdlib.sh` y definir el contrato funcional.
3.  Definir la interfaz del runtime y adaptar el runtime Bash.
4.  Añadir selección explícita y autorización vinculada al runtime.
5.  Implementar un subconjunto POSIX pequeño.
6.  Probarlo en Dash y Ash.
7.  Ampliar funciones según necesidad y resultados.
8.  Validar portabilidad y rendimiento antes de declararlo estable.

## 12. Definición de éxito

La implementación se considera exitosa cuando:

-   El runtime Bash conserva su compatibilidad y comportamiento.
-   El modo POSIX evalúa `.envrc` POSIX sin invocar Bash.
-   El core Python es compartido y no contiene lógica específica de un
    intérprete.
-   La biblioteca POSIX implementa un subconjunto funcional documentado.
-   Ese subconjunto pasa las mismas pruebas en Dash y BusyBox Ash.
-   El runtime elegido forma parte del contexto de autorización.
-   Las dependencias de utilidades externas y las limitaciones por
    plataforma están documentadas.
-   Los benchmarks permiten evaluar el beneficio de rendimiento sin
    asumirlo de antemano.

------------------------------------------------------------------------

**Regla de diseño central:** el modo POSIX debe ser un segundo backend
de evaluación con un contrato explícito, no una sustitución encubierta
del runtime Bash ni una traducción línea por línea de `stdlib.sh`.
