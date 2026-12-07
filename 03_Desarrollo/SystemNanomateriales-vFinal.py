from abc import ABC, abstractmethod
from datetime import datetime
from math import isfinite
import os
import re
from shutil import get_terminal_size
import sys
from textwrap import wrap
from typing import Optional
import mysql.connector
from mysql.connector import Error

if os.name == "nt":
    import msvcrt
else:
    import termios
    import tty


os.system("")

AZUL_TITULO = "\033[1;94m"
RESET_COLOR = "\033[0m"


def limpiar_pantalla() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def pausar_pantalla(mensaje: str = "\nPresiona Enter para continuar...") -> None:
    input(mensaje)


def imprimir_titulo(texto: str, salto_inicial: bool = True) -> None:
    prefijo = "\n" if salto_inicial else ""
    print(f"{prefijo}{AZUL_TITULO}{texto}{RESET_COLOR}")


def mostrar_resumen_datos(titulo: str, pares: list[tuple[str, object]]) -> None:
    """Imprime un resumen estructurado en formato 'Campo : Valor'."""
    imprimir_titulo(f"--- {titulo} ---")
    ancho_etiqueta = max((len(etiqueta) for etiqueta, _ in pares), default=12)
    for etiqueta, valor in pares:
        texto = "No registrado" if valor is None or str(valor).strip() == "" else str(valor)
        print(f"{etiqueta:<{ancho_etiqueta}} : {texto}")
    print("-" * 55)


def pedir_contrasena_oculta(prompt: str = "Contraseña: ") -> str:
    """Lee una contraseña mostrando '*' en consola por cada carácter ingresado."""
    sys.stdout.write(prompt)
    sys.stdout.flush()
    caracteres = []

    if os.name == "nt":
        while True:
            ch = msvcrt.getwch()
            if ch in ("\r", "\n"):
                sys.stdout.write("\n")
                sys.stdout.flush()
                break
            if ch == "\x03":
                raise KeyboardInterrupt
            if ch in ("\b", "\x7f"):
                if caracteres:
                    caracteres.pop()
                    sys.stdout.write("\b \b")
                    sys.stdout.flush()
            elif ch in ("\x00", "\xe0"):
                msvcrt.getwch()
            elif ch.isprintable():
                caracteres.append(ch)
                sys.stdout.write("*")
                sys.stdout.flush()
    else:
        fd = sys.stdin.fileno()
        config_anterior = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while True:
                ch = sys.stdin.read(1)
                if ch in ("\r", "\n"):
                    sys.stdout.write("\r\n")
                    sys.stdout.flush()
                    break
                if ch == "\x03":
                    raise KeyboardInterrupt
                if ch in ("\x7f", "\b"):
                    if caracteres:
                        caracteres.pop()
                        sys.stdout.write("\b \b")
                        sys.stdout.flush()
                elif ch.isprintable():
                    caracteres.append(ch)
                    sys.stdout.write("*")
                    sys.stdout.flush()
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, config_anterior)

    return "".join(caracteres).strip()


def pedir_fecha_obligatoria(etiqueta: str, fecha_minima: Optional[str] = None) -> str:
    while True:
        valor = input(f"{etiqueta} (año-mes-día, AAAA-MM-DD) [obligatorio]: ").strip()
        if not valor:
            print("-- Este campo es obligatorio. Debes ingresar una fecha.")
            continue
        try:
            fecha_dt = datetime.strptime(valor, "%Y-%m-%d")
        except ValueError:
            print("-- Formato inválido. Escribe año-mes-día (ejemplo: 2026-11-24).")
            continue

        if fecha_minima:
            min_dt = datetime.strptime(fecha_minima, "%Y-%m-%d")
            if fecha_dt < min_dt:
                print(f"-- La fecha no puede ser anterior a {fecha_minima}.")
                continue

        return valor


class SystemNano:

    def __init__(self, host: str, usuario: str, password: str, base_datos: str):
        self.__host = host
        self.__usuario = usuario
        self.__password = password
        self.__base_datos = base_datos
        self.__conexion = None

    @property
    def host(self) -> str:
        return self.__host

    @property
    def usuario(self) -> str:
        return self.__usuario

    @property
    def base_datos(self) -> str:
        return self.__base_datos

    @property
    def conexion(self):
        return self.__conexion

    def conectar(self) -> bool:
        try:
            self.__conexion = mysql.connector.connect(
                host=self.__host,
                user=self.__usuario,
                password=self.__password,
                database=self.__base_datos,
            )
            if self.__conexion and self.__conexion.is_connected():
                return True
            return False
        except Error as e:
            print(f"Error al conectar a la base: {e}")
            return False

    def desconectar(self) -> None:
        try:
            if self.__conexion and self.__conexion.is_connected():
                self.__conexion.close()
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
    if db.conexion.in_transaction:
        db.conexion.commit()
    db.conexion.start_transaction()


def preparar_catalogo_areas(db: SystemNano) -> None:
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


def preparar_perfiles_usuario(db: SystemNano) -> None:
    """Crea tablas auxiliares para almacenar grado académico del investigador y certificación del técnico."""
    cursor = db.conexion.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS investigador_perfil (
                usuario VARCHAR(64) NOT NULL PRIMARY KEY,
                grado_academico VARCHAR(120) NOT NULL DEFAULT 'Maestría / Doctorado'
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tecnico_perfil (
                usuario VARCHAR(64) NOT NULL PRIMARY KEY,
                certificacion_segura TINYINT(1) NOT NULL DEFAULT 1,
                turno VARCHAR(40) NOT NULL DEFAULT 'matutino'
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        db.conexion.commit()
    finally:
        cursor.close()


def seleccionar_area_investigacion(cursor) -> tuple[int, str]:
    cursor.execute("SELECT id, nombre FROM catalogo_area_investigacion ORDER BY id")
    areas = cursor.fetchall()
    if not areas:
        raise ValueError("No hay áreas de investigación disponibles.")
    mostrar_tabla("CATÁLOGO DE ÁREAS DE INVESTIGACIÓN", [("Número", "id"), ("Área", "nombre")], areas)
    por_id = {str(area["id"]): area for area in areas}
    while True:
        seleccion = input("Escribe el número de área [0 para cancelar]: ").strip()
        if seleccion == "0":
            raise ValueError("Registro cancelado.")
        if seleccion in por_id:
            area = por_id[seleccion]
            return area["id"], area["nombre"]
        print("-- Elige uno de los números mostrados en el catálogo.")


class OperacionCancelada(Exception):
    pass


def pedir_clave_con_prefijo(
    existentes: list[dict],
    campo_clave: str,
    prefijo_defecto: str,
    etiqueta: str = "registro",
    longitud_num: int = 4,
    max_len: int = 15,
) -> str:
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


def nombre_unidad_completo(unidad):
    texto = str(unidad or "").strip()
    if not texto:
        return "unidad no especificada"
    texto = re.sub(r"\s*\([^)]+\)", "", texto).strip() if "(" in texto else texto
    equivalencias = {
        "mg": "miligramos", "g": "gramos", "kg": "kilogramos",
        "µg": "microgramos", "μg": "microgramos", "ug": "microgramos",
        "ng": "nanogramos", "ml": "mililitros", "l": "litros",
        "µl": "microlitros", "μl": "microlitros", "ul": "microlitros",
        "nm": "nanómetros", "µm": "micrómetros", "μm": "micrómetros",
        "um": "micrómetros", "mm": "milímetros", "cm": "centímetros",
        "m": "metros", "u": "unidades", "pza": "piezas", "pz": "piezas",
    }
    return equivalencias.get(texto.casefold(), texto)


def cantidad_con_unidad(cantidad, unidad):
    if cantidad is None:
        return "No registrado"
    try:
        cantidad_texto = f"{float(cantidad):,.2f}"
    except (ValueError, TypeError, OverflowError):
        cantidad_texto = str(cantidad)
    return f"{cantidad_texto} {nombre_unidad_completo(unidad)}".strip()


def datos_cantidad_unidad(filas, columnas):
    filas = [dict(fila) for fila in filas]
    claves = [clave for _, clave in columnas]
    for fila in filas:
        for campo_unidad in ("unidad", "descripcion_unidad_medida", "unidad_medida"):
            if campo_unidad in claves and fila.get(campo_unidad) is not None:
                fila[campo_unidad] = nombre_unidad_completo(fila[campo_unidad])
    unidad = next((clave for clave in
                   ("unidad", "descripcion_unidad_medida", "unidad_medida")
                   if clave in claves), None)
    if not unidad:
        return columnas, filas
    campos_cantidad = {"disponible", "cantidad_disponible", "cantidadActual",
                       "cantidad_inicial", "cantidadInicial", "nivelMinimo",
                       "cantidad_minima", "cantidad_minima_establecida", "minimo",
                       "stock_actual", "cantidad_requerida", "cantidad_restablecida",
                       "nueva_disponibilidad"}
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


def elegir_catalogo(
    cursor,
    titulo,
    sql,
    columnas,
    campo_clave,
    etiqueta="registro",
    parametros=(),
    retornar_nombre: bool = False,
):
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
    mostrar_tabla(titulo, [("Número", "numero")] + mostradas, numerados)
    while True:
        seleccion = input(f"Escribe el número de {etiqueta} [0 para salir]: ").strip()
        if seleccion == "0":
            raise OperacionCancelada("Selección cancelada.")
        if seleccion.isdecimal() and 1 <= int(seleccion) <= len(registros):
            elegido = registros[int(seleccion) - 1]
            etiqueta_visible = next(
                (str(elegido[c]) for c in ("nombre", "descripcion", "nombre_familia_quimica",
                                            "nanomaterial", "laboratorio", "estado", "nombre_completo")
                 if elegido.get(c) is not None),
                str(elegido[campo_clave]),
            )
            if etiqueta_visible == str(elegido[campo_clave]) and elegido.get("numEstante") is not None:
                lab_txt = f" - {elegido['laboratorio']}" if elegido.get("laboratorio") else ""
                etiqueta_visible = f"Estante {elegido['numEstante']}{lab_txt} ({elegido[campo_clave]})"
            if etiqueta_visible != str(elegido[campo_clave]) and f"({elegido[campo_clave]})" not in etiqueta_visible:
                print(f"Seleccionado: {etiqueta_visible} (código de referencia: {elegido[campo_clave]})")
            else:
                print(f"Seleccionado: {etiqueta_visible}")
            if retornar_nombre:
                return elegido[campo_clave], etiqueta_visible
            return elegido[campo_clave]
        print(f"-- Opción inválida. Elige un número del 1 al {len(registros)} o 0 para salir.")


def elegir_filtro_estado_alerta(cursor) -> Optional[str]:
    """
    Muestra el catálogo de estados de alerta (En seguimiento, Vencido, Atendida, etc.)
    y permite elegir un estado específico o Enter para consultar todas las alertas.
    """
    cursor.execute("SELECT clave, descripcion FROM edo_alerta ORDER BY clave")
    estados = cursor.fetchall()
    if not estados:
        return None
    numerados = [dict(numero=i, **e) for i, e in enumerate(estados, start=1)]
    mostrar_tabla(
        "CATÁLOGO DE ESTADOS DE ALERTA",
        [("Número", "numero"), ("Clave", "clave"), ("Estado", "descripcion")],
        numerados,
    )
    while True:
        seleccion = input(
            "Escribe el número de estado a consultar [Enter = todas, 0 = salir]: "
        ).strip()
        if seleccion == "0":
            raise OperacionCancelada("Consulta de alertas finalizada.")
        if seleccion == "":
            return None
        if seleccion.isdecimal() and 1 <= int(seleccion) <= len(estados):
            elegido = estados[int(seleccion) - 1]
            print(f"Filtrando alertas por estado: {elegido['descripcion']} ({elegido['clave']})")
            return elegido["clave"]
        print(f"-- Opción inválida. Elige un número del 1 al {len(estados)}, Enter para todas o 0 para salir.")


def preparar_registro_entregas(db: SystemNano) -> None:
    cursor = db.conexion.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS entrega_material (
                numero INT PRIMARY KEY AUTO_INCREMENT,
                experimento_inv INT NOT NULL,
                nanomaterial VARCHAR(15) NOT NULL,
                lote VARCHAR(15) NOT NULL,
                investigador VARCHAR(10) NOT NULL,
                tecnico VARCHAR(10) NOT NULL,
                cantidadEntregada DECIMAL(10,2) NOT NULL,
                fechaEntrega DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (experimento_inv) REFERENCES experimento_inv(num),
                FOREIGN KEY (nanomaterial) REFERENCES nanomaterial(codigo),
                FOREIGN KEY (lote) REFERENCES lote(clave),
                FOREIGN KEY (investigador) REFERENCES usuario(clave),
                FOREIGN KEY (tecnico) REFERENCES usuario(clave),
                CHECK (cantidadEntregada > 0)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        db.conexion.commit()
    finally:
        cursor.close()


def elegir_registro_numerado(registros, titulo, columnas, etiqueta):
    if not registros:
        raise OperacionCancelada("No hay registros pendientes para seleccionar.")
    filas = [dict(numero=i, **fila) for i, fila in enumerate(registros, 1)]
    mostrar_tabla(titulo, [("Número de opción", "numero")] + columnas, filas)
    while True:
        seleccion = input(f"Escribe el número de {etiqueta} [0 para cancelar]: ").strip()
        if seleccion == "0":
            raise OperacionCancelada("Operación cancelada.")
        if seleccion.isdecimal() and 1 <= int(seleccion) <= len(registros):
            return registros[int(seleccion) - 1]
        print(f"-- Elige un número del 1 al {len(registros)} o 0 para cancelar.")


def elegir_nanomaterial(cursor, retornar_nombre: bool = False):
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
         ("Cantidad disponible", "disponible"), ("Unidad", "unidad")],
        "codigo",
        "nanomaterial",
        retornar_nombre=retornar_nombre,
    )


def elegir_lote(cursor, retornar_nombre: bool = False):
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
         ("Cantidad disponible", "disponible"), ("Unidad", "unidad")],
        "clave",
        "lote",
        retornar_nombre=retornar_nombre,
    )


