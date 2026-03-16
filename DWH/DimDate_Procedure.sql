CREATE OR ALTER PROCEDURE Populate_DimDate
AS
BEGIN
    SET NOCOUNT ON;

    -- Gebruik een Engelse taal setting in de sessie om DAYNAME en MONTHNAME stabiel te houden
    SET LANGUAGE English;

    WITH dates AS (
        SELECT CAST('2016-01-01' AS DATE) AS d
        UNION ALL
        SELECT DATEADD(DAY, 1, d)
        FROM dates
        WHERE d < CAST(GETDATE() AS DATE)
    )
    INSERT INTO DimDate
    SELECT
        CAST(CONVERT(VARCHAR(8), d, 112) AS INT) AS DateKey,
        DAY(d) AS DayOfMonth,
        DATENAME(WEEKDAY, d) AS DayNameEN,
        CASE DATENAME(WEEKDAY, d)
            WHEN 'Monday' THEN 'Maandag'
            WHEN 'Tuesday' THEN 'Dinsdag'
            WHEN 'Wednesday' THEN 'Woensdag'
            WHEN 'Thursday' THEN 'Donderdag'
            WHEN 'Friday' THEN 'Vrijdag'
            WHEN 'Saturday' THEN 'Zaterdag'
            WHEN 'Sunday' THEN 'Zondag'
        END AS DayNameNL,
        DATEPART(WEEKDAY, d) AS DayOfWeek1,
        DATEPART(WEEKDAY, d) AS DayOfWeek2,
        DATEPART(WEEKDAY, d) AS DayOfWeek3,
        DATEPART(DAYOFYEAR, d) - ((DATEPART(QUARTER, d)-1)*90) AS DayOfQuarter,
        DATEPART(DAYOFYEAR, d) AS DayOfYear,
        DATEPART(WEEK, d) AS Week1,
        DATEPART(WEEK, d) AS Week2,
        DATEPART(WEEK, d) AS Week3,
        MONTH(d) AS MonthNumber,
        DATENAME(MONTH, d) AS MonthNameEN,
        CASE DATENAME(MONTH, d)
            WHEN 'January' THEN 'Januari'
            WHEN 'February' THEN 'Februari'
            WHEN 'March' THEN 'Maart'
            WHEN 'April' THEN 'April'
            WHEN 'May' THEN 'Mei'
            WHEN 'June' THEN 'Juni'
            WHEN 'July' THEN 'Juli'
            WHEN 'August' THEN 'Augustus'
            WHEN 'September' THEN 'September'
            WHEN 'October' THEN 'Oktober'
            WHEN 'November' THEN 'November'
            WHEN 'December' THEN 'December'
        END AS MonthNameNL,
        ((MONTH(d)-1) % 3) + 1 AS MonthOfQuarter,
        CONCAT('Q', DATEPART(QUARTER, d)) AS QuarterName,
        YEAR(d) AS YearNumber,
        CASE DATENAME(MONTH, d)
            WHEN 'January' THEN CONCAT('jan/', YEAR(d))
            WHEN 'February' THEN CONCAT('feb/', YEAR(d))
            WHEN 'March' THEN CONCAT('mrt/', YEAR(d))
            WHEN 'April' THEN CONCAT('apr/', YEAR(d))
            WHEN 'May' THEN CONCAT('mei/', YEAR(d))
            WHEN 'June' THEN CONCAT('jun/', YEAR(d))
            WHEN 'July' THEN CONCAT('jul/', YEAR(d))
            WHEN 'August' THEN CONCAT('aug/', YEAR(d))
            WHEN 'September' THEN CONCAT('sep/', YEAR(d))
            WHEN 'October' THEN CONCAT('okt/', YEAR(d))
            WHEN 'November' THEN CONCAT('nov/', YEAR(d))
            WHEN 'December' THEN CONCAT('dec/', YEAR(d))
        END AS MonthYearAbbrev,
        MONTH(d)*10000 + YEAR(d) AS MonthYearKey,
        CASE
            WHEN MONTH(d)=1 AND DAY(d)=1 THEN 1
            WHEN MONTH(d)=2 AND DAY(d)=14 THEN 1
            WHEN MONTH(d)=3 AND DAY(d)=19 THEN 1
            WHEN MONTH(d)=5 AND DAY(d)=1 THEN 1
            WHEN MONTH(d)=7 AND DAY(d)=21 THEN 1
            WHEN MONTH(d)=8 AND DAY(d)=15 THEN 1
            WHEN MONTH(d)=10 AND DAY(d)=31 THEN 1
            WHEN MONTH(d)=11 AND DAY(d)=1 THEN 1
            WHEN MONTH(d)=11 AND DAY(d)=11 THEN 1
            WHEN MONTH(d)=12 AND DAY(d)=6 THEN 1
            WHEN MONTH(d)=12 AND DAY(d)=25 THEN 1
            ELSE 0
        END AS IsHoliday
    FROM dates d
    WHERE NOT EXISTS (
        SELECT 1 FROM DimDate dd WHERE dd.date_key = CAST(CONVERT(VARCHAR(8), d.d, 112) AS INT)
    )
    OPTION (MAXRECURSION 10000);
END;
GO