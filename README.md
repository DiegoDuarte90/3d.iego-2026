# 3D.IEGO Manager 2.2.2

Aplicación interna sin inicio de sesión. Python 3.10+, Flask, SQLite, ReportLab. No publicar en Internet; restringir por firewall/red privada.

## Probar en Windows

Descomprimir y abrir una terminal **dentro de la carpeta `manager`** (donde están `app.py` y `requirements.txt`).

```cmd
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

Abrir http://localhost:5050. Si ya existe `.venv` con dependencias, solo ejecutar el último comando. Para detener: Ctrl+C.

## Linux

```sh
cd manager
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Acceso local en 127.0.0.1:5050. Para acceso desde tu red privada: `.venv/bin/waitress-serve --listen=0.0.0.0:5050 app:app`. Limitar el puerto al segmento autorizado. Alternativa: túnel SSH (`ssh -L 5050:127.0.0.1:5050 usuario@servidor`).

## Actualización 2.1 → 2.2 (incluye 2.0)

1. Detener la aplicación. Copiar **toda la carpeta data** a otra ubicación segura. No hace falta recrear `.venv` si existe.
2. Copiar el contenido de `manager` de esta versión sobre el anterior o actualizar los archivos por Git. No borrar ni reemplazar `data/`, `backups/` o `.venv/`. El ZIP no trae bases ni datos reales.
3. Iniciar la aplicación. La migración agrega una columna `category` a los movimientos: filamentos anteriores quedan como Filamentos, compras generales como Otros. Los importes, fondos, entregas y pagos no cambian. Las entregas antiguas a particulares permanecen visibles; para editar una se debe asociar un revendedor.
4. Recargar el navegador con Ctrl+F5.

`.gitignore` excluye datos y backups. Si ya estaban versionados en Git, no alcanza con ignorarlos: revisar `git ls-files data backups` y retirar del índice mediante `git rm -r --cached --ignore-unmatch data backups` (conserva archivos locales); no publicar datos históricos o credenciales. No ejecutar comandos de limpieza de archivos ignorados en producción.

## Cambios y uso

- Ventas: solo importes efectivamente cobrados. Multiplicadores configurables, selección única, cliente automático para revendedores, puntos de miles y coma decimal. Costo a fondo para gastos; porcentaje de ganancia a inversión; resto repartido entre vos y Ayudante. Se conservan centavos y los porcentajes históricos; se ajusta solo la fracción de centavo inevitable para cerrar el total.
- Compras: Filamentos, Repuestos y mantenimiento, Insumos, Herramientas, Otros. Comparten fondo para gastos; si es Filamentos, se muestran los campos de material y kilos. Inversión tiene su sección propia y fondo separado.
- Fondos: saldos acumulados, aportes y transferencias. Ayudante: saldo acumulado y pagos parciales. No hay retiros personales ni inventario.
- Historiales: mes actual por defecto, selector mes/año, Todos, totales y observaciones. Los fondos no se reinician. La cuenta corriente individual conserva el historial completo para ver la deuda.
- Entregas: solo revendedores, artículos, devoluciones monetarias (reducen deuda), PDF original. No generan ingresos hasta el cobro.
- Apariencia: seis temas y tema personalizado. Vista previa, aplicar, cancelar y restablecer. Preferencia guardada localmente en cada navegador; no altera la base.
- Pie del menú: fecha, hora y zona horaria obtenidas del servidor; no de la PC visitante.
- Reportes: resumen anual y CSV. Configuración: porcentajes y saldos iniciales.

## Backups automáticos en Linux (activar una sola vez)

Después de iniciar la app al menos una vez, desde `manager`, con el usuario dueño de la aplicación y acceso sudo:

```sh
bash scripts/install-backup-timer.sh
```

El instalador crea un servicio y timer de systemd; requiere Linux con systemd y `.venv` en `manager`. Si usás `MANAGER_DATA`, pasá la misma ruta absoluta al script. Hace una copia inmediatamente y programa las siguientes todos los días a las 03:00 según la hora del servidor. Si el equipo estuvo apagado, systemd ejecuta el trabajo pendiente al volver. No requiere que Flask esté en marcha. No reconstruye copias de días pasados en que el servidor estuvo apagado.

- Diario: últimas 7 copias.
- Semanal: primeras copias de cada semana domingo–sábado; últimas 4.
- Mensual: primera copia de cada mes; últimas 12.
- Manual: sin rotación, crear/descargar/eliminar desde Backups. Las copias 2.1 se muestran en Anteriores y se preservan.

La nueva copia usa SQLite backup API y `PRAGMA integrity_check`; se reemplaza atómicamente y solo entonces se purgan las antiguas. Si falla una categoría se preservan sus copias. Los respaldos están en `data/backups/`. Se registra el resultado del último trabajo en `status.json`.

Verificación:

```sh
systemctl list-timers 3diego-backup.timer
sudo systemctl start 3diego-backup.service
journalctl -u 3diego-backup.service -n 30 --no-pager
```

En Windows se pueden usar los backups manuales y probar el trabajo automático con `.venv\Scripts\python.exe backup_manager.py`. No se instala una tarea programada de Windows. Copiar periódicamente algún backup fuera del servidor para protegerse de fallos del disco. Restauración: detener la app, copiar la base activa y posibles archivos WAL/SHM a un lugar seguro, reemplazar `data/manager.db` con el respaldo y retirar los archivos WAL/SHM antiguos antes de reiniciar.

## Pruebas

`python test_app.py` y `python test_v22.py` crean bases temporales aisladas. Cubren flujo financiero, PDF, migración, filtros, compras, reloj, copias manuales y rotación con 400 días simulados. No modifican datos reales.

## Corrección 2.2.1

Fecha y hora del servidor únicamente en el pie del menú. Apariencia muestra seis temas predefinidos con las paletas acordadas y un tema personalizado, con las opciones visibles desde el HTML inicial. Los archivos estáticos llevan una versión nueva para evitar reutilizar estilos antiguos. El botón rápido de tema permite volver al último tema oscuro seleccionado. No hay cambios en el esquema de datos.

## Actualización 2.2.2 — pedidos x1

Al elegir x1 aparece quién asume el costo: Diego (predeterminado) o Romina. Diego conserva el tratamiento previo de x1: costo al fondo operativo, sin ganancias ni cambios en el pendiente de Romina. Romina cubre el costo con su saldo pendiente: se acredita el costo al fondo operativo y se descuenta el mismo importe del pendiente, sin ganancia ni inversión. No registrar además un pago al ayudante por ese costo. El descuento puede dejar saldo negativo si supera el pendiente; se compensa con ganancias futuras. Los totales de ventas mantienen el criterio anterior e incluyen x1; un x1 de Romina es compensación interna, no efectivo nuevo. El resumen, el historial de ventas, la sección Ayudante, reportes y CSV distinguen el costo. Editar o eliminar recalcula los saldos; cambiar a otro multiplicador elimina la asignación. Los x1 históricos conservan sus valores y figuran sin asignar hasta que se los edite.

Antes de actualizar, detener la app y respaldar `data/`. Al iniciar se agrega automáticamente `cost_payer` a la base existente. No se incluye una base de datos en el ZIP.

Prueba adicional: `python test_v222.py` verifica migración x1, responsables, ajustes de saldo, edición y eliminación.
