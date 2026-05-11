CREATE OR ALTER PROCEDURE GetWindData
    @WeatherStationName NVARCHAR(100),
    @Date DATE
AS
BEGIN
    SET NOCOUNT ON;

    IF @Date > CAST(GETDATE() AS DATE)
    BEGIN
        THROW 50002, 'Datum ligt in de toekomst. Alleen historische data is beschikbaar.', 1;
    END;

    DECLARE @DateKey INT = CAST(FORMAT(@Date, 'yyyyMMdd') AS INT);

    SELECT
        ISNULL(fm.WindSpeed10m, 0)    AS WindSpeed10m,
        ISNULL(fm.WindGustsSpeed, 0)  AS WindGustsSpeed,
        @Date                          AS measured_date,
        dws.Name                       AS weather_station_name
    FROM FactMeteo fm
    INNER JOIN DimWeatherStation dws
        ON fm.WeatherStationKey = dws.WeatherStationKey
    WHERE LOWER(dws.Name) = LOWER(@WeatherStationName)
        AND fm.DateKey = @DateKey;
END;
