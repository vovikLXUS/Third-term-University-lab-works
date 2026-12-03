IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = N'IdentityVerification')
BEGIN
    EXEC('
        CREATE DATABASE [IdentityVerification]
        COLLATE Cyrillic_General_CI_AS;
    ');
END
GO
 
USE IdentityVerification;
GO
 
/* =====================================================================
   2. ТАБЛИЦІ
   ===================================================================== */
 
-- 2.1 users — базовий клас "Користувач" (<<abstract>>)
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'users' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.users (
    id            INT IDENTITY(1,1) NOT NULL,
    full_name     NVARCHAR(255) NOT NULL,              -- ПІБ
    nickname      NVARCHAR(100) NULL,                  -- псевдонім
    login         NVARCHAR(100) NOT NULL,              -- логін
    password_hash NVARCHAR(256) NOT NULL,              -- пароль (hash)
    created_at    DATETIME2(0)  NOT NULL CONSTRAINT DF_Users_CreatedAt DEFAULT SYSDATETIME(),
    user_type     NVARCHAR(20)  NOT NULL,              -- дискримінатор підтипу
    is_active     BIT           NOT NULL CONSTRAINT DF_Users_IsActive DEFAULT 1,
    CONSTRAINT PK_Users        PRIMARY KEY (id),
    CONSTRAINT UQ_Users_Login  UNIQUE (login),
    CONSTRAINT CHK_Users_Type  CHECK (user_type IN (N'employee', N'admin', N'auditor', N'access_point'))
);
GO
 
-- 2.2 employees — "Працівник"
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'employees' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.employees (
    user_id  INT          NOT NULL,
    position NVARCHAR(100) NOT NULL,                   -- посада
    CONSTRAINT PK_Employees       PRIMARY KEY (user_id),
    CONSTRAINT FK_Employees_Users FOREIGN KEY (user_id)
                                  REFERENCES dbo.users(id)
                                  ON UPDATE CASCADE ON DELETE CASCADE
);
GO
 
-- 2.3 administrators — "Адміністратор"
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'administrators' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.administrators (
    user_id      INT NOT NULL,
    access_level INT NOT NULL,                         -- рівеньДоступу
    CONSTRAINT PK_Administrators        PRIMARY KEY (user_id),
    CONSTRAINT FK_Administrators_Users  FOREIGN KEY (user_id)
                                        REFERENCES dbo.users(id)
                                        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT CHK_Admin_AccessLevel    CHECK (access_level BETWEEN 1 AND 5)
);
GO
 
-- 2.4 security_auditors — "АудиторБезпеки"
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'security_auditors' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.security_auditors (
    user_id    INT           NOT NULL,
    department NVARCHAR(100) NOT NULL,                 -- відділ
    CONSTRAINT PK_SecurityAuditors       PRIMARY KEY (user_id),
    CONSTRAINT FK_SecurityAuditors_Users FOREIGN KEY (user_id)
                                         REFERENCES dbo.users(id)
                                         ON UPDATE CASCADE ON DELETE CASCADE
);
GO
 
-- 2.5 access_points — "ТочкаДоступу"
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'access_points' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.access_points (
    user_id    INT           NOT NULL,
    point_code NVARCHAR(50)  NOT NULL,                 -- IdТочки
    location   NVARCHAR(255) NOT NULL,                 -- локація
    status     NVARCHAR(30)  NOT NULL CONSTRAINT DF_AccessPoints_Status DEFAULT N'active',
    CONSTRAINT PK_AccessPoints        PRIMARY KEY (user_id),
    CONSTRAINT UQ_AccessPoints_Code   UNIQUE (point_code),
    CONSTRAINT FK_AccessPoints_Users  FOREIGN KEY (user_id)
                                      REFERENCES dbo.users(id)
                                      ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT CHK_AccessPoints_Status CHECK (status IN (N'active', N'inactive', N'maintenance'))
);
GO
 
-- 2.6 sensor_devices — "СенсорнийПристрій" (агрегація з ТочкаДоступу 1..n)
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'sensor_devices' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.sensor_devices (
    id              INT IDENTITY(1,1) NOT NULL,
    sensor_code     NVARCHAR(50)  NOT NULL,            -- IdСенсора
    sensor_type     NVARCHAR(50)  NOT NULL,            -- типСенсора
    resolution      INT           NOT NULL,            -- роздільнаЗдатність (dpi)
    is_online       BIT           NOT NULL CONSTRAINT DF_Sensors_IsOnline DEFAULT 1,
    access_point_id INT           NULL,                -- агрегація: сенсор існує і без точки
    last_calibrated DATE          NULL,
    CONSTRAINT PK_SensorDevices       PRIMARY KEY (id),
    CONSTRAINT UQ_SensorDevices_Code  UNIQUE (sensor_code),
    CONSTRAINT FK_SensorDevices_AccessPoints FOREIGN KEY (access_point_id)
                                             REFERENCES dbo.access_points(user_id)
                                             ON UPDATE NO ACTION ON DELETE SET NULL,
    CONSTRAINT CHK_Sensors_Type       CHECK (sensor_type IN (N'fingerprint', N'face', N'iris', N'voice')),
    CONSTRAINT CHK_Sensors_Resolution CHECK (resolution > 0)
);
GO
 
-- 2.7 biometric_profiles — "БіометричнийПрофіль" (асоціація з Працівник 1:1)
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'biometric_profiles' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.biometric_profiles (
    id          INT IDENTITY(1,1) NOT NULL,
    employee_id INT          NOT NULL,                 -- 1:1 з працівником
    status      NVARCHAR(30) NOT NULL CONSTRAINT DF_Profiles_Status DEFAULT N'pending',
    updated_at  DATETIME2(0) NOT NULL CONSTRAINT DF_Profiles_UpdatedAt DEFAULT SYSDATETIME(),
    CONSTRAINT PK_BiometricProfiles        PRIMARY KEY (id),
    CONSTRAINT UQ_BiometricProfiles_Empl   UNIQUE (employee_id),
    CONSTRAINT FK_BiometricProfiles_Employees FOREIGN KEY (employee_id)
                                              REFERENCES dbo.employees(user_id)
                                              ON UPDATE NO ACTION ON DELETE CASCADE,
    CONSTRAINT CHK_Profiles_Status CHECK (status IN (N'active', N'blocked', N'pending'))
);
GO
 
-- 2.8 biometric_templates — "БіометричнийШаблон" (композиція: 1..n, живе лише з профілем)
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'biometric_templates' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.biometric_templates (
    id            INT IDENTITY(1,1) NOT NULL,
    profile_id    INT            NOT NULL,
    biometry_type NVARCHAR(50)   NOT NULL,             -- типБіометрії
    template_data VARBINARY(MAX) NOT NULL,             -- даніШаблону
    quality_score DECIMAL(5,2)   NOT NULL,             -- оцінкаЯкості (0..100)
    is_encrypted  BIT            NOT NULL CONSTRAINT DF_Templates_Encrypted DEFAULT 1,
    created_at    DATETIME2(0)   NOT NULL CONSTRAINT DF_Templates_CreatedAt DEFAULT SYSDATETIME(),
    CONSTRAINT PK_BiometricTemplates PRIMARY KEY (id),
    CONSTRAINT FK_BiometricTemplates_Profiles FOREIGN KEY (profile_id)
                                              REFERENCES dbo.biometric_profiles(id)
                                              ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT CHK_Templates_Type    CHECK (biometry_type IN (N'fingerprint', N'face', N'iris', N'voice')),
    CONSTRAINT CHK_Templates_Quality CHECK (quality_score BETWEEN 0 AND 100)
);
GO
 
-- 2.9 pin_credentials — PIN-код для додаткової перевірки (діаграма діяльності/станів)
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'pin_credentials' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.pin_credentials (
    employee_id    INT           NOT NULL,
    pin_hash       NVARCHAR(256) NOT NULL,
    failed_attempts INT          NOT NULL CONSTRAINT DF_Pin_Failed DEFAULT 0,
    is_locked      BIT           NOT NULL CONSTRAINT DF_Pin_Locked DEFAULT 0,
    CONSTRAINT PK_PinCredentials PRIMARY KEY (employee_id),
    CONSTRAINT FK_PinCredentials_Employees FOREIGN KEY (employee_id)
                                           REFERENCES dbo.employees(user_id)
                                           ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT CHK_Pin_Attempts CHECK (failed_attempts >= 0)
);
GO
 
-- 2.10 verification_events — "ПодіяВерифікації" (журнал: фіксує точка, ініціює працівник)
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'verification_events' AND schema_id = SCHEMA_ID('dbo'))
CREATE TABLE dbo.verification_events (
    id              INT IDENTITY(1,1) NOT NULL,
    event_time      DATETIME2(0) NOT NULL CONSTRAINT DF_Events_Time DEFAULT SYSDATETIME(),
    success         BIT          NOT NULL,             -- успіх
    match_level     DECIMAL(5,2) NULL,                 -- рівеньЗбігу (0..100)
    decision        NVARCHAR(30) NOT NULL,             -- стан з діаграми станів
    pin_used        BIT          NOT NULL CONSTRAINT DF_Events_PinUsed DEFAULT 0,
    employee_id     INT          NULL,                 -- ініціює (0..n)
    access_point_id INT          NULL,                 -- фіксує   (0..n)
    sensor_id       INT          NULL,
    CONSTRAINT PK_VerificationEvents PRIMARY KEY (id),
    CONSTRAINT FK_Events_Employees    FOREIGN KEY (employee_id)
                                      REFERENCES dbo.employees(user_id)
                                      ON UPDATE NO ACTION ON DELETE NO ACTION,
    CONSTRAINT FK_Events_AccessPoints FOREIGN KEY (access_point_id)
                                      REFERENCES dbo.access_points(user_id)
                                      ON UPDATE NO ACTION ON DELETE NO ACTION,
    CONSTRAINT FK_Events_Sensors      FOREIGN KEY (sensor_id)
                                      REFERENCES dbo.sensor_devices(id)
                                      ON UPDATE NO ACTION ON DELETE SET NULL,
    CONSTRAINT CHK_Events_Match       CHECK (match_level IS NULL OR match_level BETWEEN 0 AND 100),
    CONSTRAINT CHK_Events_Decision    CHECK (decision IN (N'approved', N'rejected', N'pin_required', N'cancelled'))
);
GO
 
