CREATE OR ALTER PROCEDURE GetTotaalFietsersSinds
    @CountingPointName NVARCHAR(100),
    @Period NVARCHAR(10)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @StartDate DATE;
    DECLARE @Today DATE = CAST(GETDATE() AS DATE);

    -- Bepaal de startdatum op basis van de periode
    SET @StartDate = CASE @Period
        WHEN 'day'   THEN @Today
        WHEN 'week'  THEN DATEADD(DAY, 1 - DATEPART(WEEKDAY, @Today), @Today)
        WHEN 'month' THEN DATEFROMPARTS(YEAR(@Today), MONTH(@Today), 1)
        WHEN 'year'  THEN DATEFROMPARTS(YEAR(@Today), 1, 1)
        ELSE @Today
    END;

    -- Haal het totaal aantal fietsers op
    SELECT
        ISNULL(SUM(fc.total_counts), 0) AS total_cyclists,
        @Period AS period,
        @StartDate AS start_date,
        @Today AS report_date
    FROM FactCountings fc
    INNER JOIN DimCountingPoint dcp
        ON fc.counting_point_key = dcp.counting_point_key
    WHERE dcp.counting_point_name = @CountingPointName
        AND fc.date_key >= CAST(FORMAT(@StartDate, 'yyyyMMdd') AS INT);
END;
GO