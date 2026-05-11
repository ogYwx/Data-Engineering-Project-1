CREATE OR ALTER PROCEDURE GetAllCountingPoints
AS
BEGIN
    SET NOCOUNT ON;

    SELECT DISTINCT
        counting_point_name
    FROM
        DimCountingPoint
    ORDER BY
        counting_point_name ASC;
END
GO
