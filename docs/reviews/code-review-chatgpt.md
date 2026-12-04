# Code Review — `direnv-main.zip`

**Fecha:** 2026-12-04  
**Snapshot revisado:** `a754b4127a4ab9f79f8c61b768085e6141f1e406` (identificador incluido en el ZIP)  
**Alcance:** refactorización arquitectónica y preparación para un futuro runtime POSIX. La ausencia de una implementación POSIX no se considera un defecto: está expresamente diferida.

## Resumen ejecutivo

La estructura modular es una buena base y no encontré una regresión funcional evidente en las pruebas de aceptación ejecutadas. La separación en `core/`, `commands/`, `runtime/` y `shells/` es coherente con el crecimiento del proyecto.

Sin embargo, hay una diferencia importante entre la arquitectura documentada y la implementada: **el protocolo `Runtime` está declarado, pero el flujo de ejecución sigue instanciando `BashRuntime` directamente desde `RC.load()`**. Por eso el runtime todavía no es un backend intercambiable en la práctica. Antes de implementar POSIX, conviene cerrar esa frontera y decidir qué responsabilidades son del core y cuáles pertenecen al evaluador.

### Comparación con el ZIP anterior de `next`

Comparé este archivo con el ZIP de `next` compartido anteriormente. Ambos contienen los mismos **147 archivos**, con las mismas rutas, contenidos SHA-256 y metadatos de permisos. No encontré diferencias en el árbol de archivos; cambia el identificador del snapshot del ZIP (`a754b41...` frente a `7772925...`).

Por lo tanto, esta versión no introduce cambios de código respecto del snapshot de `next` ya revisado. Los hallazgos arquitectónicos que siguen son los mismos, ahora verificados sobre `direnv-main.zip`.

## Hallazgos

### 1. El contrato `Runtime` no está conectado al flujo de ejecución

**Severidad: alta — resolver antes de empezar el runtime POSIX**

**Referencias:**

- `lib/direnv/runtime/interface.py:13-22`
- `lib/direnv/core/authorization.py:81-91`
- `lib/direnv/core/configuration.py:174-176`
- `lib/direnv/runtime/bash.py:175-255`
- `docs/adr/0003-incremental-modularization.md:10-12`

`Runtime` define un `Protocol`, pero no encontré un consumidor que reciba o seleccione una implementación. El recorrido efectivo sigue siendo:

```text
Config.env_from_rc()
       |
       v
    RC.load()
       |
       v
  BashRuntime()
       |
       v
    bash
```

La llamada directa está en `RC.load()`:

```python
from direnv.runtime.bash import BashRuntime
return BashRuntime().load(self, previous_env)
```

Esto contradice parcialmente la descripción de `ADR-0003`, que afirma que el core llega al evaluador a través del contrato de runtime. El protocolo existe, pero hoy es declarativo: no gobierna el despacho.

Además, `BashRuntime.load()` no se limita a ejecutar `.envrc`. También:

- consulta `rc.allowed()` y decide qué hacer ante `NOT_ALLOWED` y `DENIED`;
- prepara `DIRENV_WATCHES`;
- evalúa el script con Bash;
- interpreta la salida y obtiene el entorno resultante;
- registra `DIRENV_DIR` y `DIRENV_FILE`;
- calcula y serializa `DIRENV_DIFF`.

Parte de esas operaciones son estado y política comunes a cualquier runtime, no particularidades de Bash.

**Impacto:** al añadir POSIX habría que volver a modificar `RC.load()` y posiblemente duplicar en el nuevo runtime lógica de autorización, contexto y diff. También sería fácil que Bash y POSIX diverjan en el tratamiento de denegaciones, errores o cargas parciales.

**Recomendación:**

