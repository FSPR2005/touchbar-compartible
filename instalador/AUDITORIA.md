# Auditoría de MTMR 0.27 lista para instalar (2026-10-23)

Mac: MacBook Pro 13" 2018, Intel x86_64, macOS 15.8.1 (24H32), SIP encendido, Gatekeeper encendido
(`spctl --status`: assessments enabled). No se instaló nada, no se abrió MTMR y no se quitó ninguna
marca de cuarentena. Actualizada el 2026-10-24 con el council 2: secciones 1.3, 2, 7.1, 7.3, 8 y 10.

## 1. Veredicto

**Sí se puede instalar esta copia, y queda en tus manos decidir dos cosas del preset antes de hacerlo.**

1. **La copia es la auténtica.** El DMG tiene el mismo sha256 que el cask de Homebrew, la firma DSA del
   appcast lo valida con la llave que trae la propia app y la firma Developer ID (Team D6D8BR2QNB) está
   íntegra. `instalar.sh` fija además la huella exacta de la firma (CDHash), así que solo instala esta copia.
   [VERIFICADO]
2. **Las actualizaciones no se apagan con `SUEnableAutomaticChecks`.** MTMR la pone en `true` y busca
   actualizaciones en cada arranque (`AppDelegate.swift`, líneas 21 a 23). Para apagarlas, `instalar.sh`
   cambia el `SUFeedURL` de Sparkle a `https://127.0.0.1:9/…`, una dirección de la propia Mac donde no
   escucha nada. Así la búsqueda falla sin salir de la Mac y sin mostrarte ningún aviso.
   [VERIFICADO en el código de Sparkle 1.20.0; SIN VERIFICAR con la app corriendo]
3. **No está notarizada ni tiene hardened runtime, y los candados solo evitan accidentes.** Si alguien la
   arranca con variables `DYLD_*`, puede meterle código, y ese código heredaría el permiso de Accesibilidad.
   Por eso se abre solo como dice la sección 7.2. Y ni los candados ni las huellas protegen esa Accesibilidad:
   cualquier programa que corra con tu usuario, o con una cuenta admin de esta Mac, puede usarla (sección 7.1).
   Además, el preset tiene dos huecos concretos: `-X pycache_prefix` y `/usr/local/bin/ir` (sección 7.3).
   Ninguno bloquea la instalación. [VERIFICADO, salvo lo que la sección 7.1 marca "por lectura"]

## 2. Qué hay en esta carpeta

| Archivo | Qué es |
|---|---|
| `MTMR-0.27.dmg` | El DMG, bajado con curl de la URL del cask (5,881,395 bytes) |
| `MTMR.app` | Copia de la app sacada del DMG montado en solo lectura. Nunca se abrió. |
| `instalar.sh` | Instala esta copia (por omisión solo simula; `--aplicar` lo hace) |
| `desinstalar.sh` | La quita entera y retira los candados (también simula por omisión) |
| `AUDITORIA.md` | Este documento |

Al instalar se crean `instalado.sha256` (huellas de lo que queda con candado, también con candado) y,
si ya existía un `items.json`, `respaldos/`.

El único guion para instalar es la sección 9 de `~/touchbar/mtmr/DISENO.md`: lo que hace
`instalar.sh` más los pasos que solo tú puedes dar (Bloq Mayús como Escape, Accesibilidad, avisos de
Automatización y notificaciones del Editor de Scripts).

## 3. Evidencia de la copia (comando y salida)

### 3.1 Origen y sha256 [VERIFICADO]

```
$ curl -fsS https://formulae.brew.sh/api/cask/mtmr.json        # generated_date 2026-10-24, tap_git_head eb0d89d5…
url: https://mtmr.app/MTMR%200.27.dmg
sha256: cf0b1b8cb9d6758cd0b69d2c4c5f9f1a067416126a7daa76a8d94fea8189d608
deprecated: false   disabled: false   auto_updates: true   zap: ~/Library/Application Support/MTMR

$ curl -fsS -L --proto '=https' --proto-redir '=https' --tlsv1.2 -o MTMR-0.27.dmg 'https://mtmr.app/MTMR%200.27.dmg'
http=200 bytes=5881395 url_final=https://mtmr.app/MTMR%200.27.dmg tls=0

$ shasum -a 256 MTMR-0.27.dmg
cf0b1b8cb9d6758cd0b69d2c4c5f9f1a067416126a7daa76a8d94fea8189d608  MTMR-0.27.dmg      ← igual al del cask

$ hdiutil verify MTMR-0.27.dmg
hdiutil: verify: checksum of ".../MTMR-0.27.dmg" is VALID
```