def elegir_experimento(cursor, retornar_nombre: bool = False):
    return elegir_catalogo(
        cursor,
        "CATÁLOGO DE EXPERIMENTOS",
        "SELECT num, nombre FROM experimento_inv ORDER BY num",
        [("Experimento", "nombre")],
        "num",
        "experimento",
        retornar_nombre=retornar_nombre,
    )


def elegir_estado_alerta(cursor, retornar_nombre: bool = False):
    return elegir_catalogo(
        cursor,
        "ESTADOS DE ALERTA",
        "SELECT clave, descripcion FROM edo_alerta ORDER BY clave",
        [("Clave", "clave"), ("Estado", "descripcion")],
        "clave",
        "estado",
        retornar_nombre=retornar_nombre,
    )


def mostrar_tabla(titulo: str, columnas: list, filas: list, ancho_maximo: int = 42) -> None:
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


def mostrar_ficha(titulo: str, columnas: list, filas: list) -> None:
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


def mostrar_catalogo_general_horizontal(filas):
    imprimir_titulo("--- CATÁLOGO GENERAL DE NANOMATERIALES ---")
    if not filas:
        print("No hay nanomateriales registrados.")
        return

    ancho_consola = get_terminal_size(fallback=(120, 25)).columns
    if ancho_consola >= 117:
        anchos = [9, 26, 16, 17, 20, 10]
    elif ancho_consola >= 99:
        anchos = [9, 21, 12, 12, 16, 10]
    elif ancho_consola >= 87:
        anchos = [9, 17, 10, 10, 13, 9]
    elif ancho_consola >= 79:
        anchos = [8, 15, 9, 9, 11, 8]
    else:
        print("Amplía la ventana de la consola a 80 columnas o más para ver la tabla completa.")
        return

    encabezados = ["Código", "Nanomaterial", "Tipo", "Aplicación", "Disponible", "Estado"]
    borde = "+-" + "-+-".join("-" * ancho for ancho in anchos) + "-+"

    def imprimir_fila(valores):
        celdas = []
        for valor, ancho in zip(valores, anchos):
            partes = str(valor if valor is not None else "No registrado").splitlines() or [""]
            lineas = []
            for parte in partes:
                lineas.extend(wrap(parte, width=ancho, break_long_words=True,
                                   break_on_hyphens=False) or [""])
            celdas.append(lineas)
        for indice in range(max(len(celda) for celda in celdas)):
            print("| " + " | ".join((celda[indice] if indice < len(celda) else "").ljust(ancho)
                                    for celda, ancho in zip(celdas, anchos)) + " |")

    print(borde)
    imprimir_fila(encabezados)
    print(borde)
    for fila in filas:
        imprimir_fila([
            fila["codigo"], fila["nombre"], fila["descripcion_tipo"],
            fila["aplicacion_principal"],
            cantidad_con_unidad(fila["cantidad_disponible"], fila["descripcion_unidad_medida"]),
            fila["descripcion_estado"],
        ])
        print(borde)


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
        if titulo == "CATÁLOGO GENERAL DE NANOMATERIALES":
            mostrar_catalogo_general_horizontal(filas)
        else:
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
               COALESCE((SELECT GROUP_CONCAT(DISTINCT a.nombre ORDER BY a.nombre SEPARATOR ', ')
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
         ("Cantidad disponible", "cantidad_disponible"), ("Estado", "descripcion_estado")],
        minimo=15,
    )