/* =====================================================================
   3. ІНДЕКСИ
   ===================================================================== */
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Users_FullName' AND object_id = OBJECT_ID('dbo.users'))
    CREATE NONCLUSTERED INDEX IX_Users_FullName ON dbo.users (full_name) INCLUDE (login, user_type);
GO
 
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Sensors_AccessPoint' AND object_id = OBJECT_ID('dbo.sensor_devices'))
    CREATE NONCLUSTERED INDEX IX_Sensors_AccessPoint ON dbo.sensor_devices (access_point_id) INCLUDE (sensor_type, is_online);
GO
 
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Templates_ProfileId' AND object_id = OBJECT_ID('dbo.biometric_templates'))
    CREATE NONCLUSTERED INDEX IX_Templates_ProfileId ON dbo.biometric_templates (profile_id) INCLUDE (biometry_type, quality_score);
GO
 
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Events_Time' AND object_id = OBJECT_ID('dbo.verification_events'))
    CREATE NONCLUSTERED INDEX IX_Events_Time ON dbo.verification_events (event_time DESC) INCLUDE (success, decision, employee_id);
GO
 
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Events_Employee' AND object_id = OBJECT_ID('dbo.verification_events'))
    CREATE NONCLUSTERED INDEX IX_Events_Employee ON dbo.verification_events (employee_id) INCLUDE (event_time, success, match_level);