### 3.2 Firma DSA del appcast [VERIFICADO]

`https://mtmr.app/appcast.xml` (sha256 `a0a73a8b…`) tiene un solo item, el 0.27: `sparkle:version` 433,
la misma URL del cask, `length="5881395"` (igual al DMG) y esta firma:
`MEQCIBsS08SYw32WGhXraSuXGl/eSBdbPjzuzE4BuBO9tGqmAiAp1SbKyZ8BtAbV3nKEwOQPZ23rmMrBhLUW4SnS19InhA==`

```
$ openssl dgst -sha1 -binary < MTMR-0.27.dmg | openssl dgst -sha1 -verify MTMR.app/Contents/Resources/dsa_pub.pem -signature firma.bin
Verified OK          ← con LibreSSL 3.3.6 del sistema y con OpenSSL 3.6.3
# control negativo: la misma firma contra otro archivo
Verification Failure
```

`dsa_pub.pem` de la app es idéntico al del código fuente v0.27 (sha256 `6e2f1ca4…`).

### 3.3 Firma de código [VERIFICADO]

```
$ codesign --verify --deep --strict -vvvv MTMR.app
MTMR.app: valid on disk
MTMR.app: satisfies its Designated Requirement

$ codesign -dvvv MTMR.app
Identifier=Toxblh.MTMR
Format=app bundle with Mach-O thin (x86_64)
CodeDirectory v=20200 size=5099 flags=0x0(none) hashes=152+5 location=embedded   ← sin hardened runtime
CDHash=b57b008dfc6be32278adda7481cba7e75c63dbe6
Authority=Developer ID Application: Anton Palgunov (D6D8BR2QNB)
Timestamp=19 Nov 2020 at 19:51:44
TeamIdentifier=D6D8BR2QNB

$ codesign -d --entitlements - --xml MTMR.app
<dict></dict>        ← sin sandbox y sin permisos especiales
```

- El DMG también está firmado (misma identidad, `valid on disk`).
- `Sparkle.framework` 1.20.0 está firmado por D6D8BR2QNB (`verify OK`).
- `Sparkle.framework/.../Autoupdate.app` no tiene firma propia (`code object is not signed at all`), pero
  sus archivos están sellados en el `CodeResources` del framework, así que cambiarlos rompe la firma de la
  app. Solo corre al instalar una actualización, y con el paso 2 de `instalar.sh` no llega a correr.

### 3.4 Gatekeeper y notarización (lo que salió)

```
$ spctl -a -vv MTMR.app
accepted   source=Developer ID   origin=Developer ID Application: Anton Palgunov (D6D8BR2QNB)

$ spctl -a -t open --context context:primary-signature -vv MTMR-0.27.dmg
rejected   source=Unnotarized Developer ID                         (código 3)

$ xcrun stapler validate MTMR.app        → MTMR.app does not have a ticket stapled to it.  (código 65; igual el DMG)
$ syspolicy_check distribution MTMR.app  → Notary Ticket Missing (Severity: Fatal)
```

### 3.5 Copia desde el DMG [VERIFICADO]

```
$ hdiutil attach -readonly -nobrowse -noautoopen -mountpoint instalador/montaje MTMR-0.27.dmg
/dev/disk4s1 on .../montaje (hfs, local, nodev, nosuid, read-only, noowners, nobrowse)     ← sin "quarantine"
$ ditto montaje/MTMR.app MTMR.app ; diff -r montaje/MTMR.app MTMR.app      → sin diferencias
CDHash en el volumen = CDHash de la copia = b57b008dfc6be32278adda7481cba7e75c63dbe6
$ hdiutil detach montaje                 → "disk4" ejected   (la carpeta de montaje se borró)
```

## 4. Info.plist [VERIFICADO]

