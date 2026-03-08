CREATE DATABASE DEPI_DWH;
GO
USE DEPI_DWH;
GO

-- Start opnieuw door eerst alle tabellen te verwijderen indien ze al bestaan, een leeg startpunt is makkelijker om mee te werken

IF OBJECT_ID('FactCountings', 'U') IS NOT NULL DROP TABLE FactCountings;
IF OBJECT_ID('FactBikeKilometersEmployee', 'U') IS NOT NULL DROP TABLE FactBikeKilometersEmployee;
IF OBJECT_ID('FactBlueBikeCounts', 'U') IS NOT NULL DROP TABLE FactBlueBikeCounts;
IF OBJECT_ID('FactDepartementHeadCount', 'U') IS NOT NULL DROP TABLE FactDepartementHeadCount;
IF OBJECT_ID('FactMeteo', 'U') IS NOT NULL DROP TABLE FactMeteo;
IF OBJECT_ID('DimCountingPoint', 'U') IS NOT NULL DROP TABLE DimCountingPoint;
IF OBJECT_ID('DimEmployee', 'U') IS NOT NULL DROP TABLE DimEmployee;
IF OBJECT_ID('DimBlueBikeLocation', 'U') IS NOT NULL DROP TABLE DimBlueBikeLocation;
IF OBJECT_ID('DimDepartement', 'U') IS NOT NULL DROP TABLE DimDepartement;
IF OBJECT_ID('DimWeatherStation', 'U') IS NOT NULL DROP TABLE DimWeatherStation;
IF OBJECT_ID('DimTransportMode', 'U') IS NOT NULL DROP TABLE DimTransportMode;
IF OBJECT_ID('DimLocation', 'U') IS NOT NULL DROP TABLE DimLocation;
IF OBJECT_ID('DimTime', 'U') IS NOT NULL DROP TABLE DimTime;
IF OBJECT_ID('DimDate', 'U') IS NOT NULL DROP TABLE DimDate;
GO

-- DimTables
CREATE TABLE DimDate (
    date_key INT PRIMARY KEY,
    day_of_month INT,
    english_dayname_of_week NVARCHAR(10),
    dutch_dayname_of_week NVARCHAR(10),
    day_of_week INT,
    day_of_week_month INT,
    day_of_week_year INT,
    day_of_quarter INT,
    day_of_year INT,
    week_of_month INT,
    week_of_quarter INT,
    week_of_year INT,
    month INT,
    english_month_name NVARCHAR(10),
    dutch_month_name NVARCHAR(10),
    month_of_quarter INT,
    quarter_name NVARCHAR(20),
    year INT,
    month_year INT,
    MMYYYY INT,
    is_holiday BIT
);
GO

CREATE TABLE DimTime (
    time_key INT PRIMARY KEY,
    fulltime TIME,
    hour INT,
    minute INT,
    AM_PM NVARCHAR(2),
    hour12 INT
);
GO

CREATE TABLE DimLocation (
    location_key INT PRIMARY KEY,
    latitude FLOAT,
    longitude FLOAT,
    postal_code INT,
    municipality NVARCHAR(100),
    main_municipality NVARCHAR(100),
    province NVARCHAR(100)
);
GO

CREATE TABLE DimTransportMode (
    transport_mode_key INT PRIMARY KEY,
    transport_mode_name NVARCHAR(50),
    emission_of_co2_per_km FLOAT
);
GO

CREATE TABLE DimWeatherStation (
    WeatherStationKey INT PRIMARY KEY,
    Name NVARCHAR(50),
    Point NVARCHAR(100),
    location_key INT NOT NULL,
    Altitude FLOAT,

    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);
GO

CREATE TABLE DimDepartement (
    departement_key INT PRIMARY KEY,
    entity NVARCHAR(10)
);
GO

CREATE TABLE DimBlueBikeLocation (
    blue_bikes_location_key INT PRIMARY KEY,
    location_key INT NOT NULL,
    slot_type NVARCHAR(50),
    location_name NVARCHAR(50),
    location_description NVARCHAR(200),

    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);
