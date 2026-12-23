CREATE DATABASE GrandVistaDB;
GO

USE GrandVistaDB;
GO

-- 1. Customer Table
CREATE TABLE Customer (
    CustomerID INT IDENTITY(1,1) PRIMARY KEY,
    FullName NVARCHAR(100) NOT NULL,
    Email NVARCHAR(100) NOT NULL UNIQUE,
    Phone NVARCHAR(20) NOT NULL,
    PasswordHash NVARCHAR(255) NOT NULL,
    Role NVARCHAR(20) NOT NULL DEFAULT 'Customer',
    CreatedAt DATETIME NOT NULL DEFAULT GETDATE()
);

-- 2. Room_Type Table
CREATE TABLE Room_Type (
    RoomTypeID INT IDENTITY(1,1) PRIMARY KEY,
    TypeName NVARCHAR(50) NOT NULL,
    PricePerNight DECIMAL(10,2) NOT NULL,
    MaxGuests INT NOT NULL,
    BedType NVARCHAR(50) NOT NULL,
    Facilities NVARCHAR(255) NOT NULL,
    Description NVARCHAR(500) NOT NULL,
    ImageURL NVARCHAR(255) NULL
);

-- 3. Room Table
CREATE TABLE Room (
    RoomID INT IDENTITY(1,1) PRIMARY KEY,
    RoomNumber NVARCHAR(10) NOT NULL UNIQUE,
    RoomTypeID INT NOT NULL,
    Floor INT NOT NULL,
    RoomStatus NVARCHAR(20) NOT NULL DEFAULT 'Available',
    FOREIGN KEY (RoomTypeID) REFERENCES Room_Type(RoomTypeID)
);

-- 4. Reservation Table
CREATE TABLE Reservation (
    ReservationID INT IDENTITY(1,1) PRIMARY KEY,
    BookingRef NVARCHAR(20) NOT NULL UNIQUE,
    CustomerID INT NOT NULL,
    RoomID INT NOT NULL,
    CheckInDate DATE NOT NULL,
    CheckOutDate DATE NOT NULL,
    NumGuests INT NOT NULL,
    NumNights INT NOT NULL,
    TotalPrice DECIMAL(10,2) NOT NULL,
    Status NVARCHAR(20) NOT NULL DEFAULT 'Pending',
    CreatedAt DATETIME NOT NULL DEFAULT GETDATE(),
    FOREIGN KEY (CustomerID) REFERENCES Customer(CustomerID),
    FOREIGN KEY (RoomID) REFERENCES Room(RoomID)
);

-- Seed Room Types
INSERT INTO Room_Type (TypeName, PricePerNight, MaxGuests, BedType, Facilities, Description, ImageURL)
VALUES
('Standard', 150.00, 2, '1 Queen', 'Wi-Fi, TV, Air Conditioning', 'Cozy standard room ideal for solo travelers or couples.', 'https://images.unsplash.com/photo-1611892440504-42a792e24d32?w=600'),
('Deluxe', 250.00, 2, '1 King', 'Wi-Fi, Smart TV, Mini Bar, Bathtub', 'Spacious deluxe room with city views and modern amenities.', 'https://images.unsplash.com/photo-1590490360182-c33d57733427?w=600'),
('Executive Suite', 400.00, 3, '1 King', 'Wi-Fi, Smart TV, Bathtub, Lounge Area, Breakfast', 'Luxury suite featuring a separate living area and executive perks.', 'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?w=600'),
('Family Room', 350.00, 4, '2 Queen', 'Wi-Fi, TV, Mini Fridge, Kids Corner', 'Comfortable family room designed for up to four guests.', 'https://images.unsplash.com/photo-1566665797739-1674de7a421a?w=600');

-- Seed Individual Rooms
INSERT INTO Room (RoomNumber, RoomTypeID, Floor, RoomStatus)
VALUES
('101', 1, 1, 'Available'),
('102', 1, 1, 'Available'),
('201', 2, 2, 'Available'),
('301', 3, 3, 'Available'),
('302', 4, 3, 'Available');
GO