| Clave | Valor |
|---|---|
| CFBundleIdentifier | `Toxblh.MTMR` (sus preferencias van en `~/Library/Preferences/Toxblh.MTMR.plist`) |
| Versión | `0.27` (CFBundleVersion `433`), Intel x86_64, SDK macOS 10.15 |
| LSUIElement | `1`: sin ícono en el Dock, solo en la barra de menús |
| SUFeedURL | `https://mtmr.app/appcast.xml` |
| SUPublicDSAKeyFile | `dsa_pub.pem` |
| Textos de permisos declarados | AppleEvents, Apple Music, MediaLibrary, Bluetooth, Calendarios, Cámara, HomeKit, Localización (4 claves), Fotos, Recordatorios, Administración del sistema |

Los textos de permisos no conceden nada: solo son el texto que macOS enseña si la app pide ese permiso.
Ninguna clave de Sparkle trae las búsquedas apagadas y no hay `NSAppTransportSecurity`.

## 5. Código fuente v0.27 y Sparkle 1.20.0

Fuentes: `codeload.github.com/Toxblh/MTMR/tar.gz/refs/tags/v0.27` (sha256 `4c47ac84…`) y
`codeload.github.com/sparkle-project/Sparkle/tar.gz/refs/tags/1.20.0` (sha256 `cc5f48d1…`). Las cadenas
del binario coinciden con este código: `checkForUpdatesInBackground`, `setAutomaticallyChecksForUpdates:`,
las cinco claves de preferencias y las tres direcciones de los widgets de red.

### 5.1 Actualizaciones: el hallazgo principal [VERIFICADO en el código]

- `AppDelegate.swift:21-23`, en cada arranque: `automaticallyDownloadsUpdates = false`,
  `automaticallyChecksForUpdates = true` (Sparkle guarda `SUEnableAutomaticChecks = YES` en las
  preferencias) y `checkForUpdatesInBackground()`, que busca de inmediato. Después repite cada 24 horas
  (`SUConstants.m:20`, `60 * 60 * 24`). Escribir `SUEnableAutomaticChecks = false` no sirve: MTMR lo pisa.
- Sparkle 1.20.0, `SUUpdater.m`, en `feedURL`: "A value in the user defaults overrides one in the
  Info.plist". MTMR nunca llama `setFeedURL` (no está ni en el código ni en el binario).
- Una URL vacía no sirve: `checkIfConfiguredProperly` (se corre antes de cada búsqueda) muestra la alerta
  "Insecure feed URL is blocked" si la URL no es `https`.
- Por eso, `https://127.0.0.1:9/actualizaciones-apagadas.xml`: es `https` y por eso pasa ese chequeo. La
  búsqueda en segundo plano usa `SUScheduledUpdateDriver`, que tiene `showErrors = NO`, así que falla sin
  avisos. En esta Mac no escucha nada en ese puerto (`netstat`), y curl falla al instante:
  `Failed to connect to 127.0.0.1 port 9 after 0 ms`. Según TN3179, una red local es una interfaz con
  broadcast, y `lo0` no la tiene (`flags=8049<UP,LOOPBACK,RUNNING,MULTICAST>`): no debería pedir el permiso
  de Red local. [SIN VERIFICAR con MTMR corriendo]
- El menú "Check for Updates..." sí va a mostrar "Update Error!". Es lo esperado.
- `SUAutomaticallyUpdate` y `SUSendProfileInfo` quedan en `false`, aunque ya lo estaban por omisión.

### 5.2 Preferencias que lee MTMR (`AppSettings.swift`) [VERIFICADO]

| Clave en `Toxblh.MTMR` | Por omisión | Qué hace |
|---|---|---|
| `com.toxblh.mtmr.settings.showControlStrip` | `false` | En `false`, la barra de MTMR ocupa todo y tapa la Control Strip. En `true`, la deja visible. Equivale a desmarcar "Hide Control Strip" en su menú. |
| `com.toxblh.mtmr.settings.hapticFeedback` | `true` | Vibración del trackpad al tocar |
| `com.toxblh.mtmr.settings.multitouchGestures` | `true` | Gestos de volumen y brillo |
| `com.toxblh.mtmr.blackListedApps` | `[]` | Apps donde MTMR se esconde |
| `com.toxblh.mtmr.dock.persistent` | `[]` | Apps fijas del widget dock |

