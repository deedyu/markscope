-- 역사적 샘플의 세션별 수집 source/medium 관측값. 최초 유입 또는 GA 보고서 귀속과 다름.
WITH events AS (
 SELECT user_pseudo_id,
 (SELECT ANY_VALUE(value.int_value) FROM UNNEST(event_params) WHERE key='ga_session_id') AS session_id,
 (SELECT ANY_VALUE(value.string_value) FROM UNNEST(event_params) WHERE key='source') AS source,
 (SELECT ANY_VALUE(value.string_value) FROM UNNEST(event_params) WHERE key='medium') AS medium
 FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
 WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
)
SELECT source, medium, COUNT(DISTINCT STRUCT(user_pseudo_id,session_id)) AS observed_session_keys
FROM events WHERE user_pseudo_id IS NOT NULL AND session_id IS NOT NULL GROUP BY 1,2 ORDER BY 3 DESC;
