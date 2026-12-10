-- 일별 이벤트 및 기기별 구매 사용자 집계 (동일 사용자 복수 기기 가능).
SELECT event_date, device.category AS device_category, event_name,
       COUNT(*) AS events, COUNT(DISTINCT user_pseudo_id) AS users
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
GROUP BY 1,2,3 ORDER BY 1,2,3;