GO
 
/* =====================================================================
   4. ПОЧАТКОВІ ДАНІ
   ===================================================================== */
 
-- 4.1 Користувачі (базова таблиця)
IF NOT EXISTS (SELECT 1 FROM dbo.users)
INSERT INTO dbo.users (full_name, nickname, login, password_hash, user_type) VALUES
    -- працівники
    (N'Іваненко Петро Сидорович',   N'Petro',   N'p.ivanenko',   N'HASH$2b$10$ivn001', N'employee'),
    (N'Петренко Олена Василівна',   N'Olena',   N'o.petrenko',   N'HASH$2b$10$ptr002', N'employee'),
    (N'Сидоренко Ігор Миколайович', N'Igor',    N'i.sydorenko',  N'HASH$2b$10$syd003', N'employee'),
    (N'Коваленко Ганна Дмитрівна',  N'Hanna',   N'h.kovalenko',  N'HASH$2b$10$kvl004', N'employee'),
    (N'Бондарчук Олег Юрійович',    N'Oleh',    N'o.bondarchuk', N'HASH$2b$10$bnd005', N'employee'),
    -- адміністратори
    (N'Мельник Андрій Ігорович',    N'Admin1',  N'a.melnyk',     N'HASH$2b$10$mln006', N'admin'),
    (N'Ткаченко Юлія Сергіївна',    N'Admin2',  N'y.tkachenko',  N'HASH$2b$10$tkc007', N'admin'),
    -- аудитори безпеки
    (N'Шевченко Наталія Петрівна',  N'Audit1',  N'n.shevchenko', N'HASH$2b$10$shv008', N'auditor'),
    (N'Гриценко Дмитро Олегович',   N'Audit2',  N'd.hrytsenko',  N'HASH$2b$10$hrc009', N'auditor'),
    -- точки доступу (успадковують Користувача: мають власний службовий обліковий запис)
    (N'Термінал головного входу',   NULL,       N'ap.main',      N'HASH$2b$10$ap0010', N'access_point'),
    (N'Термінал серверної кімнати', NULL,       N'ap.server',    N'HASH$2b$10$ap0011', N'access_point'),
    (N'Термінал лабораторії №3',    NULL,       N'ap.lab3',      N'HASH$2b$10$ap0012', N'access_point');
