USE DEPI_DWH;
GO

CREATE OR ALTER PROCEDURE Populate_DimTime
AS
BEGIN
    SET NOCOUNT ON;

    BEGIN TRANSACTION;

    DECLARE @Hour INT = 0;
    DECLARE @Minute INT;

    WHILE @Hour < 24
    BEGIN
        SET @Minute = 0;

        WHILE @Minute < 60
        BEGIN
            INSERT INTO DimTime
            VALUES (
                @Hour * 100 + @Minute, -- time_key
                TIMEFROMPARTS(@Hour, @Minute, 0, 0, 0), -- fulltime
                @Hour, -- hour
                @Minute, -- minute
                CASE WHEN @Hour < 12 THEN 'AM' ELSE 'PM' END, -- AM_PM
                CASE 
                    WHEN @Hour = 0 THEN 12
                    WHEN @Hour > 12 THEN @Hour - 12 -- hour12
                    ELSE @Hour
                END
            );

            SET @Minute += 1;
        END

        SET @Hour += 1;
    END

    COMMIT; -- End Transact
END
GO

EXEC Populate_DimTime;
