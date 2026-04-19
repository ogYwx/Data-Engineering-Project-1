-- Drop tables if they exist
DROP TABLE IF EXISTS FactCountings;
DROP TABLE IF EXISTS FactBikeKilometersEmployees;
DROP TABLE IF EXISTS FactBlueBikeCounts;
DROP TABLE IF EXISTS FactDepartmentHeadcount;
DROP TABLE IF EXISTS FactMeteo;
DROP TABLE IF EXISTS FactMobilityEmployees;
DROP TABLE IF EXISTS FactStudentMobility;


DROP TABLE IF EXISTS DimCountingPoint;
DROP TABLE IF EXISTS DimEmployee;
DROP TABLE IF EXISTS DimBlueBikeLocation;
DROP TABLE IF EXISTS DimDepartment;
DROP TABLE IF EXISTS DimWeatherStation;
DROP TABLE IF EXISTS DimTransportMode;
DROP TABLE IF EXISTS DimLocation;
DROP TABLE IF EXISTS DimTime;
DROP TABLE IF EXISTS DimDate;
DROP TABLE IF EXISTS DimTrainstation;


-- Dim tables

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
    is_holiday BIT -- Gewijzigd van TINYINT(1) naar BIT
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
    transport_mode_key INT IDENTITY(1,1) PRIMARY KEY,
    transport_mode_name VARCHAR(50),
    emission_of_co2_per_km FLOAT
);

CREATE TABLE DimWeatherStation (
    WeatherStationKey INT PRIMARY KEY,
    WeatherStationID INT,
    Name VARCHAR(50),
    Point VARCHAR(50),
    location_key INT NOT NULL,
    Altitude FLOAT,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL,
    province VARCHAR(100),
    zipcode INT,
    
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);

CREATE TABLE DimDepartment (
    department_key INT PRIMARY KEY,
    entity VARCHAR(10)
);

CREATE TABLE DimBlueBikeLocation (
    blue_bikes_location_key INT IDENTITY(1,1) PRIMARY KEY,
    id INT,
    name VARCHAR(50),
    province VARCHAR(100),
    municipality VARCHAR(100),
    postal_code INT,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL,
    max_capacity INT
);

CREATE TABLE DimEmployee (
   employee_key INT IDENTITY(1,1) PRIMARY KEY,
   employee_id INT,
   department_name VARCHAR(100),
   zipcode INT,
   province VARCHAR(100),
   entity VARCHAR(100),
   head_campus VARCHAR(50)
);

CREATE TABLE DimCountingPoint (
    counting_point_key INT PRIMARY KEY,
    counting_point_name VARCHAR(50),
    location_key INT NOT NULL,
    first_data VARCHAR(50),
    granularity VARCHAR(10),
    directional FLOAT,
    direction_name_in VARCHAR(100),
    direction_name_out VARCHAR(100),
    domain_id INT,
    domain_name VARCHAR(50),
    description VARCHAR(200),
    municipality VARCHAR(100),
    province VARCHAR(100),
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key)
);

CREATE TABLE DimTrainstation (
    trainstation_key INT IDENTITY(1,1) PRIMARY KEY,
    trainstation_id VARCHAR(50),
    trainstation_name VARCHAR(100) NOT NULL,
    zipcode INT,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL,
    municipality VARCHAR(100),
    province VARCHAR(100)
);




-- Fact tables


CREATE TABLE FactMeteo (
    DateKey INT NOT NULL,
    TimeKey INT NOT NULL,
    WeatherStationKey INT NOT NULL,
    PrecipQuantity FLOAT,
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

CREATE TABLE FactDepartmentHeadcount (
    date_key INT NOT NULL,
    department_key INT NOT NULL,
    count INT,
    PRIMARY KEY (date_key, department_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (department_key) REFERENCES DimDepartment(department_key)
);

CREATE TABLE FactBlueBikeCounts (
    date_key INT NOT NULL,
    time_key INT NOT NULL,
    blue_bikes_location_key INT NOT NULL,
    blue_bikes_available INT,
    e_bikes_available INT,
    total_bikes_available INT,
    bikes_in_use INT,
    PRIMARY KEY (blue_bikes_location_key, date_key, time_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (time_key) REFERENCES DimTime(time_key),
    FOREIGN KEY (blue_bikes_location_key) REFERENCES DimBlueBikeLocation(blue_bikes_location_key)
);

CREATE TABLE FactBikeKilometersEmployees (
   employee_key INT NOT NULL,
   department_key INT NOT NULL,
   date_key INT NOT NULL,
   location_key INT NOT NULL,
   transport_mode_key INT NOT NULL,
   kilometers FLOAT,
   total_kilometers FLOAT,
   PRIMARY KEY (employee_key, date_key),
   FOREIGN KEY (employee_key) REFERENCES DimEmployee(employee_key),
   FOREIGN KEY (department_key) REFERENCES DimDepartment(department_key),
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

CREATE TABLE FactMobilityEmployees (
    date_key INT NOT NULL,
    employee_key INT NOT NULL,
    transport_mode_key INT NOT NULL,
    location_key INT,
    commute_distance_km FLOAT,
    PRIMARY KEY (date_key, employee_key, transport_mode_key),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (employee_key) REFERENCES DimEmployee(employee_key),
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key),
    FOREIGN KEY (transport_mode_key) REFERENCES DimTransportMode(transport_mode_key)
);

CREATE TABLE FactStudentMobility (
    date_key INT NOT NULL,
    submission_id INT NOT NULL,              
    student_email VARCHAR(100) NOT NULL,
    transport_mode_key INT NOT NULL,
    location_key INT NULL,
    commute_distance_km FLOAT NULL,
    PRIMARY KEY (date_key, submission_id),
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (location_key) REFERENCES DimLocation(location_key),
    FOREIGN KEY (transport_mode_key) REFERENCES DimTransportMode(transport_mode_key)
);







