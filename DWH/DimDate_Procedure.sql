CREATE PROCEDURE Populate_DimDate()
BEGIN
    -- Allow larger recursion depth for CTE
    SET SESSION cte_max_recursion_depth = 10000;

    -- Insert dates into DimDate
    INSERT IGNORE INTO DimDate
    WITH RECURSIVE dates AS (
        SELECT DATE('2016-01-01') AS d
        UNION ALL
        SELECT DATE_ADD(d, INTERVAL 1 DAY)
        FROM dates
        WHERE d < CURDATE()
    )
    SELECT
        CAST(DATE_FORMAT(d, '%Y%m%d') AS UNSIGNED) AS DateKey,
        DAY(d) AS DayOfMonth,
        DAYNAME(d) AS DayNameEN,
        CASE DAYNAME(d)
            WHEN 'Monday' THEN 'Maandag'
            WHEN 'Tuesday' THEN 'Dinsdag'
            WHEN 'Wednesday' THEN 'Woensdag'
            WHEN 'Thursday' THEN 'Donderdag'
            WHEN 'Friday' THEN 'Vrijdag'
            WHEN 'Saturday' THEN 'Zaterdag'
            WHEN 'Sunday' THEN 'Zondag'
        END AS DayNameNL,
        DAYOFWEEK(d) AS DayOfWeek1,
        DAYOFWEEK(d) AS DayOfWeek2,
        DAYOFWEEK(d) AS DayOfWeek3,
        DAYOFYEAR(d) - ((QUARTER(d)-1)*90) AS DayOfQuarter,
        DAYOFYEAR(d) AS DayOfYear,
        WEEK(d) AS Week1,
        WEEK(d) AS Week2,
        WEEK(d) AS Week3,
        MONTH(d) AS MonthNumber,
        MONTHNAME(d) AS MonthNameEN,
        CASE MONTHNAME(d)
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
        CONCAT('Q', QUARTER(d)) AS QuarterName,
        YEAR(d) AS YearNumber,
        CASE MONTHNAME(d)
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
    FROM dates;

END;