Para dejar visible la Control Strip, antes de abrirla:
`defaults write Toxblh.MTMR com.toxblh.mtmr.settings.showControlStrip -bool true`.
`instalar.sh` no lo cambia porque nadie lo ha decidido.

### 5.3 Inicio de sesión [VERIFICADO en el código]

No hay clave de preferencias. Si eliges "Start at login" en su menú, `LaunchAtLoginController.m` agrega
MTMR a los elementos de inicio de sesión (`LSSharedFileListInsertItemURL` en
`kLSSharedFileListSessionLoginItems`). MTMR no crea nada por su cuenta: ni LaunchAgent, ni ayudante, ni
`SMAppService`. Si ese método antiguo funciona en macOS 15 está [SIN VERIFICAR].

### 5.4 El preset [VERIFICADO en el código]

- Vive en `~/Library/Application Support/MTMR/items.json`. Si al arrancar no existe, MTMR lo crea copiando
  `defaultPreset.json`, que trae botones de AppleScript. Si existe, solo lo lee
  (`TouchBarController.swift:176-190`). Por eso el preset se copia antes de abrir MTMR por primera vez.
- Lo vigila con `O_EVTONLY` y lo recarga cuando se escribe (`AppDelegate.swift:157-176`). Con `uchg`, nadie
  lo puede escribir.
- Si el JSON está mal, MTMR se cierra: usa `try!` (`ItemsParsing.swift:6`). `instalar.sh` lo valida antes,
  quitando los comentarios con la misma expresión que MTMR (`SupportHelpers.swift`).

### 5.5 Red y cambios al sistema [VERIFICADO en el código]

- Solo usan la red tres widgets: `weather` (`api.openweathermap.org`, con tu ubicación), `yandexWeather`
  (`yandex.ru`, con tu ubicación) y `currency` (`api.coinbase.com`). Fuera de ellos, solo Sparkle.
  `instalar.sh` se niega si el preset los trae.
- `dnd` escribe `com.apple.notificationcenterui` y cierra el Centro de notificaciones al tocarlo.
- La Control Strip y la barra se manejan con funciones privadas de macOS mientras MTMR corre. MTMR no
  escribe `com.apple.touchbar.agent` ni `com.apple.controlstrip`: no aparecen en ningún archivo del código.

### 5.6 Cómo corre código el preset [VERIFICADO en el código]

- `shellScriptTitledButton` corre `/bin/bash -c "<texto>"` cada `refreshInterval`; con `filePath`, el texto
  sale de ese archivo (`ShellScriptTouchBarItem.swift:59-61`).
- Las acciones `shellScript` lanzan `executablePath` con `shellArguments` (`TouchBarController.swift:381-384`).
- `appleScriptTitledButton` y las acciones `appleScript` corren dentro de MTMR (`NSAppleScript`).
- Todo hereda el entorno de MTMR, y `/bin/bash -c` lee `BASH_ENV` (sección 7.2).

## 6. Cuarentena y Gatekeeper

| | DMG bajado con curl (lo de aquí) | Si se bajara con un navegador |
|---|---|---|
| Marca `com.apple.quarantine` | No tiene. `xattr -l` salió vacío en el DMG y en la app. El volumen se montó sin `quarantine` y `ditto` copió la app sin atributos. | Safari y Chrome la ponen. Al montar el DMG, los archivos la heredan. |
| Al abrir la app | Gatekeeper no pide aprobación ni la mueve a una ruta aleatoria. macOS sí la revisa contra malware conocido la primera vez ("regardless of how it arrived", Apple Platform Security). La firma tiene que seguir válida. | Gatekeeper revisa la notarización. `spctl -t open` rechaza el DMG (`Unnotarized Developer ID`). Desde macOS Sequoia ya no se puede saltar con Control-clic: hay que ir a Configuración del Sistema > Privacidad y seguridad. |

- Que no tiene marca está [VERIFICADO] con `xattr -l` y `mount`. Lo que hace Gatekeeper al abrirla es lo
  documentado para archivos sin cuarentena [SIN VERIFICAR con la app].
