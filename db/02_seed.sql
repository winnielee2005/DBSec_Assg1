SET NOCOUNT ON;
USE GrandVistaDB;
GO

-- 1. Roles
IF NOT EXISTS (SELECT 1 FROM dbo.Roles WHERE RoleName = N'Customer')
    INSERT INTO dbo.Roles (RoleName) VALUES (N'Customer'), (N'Staff'), (N'Admin');
GO

-- 2. Users (placeholder hashes for local testing only)
DECLARE @CustRole INT = (SELECT RoleID FROM dbo.Roles WHERE RoleName = N'Customer');
DECLARE @StaffRole INT = (SELECT RoleID FROM dbo.Roles WHERE RoleName = N'Staff');
DECLARE @AdminRole INT = (SELECT RoleID FROM dbo.Roles WHERE RoleName = N'Admin');

IF NOT EXISTS (SELECT 1 FROM dbo.Users WHERE Username = N'guest1')
    INSERT INTO dbo.Users (RoleID, Username, PasswordHash)
    VALUES (@CustRole, N'guest1', N'DEV_PLACEHOLDER_HASH_GUEST1');

IF NOT EXISTS (SELECT 1 FROM dbo.Users WHERE Username = N'staff1')
    INSERT INTO dbo.Users (RoleID, Username, PasswordHash)
    VALUES (@StaffRole, N'staff1', N'scrypt:32768:8:1$KR5kvR20YyA8eb0M$b396cc150e863ade6a2905c00c8853934c638f3b33d39efb7d0a64bacae8d0b4dea590fc9051fe810153148f56c9a77b33ca772fcfb1b7bd14a6c4ba8b8b8f3e');

IF NOT EXISTS (SELECT 1 FROM dbo.Users WHERE Username = N'admin1')
    INSERT INTO dbo.Users (RoleID, Username, PasswordHash)
    VALUES (@AdminRole, N'admin1', N'DEV_PLACEHOLDER_HASH_ADMIN1');
GO

-- 3. Profiles
DECLARE @GuestUser INT = (SELECT UserID FROM dbo.Users WHERE Username = N'guest1');
DECLARE @StaffUser INT = (SELECT UserID FROM dbo.Users WHERE Username = N'staff1');

IF NOT EXISTS (SELECT 1 FROM dbo.Customer_Profile WHERE Email = N'guest1@example.com')
    INSERT INTO dbo.Customer_Profile (UserID, FullName, Email, Phone)
    VALUES (@GuestUser, N'Aisyah Rahman', N'guest1@example.com', N'+60123456789');

IF NOT EXISTS (SELECT 1 FROM dbo.Staff_Profile WHERE UserID = @StaffUser)
    INSERT INTO dbo.Staff_Profile (UserID, FullName, Department, Shift)
    VALUES (@StaffUser, N'Daniel Lim', N'Front Desk', N'Morning');
GO

-- 4. Room Types
IF NOT EXISTS (SELECT 1 FROM dbo.Room_Type WHERE TypeName = N'Deluxe King')
    INSERT INTO dbo.Room_Type (TypeName, NightlyRate, MaxGuests, BedType, Description)
    VALUES
        (N'Deluxe King', 320.00, 2, N'1 King Bed', N'City-view room with work desk'),
        (N'Family Suite', 580.00, 4, N'2 Queen Beds', N'Spacious suite for families');
GO

-- 5. Rooms
DECLARE @DeluxeID INT = (SELECT RoomTypeID FROM dbo.Room_Type WHERE TypeName = N'Deluxe King');
DECLARE @SuiteID  INT = (SELECT RoomTypeID FROM dbo.Room_Type WHERE TypeName = N'Family Suite');

IF NOT EXISTS (SELECT 1 FROM dbo.Room WHERE RoomNumber = N'101')
    INSERT INTO dbo.Room (RoomTypeID, RoomNumber, FloorNo, Status, Description)
    VALUES
        (@DeluxeID, N'101', 1, N'Available', N'Near elevator'),
        (@DeluxeID, N'102', 1, N'Available', N'Quiet corner'),
        (@SuiteID,  N'201', 2, N'Available', N'Connecting balcony');
GO

-- 6. Sample Reservation & Payment
DECLARE @CustID INT = (SELECT TOP 1 CustomerID FROM dbo.Customer_Profile ORDER BY CustomerID);
DECLARE @RoomID INT = (SELECT RoomID FROM dbo.Room WHERE RoomNumber = N'101');

IF NOT EXISTS (SELECT 1 FROM dbo.Reservation WHERE BookingRef = N'GV-2026-0001')
BEGIN
    INSERT INTO dbo.Reservation (
        BookingRef, CustomerID, RoomID, CheckInDate, CheckOutDate,
        NumGuests, TotalAmount, Status
    )
    VALUES (
        N'GV-2026-0001', @CustID, @RoomID,
        CAST(GETDATE() AS DATE), DATEADD(DAY, 2, CAST(GETDATE() AS DATE)),
        2, 640.00, N'Confirmed'
    );

    DECLARE @ResID INT = SCOPE_IDENTITY();
    INSERT INTO dbo.Payment (ReservationID, Amount, Method, Status)
    VALUES (@ResID, 640.00, N'Card', N'Pending');
END
GO
