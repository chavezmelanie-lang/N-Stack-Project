from abc import ABC, abstractmethod
from datetime import datetime
from math import isfinite
import os
import re
from shutil import get_terminal_size
from textwrap import wrap
from typing import Optional
import mysql.connector
from mysql.connector import Error


os.system("")

AZUL_TITULO = "\033[1;94m"
RESET_COLOR = "\033[0m"


def limpiar_pantalla() -> None:
    """Limpia la consola para mostrar únicamente el contexto de la acción actual."""
    os.system("cls" if os.name == "nt" else "clear")


def pausar_pantalla(mensaje: str = "\nPresiona Enter para continuar...") -> None:
    """Pausa la ejecución antes de limpiar pantalla y regresar al menú."""
    input(mensaje)


def imprimir_titulo(texto: str, salto_inicial: bool = True) -> None:
    """Imprime un título resaltado en azul brillante."""
    prefijo = "\n" if salto_inicial else ""
    print(f"{prefijo}{AZUL_TITULO}{texto}{RESET_COLOR}")


def pedir_fecha_obligatoria(etiqueta: str, fecha_minima: Optional[str] = None) -> str:
    """Solicita una fecha obligatoria en formato YYYY-MM-DD y valida su coherencia."""
    while True:
        valor = input(f"{etiqueta} (YYYY-MM-DD) [obligatorio]: ").strip()
        if not valor:
            print("-- Este campo es obligatorio. Debes ingresar una fecha.")
            continue
        try:
            fecha_dt = datetime.strptime(valor, "%Y-%m-%d")
        except ValueError:
            print("-- Formato inválido. Usa YYYY-MM-DD (ejemplo: 2026-11-24).")
            continue

        if fecha_minima:
            min_dt = datetime.strptime(fecha_minima, "%Y-%m-%d")
            if fecha_dt < min_dt:
                print(f"-- La fecha no puede ser anterior a {fecha_minima}.")
                continue

        return valor


class SystemNano:

    def __init__(self, host: str, usuario: str, password: str, base_datos: str):
        self.host = host
        self.usuario = usuario
        self.password = password
        self.base_datos = base_datos
        self.conexion = None

    def conectar(self) -> bool:
        try:
            self.conexion = mysql.connector.connect(
                host=self.host,
                user=self.usuario,
                password=self.password,
                database=self.base_datos,
            )
            if self.conexion and self.conexion.is_connected():
                return True
            return False
        except Error as e:
            print(f"Error al conectar a la base: {e}")
            return False

    def desconectar(self) -> None:
        try:
            if self.conexion and self.conexion.is_connected():
                self.conexion.close()
        except Error as e:
            print(f"Error al desconectar: {e}")


def crear_db() -> SystemNano:
    return SystemNano(
        host="localhost",
        usuario="root",
        password="",
        base_datos="NanomaterialesLab",
    )


def iniciar_transaccion_segura(db: SystemNano) -> None:
    """Cierra la transacción de lectura antes de iniciar una escritura explícita."""
    if db.conexion.in_transaction:
        db.conexion.commit()
    db.conexion.start_transaction()


