CREATE OR ALTER PROCEDURE Populate_DimTime
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @hour INT = 0;
    DECLARE @minute INT;

    WHILE @hour < 24
    BEGIN
        SET @minute = 0;

        WHILE @minute < 60
        BEGIN
            -- Vervangt de 'INSERT IGNORE' door een IF NOT EXISTS check
            IF NOT EXISTS (SELECT 1 FROM DimTime WHERE time_key = @hour * 100 + @minute)
            BEGIN
                INSERT INTO DimTime (time_key, fulltime, hour, minute, AM_PM, hour12)
                VALUES (
                    @hour * 100 + @minute,
                    TIMEFROMPARTS(@hour, @minute, 0, 0, 0),
                    @hour,
                    @minute,
                    CASE WHEN @hour < 12 THEN 'AM' ELSE 'PM' END,
                    CASE
                        WHEN @hour = 0 THEN 12
                        WHEN @hour > 12 THEN @hour - 12
                        ELSE @hour
                    END
                );
            END

            SET @minute = @minute + 1;
        END

        SET @hour = @hour + 1;
    END
END;
GO