SELECT COALESCE(SUM(cents), 0)
FROM (
  SELECT MIN(cents) AS cents
  FROM deliveries
  GROUP BY request_id
  HAVING MIN(cents) = MAX(cents)
);