def consulta_detalle_nanomaterial():
    while True:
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
                       COALESCE((SELECT GROUP_CONCAT(DISTINCT a.descripcion ORDER BY a.descripcion SEPARATOR '; ')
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
        except OperacionCancelada:
            return
        except Error as e:
            print(f"[Error al consultar ficha del nanomaterial]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
        pausar_pantalla()


def consulta_experimento_completo():
    """
    Muestra los datos generales del experimento en cabecera/ficha
    y los nanomateriales requeridos en tabla separada, regresando al
    catálogo de experimentos al presionar Enter hasta que el usuario salga con 0.
    """
    while True:
        limpiar_pantalla()
        imprimir_titulo("--- CONSULTAR INFORMACIÓN COMPLETA DE EXPERIMENTO ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            numero = elegir_experimento(cursor)

            limpiar_pantalla()
            cursor.execute(
                """
                SELECT e.num AS numero_experimento,
                       e.nombre AS nombre,
                       e.descripcion AS descripcion,
                       e.fechaInicio AS fecha_inicio,
                       e.fechaFinal AS fecha_final,
                       COALESCE(
                           NULLIF(
                               GROUP_CONCAT(
                                   DISTINCT TRIM(CONCAT_WS(' ', u.nombrePila, u.primerApell, u.segApell))
                                   ORDER BY u.clave SEPARATOR ', '
                               ),
                               ''
                           ),
                           'Sin investigador asignado'
                       ) AS nombre_usuario,
                       lab.nombre AS nombre_laboratorio
                FROM experimento_inv e
                JOIN laboratorio lab ON lab.num = e.laboratorio
                LEFT JOIN experInv_usuario eu ON eu.experimento_inv = e.num
                LEFT JOIN usuario u ON u.clave = eu.usuario
                WHERE e.num = %s
                GROUP BY e.num, e.nombre, e.descripcion, e.fechaInicio, e.fechaFinal, lab.nombre
                """,
                (numero,),
            )
            datos_exp = cursor.fetchone()
            if not datos_exp:
                print("-- No se encontró el experimento seleccionado.")
            else:
                mostrar_ficha(
                    "DATOS GENERALES DEL EXPERIMENTO",
                    [("Número de experimento", "numero_experimento"),
                     ("Nombre", "nombre"),
                     ("Descripción", "descripcion"),
                     ("Fecha de inicio", "fecha_inicio"),
                     ("Fecha de finalización", "fecha_final"),
                     ("Investigador", "nombre_usuario"),
                     ("Laboratorio", "nombre_laboratorio")],
                    [datos_exp],
                )

                cursor.execute(
                    """
                    SELECT nm.nombre AS nombre_nanomaterial,
                           um.descripcion AS descripcion_unidad_medida,
                           ein.cantidadReque AS cantidad_requerida
                    FROM expeInv_Nano ein
                    JOIN nanomaterial nm ON nm.codigo = ein.nanomaterial
                    JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                    WHERE ein.experimento_inv = %s
                    ORDER BY nm.codigo
                    """,
                    (numero,),
                )
                materiales = cursor.fetchall()
                mostrar_tabla(
                    "NANOMATERIALES REQUERIDOS EN EL EXPERIMENTO",
                    [("Nanomaterial", "nombre_nanomaterial"),
                     ("Unidad", "descripcion_unidad_medida"),
                     ("Cantidad requerida", "cantidad_requerida")],
                    materiales,
                )
                if len(materiales) < 5:
                    print(f"[AVISO] El experimento tiene {len(materiales)} nanomaterial(es); se recomiendan al menos 5.")
        except OperacionCancelada:
            return
        except Error as e:
            print(f"[Error al consultar experimento]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
        pausar_pantalla()


def consulta_nanomateriales_por_aplicacion():
    """
    Muestra el catálogo de aplicaciones para elegir una, lista sus nanomateriales
    y al presionar Enter regresa al catálogo de aplicaciones hasta salir con 0.
    """
    while True:
        limpiar_pantalla()
        imprimir_titulo("--- BUSCAR NANOMATERIALES POR APLICACIÓN ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            num_ap = elegir_catalogo(
                cursor,
                "CATÁLOGO DE APLICACIONES DE NANOMATERIALES",
                "SELECT num, nombre, descripcion FROM aplicacion ORDER BY num",
                [("Aplicación", "nombre"), ("Descripción", "descripcion")],
                "num",
                "aplicación",
            )

            limpiar_pantalla()
            cursor.execute("SELECT nombre, descripcion FROM aplicacion WHERE num = %s", (num_ap,))
            app_info = cursor.fetchone()
            titulo_tabla = (
                f"NANOMATERIALES PARA APLICACIÓN: {app_info['nombre'].upper()}"
                if app_info else "NANOMATERIALES POR APLICACIÓN"
            )
            if app_info and app_info.get("descripcion"):
                imprimir_titulo(f"Aplicación: {app_info['nombre']}", salto_inicial=False)
                print(f"Descripción: {app_info['descripcion']}")

            cursor.execute(
                """
                SELECT DISTINCT nm.codigo AS codigo,
                       nm.nombre AS nombre_nanomaterial,
                       tn.descripcion AS tipo_nanomaterial,
                       um.descripcion AS descripcion_unidad_medida,
                       COALESCE((SELECT SUM(l.cantidadActual) FROM lote l
                                 WHERE l.nanomaterial = nm.codigo), 0) AS disponible
                FROM nano_apli na
                JOIN nanomaterial nm ON nm.codigo = na.nanomaterial
                JOIN tipoNano tn ON tn.codigo = nm.tipoNano
                JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                WHERE na.aplicacion = %s
                ORDER BY nm.codigo
                """,
                (num_ap,),
            )
            mostrar_tabla(
                titulo_tabla,
                [("Código", "codigo"),
                 ("Nanomaterial", "nombre_nanomaterial"),
                 ("Tipo", "tipo_nanomaterial"),
                 ("Unidad", "descripcion_unidad_medida"),
                 ("Cantidad disponible", "disponible")],
                cursor.fetchall(),
            )
        except OperacionCancelada:
            return
        except Error as e:
            print(f"[Error al buscar nanomateriales por aplicación]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
        pausar_pantalla()


def consulta_alertas_pendientes():
    """
    Muestra catálogo de estados de alerta y al presionar Enter regresa al
    mismo catálogo de estados hasta que el usuario elija salir con 0.
    """
    while True:
        limpiar_pantalla()
        imprimir_titulo("--- CONSULTA DE ALERTAS DE INVENTARIO ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            clave_estado = elegir_filtro_estado_alerta(cursor)

            limpiar_pantalla()
            if clave_estado:
                cursor.execute(
                    """
                    SELECT ai.num AS numero, ai.lote AS lote,
                           nm.nombre AS nombre_nanomaterial,
                           ea.descripcion AS descripcion_tipo_alerta,
                           l.cantidadActual AS cantidad_disponible,
                           l.nivelMinimo AS cantidad_minima,
                           um.descripcion AS unidad,
                           ai.fechaGeneracion AS fecha_generacion_alerta,
                           ai.fechaResolucion AS fecha_resolucion
                    FROM alertaInventario ai
                    JOIN edo_alerta ea ON ea.clave = ai.edo_alerta
                    JOIN lote l ON l.clave = ai.lote
                    JOIN nanomaterial nm ON nm.codigo = l.nanomaterial
                    JOIN unidadMedida um ON um.codigo = COALESCE(l.unidadmedida, nm.unidadMedida)
                    WHERE ai.edo_alerta = %s
                    ORDER BY ai.fechaGeneracion DESC, ai.num
                    """,
                    (clave_estado,),
                )
                titulo = f"ALERTAS DE INVENTARIO (ESTADO: {clave_estado})"
            else:
                cursor.execute(
                    """
                    SELECT ai.num AS numero, ai.lote AS lote,
                           nm.nombre AS nombre_nanomaterial,
                           ea.descripcion AS descripcion_tipo_alerta,
                           l.cantidadActual AS cantidad_disponible,
                           l.nivelMinimo AS cantidad_minima,
                           um.descripcion AS unidad,
                           ai.fechaGeneracion AS fecha_generacion_alerta,
                           ai.fechaResolucion AS fecha_resolucion
                    FROM alertaInventario ai
                    JOIN edo_alerta ea ON ea.clave = ai.edo_alerta
                    JOIN lote l ON l.clave = ai.lote
                    JOIN nanomaterial nm ON nm.codigo = l.nanomaterial
                    JOIN unidadMedida um ON um.codigo = COALESCE(l.unidadmedida, nm.unidadMedida)
                    ORDER BY ai.fechaGeneracion DESC, ai.num
                    """
                )
                titulo = "ALERTAS DE INVENTARIO (TODAS)"

            mostrar_ficha(
                titulo,
                [("Alerta", "numero"), ("Lote", "lote"),
                 ("Nanomaterial", "nombre_nanomaterial"), ("Estado de la alerta", "descripcion_tipo_alerta"),
                 ("Cantidad disponible", "cantidad_disponible"), ("Unidad", "unidad"),
                 ("Cantidad mínima", "cantidad_minima"), ("Generación", "fecha_generacion_alerta"),
                 ("Resolución", "fecha_resolucion")],
                cursor.fetchall(),
            )
        except OperacionCancelada:
            return
        except Error as e:
            print(f"[Error al consultar alertas]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
        pausar_pantalla()


def validar_cantidad(valor: float, *, permitir_cero: bool = False) -> float:
    if not isfinite(valor) or valor < 0 or (not permitir_cero and valor == 0):
        raise ValueError("La cantidad debe ser un número válido "
                         + ("mayor o igual a cero." if permitir_cero else "mayor que cero."))
    return valor


def confirmar_accion(mensaje: str) -> bool:
    while True:
        resp = input(f"{mensaje} (sí/no): ").strip().lower()
        if resp in ("s", "si", "sí"):
            return True
        if resp in ("n", "no"):
            print("Operación cancelada.")
            return False
        print("-- Responde con 'sí' para confirmar o 'no' para cancelar (también se aceptan s y n).")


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
        self.__clave = clave
        self.__nombre_pila = nombre_pila
        self.__primer_apell = primer_apell
        self.__seg_apell = seg_apell
        self.__fecha_registro = fecha_registro
        self.__contraseña = contraseña

    @property
    def clave(self) -> str:
        return self.__clave

    @property
    def nombre_pila(self) -> str:
        return self.__nombre_pila

    @property
    def primer_apell(self) -> str:
        return self.__primer_apell

    @property
    def seg_apell(self) -> Optional[str]:
        return self.__seg_apell

    @property
    def fecha_registro(self) -> Optional[str]:
        return self.__fecha_registro

    @property
    def nombre_completo(self) -> str:
        apellidos = f"{self.__primer_apell} {self.__seg_apell or ''}".strip()
        return f"{self.__nombre_pila} {apellidos}".strip()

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
        self.__area_investigacion = area_investigacion
        self.__grado_academico = grado_academico

    @property
    def area_investigacion(self) -> str:
        return self.__area_investigacion

    @property
    def grado_academico(self) -> str:
        return self.__grado_academico

    def obtener_rol(self) -> str:
        return "Investigador"

    def mostrar_menu(self) -> None:
        while True:
            limpiar_pantalla()
            imprimir_titulo("===== MENÚ INVESTIGADOR =====", salto_inicial=False)
            print(f"Sesión activa: {self.nombre_completo} ({self.clave})\n")
            print("1. Consultar catálogo de nanomateriales")
            print("2. Movimiento de experimento")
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
                "2": self.movimiento_experimento,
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

    def movimiento_experimento(self) -> None:
        """Submenú con Registrar, Modificar y Eliminar experimento."""
        while True:
            limpiar_pantalla()
            imprimir_titulo("===== MOVIMIENTO DE EXPERIMENTO =====", salto_inicial=False)
            print(f"Investigador: {self.nombre_completo} ({self.clave})\n")
            print("1. Registrar experimento")
            print("2. Modificar experimento")
            print("3. Eliminar experimento")
            print("0. Volver")
            op = input("\nOpción: ").strip()
            if op == "0":
                return
            if op == "1":
                self.registrar_experimento()
            elif op == "2":
                self.modificar_experimento()
            elif op == "3":
                self.eliminar_experimento()
            else:
                print("-- Opción no válida.")
                pausar_pantalla()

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
            if not nombre:
                print("-- El nombre del experimento es obligatorio.")
                return
            descripcion = input("Descripción: ").strip()
            fecha_inicio = input("Fecha inicio (YYYY-MM-DD) [Enter para hoy]: ").strip()
            if not fecha_inicio:
                fecha_inicio = datetime.now().strftime("%Y-%m-%d")
            fecha_fin = input("Fecha final estimada (YYYY-MM-DD) [opcional]: ").strip() or None

            id_lab, nombre_lab = elegir_catalogo(
                cursor,
                "LABORATORIOS DISPONIBLES",
                "SELECT num, nombre FROM laboratorio ORDER BY num",
                [("Nombre", "nombre")],
                "num",
                "laboratorio",
                retornar_nombre=True,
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
                eleccion = input(f"Escribe el número de material #{len(requeridos) + 1} [0 para terminar]: ").strip()
                if eleccion == "0":
                    if len(requeridos) >= 5:
                        break
                    print("-- Debes agregar al menos 5 nanomateriales distintos.")
                    continue
                if not eleccion.isdecimal() or not (1 <= int(eleccion) <= len(disponibles)):
                    print("-- Escribe un número válido del catálogo.")
                    continue
                material = disponibles[int(eleccion) - 1]
                codigo = material["codigo"]
                try:
                    cantidad = validar_cantidad(float(input(
                        f"Cantidad requerida ({nombre_unidad_completo(material['unidad'])}): ").strip()))
                except ValueError:
                    print("-- Ingresa una cantidad numérica mayor que cero.")
                    continue
                requeridos[codigo] = cantidad
                disponibles.pop(int(eleccion) - 1)
                if len(requeridos) >= 5:
                    print("Puedes agregar otro material o escribir 0 para terminar.")

            mostrar_resumen_datos(
                "RESUMEN DEL EXPERIMENTO A REGISTRAR",
                [
                    ("Experimento", f"#{num_exp}"),
                    ("Nombre", nombre),
                    ("Descripción", descripcion or "Sin descripción"),
                    ("Laboratorio", nombre_lab),
                    ("Fecha inicio", fecha_inicio),
                    ("Fecha final", fecha_fin or "No definida"),
                    ("Responsable", f"{self.nombre_completo} ({self.clave})"),
                    ("Materiales", len(requeridos)),
                ],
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
                f"Registró el experimento {num_exp} '{nombre}' en el laboratorio {nombre_lab}.",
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

    def modificar_experimento(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            num_exp = elegir_catalogo(
                cursor,
                f"MIS EXPERIMENTOS ({self.nombre_completo.upper()})",
                """
                SELECT DISTINCT e.num, e.nombre, e.fechaInicio, e.fechaFinal
                FROM experimento_inv e
                JOIN experInv_usuario eu ON eu.experimento_inv = e.num
                WHERE eu.usuario = %s ORDER BY e.num
                """,
                [("Experimento", "nombre"), ("Inicio", "fechaInicio"), ("Fin", "fechaFinal")],
                "num", "experimento", parametros=(self.clave,),
            )

            while True:
                limpiar_pantalla()
                cursor.execute(
                    """SELECT e.nombre, e.descripcion, e.fechaInicio, e.fechaFinal, e.laboratorio,
                              lab.nombre AS nombre_laboratorio FROM experimento_inv e
                       LEFT JOIN laboratorio lab ON lab.num = e.laboratorio
                       JOIN experInv_usuario eu ON eu.experimento_inv = e.num
                       WHERE e.num = %s AND eu.usuario = %s LIMIT 1""",
                    (num_exp, self.clave),
                )
                exp = cursor.fetchone()
                if not exp:
                    print("-- El experimento ya no está disponible.")
                    return
                mostrar_resumen_datos("MODIFICAR EXPERIMENTO", [
                    ("Experimento", f"#{num_exp}"),
                    ("Nombre", exp["nombre"]),
                    ("Descripción", exp["descripcion"]),
                    ("Fecha inicio", exp["fechaInicio"]),
                    ("Fecha final", exp["fechaFinal"]),
                    ("Laboratorio", exp["nombre_laboratorio"]),
                ])
                print("1. Modificar nombre del experimento")
                print("2. Modificar descripción del experimento")
                print("3. Agregar nanomaterial")
                print("4. Eliminar nanomaterial")
                print("5. Modificar fecha de inicio")
                print("6. Modificar fecha final")
                print("7. Cambiar laboratorio asignado")
                print("0. Volver")
                op = input("\nOpción: ").strip()
                if op == "0":
                    return
                if op not in ("1", "2", "3", "4", "5", "6", "7"):
                    print("-- Opción no válida.")
                    pausar_pantalla()
                    continue

                try:
                    if op in ("1", "2", "5", "6", "7"):
                        campo = {"1": "nombre", "2": "descripcion",
                                 "5": "fechaInicio", "6": "fechaFinal", "7": "laboratorio"}[op]
                        anterior = exp[campo]
                        if op == "7":
                            nuevo, visible = elegir_catalogo(
                                cursor, "LABORATORIOS DISPONIBLES",
                                "SELECT num, nombre FROM laboratorio ORDER BY num",
                                [("Nombre", "nombre")], "num", "laboratorio", retornar_nombre=True,
                            )
                            anterior = exp["nombre_laboratorio"]
                        elif op in ("5", "6"):
                            nuevo = input("Nueva fecha (AAAA-MM-DD)" +
                                          (" [vacío para quitar fecha final]" if op == "6" else "") + ": ").strip()
                            if not nuevo and op == "6":
                                nuevo = None
                            else:
                                fecha = datetime.strptime(nuevo, "%Y-%m-%d").date()
                                if op == "5" and exp["fechaFinal"] and fecha > exp["fechaFinal"]:
                                    raise ValueError("La fecha de inicio no puede ser posterior a la fecha final.")
                                if op == "6" and fecha < exp["fechaInicio"]:
                                    raise ValueError("La fecha final no puede ser anterior a la fecha de inicio.")
                            visible = nuevo or "Sin fecha final"
                        else:
                            nuevo = input(
                                "Nuevo nombre: " if op == "1" else "Nueva descripción: "
                            ).strip()
                            if not nuevo:
                                print("-- El campo no puede quedar vacío.")
                                pausar_pantalla()
                                continue
                            visible = nuevo
                        mostrar_resumen_datos("RESUMEN DEL CAMBIO", [
                            ("Valor actual", anterior), ("Nuevo valor", visible),
                        ])
                        if not confirmar_accion("¿Confirmar modificación?"):
                            pausar_pantalla()
                            continue
                        iniciar_transaccion_segura(db)
                        cursor.execute(
                            f"UPDATE experimento_inv SET {campo} = %s WHERE num = %s "
                            "AND EXISTS (SELECT 1 FROM experInv_usuario WHERE experimento_inv = %s AND usuario = %s)",
                            (nuevo, num_exp, num_exp, self.clave),
                        )
                        detalle = f"Modificó {campo} del experimento #{num_exp}."
                    else:
                        cursor.execute("""
                            SELECT en.nanomaterial AS codigo, nm.nombre,
                                   en.cantidadReque AS cantidad_requerida, um.descripcion AS unidad
                            FROM expeInv_Nano en
                            JOIN nanomaterial nm ON nm.codigo = en.nanomaterial
                            JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                            WHERE en.experimento_inv = %s ORDER BY nm.codigo
                        """, (num_exp,))
                        materiales = cursor.fetchall()
                        columnas = [("Código", "codigo"), ("Nanomaterial", "nombre"),
                                    ("Cantidad requerida", "cantidad_requerida"), ("Unidad", "unidad")]
                        mostrar_tabla("NANOMATERIALES DEL EXPERIMENTO", columnas, materiales)
                        cursor.execute("SELECT 1 FROM movimientoInven WHERE experimento_inv = %s AND tipoMovimiento = 'Salida' LIMIT 1", (num_exp,))
                        if cursor.fetchone():
                            print("-- Este experimento ya tiene salidas registradas. No se pueden modificar sus materiales desde este menú.")
                            pausar_pantalla()
                            continue
                        if op == "3":
                            pausar_pantalla("\nPresiona Enter para consultar los nanomateriales que puedes agregar...")
                            codigo, nombre = elegir_catalogo(
                                cursor, "NANOMATERIALES NO ASOCIADOS Y DISPONIBLES",
                                """SELECT nm.codigo, nm.nombre, um.descripcion AS unidad,
                                    COALESCE(SUM(CASE WHEN l.fechaVencimiento >= CURDATE() THEN l.cantidadActual ELSE 0 END), 0) AS disponible
                                    FROM nanomaterial nm
                                    JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                                    LEFT JOIN lote l ON l.nanomaterial = nm.codigo
                                    WHERE NOT EXISTS (SELECT 1 FROM expeInv_Nano en WHERE en.experimento_inv = %s AND en.nanomaterial = nm.codigo)
                                    AND NOT EXISTS (SELECT 1 FROM lote lv WHERE lv.nanomaterial = nm.codigo AND lv.fechaVencimiento < CURDATE() AND lv.cantidadActual > 0)
                                    AND NOT EXISTS (SELECT 1 FROM alertaInventario ai JOIN lote la ON la.clave = ai.lote JOIN edo_alerta ea ON ea.clave = ai.edo_alerta WHERE la.nanomaterial = nm.codigo AND (ai.fechaResolucion IS NULL OR ea.clave = 'EA-0001'))
                                    GROUP BY nm.codigo, nm.nombre, um.descripcion HAVING disponible > 0 ORDER BY nm.codigo""",
                                [("Código", "codigo"), ("Nombre", "nombre"), ("Disponible", "disponible"), ("Unidad", "unidad")],
                                "codigo", "nanomaterial", parametros=(num_exp,), retornar_nombre=True,
                            )
                            cursor.execute("""SELECT um.descripcion AS unidad,
                                COALESCE((SELECT SUM(l.cantidadActual) FROM lote l WHERE l.nanomaterial = nm.codigo AND l.fechaVencimiento >= CURDATE()), 0) AS disponible
                                FROM nanomaterial nm JOIN unidadMedida um ON um.codigo = nm.unidadMedida WHERE nm.codigo = %s""", (codigo,))
                            datos = cursor.fetchone()
                            cantidad = validar_cantidad(float(input(f"Cantidad requerida ({nombre_unidad_completo(datos['unidad'])}): ").strip()))
                            if cantidad > float(datos["disponible"]):
                                raise ValueError("La cantidad supera la existencia disponible.")
                            mostrar_resumen_datos("MATERIAL A AGREGAR", [("Nanomaterial", nombre), ("Cantidad", cantidad_con_unidad(cantidad, datos["unidad"]))])
                            if not confirmar_accion("¿Confirmar adición del nanomaterial?"):
                                pausar_pantalla()
                                continue
                        else:
                            if len({m["codigo"] for m in materiales}) <= 5:
                                print("-- El experimento debe conservar al menos 5 nanomateriales distintos. Agrega otro antes de eliminar uno.")
                                pausar_pantalla()
                                continue
                            elegido = elegir_registro_numerado(materiales, "ELIMINAR NANOMATERIAL", columnas, "nanomaterial")
                            codigo = elegido["codigo"]
                            if not confirmar_accion(f"¿Eliminar {elegido['nombre']} del experimento?"):
                                pausar_pantalla()
                                continue
                        iniciar_transaccion_segura(db)
                        cursor.execute("SELECT num FROM experimento_inv WHERE num = %s FOR UPDATE", (num_exp,))
                        if not cursor.fetchone():
                            raise ValueError("El experimento ya no existe.")
                        cursor.execute("SELECT 1 FROM experInv_usuario WHERE experimento_inv = %s AND usuario = %s LIMIT 1", (num_exp, self.clave))
                        if not cursor.fetchone():
                            raise ValueError("El experimento no está asociado a tu usuario.")
                        cursor.execute("SELECT 1 FROM movimientoInven WHERE experimento_inv = %s AND tipoMovimiento = 'Salida' LIMIT 1", (num_exp,))
                        if cursor.fetchone():
                            raise ValueError("El experimento ya tiene salidas registradas.")
                        if op == "3":
                            cursor.execute("SELECT 1 FROM expeInv_Nano WHERE experimento_inv = %s AND nanomaterial = %s", (num_exp, codigo))
                            if cursor.fetchone():
                                raise ValueError("El nanomaterial ya está asociado al experimento.")
                            cursor.execute("INSERT INTO expeInv_Nano (nanomaterial, experimento_inv, cantidadReque) VALUES (%s, %s, %s)", (codigo, num_exp, cantidad))
                            detalle = f"Agregó {codigo} al experimento #{num_exp}."
                        else:
                            cursor.execute("SELECT COUNT(DISTINCT nanomaterial) AS total FROM expeInv_Nano WHERE experimento_inv = %s", (num_exp,))
                            if cursor.fetchone()["total"] <= 5:
                                raise ValueError("El experimento debe conservar al menos 5 nanomateriales distintos.")
                            cursor.execute("DELETE FROM expeInv_Nano WHERE experimento_inv = %s AND nanomaterial = %s", (num_exp, codigo))
                            detalle = f"Eliminó {codigo} del experimento #{num_exp}."
                    registrar_bitacora(cursor, self.clave, detalle)
                    db.conexion.commit()
                    print("Cambios guardados correctamente.")
                except OperacionCancelada as e:
                    db.conexion.rollback()
                    print(f"-- {e}")
                except (ValueError, Error) as e:
                    db.conexion.rollback()
                    print(f"-- {e}")
                pausar_pantalla()
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al modificar experimento]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()
            pausar_pantalla()

    def eliminar_experimento(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- ELIMINAR EXPERIMENTO ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            num_exp = elegir_catalogo(
                cursor,
                f"MIS EXPERIMENTOS ({self.nombre_completo.upper()})",
                """
                SELECT e.num, e.nombre, e.fechaInicio
                FROM experimento_inv e
                INNER JOIN experInv_usuario eu ON e.num = eu.experimento_inv
                WHERE eu.usuario = %s
                ORDER BY e.num
                """,
                [("Experimento", "nombre"), ("Fecha inicio", "fechaInicio")],
                "num",
                "experimento",
                parametros=(self.clave,),
            )

            cursor.execute("SELECT num, nombre, fechaInicio FROM experimento_inv WHERE num = %s", (num_exp,))
            exp = cursor.fetchone()
            if not exp:
                print("-- Experimento no encontrado.")
                return

            mostrar_resumen_datos(
                "EXPERIMENTO A ELIMINAR",
                [
                    ("Número", f"#{exp['num']}"),
                    ("Nombre", exp["nombre"]),
                    ("Fecha inicio", exp["fechaInicio"]),
                ],
            )
            if not confirmar_accion(f"¿Confirmar eliminación permanente del experimento #{num_exp}?"):
                return

            iniciar_transaccion_segura(db)
            cursor.execute("DELETE FROM expeInv_Nano WHERE experimento_inv = %s", (num_exp,))
            cursor.execute("DELETE FROM experInv_usuario WHERE experimento_inv = %s", (num_exp,))
            cursor.execute("DELETE FROM experimento_inv WHERE num = %s", (num_exp,))
            registrar_bitacora(
                cursor, self.clave, f"Eliminó el experimento #{num_exp} ('{exp['nombre']}')."
            )
            db.conexion.commit()
            print(f"Experimento #{num_exp} eliminado correctamente.")
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            if getattr(e, "errno", None) == 1451:
                print("-- No se puede eliminar este experimento porque ya tiene movimientos o entregas registradas.")
            else:
                print(f"[Error al eliminar experimento]: {e}")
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

            num_exp, nombre_exp = elegir_catalogo(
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
                retornar_nombre=True,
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
                    COALESCE(SUM(CASE WHEN l.fechaVencimiento >= CURDATE() THEN l.cantidadActual ELSE 0 END), 0) AS disponible,
                    COALESCE(SUM(l.cantidadActual), 0) AS stock_total,
                    um.descripcion AS unidad,
                    (
                        SELECT GROUP_CONCAT(DISTINCT ea.descripcion SEPARATOR ', ')
                        FROM alertaInventario ai
                        JOIN lote l2 ON l2.clave = ai.lote
                        JOIN edo_alerta ea ON ea.clave = ai.edo_alerta
                        WHERE l2.nanomaterial = nm.codigo
                          AND (ai.fechaResolucion IS NULL OR ea.clave = 'EA-0001')
                    ) AS alertas_activas,
                    EXISTS(
                        SELECT 1 FROM lote l3
                        WHERE l3.nanomaterial = nm.codigo
                          AND l3.fechaVencimiento < CURDATE()
                          AND l3.cantidadActual > 0
                    ) AS tiene_vencidos
                FROM nanomaterial nm
                INNER JOIN unidadMedida um ON nm.unidadMedida = um.codigo
                LEFT JOIN lote l ON nm.codigo = l.nanomaterial
                GROUP BY nm.codigo, nm.nombre, um.descripcion
                ORDER BY nm.codigo
                """
            )
            todos_materiales = cursor.fetchall()

            disponibles = []
            no_disponibles = []
            for mat in todos_materiales:
                disp = float(mat["disponible"])
                motivos = []
                if mat["alertas_activas"]:
                    motivos.append(f"En alerta ({mat['alertas_activas']})")
                if mat["tiene_vencidos"]:
                    motivos.append("Lote vencido")
                if disp <= 0:
                    motivos.append("Sin existencias disponibles")

                if motivos or disp <= 0:
                    mat["motivo_no_disp"] = " / ".join(motivos) if motivos else "No disponible"
                    no_disponibles.append(mat)
                else:
                    disponibles.append(mat)

            if no_disponibles:
                imprimir_titulo("[AVISO] NANOMATERIALES NO DISPONIBLES POR EL MOMENTO (EN ALERTA / VENCIDOS / SIN STOCK):")
                for nd in no_disponibles:
                    print(f"  - {nd['codigo']} ({nd['nombre']}): {nd['motivo_no_disp']} -> No disponible por el momento.")
                print("Los siguientes nanomateriales SÍ están disponibles para solicitar:\n")

            if not disponibles:
                print("-- Ningún nanomaterial está disponible para solicitar por el momento.")
                return

            solicitados = {}
            total_en_exp = len(existentes_exp)
            faltantes_minimo = max(0, 5 - total_en_exp)
            if faltantes_minimo > 0 and len(disponibles) < faltantes_minimo:
                print(
                    f"-- Este experimento tiene {total_en_exp} material(es) y necesita al menos 5, "
                    f"pero solo hay {len(disponibles)} nanomaterial(es) disponibles sin alerta."
                )
                return

            print(
                f"Este experimento tiene actualmente {total_en_exp} nanomaterial(es) distinto(s). "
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
                    "Escribe el número de nanomaterial [0 para terminar]: "
                    if total_actual >= 5 and solicitados
                    else "Escribe el número de nanomaterial [0 para cancelar]: "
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
                unidad = nombre_unidad_completo(mat["unidad"])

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

            resumen_pares = [("Experimento", f"{nombre_exp} (#{num_exp})")]
            for cod, (nom, cant, uni) in solicitados.items():
                resumen_pares.append((f"{nom} ({cod})", f"{cant} {uni}"))
            mostrar_resumen_datos("RESUMEN DE SOLICITUD DE MATERIALES", resumen_pares)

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
        while True:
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
                else:
                    mostrar_tabla(
                        "DETALLE DEL LOTE",
                        [("Clave", "clave"), ("Nanomaterial", "nanomaterial"),
                         ("Inicial", "cantidadInicial"), ("Actual", "cantidadActual"),
                         ("Mínimo", "nivelMinimo"), ("Unidad", "unidad_medida"),
                         ("Ingreso", "fechaIngreso"), ("Fabricación", "fechaFabricacion"),
                         ("Vencimiento", "fechaVencimiento"), ("Ubicación", "ubicacion_almacen")],
                        [lote],
                    )
            except OperacionCancelada:
                return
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
        self._clave_lote = clave_lote
        self._cantidad = validar_cantidad(cantidad, permitir_cero=(self.__class__.__name__ == "AjusteStock"))
        self._usuario_clave = usuario_clave
        self._descripcion = descripcion

    @property
    def clave_lote(self) -> str:
        return self._clave_lote

    @property
    def cantidad(self) -> float:
        return self._cantidad

    @property
    def usuario_clave(self) -> str:
        return self._usuario_clave

    @property
    def descripcion(self) -> str:
        return self._descripcion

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
        self.__experimento_num = experimento_num

    @property
    def experimento_num(self) -> Optional[int]:
        return self.__experimento_num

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
                self.__experimento_num,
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
        self.__cantidad_real = validar_cantidad(cantidad_real, permitir_cero=True)
        self.__motivo = motivo.strip()

    @property
    def cantidad_real(self) -> float:
        return self.__cantidad_real

    @property
    def motivo(self) -> str:
        return self.__motivo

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
        diferencia = self.__cantidad_real - actual
        ubicacion = lote["ubicacion_almacen"]
        tipo_mov = "Ajuste positivo" if diferencia >= 0 else "Ajuste negativo"

        cursor.execute(
            "UPDATE lote SET cantidadActual = %s WHERE clave = %s",
            (self.__cantidad_real, self.clave_lote),
        )
        if ubicacion:
            cursor.execute(
                """
                UPDATE ubicacionAlm_lote
                SET stock = %s
                WHERE lote = %s AND ubicacion_almacen = %s
                """,
                (self.__cantidad_real, self.clave_lote, ubicacion),
            )

        id_bitacora = registrar_bitacora(
            cursor,
            self.usuario_clave,
            f"Ajuste en lote {self.clave_lote} (dif: {diferencia:+.2f}). Motivo: {self.__motivo}",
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
                self.__motivo,
                abs(diferencia),
                id_bitacora,
                self.clave_lote,
                tipo_mov,
                ubicacion,
                self.usuario_clave,
            ),
        )
        return f"Ajuste registrado. Existencia actualizada a {self.__cantidad_real}."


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
        self.__turno = turno
        self.__certificacion_segura = certificacion_segura

    @property
    def turno(self) -> str:
        return self.__turno

    @property
    def certificacion_segura(self) -> bool:
        return self.__certificacion_segura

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
            print("5. Registrar movimiento")
            print("6. Consultar y atender alertas")
            print("7. Registrar alerta de inventario")
            print("8. Consultar catálogo de nanomateriales")
            print("9. Ver ficha detallada de un nanomaterial")
            print("10. Buscar nanomateriales por aplicación")
            print("0. Cerrar sesión")
            opcion = input("\nOpción: ").strip()
            acciones = {
                "1": self.registrar_nanomaterial,
                "2": self.modificar_nanomaterial,
                "3": self.actualizar_estado_material,
                "4": self.registrar_lote,
                "5": self.registrar_movimiento,
                "6": self.atender_alertas,
                "7": self.registrar_alerta,
                "8": consulta_catalogo_general,
                "9": consulta_detalle_nanomaterial,
                "10": consulta_nanomateriales_por_aplicacion,
            }
            if opcion == "0":
                if confirmar_accion("¿Deseas cerrar la sesión actual?"):
                    break
            elif opcion in acciones:
                acciones[opcion]()
            else:
                print("-- Opción no válida.")
                pausar_pantalla()

    def registrar_movimiento(self) -> None:
        """Submenú que agrupa Registrar entrada, Registrar salida y Registrar ajuste."""
        while True:
            limpiar_pantalla()
            imprimir_titulo("===== REGISTRAR MOVIMIENTO =====", salto_inicial=False)
            print(f"Técnico: {self.nombre_completo} ({self.clave})\n")
            print("1. Registrar entrada")
            print("2. Registrar salida")
            print("3. Registrar ajuste")
            print("0. Volver")
            op = input("\nOpción: ").strip()
            if op == "0":
                return
            if op == "1":
                self.registrar_entrada()
            elif op == "2":
                self.registrar_salida()
            elif op == "3":
                self.registrar_ajuste()
            else:
                print("-- Opción no válida.")
                pausar_pantalla()

    def __mostrar_lista_nanomateriales(self, cursor) -> None:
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
            tipo_nano, nombre_tipo = elegir_catalogo(
                cursor, "TIPOS DE NANOMATERIAL",
                "SELECT codigo, descripcion FROM tipoNano ORDER BY codigo",
                [("Código", "codigo"), ("Descripción", "descripcion")], "codigo", "tipo",
                retornar_nombre=True,
            )
            unidad, nombre_unidad = elegir_catalogo(
                cursor, "UNIDADES DE MEDIDA",
                "SELECT codigo, descripcion FROM unidadMedida ORDER BY codigo",
                [("Código", "codigo"), ("Descripción", "descripcion")], "codigo", "unidad",
                retornar_nombre=True,
            )
            estado, nombre_estado = elegir_catalogo(
                cursor, "ESTADOS DEL NANOMATERIAL",
                "SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave",
                [("Clave", "clave"), ("Descripción", "descripcion")], "clave", "estado",
                retornar_nombre=True,
            )
            id_apli, nombre_apli = elegir_catalogo(
                cursor, "APLICACIONES",
                "SELECT num, nombre, descripcion FROM aplicacion ORDER BY num",
                [("Nombre", "nombre"), ("Descripción", "descripcion")], "num", "aplicación",
                retornar_nombre=True,
            )
            fecha_reg = datetime.now().strftime("%Y-%m-%d")

            mostrar_resumen_datos(
                "RESUMEN DEL NANOMATERIAL A REGISTRAR",
                [
                    ("Código", codigo),
                    ("Nombre", nombre),
                    ("Pureza", f"{pureza}%"),
                    ("Tipo", nombre_tipo),
                    ("Unidad de medida", nombre_unidad_completo(nombre_unidad)),
                    ("Estado", nombre_estado),
                    ("Aplicación", nombre_apli),
                ],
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
            while True:
                limpiar_pantalla()
                cursor.execute(
                    """
                    SELECT nm.nombre, nm.porcentajePureza, tn.descripcion AS tipo,
                           um.descripcion AS unidad, en.descripcion AS estado,
                           COALESCE((SELECT SUM(l.cantidadActual) FROM lote l
                                     WHERE l.nanomaterial = nm.codigo), 0) AS disponible,
                           COALESCE((SELECT GROUP_CONCAT(DISTINCT a.nombre ORDER BY a.nombre SEPARATOR ', ')
                                     FROM nano_apli na JOIN aplicacion a ON a.num = na.aplicacion
                                     WHERE na.nanomaterial = nm.codigo), 'Sin aplicación') AS aplicaciones
                    FROM nanomaterial nm
                    JOIN tipoNano tn ON tn.codigo = nm.tipoNano
                    JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                    JOIN edo_nanomaterial en ON en.clave = nm.edo_nanomaterial
                    WHERE nm.codigo = %s
                    """,
                    (codigo,),
                )
                actual = cursor.fetchone()
                if not actual:
                    print("-- El nanomaterial ya no está disponible.")
                    break

                mostrar_resumen_datos(
                    "MODIFICAR NANOMATERIAL",
                    [
                        ("Código", codigo),
                        ("Nombre", actual["nombre"]),
                        ("Pureza", f"{actual['porcentajePureza']}%"),
                        ("Tipo", actual["tipo"]),
                        ("Unidad", actual["unidad"]),
                        ("Estado", actual["estado"]),
                        ("Aplicaciones", actual["aplicaciones"]),
                        ("Disponible", cantidad_con_unidad(actual["disponible"], actual["unidad"])),
                    ],
                )
                print("1. Modificar nombre")
                print("2. Modificar porcentaje de pureza")
                print("0. Volver")
                opcion = input("\nOpción: ").strip()

                if opcion == "0":
                    return

                try:
                    if opcion == "1":
                        valor = input(f"Nuevo nombre [{actual['nombre']}]: ").strip()
                        if not valor:
                            raise ValueError("El nombre no puede estar vacío.")
                        mostrar_resumen_datos(
                            "RESUMEN DE MODIFICACIÓN",
                            [("Código", codigo), ("Nombre", valor)],
                        )
                        if confirmar_accion(f"¿Confirmar modificación de {codigo}?"):
                            iniciar_transaccion_segura(db)
                            cursor.execute(
                                "UPDATE nanomaterial SET nombre = %s WHERE codigo = %s",
                                (valor, codigo),
                            )
                            registrar_bitacora(
                                cursor,
                                self.clave,
                                f"Modificó nombre del nanomaterial {codigo}.",
                            )
                            db.conexion.commit()
                            print(f"Nanomaterial {codigo} actualizado.")

                    elif opcion == "2":
                        entrada = input(f"Nueva pureza [{actual['porcentajePureza']}]: ").strip()
                        if not entrada:
                            raise ValueError("La pureza no puede estar vacía.")
                        valor = float(entrada)
                        if not isfinite(valor) or not 0 <= valor <= 100:
                            raise ValueError("La pureza debe estar entre 0 y 100.")
                        mostrar_resumen_datos(
                            "RESUMEN DE MODIFICACIÓN",
                            [("Código", codigo), ("Pureza", f"{valor}%")],
                        )
                        if confirmar_accion(f"¿Confirmar modificación de {codigo}?"):
                            iniciar_transaccion_segura(db)
                            cursor.execute(
                                "UPDATE nanomaterial SET porcentajePureza = %s WHERE codigo = %s",
                                (valor, codigo),
                            )
                            registrar_bitacora(
                                cursor,
                                self.clave,
                                f"Modificó pureza del nanomaterial {codigo}.",
                            )
                            db.conexion.commit()
                            print(f"Nanomaterial {codigo} actualizado.")

                    else:
                        print("-- Opción no válida.")

                except (OperacionCancelada, ValueError) as e:
                    if db.conexion:
                        db.conexion.rollback()
                    print(f"-- {e}")
                except Error as e:
                    if db.conexion:
                        db.conexion.rollback()
                    print(f"[Error al modificar nanomaterial]: {e}")

                pausar_pantalla()
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al modificar nanomaterial]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def actualizar_estado_material(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- ACTUALIZAR ESTADO DE NANOMATERIAL ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            codigo, nombre_nano = elegir_nanomaterial(cursor, retornar_nombre=True)
            nuevo_estado, nombre_estado = elegir_catalogo(
                cursor,
                "ESTADOS DEL NANOMATERIAL",
                "SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave",
                [("Clave", "clave"), ("Estado", "descripcion")],
                "clave",
                "estado",
                retornar_nombre=True,
            )
            mostrar_resumen_datos(
                "CAMBIO DE ESTADO DE NANOMATERIAL",
                [
                    ("Nanomaterial", f"{nombre_nano} ({codigo})"),
                    ("Nuevo estado", nombre_estado),
                ],
            )
            if not confirmar_accion(f"¿Confirmar cambio de estado de {nombre_nano}?"):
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
                cursor, self.clave, f"Actualizó estado de {codigo} a {nombre_estado} ({nuevo_estado})."
            )
            db.conexion.commit()
            print(f"Estado de {nombre_nano} actualizado a {nombre_estado}.")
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

            cod_nano, nombre_nano = elegir_nanomaterial(cursor, retornar_nombre=True)
            cursor.execute("""SELECT um.descripcion AS unidad FROM nanomaterial nm
                              JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                              WHERE nm.codigo = %s""", (cod_nano,))
            unidad_mat = nombre_unidad_completo(cursor.fetchone()["unidad"])
            cantidad_ini = validar_cantidad(float(input(f"Cantidad inicial ({unidad_mat}): ").strip()), permitir_cero=True)
            nivel_min = validar_cantidad(float(input(f"Nivel mínimo ({unidad_mat}): ").strip()), permitir_cero=True)
            ubicacion, nombre_ubicacion = elegir_catalogo(
                cursor,
                "UBICACIONES DE ALMACÉN",
                """SELECT u.clave, u.numEstante, l.nombre AS laboratorio
                   FROM ubicacion_almacen u LEFT JOIN laboratorio l ON l.num = u.laboratorio
                   ORDER BY u.clave""",
                [("Clave", "clave"), ("Estante", "numEstante"), ("Laboratorio", "laboratorio")],
                "clave",
                "ubicación",
                retornar_nombre=True,
            )
            fecha_ing = datetime.now().strftime("%Y-%m-%d")
            fecha_fab = pedir_fecha_obligatoria("Fecha de fabricación")
            fecha_venc = pedir_fecha_obligatoria("Fecha de vencimiento", fecha_minima=fecha_fab)

            mostrar_resumen_datos(
                "RESUMEN DEL LOTE A REGISTRAR",
                [
                    ("Lote", clave_lote),
                    ("Nanomaterial", f"{nombre_nano} ({cod_nano})"),
                    ("Cantidad inicial", cantidad_con_unidad(cantidad_ini, unidad_mat)),
                    ("Nivel mínimo", cantidad_con_unidad(nivel_min, unidad_mat)),
                    ("Ubicación", nombre_ubicacion),
                    ("Fecha fabricación", fecha_fab),
                    ("Fecha vencimiento", fecha_venc),
                ],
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
            clave_lote, nombre_mat_lote = elegir_lote(cursor, retornar_nombre=True)
            datos_lote = unidad_de_lote(cursor, clave_lote)
            unidad_lote = nombre_unidad_completo(datos_lote["unidad"])
            print(f"Disponible actualmente: {cantidad_con_unidad(datos_lote['disponible'], unidad_lote)}")
            cantidad = float(input(f"Cantidad a ingresar ({unidad_lote}): ").strip())
            if not isfinite(cantidad) or cantidad <= 0:
                print("-- La cantidad debe ser mayor a 0.")
                return
            descripcion = input("Descripción de la entrada: ").strip() or "Ingreso de material al inventario."

            mostrar_resumen_datos(
                "RESUMEN DE ENTRADA DE STOCK",
                [
                    ("Lote", f"{clave_lote} ({nombre_mat_lote})"),
                    ("Cantidad a ingresar", cantidad_con_unidad(cantidad, unidad_lote)),
                    ("Descripción", descripcion),
                ],
            )
            if not confirmar_accion("¿Confirmar entrada de stock?"):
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
        """
        Muestra el catálogo de usuarios que solicitaron nanomateriales, despliega
        sus experimentos, descuenta las cantidades solicitadas al confirmar
        y muestra una tabla con la existencia actualizada de cada nanomaterial.
        """
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- REGISTRAR SALIDA DE MATERIAL POR EXPERIMENTO ---", salto_inicial=False)
            if not db.conectar():
                return
            preparar_registro_entregas(db)
            cursor = db.conexion.cursor(dictionary=True)

            clave_investigador = elegir_catalogo(
                cursor,
                "USUARIOS QUE SOLICITARON NANOMATERIALES",
                """
                SELECT DISTINCT u.clave,
                       TRIM(CONCAT_WS(' ', u.nombrePila, u.primerApell, u.segApell)) AS nombre_completo,
                       COUNT(DISTINCT e.num) AS experimentos_con_solicitud
                FROM usuario u
                JOIN experInv_usuario eu ON eu.usuario = u.clave
                JOIN experimento_inv e ON e.num = eu.experimento_inv
                JOIN expeInv_Nano ein ON ein.experimento_inv = e.num
                WHERE ein.cantidadReque > 0
                GROUP BY u.clave, u.nombrePila, u.primerApell, u.segApell
                ORDER BY u.clave
                """,
                [("Clave", "clave"), ("Investigador", "nombre_completo"),
                 ("Experimentos", "experimentos_con_solicitud")],
                "clave",
                "investigador",
            )

            limpiar_pantalla()
            imprimir_titulo("--- EXPERIMENTOS DEL USUARIO SELECCIONADO ---", salto_inicial=False)

            num_exp = elegir_catalogo(
                cursor,
                f"EXPERIMENTOS DE {clave_investigador}",
                """
                SELECT DISTINCT e.num, e.nombre, e.fechaInicio,
                       COUNT(ein.nanomaterial) AS materiales_solicitados
                FROM experimento_inv e
                JOIN experInv_usuario eu ON eu.experimento_inv = e.num
                JOIN expeInv_Nano ein ON ein.experimento_inv = e.num
                WHERE eu.usuario = %s AND ein.cantidadReque > 0
                GROUP BY e.num, e.nombre, e.fechaInicio
                ORDER BY e.num
                """,
                [("Núm.", "num"), ("Experimento", "nombre"),
                 ("Inicio", "fechaInicio"), ("Materiales", "materiales_solicitados")],
                "num",
                "experimento",
                parametros=(clave_investigador,),
            )

            cursor.execute(
                """
                SELECT ein.nanomaterial AS codigo,
                       nm.nombre AS nombre_nanomaterial,
                       ein.cantidadReque AS cantidad_requerida,
                       um.descripcion AS unidad,
                       COALESCE((SELECT SUM(l.cantidadActual) FROM lote l
                                 WHERE l.nanomaterial = nm.codigo), 0) AS disponible_actual
                FROM expeInv_Nano ein
                JOIN nanomaterial nm ON nm.codigo = ein.nanomaterial
                JOIN unidadMedida um ON um.codigo = nm.unidadMedida
                WHERE ein.experimento_inv = %s AND ein.cantidadReque > 0
                ORDER BY nm.codigo
                """,
                (num_exp,),
            )
            pedidos = cursor.fetchall()
            if not pedidos:
                print("-- Este experimento no tiene nanomateriales pendientes por entregar.")
                return

            mostrar_tabla(
                f"NANOMATERIALES SOLICITADOS PARA EL EXPERIMENTO #{num_exp}",
                [("Código", "codigo"),
                 ("Nanomaterial", "nombre_nanomaterial"),
                 ("Cantidad requerida", "cantidad_requerida"),
                 ("Unidad", "unidad"),
                 ("Disponible actual", "disponible_actual")],
                pedidos,
            )

            insuficientes = [
                p for p in pedidos
                if float(p["disponible_actual"]) < float(p["cantidad_requerida"])
            ]
            if insuficientes:
                print("\n[!] No hay existencia suficiente para completar la salida de:")
                for ins in insuficientes:
                    print(
                        f"  - {ins['codigo']} ({ins['nombre_nanomaterial']}): "
                        f"solicitado {ins['cantidad_requerida']}, disponible {ins['disponible_actual']}"
                    )
                return

            confirmar_enter = input(
                "\nPresiona Enter para descontar las cantidades solicitadas y actualizar el inventario [0 para cancelar]: "
            ).strip()
            if confirmar_enter == "0":
                print("Operación cancelada.")
                return

            iniciar_transaccion_segura(db)
            ahora = datetime.now()
            fecha_str = ahora.strftime("%Y-%m-%d")
            hora_str = ahora.strftime("%H:%M:%S")
            resumen_actualizado = []

            for item in pedidos:
                cod_nm = item["codigo"]
                restante_por_descontar = float(item["cantidad_requerida"])
                unidad_txt = nombre_unidad_completo(item["unidad"])

                cursor.execute(
                    """
                    SELECT clave, cantidadActual, nivelMinimo, ubicacion_almacen
                    FROM lote
                    WHERE nanomaterial = %s AND cantidadActual > 0
                    ORDER BY fechaVencimiento ASC, clave ASC
                    """,
                    (cod_nm,),
                )
                lotes_nm = cursor.fetchall()

                for lote in lotes_nm:
                    if restante_por_descontar <= 0:
                        break
                    disp_lote = float(lote["cantidadActual"])
                    tomar = min(disp_lote, restante_por_descontar)
                    nueva_cant_lote = disp_lote - tomar
                    clave_lote = lote["clave"]
                    ubicacion = lote["ubicacion_almacen"]
                    minimo = float(lote["nivelMinimo"])

                    cursor.execute(
                        "UPDATE lote SET cantidadActual = %s WHERE clave = %s",
                        (nueva_cant_lote, clave_lote),
                    )
                    if ubicacion:
                        cursor.execute(
                            """
                            UPDATE ubicacionAlm_lote
                            SET stock = %s
                            WHERE lote = %s AND ubicacion_almacen = %s
                            """,
                            (nueva_cant_lote, clave_lote, ubicacion),
                        )

                    desc_mov = f"Entrega solicitada por {clave_investigador} para experimento #{num_exp}"
                    id_bit = registrar_bitacora(
                        cursor,
                        self.clave,
                        f"Salida de {tomar} {unidad_txt} de {cod_nm} (lote {clave_lote}) para exp #{num_exp}.",
                    )
                    cursor.execute(
                        """
                        INSERT INTO movimientoInven
                        (fecha, hora, descripcion, cantidadMovida, bitacora, lote, tipoMovimiento, ubicacion_almacen, usuario, experimento_inv)
                        VALUES (%s, %s, %s, %s, %s, %s, 'Salida', %s, %s, %s)
                        """,
                        (
                            fecha_str, hora_str, desc_mov, tomar, id_bit,
                            clave_lote, ubicacion, self.clave, num_exp,
                        ),
                    )
                    cursor.execute(
                        """
                        INSERT INTO entrega_material
                        (experimento_inv, nanomaterial, lote, investigador, tecnico, cantidadEntregada)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (num_exp, cod_nm, clave_lote, clave_investigador, self.clave, tomar),
                    )

                    if nueva_cant_lote < minimo:
                        cursor.execute(
                            """
                            INSERT INTO alertaInventario (fechaGeneracion, fechaResolucion, lote, edo_alerta)
                            VALUES (%s, NULL, %s, 'EA-0001')
                            """,
                            (fecha_str, clave_lote),
                        )

                    restante_por_descontar -= tomar

                cursor.execute(
                    "SELECT COALESCE(SUM(cantidadActual), 0) AS quedo FROM lote WHERE nanomaterial = %s",
                    (cod_nm,),
                )
                quedo = float(cursor.fetchone()["quedo"])
                resumen_actualizado.append({
                    "codigo": cod_nm,
                    "nombre": item["nombre_nanomaterial"],
                    "cantidad_descontada": float(item["cantidad_requerida"]),
                    "disponible": quedo,
                    "unidad": unidad_txt,
                })

            db.conexion.commit()
            print("\nSalida registrada y cantidades actualizadas correctamente.")
            mostrar_tabla(
                "INVENTARIO ACTUALIZADO DE LOS NANOMATERIALES ENTREGADOS",
                [("Código", "codigo"),
                 ("Nanomaterial", "nombre"),
                 ("Cantidad entregada", "cantidad_descontada"),
                 ("Disponible", "disponible"),
                 ("Unidad", "unidad")],
                resumen_actualizado,
            )
        except OperacionCancelada as e:
            print(f"-- {e}")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al registrar salida]: {e}")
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

    def registrar_ajuste(self) -> None:
        limpiar_pantalla()
        db = crear_db()
        cursor = None
        try:
            imprimir_titulo("--- REGISTRAR AJUSTE DE STOCK ---", salto_inicial=False)
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            clave_lote, nombre_mat_lote = elegir_lote(cursor, retornar_nombre=True)
            datos_lote = unidad_de_lote(cursor, clave_lote)
            unidad_lote = nombre_unidad_completo(datos_lote["unidad"])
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

            mostrar_resumen_datos(
                "RESUMEN DE AJUSTE DE STOCK",
                [
                    ("Lote", f"{clave_lote} ({nombre_mat_lote})"),
                    ("Existencia anterior", cantidad_con_unidad(actual, unidad_lote)),
                    ("Cantidad real", cantidad_con_unidad(real, unidad_lote)),
                    ("Diferencia", f"{diferencia:+.2f} {unidad_lote}"),
                    ("Motivo", motivo),
                ],
            )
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
            lote, nombre_mat_lote = elegir_lote(cursor, retornar_nombre=True)
            estado, nombre_estado = elegir_estado_alerta(cursor, retornar_nombre=True)
            mostrar_resumen_datos(
                "RESUMEN DE ALERTA A REGISTRAR",
                [
                    ("Lote", f"{lote} ({nombre_mat_lote})"),
                    ("Estado de alerta", nombre_estado),
                ],
            )
            if not confirmar_accion("¿Confirmar registro de la alerta?"):
                return
            iniciar_transaccion_segura(db)
            cursor.execute("""
                INSERT INTO alertaInventario (fechaGeneracion, fechaResolucion, lote, edo_alerta)
                VALUES (CURDATE(), NULL, %s, %s)
            """, (lote, estado))
            numero = cursor.lastrowid
            registrar_bitacora(
                cursor, self.clave,
                f"Registró alerta #{numero} del lote {lote}, estado {nombre_estado} ({estado})."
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
        """
        Muestra el catálogo de estados (en seguimiento, vencido, etc.); despliega
        la lista de registros de alerta sin tabla y mantiene la misma pregunta
        de selección hasta salir con 0.
        """
        while True:
            limpiar_pantalla()
            imprimir_titulo("--- CONSULTAR Y ATENDER ALERTAS ---", salto_inicial=False)
            db = crear_db()
            cursor = None
            try:
                if not db.conectar():
                    return
                cursor = db.conexion.cursor(dictionary=True)
                filtro_estado = elegir_filtro_estado_alerta(cursor)

                limpiar_pantalla()
                if filtro_estado:
                    cursor.execute(
                        """
                        SELECT ai.num, ai.lote, ai.fechaGeneracion,
                               ea.descripcion AS estado_actual, nm.codigo AS codigo_nano,
                               nm.nombre AS nanomaterial,
                               l.cantidadActual AS disponible, l.nivelMinimo AS minimo,
                               um.descripcion AS unidad
                        FROM alertaInventario ai
                        INNER JOIN edo_alerta ea ON ai.edo_alerta = ea.clave
                        JOIN lote l ON l.clave = ai.lote
                        JOIN nanomaterial nm ON nm.codigo = l.nanomaterial
                        JOIN unidadMedida um ON um.codigo = COALESCE(l.unidadmedida, nm.unidadMedida)
                        WHERE ai.edo_alerta = %s
                        ORDER BY ai.num
                        """,
                        (filtro_estado,),
                    )
                    titulo_alertas = f"ALERTAS FILTRADAS POR ESTADO ({filtro_estado})"
                else:
                    cursor.execute(
                        """
                        SELECT ai.num, ai.lote, ai.fechaGeneracion,
                               ea.descripcion AS estado_actual, nm.codigo AS codigo_nano,
                               nm.nombre AS nanomaterial,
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
                    titulo_alertas = "ALERTAS PENDIENTES"

                alertas = cursor.fetchall()
                opciones_alerta = [dict(numero=i, **a) for i, a in enumerate(alertas, 1)]
                mostrar_ficha(
                    titulo_alertas,
                    [("Número de opción", "numero"), ("Alerta", "num"), ("Lote", "lote"),
                     ("Nanomaterial", "nanomaterial"), ("Estado", "estado_actual"),
                     ("Disponible", "disponible"), ("Unidad", "unidad"),
                     ("Mínimo", "minimo"), ("Fecha", "fechaGeneracion")],
                    opciones_alerta,
                )
                if not alertas:
                    pausar_pantalla()
                    continue

                seleccion_alerta = input("Escribe el número de opción de alerta [0 para volver al catálogo de estados]: ").strip()
                if seleccion_alerta == "0" or not seleccion_alerta:
                    continue
                if not seleccion_alerta.isdecimal() or not (1 <= int(seleccion_alerta) <= len(alertas)):
                    print("-- Selección inválida.")
                    pausar_pantalla()
                    continue
                alerta_elegida = alertas[int(seleccion_alerta) - 1]
                num_alerta = alerta_elegida["num"]

                clave_edo = elegir_estado_alerta(cursor)
                cursor.execute("SELECT clave, descripcion FROM edo_alerta")
                estados = cursor.fetchall()
                mapa_estados = {e["clave"]: e["descripcion"] for e in estados}
                if num_alerta not in {int(a["num"]) for a in alertas}:
                    print("-- La alerta no aparece en la lista mostrada.")
                    pausar_pantalla()
                    continue
                if clave_edo not in mapa_estados:
                    print("-- Estado de alerta inválido.")
                    pausar_pantalla()
                    continue

                desc_estado_nuevo = mapa_estados[clave_edo]
                marcar_resuelta = confirmar_accion("¿Marcar esta alerta como resuelta con fecha de hoy?")
                fecha_res = datetime.now().strftime("%Y-%m-%d") if marcar_resuelta else None

                clave_lote_alerta = alerta_elegida["lote"]
                unidad_alerta = nombre_unidad_completo(alerta_elegida["unidad"])
                disponible_lote_actual = float(alerta_elegida["disponible"])
                minimo_lote = float(alerta_elegida["minimo"])
                nueva_cantidad_lote: Optional[float] = None

                es_atendida = "atendid" in desc_estado_nuevo.casefold()
                if marcar_resuelta and es_atendida:
                    imprimir_titulo("--- RESTABLECER EXISTENCIA DEL NANOMATERIAL ---")
                    print(
                        f"Material: {alerta_elegida['nanomaterial']} (Lote {clave_lote_alerta}) | "
                        f"Disponible actual: {cantidad_con_unidad(disponible_lote_actual, unidad_alerta)} | "
                        f"Nivel mínimo: {cantidad_con_unidad(minimo_lote, unidad_alerta)}"
                    )
                    while True:
                        entrada_rest = input(
                            f"¿Qué cantidad deseas establecer en el lote ({unidad_alerta})? "
                            f"[Enter para mantener {disponible_lote_actual}]: "
                        ).strip()
                        if entrada_rest == "":
                            nueva_cantidad_lote = disponible_lote_actual
                            break
                        try:
                            val_rest = float(entrada_rest)
                            if not isfinite(val_rest) or val_rest < 0:
                                print("-- Ingresa una cantidad mayor o igual a cero.")
                                continue
                            nueva_cantidad_lote = val_rest
                            break
                        except ValueError:
                            print("-- Ingresa un número válido.")

                resumen_alerta = [
                    ("Alerta", f"#{num_alerta}"),
                    ("Lote", clave_lote_alerta),
                    ("Nanomaterial", alerta_elegida["nanomaterial"]),
                    ("Nuevo estado", desc_estado_nuevo),
                    ("Fecha resolución", fecha_res or "Sin cerrar"),
                ]
                if marcar_resuelta and es_atendida and nueva_cantidad_lote is not None:
                    resumen_alerta.append(
                        ("Existencia anterior", cantidad_con_unidad(disponible_lote_actual, unidad_alerta))
                    )
                    resumen_alerta.append(
                        ("Nueva existencia lote", cantidad_con_unidad(nueva_cantidad_lote, unidad_alerta))
                    )

                mostrar_resumen_datos("ACTUALIZACIÓN DE ALERTA", resumen_alerta)
                if not confirmar_accion("¿Confirmar actualización de la alerta?"):
                    pausar_pantalla()
                    continue

                iniciar_transaccion_segura(db)
                cursor.execute(
                    """
                    UPDATE alertaInventario
                    SET edo_alerta = %s, fechaResolucion = COALESCE(%s, fechaResolucion)
                    WHERE num = %s
                    """,
                    (clave_edo, fecha_res, num_alerta),
                )

                hubo_reemplazo = (
                    marcar_resuelta
                    and es_atendida
                    and nueva_cantidad_lote is not None
                    and nueva_cantidad_lote != disponible_lote_actual
                )

                if hubo_reemplazo:
                    cursor.execute(
                        "SELECT cantidadActual, ubicacion_almacen FROM lote WHERE clave = %s",
                        (clave_lote_alerta,),
                    )
                    datos_lote_db = cursor.fetchone()
                    anterior_db = float(datos_lote_db["cantidadActual"])
                    ubicacion_lote = datos_lote_db["ubicacion_almacen"]
                    diferencia = nueva_cantidad_lote - anterior_db
                    tipo_mov = "Ajuste positivo" if diferencia >= 0 else "Ajuste negativo"

                    cursor.execute(
                        "UPDATE lote SET cantidadActual = %s WHERE clave = %s",
                        (nueva_cantidad_lote, clave_lote_alerta),
                    )
                    if ubicacion_lote:
                        cursor.execute(
                            """
                            UPDATE ubicacionAlm_lote
                            SET stock = %s
                            WHERE lote = %s AND ubicacion_almacen = %s
                            """,
                            (nueva_cantidad_lote, clave_lote_alerta, ubicacion_lote),
                        )

                    desc_mov = f"Restablecimiento de existencia (de {anterior_db} a {nueva_cantidad_lote}) al atender alerta #{num_alerta}"
                    id_bit_mov = registrar_bitacora(
                        cursor,
                        self.clave,
                        f"Reemplazó existencia en lote {clave_lote_alerta} ({alerta_elegida['nanomaterial']}) "
                        f"de {anterior_db} a {nueva_cantidad_lote} {unidad_alerta} al atender alerta #{num_alerta}.",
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
                            desc_mov,
                            abs(diferencia),
                            id_bit_mov,
                            clave_lote_alerta,
                            tipo_mov,
                            ubicacion_lote,
                            self.clave,
                        ),
                    )

                registrar_bitacora(
                    cursor, self.clave,
                    f"Atendió alerta #{num_alerta}, nuevo estado: {desc_estado_nuevo} ({clave_edo})."
                )
                db.conexion.commit()
                print(f"Alerta #{num_alerta} actualizada correctamente.")

                if hubo_reemplazo:
                    mostrar_tabla(
                        "INVENTARIO RESTABLECIDO",
                        [("Lote", "lote"),
                         ("Nanomaterial", "nanomaterial"),
                         ("Cantidad establecida", "cantidad_restablecida"),
                         ("Unidad", "unidad")],
                        [{
                            "lote": clave_lote_alerta,
                            "nanomaterial": alerta_elegida["nanomaterial"],
                            "cantidad_restablecida": nueva_cantidad_lote,
                            "unidad": unidad_alerta,
                        }],
                    )
            except OperacionCancelada as e:
                if "Consulta de alertas" in str(e):
                    return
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
            print("7. Supervisar inventario de nanomateriales")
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

    def __mostrar_lista_laboratorios(self, cursor) -> None:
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
            tipo_op = input("Escribe el número de tipo: ").strip()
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
            preparar_perfiles_usuario(db)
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
            contraseña = pedir_contrasena_oculta("Contraseña: ")
            if not contraseña:
                print("-- La contraseña no puede quedar vacía.")
                return

            area_id = None
            area_nombre = None
            grado_acad = None
            turno_tec = "matutino"
            cert_tec = 1

            resumen_pares = [
                ("Clave", clave),
                ("Nombre", f"{nombre_pila} {primer_apell} {seg_apell or ''}".strip()),
                ("Rol", nombre_rol),
            ]

            if tipo_op == "2":
                turno_tec = input("Turno (matutino/vespertino) [matutino]: ").strip() or "matutino"
                cert_resp = input("¿Cuenta con certificación de manejo seguro? (s/n): ").strip().lower()
                cert_tec = 1 if cert_resp in ("s", "si", "sí") else 0
                resumen_pares.append(("Turno", turno_tec))
                resumen_pares.append(("Certificado seguro", "Sí" if cert_tec else "No"))
            elif tipo_op == "1":
                preparar_catalogo_areas(db)
                area_id, area_nombre = seleccionar_area_investigacion(cursor)
                grado_acad = input("Nivel / grado académico (ej. Maestría, Doctorado): ").strip() or "Maestría / Doctorado"
                resumen_pares.append(("Área investigación", area_nombre))
                resumen_pares.append(("Nivel académico", grado_acad))

            mostrar_resumen_datos("RESUMEN DEL USUARIO A REGISTRAR", resumen_pares)
            if not confirmar_accion("¿Confirmar registro de usuario?"):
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
            if tipo_op == "1":
                if area_id is not None:
                    cursor.execute(
                        "INSERT INTO investigador_area (usuario, area_id) VALUES (%s, %s)",
                        (clave, area_id),
                    )
                cursor.execute(
                    "INSERT INTO investigador_perfil (usuario, grado_academico) VALUES (%s, %s)",
                    (clave, grado_acad),
                )
            elif tipo_op == "2":
                cursor.execute(
                    "INSERT INTO tecnico_perfil (usuario, certificacion_segura, turno) VALUES (%s, %s, %s)",
                    (clave, cert_tec, turno_tec),
                )

            detalle_area = f" | Área: {area_nombre}" if area_nombre else ""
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
        """
        Permite elegir al usuario y despliega un submenú específico para modificar:
        Nombre, Apellido paterno, Apellido materno, Contraseña,
        Nivel académico (Investigador) o Certificado de manejo seguro (Técnico).
        """
        limpiar_pantalla()
        imprimir_titulo("--- MODIFICAR USUARIO ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            preparar_perfiles_usuario(db)
            cursor = db.conexion.cursor(dictionary=True)

            clave = elegir_catalogo(
                cursor,
                "USUARIOS REGISTRADOS",
                """
                SELECT u.clave, u.nombrePila, u.primerApell, COALESCE(r.nombre, 'Sin rol') AS rol
                FROM usuario u
                LEFT JOIN usuario_rol ur ON ur.usuario = u.clave
                LEFT JOIN rol r ON r.clave = ur.rol
                ORDER BY u.clave
                """,
                [("Clave", "clave"), ("Nombre", "nombrePila"),
                 ("Apellido", "primerApell"), ("Rol", "rol")],
                "clave",
                "usuario",
            )

            while True:
                cursor.execute(
                    """
                    SELECT u.*, COALESCE(r.nombre, '') AS rol_nombre
                    FROM usuario u
                    LEFT JOIN usuario_rol ur ON ur.usuario = u.clave
                    LEFT JOIN rol r ON r.clave = ur.rol
                    WHERE u.clave = %s
                    """,
                    (clave,),
                )
                usr = cursor.fetchone()
                if not usr:
                    print(f"-- Usuario {clave} no encontrado.")
                    return

                rol_lower = usr["rol_nombre"].strip().lower()
                grado_actual = "Maestría / Doctorado"
                cert_actual = True

                if "investigador" in rol_lower:
                    cursor.execute(
                        "SELECT grado_academico FROM investigador_perfil WHERE usuario = %s",
                        (clave,),
                    )
                    fila_inv = cursor.fetchone()
                    if fila_inv:
                        grado_actual = fila_inv["grado_academico"]
                elif "técnico" in rol_lower or "tecnico" in rol_lower:
                    cursor.execute(
                        "SELECT certificacion_segura FROM tecnico_perfil WHERE usuario = %s",
                        (clave,),
                    )
                    fila_tec = cursor.fetchone()
                    if fila_tec is not None:
                        cert_actual = bool(fila_tec["certificacion_segura"])

                limpiar_pantalla()
                imprimir_titulo(f"--- MODIFICAR DATOS DE {clave} ---", salto_inicial=False)
                datos_actuales = [
                    ("Clave", usr["clave"]),
                    ("Rol", usr["rol_nombre"] or "Sin rol"),
                    ("Nombre", usr["nombrePila"]),
                    ("Apellido paterno", usr["primerApell"]),
                    ("Apellido materno", usr["segApell"] or "No registrado"),
                ]
                if "investigador" in rol_lower:
                    datos_actuales.append(("Nivel académico", grado_actual))
                elif "técnico" in rol_lower or "tecnico" in rol_lower:
                    datos_actuales.append(("Certificado seguro", "Sí" if cert_actual else "No"))
                mostrar_resumen_datos("DATOS ACTUALES DEL USUARIO", datos_actuales)

                print("¿Qué campo deseas modificar?\n")
                print("1. Nombre")
                print("2. Apellido paterno")
                print("3. Apellido materno")
                print("4. Contraseña")
                if "investigador" in rol_lower:
                    print("5. Nivel académico")
                elif "técnico" in rol_lower or "tecnico" in rol_lower:
                    print("5. Certificado para manejar nanomateriales")
                print("0. Volver")

                sub = input("\nEscribe el número de opción: ").strip()
                if sub == "0":
                    return

                if sub == "1":
                    nuevo_nombre = input(f"Nuevo nombre [{usr['nombrePila']}]: ").strip()
                    if not nuevo_nombre:
                        print("-- El nombre no puede estar vacío.")
                        pausar_pantalla()
                        continue
                    mostrar_resumen_datos("CAMBIO A APLICAR", [("Usuario", clave), ("Nuevo nombre", nuevo_nombre)])
                    if confirmar_accion("¿Confirmar cambio de nombre?"):
                        iniciar_transaccion_segura(db)
                        cursor.execute("UPDATE usuario SET nombrePila = %s WHERE clave = %s", (nuevo_nombre, clave))
                        registrar_bitacora(cursor, self.clave, f"Modificó nombre del usuario {clave} a '{nuevo_nombre}'.")
                        db.conexion.commit()
                        print("Nombre actualizado correctamente.")

                elif sub == "2":
                    nuevo_ap1 = input(f"Nuevo apellido paterno [{usr['primerApell']}]: ").strip()
                    if not nuevo_ap1:
                        print("-- El apellido paterno no puede estar vacío.")
                        pausar_pantalla()
                        continue
                    mostrar_resumen_datos("CAMBIO A APLICAR", [("Usuario", clave), ("Apellido paterno", nuevo_ap1)])
                    if confirmar_accion("¿Confirmar cambio de apellido paterno?"):
                        iniciar_transaccion_segura(db)
                        cursor.execute("UPDATE usuario SET primerApell = %s WHERE clave = %s", (nuevo_ap1, clave))
                        registrar_bitacora(cursor, self.clave, f"Modificó apellido paterno del usuario {clave}.")
                        db.conexion.commit()
                        print("Apellido paterno actualizado correctamente.")

                elif sub == "3":
                    nuevo_ap2 = input(
                        f"Nuevo apellido materno [{usr['segApell'] or ''}] (escribe '-' para limpiar): "
                    ).strip()
                    if nuevo_ap2 == "-":
                        nuevo_ap2_val = None
                    elif not nuevo_ap2:
                        print("-- No se ingresó ningún cambio.")
                        pausar_pantalla()
                        continue
                    else:
                        nuevo_ap2_val = nuevo_ap2
                    mostrar_resumen_datos(
                        "CAMBIO A APLICAR",
                        [("Usuario", clave), ("Apellido materno", nuevo_ap2_val or "Sin apellido materno")],
                    )
                    if confirmar_accion("¿Confirmar cambio de apellido materno?"):
                        iniciar_transaccion_segura(db)
                        cursor.execute("UPDATE usuario SET segApell = %s WHERE clave = %s", (nuevo_ap2_val, clave))
                        registrar_bitacora(cursor, self.clave, f"Modificó apellido materno del usuario {clave}.")
                        db.conexion.commit()
                        print("Apellido materno actualizado correctamente.")

                elif sub == "4":
                    nueva_pass = pedir_contrasena_oculta("Nueva contraseña: ")
                    if not nueva_pass:
                        print("-- La contraseña no puede quedar vacía.")
                        pausar_pantalla()
                        continue
                    confirm_pass = pedir_contrasena_oculta("Confirma la nueva contraseña: ")
                    if nueva_pass != confirm_pass:
                        print("-- Las contraseñas no coinciden.")
                        pausar_pantalla()
                        continue
                    if confirmar_accion(f"¿Confirmar cambio de contraseña del usuario {clave}?"):
                        iniciar_transaccion_segura(db)
                        cursor.execute("UPDATE usuario SET contraseña = %s WHERE clave = %s", (nueva_pass, clave))
                        registrar_bitacora(cursor, self.clave, f"Modificó la contraseña del usuario {clave}.")
                        db.conexion.commit()
                        print("Contraseña actualizada correctamente.")

                elif sub == "5" and "investigador" in rol_lower:
                    nuevo_grado = input(f"Nuevo nivel académico [{grado_actual}]: ").strip()
                    if not nuevo_grado:
                        print("-- El nivel académico no puede quedar vacío.")
                        pausar_pantalla()
                        continue
                    mostrar_resumen_datos(
                        "CAMBIO DE NIVEL ACADÉMICO",
                        [("Investigador", clave), ("Nivel anterior", grado_actual), ("Nuevo nivel", nuevo_grado)],
                    )
                    if confirmar_accion("¿Confirmar cambio de nivel académico?"):
                        iniciar_transaccion_segura(db)
                        cursor.execute(
                            """
                            INSERT INTO investigador_perfil (usuario, grado_academico)
                            VALUES (%s, %s)
                            ON DUPLICATE KEY UPDATE grado_academico = VALUES(grado_academico)
                            """,
                            (clave, nuevo_grado),
                        )
                        registrar_bitacora(
                            cursor, self.clave,
                            f"Modificó nivel académico del investigador {clave} a '{nuevo_grado}'."
                        )
                        db.conexion.commit()
                        print("Nivel académico actualizado correctamente.")

                elif sub == "5" and ("técnico" in rol_lower or "tecnico" in rol_lower):
                    estado_txt = "Con certificado (Sí)" if cert_actual else "Sin certificado (No)"
                    print(f"Estado actual del certificado: {estado_txt}")
                    resp_cert = input("¿Cuenta ahora con certificado para manejar nanomateriales? (sí/no): ").strip().lower()
                    if resp_cert not in ("s", "si", "sí", "n", "no"):
                        print("-- Responde con 'sí' o 'no'.")
                        pausar_pantalla()
                        continue
                    nuevo_cert = 1 if resp_cert in ("s", "si", "sí") else 0
                    mostrar_resumen_datos(
                        "CAMBIO DE CERTIFICACIÓN DE TÉCNICO",
                        [
                            ("Técnico", clave),
                            ("Estado anterior", "Sí" if cert_actual else "No"),
                            ("Nuevo estado", "Sí" if nuevo_cert else "No"),
                        ],
                    )
                    if confirmar_accion("¿Confirmar actualización del certificado?"):
                        iniciar_transaccion_segura(db)
                        cursor.execute(
                            """
                            INSERT INTO tecnico_perfil (usuario, certificacion_segura)
                            VALUES (%s, %s)
                            ON DUPLICATE KEY UPDATE certificacion_segura = VALUES(certificacion_segura)
                            """,
                            (clave, nuevo_cert),
                        )
                        registrar_bitacora(
                            cursor, self.clave,
                            f"Actualizó certificado de manejo seguro del técnico {clave} a {'Sí' if nuevo_cert else 'No'}."
                        )
                        db.conexion.commit()
                        print("Certificación actualizada correctamente.")
                else:
                    print("-- Opción no válida.")

                pausar_pantalla()

        except OperacionCancelada as e:
            print(f"-- {e}")
            pausar_pantalla()
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error al modificar usuario]: {e}")
            pausar_pantalla()
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
            pausar_pantalla()
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def desactivar_usuario(self) -> None:
        limpiar_pantalla()
        imprimir_titulo("--- DESACTIVAR / ELIMINAR USUARIO ---", salto_inicial=False)
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            clave, nombre_usuario = elegir_catalogo(
                cursor,
                "USUARIOS REGISTRADOS",
                """SELECT clave, nombrePila, primerApell,
                          TRIM(CONCAT_WS(' ', nombrePila, primerApell)) AS nombre_completo
                   FROM usuario ORDER BY clave""",
                [("Clave", "clave"), ("Nombre", "nombrePila"), ("Apellido", "primerApell")],
                "clave",
                "usuario",
                retornar_nombre=True,
            )
            if clave == self.clave:
                print("-- No puedes eliminar tu propio usuario en sesión.")
                return
            mostrar_resumen_datos(
                "USUARIO A DESACTIVAR / ELIMINAR",
                [("Clave", clave), ("Nombre", nombre_usuario)],
            )
            if not confirmar_accion(f"¿Confirmar eliminar/desactivar al usuario {nombre_usuario} ({clave})?"):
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
            print(f"Usuario {nombre_usuario} ({clave}) eliminado/desactivado.")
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

    def __pedir_accion_catalogo(self, nombre_catalogo: str, hay_registros: bool) -> str:
        print(f"\n¿Qué deseas hacer en {nombre_catalogo}?")
        print("1. Agregar nuevo registro")
        if hay_registros:
            print("2. Modificar un registro existente")
            print("3. Eliminar un registro existente")
        print("0. Volver")
        opciones_validas = ("1", "2", "3", "0") if hay_registros else ("1", "0")
        while True:
            accion = input("Escribe el número de acción: ").strip()
            if accion in opciones_validas:
                return accion
            print("-- Opción no válida.")

    def administrar_catalogos(self) -> None:
        while True:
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
                print("0. Volver")
                op = input("Elige catálogo: ").strip()

                if op == "0":
                    return
                if op not in ("1", "2", "3", "4", "5", "6", "7"):
                    print("-- Catálogo no válido.")
                    pausar_pantalla()
                    continue

                if not db.conectar():
                    return
                if op == "6":
                    preparar_catalogo_areas(db)
                cursor = db.conexion.cursor(dictionary=True)

                if op == "1":
                    cursor.execute("SELECT codigo, descripcion, familiaQuimica FROM tipoNano ORDER BY codigo")
                    filas = cursor.fetchall()
                    mostrar_tabla("TIPOS DE NANOMATERIAL ACTUALES", [("Código", "codigo"), ("Descripción", "descripcion"), ("Familia", "familiaQuimica")], filas)
                    accion = self.__pedir_accion_catalogo("Tipo de nanomaterial", bool(filas))
                    if accion == "0":
                        continue
                    if accion == "1":
                        cod = pedir_clave_con_prefijo(filas, "codigo", "TN-", etiqueta="tipo de nanomaterial")
                        desc = input("Descripción: ").strip()
                        if not desc:
                            print("-- La descripción es obligatoria.")
                            pausar_pantalla()
                            continue
                        fam, nombre_fam = elegir_catalogo(
                            cursor, "FAMILIAS QUÍMICAS",
                            "SELECT clave, descripcion FROM familiaQuimica ORDER BY clave",
                            [("Clave", "clave"), ("Descripción", "descripcion")], "clave", "familia química",
                            retornar_nombre=True,
                        )
                        mostrar_resumen_datos("NUEVO TIPO DE NANOMATERIAL", [("Código", cod), ("Descripción", desc), ("Familia química", nombre_fam)])
                        if not confirmar_accion("¿Confirmar registro?"):
                            continue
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
                        cursor.execute("SELECT descripcion FROM familiaQuimica WHERE clave = %s", (nueva_fam,))
                        fila_fam_act = cursor.fetchone()
                        nombre_fam_nuevo = fila_fam_act["descripcion"] if fila_fam_act else nueva_fam
                        if confirmar_accion(f"¿Deseas cambiar la familia química actual ({nombre_fam_nuevo})?"):
                            nueva_fam, nombre_fam_nuevo = elegir_catalogo(
                                cursor, "FAMILIAS QUÍMICAS",
                                "SELECT clave, descripcion FROM familiaQuimica ORDER BY clave",
                                [("Clave", "clave"), ("Descripción", "descripcion")], "clave", "familia química",
                                retornar_nombre=True,
                            )
                        mostrar_resumen_datos("MODIFICACIÓN DE TIPO", [("Código", cod), ("Descripción", nueva_desc), ("Familia", nombre_fam_nuevo)])
                        if not confirmar_accion("¿Confirmar modificación?"):
                            continue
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
                            continue
                        iniciar_transaccion_segura(db)
                        cursor.execute("DELETE FROM tipoNano WHERE codigo = %s", (cod,))
                        registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de tipo de nanomaterial.")

                elif op == "2":
                    cursor.execute("SELECT clave, descripcion FROM familiaQuimica ORDER BY clave")
                    filas = cursor.fetchall()
                    mostrar_tabla("FAMILIAS QUÍMICAS ACTUALES", [("Clave", "clave"), ("Descripción", "descripcion")], filas)
                    accion = self.__pedir_accion_catalogo("Familia química", bool(filas))
                    if accion == "0":
                        continue
                    if accion == "1":
                        cod = pedir_clave_con_prefijo(filas, "clave", "FQ-", etiqueta="familia química")
                        desc = input("Descripción: ").strip()
                        if not desc:
                            print("-- La descripción es obligatoria.")
                            pausar_pantalla()
                            continue
                        mostrar_resumen_datos("NUEVA FAMILIA QUÍMICA", [("Clave", cod), ("Descripción", desc)])
                        if not confirmar_accion("¿Confirmar registro?"):
                            continue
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
                        mostrar_resumen_datos("MODIFICACIÓN DE FAMILIA QUÍMICA", [("Clave", cod), ("Descripción", nueva_desc)])
                        if not confirmar_accion("¿Confirmar modificación?"):
                            continue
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
                            continue
                        iniciar_transaccion_segura(db)
                        cursor.execute("DELETE FROM familiaQuimica WHERE clave = %s", (cod,))
                        registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de familia química.")

                elif op == "3":
                    cursor.execute("SELECT codigo, descripcion FROM unidadMedida ORDER BY codigo")
                    filas = cursor.fetchall()
                    mostrar_tabla("UNIDADES DE MEDIDA ACTUALES", [("Código", "codigo"), ("Descripción", "descripcion")], filas)
                    accion = self.__pedir_accion_catalogo("Unidad de medida", bool(filas))
                    if accion == "0":
                        continue
                    if accion == "1":
                        cod = pedir_clave_con_prefijo(filas, "codigo", "UM-", etiqueta="unidad de medida")
                        desc = input("Descripción: ").strip()
                        if not desc:
                            print("-- La descripción es obligatoria.")
                            pausar_pantalla()
                            continue
                        mostrar_resumen_datos("NUEVA UNIDAD DE MEDIDA", [("Código", cod), ("Descripción", desc)])
                        if not confirmar_accion("¿Confirmar registro?"):
                            continue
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
                        mostrar_resumen_datos("MODIFICACIÓN DE UNIDAD DE MEDIDA", [("Código", cod), ("Descripción", nueva_desc)])
                        if not confirmar_accion("¿Confirmar modificación?"):
                            continue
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
                            continue
                        iniciar_transaccion_segura(db)
                        cursor.execute("DELETE FROM unidadMedida WHERE codigo = %s", (cod,))
                        registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de unidad de medida.")

                elif op == "4":
                    cursor.execute("SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave")
                    filas = cursor.fetchall()
                    mostrar_tabla("ESTADOS DEL MATERIAL ACTUALES", [("Clave", "clave"), ("Descripción", "descripcion")], filas)
                    accion = self.__pedir_accion_catalogo("Estado del material", bool(filas))
                    if accion == "0":
                        continue
                    if accion == "1":
                        cod = pedir_clave_con_prefijo(filas, "clave", "EN-", etiqueta="estado del material")
                        desc = input("Descripción: ").strip()
                        if not desc:
                            print("-- La descripción es obligatoria.")
                            pausar_pantalla()
                            continue
                        mostrar_resumen_datos("NUEVO ESTADO DEL MATERIAL", [("Clave", cod), ("Descripción", desc)])
                        if not confirmar_accion("¿Confirmar registro?"):
                            continue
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
                        mostrar_resumen_datos("MODIFICACIÓN DE ESTADO DEL MATERIAL", [("Clave", cod), ("Descripción", nueva_desc)])
                        if not confirmar_accion("¿Confirmar modificación?"):
                            continue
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
                            continue
                        iniciar_transaccion_segura(db)
                        cursor.execute("DELETE FROM edo_nanomaterial WHERE clave = %s", (cod,))
                        registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de estado del material.")

                elif op == "5":
                    cursor.execute("SELECT clave, descripcion FROM edo_alerta ORDER BY clave")
                    filas = cursor.fetchall()
                    mostrar_tabla("ESTADOS DE ALERTA ACTUALES", [("Clave", "clave"), ("Descripción", "descripcion")], filas)
                    accion = self.__pedir_accion_catalogo("Estado de alerta", bool(filas))
                    if accion == "0":
                        continue
                    if accion == "1":
                        cod = pedir_clave_con_prefijo(filas, "clave", "EA-", etiqueta="estado de alerta")
                        desc = input("Descripción: ").strip()
                        if not desc:
                            print("-- La descripción es obligatoria.")
                            pausar_pantalla()
                            continue
                        mostrar_resumen_datos("NUEVO ESTADO DE ALERTA", [("Clave", cod), ("Descripción", desc)])
                        if not confirmar_accion("¿Confirmar registro?"):
                            continue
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
                        mostrar_resumen_datos("MODIFICACIÓN DE ESTADO DE ALERTA", [("Clave", cod), ("Descripción", nueva_desc)])
                        if not confirmar_accion("¿Confirmar modificación?"):
                            continue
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
                            continue
                        iniciar_transaccion_segura(db)
                        cursor.execute("DELETE FROM edo_alerta WHERE clave = %s", (cod,))
                        registrar_bitacora(cursor, self.clave, f"Eliminó {cod} de estado de alerta.")

                elif op == "6":
                    cursor.execute("SELECT id, nombre FROM catalogo_area_investigacion ORDER BY id")
                    filas = cursor.fetchall()
                    mostrar_tabla("ÁREAS DE INVESTIGACIÓN DISPONIBLES", [("Núm.", "id"), ("Área", "nombre")], filas)
                    accion = self.__pedir_accion_catalogo("Área de investigación", bool(filas))
                    if accion == "0":
                        continue
                    if accion == "1":
                        nombre_area = input("Nueva área [Enter para cancelar]: ").strip()
                        if not nombre_area:
                            continue
                        mostrar_resumen_datos("NUEVA ÁREA DE INVESTIGACIÓN", [("Área", nombre_area)])
                        if not confirmar_accion("¿Confirmar registro?"):
                            continue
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
                        mostrar_resumen_datos("MODIFICACIÓN DE ÁREA", [("Número", area_id), ("Área", nuevo_nombre)])
                        if not confirmar_accion("¿Confirmar modificación?"):
                            continue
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
                        if not confirmar_accion("¿Confirmar eliminación del área seleccionada?"):
                            continue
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
                    accion = self.__pedir_accion_catalogo("Aplicaciones de nanomateriales", bool(existentes_ap))
                    if accion == "0":
                        continue
                    if accion == "1":
                        nombre_ap = input("Nombre de la nueva aplicación [Enter para cancelar]: ").strip()
                        if not nombre_ap:
                            continue
                        nombres_ap_existentes = {str(a["nombre"]).strip().casefold() for a in existentes_ap}
                        if nombre_ap.casefold() in nombres_ap_existentes:
                            print("-- Ya existe una aplicación con ese nombre.")
                            pausar_pantalla()
                            continue
                        desc_ap = input("Descripción de la aplicación: ").strip()
                        if not desc_ap:
                            print("-- La descripción es obligatoria.")
                            pausar_pantalla()
                            continue
                        cursor.execute("SELECT COALESCE(MAX(num), 0) + 1 AS sig_num FROM aplicacion")
                        sig_num_ap = cursor.fetchone()["sig_num"]
                        mostrar_resumen_datos("NUEVA APLICACIÓN", [("Aplicación", nombre_ap), ("Descripción", desc_ap)])
                        if not confirmar_accion("¿Confirmar registro?"):
                            continue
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
                        mostrar_resumen_datos("MODIFICACIÓN DE APLICACIÓN", [("Aplicación", nuevo_nom), ("Descripción", nueva_desc)])
                        if not confirmar_accion("¿Confirmar modificación?"):
                            continue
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
                            continue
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
        while True:
            limpiar_pantalla()
            db = crear_db()
            cursor = None
            try:
                imprimir_titulo("--- GESTIONAR LABORATORIOS ---", salto_inicial=False)
                print("1. Listar laboratorios")
                print("2. Registrar laboratorio")
                print("3. Eliminar laboratorio")
                print("0. Volver")
                sub = input("Elige opción: ").strip()

                if sub == "0":
                    return

                if not db.conectar():
                    return
                cursor = db.conexion.cursor(dictionary=True)

                if sub == "1":
                    self.__mostrar_lista_laboratorios(cursor)
                elif sub == "2":
                    self.__mostrar_lista_laboratorios(cursor)
                    cursor.execute("SELECT COALESCE(MAX(num), 0) + 1 AS sig FROM laboratorio")
                    num = cursor.fetchone()["sig"]
                    nombre = input("\nNombre del nuevo laboratorio: ").strip()
                    if not nombre:
                        print("-- El nombre es obligatorio.")
                        pausar_pantalla()
                        continue
                    mostrar_resumen_datos("NUEVO LABORATORIO", [("Número", f"#{num}"), ("Nombre", nombre)])
                    if not confirmar_accion("¿Confirmar registro de laboratorio?"):
                        continue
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
                        continue
                    iniciar_transaccion_segura(db)
                    cursor.execute("DELETE FROM laboratorio WHERE num = %s", (num,))
                    if cursor.rowcount == 0:
                        db.conexion.rollback()
                        print(f"-- Laboratorio #{num} no encontrado.")
                        pausar_pantalla()
                        continue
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
        while True:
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
                    "\nClave de usuario a consultar [Enter = todos, 0 = volver]: "
                ).strip().upper()
                if filtro_usuario == "0":
                    return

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
                contraseña = pedir_contrasena_oculta("Contraseña: ")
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
                    cursor.execute("SHOW TABLES LIKE 'investigador_perfil'")
                    if cursor.fetchone():
                        cursor.execute(
                            "SELECT grado_academico FROM investigador_perfil WHERE usuario = %s",
                            (clave,),
                        )
                        perfil_inv = cursor.fetchone()
                        if perfil_inv:
                            args["grado_academico"] = perfil_inv["grado_academico"]
                    return Investigador(**args)
                if rol_esperado == "Técnico":
                    cursor.execute("SHOW TABLES LIKE 'tecnico_perfil'")
                    if cursor.fetchone():
                        cursor.execute(
                            "SELECT certificacion_segura, turno FROM tecnico_perfil WHERE usuario = %s",
                            (clave,),
                        )
                        perfil_tec = cursor.fetchone()
                        if perfil_tec:
                            args["certificacion_segura"] = bool(perfil_tec["certificacion_segura"])
                            args["turno"] = perfil_tec["turno"]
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
