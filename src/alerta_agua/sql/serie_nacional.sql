-- Municipios y población por categoría de sequía en cada fecha de reporte.
-- Parámetros: $sequia (código mínimo de sequía, D1) y $severa (D2).
SELECT
    fecha,
    COUNT(*) AS municipios,
    COUNT(*) FILTER (WHERE categoria >= $sequia) AS municipios_sequia,
    COUNT(*) FILTER (WHERE categoria >= $severa) AS municipios_severa,
    SUM(poblacion) AS poblacion,
    COALESCE(SUM(poblacion) FILTER (WHERE categoria = 0), 0) AS pob_0,
    COALESCE(SUM(poblacion) FILTER (WHERE categoria = 1), 0) AS pob_1,
    COALESCE(SUM(poblacion) FILTER (WHERE categoria = 2), 0) AS pob_2,
    COALESCE(SUM(poblacion) FILTER (WHERE categoria = 3), 0) AS pob_3,
    COALESCE(SUM(poblacion) FILTER (WHERE categoria = 4), 0) AS pob_4,
    COALESCE(SUM(poblacion) FILTER (WHERE categoria = 5), 0) AS pob_5
FROM largo
GROUP BY fecha
ORDER BY fecha