GO
 
-- 4.2 Працівники
IF NOT EXISTS (SELECT 1 FROM dbo.employees)
INSERT INTO dbo.employees (user_id, position)
SELECT u.id, v.position
FROM (VALUES
    (N'p.ivanenko',   N'Завідувач відділу'),
    (N'o.petrenko',   N'Провідний інженер'),
    (N'i.sydorenko',  N'Системний архітектор'),
    (N'h.kovalenko',  N'Інженер-програміст'),
    (N'o.bondarchuk', N'Фахівець з кібербезпеки')
) AS v(login, position)
JOIN dbo.users u ON u.login = v.login;
GO
 
-- 4.3 Адміністратори
IF NOT EXISTS (SELECT 1 FROM dbo.administrators)
INSERT INTO dbo.administrators (user_id, access_level)
SELECT u.id, v.access_level
FROM (VALUES
    (N'a.melnyk',    5),
    (N'y.tkachenko', 3)
) AS v(login, access_level)
JOIN dbo.users u ON u.login = v.login;
GO
 
-- 4.4 Аудитори безпеки
IF NOT EXISTS (SELECT 1 FROM dbo.security_auditors)
INSERT INTO dbo.security_auditors (user_id, department)
SELECT u.id, v.department
FROM (VALUES
    (N'n.shevchenko', N'Служба внутрішньої безпеки'),
    (N'd.hrytsenko',  N'Відділ контролю доступу')
) AS v(login, department)
JOIN dbo.users u ON u.login = v.login;
GO
 
