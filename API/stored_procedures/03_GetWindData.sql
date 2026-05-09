CREATE OR ALTER PROCEDURE GetWindData
    @WeatherStationName NVARCHAR(100),
    @Date DATE
AS
BEGIN
    SET NOCOUNT ON;

    -- Controleer of de datum niet in de toekomst ligt
    IF @Date > CAST(GETDATE() AS DATE)
    BEGIN
        THROW 50002, 'Datum ligt in de toekomst. Alleen historische data is beschikbaar.', 1;
    END;

    DECLARE @DateKey INT = CAST(FORMAT(@Date, 'yyyyMMdd') AS INT);

    SELECT
        fm.WindSpeed10m,
        fm.WindGustsSpeed,
        @Date AS measured_date,
        dws.Name AS weather_station_name
    FROM FactMeteo fm
    INNER JOIN DimWeatherStation dws
        ON fm.WeatherStationKey = dws.WeatherStationKey
    WHERE dws.Name = @WeatherStationName
        AND fm.DateKey = @DateKey;
END;
GO