GO

CREATE TABLE DimEmployee (
    employee_key INT PRIMARY KEY,
    entity NVARCHAR(10),
    head_campus NVARCHAR(50)
);
GO

CREATE TABLE DimCountingPoint (
    counting_point_key INT PRIMARY KEY,
    counting_point_name NVARCHAR(50),
    location_key INT NOT NULL,
    first_data NVARCHAR(50),
    granularity FLOAT,
    directional FLOAT,
    direction_name NVARCHAR(10),
    direction_name_in NVARCHAR(10),
    direction_name_out NVARCHAR(10),
    domain_id INT,
    domain_name NVARCHAR(50),
    description NVARCHAR(200),

    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);
GO

-- FactTables
CREATE TABLE FactMeteo (
    DateKey INT NOT NULL,
    TimeKey INT NOT NULL,
    WeatherStationKey INT NOT NULL,
    PrecipQuantity INT,
    TempAvg FLOAT,
    TempMax FLOAT,
    TempMin FLOAT,
    TempGrassPt100Avg FLOAT,
    TempSoilAvg FLOAT,
    TempSoilAvg5cm FLOAT,
    TempSoilAvg10cm FLOAT,
    TempSoilAvg20cm FLOAT,
    TempSoilAvg50cm FLOAT,
    WindSpeed10m FLOAT,
    WindSpeedAvg30m FLOAT,
    WindGustsSpeed FLOAT,
    HumidityRelShelterAvg FLOAT,
    Pressure FLOAT,
    SunDuration TIME,
    ShortWaveFromSkyAvg FLOAT,
    SunIntAvg FLOAT,

    PRIMARY KEY (DateKey, TimeKey, WeatherStationKey),
    FOREIGN KEY (DateKey) REFERENCES DimDate(date_key),
    FOREIGN KEY (TimeKey) REFERENCES DimTime(time_key),
    FOREIGN KEY (WeatherStationKey) REFERENCES DimWeatherStation(WeatherStationKey)
);
GO

CREATE TABLE FactDepartementHeadCount (
    date_key INT NOT NULL,
    departement_key INT NOT NULL,
    count INT,

    PRIMARY KEY (date_key, departement_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (departement_key) REFERENCES DimDepartement(departement_key)
);
GO

CREATE TABLE FactBlueBikeCounts (
    date_key INT NOT NULL,
    time_key INT NOT NULL,
    blue_bikes_location_key INT NOT NULL,
    blue_bikes_available INT,
    e_bikes_available INT,
    total_bikes_available INT,

    PRIMARY KEY (blue_bikes_location_key, date_key, time_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (time_key) REFERENCES DimTime(time_key),
    FOREIGN KEY (blue_bikes_location_key) REFERENCES DimBlueBikeLocation(blue_bikes_location_key)
);
GO

CREATE TABLE FactBikeKilometersEmployee (
    employee_key INT NOT NULL,
    departement_key INT NOT NULL,
    date_key INT NOT NULL,
    location_key INT NOT NULL,
    transport_mode_key INT NOT NULL,
    total_kilometers INT,

    PRIMARY KEY (employee_key, departement_key, date_key, location_key, transport_mode_key),
    FOREIGN KEY (employee_key) REFERENCES DimEmployee(employee_key),
    FOREIGN KEY (departement_key) REFERENCES DimDepartement(departement_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key),
    FOREIGN KEY (transport_mode_key) REFERENCES DimTransportMode(transport_mode_key)
);
GO


CREATE TABLE FactCountings (
    counting_point_key INT NOT NULL,
    date_key INT NOT NULL,
    direction_in_counts INT,
    direction_out_counts INT,
    total_counts INT,

    PRIMARY KEY (counting_point_key, date_key),
    FOREIGN KEY (counting_point_key) REFERENCES DimCountingPoint(counting_point_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key)
);
GO