-- 4.5 Точки доступу
IF NOT EXISTS (SELECT 1 FROM dbo.access_points)
INSERT INTO dbo.access_points (user_id, point_code, location, status)
SELECT u.id, v.point_code, v.location, v.status
FROM (VALUES
    (N'ap.main',   N'AP-001', N'Головний вхід, 1 поверх',     N'active'),
    (N'ap.server', N'AP-002', N'Серверна кімната, 2 поверх',  N'active'),
    (N'ap.lab3',   N'AP-003', N'Лабораторія №3, 3 поверх',    N'maintenance')
) AS v(login, point_code, location, status)
JOIN dbo.users u ON u.login = v.login;
GO
 
-- 4.6 Сенсорні пристрої
IF NOT EXISTS (SELECT 1 FROM dbo.sensor_devices)
INSERT INTO dbo.sensor_devices (sensor_code, sensor_type, resolution, is_online, access_point_id, last_calibrated)
SELECT v.sensor_code, v.sensor_type, v.resolution, v.is_online, ap.user_id, v.last_calibrated
FROM (VALUES
    (N'SN-FP-01', N'fingerprint', 500,  1, N'AP-001', CAST('2026-09-15' AS DATE)),
    (N'SN-FC-01', N'face',       1080,  1, N'AP-001', CAST('2026-09-15' AS DATE)),
    (N'SN-FP-02', N'fingerprint', 500,  1, N'AP-002', CAST('2026-10-01' AS DATE)),
    (N'SN-IR-01', N'iris',       1200,  1, N'AP-002', CAST('2026-10-01' AS DATE)),
    (N'SN-FC-02', N'face',       1080,  0, N'AP-003', CAST('2026-08-20' AS DATE)),
    (N'SN-VC-01', N'voice',       256,  1, NULL,      NULL)   -- резервний, не закріплений за точкою
) AS v(sensor_code, sensor_type, resolution, is_online, point_code, last_calibrated)
LEFT JOIN dbo.access_points ap ON ap.point_code = v.point_code;
GO
 
-- 4.7 Біометричні профілі (1:1 з працівником)
IF NOT EXISTS (SELECT 1 FROM dbo.biometric_profiles)
INSERT INTO dbo.biometric_profiles (employee_id, status, updated_at)
SELECT u.id, v.status, v.updated_at
FROM (VALUES
    (N'p.ivanenko',   N'active',  CAST('2026-09-01T09:10:00' AS DATETIME2(0))),
    (N'o.petrenko',   N'active',  CAST('2026-09-03T11:25:00' AS DATETIME2(0))),
    (N'i.sydorenko',  N'active',  CAST('2026-09-05T14:40:00' AS DATETIME2(0))),
    (N'h.kovalenko',  N'pending', CAST('2026-10-12T08:05:00' AS DATETIME2(0))),
    (N'o.bondarchuk', N'blocked', CAST('2026-10-28T16:50:00' AS DATETIME2(0)))
) AS v(login, status, updated_at)
JOIN dbo.users u ON u.login = v.login;
GO
 