- En la columna del navegador, el rechazo del DMG está [VERIFICADO] con `spctl` y lo de Control-clic sale del
  aviso de Apple. Que Safari y Chrome pongan la marca y que el volumen la herede está [SIN VERIFICAR] aquí.
- Al revisarlo, `hdiutil` agregó al DMG `com.apple.diskimages.recentcksum`. No es una cuarentena y no cambia
  su sha256: `instalar.sh` lo volvió a comprobar después.
- Prueba en una copia del scratchpad, ya borrada: con `com.apple.quarantine` puesta a mano, `spctl -a -vv`
  siguió diciendo `accepted, source=Developer ID`. Por eso no puedo asegurar qué ventana saldría en el caso
  del navegador. [SIN VERIFICAR]
- Sin la marca, la revisión de Gatekeeper no corre, y la sustituye la de `instalar.sh`: sha256 del cask,
  firma DSA ya comprobada, firma de código, Team ID y CDHash.

## 7. Defensas y sus límites

### 7.1 Candados (`chflags uchg` y solo lectura)

- `instalar.sh` deja `~/Library/Application Support/MTMR/items.json` en `444` con `uchg`, y hace lo mismo con
  los archivos de `~/touchbar/scripts/` que el preset usa y que ya existen. De los que no
  existen, solo avisa. Las huellas quedan en `instalado.sha256`, también con candado.
  `desinstalar.sh` quita los candados antes de borrar. A los scripts no los borra: solo les devuelve el
  permiso de escritura.
- Límite, sin rodeos: los candados y las huellas solo evitan accidentes y cambios silenciosos. No compensan que
  MTMR tenga Accesibilidad: cualquier programa que corra con tu usuario, o con una cuenta admin de esta Mac, puede
  usarla. Formas de hacerlo, comprobadas el 2026-10-24 salvo donde dice "por lectura":
  - Quitar el candado con `chflags nouchg`, sin contraseña (probado con un archivo de prueba en el scratchpad, ya
    borrado), y reescribir `items.json` o un script. MTMR recarga el preset cuando el archivo cambia (sección 5.4).
  - Renombrar la carpeta `scripts/`: `instalar.sh` solo pone candado a archivos, no a carpetas (`instalar.sh:185-191`
    y `:301-311`), y en la prueba sí se pudo renombrar una carpeta que contiene un archivo con `uchg`. El preset llama
    rutas absolutas dentro de `scripts/`, así que otra carpeta con ese nombre y otro contenido correría con la
    Accesibilidad de MTMR (por lectura).
  - Cambiar `/usr/local/bin/ir`: la carpeta es del grupo admin y ese grupo puede escribir en ella (`drwxrwxr-x`), y tu
    usuario está en el grupo; `dscl . -read /Groups/admin GroupMembership` lista, además de root, a tu usuario y a
    otro más.
  - Las huellas de `instalado.sha256` se comparan contra archivos que ese mismo usuario puede reescribir, el
    manifiesto incluido, así que no prueban nada frente a un programa con tu usuario.
  - MTMR no tiene hardened runtime (sección 3.3): una biblioteca inyectada heredaría su permiso (sección 7.2).
- Lo que sí hacen: frenar el cambio accidental o silencioso (un editor, una sincronización, un script que pisa el
  archivo). Para eso valen; no son una defensa.

### 7.2 Cómo abrir MTMR

- **Sí:** desde el Finder o Spotlight, al iniciar sesión, o con `open -a MTMR`.
- **Nunca:** ejecutar el binario directo (`/Applications/MTMR.app/Contents/MacOS/MTMR`) ni arrancarlo con
  variables `DYLD_*`. Sin hardened runtime, dyld las respeta, y una biblioteca inyectada heredaría la
  Accesibilidad.
- Por qué `open -a` sí sirve: `/usr/bin/open` está protegido por SIP (`restricted`), y macOS les quita las
  `DYLD_*` a esos programas. Prueba: `DYLD_PRUEBA_INERTE=1 /usr/bin/env` no la ve (0) y `XPRUEBA_INERTE=1`
  sí (1). [VERIFICADO]