1. Hacer que el core seleccione o reciba una instancia que satisfaga `Runtime`; no instanciar `BashRuntime` desde `RC`.
2. Separar la política común —autorización, contexto, watches y diff— de la operación específica de evaluar un archivo.
3. Mantener en cada runtime únicamente lo que depende del intérprete: comando de invocación, biblioteca correspondiente, evaluación y captura del entorno.
4. Reemplazar `rc: Any` por un tipo concreto de solicitud/contexto y, si ayuda a clarificar el contrato, un resultado tipado. No hace falta una jerarquía extensa: un par de estructuras pequeñas es suficiente.
5. Añadir tests del despacho que demuestren que un runtime falso/mock puede ser inyectado sin invocar Bash.

No hace falta implementar todavía selección por configuración ni el runtime POSIX completo. El objetivo inmediato es que el seam declarado sea real y comprobable.

### 2. `bash_escape()` está ubicado en el módulo del runtime, pero lo consumen las capas de shell y comandos

**Severidad: media — resolver como parte del ajuste de fronteras**

**Referencias:**

- `lib/direnv/runtime/bash.py:74-172`
- `lib/direnv/shells/bash.py:5, 33-43`
- `lib/direnv/commands/allow.py:8`
- `lib/direnv/commands/edit.py:16`
- `lib/direnv/commands/hook.py:5`
- `lib/direnv/main.py:77`

`bash_escape()` es una rutina de quoting/serialización de sintaxis Bash. No es, conceptualmente, parte de la evaluación del `.envrc`; también se usa para generar exportaciones y fragmentos de comandos destinados al shell Bash.

En consecuencia, el adaptador `BashShell` y varios comandos dependen de `runtime.bash`. Esto mezcla dos conceptos distintos:

- el runtime que evalúa el `.envrc`;
- el código que genera sintaxis para una integración o salida Bash.

**Impacto:** una selección de runtime POSIX no debería obligar a importar el backend de evaluación Bash para disponer de una función de quoting de la integración Bash. La dependencia hace menos clara la separación entre runtime y shell interactivo.

**Recomendación:** mover `bash_escape()` a un módulo neutral respecto de la evaluación, por ejemplo `shells/bash_quoting.py` o `shells/bash_syntax.py`. El runtime Bash, `BashShell` y los comandos que emiten sintaxis Bash podrían importarlo desde allí. Mantener `stdlib_text()` y la evaluación en `runtime.bash`.

No recomiendo moverlo a una abstracción genérica de quoting para todos los shells: las reglas no son intercambiables y la función es específicamente Bash.

### 3. Quedaron definiciones del parser dotenv sin uso en `main.py`

**Severidad: baja — limpieza**

**Referencias:**

- `lib/direnv/main.py:164-193`
- `lib/direnv/commands/dotenv_parser.py:8-40`

`main.py` conserva `_LINE_PATTERN` y `_LINE_RE`, pero el parser ya fue extraído a `commands/dotenv_parser.py`. La búsqueda de referencias muestra que esas dos definiciones de `main.py` no se utilizan.

**Impacto:** código duplicado y una falsa impresión de que el parser continúa implementado en el entry point.

**Recomendación:** eliminar el bloque residual de `main.py` y conservar una única fuente de verdad en `dotenv_parser.py`.

## Observaciones no bloqueantes

### CI de desarrollo

`.github/workflows/release.yml:6-12` solo se activa ante tags `v*` o ejecución manual. El workflow valida el release, pero no hay en el ZIP un workflow separado que ejecute tests en pushes o pull requests.

Si GitHub Actions es parte del flujo de colaboración del repositorio, recomendaría añadir un workflow de CI que ejecute como mínimo:

- `python -m compileall -q lib tests`;
- `python -m unittest discover tests`;
- `tools/run-upstream-tests.sh`;
- comprobación de formato/lint con Ruff.

Esto es una mejora del proceso de integración, no un defecto de la refactorización en sí.

### Trazabilidad de benchmarks

`docs/planning/benchmark-main-vs-next.md` identifica los commits usados para las mediciones (`main` `3a879fd`, `next` `26c94e6` y `af6354e`). El snapshot de este ZIP tiene otro identificador. Como el contenido de este ZIP coincide con el ZIP de `next` anterior, no hay evidencia de que las cifras sean incorrectas; aun así, conviene que el documento de benchmarks identifique también el tree hash o el snapshot exacto al que corresponden las mediciones.

