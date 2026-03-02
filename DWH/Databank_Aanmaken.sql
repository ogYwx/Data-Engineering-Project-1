CREATE DATABASE DEPI_DWH;
USE DEPI_DWH;

-- DimTables
IF OBJECT_ID('DimDate', 'U') IS NOT NULL
    TRUNCATE TABLE DimDate
CREATE TABLE DimDate (
    date_key INT PRIMARY KEY,
    fulldate_alternate_key INT IDENTITY(1,1),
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

IF OBJECT_ID('DimTime', 'U') IS NOT NULL
    TRUNCATE TABLE DimTime
CREATE TABLE DimTime (
    time_key INT PRIMARY KEY,
    fulltime TIME,
    hour INT,
    minute INT,
    AM_PM NVARCHAR(2),
    hour12 INT
);

IF OBJECT_ID('DimLocation', 'U') IS NOT NULL
    TRUNCATE TABLE DimLocation
CREATE TABLE DimLocation (
    location_key INT PRIMARY KEY,
    location_id INT IDENTITY(1,1),
    longitude FLOAT,
    latitude FLOAT,
    country NVARCHAR(100),
    city NVARCHAR(100),
    street NVARCHAR(100),
    house_number INT,
    postal_code INT
);

IF OBJECT_ID('DimTransportMode', 'U') IS NOT NULL
    TRUNCATE TABLE DimTransportMode
CREATE TABLE DimTransportMode (
    transport_mode_key INT PRIMARY KEY,
    transport_mode_id INT IDENTITY(1,1),
    transport_mode_name NVARCHAR(50),
    emission_of_co2_per_km FLOAT
);

IF OBJECT_ID('DimWeatherStation', 'U') IS NOT NULL
    TRUNCATE TABLE DimWeatherStation
CREATE TABLE DimWeatherStation (
    WeatherStationKey INT PRIMARY KEY,
    WeatherStationID INT IDENTITY(1,1),
    Name NVARCHAR(50),
    Point NVARCHAR(100),
    Latitude FLOAT,
    Longitude FLOAT,
    Altitude FLOAT
);

IF OBJECT_ID('DimDepartement', 'U') IS NOT NULL
    TRUNCATE TABLE DimDepartement
CREATE TABLE DimDepartement (
    departement_key INT PRIMARY KEY,
    departement_id INT IDENTITY(1,1),
    entity NVARCHAR(10)
);

IF OBJECT_ID('DimBlueBikeLocation', 'U') IS NOT NULL
    TRUNCATE TABLE DimBlueBikeLocation
CREATE TABLE DimBlueBikeLocation (
    blue_bikes_location_key INT PRIMARY KEY,
    location_key INT,
    slot_type NVARCHAR(50),
    location_name NVARCHAR(50),
    location_description NVARCHAR(200),

    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);

IF OBJECT_ID('DimEmployee', 'U') IS NOT NULL
    TRUNCATE TABLE DimEmployee
CREATE TABLE DimEmployee (
    employee_key INT PRIMARY KEY,
    employee_id INT IDENTITY(1,1),
    entity NVARCHAR(10),
    head_campus NVARCHAR(50)
);

IF OBJECT_ID('DimCountingPoint', 'U') IS NOT NULL
    TRUNCATE TABLE DimCountingPoint
CREATE TABLE DimCountingPoint (
    counting_point_key INT PRIMARY KEY,
    counting_point_id INT IDENTITY(1,1),
    counting_point_name NVARCHAR(50),
    latitude FLOAT,
    longitude FLOAT,
    first_data NVARCHAR(50),
    granularity FLOAT,
    directional FLOAT,
    direction_name NVARCHAR(10),
    direction_name_in NVARCHAR(10),
    direction_name_out NVARCHAR(10),
    domain_id INT,
    domain_name NVARCHAR(50),
    description NVARCHAR(200),
    postal_code INT,
    municipality NVARCHAR(50),
    main_municipality NVARCHAR(50),
    province NVARCHAR(50)
);

-- FactTables
IF OBJECT_ID('FactMeteo', 'U') IS NOT NULL
    TRUNCATE TABLE FactMeteo
CREATE TABLE FactMeteo (
    MeteoKey INT PRIMARY KEY,
    DateKey INT,
    TimeKey INT,
    WeatherStationKey INT,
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


    FOREIGN KEY (DateKey) REFERENCES DimDate(date_key),
    FOREIGN KEY (TimeKey) REFERENCES DimTime(time_key),
    FOREIGN KEY (WeatherStationKey) REFERENCES DimWeatherStation(WeatherStationKey)
);

IF OBJECT_ID('FactDepartementHeadCount', 'U') IS NOT NULL
    TRUNCATE TABLE FactDepartementHeadCount
CREATE TABLE FactDepartementHeadCount (
    departement_head_count_key INT PRIMARY KEY,
    date_key INT,
    departement_key INT,
    count INT,

    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (departement_key) REFERENCES DimDepartement(departement_key)
);

IF OBJECT_ID('FactBlueBikeCounts', 'U') IS NOT NULL
    TRUNCATE TABLE FactBlueBikeCounts
CREATE TABLE FactBlueBikeCounts (
    blue_bikes_counts_key INT PRIMARY KEY,
    location_key INT,
    date_key INT,
    time_key INT,
    blue_bikes_location_key INT,
    amount_available INT,

    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (time_key) REFERENCES DimTime(time_key),
    FOREIGN KEY (blue_bikes_location_key) REFERENCES DimBlueBikeLocation(blue_bikes_location_key)
);

IF OBJECT_ID('FactBikeKilometersEmployee', 'U') IS NOT NULL
    TRUNCATE TABLE FactBikeKilometersEmployee
CREATE TABLE FactBikeKilometersEmployee (
    bike_kilometers_employee_key INT PRIMARY KEY,
    employee_key INT,
    departement_key INT,
    date_key INT,
    location_key INT,
    total_kilometers INT,

    FOREIGN KEY (employee_key) REFERENCES DimEmployee(employee_key),
    FOREIGN KEY (departement_key) REFERENCES DimDepartement(departement_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);

IF OBJECT_ID('FactCountings', 'U') IS NOT NULL
    TRUNCATE TABLE FactCountings
CREATE TABLE FactCountings (
    counting_point_key INT,
    date_key INT,
    direction_in_counts INT,
    direction_out_counts INT,
    total_counts INT,

    PRIMARY KEY (counting_point_key, date_key),
    FOREIGN KEY (counting_point_key) REFERENCES DimCountingPoint(counting_point_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key)
);