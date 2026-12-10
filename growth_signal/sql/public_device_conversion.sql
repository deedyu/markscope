-- 사용자 단위. 한 사용자가 복수 기기를 쓰면 각 기기 그룹에 포함된다.
SELECT device.category AS device_category, COUNT(DISTINCT user_pseudo_id) AS users,
 COUNT(DISTINCT IF(event_name='purchase',user_pseudo_id,NULL)) AS purchase_users,
 SAFE_DIVIDE(COUNT(DISTINCT IF(event_name='purchase',user_pseudo_id,NULL)),COUNT(DISTINCT user_pseudo_id)) AS user_conversion
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
GROUP BY 1;
