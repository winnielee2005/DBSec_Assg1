SET NOCOUNT ON;
USE GrandVistaDB;
GO

-- 1. Create least-privilege database role for Staff / Flask app queries
IF DATABASE_PRINCIPAL_ID(N'GrandVista_Staff_Role') IS NULL
BEGIN
    CREATE ROLE GrandVista_Staff_Role;
END
GO

-- 2. Grant operational access (no schema edits, no direct Roles/Users/Staff_Profile writes)
GRANT SELECT, INSERT, UPDATE ON dbo.Reservation TO GrandVista_Staff_Role;
GRANT SELECT, INSERT, UPDATE ON dbo.Payment TO GrandVista_Staff_Role;
GRANT SELECT, INSERT, UPDATE ON dbo.Customer_Profile TO GrandVista_Staff_Role;
GRANT SELECT ON dbo.Room TO GrandVista_Staff_Role;
GRANT UPDATE (Status) ON dbo.Room TO GrandVista_Staff_Role;
GRANT SELECT ON dbo.Room_Type TO GrandVista_Staff_Role;

-- 3. Audit_Log: allow appending and reading, block deletes and DDL tampering
GRANT SELECT, INSERT ON dbo.Audit_Log TO GrandVista_Staff_Role;
DENY DELETE, UPDATE, ALTER ON dbo.Audit_Log TO GrandVista_Staff_Role;
DENY ALTER, CONTROL, TAKE OWNERSHIP ON DATABASE::GrandVistaDB TO GrandVista_Staff_Role;
GO

-- 4. Insert a baseline audit entry for evidence (linked to staff1 if present)
DECLARE @StaffUserID INT = (SELECT TOP 1 UserID FROM dbo.Users WHERE Username = N'staff1');

IF NOT EXISTS (SELECT 1 FROM dbo.Audit_Log WHERE Action = N'BASELINE_SECURITY_SETUP')
BEGIN
    INSERT INTO dbo.Audit_Log (UserID, Action, EntityName, RecordID, Details)
    VALUES (
        @StaffUserID,
        N'BASELINE_SECURITY_SETUP',
        N'DatabaseRole',
        N'GrandVista_Staff_Role',
        N'Configured least-privilege permissions and denied Audit_Log tampering'
    );
END
GO

-- 5. Verification A: Effective role permissions (for 02_staff_role_permissions.png)
SELECT
    dp.name AS RoleName,
    p.permission_name,
    p.state_desc,
    OBJECT_SCHEMA_NAME(p.major_id) + '.' + OBJECT_NAME(p.major_id) AS ObjectName
FROM sys.database_permissions p
JOIN sys.database_principals dp ON p.grantee_principal_id = dp.principal_id
WHERE dp.name = N'GrandVista_Staff_Role'
ORDER BY ObjectName, p.permission_name;

-- 6. Verification B: Audit_Log entries (for 03_audit_log_entries.png)
SELECT AuditID, UserID, Action, EntityName, RecordID, Details, CreatedAt
FROM dbo.Audit_Log
ORDER BY AuditID DESC;
GO
