IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = 'DEPI_DWH') CREATE DATABASE DEPI_DWH;
USE DEPI_DWH;

-- Drop tables if they exist
-- Fact Tables
IF OBJECT_ID('FactCountings', 'U') IS NOT NULL DROP TABLE FactCountings;
IF OBJECT_ID('FactBikeKilometersEmployee', 'U') IS NOT NULL DROP TABLE FactBikeKilometersEmployee;
IF OBJECT_ID('FactBlueBikeCounts', 'U') IS NOT NULL DROP TABLE FactBlueBikeCounts;
IF OBJECT_ID('FactDepartementHeadCount', 'U') IS NOT NULL DROP TABLE FactDepartementHeadCount;
IF OBJECT_ID('FactMeteo', 'U') IS NOT NULL DROP TABLE FactMeteo;
-- Dim Tables
IF OBJECT_ID('DimCountingPoint', 'U') IS NOT NULL DROP TABLE DimCountingPoint;
IF OBJECT_ID('DimEmployee', 'U') IS NOT NULL DROP TABLE DimEmployee;
IF OBJECT_ID('DimBlueBikeLocation', 'U') IS NOT NULL DROP TABLE DimBlueBikeLocation;
IF OBJECT_ID('DimDepartement', 'U') IS NOT NULL DROP TABLE DimDepartement;
IF OBJECT_ID('DimWeatherStation', 'U') IS NOT NULL DROP TABLE DimWeatherStation;
IF OBJECT_ID('DimTransportMode', 'U') IS NOT NULL DROP TABLE DimTransportMode;
IF OBJECT_ID('DimLocation', 'U') IS NOT NULL DROP TABLE DimLocation;
IF OBJECT_ID('DimTime', 'U') IS NOT NULL DROP TABLE DimTime;
IF OBJECT_ID('DimDate', 'U') IS NOT NULL DROP TABLE DimDate;


-- Create Dim Tables
CREATE TABLE DimDate (
    date_key INT PRIMARY KEY,
    day_of_month INT,
    english_dayname_of_week VARCHAR(10),
    dutch_dayname_of_week VARCHAR(10),
    day_of_week INT,
    day_of_week_month INT,
    day_of_week_year INT,
    day_of_quarter INT,
    day_of_year INT,
    week_of_month INT,
    week_of_quarter INT,
    week_of_year INT,
    month INT,
    english_month_name VARCHAR(10),
    dutch_month_name VARCHAR(10),
    month_of_quarter INT,
    quarter_name VARCHAR(20),
    year INT,
    month_year VARCHAR(8),
    MMYYYY INT,
    is_holiday BIT
);

CREATE TABLE DimTime (
    time_key INT PRIMARY KEY,
    fulltime TIME,
    hour INT,
    minute INT,
    AM_PM VARCHAR(2),
    hour12 INT
);

CREATE TABLE DimLocation (
    location_key INT PRIMARY KEY,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL,
    postal_code INT,
    municipality VARCHAR(100),
    main_municipality VARCHAR(100),
    province VARCHAR(100)
);

CREATE TABLE DimTransportMode (
    transport_mode_key INT PRIMARY KEY,
    transport_mode_name VARCHAR(50),
    emission_of_co2_per_km FLOAT
);

CREATE TABLE DimWeatherStation (
    WeatherStationKey VARCHAR(30) PRIMARY KEY,
    WeatherStationID INT,
    Name VARCHAR(50),
    Point VARCHAR(50),
    location_key INT NOT NULL,
    Altitude FLOAT,
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);

CREATE TABLE DimDepartement (
    departement_key INT PRIMARY KEY,
    entity VARCHAR(10)
);

CREATE TABLE DimBlueBikeLocation (
    blue_bikes_location_key INT PRIMARY KEY,
    location_key INT NOT NULL,
    slot_type VARCHAR(50),
    location_name VARCHAR(50),
    location_description VARCHAR(200),
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);

CREATE TABLE DimEmployee (
    employee_key INT PRIMARY KEY,
    entity VARCHAR(10),
    head_campus VARCHAR(50)
);

CREATE TABLE DimCountingPoint (
    counting_point_key INT PRIMARY KEY,
    counting_point_name VARCHAR(50),
    location_key INT NOT NULL,
    first_data VARCHAR(50),
    granularity VARCHAR(10),
    directional FLOAT,
    direction_name VARCHAR(10),
    direction_name_in VARCHAR(10),
    direction_name_out VARCHAR(10),
    domain_id INT,
    domain_name VARCHAR(50),
    description VARCHAR(200),
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);


-- Create Fact Tables
CREATE TABLE FactMeteo (
    DateKey INT NOT NULL,
    TimeKey INT NOT NULL,
    WeatherStationKey VARCHAR(30) NOT NULL,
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
    SunDuration FLOAT,
    ShortWaveFromSkyAvg FLOAT,
    SunIntAvg FLOAT,
    PRIMARY KEY (DateKey, TimeKey, WeatherStationKey),
    FOREIGN KEY (DateKey) REFERENCES DimDate(date_key),
    FOREIGN KEY (TimeKey) REFERENCES DimTime(time_key),
    FOREIGN KEY (WeatherStationKey) REFERENCES DimWeatherStation(WeatherStationKey)
);

CREATE TABLE FactDepartementHeadCount (
    date_key INT NOT NULL,
    departement_key INT NOT NULL,
    count INT,
    PRIMARY KEY (date_key, departement_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (departement_key) REFERENCES DimDepartement(departement_key)
);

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