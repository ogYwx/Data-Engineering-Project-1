CREATE PROCEDURE Populate_DimDate
AS
BEGIN
    SET DATEFIRST 1;
    SET NOCOUNT ON;

    WITH dates AS (
        SELECT CAST('2016-01-01' AS DATE) AS d
        UNION ALL
        SELECT DATEADD(DAY, 1, d)
        FROM dates
        WHERE d < CAST(GETDATE() AS DATE)
    )

    INSERT INTO DimDate
    SELECT
        CAST(CONVERT(VARCHAR(8), d, 112) AS INT),

        DAY(d),
        DATENAME(WEEKDAY, d),

        CASE DATENAME(WEEKDAY, d)
            WHEN 'Monday' THEN 'Maandag'
            WHEN 'Tuesday' THEN 'Dinsdag'
            WHEN 'Wednesday' THEN 'Woensdag'
            WHEN 'Thursday' THEN 'Donderdag'
            WHEN 'Friday' THEN 'Vrijdag'
            WHEN 'Saturday' THEN 'Zaterdag'
            WHEN 'Sunday' THEN 'Zondag'
        END,

        DATEPART(WEEKDAY, d),

        DATEPART(WEEKDAY, d),
        DATEPART(WEEKDAY, d),
        DATEPART(DAYOFYEAR, d) - ((DATEPART(QUARTER, d)-1)*90),
        DATEPART(DAYOFYEAR, d),

        DATEPART(WEEK, d),
        DATEPART(WEEK, d),
        DATEPART(WEEK, d),

        MONTH(d),
        DATENAME(MONTH, d),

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
        END,

        ((MONTH(d)-1)%3)+1,
        'Q' + CAST(DATEPART(QUARTER, d) AS VARCHAR(1)),

        YEAR(d),

        CASE DATENAME(MONTH, d)
            WHEN 'January' THEN 'jan/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'February' THEN 'feb/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'March' THEN 'mrt/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'April' THEN 'apr/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'May' THEN 'mei/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'June' THEN 'jun/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'July' THEN 'jul/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'August' THEN 'aug/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'September' THEN 'sep/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'October' THEN 'okt/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'November' THEN 'nov/' + CAST(YEAR(d) AS VARCHAR)
            WHEN 'December' THEN 'dec/' + CAST(YEAR(d) AS VARCHAR)
        END,

        MONTH(d)*10000 + YEAR(d),

        CASE 
            WHEN MONTH(d)=1  AND DAY(d)=1  THEN 1
            WHEN MONTH(d)=2  AND DAY(d)=14 THEN 1
            WHEN MONTH(d)=3  AND DAY(d)=19 THEN 1
            WHEN MONTH(d)=5  AND DAY(d)=1  THEN 1
            WHEN MONTH(d)=7  AND DAY(d)=21 THEN 1
            WHEN MONTH(d)=8  AND DAY(d)=15 THEN 1
            WHEN MONTH(d)=10 AND DAY(d)=31 THEN 1
            WHEN MONTH(d)=11 AND DAY(d)=1  THEN 1
            WHEN MONTH(d)=11 AND DAY(d)=11 THEN 1
            WHEN MONTH(d)=12 AND DAY(d)=6  THEN 1
            WHEN MONTH(d)=12 AND DAY(d)=25 THEN 1
            ELSE 0
        END

    FROM dates
    OPTION (MAXRECURSION 10000);

END;