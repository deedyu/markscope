-- Looker Studio용 일자·기기·이벤트 단위. 사용자 수는 다른 행과 합산 불가.
SELECT event_date,device.category AS device_category,event_name,COUNT(*) AS event_count,
 COUNT(DISTINCT user_pseudo_id) AS distinct_users
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
GROUP BY 1,2,3;
