CREATE OR ALTER PROCEDURE GetBlueBikesStats
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Today DATE = CAST(GETDATE() AS DATE);
    DECLARE @SevenDaysAgo DATE = DATEADD(DAY, -7, @Today);
    DECLARE @SevenDaysAgoKey INT = CAST(FORMAT(@SevenDaysAgo, 'yyyyMMdd') AS INT);

    SELECT
        dbl.name AS station_name,
        ISNULL(MIN(fbbc.total_bikes_available), 0) AS min_bikes_available,
        ISNULL(MAX(fbbc.total_bikes_available), 0) AS max_bikes_available,
        @SevenDaysAgo AS start_date,
        @Today AS report_date
    FROM FactBlueBikeCounts fbbc
    INNER JOIN DimBlueBikeLocation dbl
        ON fbbc.blue_bikes_location_key = dbl.blue_bikes_location_key
    WHERE fbbc.date_key >= @SevenDaysAgoKey
    GROUP BY dbl.name
    ORDER BY dbl.name;
END;
GO