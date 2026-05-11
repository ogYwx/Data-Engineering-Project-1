CREATE OR ALTER PROCEDURE GetAllCountingPoints
AS
BEGIN
    SET NOCOUNT ON;

    SELECT DISTINCT
        name
    FROM
        DimCountingPoint
    ORDER BY
        name ASC;
END
GO
