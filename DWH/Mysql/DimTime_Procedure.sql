CREATE PROCEDURE Populate_DimTime()
BEGIN
    DECLARE hour INT DEFAULT 0;
    DECLARE minute INT;

    WHILE hour < 24 DO
        SET minute = 0;

        WHILE minute < 60 DO
            INSERT IGNORE INTO DimTime
            VALUES (
                hour * 100 + minute,
                MAKETIME(hour, minute, 0),
                hour,
                minute,
                CASE WHEN hour < 12 THEN 'AM' ELSE 'PM' END,
                CASE
                    WHEN hour = 0 THEN 12
                    WHEN hour > 12 THEN hour - 12
                    ELSE hour
                END
            );

            SET minute = minute + 1;
        END WHILE;

        SET hour = hour + 1;
    END WHILE;

END;