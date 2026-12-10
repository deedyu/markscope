-- Google 공개 난독화 샘플. BigQuery에서 별도 실행 필요. 결과는 아직 생성되지 않음.
-- 이벤트별 발생 횟수, 사용자 수. 처리량은 실행 전 BigQuery에서 확인.
SELECT event_name, COUNT(*) AS events, COUNT(DISTINCT user_pseudo_id) AS users
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
GROUP BY event_name ORDER BY events DESC;
