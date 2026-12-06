# Revisión de `direnv-next`

Fecha: 2026-12-05
Alcance: contenido de `next.zip` (clon de direnv en Python, rama `next`, 247 archivos).

## 1. Resumen

La versión `next` está sólida. Los tests del proyecto pasan y la suite upstream `stdlib` también. Hay dos puntos a corregir (uno de seguridad en un camino poco frecuente y uno funcional en `fetchurl`) y tres aclaraciones de paridad con upstream.

| Verificación | Resultado |
| --- | --- |
| `python3 -m unittest discover tests` | 95 tests OK, 1 skip |
| `tools/run-upstream-tests.sh` → `stdlib` | Pasa |
| `tools/run-upstream-tests.sh` → `bash` | Aborta en `uv-layout` (causa del entorno, ver 4.1) |
| fish, zsh, tcsh, elvish, pwsh, murex, xonsh | No ejecutados (no instalados) |
| MSYS2 | No ejecutado |

Entorno de la revisión: Linux, Python 3.12.3, bash disponible, `uv` instalado.

## 2. A corregir

### 2.1 Fallback de `stdlib_file` escribe en `/tmp` con nombre predecible

- **Archivo:** `lib/direnv/runtime/stdlib.py`, función `stdlib_file`.
- **Problema:** si `cache_dir` falla con `OSError`, el fallback escribe `"$TMPDIR|/tmp"/direnv-<archivo>-<pid>` con `open(path, "w")`. El nombre es predecible, el directorio es world-writable y bash hace `source` de ese archivo después.
- **Impacto:** en un Linux multiusuario, otro usuario local puede pre-crear el archivo (propio o como symlink) y modificarlo entre la escritura y el `source`, ejecutando código con los permisos de quien corre direnv. Solo se llega ahí con el cache inutilizable, por eso la severidad es media-baja, pero el vector es real.
- **Sugerencia:** crear el archivo con exclusividad y sin seguir symlinks. El costo de importar `tempfile` no importa en este camino raro.

```python
    except OSError:
        import tempfile

        fd, path = tempfile.mkstemp(prefix=f"direnv-{filename}-", dir=os.environ.get("TMPDIR") or "/tmp")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return path, True
```

Aplica igual a los archivos del canal de evaluación (`runtime/channel.py`) si algún día `cache_dir` pasa a ser compartido, pero hoy viven en `~/.cache/direnv`, que es del usuario.

### 2.2 `fetchurl`: algoritmos SRI aceptados pero no soportados

- **Archivo:** `lib/direnv/commands/fetchurl.py`.
- **Problema:** `parse_sri` acepta `sha256`, `sha384` y `sha512`, pero el hash calculado es siempre sha256 (`calculated = "sha256-" + ...`) y el CAS se nombra con `hasher.hexdigest()` de sha256.
  - Con un `integrity` `sha512-…` el comando descarga todo y termina en `hash mismatch`.
  - El lookup en caché (`cas_dir/<digest.hex()>`) usa un digest de 64 bytes que nunca coincide con los nombres del CAS.
- **Sugerencia (elegir una):**
  1. Rechazar en `parse_sri` todo lo que no sea `sha256`, con el mensaje `sri: unsupported algo ...`.
  2. Hashear según el algoritmo pedido y decidir cómo se nombra el CAS para ese caso.
  Verificar qué hace upstream en `upstream/` antes de elegir.
- **Relacionado (menor):**
  - `urllib.request.urlopen(url)` no tiene timeout. Un servidor que no responde deja colgado el `.envrc`.
  - `urlopen` acepta `file://` y `ftp://`; el `http.Get` de Go solo http/https. Si se busca paridad, validar el esquema.

## 3. Aclaraciones de paridad con upstream

### 3.1 `bash_escape` cita todo valor con minúsculas

