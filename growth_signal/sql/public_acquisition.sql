-- traffic_source는 최초 사용자 획득 정보이며 세션 귀속이 아님.
SELECT traffic_source.source AS first_source, traffic_source.medium AS first_medium,
       COUNT(DISTINCT user_pseudo_id) AS users, COUNTIF(event_name='purchase') AS purchase_events
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
GROUP BY 1,2 ORDER BY users DESC;