def preparar_catalogo_areas(db: SystemNano) -> None:
    """Crea el catálogo y su relación con investigadores si no existen."""
    cursor = db.conexion.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS catalogo_area_investigacion (
                id INT AUTO_INCREMENT PRIMARY KEY,
                nombre VARCHAR(120) NOT NULL UNIQUE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS investigador_area (
                usuario VARCHAR(64) NOT NULL PRIMARY KEY,
                area_id INT NOT NULL,
                FOREIGN KEY (area_id) REFERENCES catalogo_area_investigacion(id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.executemany(
            "INSERT IGNORE INTO catalogo_area_investigacion (nombre) VALUES (%s)",
            [(nombre,) for nombre in (
                "Nanociencia aplicada",
                "Nanomateriales y síntesis",
                "Caracterización de nanomateriales",
                "Nanotecnología médica",
                "Nanotecnología ambiental",
                "Nanoelectrónica",
                "Nanomateriales para energía",
            )],
        )
        db.conexion.commit()
    finally:
        cursor.close()


def seleccionar_area_investigacion(cursor) -> tuple[int, str]:
    """Muestra las áreas guardadas y solicita una elección válida."""
    cursor.execute("SELECT id, nombre FROM catalogo_area_investigacion ORDER BY id")
    areas = cursor.fetchall()
    if not areas:
        raise ValueError("No hay áreas de investigación disponibles.")
    mostrar_tabla("CATÁLOGO DE ÁREAS DE INVESTIGACIÓN", [("Núm.", "id"), ("Área", "nombre")], areas)
    por_id = {str(area["id"]): area for area in areas}
    while True:
        seleccion = input("Selecciona el número de área [0 para cancelar]: ").strip()
        if seleccion == "0":
            raise ValueError("Registro cancelado.")
        if seleccion in por_id:
            area = por_id[seleccion]
            return area["id"], area["nombre"]
        print("-- Elige uno de los números mostrados en el catálogo.")


class OperacionCancelada(Exception):
    """El usuario volvió al menú durante una selección de catálogo."""


def pedir_clave_con_prefijo(
    existentes: list[dict],
    campo_clave: str,
    prefijo_defecto: str,
    etiqueta: str = "registro",
    longitud_num: int = 4,
    max_len: int = 15,
) -> str:
    """
    Detecta el prefijo de las claves existentes (ej. 'FQ-', 'UM-', 'EN-', 'EA-', 'TN-', 'USR-'),
    sugiere el siguiente consecutivo y obliga a capturar el formato SIGLAS-DIGITOS.
    """
    claves_existentes = {str(fila[campo_clave]).strip().upper() for fila in existentes if fila.get(campo_clave)}
    prefijo = prefijo_defecto.upper()
    digitos_detectados = longitud_num

    for c in sorted(claves_existentes):
        m = re.match(r"^([A-Z]+-)(\d+)$", c)
        if m:
            prefijo = m.group(1)
            digitos_detectados = max(digitos_detectados, len(m.group(2)))
            break

    numeros = []
    for c in claves_existentes:
        if c.startswith(prefijo) and c[len(prefijo):].isdigit():
            numeros.append(int(c[len(prefijo):]))

    siguiente = max(numeros, default=0) + 1
    while f"{prefijo}{siguiente:0{digitos_detectados}d}" in claves_existentes:
        siguiente += 1
    sugerido = f"{prefijo}{siguiente:0{digitos_detectados}d}"

    print(f"\nClave nueva sugerida: {sugerido}")
    while True:
        entrada = input(
            f"Clave del NUEVO {etiqueta} [Enter = {sugerido}, 0 = cancelar]: "
        ).strip().upper()
        if entrada == "0":
            raise OperacionCancelada("Operación cancelada.")
        clave = entrada or sugerido
        if clave in claves_existentes:
            print("-- Esa clave ya está registrada. Escribe otra o presiona Enter para usar la sugerida.")
        elif len(clave) > max_len:
            print(f"-- La clave no puede superar {max_len} caracteres.")
        elif not clave.startswith(prefijo) or not clave[len(prefijo):].isdigit():
            print(f"-- La clave debe usar el formato obligatorio {sugerido} (prefijo '{prefijo}' seguido de números).")
        else:
            return clave


def cantidad_con_unidad(cantidad, unidad):
    """Presenta existencias con sus unidades, por ejemplo: 250.00 mg."""
    if cantidad is None:
        return "No registrado"
    try:
        cantidad_texto = f"{float(cantidad):,.2f}"
    except (ValueError, TypeError, OverflowError):
        cantidad_texto = str(cantidad)
    nombre_unidad = str(unidad or "")
    abreviatura = re.search(r"\(([^)]+)\)", nombre_unidad)
    if abreviatura:
        nombre_unidad = abreviatura.group(1)
    return f"{cantidad_texto} {nombre_unidad}".strip()


def datos_cantidad_unidad(filas, columnas):
    """Adapta cantidades del inventario sin modificar los resultados de las consultas."""
    filas = [dict(fila) for fila in filas]
    claves = [clave for _, clave in columnas]
    unidad = next((clave for clave in
                   ("unidad", "descripcion_unidad_medida", "unidad_medida")
                   if clave in claves), None)
    if not unidad:
        return columnas, filas
    campos_cantidad = {"disponible", "cantidad_disponible", "cantidadActual",
                       "cantidad_inicial", "cantidadInicial", "nivelMinimo",
                       "cantidad_minima", "cantidad_minima_establecida", "minimo",
                       "stock_actual", "cantidad_requerida"}
    nuevos = []
    for nombre, clave in columnas:
        if clave in campos_cantidad:
            nuevo_campo = f"{clave}__con_unidad"
            for fila in filas:
                fila[nuevo_campo] = cantidad_con_unidad(fila.get(clave), fila.get(unidad))
            nuevos.append((nombre + " (unidad)", nuevo_campo))
        else:
            nuevos.append((nombre, clave))
    return nuevos, filas


def mostrar_existentes(cursor, titulo, sql, columnas):
    """Muestra TODOS los registros existentes antes de capturar uno nuevo."""
    cursor.execute(sql)
    filas = cursor.fetchall()
    mostrar_tabla(titulo, columnas, filas)
    return filas


def unidad_de_lote(cursor, clave_lote):
    cursor.execute("""
        SELECT um.descripcion AS unidad, l.cantidadActual AS disponible
        FROM lote l
        JOIN nanomaterial nm ON nm.codigo = l.nanomaterial
        JOIN unidadMedida um ON um.codigo = COALESCE(l.unidadmedida, nm.unidadMedida)
        WHERE l.clave = %s
    """, (clave_lote,))
    return cursor.fetchone()


def elegir_catalogo(cursor, titulo, sql, columnas, campo_clave, etiqueta="registro", parametros=()):
    """Consulta un catálogo real de MySQL y permite elegir únicamente opciones existentes."""
    cursor.execute(sql, parametros)
    registros = cursor.fetchall()
    if not registros:
        raise OperacionCancelada(f"No hay elementos registrados en {titulo.lower()}.")
    numerados = [dict(numero=i, **r) for i, r in enumerate(registros, start=1)]
    mostradas = columnas
    if any(campo == "disponible" for _, campo in columnas) and any(campo == "unidad" for _, campo in columnas):
        for fila in numerados:
            fila["disponible_unidad"] = cantidad_con_unidad(fila.get("disponible"), fila.get("unidad"))
        mostradas = [("Disponible", "disponible_unidad") if campo == "disponible" else (titulo_col, campo)
                     for titulo_col, campo in columnas if campo != "unidad"]
    mostrar_tabla(titulo, [("Núm.", "numero")] + mostradas, numerados)
    while True:
        seleccion = input(f"Selecciona el número de {etiqueta} [0 para cancelar]: ").strip()
        if seleccion == "0":
            raise OperacionCancelada("Selección cancelada.")
        if seleccion.isdecimal() and 1 <= int(seleccion) <= len(registros):
            elegido = registros[int(seleccion) - 1]
            print(f"Seleccionado: {elegido[campo_clave]}")
            return elegido[campo_clave]
        print(f"-- Opción inválida. Elige un número del 1 al {len(registros)} o 0 para cancelar.")


def elegir_nanomaterial(cursor):
    return elegir_catalogo(
        cursor,
        "CATÁLOGO DE NANOMATERIALES",
        """SELECT nm.codigo, nm.nombre,
                  COALESCE((SELECT SUM(l.cantidadActual) FROM lote l
                            WHERE l.nanomaterial = nm.codigo), 0) AS disponible,
                  um.descripcion AS unidad
           FROM nanomaterial nm
           JOIN unidadMedida um ON um.codigo = nm.unidadMedida
           ORDER BY nm.codigo""",
        [("Código", "codigo"), ("Nombre", "nombre"),
         ("Disponible", "disponible"), ("Unidad", "unidad")],
        "codigo",
        "nanomaterial",
    )


def elegir_lote(cursor):
    return elegir_catalogo(
        cursor,
        "CATÁLOGO DE LOTES",
        """SELECT l.clave, n.nombre AS nanomaterial,
                  l.cantidadActual AS disponible, um.descripcion AS unidad
           FROM lote l
           JOIN nanomaterial n ON n.codigo = l.nanomaterial
           JOIN unidadMedida um ON um.codigo = COALESCE(l.unidadmedida, n.unidadMedida)
           ORDER BY l.clave""",
        [("Clave", "clave"), ("Material", "nanomaterial"),
         ("Disponible", "disponible"), ("Unidad", "unidad")],
        "clave",
        "lote",
    )


def elegir_experimento(cursor):
    return elegir_catalogo(
        cursor,
        "CATÁLOGO DE EXPERIMENTOS",
        "SELECT num, nombre FROM experimento_inv ORDER BY num",
        [("Experimento", "nombre")],
        "num",
        "experimento",
    )


def elegir_estado_alerta(cursor):
    return elegir_catalogo(
        cursor,
        "ESTADOS DE ALERTA",
        "SELECT clave, descripcion FROM edo_alerta ORDER BY clave",
        [("Clave", "clave"), ("Estado", "descripcion")],
        "clave",
        "estado",
    )


def mostrar_tabla(titulo: str, columnas: list, filas: list, ancho_maximo: int = 42) -> None:
    """Imprime registros en una tabla de consola con título azul."""
    filas = list(filas)
    columnas, filas = datos_cantidad_unidad(filas, columnas)
    imprimir_titulo(f"--- {titulo} ---")
    if not filas:
        print("No hay registros para mostrar.")
        return

    def convertir(valor):
        return "—" if valor is None else str(valor).replace("\t", " ")

    cabeceras = [nombre for nombre, _ in columnas]
    valores = [[convertir(fila.get(clave, "")) for _, clave in columnas] for fila in filas]
    anchos = [min(ancho_maximo, max(len(nombre), *(len(linea) for fila in valores
               for linea in fila[i].splitlines() or [""]))) for i, nombre in enumerate(cabeceras)]
    limite_consola = min(get_terminal_size(fallback=(110, 25)).columns, 120)
    longitud_total = sum(anchos) + 3 * len(anchos) + 1
    if longitud_total > limite_consola:
        mostrar_ficha(titulo, columnas, filas)
        return
    borde = "+-" + "-+-".join("-" * ancho for ancho in anchos) + "-+"

    def imprimir_celdas(celdas):
        bloques = []
        for texto, ancho in zip(celdas, anchos):
            lineas = []
            for parte in texto.splitlines() or [""]:
                lineas.extend(wrap(parte, width=ancho, break_long_words=True,
                                   break_on_hyphens=False) or [""])
            bloques.append(lineas)
        for n in range(max(map(len, bloques))):
            print("| " + " | ".join((bloque[n] if n < len(bloque) else "").ljust(ancho)
                                     for bloque, ancho in zip(bloques, anchos)) + " |")

    print(borde)
    imprimir_celdas(cabeceras)
    print(borde)
    for fila in valores:
        imprimir_celdas(fila)
    print(borde)
    print(f"Total de registros: {len(filas)}")


def mostrar_ficha(titulo: str, columnas: list, filas: list) -> None:
    """Muestra registros detallados en vertical con encabezados azules."""
    filas = list(filas)
    columnas, filas = datos_cantidad_unidad(filas, columnas)
    ancho = 65
    imprimir_titulo(f"{'=' * ancho}\n{titulo.center(ancho)}\n{'=' * ancho}")
    if not filas:
        print("No se encontraron registros.")
        return

    for numero, fila in enumerate(filas, 1):
        if len(filas) > 1:
            imprimir_titulo(f"REGISTRO {numero} DE {len(filas)}")
            print("-" * ancho)
        for etiqueta, clave in columnas:
            valor = fila.get(clave)
            texto = "No registrado" if valor is None else str(valor)
            prefijo = f"{etiqueta:<23}: "
            espacio = max(20, ancho - len(prefijo))
            partes = []
            for linea in texto.splitlines() or [""]:
                partes.extend(wrap(linea, width=espacio, break_long_words=True,
                                   break_on_hyphens=False) or [""])
            print(prefijo + partes[0])
            for parte in partes[1:]:
                print(" " * len(prefijo) + parte)
        print("-" * ancho)
    print(f"Total de registros: {len(filas)}")


# =============================================================
# CONSULTAS DE INVENTARIO, INVESTIGACIÓN Y OPERACIONES
# =============================================================
def ejecutar_consulta_tabla(titulo, sql, columnas, parametros=(), minimo=None, pausar=True):
    limpiar_pantalla()
    db = crear_db()
    cursor = None
    try:
        if not db.conectar():
            return
        cursor = db.conexion.cursor(dictionary=True)
        cursor.execute(sql, parametros)
        filas = cursor.fetchall()
        mostrar_tabla(titulo, columnas, filas)
        if minimo is not None and len(filas) < minimo:
            print(f"[AVISO] El catálogo contiene {len(filas)} registros; se recomienda contar con al menos {minimo}.")
    except Error as e:
        print(f"[Error al consultar {titulo}]: {e}")
    finally:
        if cursor:
            cursor.close()
        db.desconectar()
        if pausar:
            pausar_pantalla()


def consulta_catalogo_general():
    ejecutar_consulta_tabla(
        "CATÁLOGO GENERAL DE NANOMATERIALES",
        """
        SELECT nm.codigo AS codigo, nm.nombre AS nombre,
               tn.descripcion AS descripcion_tipo,
               um.descripcion AS descripcion_unidad_medida,
               COALESCE((SELECT GROUP_CONCAT(a.nombre ORDER BY a.nombre SEPARATOR ', ')
                         FROM nano_apli na JOIN aplicacion a ON a.num = na.aplicacion
                         WHERE na.nanomaterial = nm.codigo), 'Sin aplicación') AS aplicacion_principal,
               COALESCE((SELECT SUM(l.cantidadActual) FROM lote l
                         WHERE l.nanomaterial = nm.codigo), 0) AS cantidad_disponible,
               en.descripcion AS descripcion_estado
        FROM nanomaterial nm
        JOIN tipoNano tn ON tn.codigo = nm.tipoNano
        JOIN unidadMedida um ON um.codigo = nm.unidadMedida
        JOIN edo_nanomaterial en ON en.clave = nm.edo_nanomaterial
        ORDER BY nm.codigo
        """,
        [("Código", "codigo"), ("Nombre", "nombre"), ("Tipo", "descripcion_tipo"),
         ("Unidad", "descripcion_unidad_medida"), ("Aplicación", "aplicacion_principal"),
         ("Disponible", "cantidad_disponible"), ("Estado", "descripcion_estado")],
        minimo=15,
    )


def consulta_detalle_nanomaterial():
    """Permite elegir un nanomaterial de un catálogo antes de ver su ficha."""
    limpiar_pantalla()
    imprimir_titulo("--- FICHA DETALLADA DE NANOMATERIAL ---", salto_inicial=False)
    db = crear_db()
    cursor = None
    try:
        if not db.conectar():
            return
        cursor = db.conexion.cursor(dictionary=True)
        codigo = elegir_nanomaterial(cursor)

        limpiar_pantalla()
        cursor.execute(
            """
            SELECT nm.nombre AS nombre, nm.fechaRegistro AS fecha_registro,
                   um.descripcion AS descripcion_unidad_medida,
                   COALESCE((SELECT GROUP_CONCAT(a.descripcion ORDER BY a.nombre SEPARATOR '; ')
                             FROM nano_apli na JOIN aplicacion a ON a.num = na.aplicacion
                             WHERE na.nanomaterial = nm.codigo), 'Sin aplicación') AS descripcion_aplicacion,
                   l.clave AS numero_lote, l.fechaFabricacion AS fecha_fabricacion,
                   l.fechaVencimiento AS fecha_vencimiento,
                   l.nivelMinimo AS cantidad_minima_establecida,
                   l.cantidadActual AS cantidad_disponible,
                   ua.numEstante AS numero_estante_almacen
            FROM nanomaterial nm
            JOIN unidadMedida um ON um.codigo = nm.unidadMedida
            LEFT JOIN lote l ON l.nanomaterial = nm.codigo
            LEFT JOIN ubicacion_almacen ua ON ua.clave = l.ubicacion_almacen
            WHERE nm.codigo = %s
            ORDER BY l.clave
            """,
            (codigo,),
        )
        mostrar_ficha(
            "FICHA DETALLADA DEL NANOMATERIAL",
            [("Nombre", "nombre"), ("Fecha de registro", "fecha_registro"),
             ("Unidad de medida", "descripcion_unidad_medida"),
             ("Aplicación", "descripcion_aplicacion"), ("Número de lote", "numero_lote"),
             ("Fecha de fabricación", "fecha_fabricacion"),
             ("Fecha de vencimiento", "fecha_vencimiento"),
             ("Cantidad mínima", "cantidad_minima_establecida"),
             ("Cantidad disponible", "cantidad_disponible"),
             ("Número de estante", "numero_estante_almacen")],
            cursor.fetchall(),
        )
    except OperacionCancelada as e:
        print(f"-- {e}")
    except Error as e:
        print(f"[Error al consultar ficha del nanomaterial]: {e}")
    finally:
        if cursor:
            cursor.close()
        db.desconectar()
        pausar_pantalla()


def consulta_experimento_completo():
    limpiar_pantalla()
    imprimir_titulo("--- CONSULTAR INFORMACIÓN COMPLETA DE EXPERIMENTO ---", salto_inicial=False)
    db_catalogo = crear_db()
    cursor_catalogo = None
    try:
        if not db_catalogo.conectar():
            return
        cursor_catalogo = db_catalogo.conexion.cursor(dictionary=True)
        numero = elegir_experimento(cursor_catalogo)
    except OperacionCancelada as e:
        print(f"-- {e}")
        pausar_pantalla()
        return
    finally:
        if cursor_catalogo:
            cursor_catalogo.close()
        db_catalogo.desconectar()

    ejecutar_consulta_tabla(
        "DETALLE COMPLETO DEL EXPERIMENTO",
        """
        SELECT e.num AS numero_experimento, e.nombre AS nombre,
               e.descripcion AS descripcion, e.fechaInicio AS fecha_inicio,
               e.fechaFinal AS fecha_final,
               TRIM(CONCAT_WS(' ', u.nombrePila, u.primerApell, u.segApell)) AS nombre_usuario,
               lab.nombre AS nombre_laboratorio, nm.nombre AS nombre_nanomaterial,
               um.descripcion AS descripcion_unidad_medida,
               ein.cantidadReque AS cantidad_requerida
        FROM experimento_inv e
        JOIN laboratorio lab ON lab.num = e.laboratorio
        LEFT JOIN experInv_usuario eu ON eu.experimento_inv = e.num
        LEFT JOIN usuario u ON u.clave = eu.usuario
        LEFT JOIN expeInv_Nano ein ON ein.experimento_inv = e.num
        LEFT JOIN nanomaterial nm ON nm.codigo = ein.nanomaterial
        LEFT JOIN unidadMedida um ON um.codigo = nm.unidadMedida
        WHERE e.num = %s
        ORDER BY nm.codigo, u.clave
        """,
        [("Exp.", "numero_experimento"), ("Nombre", "nombre"),
         ("Descripción", "descripcion"), ("Inicio", "fecha_inicio"),
         ("Final", "fecha_final"), ("Investigador", "nombre_usuario"),
         ("Laboratorio", "nombre_laboratorio"), ("Nanomaterial", "nombre_nanomaterial"),
         ("Unidad", "descripcion_unidad_medida"), ("Cantidad requerida", "cantidad_requerida")],
        (numero,),
        pausar=False,
    )
    db = crear_db()
    if db.conectar():
        cur = db.conexion.cursor()
        try:
            cur.execute("SELECT COUNT(DISTINCT nanomaterial) FROM expeInv_Nano WHERE experimento_inv = %s", (numero,))
            cantidad = cur.fetchone()[0]
            if cantidad < 5:
                print(f"[AVISO] El experimento tiene {cantidad} nanomaterial(es); se recomiendan al menos 5.")
        finally:
            cur.close()
            db.desconectar()
    pausar_pantalla()


def consulta_nanomateriales_por_aplicacion():
    ejecutar_consulta_tabla(
        "NANOMATERIALES POR APLICACIÓN",
        """
        SELECT a.nombre AS nombre_aplicacion,
               a.descripcion AS descripcion_aplicacion,
               nm.nombre AS nombre_nanomaterial,
               um.descripcion AS descripcion_unidad_medida
        FROM aplicacion a
        JOIN nano_apli na ON na.aplicacion = a.num
        JOIN nanomaterial nm ON nm.codigo = na.nanomaterial
        JOIN unidadMedida um ON um.codigo = nm.unidadMedida
        ORDER BY a.nombre, nm.nombre
        """,
        [("Aplicación", "nombre_aplicacion"), ("Descripción", "descripcion_aplicacion"),
         ("Nanomaterial", "nombre_nanomaterial"), ("Unidad", "descripcion_unidad_medida")],
    )


def consulta_alertas_pendientes():
    ejecutar_consulta_tabla(
        "ALERTAS DE INVENTARIO PENDIENTES",
        """
        SELECT ai.num AS numero, ai.lote AS lote,
               nm.nombre AS nombre_nanomaterial,
               ea.descripcion AS descripcion_tipo_alerta,
               l.cantidadActual AS cantidad_disponible,
               l.nivelMinimo AS cantidad_minima,
               um.descripcion AS unidad,
               ai.fechaGeneracion AS fecha_generacion_alerta
        FROM alertaInventario ai
        JOIN edo_alerta ea ON ea.clave = ai.edo_alerta
        JOIN lote l ON l.clave = ai.lote
        JOIN nanomaterial nm ON nm.codigo = l.nanomaterial
        JOIN unidadMedida um ON um.codigo = COALESCE(l.unidadmedida, nm.unidadMedida)
        WHERE ai.fechaResolucion IS NULL OR ea.clave = 'EA-0001'
        ORDER BY ai.fechaGeneracion DESC, ai.num
        """,
        [("Alerta", "numero"), ("Lote", "lote"),
         ("Nanomaterial", "nombre_nanomaterial"), ("Tipo/estado", "descripcion_tipo_alerta"),
         ("Disponible", "cantidad_disponible"), ("Unidad", "unidad"),
         ("Mínimo", "cantidad_minima"), ("Generación", "fecha_generacion_alerta")],
    )


def validar_cantidad(valor: float, *, permitir_cero: bool = False) -> float:
    if not isfinite(valor) or valor < 0 or (not permitir_cero and valor == 0):
        raise ValueError("La cantidad debe ser un número válido "
                         + ("mayor o igual a cero." if permitir_cero else "mayor que cero."))
    return valor


def confirmar_accion(mensaje: str) -> bool:
    while True:
        resp = input(f"{mensaje} (s/n): ").strip().lower()
        if resp in ("s", "si", "sí"):
            return True
        if resp in ("n", "no"):
            print("Operación cancelada.")
            return False
        print("-- Responde con 's' para confirmar o 'n' para cancelar.")


def registrar_bitacora(cursor, clave_usuario: str, descripcion: str) -> int:
    cursor.execute("SELECT COALESCE(MAX(clave), 0) + 1 AS nueva_clave FROM bitacora")
    nueva_clave = cursor.fetchone()["nueva_clave"]
    ahora = datetime.now()
    cursor.execute(
        """
        INSERT INTO bitacora (clave, fecha, hora, descripcion, usuario)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (nueva_clave, ahora.strftime("%Y-%m-%d"), ahora.strftime("%H:%M:%S"), descripcion, clave_usuario),
    )
    return nueva_clave


class Usuario(ABC):

    def __init__(
        self,
        clave: str,
        nombre_pila: str,
        primer_apell: str,
        seg_apell: Optional[str] = None,
        fecha_registro: Optional[str] = None,
        contraseña: str = "",
    ):
        self.clave = clave
        self.nombre_pila = nombre_pila
        self.primer_apell = primer_apell
        self.seg_apell = seg_apell
        self.fecha_registro = fecha_registro
        self.contraseña = contraseña

    @property
    def nombre_completo(self) -> str:
        apellidos = f"{self.primer_apell} {self.seg_apell or ''}".strip()
        return f"{self.nombre_pila} {apellidos}".strip()

    @abstractmethod
    def obtener_rol(self) -> str:
        pass

    @abstractmethod
    def mostrar_menu(self) -> None:
        pass


class Investigador(Usuario):

    def __init__(
        self,
        clave: str,
        nombre_pila: str,
        primer_apell: str,
        seg_apell: Optional[str] = None,
        fecha_registro: Optional[str] = None,
        contraseña: str = "",
        area_investigacion: str = "Nanociencia aplicada",
        grado_academico: str = "Maestría / Doctorado",
    ):
        super().__init__(clave, nombre_pila, primer_apell, seg_apell, fecha_registro, contraseña)
        self.area_investigacion = area_investigacion
        self.grado_academico = grado_academico

    def obtener_rol(self) -> str:
        return "Investigador"

    def mostrar_menu(self) -> None:
        while True:
            limpiar_pantalla()
            imprimir_titulo("===== MENÚ INVESTIGADOR =====", salto_inicial=False)
            print(f"Sesión activa: {self.nombre_completo} ({self.clave})\n")
            print("1. Consultar catálogo de nanomateriales")
            print("2. Registrar experimento")
            print("3. Solicitar material para un experimento")
            print("4. Consultar mis experimentos")
            print("5. Consultar lotes")
            print("6. Ver mi historial")
            print("7. Ver ficha detallada de un nanomaterial")
            print("8. Consultar información completa de un experimento")
            print("9. Buscar nanomateriales por aplicación")
            print("0. Cerrar sesión")
            opcion = input("\nOpción: ").strip()
            acciones = {
                "1": self.consultar_nanomateriales,
                "2": self.registrar_experimento,
                "3": self.solicitar_material,
                "4": self.consultar_mis_experimentos,
                "5": self.consultar_lote,
                "6": self.ver_historial,
                "7": consulta_detalle_nanomaterial,
                "8": consulta_experimento_completo,
                "9": consulta_nanomateriales_por_aplicacion,
            }
            if opcion == "0":
                if confirmar_accion("¿Deseas cerrar la sesión actual?"):
                    break
            elif opcion in acciones:
                acciones[opcion]()
            else:
                print("-- Opción no válida.")
                pausar_pantalla()

    def consultar_nanomateriales(self) -> None:
        consulta_catalogo_general()

    def registrar_experimento(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute("SELECT num, nombre FROM laboratorio ORDER BY num")
            labs = cursor.fetchall()
            if not labs:
                print("-- No hay laboratorios registrados.")
                return

            imprimir_titulo("--- REGISTRAR EXPERIMENTO ---", salto_inicial=False)
            mostrar_existentes(
                cursor,
                "EXPERIMENTOS YA REGISTRADOS",
                "SELECT num, nombre, fechaInicio FROM experimento_inv ORDER BY num",
                [("Núm.", "num"), ("Nombre", "nombre"), ("Inicio", "fechaInicio")],
            )
            cursor.execute("SELECT COALESCE(MAX(num), 0) + 1 AS siguiente_num FROM experimento_inv")
            num_exp = cursor.fetchone()["siguiente_num"]
            nombre = input("\nNombre del experimento: ").strip()
            descripcion = input("Descripción: ").strip()
            fecha_inicio = input("Fecha inicio (YYYY-MM-DD) [Enter para hoy]: ").strip()
            if not fecha_inicio:
                fecha_inicio = datetime.now().strftime("%Y-%m-%d")
            fecha_fin = input("Fecha final estimada (YYYY-MM-DD) [opcional]: ").strip() or None

            id_lab = elegir_catalogo(
                cursor,
                "LABORATORIOS DISPONIBLES",
                "SELECT num, nombre FROM laboratorio ORDER BY num",
                [("Nombre", "nombre")],
                "num",
                "laboratorio",
            )

            cursor.execute("""
                SELECT nm.codigo, nm.nombre, um.descripcion AS unidad,
                       COALESCE((SELECT SUM(l.cantidadActual) FROM lote l
                                 WHERE l.nanomaterial = nm.codigo), 0) AS disponible
                FROM nanomaterial nm
                JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                ORDER BY nm.codigo
            """)
            materiales = cursor.fetchall()
            if len(materiales) < 5:
                print("-- Debe haber al menos 5 nanomateriales registrados antes de crear el experimento.")
                return
            disponibles = list(materiales)
            requeridos = {}
            print("\nSelecciona al menos 5 nanomateriales diferentes para el experimento.")
            while True:
                numerados = [dict(numero=i, **m) for i, m in enumerate(disponibles, 1)]
                mostrar_tabla(
                    "NANOMATERIALES PARA EL EXPERIMENTO",
                    [("Núm.", "numero"), ("Código", "codigo"), ("Nombre", "nombre"),
                     ("Disponible", "disponible"), ("Unidad", "unidad")],
                    numerados,
                )
                eleccion = input(f"Número de material #{len(requeridos) + 1} [0 para terminar]: ").strip()
                if eleccion == "0":
                    if len(requeridos) >= 5:
                        break
                    print("-- Debes agregar al menos 5 nanomateriales distintos.")
                    continue
                if not eleccion.isdecimal() or not (1 <= int(eleccion) <= len(disponibles)):
                    print("-- Selecciona un número válido del catálogo.")
                    continue
                material = disponibles[int(eleccion) - 1]
                codigo = material["codigo"]
                try:
                    cantidad = validar_cantidad(float(input(
                        f"Cantidad requerida ({material['unidad']}): ").strip()))
                except ValueError:
                    print("-- Ingresa una cantidad numérica mayor que cero.")
                    continue
                requeridos[codigo] = cantidad
                disponibles.pop(int(eleccion) - 1)
                if len(requeridos) >= 5:
                    print("Puedes agregar otro material o escribir 0 para terminar.")

            print(
                f"\nResumen -> Exp #{num_exp}: '{nombre}' | Lab: {id_lab} | "
                f"Inicio: {fecha_inicio} | Responsable: {self.clave}"
            )
            if not confirmar_accion("¿Confirmar registro del experimento?"):
                return

            iniciar_transaccion_segura(db)
            cursor.execute(
                """
                INSERT INTO experimento_inv (num, fechaInicio, fechaFinal, nombre, descripcion, laboratorio)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (num_exp, fecha_inicio, fecha_fin, nombre, descripcion, id_lab),
            )
            cursor.execute(
                """
                INSERT INTO experInv_usuario (usuario, experimento_inv)
                VALUES (%s, %s)
                """,
                (self.clave, num_exp),
            )
            cursor.executemany(
                "INSERT INTO expeInv_Nano (nanomaterial, experimento_inv, cantidadReque) VALUES (%s, %s, %s)",
                [(codigo, num_exp, cantidad) for codigo, cantidad in requeridos.items()],
            )
            registrar_bitacora(
                cursor,
                self.clave,
                f"Registró el experimento {num_exp} '{nombre}' en el laboratorio {id_lab}.",
            )
            db.conexion.commit()
            print(f"Experimento #{num_exp} registrado correctamente.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("-- Entrada numérica no válida.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al registrar experimento]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def solicitar_material(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            imprimir_titulo("--- SOLICITAR MATERIAL PARA EXPERIMENTO ---", salto_inicial=False)

            cursor.execute(
                """
                SELECT e.num, e.nombre
                FROM experimento_inv e
                INNER JOIN experInv_usuario eu ON e.num = eu.experimento_inv
                WHERE eu.usuario = %s
                ORDER BY e.num
                """,
                (self.clave,),
            )
            mis_exps = cursor.fetchall()
            if not mis_exps:
                print("No hay experimentos registrados.")
                return

            num_exp = elegir_catalogo(
                cursor,
                f"MIS EXPERIMENTOS ({self.nombre_completo.upper()})",
                """
                SELECT e.num, e.nombre
                FROM experimento_inv e
                INNER JOIN experInv_usuario eu ON e.num = eu.experimento_inv
                WHERE eu.usuario = %s
                ORDER BY e.num
                """,
                [("Experimento", "nombre")],
                "num",
                "experimento",
                parametros=(self.clave,),
            )

            cursor.execute(
                "SELECT DISTINCT nanomaterial FROM expeInv_Nano WHERE experimento_inv = %s",
                (num_exp,),
            )
            existentes_exp = {fila["nanomaterial"] for fila in cursor.fetchall()}

            cursor.execute(
                """
                SELECT
                    nm.codigo,
                    nm.nombre,
                    COALESCE(SUM(l.cantidadActual), 0) AS disponible,
                    um.descripcion AS unidad
                FROM nanomaterial nm
                INNER JOIN unidadMedida um ON nm.unidadMedida = um.codigo
                LEFT JOIN lote l ON nm.codigo = l.nanomaterial
                GROUP BY nm.codigo, nm.nombre, um.descripcion
                HAVING disponible > 0
                ORDER BY nm.codigo
                """
            )
            disponibles = cursor.fetchall()
            if not disponibles:
                print("-- No hay nanomateriales con existencias disponibles para solicitar.")
                return

            solicitados = {}
            total_en_exp = len(existentes_exp)
            faltantes_minimo = max(0, 5 - total_en_exp)
            if faltantes_minimo > 0 and len(disponibles) < faltantes_minimo:
                print(
                    f"-- Este experimento tiene {total_en_exp} material(es) y necesita al menos 5, "
                    f"pero solo hay {len(disponibles)} nanomaterial(es) disponibles en inventario."
                )
                return

            print(
                f"\nEste experimento tiene actualmente {total_en_exp} nanomaterial(es) distinto(s). "
                "Debe contar con un mínimo de 5."
            )

            while True:
                if not disponibles:
                    print("-- Ya no quedan más nanomateriales disponibles por agregar.")
                    break

                numerados = []
                for i, mat in enumerate(disponibles, start=1):
                    fila_tabla = dict(mat)
                    fila_tabla["numero"] = i
                    fila_tabla["disp_unidad"] = cantidad_con_unidad(mat["disponible"], mat["unidad"])
                    numerados.append(fila_tabla)

                mostrar_tabla(
                    "NANOMATERIALES DISPONIBLES PARA SOLICITAR",
                    [("Núm.", "numero"), ("Código", "codigo"),
                     ("Nombre", "nombre"), ("Disponible", "disp_unidad")],
                    numerados,
                )

                total_actual = len(existentes_exp | set(solicitados.keys()))
                print(f"Materiales distintos en el experimento: {total_actual} (mínimo requerido: 5)")
                prompt_opcion = (
                    "Selecciona el número de nanomaterial [0 para terminar]: "
                    if total_actual >= 5 and solicitados
                    else "Selecciona el número de nanomaterial [0 para cancelar]: "
                )
                eleccion = input(prompt_opcion).strip()

                if eleccion == "0":
                    if total_actual >= 5 and solicitados:
                        break
                    if not solicitados:
                        raise OperacionCancelada("Solicitud cancelada.")
                    print(f"-- Debes completar al menos 5 nanomateriales distintos (llevas {total_actual}).")
                    continue

                if not eleccion.isdecimal() or not (1 <= int(eleccion) <= len(disponibles)):
                    print(f"-- Opción inválida. Elige un número del 1 al {len(disponibles)}.")
                    continue

                indice = int(eleccion) - 1
                mat = disponibles[indice]
                disponible = float(mat["disponible"])
                unidad = mat["unidad"]

                while True:
                    try:
                        cantidad = float(
                            input(f"Cantidad requerida de {mat['nombre']} ({unidad}) "
                                  f"[disponible: {disponible} {unidad}]: ").strip()
                        )
                    except ValueError:
                        print("-- Ingresa un valor numérico válido.")
                        continue
                    if not isfinite(cantidad) or cantidad <= 0:
                        print("-- La cantidad debe ser mayor a 0.")
                    elif cantidad > disponible:
                        print(f"-- Solo hay {disponible} {unidad} disponibles de {mat['codigo']}.")
                    else:
                        break

                solicitados[mat["codigo"]] = (mat["nombre"], cantidad, unidad)
                disponibles.pop(indice)

                total_actual = len(existentes_exp | set(solicitados.keys()))
                if total_actual < 5:
                    print(f"-- Agregado. Faltan {5 - total_actual} nanomaterial(es) más para alcanzar el mínimo de 5.")
                else:
                    if not disponibles:
                        print("-- Has alcanzado el mínimo y no quedan más nanomateriales disponibles.")
                        break
                    if not confirmar_accion("Ya cuentas con al menos 5 nanomateriales. ¿Deseas agregar otro nanomaterial?"):
                        break

            if not solicitados:
                return

            print(f"\nResumen de solicitud para el experimento #{num_exp}:")
            for cod, (nom, cant, uni) in solicitados.items():
                print(f"  - {cod} ({nom}): {cant} {uni}")

            if not confirmar_accion("¿Confirmar solicitud de materiales?"):
                return

            iniciar_transaccion_segura(db)
            for codigo_nm, (_, cantidad, unidad) in solicitados.items():
                cursor.execute(
                    """
                    INSERT INTO expeInv_Nano (nanomaterial, experimento_inv, cantidadReque)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE cantidadReque = cantidadReque + VALUES(cantidadReque)
                    """,
                    (codigo_nm, num_exp, cantidad),
                )
                registrar_bitacora(
                    cursor,
                    self.clave,
                    f"Solicitó {cantidad} {unidad} de {codigo_nm} para el experimento {num_exp}.",
                )
            db.conexion.commit()
            print(f"Solicitud registrada correctamente ({len(solicitados)} material(es)) para el experimento #{num_exp}.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al solicitar material]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def consultar_mis_experimentos(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT
                    e.num,
                    e.nombre,
                    e.fechaInicio,
                    e.fechaFinal,
                    lab.nombre AS laboratorio
                FROM experimento_inv e
                INNER JOIN experInv_usuario eu ON e.num = eu.experimento_inv
                INNER JOIN laboratorio lab ON e.laboratorio = lab.num
                WHERE eu.usuario = %s
                ORDER BY e.num
                """,
                (self.clave,),
            )
            exps = cursor.fetchall()
            mostrar_tabla(
                f"EXPERIMENTOS DE {self.nombre_completo.upper()}",
                [("Núm.", "num"), ("Nombre", "nombre"), ("Laboratorio", "laboratorio"),
                 ("Inicio", "fechaInicio"), ("Fin", "fechaFinal")],
                exps,
            )
        except Error as e:
            print(f"[Error al consultar experimentos]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def consultar_lote(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- CONSULTA DE LOTES ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            clave_lote = elegir_lote(cursor)
            limpiar_pantalla()
            cursor.execute(
                """
                SELECT
                    l.clave,
                    nm.nombre AS nanomaterial,
                    l.cantidadInicial,
                    l.cantidadActual,
                    l.nivelMinimo,
                    um.descripcion AS unidad_medida,
                    l.fechaIngreso,
                    l.fechaFabricacion,
                    l.fechaVencimiento,
                    l.ubicacion_almacen
                FROM lote l
                INNER JOIN nanomaterial nm ON l.nanomaterial = nm.codigo
                INNER JOIN unidadMedida um ON COALESCE(l.unidadmedida, nm.unidadMedida) = um.codigo
                WHERE l.clave = %s
                """,
                (clave_lote,),
            )
            lote = cursor.fetchone()
            if not lote:
                print(f"[!] Lote {clave_lote} no encontrado.")
                return
            mostrar_tabla(
                "DETALLE DEL LOTE",
                [("Clave", "clave"), ("Nanomaterial", "nanomaterial"),
                 ("Inicial", "cantidadInicial"), ("Actual", "cantidadActual"),
                 ("Mínimo", "nivelMinimo"), ("Unidad", "unidad_medida"),
                 ("Ingreso", "fechaIngreso"), ("Fabricación", "fechaFabricacion"),
                 ("Vencimiento", "fechaVencimiento"), ("Ubicación", "ubicacion_almacen")],
                [lote],
            )
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            print(f"[Error al consultar lote]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def ver_historial(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT clave, fecha, hora, descripcion
                FROM bitacora
                WHERE usuario = %s
                ORDER BY clave DESC
                """,
                (self.clave,),
            )
            registros = cursor.fetchall()
            mostrar_tabla(
                f"HISTORIAL DE {self.nombre_completo.upper()}",
                [("Clave", "clave"), ("Fecha", "fecha"), ("Hora", "hora"),
                 ("Descripción", "descripcion")],
                registros,
            )
        except Error as e:
            print(f"[Error al consultar historial]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()


class MovimientoStock(ABC):

    def __init__(self, clave_lote: str, cantidad: float, usuario_clave: str, descripcion: str):
        self.clave_lote = clave_lote
        self.cantidad = validar_cantidad(cantidad, permitir_cero=(self.__class__.__name__ == "AjusteStock"))
        self.usuario_clave = usuario_clave
        self.descripcion = descripcion

    @abstractmethod
    def ejecutar(self, cursor) -> str:
        pass


class EntradaStock(MovimientoStock):

    def ejecutar(self, cursor) -> str:
        cursor.execute(
            """
            SELECT cantidadActual, ubicacion_almacen
            FROM lote
            WHERE clave = %s
            """,
            (self.clave_lote,),
        )
        lote = cursor.fetchone()
        if not lote:
            raise ValueError(f"El lote {self.clave_lote} no existe.")

        nueva_cant = float(lote["cantidadActual"]) + self.cantidad
        ubicacion = lote["ubicacion_almacen"]
        cursor.execute(
            "UPDATE lote SET cantidadActual = %s WHERE clave = %s",
            (nueva_cant, self.clave_lote),
        )
        if ubicacion:
            cursor.execute(
                """
                UPDATE ubicacionAlm_lote
                SET stock = %s
                WHERE lote = %s AND ubicacion_almacen = %s
                """,
                (nueva_cant, self.clave_lote, ubicacion),
            )

        id_bitacora = registrar_bitacora(
            cursor,
            self.usuario_clave,
            f"Entrada de {self.cantidad} en lote {self.clave_lote}: {self.descripcion}",
        )
        ahora = datetime.now()
        cursor.execute(
            """
            INSERT INTO movimientoInven
            (fecha, hora, descripcion, cantidadMovida, bitacora, lote, tipoMovimiento, ubicacion_almacen, usuario, experimento_inv)
            VALUES (%s, %s, %s, %s, %s, %s, 'Entrada', %s, %s, NULL)
            """,
            (
                ahora.strftime("%Y-%m-%d"),
                ahora.strftime("%H:%M:%S"),
                self.descripcion,
                self.cantidad,
                id_bitacora,
                self.clave_lote,
                ubicacion,
                self.usuario_clave,
            ),
        )
        return f"Entrada registrada. Nueva existencia en {self.clave_lote}: {nueva_cant}."


class SalidaStock(MovimientoStock):

    def __init__(
        self,
        clave_lote: str,
        cantidad: float,
        usuario_clave: str,
        descripcion: str,
        experimento_num: Optional[int] = None,
    ):
        super().__init__(clave_lote, cantidad, usuario_clave, descripcion)
        self.experimento_num = experimento_num

    def ejecutar(self, cursor) -> str:
        cursor.execute(
            """
            SELECT cantidadActual, nivelMinimo, ubicacion_almacen
            FROM lote
            WHERE clave = %s
            """,
            (self.clave_lote,),
        )
        lote = cursor.fetchone()
        if not lote:
            raise ValueError(f"El lote {self.clave_lote} no existe.")

        actual = float(lote["cantidadActual"])
        minimo = float(lote["nivelMinimo"])
        ubicacion = lote["ubicacion_almacen"]

        if self.cantidad > actual:
            raise ValueError(f"Cantidad ({self.cantidad}) supera la existencia actual ({actual}).")

        nueva_cant = actual - self.cantidad
        cursor.execute(
            "UPDATE lote SET cantidadActual = %s WHERE clave = %s",
            (nueva_cant, self.clave_lote),
        )
        if ubicacion:
            cursor.execute(
                """
                UPDATE ubicacionAlm_lote
                SET stock = %s
                WHERE lote = %s AND ubicacion_almacen = %s
                """,
                (nueva_cant, self.clave_lote, ubicacion),
            )

        id_bitacora = registrar_bitacora(
            cursor,
            self.usuario_clave,
            f"Salida de {self.cantidad} del lote {self.clave_lote} ({self.descripcion}).",
        )
        ahora = datetime.now()
        cursor.execute(
            """
            INSERT INTO movimientoInven
            (fecha, hora, descripcion, cantidadMovida, bitacora, lote, tipoMovimiento, ubicacion_almacen, usuario, experimento_inv)
            VALUES (%s, %s, %s, %s, %s, %s, 'Salida', %s, %s, %s)
            """,
            (
                ahora.strftime("%Y-%m-%d"),
                ahora.strftime("%H:%M:%S"),
                self.descripcion,
                self.cantidad,
                id_bitacora,
                self.clave_lote,
                ubicacion,
                self.usuario_clave,
                self.experimento_num,
            ),
        )

        mensaje = f"Salida registrada. Existencia actual de {self.clave_lote}: {nueva_cant}."
        if nueva_cant < minimo:
            cursor.execute(
                """
                INSERT INTO alertaInventario (fechaGeneracion, fechaResolucion, lote, edo_alerta)
                VALUES (%s, NULL, %s, 'EA-0001')
                """,
                (ahora.strftime("%Y-%m-%d"), self.clave_lote),
            )
            registrar_bitacora(
                cursor,
                self.usuario_clave,
                f"Alerta generada: el lote {self.clave_lote} quedó por debajo del mínimo ({minimo}).",
            )
            mensaje += f"\n-- El lote {self.clave_lote} quedó por debajo del nivel mínimo ({minimo}). Se generó una alerta."
        return mensaje


class AjusteStock(MovimientoStock):

    def __init__(self, clave_lote: str, cantidad_real: float, usuario_clave: str, motivo: str):
        if not motivo.strip():
            raise ValueError("El motivo del ajuste es obligatorio.")
        super().__init__(clave_lote, cantidad_real, usuario_clave, motivo.strip())
        self.cantidad_real = validar_cantidad(cantidad_real, permitir_cero=True)
        self.motivo = motivo.strip()

    def ejecutar(self, cursor) -> str:
        cursor.execute(
            """
            SELECT cantidadActual, ubicacion_almacen
            FROM lote
            WHERE clave = %s
            """,
            (self.clave_lote,),
        )
        lote = cursor.fetchone()
        if not lote:
            raise ValueError(f"El lote {self.clave_lote} no existe.")

        actual = float(lote["cantidadActual"])
        diferencia = self.cantidad_real - actual
        ubicacion = lote["ubicacion_almacen"]
        tipo_mov = "Ajuste positivo" if diferencia >= 0 else "Ajuste negativo"

        cursor.execute(
            "UPDATE lote SET cantidadActual = %s WHERE clave = %s",
            (self.cantidad_real, self.clave_lote),
        )
        if ubicacion:
            cursor.execute(
                """
                UPDATE ubicacionAlm_lote
                SET stock = %s
                WHERE lote = %s AND ubicacion_almacen = %s
                """,
                (self.cantidad_real, self.clave_lote, ubicacion),
            )

        id_bitacora = registrar_bitacora(
            cursor,
            self.usuario_clave,
            f"Ajuste en lote {self.clave_lote} (dif: {diferencia:+.2f}). Motivo: {self.motivo}",
        )
        ahora = datetime.now()
        cursor.execute(
            """
            INSERT INTO movimientoInven
            (fecha, hora, descripcion, cantidadMovida, bitacora, lote, tipoMovimiento, ubicacion_almacen, usuario, experimento_inv)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NULL)
            """,
            (
                ahora.strftime("%Y-%m-%d"),
                ahora.strftime("%H:%M:%S"),
                self.motivo,
                abs(diferencia),
                id_bitacora,
                self.clave_lote,
                tipo_mov,
                ubicacion,
                self.usuario_clave,
            ),
        )
        return f"Ajuste registrado. Existencia actualizada a {self.cantidad_real}."


def procesar_movimiento_polimorfico(movimiento: MovimientoStock) -> None:
    db = crear_db()
    cursor = None
    try:
        if not db.conectar():
            return
        cursor = db.conexion.cursor(dictionary=True)
        iniciar_transaccion_segura(db)
        resultado = movimiento.ejecutar(cursor)
        db.conexion.commit()
        print(resultado)
    except ValueError as e:
        if db.conexion:
            db.conexion.rollback()
        print(f"[!] {e}")
    except Error as e:
        if db.conexion:
            db.conexion.rollback()
        print(f"[Error MySQL en movimiento]: {e}")
    except Exception as e:
        if db.conexion:
            db.conexion.rollback()
        print(f"[Error inesperado]: {e}")
    finally:
        if cursor:
            cursor.close()
        db.desconectar()


class Tecnico(Usuario):

    def __init__(
        self,
        clave: str,
        nombre_pila: str,
        primer_apell: str,
        seg_apell: Optional[str] = None,
        fecha_registro: Optional[str] = None,
        contraseña: str = "",
        turno: str = "matutino",
        certificacion_segura: bool = True,
    ):
        super().__init__(clave, nombre_pila, primer_apell, seg_apell, fecha_registro, contraseña)
        self.turno = turno
        self.certificacion_segura = certificacion_segura

    def obtener_rol(self) -> str:
        return "Técnico"

    def mostrar_menu(self) -> None:
        while True:
            limpiar_pantalla()
            imprimir_titulo("===== MENÚ TÉCNICO =====", salto_inicial=False)
            print(f"Sesión activa: {self.nombre_completo} ({self.clave})\n")
            print("1. Registrar nanomaterial")
            print("2. Modificar nanomaterial")
            print("3. Actualizar estado de un material")
            print("4. Registrar lote")
            print("5. Registrar entrada")
            print("6. Registrar salida")
            print("7. Registrar ajuste")
            print("8. Consultar y atender alertas")
            print("9. Registrar alerta de inventario")
            print("10. Consultar catálogo de nanomateriales")
            print("11. Ver ficha detallada de un nanomaterial")
            print("12. Buscar nanomateriales por aplicación")
            print("0. Cerrar sesión")
            opcion = input("\nOpción: ").strip()
            acciones = {
                "1": self.registrar_nanomaterial,
                "2": self.modificar_nanomaterial,
                "3": self.actualizar_estado_material,
                "4": self.registrar_lote,
                "5": self.registrar_entrada,
                "6": self.registrar_salida,
                "7": self.registrar_ajuste,
                "8": self.atender_alertas,
                "9": self.registrar_alerta,
                "10": consulta_catalogo_general,
                "11": consulta_detalle_nanomaterial,
                "12": consulta_nanomateriales_por_aplicacion,
            }
            if opcion == "0":
                if confirmar_accion("¿Deseas cerrar la sesión actual?"):
                    break
            elif opcion in acciones:
                acciones[opcion]()
            else:
                print("-- Opción no válida.")
                pausar_pantalla()

    def _mostrar_lista_nanomateriales(self, cursor) -> None:
        cursor.execute(
            """
            SELECT nm.codigo, nm.nombre, nm.porcentajePureza, en.descripcion AS estado,
                   um.descripcion AS unidad,
                   COALESCE((SELECT SUM(l.cantidadActual) FROM lote l
                             WHERE l.nanomaterial = nm.codigo), 0) AS disponible
            FROM nanomaterial nm
            INNER JOIN edo_nanomaterial en ON nm.edo_nanomaterial = en.clave
            INNER JOIN unidadMedida um ON um.codigo = nm.unidadMedida
            ORDER BY nm.codigo
            """
        )
        filas = cursor.fetchall()
        mostrar_tabla(
            "LISTA DE NANOMATERIALES",
            [("Código", "codigo"), ("Nombre", "nombre"),
             ("Pureza (%)", "porcentajePureza"), ("Estado", "estado"),
             ("Disponible", "disponible"), ("Unidad", "unidad")],
            filas,
        )

    def registrar_nanomaterial(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- REGISTRAR NANOMATERIAL ---", salto_inicial=False)
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            cursor.execute("""
                SELECT nm.codigo, nm.nombre, um.descripcion AS unidad,
                       COALESCE((SELECT SUM(l.cantidadActual) FROM lote l
                                 WHERE l.nanomaterial = nm.codigo), 0) AS disponible
                FROM nanomaterial nm
                JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                ORDER BY nm.codigo
            """)
            existentes = cursor.fetchall()
            if existentes:
                print(f"\nSe encontraron {len(existentes)} nanomateriales registrados. "
                      "Revisa la lista antes de crear uno nuevo:")
                mostrar_tabla(
                    "CATÁLOGO COMPLETO DE NANOMATERIALES REGISTRADOS",
                    [("Código", "codigo"), ("Nombre", "nombre"),
                     ("Disponible", "disponible"), ("Unidad", "unidad")],
                    existentes,
                )
            else:
                print("\nTodavía no hay nanomateriales registrados.")

            codigo = pedir_clave_con_prefijo(
                existentes, "codigo", "NM-", etiqueta="nanomaterial"
            )

            nombre = input("Nombre del nuevo nanomaterial: ").strip()
            if not nombre:
                raise OperacionCancelada("El nombre no puede estar vacío.")
            nombres_existentes = {str(fila["nombre"]).strip().casefold() for fila in existentes}
            if nombre.casefold() in nombres_existentes:
                print("-- Aviso: ya existe un nanomaterial con ese nombre. Comprueba que no sea un duplicado.")
                if not confirmar_accion("¿Deseas continuar de todas formas?"):
                    raise OperacionCancelada("Registro cancelado.")
            pureza = float(input("Porcentaje de pureza (ej. 99.0): ").strip())
            if not isfinite(pureza) or not 0 <= pureza <= 100:
                raise ValueError("La pureza debe estar entre 0 y 100.")
            tipo_nano = elegir_catalogo(
                cursor, "TIPOS DE NANOMATERIAL",
                "SELECT codigo, descripcion FROM tipoNano ORDER BY codigo",
                [("Código", "codigo"), ("Descripción", "descripcion")], "codigo", "tipo",
            )
            unidad = elegir_catalogo(
                cursor, "UNIDADES DE MEDIDA",
                "SELECT codigo, descripcion FROM unidadMedida ORDER BY codigo",
                [("Código", "codigo"), ("Descripción", "descripcion")], "codigo", "unidad",
            )
            estado = elegir_catalogo(
                cursor, "ESTADOS DEL NANOMATERIAL",
                "SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave",
                [("Clave", "clave"), ("Descripción", "descripcion")], "clave", "estado",
            )
            id_apli = elegir_catalogo(
                cursor, "APLICACIONES",
                "SELECT num, nombre, descripcion FROM aplicacion ORDER BY num",
                [("Nombre", "nombre"), ("Descripción", "descripcion")], "num", "aplicación",
            )
            fecha_reg = datetime.now().strftime("%Y-%m-%d")

            print(
                f"\nResumen -> {codigo} | '{nombre}' | Pureza: {pureza}% | "
                f"Tipo: {tipo_nano} | Unidad: {unidad} | Estado: {estado} | Ap: {id_apli}"
            )
            if not confirmar_accion("¿Confirmar registro de nanomaterial?"):
                return

            iniciar_transaccion_segura(db)
            cursor.execute(
                """
                INSERT INTO nanomaterial
                (codigo, nombre, fechaRegistro, porcentajePureza, tipoNano, unidadMedida, edo_nanomaterial)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (codigo, nombre, fecha_reg, pureza, tipo_nano, unidad, estado),
            )
            cursor.execute(
                "INSERT INTO nano_apli (nanomaterial, aplicacion) VALUES (%s, %s)",
                (codigo, id_apli),
            )
            registrar_bitacora(cursor, self.clave, f"Registró nanomaterial {codigo} ('{nombre}').")
            db.conexion.commit()
            print(f"Nanomaterial {codigo} registrado.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("-- Dato numérico inválido.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al registrar nanomaterial]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def modificar_nanomaterial(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- MODIFICAR NANOMATERIAL ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            codigo = elegir_nanomaterial(cursor)
            cursor.execute("SELECT * FROM nanomaterial WHERE codigo = %s", (codigo,))
            actual = cursor.fetchone()
            if not actual:
                print(f"-- No existe {codigo}.")
                return

            nuevo_nombre = input(f"Nuevo nombre [{actual['nombre']}]: ").strip() or actual["nombre"]
            pureza_txt = input(f"Nueva pureza [{actual['porcentajePureza']}]: ").strip()
            nueva_pureza = float(pureza_txt) if pureza_txt else float(actual["porcentajePureza"])
            if not isfinite(nueva_pureza) or not 0 <= nueva_pureza <= 100:
                raise ValueError("La pureza debe estar entre 0 y 100.")

            if not confirmar_accion(f"¿Confirmar modificación de {codigo} a '{nuevo_nombre}' ({nueva_pureza}%)?"):
                return

            iniciar_transaccion_segura(db)
            cursor.execute(
                "UPDATE nanomaterial SET nombre = %s, porcentajePureza = %s WHERE codigo = %s",
                (nuevo_nombre, nueva_pureza, codigo),
            )
            registrar_bitacora(cursor, self.clave, f"Modificó datos del nanomaterial {codigo}.")
            db.conexion.commit()
            print(f"Nanomaterial {codigo} actualizado.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("-- Pureza inválida.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al modificar nanomaterial]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def actualizar_estado_material(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- ACTUALIZAR ESTADO DE NANOMATERIAL ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            codigo = elegir_nanomaterial(cursor)
            nuevo_estado = elegir_catalogo(
                cursor,
                "ESTADOS DEL NANOMATERIAL",
                "SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave",
                [("Clave", "clave"), ("Estado", "descripcion")],
                "clave",
                "estado",
            )
            if not confirmar_accion(f"¿Confirmar cambio de estado de {codigo} a {nuevo_estado}?"):
                return

            iniciar_transaccion_segura(db)
            cursor.execute(
                "UPDATE nanomaterial SET edo_nanomaterial = %s WHERE codigo = %s",
                (nuevo_estado, codigo),
            )
            if cursor.rowcount == 0:
                db.conexion.rollback()
                print(f"-- Nanomaterial {codigo} no encontrado.")
                return
            registrar_bitacora(
                cursor, self.clave, f"Actualizó estado de {codigo} a {nuevo_estado}."
            )
            db.conexion.commit()
            print(f"Estado de {codigo} actualizado a {nuevo_estado}.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al actualizar estado]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def registrar_lote(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- REGISTRAR LOTE ---", salto_inicial=False)
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            lotes_existentes = mostrar_existentes(
                cursor,
                "LOTES EXISTENTES (REVISA ANTES DE REGISTRAR UNO NUEVO)",
                """SELECT l.clave, nm.nombre AS nanomaterial,
                          l.cantidadActual AS disponible, um.descripcion AS unidad
                   FROM lote l JOIN nanomaterial nm ON nm.codigo = l.nanomaterial
                   JOIN unidadMedida um ON um.codigo = COALESCE(l.unidadmedida, nm.unidadMedida)
                   ORDER BY l.clave""",
                [("Clave", "clave"), ("Material", "nanomaterial"),
                 ("Disponible", "disponible"), ("Unidad", "unidad")],
            )
            clave_lote = pedir_clave_con_prefijo(
                lotes_existentes, "clave", "LOT-", etiqueta="lote"
            )

            cod_nano = elegir_nanomaterial(cursor)
            cursor.execute("""SELECT um.descripcion AS unidad FROM nanomaterial nm
                              JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                              WHERE nm.codigo = %s""", (cod_nano,))
            unidad_mat = cursor.fetchone()["unidad"]
            cantidad_ini = validar_cantidad(float(input(f"Cantidad inicial ({unidad_mat}): ").strip()), permitir_cero=True)
            nivel_min = validar_cantidad(float(input(f"Nivel mínimo ({unidad_mat}): ").strip()), permitir_cero=True)
            ubicacion = elegir_catalogo(
                cursor,
                "UBICACIONES DE ALMACÉN",
                """SELECT u.clave, u.numEstante, l.nombre AS laboratorio
                   FROM ubicacion_almacen u LEFT JOIN laboratorio l ON l.num = u.laboratorio
                   ORDER BY u.clave""",
                [("Clave", "clave"), ("Estante", "numEstante"), ("Laboratorio", "laboratorio")],
                "clave",
                "ubicación",
            )
            fecha_ing = datetime.now().strftime("%Y-%m-%d")
            fecha_fab = pedir_fecha_obligatoria("Fecha de fabricación")
            fecha_venc = pedir_fecha_obligatoria("Fecha de vencimiento", fecha_minima=fecha_fab)

            print(
                f"\nResumen -> Lote {clave_lote} | Cant: {cantidad_con_unidad(cantidad_ini, unidad_mat)} | "
                f"Mín: {cantidad_con_unidad(nivel_min, unidad_mat)} | Ub: {ubicacion} | Nano: {cod_nano} | "
                f"Fab: {fecha_fab} | Venc: {fecha_venc}"
            )
            if not confirmar_accion("¿Confirmar registro del lote?"):
                return

            iniciar_transaccion_segura(db)

            cursor.execute("SELECT unidadMedida FROM nanomaterial WHERE codigo = %s", (cod_nano,))
            nm = cursor.fetchone()
            if not nm:
                db.conexion.rollback()
                print(f"-- Nanomaterial {cod_nano} no encontrado.")
                return

            cursor.execute(
                """
                INSERT INTO lote
                (clave, cantidadInicial, cantidadActual, fechaIngreso, fechaFabricacion,
                 fechaVencimiento, nivelMinimo, ubicacion_almacen, nanomaterial, unidadmedida)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    clave_lote,
                    cantidad_ini,
                    cantidad_ini,
                    fecha_ing,
                    fecha_fab,
                    fecha_venc,
                    nivel_min,
                    ubicacion,
                    cod_nano,
                    nm["unidadMedida"],
                ),
            )
            cursor.execute(
                """
                INSERT INTO ubicacionAlm_lote (ubicacion_almacen, lote, stock)
                VALUES (%s, %s, %s)
                """,
                (ubicacion, clave_lote, cantidad_ini),
            )
            registrar_bitacora(
                cursor,
                self.clave,
                f"Registró lote {clave_lote} de {cod_nano} con {cantidad_ini} en {ubicacion}.",
            )
            db.conexion.commit()
            print(f"Lote {clave_lote} registrado correctamente.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("-- Valor numérico inválido.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al registrar lote]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            if db.conexion and db.conexion.is_connected():
                db.desconectar()
            pausar_pantalla()

    def registrar_entrada(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- REGISTRAR ENTRADA DE STOCK ---", salto_inicial=False)
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            clave_lote = elegir_lote(cursor)
            datos_lote = unidad_de_lote(cursor, clave_lote)
            unidad_lote = datos_lote["unidad"]
            print(f"Disponible actualmente: {cantidad_con_unidad(datos_lote['disponible'], unidad_lote)}")
            cantidad = float(input(f"Cantidad a ingresar ({unidad_lote}): ").strip())
            if not isfinite(cantidad) or cantidad <= 0:
                print("-- La cantidad debe ser mayor a 0.")
                return
            descripcion = input("Descripción de la entrada: ").strip() or "Ingreso de material al inventario."

            if not confirmar_accion(f"¿Confirmar entrada de {cantidad_con_unidad(cantidad, unidad_lote)} al lote {clave_lote}?"):
                return

            mov = EntradaStock(clave_lote, cantidad, self.clave, descripcion)
            procesar_movimiento_polimorfico(mov)
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            print("-- Cantidad inválida.")
        finally:
            if cursor:
                cursor.close()
            if db.conexion and db.conexion.is_connected():
                db.desconectar()
            pausar_pantalla()

    def registrar_salida(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- REGISTRAR SALIDA DE STOCK ---", salto_inicial=False)
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            clave_lote = elegir_lote(cursor)
            datos_lote = unidad_de_lote(cursor, clave_lote)
            unidad_lote = datos_lote["unidad"]
            print(f"Disponible actualmente: {cantidad_con_unidad(datos_lote['disponible'], unidad_lote)}")
            cantidad = float(input(f"Cantidad a retirar ({unidad_lote}): ").strip())
            if not isfinite(cantidad) or cantidad <= 0:
                print("-- La cantidad debe ser mayor a 0.")
                return
            num_exp = None
            if confirmar_accion("¿Deseas asociar esta salida a un experimento?"):
                num_exp = elegir_experimento(cursor)
            descripcion = input("Descripción de la salida: ").strip() or "Salida de material de inventario."

            if not confirmar_accion(f"¿Confirmar salida de {cantidad_con_unidad(cantidad, unidad_lote)} del lote {clave_lote}?"):
                return

            mov = SalidaStock(clave_lote, cantidad, self.clave, descripcion, num_exp)
            procesar_movimiento_polimorfico(mov)
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            print("-- Valor numérico inválido.")
        finally:
            if cursor:
                cursor.close()
            if db.conexion and db.conexion.is_connected():
                db.desconectar()
            pausar_pantalla()

    def registrar_ajuste(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- REGISTRAR AJUSTE DE STOCK ---", salto_inicial=False)
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            clave_lote = elegir_lote(cursor)
            datos_lote = unidad_de_lote(cursor, clave_lote)
            unidad_lote = datos_lote["unidad"]
            cursor.execute("SELECT cantidadActual FROM lote WHERE clave = %s", (clave_lote,))
            lote = cursor.fetchone()
            if not lote:
                print(f"-- Lote {clave_lote} no encontrado.")
                return

            actual = float(lote["cantidadActual"])
            print(f"Existencia en el sistema: {cantidad_con_unidad(actual, unidad_lote)}")
            real = validar_cantidad(float(input(f"Cantidad real contada ({unidad_lote}): ").strip()), permitir_cero=True)
            diferencia = real - actual
            motivo = input("Motivo del ajuste (obligatorio): ").strip()
            if not motivo:
                print("-- El motivo del ajuste es obligatorio.")
                return

            print(f"Diferencia calculada: {diferencia:+.2f} {unidad_lote} | Motivo: {motivo}")
            if not confirmar_accion("¿Confirmar ajuste?"):
                return

            mov = AjusteStock(clave_lote, real, self.clave, motivo)
            procesar_movimiento_polimorfico(mov)
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            print("-- Cantidad inválida.")
        except Error as e:
            print(f"[Error MySQL]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def registrar_alerta(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- REGISTRAR ALERTA DE INVENTARIO ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            mostrar_existentes(
                cursor,
                "ALERTAS YA REGISTRADAS",
                """SELECT ai.num, ai.lote, ea.descripcion AS estado, ai.fechaGeneracion AS fecha
                   FROM alertaInventario ai
                   JOIN edo_alerta ea ON ea.clave = ai.edo_alerta
                   ORDER BY ai.num""",
                [("Número", "num"), ("Lote", "lote"), ("Estado", "estado"), ("Fecha", "fecha")],
            )
            lote = elegir_lote(cursor)
            estado = elegir_estado_alerta(cursor)
            if not confirmar_accion(f"¿Registrar alerta del lote {lote} con estado {estado}?"):
                return
            iniciar_transaccion_segura(db)
            cursor.execute("""
                INSERT INTO alertaInventario (fechaGeneracion, fechaResolucion, lote, edo_alerta)
                VALUES (CURDATE(), NULL, %s, %s)
            """, (lote, estado))
            numero = cursor.lastrowid
            registrar_bitacora(
                cursor, self.clave,
                f"Registró alerta #{numero} del lote {lote}, estado {estado}."
            )
            db.conexion.commit()
            print(f"Alerta #{numero} registrada correctamente.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al registrar alerta]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def atender_alertas(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- CONSULTAR Y ATENDER ALERTAS ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT ai.num, ai.lote, ai.fechaGeneracion,
                       ea.descripcion AS estado_actual, nm.nombre AS nanomaterial,
                       l.cantidadActual AS disponible, l.nivelMinimo AS minimo,
                       um.descripcion AS unidad
                FROM alertaInventario ai
                INNER JOIN edo_alerta ea ON ai.edo_alerta = ea.clave
                JOIN lote l ON l.clave = ai.lote
                JOIN nanomaterial nm ON nm.codigo = l.nanomaterial
                JOIN unidadMedida um ON um.codigo = COALESCE(l.unidadmedida, nm.unidadMedida)
                WHERE ai.fechaResolucion IS NULL OR ea.clave = 'EA-0001'
                ORDER BY ai.num
                """
            )
            alertas = cursor.fetchall()
            mostrar_tabla(
                "ALERTAS PENDIENTES",
                [("Número", "num"), ("Lote", "lote"),
                 ("Nanomaterial", "nanomaterial"), ("Estado", "estado_actual"),
                 ("Disponible", "disponible"), ("Unidad", "unidad"),
                 ("Mínimo", "minimo"), ("Fecha", "fechaGeneracion")],
                alertas,
            )
            if not alertas:
                return

            opciones_alerta = [dict(numero=i, **a) for i, a in enumerate(alertas, 1)]
            mostrar_tabla(
                "SELECCIONAR ALERTA PENDIENTE",
                [("Núm.", "numero"), ("Alerta", "num"), ("Lote", "lote"),
                 ("Material", "nanomaterial")],
                opciones_alerta,
            )
            seleccion_alerta = input("Número de opción de alerta [0 para cancelar]: ").strip()
            if seleccion_alerta == "0":
                return
            if not seleccion_alerta.isdecimal() or not (1 <= int(seleccion_alerta) <= len(alertas)):
                print("-- Selección inválida.")
                return
            num_alerta = alertas[int(seleccion_alerta) - 1]["num"]

            clave_edo = elegir_estado_alerta(cursor)
            cursor.execute("SELECT clave FROM edo_alerta")
            estados = cursor.fetchall()
            if num_alerta not in {int(a["num"]) for a in alertas}:
                print("-- La alerta no aparece en la lista de pendientes.")
                return
            if clave_edo not in {e["clave"] for e in estados}:
                print("-- Estado de alerta inválido.")
                return
            marcar_resuelta = confirmar_accion("¿Marcar esta alerta como resuelta con fecha de hoy?")
            fecha_res = datetime.now().strftime("%Y-%m-%d") if marcar_resuelta else None

            if not confirmar_accion(f"¿Confirmar actualización de alerta #{num_alerta} a {clave_edo}?"):
                return

            iniciar_transaccion_segura(db)
            cursor.execute(
                """
                UPDATE alertaInventario
                SET edo_alerta = %s, fechaResolucion = COALESCE(%s, fechaResolucion)
                WHERE num = %s
                """,
                (clave_edo, fecha_res, num_alerta),
            )
            registrar_bitacora(
                cursor, self.clave, f"Atendió alerta #{num_alerta}, nuevo estado: {clave_edo}."
            )
            db.conexion.commit()
            print(f"Alerta #{num_alerta} actualizada.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("-- Entrada inválida.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al atender alerta]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()


class Administrador(Usuario):

    def obtener_rol(self) -> str:
        return "Administrador"

    def mostrar_menu(self) -> None:
        while True:
            limpiar_pantalla()
            imprimir_titulo("===== MENÚ ADMINISTRADOR =====", salto_inicial=False)
            print(f"Sesión activa: {self.nombre_completo} ({self.clave})\n")
            print("1. Registrar usuario")
            print("2. Modificar usuario")
            print("3. Desactivar / eliminar usuario")
            print("4. Administrar catálogos")
            print("5. Gestionar laboratorios")
            print("6. Consultar bitácora")
            print("7. Consultar catálogo de nanomateriales")
            print("8. Supervisar alertas pendientes")
            print("0. Cerrar sesión")
            opcion = input("\nOpción: ").strip()
            acciones = {
                "1": self.registrar_usuario,
                "2": self.modificar_usuario,
                "3": self.desactivar_usuario,
                "4": self.administrar_catalogos,
                "5": self.gestionar_laboratorios,
                "6": self.consultar_bitacora,
                "7": consulta_catalogo_general,
                "8": consulta_alertas_pendientes,
            }
            if opcion == "0":
                if confirmar_accion("¿Deseas cerrar la sesión actual?"):
                    break
            elif opcion in acciones:
                acciones[opcion]()
            else:
                print("-- Opción no válida.")
                pausar_pantalla()

    def _mostrar_lista_laboratorios(self, cursor) -> None:
        cursor.execute("SELECT num, nombre FROM laboratorio ORDER BY num")
        labs = cursor.fetchall()
        mostrar_tabla("LISTA DE LABORATORIOS", [("Núm.", "num"), ("Nombre", "nombre")], labs)

    def registrar_usuario(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- REGISTRAR USUARIO ---", salto_inicial=False)
            print("Tipo de usuario:\n1. Investigador\n2. Técnico\n3. Administrador")
            tipo_op = input("Selecciona tipo: ").strip()
            mapa_rol = {
                "1": ("ROL-0002", "Investigador"),
                "2": ("ROL-0003", "Técnico"),
                "3": ("ROL-0001", "Administrador"),
            }
            if tipo_op not in mapa_rol:
                print("-- Tipo de usuario inválido.")
                return

            clave_rol, nombre_rol = mapa_rol[tipo_op]
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            usuarios_existentes = mostrar_existentes(
                cursor,
                "USUARIOS YA REGISTRADOS (EVITA DUPLICAR CLAVES)",
                "SELECT clave, nombrePila, primerApell FROM usuario ORDER BY clave",
                [("Clave", "clave"), ("Nombre", "nombrePila"), ("Apellido", "primerApell")],
            )
            clave = pedir_clave_con_prefijo(
                usuarios_existentes, "clave", "USR-", etiqueta="usuario"
            )
            nombre_pila = input("Nombre(s): ").strip()
            primer_apell = input("Apellido paterno: ").strip()
            seg_apell = input("Apellido materno [opcional]: ").strip() or None
            contraseña = input("Contraseña: ").strip()

            area_id = None
            area_nombre = None
            if tipo_op == "2":
                _ = input("Turno (matutino/vespertino): ").strip()
                _ = input("¿Cuenta con certificación de manejo seguro? (s/n): ").strip()
            elif tipo_op == "1":
                preparar_catalogo_areas(db)
                area_id, area_nombre = seleccionar_area_investigacion(cursor)
                _ = input("Grado académico: ").strip()

            detalle_area = f" | Área: {area_nombre}" if area_nombre else ""
            if not confirmar_accion(
                f"¿Confirmar registro de {clave} ({nombre_pila}) como {nombre_rol}{detalle_area}?"
            ):
                return

            if not db.conexion or not db.conexion.is_connected():
                if not db.conectar():
                    return
            if cursor is None:
                cursor = db.conexion.cursor(dictionary=True)
            iniciar_transaccion_segura(db)
            cursor.execute(
                """
                INSERT INTO usuario (clave, nombrePila, primerApell, segApell, fechaRegistro, contraseña)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (clave, nombre_pila, primer_apell, seg_apell, datetime.now().strftime("%Y-%m-%d"), contraseña),
            )
            cursor.execute(
                "INSERT INTO usuario_rol (usuario, rol) VALUES (%s, %s)",
                (clave, clave_rol),
            )
            if area_id is not None:
                cursor.execute(
                    "INSERT INTO investigador_area (usuario, area_id) VALUES (%s, %s)",
                    (clave, area_id),
                )
            registrar_bitacora(
                cursor, self.clave,
                f"Registró al usuario {clave} con rol {nombre_rol}{detalle_area}."
            )
            db.conexion.commit()
            print(f"Usuario {clave} registrado como {nombre_rol}.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al registrar usuario]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def modificar_usuario(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- MODIFICAR USUARIO ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            clave = elegir_catalogo(
                cursor,
                "USUARIOS REGISTRADOS",
                "SELECT clave, nombrePila, primerApell FROM usuario ORDER BY clave",
                [("Clave", "clave"), ("Nombre", "nombrePila"), ("Apellido", "primerApell")],
                "clave",
                "usuario",
            )
            cursor.execute("SELECT * FROM usuario WHERE clave = %s", (clave,))
            usr = cursor.fetchone()
            if not usr:
                print(f"-- Usuario {clave} no encontrado.")
                return

            nuevo_nombre = input(f"Nuevo nombre [{usr['nombrePila']}]: ").strip() or usr["nombrePila"]
            nuevo_ap1 = input(f"Nuevo apellido paterno [{usr['primerApell']}]: ").strip() or usr["primerApell"]
            nueva_pass = input("Nueva contraseña [Enter para mantener actual]: ").strip() or usr["contraseña"]

            if not confirmar_accion(f"¿Confirmar modificación del usuario {clave}?"):
                return

            iniciar_transaccion_segura(db)
            cursor.execute(
                """
                UPDATE usuario
                SET nombrePila = %s, primerApell = %s, contraseña = %s
                WHERE clave = %s
                """,
                (nuevo_nombre, nuevo_ap1, nueva_pass, clave),
            )
            registrar_bitacora(cursor, self.clave, f"Modificó datos del usuario {clave}.")
            db.conexion.commit()
            print(f"Usuario {clave} actualizado.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al modificar usuario]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def desactivar_usuario(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- DESACTIVAR / ELIMINAR USUARIO ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            clave = elegir_catalogo(
                cursor,
                "USUARIOS REGISTRADOS",
                "SELECT clave, nombrePila, primerApell FROM usuario ORDER BY clave",
                [("Clave", "clave"), ("Nombre", "nombrePila"), ("Apellido", "primerApell")],
                "clave",
                "usuario",
            )
            if clave == self.clave:
                print("-- No puedes eliminar tu propio usuario en sesión.")
                return
            if not confirmar_accion(f"¿Confirmar eliminar/desactivar al usuario {clave}?"):
                return

            iniciar_transaccion_segura(db)
            cursor.execute("DELETE FROM usuario_rol WHERE usuario = %s", (clave,))
            cursor.execute("DELETE FROM experInv_usuario WHERE usuario = %s", (clave,))
            cursor.execute("DELETE FROM usuario WHERE clave = %s", (clave,))
            if cursor.rowcount == 0:
                db.conexion.rollback()
                print(f"-- No se encontró el usuario {clave}.")
                return
            registrar_bitacora(cursor, self.clave, f"Eliminó/desactivó al usuario {clave}.")
            db.conexion.commit()
            print(f"Usuario {clave} eliminado/desactivado.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al eliminar usuario (posible historial asociado)]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def _pedir_accion_catalogo(self, nombre_catalogo: str, hay_registros: bool) -> str:
        """Pregunta si se desea crear, modificar o eliminar en el catálogo consultado."""
        print(f"\n¿Qué deseas hacer en {nombre_catalogo}?")
        print("1. Agregar nuevo registro")
        if hay_registros:
            print("2. Modificar un registro existente")
            print("3. Eliminar un registro existente")
        print("0. Volver")
        opciones_validas = ("1", "2", "3", "0") if hay_registros else ("1", "0")
        while True:
            accion = input("Selecciona acción: ").strip()
            if accion in opciones_validas:
                return accion
            print("-- Opción no válida.")

    def administrar_catalogos(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- ADMINISTRAR CATÁLOGOS ---", salto_inicial=False)
            print("1. Tipo de nanomaterial")
            print("2. Familia química")
            print("3. Unidad de medida")
            print("4. Estado del material")
            print("5. Estado de alerta")
            print("6. Área de investigación")
            print("7. Aplicaciones de nanomateriales")
            op = input("Elige catálogo: ").strip()

            if op not in ("1", "2", "3", "4", "5", "6", "7"):
                print("-- Catálogo no válido.")
                return

            if not db.conectar():
                return
            if op == "6":
                preparar_catalogo_areas(db)
            cursor = db.conexion.cursor(dictionary=True)

            if op == "1":
                cursor.execute("SELECT codigo, descripcion, familiaQuimica FROM tipoNano ORDER BY codigo")
                filas = cursor.fetchall()
                mostrar_tabla("TIPOS DE NANOMATERIAL ACTUALES", [("Código", "codigo"), ("Descripción", "descripcion"), ("Familia", "familiaQuimica")], filas)
                accion = self._pedir_accion_catalogo("Tipo de nanomaterial", bool(filas))
                if accion == "0":
                    return
                if accion == "1":
                    cod = pedir_clave_con_prefijo(filas, "codigo", "TN-", etiqueta="tipo de nanomaterial")
                    desc = input("Descripción: ").strip()
                    if not desc:
                        print("-- La descripción es obligatoria.")
                        return
                    fam = elegir_catalogo(
                        cursor, "FAMILIAS QUÍMICAS",
                        "SELECT clave, descripcion FROM familiaQuimica ORDER BY clave",
                        [("Clave", "clave"), ("Descripción", "descripcion")], "clave", "familia química",
                    )
                    if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a tipo de nanomaterial?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute(
                        "INSERT INTO tipoNano (codigo, descripcion, familiaQuimica) VALUES (%s, %s, %s)",
                        (cod, desc, fam),
                    )
                    registrar_bitacora(cursor, self.clave, f"Agregó {cod} ('{desc}') a tipo de nanomaterial.")
                elif accion == "2":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR TIPO DE NANOMATERIAL A MODIFICAR",
                        "SELECT codigo, descripcion, familiaQuimica FROM tipoNano ORDER BY codigo",
                        [("Código", "codigo"), ("Descripción", "descripcion"), ("Familia", "familiaQuimica")],
                        "codigo", "tipo de nanomaterial",
                    )
                    actual = next(r for r in filas if r["codigo"] == cod)
                    nueva_desc = input(f"Nueva descripción [{actual['descripcion']}]: ").strip() or actual["descripcion"]
                    nueva_fam = actual["familiaQuimica"]
                    if confirmar_accion(f"¿Deseas cambiar la familia química actual ({nueva_fam})?"):
                        nueva_fam = elegir_catalogo(
                            cursor, "FAMILIAS QUÍMICAS",
                            "SELECT clave, descripcion FROM familiaQuimica ORDER BY clave",
                            [("Clave", "clave"), ("Descripción", "descripcion")], "clave", "familia química",
                        )
                    if not confirmar_accion(f"¿Confirmar modificación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute(
                        "UPDATE tipoNano SET descripcion = %s, familiaQuimica = %s WHERE codigo = %s",
                        (nueva_desc, nueva_fam, cod),
                    )
                    registrar_bitacora(cursor, self.clave, f"Modificó {cod} en tipo de nanomaterial.")
                elif accion == "3":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR TIPO DE NANOMATERIAL A ELIMINAR",
                        "SELECT codigo, descripcion FROM tipoNano ORDER BY codigo",
                        [("Código", "codigo"), ("Descripción", "descripcion")],
                        "codigo", "tipo de nanomaterial",
                    )
                    if not confirmar_accion(f"¿Confirmar eliminación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("DELETE FROM tipoNano WHERE codigo = %s", (cod,))
                    registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de tipo de nanomaterial.")

            elif op == "2":
                cursor.execute("SELECT clave, descripcion FROM familiaQuimica ORDER BY clave")
                filas = cursor.fetchall()
                mostrar_tabla("FAMILIAS QUÍMICAS ACTUALES", [("Clave", "clave"), ("Descripción", "descripcion")], filas)
                accion = self._pedir_accion_catalogo("Familia química", bool(filas))
                if accion == "0":
                    return
                if accion == "1":
                    cod = pedir_clave_con_prefijo(filas, "clave", "FQ-", etiqueta="familia química")
                    desc = input("Descripción: ").strip()
                    if not desc:
                        print("-- La descripción es obligatoria.")
                        return
                    if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a familia química?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("INSERT INTO familiaQuimica (clave, descripcion) VALUES (%s, %s)", (cod, desc))
                    registrar_bitacora(cursor, self.clave, f"Agregó {cod} ('{desc}') a familia química.")
                elif accion == "2":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR FAMILIA QUÍMICA A MODIFICAR",
                        "SELECT clave, descripcion FROM familiaQuimica ORDER BY clave",
                        [("Clave", "clave"), ("Descripción", "descripcion")],
                        "clave", "familia química",
                    )
                    actual = next(r for r in filas if r["clave"] == cod)
                    nueva_desc = input(f"Nueva descripción [{actual['descripcion']}]: ").strip() or actual["descripcion"]
                    if not confirmar_accion(f"¿Confirmar modificación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("UPDATE familiaQuimica SET descripcion = %s WHERE clave = %s", (nueva_desc, cod))
                    registrar_bitacora(cursor, self.clave, f"Modificó {cod} en familia química.")
                elif accion == "3":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR FAMILIA QUÍMICA A ELIMINAR",
                        "SELECT clave, descripcion FROM familiaQuimica ORDER BY clave",
                        [("Clave", "clave"), ("Descripción", "descripcion")],
                        "clave", "familia química",
                    )
                    if not confirmar_accion(f"¿Confirmar eliminación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("DELETE FROM familiaQuimica WHERE clave = %s", (cod,))
                    registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de familia química.")

            elif op == "3":
                cursor.execute("SELECT codigo, descripcion FROM unidadMedida ORDER BY codigo")
                filas = cursor.fetchall()
                mostrar_tabla("UNIDADES DE MEDIDA ACTUALES", [("Código", "codigo"), ("Descripción", "descripcion")], filas)
                accion = self._pedir_accion_catalogo("Unidad de medida", bool(filas))
                if accion == "0":
                    return
                if accion == "1":
                    cod = pedir_clave_con_prefijo(filas, "codigo", "UM-", etiqueta="unidad de medida")
                    desc = input("Descripción: ").strip()
                    if not desc:
                        print("-- La descripción es obligatoria.")
                        return
                    if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a unidad de medida?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("INSERT INTO unidadMedida (codigo, descripcion) VALUES (%s, %s)", (cod, desc))
                    registrar_bitacora(cursor, self.clave, f"Agregó {cod} ('{desc}') a unidad de medida.")
                elif accion == "2":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR UNIDAD DE MEDIDA A MODIFICAR",
                        "SELECT codigo, descripcion FROM unidadMedida ORDER BY codigo",
                        [("Código", "codigo"), ("Descripción", "descripcion")],
                        "codigo", "unidad de medida",
                    )
                    actual = next(r for r in filas if r["codigo"] == cod)
                    nueva_desc = input(f"Nueva descripción [{actual['descripcion']}]: ").strip() or actual["descripcion"]
                    if not confirmar_accion(f"¿Confirmar modificación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("UPDATE unidadMedida SET descripcion = %s WHERE codigo = %s", (nueva_desc, cod))
                    registrar_bitacora(cursor, self.clave, f"Modificó {cod} en unidad de medida.")
                elif accion == "3":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR UNIDAD DE MEDIDA A ELIMINAR",
                        "SELECT codigo, descripcion FROM unidadMedida ORDER BY codigo",
                        [("Código", "codigo"), ("Descripción", "descripcion")],
                        "codigo", "unidad de medida",
                    )
                    if not confirmar_accion(f"¿Confirmar eliminación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("DELETE FROM unidadMedida WHERE codigo = %s", (cod,))
                    registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de unidad de medida.")

            elif op == "4":
                cursor.execute("SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave")
                filas = cursor.fetchall()
                mostrar_tabla("ESTADOS DEL MATERIAL ACTUALES", [("Clave", "clave"), ("Descripción", "descripcion")], filas)
                accion = self._pedir_accion_catalogo("Estado del material", bool(filas))
                if accion == "0":
                    return
                if accion == "1":
                    cod = pedir_clave_con_prefijo(filas, "clave", "EN-", etiqueta="estado del material")
                    desc = input("Descripción: ").strip()
                    if not desc:
                        print("-- La descripción es obligatoria.")
                        return
                    if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a estado del material?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("INSERT INTO edo_nanomaterial (clave, descripcion) VALUES (%s, %s)", (cod, desc))
                    registrar_bitacora(cursor, self.clave, f"Agregó {cod} ('{desc}') a estado del material.")
                elif accion == "2":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR ESTADO DEL MATERIAL A MODIFICAR",
                        "SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave",
                        [("Clave", "clave"), ("Descripción", "descripcion")],
                        "clave", "estado del material",
                    )
                    actual = next(r for r in filas if r["clave"] == cod)
                    nueva_desc = input(f"Nueva descripción [{actual['descripcion']}]: ").strip() or actual["descripcion"]
                    if not confirmar_accion(f"¿Confirmar modificación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("UPDATE edo_nanomaterial SET descripcion = %s WHERE clave = %s", (nueva_desc, cod))
                    registrar_bitacora(cursor, self.clave, f"Modificó {cod} en estado del material.")
                elif accion == "3":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR ESTADO DEL MATERIAL A ELIMINAR",
                        "SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave",
                        [("Clave", "clave"), ("Descripción", "descripcion")],
                        "clave", "estado del material",
                    )
                    if not confirmar_accion(f"¿Confirmar eliminación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("DELETE FROM edo_nanomaterial WHERE clave = %s", (cod,))
                    registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de estado del material.")

            elif op == "5":
                cursor.execute("SELECT clave, descripcion FROM edo_alerta ORDER BY clave")
                filas = cursor.fetchall()
                mostrar_tabla("ESTADOS DE ALERTA ACTUALES", [("Clave", "clave"), ("Descripción", "descripcion")], filas)
                accion = self._pedir_accion_catalogo("Estado de alerta", bool(filas))
                if accion == "0":
                    return
                if accion == "1":
                    cod = pedir_clave_con_prefijo(filas, "clave", "EA-", etiqueta="estado de alerta")
                    desc = input("Descripción: ").strip()
                    if not desc:
                        print("-- La descripción es obligatoria.")
                        return
                    if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a estado de alerta?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("INSERT INTO edo_alerta (clave, descripcion) VALUES (%s, %s)", (cod, desc))
                    registrar_bitacora(cursor, self.clave, f"Agregó {cod} ('{desc}') a estado de alerta.")
                elif accion == "2":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR ESTADO DE ALERTA A MODIFICAR",
                        "SELECT clave, descripcion FROM edo_alerta ORDER BY clave",
                        [("Clave", "clave"), ("Descripción", "descripcion")],
                        "clave", "estado de alerta",
                    )
                    actual = next(r for r in filas if r["clave"] == cod)
                    nueva_desc = input(f"Nueva descripción [{actual['descripcion']}]: ").strip() or actual["descripcion"]
                    if not confirmar_accion(f"¿Confirmar modificación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("UPDATE edo_alerta SET descripcion = %s WHERE clave = %s", (nueva_desc, cod))
                    registrar_bitacora(cursor, self.clave, f"Modificó {cod} en estado de alerta.")
                elif accion == "3":
                    cod = elegir_catalogo(
                        cursor, "SELECCIONAR ESTADO DE ALERTA A ELIMINAR",
                        "SELECT clave, descripcion FROM edo_alerta ORDER BY clave",
                        [("Clave", "clave"), ("Descripción", "descripcion")],
                        "clave", "estado de alerta",
                    )
                    if not confirmar_accion(f"¿Confirmar eliminación de {cod}?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("DELETE FROM edo_alerta WHERE clave = %s", (cod,))
                    registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de estado de alerta.")

            elif op == "6":
                cursor.execute("SELECT id, nombre FROM catalogo_area_investigacion ORDER BY id")
                filas = cursor.fetchall()
                mostrar_tabla("ÁREAS DE INVESTIGACIÓN DISPONIBLES", [("Núm.", "id"), ("Área", "nombre")], filas)
                accion = self._pedir_accion_catalogo("Área de investigación", bool(filas))
                if accion == "0":
                    return
                if accion == "1":
                    nombre_area = input("Nueva área [Enter para cancelar]: ").strip()
                    if not nombre_area:
                        return
                    if not confirmar_accion(f"¿Agregar '{nombre_area}' al catálogo de áreas?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute(
                        "INSERT INTO catalogo_area_investigacion (nombre) VALUES (%s)",
                        (nombre_area,),
                    )
                    registrar_bitacora(cursor, self.clave, f"Agregó '{nombre_area}' a áreas de investigación.")
                elif accion == "2":
                    area_id = elegir_catalogo(
                        cursor, "SELECCIONAR ÁREA A MODIFICAR",
                        "SELECT id, nombre FROM catalogo_area_investigacion ORDER BY id",
                        [("Área", "nombre")], "id", "área",
                    )
                    actual = next(r for r in filas if r["id"] == area_id)
                    nuevo_nombre = input(f"Nuevo nombre [{actual['nombre']}]: ").strip() or actual["nombre"]
                    if not confirmar_accion(f"¿Confirmar cambio a '{nuevo_nombre}'?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute(
                        "UPDATE catalogo_area_investigacion SET nombre = %s WHERE id = %s",
                        (nuevo_nombre, area_id),
                    )
                    registrar_bitacora(cursor, self.clave, f"Modificó área #{area_id} a '{nuevo_nombre}'.")
                elif accion == "3":
                    area_id = elegir_catalogo(
                        cursor, "SELECCIONAR ÁREA A ELIMINAR",
                        "SELECT id, nombre FROM catalogo_area_investigacion ORDER BY id",
                        [("Área", "nombre")], "id", "área",
                    )
                    if not confirmar_accion(f"¿Confirmar eliminación del área seleccionada?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("DELETE FROM catalogo_area_investigacion WHERE id = %s", (area_id,))
                    registrar_bitacora(cursor, self.clave, f"Eliminó área #{area_id} de investigación.")

            elif op == "7":
                cursor.execute("SELECT num, nombre, descripcion FROM aplicacion ORDER BY num")
                existentes_ap = cursor.fetchall()
                mostrar_tabla(
                    "APLICACIONES DE NANOMATERIALES ACTUALES",
                    [("Núm.", "num"), ("Nombre", "nombre"), ("Descripción", "descripcion")],
                    existentes_ap,
                )
                accion = self._pedir_accion_catalogo("Aplicaciones de nanomateriales", bool(existentes_ap))
                if accion == "0":
                    return
                if accion == "1":
                    nombre_ap = input("Nombre de la nueva aplicación [Enter para cancelar]: ").strip()
                    if not nombre_ap:
                        return
                    nombres_ap_existentes = {str(a["nombre"]).strip().casefold() for a in existentes_ap}
                    if nombre_ap.casefold() in nombres_ap_existentes:
                        print("-- Ya existe una aplicación con ese nombre.")
                        return
                    desc_ap = input("Descripción de la aplicación: ").strip()
                    if not desc_ap:
                        print("-- La descripción es obligatoria.")
                        return
                    cursor.execute("SELECT COALESCE(MAX(num), 0) + 1 AS sig_num FROM aplicacion")
                    sig_num_ap = cursor.fetchone()["sig_num"]
                    if not confirmar_accion(f"¿Agregar aplicación '{nombre_ap}' al catálogo?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute(
                        "INSERT INTO aplicacion (num, nombre, descripcion) VALUES (%s, %s, %s)",
                        (sig_num_ap, nombre_ap, desc_ap),
                    )
                    registrar_bitacora(cursor, self.clave, f"Agregó aplicación '{nombre_ap}' al catálogo.")
                elif accion == "2":
                    num_ap = elegir_catalogo(
                        cursor, "SELECCIONAR APLICACIÓN A MODIFICAR",
                        "SELECT num, nombre, descripcion FROM aplicacion ORDER BY num",
                        [("Nombre", "nombre"), ("Descripción", "descripcion")],
                        "num", "aplicación",
                    )
                    actual = next(r for r in existentes_ap if r["num"] == num_ap)
                    nuevo_nom = input(f"Nuevo nombre [{actual['nombre']}]: ").strip() or actual["nombre"]
                    nueva_desc = input(f"Nueva descripción [{actual['descripcion']}]: ").strip() or actual["descripcion"]
                    if not confirmar_accion(f"¿Confirmar modificación de '{nuevo_nom}'?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute(
                        "UPDATE aplicacion SET nombre = %s, descripcion = %s WHERE num = %s",
                        (nuevo_nom, nueva_desc, num_ap),
                    )
                    registrar_bitacora(cursor, self.clave, f"Modificó aplicación #{num_ap} ('{nuevo_nom}').")
                elif accion == "3":
                    num_ap = elegir_catalogo(
                        cursor, "SELECCIONAR APLICACIÓN A ELIMINAR",
                        "SELECT num, nombre, descripcion FROM aplicacion ORDER BY num",
                        [("Nombre", "nombre"), ("Descripción", "descripcion")],
                        "num", "aplicación",
                    )
                    if not confirmar_accion("¿Confirmar eliminación de la aplicación seleccionada?"):
                        return
                    iniciar_transaccion_segura(db)
                    cursor.execute("DELETE FROM aplicacion WHERE num = %s", (num_ap,))
                    registrar_bitacora(cursor, self.clave, f"Eliminó aplicación #{num_ap} del catálogo.")

            db.conexion.commit()
            print("Catálogo actualizado correctamente.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            if getattr(e, "errno", None) == 1451:
                print("-- No se puede eliminar este registro porque ya está siendo utilizado en el sistema.")
            else:
                print(f"[Error en catálogo]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def gestionar_laboratorios(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- GESTIONAR LABORATORIOS ---", salto_inicial=False)
            print("1. Listar laboratorios")
            print("2. Registrar laboratorio")
            print("3. Eliminar laboratorio")
            sub = input("Elige opción: ").strip()

            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            if sub == "1":
                self._mostrar_lista_laboratorios(cursor)
            elif sub == "2":
                self._mostrar_lista_laboratorios(cursor)
                cursor.execute("SELECT COALESCE(MAX(num), 0) + 1 AS sig FROM laboratorio")
                num = cursor.fetchone()["sig"]
                nombre = input("\nNombre del nuevo laboratorio: ").strip()
                if not confirmar_accion(f"¿Registrar laboratorio #{num} '{nombre}'?"):
                    return
                iniciar_transaccion_segura(db)
                cursor.execute("INSERT INTO laboratorio (num, nombre) VALUES (%s, %s)", (num, nombre))
                registrar_bitacora(cursor, self.clave, f"Registró laboratorio #{num} '{nombre}'.")
                db.conexion.commit()
                print(f"Laboratorio #{num} registrado.")
            elif sub == "3":
                num = elegir_catalogo(
                    cursor, "LABORATORIOS DISPONIBLES",
                    "SELECT num, nombre FROM laboratorio ORDER BY num",
                    [("Nombre", "nombre")], "num", "laboratorio",
                )
                if not confirmar_accion(f"¿Confirmar eliminación del laboratorio #{num}?"):
                    return
                iniciar_transaccion_segura(db)
                cursor.execute("DELETE FROM laboratorio WHERE num = %s", (num,))
                if cursor.rowcount == 0:
                    db.conexion.rollback()
                    print(f"-- Laboratorio #{num} no encontrado.")
                    return
                registrar_bitacora(cursor, self.clave, f"Eliminó laboratorio #{num}.")
                db.conexion.commit()
                print(f"Laboratorio #{num} eliminado.")
            else:
                print("-- Opción inválida.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("-- Número inválido.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error en laboratorio]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def consultar_bitacora(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- CONSULTAR BITÁCORA ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT
                    u.clave,
                    CONCAT(u.nombrePila, ' ', u.primerApell, ' ', COALESCE(u.segApell, '')) AS nombre_usuario,
                    COUNT(b.clave) AS total_movimientos
                FROM usuario u
                LEFT JOIN bitacora b ON u.clave = b.usuario
                GROUP BY u.clave, u.nombrePila, u.primerApell, u.segApell
                ORDER BY u.clave
                """
            )
            usuarios = cursor.fetchall()
            for u in usuarios:
                u["nombre_usuario"] = " ".join(u["nombre_usuario"].split())
            mostrar_tabla(
                "USUARIOS EN EL SISTEMA",
                [("Clave", "clave"), ("Nombre", "nombre_usuario"), ("Movimientos", "total_movimientos")],
                usuarios,
            )

            filtro_usuario = input(
                "\nClave de usuario a consultar [Enter o 'TODOS' para ver toda la bitácora]: "
            ).strip().upper()

            limpiar_pantalla()
            if filtro_usuario and filtro_usuario != "TODOS":
                cursor.execute(
                    """
                    SELECT
                        b.clave,
                        b.fecha,
                        b.hora,
                        b.descripcion,
                        b.usuario,
                        CONCAT(u.nombrePila, ' ', u.primerApell) AS nombre_usuario
                    FROM bitacora b
                    LEFT JOIN usuario u ON b.usuario = u.clave
                    WHERE b.usuario = %s
                    ORDER BY b.clave DESC
                    """,
                    (filtro_usuario,),
                )
                filas = cursor.fetchall()
                titulo_bitacora = f"REGISTROS DE BITÁCORA (USUARIO: {filtro_usuario})"
            else:
                cursor.execute(
                    """
                    SELECT
                        b.clave,
                        b.fecha,
                        b.hora,
                        b.descripcion,
                        b.usuario,
                        CONCAT(u.nombrePila, ' ', u.primerApell) AS nombre_usuario
                    FROM bitacora b
                    LEFT JOIN usuario u ON b.usuario = u.clave
                    ORDER BY b.clave DESC
                    """
                )
                filas = cursor.fetchall()
                titulo_bitacora = "REGISTROS DE BITÁCORA (TODOS LOS USUARIOS)"

            mostrar_tabla(
                titulo_bitacora,
                [("Clave", "clave"), ("Fecha", "fecha"), ("Hora", "hora"),
                 ("Usuario", "usuario"), ("Nombre", "nombre_usuario"),
                 ("Descripción", "descripcion")],
                filas,
            )
        except Error as e:
            print(f"[Error al consultar bitácora]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()


def _mostrar_usuarios_por_rol(rol_esperado: str) -> None:
    db = crear_db()
    cursor = None
    try:
        if not db.conectar():
            return
        cursor = db.conexion.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                u.clave,
                u.nombrePila,
                u.primerApell,
                COALESCE(u.segApell, '') AS segApell
            FROM usuario u
            INNER JOIN usuario_rol ur ON u.clave = ur.usuario
            INNER JOIN rol r ON ur.rol = r.clave
            WHERE LOWER(r.nombre) = LOWER(%s)
            ORDER BY u.clave
            """,
            (rol_esperado,),
        )
        usuarios = cursor.fetchall()
        if not usuarios:
            print(f"-- No hay usuarios registrados con el rol {rol_esperado}.")
            return
        for u in usuarios:
            u["nombre_completo"] = f"{u['nombrePila']} {u['primerApell']} {u['segApell']}".strip()
        mostrar_tabla(
            f"USUARIOS DISPONIBLES PARA {rol_esperado.upper()}",
            [("Clave", "clave"), ("Nombre", "nombre_completo")],
            usuarios,
        )
    except Error as e:
        print(f"[Error al listar usuarios del rol]: {e}")
    except Exception as e:
        print(f"[Error inesperado al listar usuarios]: {e}")
    finally:
        if cursor:
            cursor.close()
        db.desconectar()


def iniciar_sesion(rol_esperado: str) -> Optional[Usuario]:
    limpiar_pantalla()
    imprimir_titulo(f"--- INICIO DE SESIÓN: {rol_esperado.upper()} ---", salto_inicial=False)
    _mostrar_usuarios_por_rol(rol_esperado)
    intentos_restantes = 3
    while intentos_restantes > 0:
        clave = input("\nClave [0 para volver]: ").strip().upper()
        if clave == "0":
            return None

        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return None
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT
                    u.clave,
                    u.nombrePila,
                    u.primerApell,
                    u.segApell,
                    u.fechaRegistro,
                    u.contraseña,
                    r.nombre AS rol_nombre
                FROM usuario u
                INNER JOIN usuario_rol ur ON u.clave = ur.usuario
                INNER JOIN rol r ON ur.rol = r.clave
                WHERE u.clave = %s AND LOWER(r.nombre) = LOWER(%s)
                """,
                (clave, rol_esperado),
            )
            registro = cursor.fetchone()

            if not registro:
                intentos_restantes -= 1
                print(f"-- Usuario inexistente o sin rol {rol_esperado}. Intentos restantes: {intentos_restantes}")
            else:
                contraseña = input("Contraseña: ").strip()
                if registro["contraseña"] != contraseña:
                    intentos_restantes -= 1
                    print(f"-- Contraseña incorrecta. Intentos restantes: {intentos_restantes}")
                    if intentos_restantes > 0 and confirmar_accion("¿Deseas intentar iniciar sesión de nuevo?"):
                        continue
                    return None
                registrar_bitacora(cursor, clave, f"Inició sesión como {rol_esperado}.")
                db.conexion.commit()

                args = dict(
                    clave=registro["clave"],
                    nombre_pila=registro["nombrePila"],
                    primer_apell=registro["primerApell"],
                    seg_apell=registro["segApell"],
                    fecha_registro=str(registro["fechaRegistro"]),
                    contraseña=registro["contraseña"],
                )
                if rol_esperado == "Investigador":
                    cursor.execute("SHOW TABLES LIKE 'investigador_area'")
                    if cursor.fetchone():
                        cursor.execute("""
                            SELECT c.nombre
                            FROM investigador_area ia
                            JOIN catalogo_area_investigacion c ON c.id = ia.area_id
                            WHERE ia.usuario = %s
                        """, (clave,))
                        area = cursor.fetchone()
                        if area:
                            args["area_investigacion"] = area["nombre"]
                    return Investigador(**args)
                if rol_esperado == "Técnico":
                    return Tecnico(**args)
                if rol_esperado == "Administrador":
                    return Administrador(**args)
        except Error as e:
            print(f"[Error durante login]: {e}")
        except Exception as e:
            print(f"[Error inesperado durante login]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

        if intentos_restantes > 0 and not confirmar_accion("¿Deseas intentar iniciar sesión de nuevo?"):
            break

    return None


def main() -> None:
    roles_menu = {
        "1": "Investigador",
        "2": "Técnico",
        "3": "Administrador",
    }

    while True:
        limpiar_pantalla()
        imprimir_titulo("===== INVENTARIO DE NANOMATERIALES =====", salto_inicial=False)
        print("Selecciona tu tipo de usuario:\n")
        print("1. Investigador")
        print("2. Técnico")
        print("3. Administrador")
        print("0. Salir")
        opcion = input("\nOpción: ").strip()

        if opcion == "0":
            if confirmar_accion("¿Seguro que deseas salir del programa?"):
                print("Hasta luego.")
                break
        elif opcion in roles_menu:
            rol = roles_menu[opcion]
            usuario_sesion: Optional[Usuario] = iniciar_sesion(rol)
            if usuario_sesion:
                usuario_sesion.mostrar_menu()
        else:
            print("-- Opción no válida.")
            pausar_pantalla()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nPrograma finalizado.")
