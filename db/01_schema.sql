SET NOCOUNT ON;

IF DB_ID(N'GrandVistaDB') IS NULL
BEGIN
    CREATE DATABASE GrandVistaDB;
END
GO

USE GrandVistaDB;
GO

CREATE TABLE dbo.Roles (
    RoleID INT IDENTITY(1,1) PRIMARY KEY,
    RoleName NVARCHAR(30) NOT NULL UNIQUE
        CHECK (RoleName IN (N'Customer', N'Staff', N'Admin'))
);

CREATE TABLE dbo.Users (
    UserID INT IDENTITY(1,1) PRIMARY KEY,
    RoleID INT NOT NULL,
    Username NVARCHAR(60) NOT NULL UNIQUE,
    PasswordHash NVARCHAR(255) NOT NULL,
    IsActive BIT NOT NULL DEFAULT 1,
    CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT FK_Users_Roles FOREIGN KEY (RoleID) REFERENCES dbo.Roles(RoleID)
);

CREATE TABLE dbo.Customer_Profile (
    CustomerID INT IDENTITY(1,1) PRIMARY KEY,
    UserID INT NOT NULL UNIQUE,
    FullName NVARCHAR(120) NOT NULL,
    Email NVARCHAR(150) NOT NULL UNIQUE,
    Phone NVARCHAR(30) NOT NULL,
    CONSTRAINT FK_Customer_Users FOREIGN KEY (UserID) REFERENCES dbo.Users(UserID)
);

CREATE TABLE dbo.Staff_Profile (
    StaffID INT IDENTITY(1,1) PRIMARY KEY,
    UserID INT NOT NULL UNIQUE,
    FullName NVARCHAR(120) NOT NULL,
    Department NVARCHAR(80) NOT NULL,
    Shift NVARCHAR(40) NOT NULL,
    CONSTRAINT FK_Staff_Users FOREIGN KEY (UserID) REFERENCES dbo.Users(UserID)
);

CREATE TABLE dbo.Room_Type (
    RoomTypeID INT IDENTITY(1,1) PRIMARY KEY,
    TypeName NVARCHAR(60) NOT NULL UNIQUE,
    NightlyRate DECIMAL(10,2) NOT NULL CHECK (NightlyRate > 0),
    MaxGuests INT NOT NULL CHECK (MaxGuests > 0),
    BedType NVARCHAR(60) NOT NULL,
    Description NVARCHAR(500) NULL,
    IsActive BIT NOT NULL DEFAULT 1
);

CREATE TABLE dbo.Room (
    RoomID INT IDENTITY(1,1) PRIMARY KEY,
    RoomTypeID INT NOT NULL,
    RoomNumber NVARCHAR(20) NOT NULL UNIQUE,
    FloorNo INT NOT NULL CHECK (FloorNo > 0),
    Status NVARCHAR(20) NOT NULL DEFAULT N'Available'
        CHECK (Status IN (N'Available', N'Occupied', N'Maintenance', N'Inactive')),
    Description NVARCHAR(400) NULL,
    CONSTRAINT FK_Room_RoomType FOREIGN KEY (RoomTypeID) REFERENCES dbo.Room_Type(RoomTypeID)
);

CREATE TABLE dbo.Reservation (
    ReservationID INT IDENTITY(1,1) PRIMARY KEY,
    BookingRef NVARCHAR(30) NOT NULL UNIQUE,
    CustomerID INT NOT NULL,
    RoomID INT NOT NULL,
    CheckInDate DATE NOT NULL,
    CheckOutDate DATE NOT NULL,
    ActualCheckIn DATETIME2 NULL,
    ActualCheckOut DATETIME2 NULL,
    NumGuests INT NOT NULL CHECK (NumGuests > 0),
    TotalAmount DECIMAL(10,2) NOT NULL CHECK (TotalAmount >= 0),
    Status NVARCHAR(20) NOT NULL DEFAULT N'Pending'
        CHECK (Status IN (N'Pending', N'Confirmed', N'Checked-In', N'Checked-Out', N'Cancelled')),
    CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT FK_Reservation_Customer FOREIGN KEY (CustomerID) REFERENCES dbo.Customer_Profile(CustomerID),
    CONSTRAINT FK_Reservation_Room FOREIGN KEY (RoomID) REFERENCES dbo.Room(RoomID),
    CONSTRAINT CK_Reservation_Dates CHECK (CheckOutDate > CheckInDate)
);

CREATE TABLE dbo.Payment (
    PaymentID INT IDENTITY(1,1) PRIMARY KEY,
    ReservationID INT NOT NULL,
    Amount DECIMAL(10,2) NOT NULL CHECK (Amount >= 0),
    Method NVARCHAR(30) NOT NULL
        CHECK (Method IN (N'Cash', N'Card', N'Online Transfer')),
    Status NVARCHAR(20) NOT NULL DEFAULT N'Pending'
        CHECK (Status IN (N'Pending', N'Paid', N'Refunded')),
    PaidAt DATETIME2 NULL,
    CONSTRAINT FK_Payment_Reservation FOREIGN KEY (ReservationID)
        REFERENCES dbo.Reservation(ReservationID) ON DELETE CASCADE
);

CREATE TABLE dbo.Audit_Log (
    AuditID INT IDENTITY(1,1) PRIMARY KEY,
    UserID INT NULL,
    Action NVARCHAR(80) NOT NULL,
    EntityName NVARCHAR(60) NOT NULL,
    RecordID NVARCHAR(60) NULL,
    Details NVARCHAR(500) NULL,
    CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT FK_Audit_Users FOREIGN KEY (UserID) REFERENCES dbo.Users(UserID)
);
GO

CREATE INDEX IX_Reservation_Dates_Status ON dbo.Reservation(CheckInDate, CheckOutDate, Status);
CREATE INDEX IX_Payment_ReservationID ON dbo.Payment(ReservationID);
CREATE INDEX IX_Audit_CreatedAt ON dbo.Audit_Log(CreatedAt DESC);
GO
