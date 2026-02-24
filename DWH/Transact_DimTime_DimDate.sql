USE DEPI_DWH;

-- Transact DimDate
DECLARE @StartDate DATE = '2016-01-01';
DECLARE @EndDate DATE = CURRENT_DATE;

WHILE @StartDate <= @EndDate
BEGIN
    INSERT INTO DimDate
    SELECT
        CONVERT(INT, FORMAT(@StartDate, 'yyyyMMdd')), -- date_key
        @StartDate, -- fulldate_alternate_key

        DAY(@StartDate), -- day_of_month
        DATENAME(WEEKDAY, @StartDate), -- english_dayname_of_week
        CASE DATENAME(WEEKDAY, @StartDate)
            WHEN 'Monday' THEN 'Maandag'
            WHEN 'Tuesday' THEN 'Dinsdag'
            WHEN 'Wednesday' THEN 'Woensdag'    -- dutch_dayname_of_week
            WHEN 'Thursday' THEN 'Donderdag'
            WHEN 'Friday' THEN 'Vrijdag'
            WHEN 'Saturday' THEN 'Zaterdag'
            WHEN 'Sunday' THEN 'Zondag'
        END,
        DATEPART(WEEKDAY, @StartDate), -- day_of_week

        DATEPART(WEEKDAY, @StartDate), -- day_of_week_month
        DATEPART(WEEKDAY, @StartDate), -- day_of_week_year
        DATEPART(DAYOFYEAR, @StartDate) - ((DATEPART(QUARTER, @StartDate)-1)*90), -- day_of_quarter
        DATEPART(DAYOFYEAR, @StartDate), -- day_of_year

        DATEPART(WEEK, @StartDate), -- week_of_month
        DATEPART(WEEK, @StartDate), -- week_of_quarter
        DATEPART(WEEK, @StartDate), -- week_of_year

        MONTH(@StartDate), -- month
        DATENAME(MONTH, @StartDate), -- english_month_name
        CASE DATENAME(MONTH, @StartDate)
            WHEN 'January' THEN 'Januari'
            WHEN 'February' THEN 'Februari'
            WHEN 'March' THEN 'Maart'
            WHEN 'April' THEN 'April'
            WHEN 'May' THEN 'Mei'
            WHEN 'June' THEN 'Juni'     -- dutch_month_name
            WHEN 'July' THEN 'Juli'
            WHEN 'August' THEN 'Augustus'
            WHEN 'September' THEN 'September'
            WHEN 'October' THEN 'Oktober'
            WHEN 'November' THEN 'November'
            WHEN 'December' THEN 'December'
        END,

        ((MONTH(@StartDate)-1)%3)+1, -- month_of_quarter
        'Q' + CAST(DATEPART(QUARTER, @StartDate) AS NVARCHAR), -- quarter_name

        YEAR(@StartDate), -- year
        YEAR(@StartDate)*100 + MONTH(@StartDate), -- month_year
        MONTH(@StartDate)*10000 + YEAR(@StartDate), -- MMYYYY

        0 -- is_holiday
    ;

    SET @StartDate = DATEADD(DAY, 1, @StartDate);
END

-- Transact DimDate
DECLARE @Hour INT = 0;
DECLARE @Minute INT;

WHILE @Hour < 24
BEGIN
    SET @Minute = 0;

    WHILE @Minute < 60
    BEGIN
        INSERT INTO DimTime
        VALUES (
            @Hour * 100 + @Minute, -- time_key
            TIMEFROMPARTS(@Hour, @Minute, 0, 0, 0), -- fulltime
            @Hour, -- hour
            @Minute, -- minute
            CASE WHEN @Hour < 12 THEN 'AM' ELSE 'PM' END, -- AM_PM
            CASE 
                WHEN @Hour = 0 THEN 12
                WHEN @Hour > 12 THEN @Hour - 12         -- hour12
                ELSE @Hour
            END
        );

        SET @Minute += 1;
    END

    SET @Hour += 1;
END
