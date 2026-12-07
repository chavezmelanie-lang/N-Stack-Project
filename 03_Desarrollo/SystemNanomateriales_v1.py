from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional
import mysql.connector
from mysql.connector import Error


class SystemNano:
    """Clase de conexión a MySQL proporcionada para el proyecto."""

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
            else:
                print("No había ninguna conexión abierta")
        except Error as e:
            print(f"Error al desconectar: {e}")


def crear_db() -> SystemNano:
    """Crea una instancia configurada para NanomaterialesLab."""
    return SystemNano(
        host="localhost",
        usuario="root",
        password="",
        base_datos="NanomaterialesLab",
    )


def confirmar_accion(mensaje: str) -> bool:
    """Solicita confirmación explícita (s/n) antes de ejecutar cambios o salidas."""
    while True:
        resp = input(f"{mensaje} (s/n): ").strip().lower()
        if resp in ("s", "si", "sí"):
            return True
        if resp in ("n", "no"):
            print("Operación cancelada.")
            return False
        print("[!] Responde con 's' para confirmar o 'n' para cancelar.")


def registrar_bitacora(cursor, clave_usuario: str, descripcion: str) -> int:
    """Inserta un registro en la tabla bitacora y devuelve su clave generada."""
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
    """Clase abstracta base para todos los usuarios del sistema."""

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
    """Rol Investigador: consulta materiales/lotes, registra experimentos y solicita material."""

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
            print("\n===== MENÚ INVESTIGADOR =====")
            print("1. Consultar nanomateriales")
            print("2. Registrar experimento")
            print("3. Solicitar material para un experimento")
            print("4. Consultar mis experimentos")
            print("5. Consultar lote")
            print("6. Ver mi historial")
            print("0. Cerrar sesión")
            opcion = input("Opción: ").strip()

            if opcion == "1":
                self.consultar_nanomateriales()
            elif opcion == "2":
                self.registrar_experimento()
            elif opcion == "3":
                self.solicitar_material()
            elif opcion == "4":
                self.consultar_mis_experimentos()
            elif opcion == "5":
                self.consultar_lote()
            elif opcion == "6":
                self.ver_historial()
            elif opcion == "0":
                if confirmar_accion("¿Deseas cerrar la sesión actual?"):
                    break
            else:
                print("[!] Opción no válida.")

    def consultar_nanomateriales(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT
                    nm.codigo,
                    nm.nombre,
                    tn.descripcion AS tipo,
                    en.descripcion AS estado,
                    COALESCE(SUM(l.cantidadActual), 0) AS stock,
                    um.descripcion AS unidad
                FROM nanomaterial nm
                INNER JOIN tipoNano tn ON nm.tipoNano = tn.codigo
                INNER JOIN edo_nanomaterial en ON nm.edo_nanomaterial = en.clave
                INNER JOIN unidadMedida um ON nm.unidadMedida = um.codigo
                LEFT JOIN lote l ON nm.codigo = l.nanomaterial
                GROUP BY nm.codigo, nm.nombre, tn.descripcion, en.descripcion, um.descripcion
                ORDER BY nm.codigo
                """
            )
            filas = cursor.fetchall()
            print("\n--- CATÁLOGO DE NANOMATERIALES ---")
            for f in filas:
                print(
                    f"{f['codigo']} | {f['nombre']} | {f['tipo']} | "
                    f"{f['estado']} | {f['stock']} ({f['unidad']})"
                )
        except Error as e:
            print(f"[Error MySQL al consultar nanomateriales]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def registrar_experimento(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute("SELECT num, nombre FROM laboratorio ORDER BY num")
            labs = cursor.fetchall()
            if not labs:
                print("[!] No hay laboratorios registrados.")
                return

            print("\n--- REGISTRAR EXPERIMENTO ---")
            cursor.execute("SELECT COALESCE(MAX(num), 0) + 1 AS siguiente_num FROM experimento_inv")
            num_exp = cursor.fetchone()["siguiente_num"]
            nombre = input("Nombre del experimento: ").strip()
            descripcion = input("Descripción: ").strip()
            fecha_inicio = input("Fecha inicio (YYYY-MM-DD) [Enter para hoy]: ").strip()
            if not fecha_inicio:
                fecha_inicio = datetime.now().strftime("%Y-%m-%d")
            fecha_fin = input("Fecha final estimada (YYYY-MM-DD) [opcional]: ").strip() or None

            print("Laboratorios disponibles:")
            for lab in labs:
                print(f"  {lab['num']}. {lab['nombre']}")
            id_lab = int(input("Número de laboratorio: ").strip())

            print(
                f"\nResumen -> Exp #{num_exp}: '{nombre}' | Lab: {id_lab} | "
                f"Inicio: {fecha_inicio} | Responsable: {self.clave}"
            )
            if not confirmar_accion("¿Confirmar registro del experimento?"):
                return

            db.conexion.start_transaction()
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
            registrar_bitacora(
                cursor,
                self.clave,
                f"Registró el experimento {num_exp} '{nombre}' en el laboratorio {id_lab}.",
            )
            db.conexion.commit()
            print(f"Experimento #{num_exp} registrado correctamente.")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("[!] Entrada numérica no válida.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al registrar experimento]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def solicitar_material(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            print("\n--- SOLICITAR MATERIAL ---")
            cursor.execute("SELECT num, nombre FROM experimento_inv ORDER BY num")
            exps = cursor.fetchall()
            if exps:
                print("Experimentos registrados:")
                for e in exps:
                    print(f"  #{e['num']} - {e['nombre']}")

            num_exp = int(input("Número de experimento: ").strip())
            cursor.execute("SELECT num, nombre FROM experimento_inv WHERE num = %s", (num_exp,))
            if not cursor.fetchone():
                print(f"[!] El experimento {num_exp} no existe.")
                return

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
                ORDER BY nm.codigo
                """
            )
            mats = cursor.fetchall()
            if mats:
                print("Nanomateriales disponibles:")
                for m in mats:
                    print(
                        f"  {m['codigo']} | {m['nombre']} | "
                        f"Stock: {m['disponible']} ({m['unidad']})"
                    )

            codigo_nm = input("Código del nanomaterial (ej. NM-0001): ").strip().upper()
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
                WHERE nm.codigo = %s
                GROUP BY nm.codigo, nm.nombre, um.descripcion
                """,
                (codigo_nm,),
            )
            mat = cursor.fetchone()
            if not mat:
                print(f"[!] El nanomaterial {codigo_nm} no existe.")
                return

            disponible = float(mat["disponible"])
            unidad = mat["unidad"]
            while True:
                cantidad = float(
                    input(f"Cantidad requerida ({unidad}) [disponible: {disponible} {unidad}]: ").strip()
                )
                if cantidad <= 0:
                    print("[!] La cantidad debe ser mayor a 0.")
                elif cantidad > disponible:
                    print(f"[!] Solo hay {disponible} {unidad} disponibles de {codigo_nm}.")
                else:
                    break

            print(
                f"\nResumen -> Solicitar {cantidad} {unidad} de {codigo_nm} ({mat['nombre']}) "
                f"para el experimento #{num_exp}."
            )
            if not confirmar_accion("¿Confirmar solicitud de material?"):
                return

            db.conexion.start_transaction()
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
            print(f"Solicitud registrada: {cantidad} {unidad} de {codigo_nm} para el experimento {num_exp}.")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("[!] Valor numérico inválido.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al solicitar material]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def consultar_mis_experimentos(self) -> None:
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
            print(f"\n--- EXPERIMENTOS DE {self.nombre_completo.upper()} ---")
            if not exps:
                print("No tienes experimentos registrados.")
                return
            for exp in exps:
                print(
                    f"#{exp['num']} | {exp['nombre']} | Lab: {exp['laboratorio']} | "
                    f"Inicio: {exp['fechaInicio']} | Fin: {exp['fechaFinal']}"
                )
        except Error as e:
            print(f"[Error MySQL al consultar experimentos]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def consultar_lote(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT
                    l.clave,
                    nm.nombre AS nanomaterial,
                    l.cantidadActual,
                    l.ubicacion_almacen,
                    um.descripcion AS unidad
                FROM lote l
                INNER JOIN nanomaterial nm ON l.nanomaterial = nm.codigo
                INNER JOIN unidadMedida um ON COALESCE(l.unidadmedida, nm.unidadMedida) = um.codigo
                ORDER BY l.clave
                """
            )
            lotes = cursor.fetchall()
            print("\n--- LOTES REGISTRADOS ---")
            for item in lotes:
                print(
                    f"  {item['clave']} | {item['nanomaterial']} | "
                    f"Stock: {item['cantidadActual']} ({item['unidad']}) | Ub: {item['ubicacion_almacen']}"
                )

            clave_lote = input("\nClave del lote a consultar (ej. LOT-0001): ").strip().upper()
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
            print("\n--- DETALLE DEL LOTE ---")
            unidad = lote["unidad_medida"]
            for k, v in lote.items():
                if k in ("cantidadInicial", "cantidadActual", "nivelMinimo"):
                    print(f"  {k}: {v} ({unidad})")
                else:
                    print(f"  {k}: {v}")
        except Error as e:
            print(f"[Error MySQL al consultar lote]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def ver_historial(self) -> None:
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
            print(f"\n--- HISTORIAL DE {self.nombre_completo.upper()} ---")
            for r in registros:
                print(f"[{r['clave']}] {r['fecha']} {r['hora']} -> {r['descripcion']}")
        except Error as e:
            print(f"[Error MySQL al consultar historial]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()


class MovimientoStock(ABC):
    """Clase abstracta para movimientos operativos de inventario."""

    def __init__(self, clave_lote: str, cantidad: float, usuario_clave: str, descripcion: str):
        self.clave_lote = clave_lote
        self.cantidad = cantidad
        self.usuario_clave = usuario_clave
        self.descripcion = descripcion

    @abstractmethod
    def ejecutar(self, cursor) -> str:
        """Aplica el movimiento sobre el cursor activo y devuelve mensaje de resultado."""


class EntradaStock(MovimientoStock):
    """Incrementa existencias de un lote y registra movimiento tipo 'Entrada'."""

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
    """Retira existencias de un lote, registra salida y genera alerta si cae bajo el mínimo."""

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
            mensaje += f"\n[!] El lote {self.clave_lote} quedó por debajo del nivel mínimo ({minimo}). Se generó una alerta."
        return mensaje


class AjusteStock(MovimientoStock):
    """Ajusta el stock del lote a la cantidad real contada con motivo obligatorio."""

    def __init__(
        self,
        clave_lote: str,
        cantidad_real: float,
        usuario_clave: str,
        motivo: str,
    ):
        if not motivo.strip():
            raise ValueError("El motivo del ajuste es obligatorio.")
        super().__init__(clave_lote, cantidad_real, usuario_clave, motivo.strip())
        self.cantidad_real = cantidad_real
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
    """Ejecuta cualquier subclase de MovimientoStock de forma polimórfica."""
    db = crear_db()
    cursor = None
    try:
        if not db.conectar():
            return
        cursor = db.conexion.cursor(dictionary=True)
        db.conexion.start_transaction()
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
    """Rol Técnico: gestiona nanomateriales, lotes, movimientos de stock y alertas."""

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
            print("\n===== MENÚ TÉCNICO =====")
            print("1. Registrar nanomaterial")
            print("2. Modificar nanomaterial")
            print("3. Actualizar estado de un material")
            print("4. Registrar lote")
            print("5. Registrar entrada")
            print("6. Registrar salida")
            print("7. Registrar ajuste")
            print("8. Atender alertas")
            print("0. Cerrar sesión")
            opcion = input("Opción: ").strip()

            if opcion == "1":
                self.registrar_nanomaterial()
            elif opcion == "2":
                self.modificar_nanomaterial()
            elif opcion == "3":
                self.actualizar_estado_material()
            elif opcion == "4":
                self.registrar_lote()
            elif opcion == "5":
                self.registrar_entrada()
            elif opcion == "6":
                self.registrar_salida()
            elif opcion == "7":
                self.registrar_ajuste()
            elif opcion == "8":
                self.atender_alertas()
            elif opcion == "0":
                if confirmar_accion("¿Deseas cerrar la sesión actual?"):
                    break
            else:
                print("[!] Opción no válida.")

    def _mostrar_lista_nanomateriales(self, cursor) -> None:
        cursor.execute(
            """
            SELECT nm.codigo, nm.nombre, nm.porcentajePureza, en.descripcion AS estado
            FROM nanomaterial nm
            INNER JOIN edo_nanomaterial en ON nm.edo_nanomaterial = en.clave
            ORDER BY nm.codigo
            """
        )
        filas = cursor.fetchall()
        print("\n--- LISTA DE NANOMATERIALES ---")
        for f in filas:
            print(
                f"  {f['codigo']} | {f['nombre']} | Pureza: {f['porcentajePureza']}% | Estado: {f['estado']}"
            )

    def _mostrar_nanomateriales_para_lote(self, cursor) -> None:
        """Muestra todos los nanomateriales (incluyendo los que aún no tienen lote)."""
        cursor.execute(
            """
            SELECT
                nm.codigo,
                nm.nombre,
                COUNT(l.clave) AS num_lotes,
                COALESCE(SUM(l.cantidadActual), 0) AS stock_actual,
                um.descripcion AS unidad
            FROM nanomaterial nm
            INNER JOIN unidadMedida um ON nm.unidadMedida = um.codigo
            LEFT JOIN lote l ON nm.codigo = l.nanomaterial
            GROUP BY nm.codigo, nm.nombre, um.descripcion
            ORDER BY nm.codigo
            """
        )
        filas = cursor.fetchall()
        print("\n--- NANOMATERIALES REGISTRADOS (INCLUYE SIN LOTE) ---")
        for f in filas:
            etiqueta_lote = (
                "Sin lote aún"
                if int(f["num_lotes"]) == 0
                else f"{f['num_lotes']} lote(s) | Stock: {f['stock_actual']} ({f['unidad']})"
            )
            print(f"  {f['codigo']} | {f['nombre']} | {etiqueta_lote}")

    def _mostrar_lista_lotes(self, cursor) -> None:
        cursor.execute(
            """
            SELECT
                l.clave,
                nm.nombre AS nanomaterial,
                l.cantidadActual,
                l.nivelMinimo,
                l.ubicacion_almacen,
                um.descripcion AS unidad
            FROM lote l
            INNER JOIN nanomaterial nm ON l.nanomaterial = nm.codigo
            INNER JOIN unidadMedida um ON COALESCE(l.unidadmedida, nm.unidadMedida) = um.codigo
            ORDER BY l.clave
            """
        )
        filas = cursor.fetchall()
        print("\n--- LISTA DE LOTES ---")
        for f in filas:
            unidad = f["unidad"]
            print(
                f"  {f['clave']} | {f['nanomaterial']} | "
                f"Stock: {f['cantidadActual']} ({unidad}) | "
                f"Mín: {f['nivelMinimo']} ({unidad}) | Ub: {f['ubicacion_almacen']}"
            )

    def registrar_nanomaterial(self) -> None:
        db = crear_db()
        cursor = None
        try:
            print("\n--- REGISTRAR NANOMATERIAL ---")
            codigo = input("Código (ej. NM-0016): ").strip().upper()
            nombre = input("Nombre: ").strip()
            pureza = float(input("Porcentaje de pureza (ej. 99.0): ").strip())
            tipo_nano = input("Código tipoNano (ej. TN-0001): ").strip().upper()
            unidad = input("Código unidadMedida (ej. UM-0001): ").strip().upper()
            estado = input("Clave edo_nanomaterial (ej. EM-0001): ").strip().upper()
            id_apli = int(input("Número de aplicación principal (ej. 1): ").strip())
            fecha_reg = datetime.now().strftime("%Y-%m-%d")

            print(
                f"\nResumen -> {codigo} | '{nombre}' | Pureza: {pureza}% | "
                f"Tipo: {tipo_nano} | Unidad: {unidad} | Estado: {estado} | Ap: {id_apli}"
            )
            if not confirmar_accion("¿Confirmar registro de nanomaterial?"):
                return

            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            db.conexion.start_transaction()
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
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("[!] Dato numérico inválido.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al registrar nanomaterial]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def modificar_nanomaterial(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            self._mostrar_lista_nanomateriales(cursor)

            codigo = input("\nCódigo del nanomaterial a modificar: ").strip().upper()
            cursor.execute("SELECT * FROM nanomaterial WHERE codigo = %s", (codigo,))
            actual = cursor.fetchone()
            if not actual:
                print(f"[!] No existe {codigo}.")
                return

            nuevo_nombre = input(f"Nuevo nombre [{actual['nombre']}]: ").strip() or actual["nombre"]
            pureza_txt = input(f"Nueva pureza [{actual['porcentajePureza']}]: ").strip()
            nueva_pureza = float(pureza_txt) if pureza_txt else float(actual["porcentajePureza"])

            if not confirmar_accion(f"¿Confirmar modificación de {codigo} a '{nuevo_nombre}' ({nueva_pureza}%)?"):
                return

            db.conexion.start_transaction()
            cursor.execute(
                "UPDATE nanomaterial SET nombre = %s, porcentajePureza = %s WHERE codigo = %s",
                (nuevo_nombre, nueva_pureza, codigo),
            )
            registrar_bitacora(cursor, self.clave, f"Modificó datos del nanomaterial {codigo}.")
            db.conexion.commit()
            print(f"Nanomaterial {codigo} actualizado.")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("[!] Pureza inválida.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al modificar nanomaterial]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def actualizar_estado_material(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            self._mostrar_lista_nanomateriales(cursor)

            codigo = input("\nCódigo del nanomaterial: ").strip().upper()
            cursor.execute("SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave")
            estados = cursor.fetchall()
            print("\nEstados disponibles:")
            for est in estados:
                print(f"  {est['clave']}: {est['descripcion']}")

            nuevo_estado = input("Clave del nuevo estado: ").strip().upper()
            if not confirmar_accion(f"¿Confirmar cambio de estado de {codigo} a {nuevo_estado}?"):
                return

            db.conexion.start_transaction()
            cursor.execute(
                "UPDATE nanomaterial SET edo_nanomaterial = %s WHERE codigo = %s",
                (nuevo_estado, codigo),
            )
            if cursor.rowcount == 0:
                db.conexion.rollback()
                print(f"[!] Nanomaterial {codigo} no encontrado.")
                return
            registrar_bitacora(
                cursor, self.clave, f"Actualizó estado de {codigo} a {nuevo_estado}."
            )
            db.conexion.commit()
            print(f"Estado de {codigo} actualizado a {nuevo_estado}.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al actualizar estado]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def registrar_lote(self) -> None:
        db = crear_db()
        cursor = None
        try:
            print("\n--- REGISTRAR LOTE ---")
            if db.conectar():
                cursor = db.conexion.cursor(dictionary=True)
                self._mostrar_nanomateriales_para_lote(cursor)
                cursor.close()
                cursor = None
                db.desconectar()

            clave_lote = input("\nClave del lote (ej. LOT-0020): ").strip().upper()
            cantidad_ini = float(input("Cantidad inicial: ").strip())
            nivel_min = float(input("Nivel mínimo: ").strip())
            ubicacion = input("Clave ubicación almacén (ej. UB-0001): ").strip().upper()
            cod_nano = input("Código nanomaterial (ej. NM-0001): ").strip().upper()
            fecha_ing = datetime.now().strftime("%Y-%m-%d")
            fecha_fab = input("Fecha fabricación (YYYY-MM-DD) [opcional]: ").strip() or None
            fecha_venc = input("Fecha vencimiento (YYYY-MM-DD) [opcional]: ").strip() or None

            print(
                f"\nResumen -> Lote {clave_lote} | Cant: {cantidad_ini} | "
                f"Mín: {nivel_min} | Ub: {ubicacion} | Nano: {cod_nano}"
            )
            if not confirmar_accion("¿Confirmar registro del lote?"):
                return

            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            db.conexion.start_transaction()

            cursor.execute("SELECT unidadMedida FROM nanomaterial WHERE codigo = %s", (cod_nano,))
            nm = cursor.fetchone()
            if not nm:
                db.conexion.rollback()
                print(f"[!] Nanomaterial {cod_nano} no encontrado.")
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
            print(f"Lote {clave_lote} registrado.")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("[!] Valor numérico inválido.")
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

    def registrar_entrada(self) -> None:
        db = crear_db()
        cursor = None
        try:
            print("\n--- REGISTRAR ENTRADA DE STOCK ---")
            if db.conectar():
                cursor = db.conexion.cursor(dictionary=True)
                self._mostrar_lista_lotes(cursor)
                cursor.close()
                cursor = None
                db.desconectar()

            clave_lote = input("\nClave del lote: ").strip().upper()
            cantidad = float(input("Cantidad a ingresar: ").strip())
            if cantidad <= 0:
                print("[!] La cantidad debe ser mayor a 0.")
                return
            descripcion = input("Descripción de la entrada: ").strip() or "Ingreso de material al inventario."

            if not confirmar_accion(f"¿Confirmar entrada de {cantidad} al lote {clave_lote}?"):
                return

            mov = EntradaStock(clave_lote, cantidad, self.clave, descripcion)
            procesar_movimiento_polimorfico(mov)
        except ValueError:
            print("[!] Cantidad inválida.")
        finally:
            if cursor:
                cursor.close()
            if db.conexion and db.conexion.is_connected():
                db.desconectar()

    def registrar_salida(self) -> None:
        db = crear_db()
        cursor = None
        try:
            print("\n--- REGISTRAR SALIDA DE STOCK ---")
            if db.conectar():
                cursor = db.conexion.cursor(dictionary=True)
                self._mostrar_lista_lotes(cursor)
                cursor.close()
                cursor = None
                db.desconectar()

            clave_lote = input("\nClave del lote: ").strip().upper()
            cantidad = float(input("Cantidad a retirar: ").strip())
            if cantidad <= 0:
                print("[!] La cantidad debe ser mayor a 0.")
                return
            exp_txt = input("Número de experimento destino [Enter si no aplica]: ").strip()
            num_exp = int(exp_txt) if exp_txt else None
            descripcion = input("Descripción de la salida: ").strip() or "Salida de material de inventario."

            if not confirmar_accion(f"¿Confirmar salida de {cantidad} del lote {clave_lote}?"):
                return

            mov = SalidaStock(clave_lote, cantidad, self.clave, descripcion, num_exp)
            procesar_movimiento_polimorfico(mov)
        except ValueError:
            print("[!] Valor numérico inválido.")
        finally:
            if cursor:
                cursor.close()
            if db.conexion and db.conexion.is_connected():
                db.desconectar()

    def registrar_ajuste(self) -> None:
        db = crear_db()
        cursor = None
        try:
            print("\n--- REGISTRAR AJUSTE DE STOCK ---")
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            self._mostrar_lista_lotes(cursor)

            clave_lote = input("\nClave del lote: ").strip().upper()
            cursor.execute("SELECT cantidadActual FROM lote WHERE clave = %s", (clave_lote,))
            lote = cursor.fetchone()
            if not lote:
                print(f"[!] Lote {clave_lote} no encontrado.")
                return

            actual = float(lote["cantidadActual"])
            print(f"Existencia en el sistema: {actual}")
            real = float(input("Cantidad real contada: ").strip())
            diferencia = real - actual
            motivo = input("Motivo del ajuste (obligatorio): ").strip()
            if not motivo:
                print("[!] El motivo del ajuste es obligatorio.")
                return

            print(f"Diferencia calculada: {diferencia:+.2f} | Motivo: {motivo}")
            if not confirmar_accion("¿Confirmar ajuste?"):
                return

            mov = AjusteStock(clave_lote, real, self.clave, motivo)
            procesar_movimiento_polimorfico(mov)
        except ValueError:
            print("[!] Cantidad inválida.")
        except Error as e:
            print(f"[Error MySQL]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def atender_alertas(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT
                    ai.num,
                    ai.lote,
                    ai.fechaGeneracion,
                    ea.descripcion AS estado_actual
                FROM alertaInventario ai
                INNER JOIN edo_alerta ea ON ai.edo_alerta = ea.clave
                WHERE ai.fechaResolucion IS NULL OR ea.clave = 'EA-0001'
                ORDER BY ai.num
                """
            )
            alertas = cursor.fetchall()
            print("\n--- ALERTAS PENDIENTES ---")
            if not alertas:
                print("No hay alertas pendientes.")
                return
            for a in alertas:
                print(f"Alerta #{a['num']} | Lote: {a['lote']} | Estado: {a['estado_actual']} | Fecha: {a['fechaGeneracion']}")

            num_alerta = int(input("Número de alerta a atender (0 para volver): ").strip())
            if num_alerta == 0:
                return

            cursor.execute("SELECT clave, descripcion FROM edo_alerta ORDER BY clave")
            estados = cursor.fetchall()
            print("Estados de alerta:")
            for e in estados:
                print(f"  {e['clave']} -> {e['descripcion']}")

            clave_edo = input("Clave del nuevo estado: ").strip().upper()
            marcar_resuelta = confirmar_accion("¿Marcar esta alerta como resuelta con fecha de hoy?")
            fecha_res = datetime.now().strftime("%Y-%m-%d") if marcar_resuelta else None

            if not confirmar_accion(f"¿Confirmar actualización de alerta #{num_alerta} a {clave_edo}?"):
                return

            db.conexion.start_transaction()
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
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("[!] Entrada inválida.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al atender alerta]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()


class Administrador(Usuario):
    """Rol Administrador: administra usuarios, catálogos, laboratorios y consulta bitácora."""

    def obtener_rol(self) -> str:
        return "Administrador"

    def mostrar_menu(self) -> None:
        while True:
            print("\n===== MENÚ ADMINISTRADOR =====")
            print("1. Registrar usuario")
            print("2. Modificar usuario")
            print("3. Desactivar / eliminar usuario")
            print("4. Administrar catálogos")
            print("5. Gestionar laboratorios")
            print("6. Consultar bitácora")
            print("0. Cerrar sesión")
            opcion = input("Opción: ").strip()

            if opcion == "1":
                self.registrar_usuario()
            elif opcion == "2":
                self.modificar_usuario()
            elif opcion == "3":
                self.desactivar_usuario()
            elif opcion == "4":
                self.administrar_catalogos()
            elif opcion == "5":
                self.gestionar_laboratorios()
            elif opcion == "6":
                self.consultar_bitacora()
            elif opcion == "0":
                if confirmar_accion("¿Deseas cerrar la sesión actual?"):
                    break
            else:
                print("[!] Opción no válida.")

    def _mostrar_lista_usuarios(self, cursor) -> None:
        cursor.execute(
            """
            SELECT
                u.clave,
                u.nombrePila,
                u.primerApell,
                COALESCE(u.segApell, '') AS segApell,
                COALESCE(r.nombre, 'Sin rol') AS rol
            FROM usuario u
            LEFT JOIN usuario_rol ur ON u.clave = ur.usuario
            LEFT JOIN rol r ON ur.rol = r.clave
            ORDER BY u.clave
            """
        )
        filas = cursor.fetchall()
        print("\n--- LISTA DE USUARIOS ---")
        for f in filas:
            nombre_comp = f"{f['nombrePila']} {f['primerApell']} {f['segApell']}".strip()
            print(f"  {f['clave']} | {nombre_comp} | Rol: {f['rol']}")

    def _mostrar_lista_laboratorios(self, cursor) -> None:
        cursor.execute("SELECT num, nombre FROM laboratorio ORDER BY num")
        labs = cursor.fetchall()
        print("\n--- LISTA DE LABORATORIOS ---")
        for lab in labs:
            print(f"  {lab['num']}. {lab['nombre']}")

    def registrar_usuario(self) -> None:
        db = crear_db()
        cursor = None
        try:
            print("\n--- REGISTRAR USUARIO ---")
            print("Tipo de usuario:\n1. Investigador\n2. Técnico\n3. Administrador")
            tipo_op = input("Selecciona tipo: ").strip()
            mapa_rol = {
                "1": ("ROL-0002", "Investigador"),
                "2": ("ROL-0003", "Técnico"),
                "3": ("ROL-0001", "Administrador"),
            }
            if tipo_op not in mapa_rol:
                print("[!] Tipo de usuario inválido.")
                return

            clave_rol, nombre_rol = mapa_rol[tipo_op]
            clave = input("Clave de usuario (ej. USR-0011): ").strip().upper()
            nombre_pila = input("Nombre(s): ").strip()
            primer_apell = input("Apellido paterno: ").strip()
            seg_apell = input("Apellido materno [opcional]: ").strip() or None
            contraseña = input("Contraseña: ").strip()

            if tipo_op == "2":
                _ = input("Turno (matutino/vespertino): ").strip()
                _ = input("¿Cuenta con certificación de manejo seguro? (s/n): ").strip()
            elif tipo_op == "1":
                _ = input("Área de investigación: ").strip()
                _ = input("Grado académico: ").strip()

            if not confirmar_accion(f"¿Confirmar registro de {clave} ({nombre_pila}) como {nombre_rol}?"):
                return

            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            db.conexion.start_transaction()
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
            registrar_bitacora(
                cursor, self.clave, f"Registró al usuario {clave} con rol {nombre_rol}."
            )
            db.conexion.commit()
            print(f"Usuario {clave} registrado como {nombre_rol}.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al registrar usuario]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def modificar_usuario(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            self._mostrar_lista_usuarios(cursor)

            clave = input("\nClave del usuario a modificar: ").strip().upper()
            cursor.execute("SELECT * FROM usuario WHERE clave = %s", (clave,))
            usr = cursor.fetchone()
            if not usr:
                print(f"[!] Usuario {clave} no encontrado.")
                return

            nuevo_nombre = input(f"Nuevo nombre [{usr['nombrePila']}]: ").strip() or usr["nombrePila"]
            nuevo_ap1 = input(f"Nuevo apellido paterno [{usr['primerApell']}]: ").strip() or usr["primerApell"]
            nueva_pass = input("Nueva contraseña [Enter para mantener actual]: ").strip() or usr["contraseña"]

            if not confirmar_accion(f"¿Confirmar modificación del usuario {clave}?"):
                return

            db.conexion.start_transaction()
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
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al modificar usuario]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def desactivar_usuario(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
            self._mostrar_lista_usuarios(cursor)

            clave = input("\nClave del usuario a eliminar/desactivar: ").strip().upper()
            if clave == self.clave:
                print("[!] No puedes eliminar tu propio usuario en sesión.")
                return
            if not confirmar_accion(f"¿Confirmar eliminar/desactivar al usuario {clave}?"):
                return

            db.conexion.start_transaction()
            cursor.execute("DELETE FROM usuario_rol WHERE usuario = %s", (clave,))
            cursor.execute("DELETE FROM experInv_usuario WHERE usuario = %s", (clave,))
            cursor.execute("DELETE FROM usuario WHERE clave = %s", (clave,))
            if cursor.rowcount == 0:
                db.conexion.rollback()
                print(f"[!] No se encontró el usuario {clave}.")
                return
            registrar_bitacora(cursor, self.clave, f"Eliminó/desactivó al usuario {clave}.")
            db.conexion.commit()
            print(f"Usuario {clave} eliminado/desactivado.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL al eliminar usuario (posible historial asociado)]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def administrar_catalogos(self) -> None:
        db = crear_db()
        cursor = None
        try:
            print("\n--- ADMINISTRAR CATÁLOGOS ---")
            print("1. Tipo de nanomaterial (tipoNano)")
            print("2. Familia química (familiaQuimica)")
            print("3. Unidad de medida (unidadMedida)")
            print("4. Estado del material (edo_nanomaterial)")
            print("5. Estado de alerta (edo_alerta)")
            op = input("Elige catálogo: ").strip()

            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)

            if op == "1":
                cursor.execute("SELECT codigo, descripcion, familiaQuimica FROM tipoNano ORDER BY codigo")
                print("\nValores actuales en tipoNano:")
                for item in cursor.fetchall():
                    print(f"  {item['codigo']} | {item['descripcion']} | Familia: {item['familiaQuimica']}")
                cod = input("Nuevo código [Enter para cancelar]: ").strip().upper()
                if not cod:
                    return
                desc = input("Descripción: ").strip()
                fam = input("Clave familiaQuimica (ej. FQ-0001): ").strip().upper()
                if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a tipoNano?"):
                    return
                db.conexion.start_transaction()
                cursor.execute(
                    "INSERT INTO tipoNano (codigo, descripcion, familiaQuimica) VALUES (%s, %s, %s)",
                    (cod, desc, fam),
                )
            elif op == "2":
                cursor.execute("SELECT clave, descripcion FROM familiaQuimica ORDER BY clave")
                print("\nValores actuales en familiaQuimica:")
                for item in cursor.fetchall():
                    print(f"  {item['clave']} | {item['descripcion']}")
                cod = input("Nueva clave [Enter para cancelar]: ").strip().upper()
                if not cod:
                    return
                desc = input("Descripción: ").strip()
                if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a familiaQuimica?"):
                    return
                db.conexion.start_transaction()
                cursor.execute("INSERT INTO familiaQuimica (clave, descripcion) VALUES (%s, %s)", (cod, desc))
            elif op == "3":
                cursor.execute("SELECT codigo, descripcion FROM unidadMedida ORDER BY codigo")
                print("\nValores actuales en unidadMedida:")
                for item in cursor.fetchall():
                    print(f"  {item['codigo']} | {item['descripcion']}")
                cod = input("Nuevo código [Enter para cancelar]: ").strip().upper()
                if not cod:
                    return
                desc = input("Descripción: ").strip()
                if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a unidadMedida?"):
                    return
                db.conexion.start_transaction()
                cursor.execute("INSERT INTO unidadMedida (codigo, descripcion) VALUES (%s, %s)", (cod, desc))
            elif op == "4":
                cursor.execute("SELECT clave, descripcion FROM edo_nanomaterial ORDER BY clave")
                print("\nValores actuales en edo_nanomaterial:")
                for item in cursor.fetchall():
                    print(f"  {item['clave']} | {item['descripcion']}")
                cod = input("Nueva clave [Enter para cancelar]: ").strip().upper()
                if not cod:
                    return
                desc = input("Descripción: ").strip()
                if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a edo_nanomaterial?"):
                    return
                db.conexion.start_transaction()
                cursor.execute("INSERT INTO edo_nanomaterial (clave, descripcion) VALUES (%s, %s)", (cod, desc))
            elif op == "5":
                cursor.execute("SELECT clave, descripcion FROM edo_alerta ORDER BY clave")
                print("\nValores actuales en edo_alerta:")
                for item in cursor.fetchall():
                    print(f"  {item['clave']} | {item['descripcion']}")
                cod = input("Nueva clave [Enter para cancelar]: ").strip().upper()
                if not cod:
                    return
                desc = input("Descripción: ").strip()
                if not confirmar_accion(f"¿Agregar {cod} - '{desc}' a edo_alerta?"):
                    return
                db.conexion.start_transaction()
                cursor.execute("INSERT INTO edo_alerta (clave, descripcion) VALUES (%s, %s)", (cod, desc))
            else:
                print("[!] Catálogo no válido.")
                return

            registrar_bitacora(cursor, self.clave, f"Agregó registro a catálogo (opción {op}).")
            db.conexion.commit()
            print("Catálogo actualizado.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL en catálogo]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def gestionar_laboratorios(self) -> None:
        db = crear_db()
        cursor = None
        try:
            print("\n--- GESTIONAR LABORATORIOS ---")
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
                db.conexion.start_transaction()
                cursor.execute("INSERT INTO laboratorio (num, nombre) VALUES (%s, %s)", (num, nombre))
                registrar_bitacora(cursor, self.clave, f"Registró laboratorio #{num} '{nombre}'.")
                db.conexion.commit()
                print(f"Laboratorio #{num} registrado.")
            elif sub == "3":
                self._mostrar_lista_laboratorios(cursor)
                num = int(input("\nNúmero de laboratorio a eliminar: ").strip())
                if not confirmar_accion(f"¿Confirmar eliminación del laboratorio #{num}?"):
                    return
                db.conexion.start_transaction()
                cursor.execute("DELETE FROM laboratorio WHERE num = %s", (num,))
                if cursor.rowcount == 0:
                    db.conexion.rollback()
                    print(f"[!] Laboratorio #{num} no encontrado.")
                    return
                registrar_bitacora(cursor, self.clave, f"Eliminó laboratorio #{num}.")
                db.conexion.commit()
                print(f"Laboratorio #{num} eliminado.")
            else:
                print("[!] Opción inválida.")
        except ValueError:
            if db.conexion:
                db.conexion.rollback()
            print("[!] Número inválido.")
        except Error as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error MySQL en laboratorio]: {e}")
        except Exception as e:
            if db.conexion:
                db.conexion.rollback()
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()

    def consultar_bitacora(self) -> None:
        db = crear_db()
        cursor = None
        try:
            if not db.conectar():
                return
            cursor = db.conexion.cursor(dictionary=True)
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
            print("\n--- BITÁCORA DE AUDITORÍA ---")
            for f in filas:
                print(
                    f"[{f['clave']}] {f['fecha']} {f['hora']} | "
                    f"{f['usuario']} ({f['nombre_usuario']}) -> {f['descripcion']}"
                )
        except Error as e:
            print(f"[Error MySQL al consultar bitácora]: {e}")
        except Exception as e:
            print(f"[Error inesperado]: {e}")
        finally:
            if cursor:
                cursor.close()
            db.desconectar()


def _mostrar_usuarios_por_rol(rol_esperado: str) -> None:
    """Muestra la lista de usuarios (clave y nombre) registrados para el rol elegido."""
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
        print(f"\n--- Usuarios disponibles para {rol_esperado} ---")
        if not usuarios:
            print(f"[!] No hay usuarios registrados con el rol {rol_esperado}.")
            return
        for u in usuarios:
            nombre_comp = f"{u['nombrePila']} {u['primerApell']} {u['segApell']}".strip()
            print(f"  {u['clave']} | {nombre_comp}")
    except Error as e:
        print(f"[Error MySQL al listar usuarios del rol]: {e}")
    except Exception as e:
        print(f"[Error inesperado al listar usuarios]: {e}")
    finally:
        if cursor:
            cursor.close()
        db.desconectar()


def iniciar_sesion(rol_esperado: str) -> Optional[Usuario]:
    """Muestra usuarios del rol, valida clave/contraseña en MySQL y devuelve la instancia."""
    _mostrar_usuarios_por_rol(rol_esperado)
    intentos_restantes = 3
    while intentos_restantes > 0:
        clave = input("\nClave: ").strip().upper()
        contraseña = input("Contraseña: ").strip()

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
                WHERE u.clave = %s
                """,
                (clave,),
            )
            registro = cursor.fetchone()

            if not registro:
                print(f"[!] La clave {clave} no existe o no tiene rol asignado.")
            elif registro["rol_nombre"].lower() != rol_esperado.lower():
                print(f"[!] La clave {clave} no corresponde a un {rol_esperado}.")
            elif registro["contraseña"] != contraseña:
                intentos_restantes -= 1
                print(f"[!] Contraseña incorrecta. Intentos restantes: {intentos_restantes}")
            else:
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
                    return Investigador(**args)
                if rol_esperado == "Técnico":
                    return Tecnico(**args)
                if rol_esperado == "Administrador":
                    return Administrador(**args)
        except Error as e:
            print(f"[Error MySQL durante login]: {e}")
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
        print("\n===== INVENTARIO DE NANOMATERIALES =====")
        print("Selecciona tu tipo de usuario:")
        print("1. Investigador")
        print("2. Técnico")
        print("3. Administrador")
        print("0. Salir")
        opcion = input("Opción: ").strip()

        if opcion == "0":
            if confirmar_accion("¿Seguro que deseas salir del programa?"):
                print("Hasta luego.")
                break
        elif opcion in roles_menu:
            rol = roles_menu[opcion]
            print(f"\n--- Inicio de sesión: {rol} ---")
            usuario_sesion: Optional[Usuario] = iniciar_sesion(rol)
            if usuario_sesion:
                print(f"Bienvenido, {usuario_sesion.nombre_completo} ({usuario_sesion.obtener_rol()}).")
                # Polimorfismo: cada subclase de Usuario ejecuta su propio menú
                usuario_sesion.mostrar_menu()
        else:
            print("[!] Opción no válida.")


if __name__ == "__main__":
    main()
