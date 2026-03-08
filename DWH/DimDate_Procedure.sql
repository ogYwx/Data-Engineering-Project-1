USE DEPI_DWH;
GO

CREATE OR ALTER PROCEDURE Populate_DimDate
AS
BEGIN
    SET NOCOUNT ON;

    BEGIN TRANSACTION;

    DECLARE @StartDate DATE = '2016-01-01';
    DECLARE @EndDate DATE = CAST(GETDATE() AS DATE);

    WHILE @StartDate <= @EndDate
    BEGIN
        INSERT INTO DimDate
        SELECT
            CONVERT(INT, FORMAT(@StartDate, 'yyyyMMdd')), -- date_key

            DAY(@StartDate), -- day_of_month
            DATENAME(WEEKDAY, @StartDate), -- english_dayname_of_week
            CASE DATENAME(WEEKDAY, @StartDate)
                WHEN 'Monday' THEN 'Maandag'
                WHEN 'Tuesday' THEN 'Dinsdag'
                WHEN 'Wednesday' THEN 'Woensdag'
                WHEN 'Thursday' THEN 'Donderdag'   -- dutch_dayname_of_week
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
            DATENAME(MONTH, @StartDate),-- english_month_name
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

            YEAR(@StartDate),
            YEAR(@StartDate)*100 + MONTH(@StartDate), -- month_year
            MONTH(@StartDate)*10000 + YEAR(@StartDate), -- MMYYYY

            CASE 
                WHEN MONTH(@StartDate) = 1  AND DAY(@StartDate) = 1  THEN 1 -- Nieuwjaar
                WHEN MONTH(@StartDate) = 2  AND DAY(@StartDate) = 14 THEN 1 -- Valentijn
                WHEN MONTH(@StartDate) = 3  AND DAY(@StartDate) = 19 THEN 1 -- Vaderdag
                WHEN MONTH(@StartDate) = 5  AND DAY(@StartDate) = 1  THEN 1 -- Dag van de Arbeid
                WHEN MONTH(@StartDate) = 7  AND DAY(@StartDate) = 21 THEN 1 -- Nationale feestdag
                WHEN MONTH(@StartDate) = 8  AND DAY(@StartDate) = 15 THEN 1 -- O.L.V. Hemelvaart
                WHEN MONTH(@StartDate) = 10 AND DAY(@StartDate) = 31 THEN 1 -- Halloween
                WHEN MONTH(@StartDate) = 11 AND DAY(@StartDate) = 1  THEN 1 -- Allerheiligen
                WHEN MONTH(@StartDate) = 11 AND DAY(@StartDate) = 11 THEN 1 -- Wapenstilstand
                WHEN MONTH(@StartDate) = 12 AND DAY(@StartDate) = 6  THEN 1 -- Sinterklaas
                WHEN MONTH(@StartDate) = 12 AND DAY(@StartDate) = 25 THEN 1 -- Kerstmis
                ELSE 0
            END -- is_holiday (Belgium hollidays)
        ;

        SET @StartDate = DATEADD(DAY, 1, @StartDate);
    END

    COMMIT;
END
GO

EXEC Populate_DimDate;