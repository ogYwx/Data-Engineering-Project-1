CREATE OR ALTER PROCEDURE GetTotaalFietsersOpDatum
    @CountingPointName NVARCHAR(100),
    @Date DATE
AS
BEGIN
    SET NOCOUNT ON;

    -- Controleer of de datum niet in de toekomst ligt
    IF @Date > CAST(GETDATE() AS DATE)
    BEGIN
        THROW 50001, 'Datum ligt in de toekomst. Alleen historische data is beschikbaar.', 1;
    END;

    DECLARE @DateKey INT = CAST(FORMAT(@Date, 'yyyyMMdd') AS INT);

    SELECT
        ISNULL(fc.total_counts, 0) AS total_cyclists,
        @Date AS query_date,
        dcp.counting_point_name,
        dd.dutch_dayname_of_week
    FROM FactCountings fc
    INNER JOIN DimCountingPoint dcp
        ON fc.counting_point_key = dcp.counting_point_key
    INNER JOIN DimDate dd
        ON fc.date_key = dd.date_key
    WHERE dcp.counting_point_name = @CountingPointName
        AND fc.date_key = @DateKey;
END;
GO