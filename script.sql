CREATE TABLE ServerConnections (
    ID INT IDENTITY(1,1) PRIMARY KEY,
    Source_IP VARCHAR(50),
    Source_NAT VARCHAR(50),
    Source_Env NVARCHAR(50),
    Source_Name NVARCHAR(200),
    Dest_IP VARCHAR(50),
    Dest_NAT VARCHAR(50),
    Dest_Env NVARCHAR(50),
    Dest_Name NVARCHAR(200),
    Port INT,
    Purpose NVARCHAR(MAX),
    Expiry_Date DATE,
    Created_At DATETIME DEFAULT GETDATE()
);