-- 4.8 Біометричні шаблони (композиція: мінімум один на профіль)
IF NOT EXISTS (SELECT 1 FROM dbo.biometric_templates)
INSERT INTO dbo.biometric_templates (profile_id, biometry_type, template_data, quality_score, is_encrypted)
SELECT bp.id, v.biometry_type, CONVERT(VARBINARY(MAX), v.payload), v.quality_score, v.is_encrypted
FROM (VALUES
    (N'p.ivanenko',   N'fingerprint', N'TPL-FP-IVN-001', CAST(96.40 AS DECIMAL(5,2)), 1),
    (N'p.ivanenko',   N'face',        N'TPL-FC-IVN-002', CAST(91.75 AS DECIMAL(5,2)), 1),
    (N'o.petrenko',   N'fingerprint', N'TPL-FP-PTR-001', CAST(88.20 AS DECIMAL(5,2)), 1),
    (N'o.petrenko',   N'iris',        N'TPL-IR-PTR-002', CAST(97.10 AS DECIMAL(5,2)), 1),
    (N'i.sydorenko',  N'fingerprint', N'TPL-FP-SYD-001', CAST(93.55 AS DECIMAL(5,2)), 1),
    (N'h.kovalenko',  N'face',        N'TPL-FC-KVL-001', CAST(72.30 AS DECIMAL(5,2)), 1),
    (N'o.bondarchuk', N'fingerprint', N'TPL-FP-BND-001', CAST(85.90 AS DECIMAL(5,2)), 1),
    (N'o.bondarchuk', N'voice',       N'TPL-VC-BND-002', CAST(79.45 AS DECIMAL(5,2)), 0)
) AS v(login, biometry_type, payload, quality_score, is_encrypted)
JOIN dbo.users u              ON u.login = v.login
JOIN dbo.biometric_profiles bp ON bp.employee_id = u.id;
GO
 
-- 4.9 PIN-коди
IF NOT EXISTS (SELECT 1 FROM dbo.pin_credentials)
INSERT INTO dbo.pin_credentials (employee_id, pin_hash, failed_attempts, is_locked)
SELECT u.id, v.pin_hash, v.failed_attempts, v.is_locked
FROM (VALUES
    (N'p.ivanenko',   N'PINHASH$1a2b3c', 0, 0),
    (N'o.petrenko',   N'PINHASH$4d5e6f', 1, 0),
    (N'i.sydorenko',  N'PINHASH$7g8h9i', 0, 0),
    (N'h.kovalenko',  N'PINHASH$0j1k2l', 2, 0),
    (N'o.bondarchuk', N'PINHASH$3m4n5o', 3, 1)
) AS v(login, pin_hash, failed_attempts, is_locked)
JOIN dbo.users u ON u.login = v.login;
GO
 
-- 4.10 Журнал подій верифікації
IF NOT EXISTS (SELECT 1 FROM dbo.verification_events)
INSERT INTO dbo.verification_events (event_time, success, match_level, decision, pin_used, employee_id, access_point_id, sensor_id)
SELECT v.event_time, v.success, v.match_level, v.decision, v.pin_used, u.id, ap.user_id, s.id
FROM (VALUES
    (CAST('2026-11-03T08:12:00' AS DATETIME2(0)), 1, CAST(98.20 AS DECIMAL(5,2)), N'approved',     0, N'p.ivanenko',   N'AP-001', N'SN-FP-01'),
    (CAST('2026-11-03T08:31:00' AS DATETIME2(0)), 1, CAST(96.05 AS DECIMAL(5,2)), N'approved',     0, N'o.petrenko',   N'AP-001', N'SN-FC-01'),
    (CAST('2026-11-03T09:02:00' AS DATETIME2(0)), 1, CAST(88.70 AS DECIMAL(5,2)), N'approved',     1, N'i.sydorenko',  N'AP-002', N'SN-FP-02'),
    (CAST('2026-11-03T09:15:00' AS DATETIME2(0)), 0, CAST(64.30 AS DECIMAL(5,2)), N'rejected',     0, N'h.kovalenko',  N'AP-002', N'SN-IR-01'),
    (CAST('2026-11-04T10:44:00' AS DATETIME2(0)), 0, CAST(82.10 AS DECIMAL(5,2)), N'pin_required', 1, N'o.bondarchuk', N'AP-001', N'SN-FP-01'),
    (CAST('2026-11-04T10:46:00' AS DATETIME2(0)), 0, CAST(82.10 AS DECIMAL(5,2)), N'rejected',     1, N'o.bondarchuk', N'AP-001', N'SN-FP-01'),
    (CAST('2026-11-05T07:58:00' AS DATETIME2(0)), 1, CAST(99.10 AS DECIMAL(5,2)), N'approved',     0, N'p.ivanenko',   N'AP-002', N'SN-IR-01'),
    (CAST('2026-11-05T12:20:00' AS DATETIME2(0)), 0, NULL,                        N'cancelled',    0, N'h.kovalenko',  N'AP-003', N'SN-FC-02'),
    (CAST('2026-11-06T08:05:00' AS DATETIME2(0)), 1, CAST(95.00 AS DECIMAL(5,2)), N'approved',     0, N'i.sydorenko',  N'AP-001', N'SN-FC-01'),
    (CAST('2026-11-06T18:40:00' AS DATETIME2(0)), 0, CAST(45.80 AS DECIMAL(5,2)), N'rejected',     0, NULL,            N'AP-002', N'SN-FP-02'),
    (CAST('2026-11-07T09:11:00' AS DATETIME2(0)), 1, CAST(91.60 AS DECIMAL(5,2)), N'approved',     1, N'o.petrenko',   N'AP-002', N'SN-FP-02'),
    (CAST('2026-11-07T17:25:00' AS DATETIME2(0)), 1, CAST(97.35 AS DECIMAL(5,2)), N'approved',     0, N'p.ivanenko',   N'AP-001', N'SN-FP-01')
) AS v(event_time, success, match_level, decision, pin_used, login, point_code, sensor_code)
LEFT JOIN dbo.users u          ON u.login = v.login
LEFT JOIN dbo.access_points ap ON ap.point_code = v.point_code
LEFT JOIN dbo.sensor_devices s ON s.sensor_code = v.sensor_code;
GO
 
