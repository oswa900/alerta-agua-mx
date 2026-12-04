-- Situación en la fecha más reciente, agrupada por {grupo} (entidad u organismo de cuenca).
SELECT
    {grupo} AS grupo,
    COUNT(*) AS municipios,
    COUNT(*) FILTER (WHERE categoria >= $sequia) AS municipios_sequia,
    SUM(poblacion) AS poblacion,
    COALESCE(SUM(poblacion) FILTER (WHERE categoria >= $sequia), 0) AS poblacion_sequia,
    COALESCE(SUM(poblacion) FILTER (WHERE categoria >= $severa), 0) AS poblacion_severa,
    MAX(categoria) AS categoria_max
FROM largo
WHERE fecha = (SELECT MAX(fecha) FROM largo)
GROUP BY {grupo}
ORDER BY grupo