- **Archivo:** `lib/direnv/runtime/bash.py`.
- **Observación:** `bash_escape("abc")` devuelve `$'abc'`. En la cadena de `elif` falta una rama `char <= LOWERCASE_Z` y la constante `LOWERCASE_Z` está definida pero no se usa en ese archivo (sí en `shells/tcsh.py`).
- **Estado:** `test_bash_escape` fija ese comportamiento (`"simple"` → `$'simple'`), así que se asume paridad deliberada con upstream. No pude contrastarlo con el código Go en esta revisión.
- **Prueba hecha (en una copia):** agregar la rama de minúsculas produce `abc` y rompe exactamente 3 tests (`test_export_bash`, el de `apply_dump` y `test_bash_escape`).
- **Sugerencia:** si ya está verificado contra el binario real, dejarlo y agregar un comentario en el código referenciando la línea de upstream. La constante huérfana invita a "arreglarlo" por error.

### 3.2 `whitelist.prefix` sin separador

- **Archivo:** `lib/direnv/core/authorization.py`, método `RC.allowed`.
- **Observación:** usa `path.startswith(prefix)`, por lo que el prefijo `/home/u/work` también habilita `/home/u/workshop/.envrc`.
- **Estado:** creo que upstream hace lo mismo (`strings.HasPrefix`), pero no lo verifiqué. Comprobarlo en `upstream/`.
- **Sugerencia:** si es paridad, documentarlo en README/man como advertencia para quien configure `whitelist.prefix`. Si el objetivo es endurecer, comparar contra `prefix.rstrip("/") + "/"` (y aceptar el caso exacto).

### 3.3 Watches con granularidad de segundo

- **Archivo:** `lib/direnv/core/watches.py`.
- **Observación:** `FileTime.check` compara `int(st.st_mtime)`. Dos ediciones de un archivo vigilado dentro del mismo segundo no fuerzan recarga.
- **Impacto:** solo de frescura. La autorización no se ve afectada porque se basa en hash de contenido (`file_hash`).
- **Estado:** upstream también trabaja en segundos. Dejarlo documentado si se mantiene la paridad.

## 4. Lo que no se pudo verificar

### 4.1 Fallo de `uv-layout` en la suite `bash`

`tests/upstream/test/scenarios/uv-layout/uv.lock` declara `requires-python = ">=3.13"` y el entorno de revisión tiene Python 3.12.3, así que `uv` falla con `The current Python version (3.12.3) is not compatible...`. Es un problema del entorno, no del clon.

Importante: el runner corta en el primer fallo, por lo que los escenarios posteriores a `uv-layout` no se ejecutaron en esta corrida. Conviene repetirla con Python ≥3.13 disponible.

### 4.2 Shells y plataforma

No se probaron fish, zsh, tcsh, elvish, pwsh, murex ni xonsh (no instalados), ni MSYS2. Lo que `docs/PLANNING.md` y `docs/BASELINE.md` afirman sobre esos casos queda sin contrastar.

## 5. Puntos fuertes

- Separación clara `core/`, `runtime/`, `shells/`, `commands/`, respaldada por ADR (0001–0005) y `GLOSSARY.md`.
- La autorización se decide antes de evaluar, y el allow-file incluye la identidad del runtime: un cambio en `stdlib.sh` o en el overlay exige un nuevo `direnv allow`.
- Canal de evaluación por archivos (watches y dump) sin subprocesos `direnv` anidados.
- Launcher con shebang absoluto y por qué (msys vs. MinGW) bien documentado en el propio archivo.
- Cobertura de tests propia (95) además de la suite upstream vendorizada, incluyendo contrato POSIX y tests de caracterización del core.

## 6. Checklist sugerido

- [ ] 2.1 Reemplazar el fallback de `/tmp` por creación exclusiva (`mkstemp`).
- [ ] 2.2 Decidir y corregir el manejo de algoritmos SRI en `fetchurl`.
- [ ] 2.2 (menor) Timeout y validación de esquema en `urlopen`.
- [ ] 3.1 Verificar contra upstream y comentar el motivo en `bash_escape`.
- [ ] 3.2 Verificar contra upstream y documentar o endurecer `whitelist.prefix`.
- [ ] 3.3 Documentar la granularidad de segundo de los watches.
- [ ] 4.1 Repetir la suite `bash` con Python ≥3.13 para llegar a los escenarios posteriores a `uv-layout`.
- [ ] 4.2 Correr las suites de los demás shells y la de MSYS2.
