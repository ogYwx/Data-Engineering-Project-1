CREATE PROCEDURE Populate_DimTime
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
            INSERT INTO DimTime
            VALUES (
                @hour * 100 + @minute,                          -- time_key
                TIMEFROMPARTS(@hour, @minute, 0, 0, 0),         -- fulltime
                @hour,                                          -- hour
                @minute,                                        -- minute
                CASE WHEN @hour < 12 THEN 'AM' ELSE 'PM' END,   -- AM_PM
                CASE
                    WHEN @hour = 0 THEN 12
                    WHEN @hour > 12 THEN @hour - 12             -- hour12
                    ELSE @hour
                END
            );

            SET @minute = @minute + 1;
        END

        SET @hour = @hour + 1;
    END

END;