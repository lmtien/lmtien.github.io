SELECT COALESCE(SUM(d.cents), 0)
FROM deliveries AS d
WHERE d.seq = (
  SELECT MIN(d2.seq)
  FROM deliveries AS d2
  WHERE d2.request_id = d.request_id
);