- Ojo: según `man open`, la app hereda el resto del entorno de la terminal. Eso incluye `BASH_ENV`, y
  `/bin/bash -c` ejecuta ese archivo (probado: imprimió `BASH_ENV_LEIDO`). Desde una terminal, abre MTMR solo
  si `env | grep -E '^(DYLD_|BASH_ENV=|ENV=)'` no imprime nada.

### 7.3 Lo que el escaneo encuentra en el preset

El preset (`~/touchbar/mtmr/items.json`) cambia con el tiempo, así que este documento ya no cita
su sha256: `instalar.sh` lo vuelve a escanear en cada corrida, también en simulación, y te enseña su sha256 de ese
momento. El escaneo de hoy (2026-10-24, tras las correcciones del council 2):

- Sin bloqueos. No trae widgets de red, y los dos scripts que llama (`claude-barra.py`, `ram.py`) no importan
  módulos de red (revisado con grep; no es una revisión completa).
- 19 botones corren bash o AppleScript (el escaneo lo imprime así: "19 botón(es) corren bash o AppleScript, con el
  permiso de Accesibilidad de MTMR"). Tendrán candado `claude-barra.py`, `ram.py` y 5 íconos de `scripts/iconos/`.
- **Hueco 1: `-X pycache_prefix=~/Library/Caches/com.apple.python`.** Con esa opción, Python carga desde ahí
  el bytecode de su biblioteca estándar (probado: `json` se lee del prefijo). Esa carpeta es tuya y no tiene
  candado, así que quien la cambie corre código con la Accesibilidad de MTMR, y las huellas no lo detectan.
  Hay dos salidas, y ninguna gana seguridad de fondo (sección 7.1): quitar la opción, que cuesta CPU porque esta
  Python no trae `.pyc` en la biblioteca estándar, o ponerle candado a esa carpeta después de llenarla, que solo
  evitaría accidentes. Decide tú; lo que de verdad cambia es el costo en CPU.
- **Hueco 2: `/usr/local/bin/ir`.** Es un enlace a `~/.claude/ir-a-claude.sh`, fuera de `scripts/`.
  `/usr/local/bin` es de otra cuenta de esta Mac y del grupo admin (`drwxrwxr-x`), así que cualquier
  administrador puede cambiar ese enlace. Que el botón llame una ruta con candado solo evitaría accidentes: un
  administrador, o tu propio usuario, también puede quitar el candado (sección 7.1). Dónde debe vivir ese script
  lo decides tú.
- Con este preset, macOS pedirá 4 permisos: Accesibilidad para MTMR y **Automatización** para System Events
  (atajos de teclado y modo oscuro), para Spotify y para Terminal (botones "ir" de `claude-barra.py`). Aparte, hay
  que permitir las notificaciones del Editor de Scripts: `ram.py detalle` muestra su aviso con
  `display notification` y, sin ese permiso, puede no verse (hallazgo MV-4 del council 2). Los botones "No
  molestar" y "Avisos" corren atajos de la app Atajos que hoy no existen (`shortcuts list` devuelve 0 atajos), y el
  contenido de un atajo no tiene candado.

## 8. Revisión con la app corriendo

Corre esto tras abrir MTMR y darle Accesibilidad. Repite la parte de red durante el primer minuto. La memoria se
mide aparte, a la 1 h y a las 4 h (al final de esta sección).

```sh
pid=$(pgrep -x MTMR); echo "$pid"                       # un solo número
ps -o comm= -p "$pid"                                   # /Applications/MTMR.app/Contents/MacOS/MTMR

# Es la copia auditada
codesign -dv /Applications/MTMR.app 2>&1 | grep -E '^(Identifier|TeamIdentifier)='   # Toxblh.MTMR · D6D8BR2QNB
codesign -dvvv /Applications/MTMR.app 2>&1 | grep '^CDHash='     # b57b008dfc6be32278adda7481cba7e75c63dbe6
codesign --verify --deep --strict /Applications/MTMR.app && echo FIRMA-OK

# Red: ninguna conexión ni puerto abierto
lsof -nP -a -p "$pid" -i                                # vacío
lsof -nP -a -p "$pid" -iTCP -sTCP:LISTEN                # vacío
lsof -nP -a -p "$pid" -iUDP                             # vacío
for i in 1 2 3 4 5 6; do lsof -nP -a -p "$pid" -i; sleep 10; done   # vacío todo el minuto
defaults read Toxblh.MTMR SUFeedURL                     # https://127.0.0.1:9/actualizaciones-apagadas.xml

# Nadie le inyectó nada
ps -E -p "$pid" -o command= | tr ' ' '\n' | grep -E '^(DYLD_|BASH_ENV=|ENV=)'        # vacío
launchctl getenv DYLD_INSERT_LIBRARIES; launchctl getenv BASH_ENV                     # vacío
lsof -nP -p "$pid" | awk '$4=="txt" {print $NF}' | grep -v -E '^/(System|usr/lib|usr/share|private/var/db)/|^/Applications/MTMR.app/'
#   vacío, o solo fuentes (.ttf, .otf, .ttc); cualquier otra biblioteca no es de MTMR

# Candados y huellas
ls -lO "$HOME/Library/Application Support/MTMR/items.json"      # -r--r--r-- ... uchg
shasum -a 256 -c ~/touchbar/instalador/instalado.sha256   # cada línea: OK
shasum -a 256 ~/touchbar/mtmr/items.json "$HOME/Library/Application Support/MTMR/items.json"
#   las dos huellas iguales: el preset instalado es el aprobado. Detecta accidentes y cambios silenciosos; no prueba
#   que ningún programa con tu usuario lo haya reescrito junto con el manifiesto (sección 7.1)
```

**Permisos**, en Configuración del Sistema > Privacidad y seguridad:

- Accesibilidad: MTMR, activado.
- Automatización: solo System Events, Spotify y Terminal.
- En ninguna otra lista: Localización, Calendarios, Cámara, Micrófono, Grabación de pantalla, Monitoreo de
  entrada, Acceso total al disco, Red local, Fotos, Recordatorios, Bluetooth, HomeKit, Archivos y carpetas.

Aparte, en Configuración del Sistema > Notificaciones: el Editor de Scripts permitido. No es un permiso de MTMR: lo
usa el aviso del guardián de memoria.

Por terminal, solo si la Terminal ya tiene Acceso total al disco (no se lo des para esto). Si responde
`authorization denied`, la revisión falló: hazla en Configuración del Sistema. [SIN VERIFICAR en esta Mac]

```sh
sqlite3 "/Library/Application Support/com.apple.TCC/TCC.db" "select service, auth_value from access where client='Toxblh.MTMR';"
#   esperado: kTCCServiceAccessibility|2
sqlite3 "$HOME/Library/Application Support/com.apple.TCC/TCC.db" "select service, indirect_object_identifier, auth_value from access where client='Toxblh.MTMR';"
#   esperado: solo kTCCServiceAppleEvents con com.apple.systemevents, com.spotify.client y com.apple.Terminal
```

**Inicio de sesión:** MTMR solo debe aparecer en Configuración del Sistema > General > Ítems de inicio si tú
elegiste "Start at login".

**Memoria de MTMR, a la 1 h y a las 4 h.** MTMR tiene una fuga de memoria conocida: el issue #334 de Toxblh/MTMR
("Memory Consumption", etiqueta `memory leak`) sigue abierto desde 2020-06-12; reporta más de 700 MB tras 4-5 h de
uso contra 30 MB recién abierto, y su última actividad es del 2020-11-20 (consultado el 2026-10-24). Mide al abrir
MTMR, a la 1 h y a las 4 h, y anota la hora y el número de cada lectura:

```sh
top -l 1 -pid "$(pgrep -x MTMR)" -stats mem | tail -n 1      # "836K", "18M" o "1.5G"; si MTMR no corre, top dice "invalid -pid argument"
```

Es la misma medida que usa el vigía (`siempre/`; council 3, MV-1 y AD-1): el `MEM` de `top` es la huella de memoria del proceso (`man top`: "Physical memory
footprint of the process"). Antes esta sección pedía el RSS (`ps -o rss= -p "$(pgrep -x MTMR)"`, en KB); el RSS no cuenta lo comprimido y MTMR tiene más de la
mitad comprimida (`CMPRS` 10M de 18M), así que podía no ver una fuga.

Regla: si crece, reiniciar MTMR a diario (ícono de MTMR > Quit y volver a abrirlo con `open -a MTMR`).
[VERIFICADO el 2026-10-24, con la MTMR ya instalada y solo leyendo: `top` dijo `MEM 18M` (con `CMPRS 10M`) y `ps` 23488 KB de RSS (22.9 MB). SIN VERIFICAR:
cómo crece a la 1 h y a las 4 h.]

## 9. Cambiar el preset después

`items.json` tiene candado, así que editarlo desde el menú de MTMR no guarda. Primero revisa el preset nuevo
con `sh instalar.sh --preset RUTA`: en esa simulación vas a ver bloqueos de "ya existe /Applications/MTMR.app"
y del manifiesto, que aquí no importan. Si el preset no tiene bloqueos propios:

```sh
P="$HOME/Library/Application Support/MTMR/items.json"; M="$HOME/touchbar/instalador/instalado.sha256"
chflags nouchg "$P" "$M" && chmod u+w "$P" "$M"
cp ~/touchbar/mtmr/items.json "$P" && chmod 444 "$P" && chflags uchg "$P"
{ shasum -a 256 "$P"; sed 1d "$M"; } > "$M.nuevo" && mv "$M.nuevo" "$M" && chmod 444 "$M" && chflags uchg "$M"
```

Si el preset nuevo usa otros archivos de `scripts/`, ponles `chmod a-w` y `chflags uchg`, y agrega su línea
de `shasum -a 256` al manifiesto.

## 10. Lo que queda abierto

- [SIN VERIFICAR] Todo lo que pasa con la app corriendo: que el `SUFeedURL` local dé cero conexiones y
  ningún aviso, que al cerrarla no quede nada de la barra y la salida exacta de la sección 8. MTMR no se abrió.
- [SIN VERIFICAR] Qué ventana saldría con cuarentena (sección 6).
- [SIN VERIFICAR] Que macOS cargue a MTMR los permisos de lo que lanza (`python3`, `osascript`). TN3179 lo
  describe para Red local; para TCC sale del riesgo que señaló el council.
- [SIN VERIFICAR] Que `tccutil reset All Toxblh.MTMR` funcione sin `sudo` para Accesibilidad. Si falla,
  `desinstalar.sh` dice que lo quites a mano.
- [SIN VERIFICAR] No revisé si hay vulnerabilidades publicadas de Sparkle 1.20.0, que es de 2018. Con el feed
  apagado no corre.
- [SIN VERIFICAR] Los botones nuevos del panel Control con MTMR corriendo: que `brightnessDown` y `brightnessUp`
  muevan el brillo en 15.8.1 (mandan la tecla de brillo por `hidKey`) y que `🌓 Modo oscuro` alterne la apariencia
  (su guion solo se compiló, no se corrió). Tampoco se probó que el aviso del guardián se vea con las notificaciones
  del Editor de Scripts permitidas.
- [SIN MEDIR] El deslizador `volume` registra un oyente de CoreAudio en cada apertura del panel y nada lo quita
  (`VolumeViewController.swift:18`; detalle en `mtmr/DISENO.md`, sección 7). Es pequeño y solo trabaja cuando
  cambia el volumen.

Fuentes abiertas el 2026-10-24:

- Código fuente de MTMR v0.27, https://codeload.github.com/Toxblh/MTMR/tar.gz/refs/tags/v0.27 (sha256 `4c47ac84…`,
  el mismo de la sección 5): `brightnessDown` y `brightnessUp`, `staticButton`, los temporizadores del panel
  Control y el oyente del volumen.
- Issue #334 de MTMR, https://api.github.com/repos/Toxblh/MTMR/issues/334 (estado, fecha de creación, etiquetas y
  primer reporte).

Fuentes abiertas el 2026-10-23:

- Apple Developer News, "Updates to runtime protection in macOS Sequoia" (2024-08-06),
  https://developer.apple.com/news/?id=saqachfa
- Apple Platform Security, "Gatekeeper and runtime protection in macOS",
  https://support.apple.com/guide/security/gatekeeper-and-runtime-protection-sec5599b66df/web
- TN3179, "Understanding local network privacy",
  https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy
