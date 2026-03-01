USE DEPI_DWH;

-- Transact DimDate
BEGIN TRANSACTION;

DECLARE @StartDate DATE = '2016-01-01';
DECLARE @EndDate DATE = CAST(GETDATE() AS DATE);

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

COMMIT -- End Transact
