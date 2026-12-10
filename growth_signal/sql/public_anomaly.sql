-- 이전 7개 관측일 평균 대비 급감 탐색. 일별 데이터가 빠진 날은 별도 달력 보정 필요.
WITH daily AS (SELECT event_date,COUNTIF(event_name='purchase') AS purchases
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131' GROUP BY 1),
baseline AS (SELECT *,AVG(purchases) OVER(ORDER BY event_date ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) AS previous_mean,
COUNT(*) OVER(ORDER BY event_date ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) AS prior_days FROM daily)
SELECT *,SAFE_DIVIDE(purchases,previous_mean) AS relative_to_previous FROM baseline WHERE prior_days>=3 ORDER BY event_date;