/* =====================================================================
   5. ПРЕДСТАВЛЕННЯ (зручна вибірка журналу)
   ===================================================================== */
IF OBJECT_ID('dbo.vw_VerificationLog', 'V') IS NOT NULL
    DROP VIEW dbo.vw_VerificationLog;
GO
CREATE VIEW dbo.vw_VerificationLog
AS
SELECT  e.id            AS event_id,
        e.event_time,
        u.full_name     AS employee_name,
        emp.position,
        ap.point_code,
        ap.location,
        s.sensor_code,
        s.sensor_type,
        e.match_level,
        e.pin_used,
        e.decision,
        e.success
FROM    dbo.verification_events e
LEFT JOIN dbo.employees      emp ON emp.user_id = e.employee_id
LEFT JOIN dbo.users          u   ON u.id        = e.employee_id
LEFT JOIN dbo.access_points  ap  ON ap.user_id  = e.access_point_id
LEFT JOIN dbo.sensor_devices s   ON s.id        = e.sensor_id;
GO
 
/* =====================================================================
   6. ПЕРЕВІРКА РОЗГОРТАННЯ
   ===================================================================== */
-- SELECT name FROM sys.tables WHERE schema_id = SCHEMA_ID('dbo') ORDER BY name;
-- SELECT 'users' AS t, COUNT(*) AS cnt FROM dbo.users
-- UNION ALL SELECT 'employees',           COUNT(*) FROM dbo.employees
-- UNION ALL SELECT 'administrators',      COUNT(*) FROM dbo.administrators
-- UNION ALL SELECT 'security_auditors',   COUNT(*) FROM dbo.security_auditors
-- UNION ALL SELECT 'access_points',       COUNT(*) FROM dbo.access_points
-- UNION ALL SELECT 'sensor_devices',      COUNT(*) FROM dbo.sensor_devices
-- UNION ALL SELECT 'biometric_profiles',  COUNT(*) FROM dbo.biometric_profiles
-- UNION ALL SELECT 'biometric_templates', COUNT(*) FROM dbo.biometric_templates
-- UNION ALL SELECT 'pin_credentials',     COUNT(*) FROM dbo.pin_credentials
-- UNION ALL SELECT 'verification_events', COUNT(*) FROM dbo.verification_events;
-- SELECT * FROM dbo.vw_VerificationLog ORDER BY event_time DESC;