## Aspectos que considero bien resueltos

- **Modularización por responsabilidad:** `core/`, `commands/`, `runtime/` y `shells/` son divisiones comprensibles; no veo la necesidad de añadir más niveles de paquetes ahora.
- **Core mayormente independiente de sintaxis de shell:** los módulos de `core` no contienen generación de comandos Bash. El problema señalado en el hallazgo 1 es el acoplamiento de selección y política al backend, no una contaminación general del core con sintaxis.
- **Imports diferidos:** el entry point, los comandos y el registro de shells evitan importar todo al ejecutar operaciones simples como `version`.
- **Launcher y layout de instalación:** se conserva el shebang absoluto `/usr/bin/python3` y el layout `/usr/bin/direnv` + `/usr/lib/direnv/`, importante para el comportamiento de MSYS2 descrito en el proyecto.
- **Dependencias de runtime:** `pyproject.toml` declara herramientas de desarrollo; el código de ejecución sigue utilizando la biblioteca estándar de Python.
- **Refactor separado de POSIX:** diferir el runtime POSIX fue una decisión acertada para poder validar primero el cambio estructural.

## Validaciones realizadas

| Validación | Resultado |
|---|---|
| Comparación con ZIP anterior de `next` | Mismos 147 archivos, contenidos y permisos |
| `python -m compileall -q lib tests` | Correcto |
| Importación de módulos del paquete | 41 módulos importados correctamente |
| Tests de caracterización (`test_core_characterization.py`) | 7/7 correctos |
| Acceptance upstream (`tools/run-upstream-tests.sh`) | Suites `stdlib` y `bash` correctas |
| Suite de proyecto (`test_direnv.py`, ejecución verbose) | 68 tests, 1 omitido, resultado `OK` en el log de unittest |
| Generación del tarball (`tools/make-dist.sh`) | Correcta |
| SHA-256 del tarball frente a ambos PKGBUILDs | Coincide: `61bd3524127b7ab03e2380f1bbc12a66b923006ea5a262c5639d1085e5f0507b` |
| Ruff | No ejecutado: Ruff no está instalado en el entorno |

**Nota sobre la suite de proyecto:** el log verbose alcanzó el resumen `Ran 68 tests ... OK (skipped=1)`, pero el proceso de ejecución no devolvió el control limpiamente al wrapper del contenedor dentro del límite disponible. Por eso consigno el resultado que produjo `unittest`, sin afirmar que pude verificar el código de salida del proceso externo. El test omitido corresponde a la integración real con Xonsh, que no está instalado en este entorno.

## Orden recomendado de trabajo

No haría otra refactorización general. La estructura es suficientemente buena. El siguiente paso debería ser acotado:

1. Conectar el contrato `Runtime` al flujo real y añadir un test de inyección.
2. Decidir y separar qué responsabilidad común queda en el core frente a la evaluación específica del runtime.
3. Desacoplar `bash_escape()` del módulo `runtime.bash`.
4. Eliminar el parser dotenv residual de `main.py`.
5. Recién entonces diseñar la selección explícita del runtime y la identidad de autorización para `bash`/`posix`.
6. Implementar POSIX como un segundo backend sin alterar el comportamiento tradicional.

## Conclusión

La refactorización es una base adecuada y las validaciones disponibles respaldan que el comportamiento Bash se mantiene en los escenarios principales. No veo motivos para revertir la modularización.

El único punto que trataría como bloqueante para empezar el backend POSIX es el primero: **hacer que `Runtime` sea una abstracción utilizada por el core y no solamente un `Protocol` declarado en el código**. Resolverlo ahora evita que la incorporación de Dash/Ash obligue a reabrir la arquitectura central y ayuda a mantener iguales las políticas de autorización y gestión de entorno en ambos runtimes.
