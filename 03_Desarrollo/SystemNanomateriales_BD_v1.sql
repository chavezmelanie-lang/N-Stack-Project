-- Active: 1792595938456@@127.0.0.1@3306@nanomaterialeslab
-- Active: 1792595938456@@127.0.0.1@3306@nanomaterialeslab-- Active: 1792595938456@@127.0.0.1@3306@nanomaterialeslab

CREATE DATABASE NanomaterialesLab

use NanomaterialesLab

create table usuario(
    clave VARCHAR(10) PRIMARY KEY,
    nombrePila VARCHAR(50) NOT NULL,
    primerApell VARCHAR(50) NOT NULL,
    segApell VARCHAR(50),
    fechaRegistro DATE NOT NULL,
    contraseña VARCHAR(30) NOT NULL
)

create table rol(
    clave VARCHAR(10) PRIMARY KEY,
    nombre VARCHAR(50) NOT NULL UNIQUE,
    descripcion VARCHAR(200)
)

create table permiso(
    num int PRIMARY KEY,
    descripcion VARCHAR(200) NOT NULL
)

create table usuario_rol(
    usuario VARCHAR(10),
    rol VARCHAR(10),
    FOREIGN KEY(usuario) REFERENCES usuario(clave),
    FOREIGN KEY(rol) REFERENCES rol(clave),
    PRIMARY KEY(usuario, rol)
)

create table rol_permi(
    rol VARCHAR(10),
    permiso int,
    FOREIGN KEY(rol) REFERENCES rol(clave),
    FOREIGN KEY(permiso) REFERENCES permiso(num),
    PRIMARY KEY(rol, permiso)
)

create table bitacora(
    clave int PRIMARY KEY,
    fecha DATE NOT NULL,
    hora TIME NOT NULL,
    descripcion VARCHAR(255) NOT NULL,
    usuario VARCHAR(10),
    FOREIGN KEY(usuario) REFERENCES usuario(clave)
)

create table laboratorio(
    num int PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL UNIQUE
)

create table experimento_inv(
    num int PRIMARY KEY,
    fechaInicio DATE NOT NULL,
    fechaFinal DATE,
    nombre VARCHAR(100) NOT NULL,
    descripcion VARCHAR(255),
    laboratorio int,
    FOREIGN KEY(laboratorio) REFERENCES laboratorio(num)
)

create table experInv_usuario(
    usuario VARCHAR(10),
    experimento_inv int,
    FOREIGN KEY(usuario) REFERENCES usuario(clave),
    FOREIGN KEY(experimento_inv) REFERENCES experimento_inv(num),
    PRIMARY KEY(usuario, experimento_inv)
)

create table familiaQuimica(
    clave VARCHAR(10) PRIMARY KEY,
    descripcion VARCHAR(200) NOT NULL
)

create table tipoNano(
    codigo VARCHAR(10) PRIMARY KEY,
    descripcion VARCHAR(200) NOT NULL,
    familiaQuimica VARCHAR(10),
    FOREIGN KEY(familiaQuimica) REFERENCES familiaQuimica(clave)
)

create table unidadMedida(
    codigo VARCHAR(10) PRIMARY KEY,
    descripcion VARCHAR(100) NOT NULL
)

create table edo_nanomaterial(
    clave VARCHAR(10) PRIMARY KEY,
    descripcion VARCHAR(100) NOT NULL
)

create table nanomaterial(
    codigo VARCHAR(15) PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    fechaRegistro DATE NOT NULL,
    porcentajePureza DECIMAL(5,2),
    tipoNano VARCHAR(10) NOT NULL,
    unidadMedida VARCHAR(10) NOT NULL,
    edo_nanomaterial VARCHAR(10) NOT NULL,
    FOREIGN KEY(tipoNano) REFERENCES tipoNano(codigo),
    FOREIGN KEY(unidadMedida) REFERENCES unidadMedida(codigo),
    FOREIGN KEY(edo_nanomaterial) REFERENCES edo_nanomaterial(clave)
)

create table expeInv_Nano(
    nanomaterial VARCHAR(15),
    experimento_inv int,
    cantidadReque DECIMAL(10,2) NOT NULL,
    FOREIGN KEY(nanomaterial) REFERENCES nanomaterial(codigo),
    FOREIGN KEY(experimento_inv) REFERENCES experimento_inv(num),
    PRIMARY KEY(nanomaterial, experimento_inv)
)

create table aplicacion(
    num int PRIMARY KEY AUTO_INCREMENT,
    nombre VARCHAR(100) NOT NULL,
    descripcion VARCHAR(255)
)

create table nano_apli(
    nanomaterial VARCHAR(15),
    aplicacion int,
    FOREIGN KEY(nanomaterial) REFERENCES nanomaterial(codigo),
    FOREIGN KEY(aplicacion) REFERENCES aplicacion(num)
)

create table ubicacion_almacen(
    clave VARCHAR(10) PRIMARY KEY,
    numEstante int NOT NULL,
    laboratorio int,
    FOREIGN KEY(laboratorio) REFERENCES laboratorio(num)
)

create table lote(
    clave VARCHAR(15) PRIMARY KEY,
    cantidadInicial DECIMAL(10,2) NOT NULL,
    cantidadActual DECIMAL(10,2) NOT NULL,
    fechaIngreso DATE NOT NULL,
    fechaFabricacion DATE,
    fechaVencimiento DATE,
    nivelMinimo DECIMAL(10,2) NOT NULL,
    ubicacion_almacen VARCHAR(10),
    nanomaterial VARCHAR(15),
    unidadmedida VARCHAR(10),
    FOREIGN KEY(ubicacion_almacen) REFERENCES ubicacion_almacen(clave),
    FOREIGN KEY(nanomaterial) REFERENCES nanomaterial(codigo),
    FOREIGN KEY(unidadmedida) REFERENCES unidadmedida(codigo)
)

create table ubicacionAlm_lote(
    ubicacion_almacen VARCHAR(10),
    lote VARCHAR(15),
    stock DECIMAL(10,2) NOT NULL,
    FOREIGN KEY(ubicacion_almacen) REFERENCES ubicacion_almacen(clave),
    FOREIGN KEY(lote) REFERENCES lote(clave),
    PRIMARY KEY(ubicacion_almacen, lote)
)

create table tipoMovimiento(
    nombre VARCHAR(30) PRIMARY KEY,
    descripcion VARCHAR(200)
)

create table edo_alerta(
    clave VARCHAR(10) PRIMARY KEY,
    descripcion VARCHAR(100) NOT NULL
)

create table alertaInventario(
    num int PRIMARY KEY AUTO_INCREMENT,
    fechaGeneracion DATE NOT NULL,
    fechaResolucion DATE,
    lote VARCHAR(15) NOT NULL,
    edo_alerta VARCHAR(10) NOT NULL,
    FOREIGN KEY(lote) REFERENCES lote(clave),
    FOREIGN KEY(edo_alerta) REFERENCES edo_alerta(clave)
)

create table movimientoInven(
    num int PRIMARY KEY AUTO_INCREMENT,
    fecha DATE NOT NULL,
    hora TIME NOT NULL,
    descripcion VARCHAR(255),
    cantidadMovida DECIMAL(10,2) NOT NULL,
    bitacora int NOT NULL,
    lote VARCHAR(15) NOT NULL,
    tipoMovimiento VARCHAR(30) NOT NULL,
    ubicacion_almacen VARCHAR(10) NOT NULL,
    usuario VARCHAR(10) NOT NULL,
    experimento_inv int,
    FOREIGN KEY(bitacora) REFERENCES bitacora(clave),
    FOREIGN KEY(lote) REFERENCES lote(clave),
    FOREIGN KEY(tipoMovimiento) REFERENCES tipoMovimiento(nombre),
    FOREIGN KEY(ubicacion_almacen) REFERENCES ubicacion_almacen(clave),
    FOREIGN KEY(usuario) REFERENCES usuario(clave),
    FOREIGN KEY(experimento_inv) REFERENCES experimento_inv(num)
)

create table fichaSeguridad(
    codigo VARCHAR(20) NOT NULL UNIQUE,
    fechaActualizacion DATE NOT NULL,
    porcentajeToxico DECIMAL(5,2),
    nanomaterial VARCHAR(15),
    FOREIGN KEY(nanomaterial) REFERENCES nanomaterial(codigo),
    PRIMARY KEY(nanomaterial)
)

INSERT INTO usuario (clave, nombrePila, primerApell, segApell, fechaRegistro, contraseña) VALUES
('USR-0001','Melissa','García','López','2026-01-10','HashDemo001'),
('USR-0002','Carlos','Hernández','Ruiz','2026-01-11','HashDemo002'),
('USR-0003','Ana','Martínez','Vega','2026-01-12','HashDemo003'),
('USR-0004','Diego','López','Mendoza','2026-01-13','HashDemo004'),
('USR-0005','Sofía','Ramírez','Torres','2026-01-14','HashDemo005'),
('USR-0006','Javier','Sánchez','Flores','2026-01-15','HashDemo006'),
('USR-0007','Valeria','Cruz','Morales','2026-01-16','HashDemo007'),
('USR-0008','Daniel','Reyes','Castro','2026-01-17','HashDemo008'),
('USR-0009','Fernanda','Ortiz','Navarro','2026-01-18','HashDemo009'),
('USR-0010','Andrés','Flores','Ramos','2026-01-19','HashDemo010')

INSERT INTO ROL (clave, nombre, descripcion) VALUES
('ROL-0001','Administrador','Administra usuarios, catálogos y configuración.'),
('ROL-0002','Investigador','Consulta materiales y registra experimentos.'),
('ROL-0003','Técnico','Apoya en el control de materiales.')

INSERT INTO USUARIO_ROL (usuario, rol) VALUES
('USR-0001','ROL-0001'),
('USR-0002','ROL-0002'),
('USR-0003','ROL-0003'),
('USR-0004','ROL-0002'),
('USR-0005','ROL-0001'),
('USR-0006','ROL-0003'),
('USR-0007','ROL-0002'),
('USR-0008','ROL-0003'),
('USR-0009','ROL-0003'),
('USR-0010','ROL-0002')

INSERT INTO PERMISO (num, descripcion) VALUES
(1,'Registrar usuarios'),(2,'Consultar usuarios'),
(3,'Administrar roles y permisos'),(4,'Registrar nanomateriales'),
(5,'Consultar nanomateriales'),(6,'Actualizar lotes'),
(7,'Registrar movimientos de inventario'),(8,'Consultar bitácora'),
(9,'Gestionar experimentos'),(10,'Consultar y atender alertas')

INSERT INTO ROL_PERMI (rol, permiso) VALUES
('ROL-0001',1),('ROL-0001',2),('ROL-0001',3),('ROL-0001',4),('ROL-0001',5),
('ROL-0002',5),('ROL-0002',9),('ROL-0003',4), ('ROL-0003',7), ('ROL-0001',7),
('ROL-0001',8), ('ROL-0003',10), ('ROL-0001',10)

INSERT INTO BITACORA (clave, fecha, hora, descripcion , usuario) VALUES
(1,'2026-02-01','08:15:00','Registro inicial de nanotubos de carbono.','USR-0001'),
(2,'2026-02-02','09:20:00','Alta de lote de óxido de zinc.','USR-0003'),
(3,'2026-02-03','10:05:00','Actualización de ubicación de grafeno.','USR-0006'),
(4,'2026-02-04','11:30:00','Registro de salida para experimento de sensores.','USR-0003'),
(5,'2026-02-05','08:45:00','Consulta de ficha de seguridad de dióxido de titanio.','USR-0002'),
(6,'2026-02-06','12:10:00','Registro de entrada de nanopartículas de plata.','USR-0006'),
(7,'2026-02-07','13:25:00','Actualización de inventario de sílice.','USR-0003'),
(8,'2026-02-08','14:00:00','Registro de movimiento de óxido de hierro.','USR-0005'),
(9,'2026-02-09','09:40:00','Revisión de alerta de nivel mínimo.','USR-0004'),
(10,'2026-02-10','15:15:00','Consulta de existencias de nanocelulosa.','USR-0008')

INSERT INTO LABORATORIO (num, nombre) VALUES
(1,'Laboratorio de Nanotecnología'),
(2,'Laboratorio de Materiales Avanzados'),
(3,'Laboratorio de Química Aplicada'),
(4,'Laboratorio de Microscopía'),
(5,'Laboratorio de Caracterización'),
(6,'Laboratorio de Investigación A'),
(7,'Laboratorio de Investigación B'),
(8,'Laboratorio de Sensores'),
(9,'Laboratorio de Energía'),
(10,'Laboratorio de Biotecnología')

INSERT INTO experimento_inv (num, fechaInicio, fechaFinal, nombre, descripcion, laboratorio) VALUES
(1,'2026-02-01','2026-03-01','Sensores conductivos','Evaluación de conductividad de nanotubos. ',1),
(2,'2026-02-03','2026-03-05','Recubrimientos antibacterianos','Pruebas de recubrimientos con óxido de zinc.',2),
(3,'2026-02-05','2026-03-10','Películas de grafeno','Preparación y evaluación de películas delgadas.',3),
(4,'2026-02-07','2026-03-12','Fotocatálisis','Evaluación de dióxido de titanio.',4),
(5,'2026-02-09','2026-03-15','Nanopartículas metálicas','Caracterización de nanopartículas de plata.',5),
(6,'2026-02-11','2026-03-18','Compuestos poliméricos','Pruebas con sílice nanométrica.',6),
(7,'2026-02-13','2026-03-20','Materiales magnéticos','Evaluación de óxido de hierro.',7),
(8,'2026-02-15','2026-03-22','Membranas filtrantes','Pruebas con nanocelulosa.',8),
(9,'2026-02-17','2026-03-25','Dispersión de alúmina','Estudio de estabilidad de alúmina.',9),
(10,'2026-02-19','2026-03-28','Compuestos de cobre','Evaluación de nanopartículas de cobre.',10);

INSERT INTO EXPERINV_USUARIO (Usuario, experimento_Inv) VALUES
('USR-0002',1),('USR-0003',2),('USR-0004',3),('USR-0005',4),('USR-0006',5),
('USR-0007',6),('USR-0008',7),('USR-0009',8),('USR-0010',9),('USR-0001',10);

INSERT INTO FAMILIAQUIMICA (clave, descripcion) VALUES
('FQ-0001','Materiales de carbono'),
('FQ-0002','Óxidos metálicos'),
('FQ-0003','Metales'),
('FQ-0004','Silicatos y sílice'),
('FQ-0005','Materiales poliméricos'),
('FQ-0006','Materiales celulósicos'),
('FQ-0007','Sulfuros metálicos'),
('FQ-0008','Nitruros'),
('FQ-0009','Fosfatos'),
('FQ-0010','Materiales compuestos');

INSERT INTO TIPONANO (codigo, descripcion, familiaquimica) VALUES
('TN-0001','Nanotubos de carbono','FQ-0001'),
('TN-0002','Óxido de zinc','FQ-0002'),
('TN-0003','Grafeno','FQ-0001'),
('TN-0004','Dióxido de titanio','FQ-0002'),
('TN-0005','Nanopartículas de plata','FQ-0003'),
('TN-0006','Sílice nanométrica','FQ-0004'),
('TN-0007','Óxido de hierro','FQ-0002'),
('TN-0008','Nanocelulosa','FQ-0006'),
('TN-0009','Alúmina nanométrica','FQ-0002'),
('TN-0010','Nanopartículas de cobre','FQ-0003');

INSERT INTO UNIDADMEDIDA (codigo, descripcion) VALUES
('UM-0001','miligramo (mg)'),('UM-0002','gramo (g)'),
('UM-0003','microgramo (µg)'),('UM-0004','kilogramo (kg)'),
('UM-0005','mililitro (mL)'),('UM-0006','litro (L)'),
('UM-0007','microlitro (µL)'),('UM-0008','nanogramo (ng)'),
('UM-0009','unidad (ud)'),('UM-0010','partes por millón (ppm)');

INSERT INTO EDO_NANOMATERIAL (clave, descripcion) VALUES
('EM-0001','Disponible'),('EM-0002','Reservado'),
('EM-0003','En cuarentena'),('EM-0004','Agotado'),
('EM-0005','Vencido'),('EM-0006','En revisión'),
('EM-0007','Pendiente de recepción'),('EM-0008','No disponible'),
('EM-0009','En uso'),('EM-0010','Baja');

INSERT INTO NANOMATERIAL (codigo, nombre, fechaRegistro, porcentajePureza, tipoNano, unidadMedida, edo_nanomaterial) VALUES
('NM-0001','Nanotubos de carbono de pared múltiple','2026-01-20',98.50,'TN-0001','UM-0001','EM-0001'),
('NM-0002','Óxido de zinc nanoparticulado','2026-01-21',99.00,'TN-0002','UM-0001','EM-0001'),
('NM-0003','Grafeno en polvo','2026-01-22',99.20,'TN-0003','UM-0002','EM-0001'),
('NM-0004','Dióxido de titanio anatasa','2026-01-23',97.80,'TN-0004','UM-0001','EM-0001'),
('NM-0005','Nanopartículas de plata','2026-01-24',99.50,'TN-0005','UM-0003','EM-0001'),
('NM-0006','Sílice nanométrica','2026-01-25',98.00,'TN-0006','UM-0002','EM-0001'),
('NM-0007','Óxido de hierro magnetita','2026-01-26',96.80,'TN-0007','UM-0001','EM-0001'),
('NM-0008','Nanocelulosa microcristalina','2026-01-27',95.50,'TN-0008','UM-0002','EM-0001'),
('NM-0009','Alúmina nanométrica','2026-01-28',99.10,'TN-0009','UM-0001','EM-0001'),
('NM-0010','Nanopartículas de cobre','2026-01-29',98.70,'TN-0010','UM-0003','EM-0001');

INSERT INTO FICHASEGURIDAD (Nanomaterial, fechaActualizacion, porcentajeToxico, codigo) VALUES
('NM-0001','2026-02-01',65.00,'FS-NM-0001'),
('NM-0002','2026-02-01',45.00,'FS-NM-0002'),
('NM-0003','2026-02-02',50.00,'FS-NM-0003'),
('NM-0004','2026-02-02',55.00,'FS-NM-0004'),
('NM-0005','2026-02-03',70.00,'FS-NM-0005'),
('NM-0006','2026-02-03',35.00,'FS-NM-0006'),
('NM-0007','2026-02-04',60.00,'FS-NM-0007'),
('NM-0008','2026-02-04',25.00,'FS-NM-0008'),
('NM-0009','2026-02-05',40.00,'FS-NM-0009'),
('NM-0010','2026-02-05',58.00,'FS-NM-0010');

INSERT INTO APLICACION (num, nombre, descripcion) VALUES
(1,'Sensores','Desarrollo de sensores y dispositivos de detección.'),
(2,'Recubrimientos','Elaboración de recubrimientos funcionales.'),
(3,'Electrónica','Aplicaciones en componentes electrónicos.'),
(4,'Fotocatálisis','Procesos de degradación mediante luz.'),
(5,'Antimicrobianos','Investigación de superficies antimicrobianas.'),
(6,'Almacenamiento de energía','Materiales para baterías y supercapacitores.'),
(7,'Filtración','Desarrollo de membranas y sistemas filtrantes.'),
(8,'Catálisis','Uso como catalizadores de procesos químicos.'),
(9,'Compuestos poliméricos','Mejora de propiedades de polímeros.'),
(10,'Investigación biomédica','Investigación de materiales para uso biomédico.');

INSERT INTO NANO_APLI (nanomaterial, Aplicacion) VALUES
('NM-0001',1),('NM-0002',5),('NM-0003',3),('NM-0004',4),('NM-0005',5),
('NM-0006',9),('NM-0007',6),('NM-0008',7),('NM-0009',8),('NM-0010',2);

INSERT INTO UBICACION_ALMACEN (clave, numEstante, laboratorio) VALUES
('UB-0001',1,1),('UB-0002',2,2),('UB-0003',3,3),('UB-0004',4,4),('UB-0005',5,5),
('UB-0006',1,6),('UB-0007',2,7),('UB-0008',3,8),('UB-0009',4,9),('UB-0010',5,10);

INSERT INTO lote (clave, cantidadInicial, cantidadActual, fechaIngreso, fechaFabricacion, fechaVencimiento, nivelMinimo, ubicacion_almacen, nanomaterial, unidadmedida) VALUES
('LOT-0001', 1000.00, 900.00, '2026-02-01', '2026-01-15', '2027-01-15', 150.00, 'UB-0001', 'NM-0001', 'UM-0001'),
('LOT-0002', 800.00, 700.00, '2026-02-02', '2026-01-16', '2027-01-16', 120.00, 'UB-0002', 'NM-0002', 'UM-0001'),
('LOT-0003', 500.00, 400.00, '2026-02-03', '2026-01-17', '2027-01-17', 80.00, 'UB-0003', 'NM-0003', 'UM-0002'),
('LOT-0004', 900.00, 800.00, '2026-02-04', '2026-01-18', '2027-01-18', 150.00, 'UB-0004', 'NM-0004', 'UM-0001'),
('LOT-0005', 600.00, 500.00, '2026-02-05', '2026-01-19', '2027-01-19', 100.00, 'UB-0005', 'NM-0005', 'UM-0003'),
('LOT-0006', 700.00, 600.00, '2026-02-06', '2026-01-20', '2027-01-20', 100.00, 'UB-0006', 'NM-0006', 'UM-0002'),
('LOT-0007', 850.00, 750.00, '2026-02-07', '2026-01-21', '2027-01-21', 120.00, 'UB-0007', 'NM-0007', 'UM-0001'),
('LOT-0008', 650.00, 550.00, '2026-02-08', '2026-01-22', '2027-01-22', 90.00, 'UB-0008', 'NM-0008', 'UM-0002'),
('LOT-0009', 750.00, 650.00, '2026-02-09', '2026-01-23', '2027-01-23', 110.00, 'UB-0009', 'NM-0009', 'UM-0001'),
('LOT-0010', 550.00, 450.00, '2026-02-10', '2026-01-24', '2027-01-24', 80.00, 'UB-0010', 'NM-0010', 'UM-0003');


INSERT INTO ubicacionalm_lote (ubicacion_almacen, lote, stock) VALUES
('UB-0001','LOT-0001',900.00),('UB-0002','LOT-0002',700.00),
('UB-0003','LOT-0003',400.00),('UB-0004','LOT-0004',800.00),
('UB-0005','LOT-0005',500.00),('UB-0006','LOT-0006',600.00),
('UB-0007','LOT-0007',750.00),('UB-0008','LOT-0008',550.00),
('UB-0009','LOT-0009',650.00),('UB-0010','LOT-0010',450.00)

INSERT INTO TIPOMOVIMIENTO (nombre, descripcion) VALUES
('Entrada','Ingreso de material al inventario.'),
('Salida','Retiro de material del inventario.'),
('Ajuste positivo','Incremento por corrección de inventario.'),
('Ajuste negativo','Disminución por corrección de inventario.'),
('Traslado','Cambio de ubicación de un lote.'),
('Devolución','Regreso de material previamente entregado.'),
('Reserva','Apartado de material para un experimento.'),
('Liberación','Liberación de material reservado.'),
('Baja','Retiro definitivo del inventario.'),
('Regularización','Corrección documentada de existencias.');

INSERT INTO MOVIMIENTOINVEN (num, fecha, hora, descripcion, cantidadMovida, bitacora, lote, tipomovimiento, Ubicacion_Almacen, usuario, Experimento_Inv) VALUES
(1,'2026-02-11','08:30:00','Salida de nanotubos para experimento de sensores.',100.00,1,'LOT-0001','Salida','UB-0001','USR-0003',1),
(2,'2026-02-11','09:00:00','Salida de óxido de zinc para recubrimientos.',100.00,2,'LOT-0002','Salida','UB-0002','USR-0003',2),
(3,'2026-02-11','09:30:00','Salida de grafeno para preparación de películas.',100.00,3,'LOT-0003','Salida','UB-0003','USR-0004',3),
(4,'2026-02-11','10:00:00','Salida de dióxido de titanio para fotocatálisis.',100.00,4,'LOT-0004','Salida','UB-0004','USR-0005',4),
(5,'2026-02-11','10:30:00','Salida de nanopartículas de plata para pruebas.',100.00,5,'LOT-0005','Salida','UB-0005','USR-0006',5),
(6,'2026-02-11','11:00:00','Salida de sílice para compuesto polimérico.',100.00,6,'LOT-0006','Salida','UB-0006','USR-0007',6),
(7,'2026-02-11','11:30:00','Salida de óxido de hierro para pruebas magnéticas.',100.00,7,'LOT-0007','Salida','UB-0007','USR-0008',7),
(8,'2026-02-11','12:00:00','Salida de nanocelulosa para membranas.',100.00,8,'LOT-0008','Salida','UB-0008','USR-0009',8),
(9,'2026-02-11','12:30:00','Salida de alúmina para pruebas de catálisis.',100.00,9,'LOT-0009','Salida','UB-0009','USR-0010',9),
(10,'2026-02-11','13:00:00','Salida de nanopartículas de cobre para recubrimientos.',100.00,10,'LOT-0010','Salida','UB-0010','USR-0001',10);

INSERT INTO EDO_ALERTA (clave, descripcion) VALUES
('EA-0001','Pendiente'),('EA-0002','En revisión'),
('EA-0003','Atendida'),('EA-0004','Cerrada'),
('EA-0005','Requiere reposición'),('EA-0006','Notificada'),
('EA-0007','Escalada'),('EA-0008','Descartada'),
('EA-0009','Vencida'),('EA-0010','En seguimiento');

INSERT INTO ALERTAINVENTARIO (num, fechaGeneracion, fechaResolucion, lote, edo_alerta) VALUES
(1,'2026-02-12',NULL,'LOT-0001','EA-0001'),
(2,'2026-02-12',NULL,'LOT-0002','EA-0002'),
(3,'2026-02-12','2026-02-13','LOT-0003','EA-0003'),
(4,'2026-02-12','2026-02-13','LOT-0004','EA-0004'),
(5,'2026-02-12',NULL,'LOT-0005','EA-0005'),
(6,'2026-02-12',NULL,'LOT-0006','EA-0006'),
(7,'2026-02-12',NULL,'LOT-0007','EA-0007'),
(8,'2026-02-12','2026-02-14','LOT-0008','EA-0008'),
(9,'2026-02-12',NULL,'LOT-0009','EA-0009'),
(10,'2026-02-12',NULL,'LOT-0010','EA-0010');

USE NanomaterialesLab;
--REGISTROS
--- 1. Registro de un nuevo nanomaterial (con unidad de medida, tipo, estado y aplicación)
INSERT INTO nanomaterial (codigo, nombre, fechaRegistro, porcentajePureza, tipoNano, unidadMedida, edo_nanomaterial)
VALUES ('NM-0011', 'Grafeno óxido reducido', '2026-02-15', 98.90, 'TN-0003', 'UM-0002', 'EM-0001');

INSERT INTO nano_apli (nanomaterial, aplicacion)
VALUES ('NM-0011', 3);

--- 2. Registro de un lote (indicando nanomaterial y ubicación en el almacén)
INSERT INTO lote (clave, cantidadInicial, cantidadActual, fechaIngreso, fechaFabricacion, fechaVencimiento, nivelMinimo, ubicacion_almacen, nanomaterial)
VALUES ('LOT-0011', 500.00, 500.00, '2026-02-16', '2026-02-01', '2027-02-01', 75.00, 'UB-0003', 'NM-0011');

INSERT INTO ubicacionAlm_lote (ubicacion_almacen, lote, stock)
VALUES ('UB-0003', 'LOT-0011', 500.00);

--- 3. Registrar una alerta de inventario (indicando lote y estado de alerta)
INSERT INTO alertaInventario (fechaGeneracion, fechaResolucion, lote, edo_alerta)
VALUES ('2026-02-17', NULL, 'LOT-0011', 'EA-0001');

--- 4. Registrar un experimento (indicando laboratorio, usuario y nanomateriales requeridos)
INSERT INTO experimento_inv (num, fechaInicio, fechaFinal, nombre, descripcion, laboratorio)
VALUES (11, '2026-02-18', '2026-03-20', 'Síntesis de nanocompuestos híbridos', 'Evaluación combinada de nanomateriales.', 1);

INSERT INTO experInv_usuario (usuario, experimento_inv)
VALUES ('USR-0002', 11);

INSERT INTO expeInv_Nano (nanomaterial, experimento_inv, cantidadReque) VALUES
('NM-0001', 11, 25.00),
('NM-0002', 11, 15.00),
('NM-0003', 11, 10.00),
('NM-0004', 11, 30.00),
('NM-0005', 11, 12.50);

--- 5. Registrar un movimiento de inventario (indicando lote y usuario; requiere entrada en bitácora)
INSERT INTO bitacora (clave, fecha, hora, descripcion, usuario)
VALUES (11, '2026-02-18', '14:00:00', 'Salida de material para experimento 11.', 'USR-0003');

INSERT INTO movimientoInven (fecha, hora, descripcion, cantidadMovida, bitacora, lote, tipoMovimiento, ubicacion_almacen, usuario, experimento_inv)
VALUES ('2026-02-18', '14:00:00', 'Entrega de nanomaterial para experimento 11.', 25.00, 11, 'LOT-0001', 'Salida', 'UB-0001', 'USR-0003', 11);

--CONSULTAS
--- Agregar 4 nanomateriales más (del NM-0012 al NM-0015) para llegar a 15 en total
INSERT INTO nanomaterial (codigo, nombre, fechaRegistro, porcentajePureza, tipoNano, unidadMedida, edo_nanomaterial) VALUES
('NM-0012', 'Nanopartículas de oro', '2026-02-16', 99.90, 'TN-0005', 'UM-0003', 'EM-0001'),
('NM-0013', 'Nanotubos de carbono de pared simple', '2026-02-17', 97.50, 'TN-0001', 'UM-0001', 'EM-0001'),
('NM-0014', 'Óxido de zinc en dispersión', '2026-02-18', 98.20, 'TN-0002', 'UM-0005', 'EM-0001'),
('NM-0015', 'Sílice mesoporosa', '2026-02-19', 99.10, 'TN-0006', 'UM-0002', 'EM-0001');

INSERT INTO nano_apli (nanomaterial, aplicacion) VALUES
('NM-0012', 10),
('NM-0013', 1),
('NM-0014', 2),
('NM-0015', 8);

INSERT INTO lote (clave, cantidadInicial, cantidadActual, fechaIngreso, fechaFabricacion, fechaVencimiento, nivelMinimo, ubicacion_almacen, nanomaterial) VALUES
('LOT-0012', 300.00, 300.00, '2026-02-16', '2026-02-01', '2027-02-01', 50.00, 'UB-0005', 'NM-0012'),
('LOT-0013', 400.00, 400.00, '2026-02-17', '2026-02-02', '2027-02-02', 60.00, 'UB-0001', 'NM-0013'),
('LOT-0014', 600.00, 600.00, '2026-02-18', '2026-02-03', '2027-02-03', 80.00, 'UB-0002', 'NM-0014'),
('LOT-0015', 450.00, 450.00, '2026-02-19', '2026-02-04', '2027-02-04', 70.00, 'UB-0006', 'NM-0015');

---1. Consulta catálogo general de nanomateriales
SELECT 
    nm.codigo AS codigo,
    nm.nombre AS nombre,
    tn.descripcion AS descripcion_tipo,
    um.descripcion AS descripcion_unidad_medida,
    ap.nombre AS descripcion_aplicacion_principal,
    COALESCE(SUM(l.cantidadActual), 0) AS cantidad_disponible,
    en.descripcion AS descripcion_estado
FROM nanomaterial nm
INNER JOIN tipoNano tn ON nm.tipoNano = tn.codigo
INNER JOIN unidadMedida um ON nm.unidadMedida = um.codigo
INNER JOIN edo_nanomaterial en ON nm.edo_nanomaterial = en.clave
LEFT JOIN nano_apli na ON nm.codigo = na.nanomaterial
LEFT JOIN aplicacion ap ON na.aplicacion = ap.num
LEFT JOIN lote l ON nm.codigo = l.nanomaterial
GROUP BY 
    nm.codigo, nm.nombre, tn.descripcion, um.descripcion, ap.nombre, en.descripcion;

---2. Consulta información detallada de un nanomaterial
SELECT 
    nm.nombre AS nombre,
    nm.fechaRegistro AS fecha_registro,
    um.descripcion AS descripcion_unidad_medida,
    ap.descripcion AS descripcion_aplicacion,
    l.clave AS numero_lote,
    l.fechaFabricacion AS fecha_fabricacion,
    l.fechaVencimiento AS fecha_vencimiento,
    l.nivelMinimo AS cantidad_minima_establecida,
    l.cantidadActual AS cantidad_disponible,
    ua.numEstante AS numero_estante_almacen
FROM nanomaterial nm
INNER JOIN unidadMedida um ON nm.unidadMedida = um.codigo
LEFT JOIN nano_apli na ON nm.codigo = na.nanomaterial
LEFT JOIN aplicacion ap ON na.aplicacion = ap.num
LEFT JOIN lote l ON nm.codigo = l.nanomaterial
LEFT JOIN ubicacion_almacen ua ON l.ubicacion_almacen = ua.clave
WHERE nm.codigo = 'NM-0002';

---3. Consulta información completa de un experimento
SELECT 
    e.num AS numero_experimento,
    e.nombre AS nombre,
    e.descripcion AS descripcion,
    e.fechaInicio AS fecha_inicio,
    e.fechaFinal AS fecha_final,
    CONCAT(' ', u.nombrePila, ' ', u.primerApell,' ', IFNULL(u.segApell, ' ')) AS nombre_completo_usuario,
    lab.nombre AS nombre_laboratorio,
    nm.nombre AS nombre_nanomaterial,
    um.descripcion AS descripcion_unidad_medida,
    ein.cantidadReque AS cantidad_requerida
FROM experimento_inv e
INNER JOIN laboratorio lab ON e.laboratorio = lab.num
LEFT JOIN experInv_usuario eu ON e.num = eu.experimento_inv
LEFT JOIN usuario u ON eu.usuario = u.clave
INNER JOIN expeInv_Nano ein ON e.num = ein.experimento_inv
INNER JOIN nanomaterial nm ON ein.nanomaterial = nm.codigo
INNER JOIN unidadMedida um ON nm.unidadMedida = um.codigo
WHERE e.num = 11;

---4. Consulta nanomateriales asociados con una aplicación
SELECT 
    ap.nombre AS nombre_aplicacion,
    ap.descripcion AS descripcion_aplicacion,
    nm.nombre AS nombre_nanomaterial,
    um.descripcion AS descripcion_unidad_medida
FROM aplicacion ap
INNER JOIN nano_apli na ON ap.num = na.aplicacion
INNER JOIN nanomaterial nm ON na.nanomaterial = nm.codigo
INNER JOIN unidadMedida um ON nm.unidadMedida = um.codigo
ORDER BY ap.nombre, nm.nombre;

---5. Consulta alertas pendientes
SELECT 
    nm.nombre AS nombre_nanomaterial,
    ea.descripcion AS descripcion_tipo_alerta,
    l.cantidadActual AS cantidad_disponible,
    l.nivelMinimo AS cantidad_minima,
    ai.fechaGeneracion AS fecha_generacion_alerta
FROM alertaInventario ai
INNER JOIN edo_alerta ea ON ai.edo_alerta = ea.clave
INNER JOIN lote l ON ai.lote = l.clave
INNER JOIN nanomaterial nm ON l.nanomaterial = nm.codigo
WHERE ea.descripcion = 'Pendiente' OR ai.fechaResolucion IS NULL;














