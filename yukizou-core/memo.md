select 
daily_tmp.*, 
stock_basic_tmp.industry,
stock_basic_tmp.exchange,
basic_tmp.turnover_rate_f,
basic_tmp.total_mount
from
(
SELECT
  trade_date,
  ts_code,
  close,
  change,
  ABS(change) AS close_chg,
  GREATEST(
    high - low,
    ABS(change),
    ABS(high - pre_close),
    ABS(pre_close - low)
  ) AS value_chg,
  amount,
  LAG(amount) OVER (ORDER BY ts_code, trade_date) AS yesterday_amount,
  (amount - yesterday_amount) AS amount_chg,
  pct_chg,
  (amount_chg / yesterday_amount) * 100 AS amo_chg
FROM daily
) daily_tmp,
(
SELECT
  ts_code,
  industry,
  exchange
FROM stock_basic
WHERE list_status = 'L'
) stock_basic_tmp,
(
SELECT
  trade_date,
  ts_code,
  turnover_rate_f,
  total_mv * 10000 as total_mount
FROM basic
) basic_tmp
where
 daily_tmp.ts_code = stock_basic_tmp.ts_code
 and daily_tmp.trade_date = basic_tmp.trade_date
 and daily_tmp.ts_code=basic_tmp.ts_code 



 SELECT
  a.trade_date,
  a.ts_code,
  a.close,
  a.change,
  ABS(a.change) AS close_chg,
  GREATEST(
    a.high - a.low,
    ABS(a.change),
    ABS(a.high - a.pre_close),
    ABS(a.pre_close - a.low)
  ) AS value_chg,
  a.amount,
  LAG(a.amount) OVER (ORDER BY a.ts_code, a.trade_date) AS yesterday_amount,
  (a.amount - yesterday_amount) AS amount_chg,
  a.pct_chg,
  (amount_chg / yesterday_amount) * 100 AS amo_chg,
  sb.industry,
  sb.exchange,
  sbb.turnover_rate_f,
  sbb.total_mv * 10000 as total_mount
FROM daily a
FULL OUTER JOIN stock_basic sb
    ON a.ts_code = sb.ts_code
FULL OUTER JOIN basic sbb
    ON a.ts_code = sbb.ts_code and
    a.trade_date = sbb.trade_date



SELECT
  a.trade_date,
  a.ts_code,
  a.close,
  a.change,
  ABS(a.change) AS close_chg,
  GREATEST(
    a.high - a.low,
    ABS(a.change),
    ABS(a.high - a.pre_close),
    ABS(a.pre_close - a.low)
  ) AS value_chg,
  a.amount,
  LAG(a.amount) OVER (ORDER BY a.ts_code, a.trade_date) AS yesterday_amount,
  (a.amount - yesterday_amount) AS amount_chg,
  a.pct_chg,
  (amount_chg / yesterday_amount) * 100 AS amo_chg,
  sb.industry,
  sb.exchange,
LAST_VALUE(sbb.turnover_rate_f IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS turnover_rate_f,
LAST_VALUE(sbb.total_mv IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) * 10000 AS total_mount
FROM daily a
LEFT JOIN stock_basic sb
    ON a.ts_code = sb.ts_code
LEFT JOIN basic sbb
    ON a.ts_code = sbb.ts_code and
    a.trade_date = sbb.trade_date
Order by a.ts_code,a.trade_date



SELECT 
    sel_list.*,
    AVG(sel_list.pct_chg) OVER (PARTITION BY sel_list.industry, sel_list.trade_date) AS ind_avg_pct,
    (sel_list.pct_chg - ind_avg_pct) AS relative_pct_chg
FROM(
SELECT
  a.trade_date,
  a.ts_code,
  a.close,
  a.change,
  ABS(a.change) AS close_chg,
  GREATEST(
    a.high - a.low,
    ABS(a.change),
    ABS(a.high - a.pre_close),
    ABS(a.pre_close - a.low)
  ) AS value_chg,
  a.amount,
  LAG(a.amount) OVER (ORDER BY a.ts_code, a.trade_date) AS yesterday_amount,
  (a.amount - yesterday_amount) AS amount_chg,
  a.pct_chg,
  (amount_chg / yesterday_amount) * 100 AS amo_chg,
  sb.industry,
  sb.exchange,
LAST_VALUE(sbb.turnover_rate_f IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS turnover_rate_f,
LAST_VALUE(sbb.total_mv IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) * 10000 AS total_mount
FROM daily a
LEFT JOIN stock_basic sb
    ON a.ts_code = sb.ts_code
LEFT JOIN basic sbb
    ON a.ts_code = sbb.ts_code and
    a.trade_date = sbb.trade_date
) sel_list
Order by sel_list.ts_code,sel_list.trade_date desc



SELECT 
    sel_list.*,
    AVG(sel_list.pct_chg) OVER (PARTITION BY sel_list.industry, sel_list.trade_date) AS ind_avg_pct,
    (sel_list.pct_chg - ind_avg_pct) AS relative_pct_chg,
    idx.pct_chg AS market_pct_chg,      
    idx.amount AS market_amount,       
    (sel_list.pct_chg - idx.pct_chg) AS market_relative_pct 
FROM(
SELECT
  a.trade_date,
  a.ts_code,
  a.close,
  a.change,
  ABS(a.change) AS close_chg,
  GREATEST(
    a.high - a.low,
    ABS(a.change),
    ABS(a.high - a.pre_close),
    ABS(a.pre_close - a.low)
  ) AS value_chg,
  a.amount,
  LAG(a.amount) OVER (ORDER BY a.ts_code, a.trade_date) AS yesterday_amount,
  (a.amount - yesterday_amount) AS amount_chg,
  a.pct_chg,
  (amount_chg / yesterday_amount) * 100 AS amo_chg,
  sb.industry,
  sb.exchange,
LAST_VALUE(sbb.turnover_rate_f IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS turnover_rate_f,
LAST_VALUE(sbb.total_mv IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) * 10000 AS total_mount
FROM daily a
LEFT JOIN stock_basic sb
    ON a.ts_code = sb.ts_code
LEFT JOIN basic sbb
    ON a.ts_code = sbb.ts_code and
    a.trade_date = sbb.trade_date
) sel_list
LEFT JOIN index_daily idx 
    ON sel_list.trade_date = idx.trade_date
    AND (
        (sel_list.exchange = 'SSE' AND idx.ts_code = '000001.SH') -- 上海総合
        OR 
        (sel_list.exchange = 'SZSE' AND idx.ts_code = '399001.SZ') -- 深セン成分
        OR
        (sel_list.exchange = 'BSE' AND idx.ts_code = '899050.BJ')
    )
Order by sel_list.ts_code,sel_list.trade_date



SELECT 
    sel_list.trade_date,
    sel_list.ts_code,
    sel_list.pct_chg,
    sel_list.amo_chg,
    sel_list.turnover_rate_f,
    AVG(sel_list.pct_chg) OVER (PARTITION BY sel_list.industry, sel_list.trade_date) AS industry_pct_chg,
    idx.pct_chg AS market_pct_chg,
    pct_chg - industry_pct_chg as　industry_relative_pct_chg,
    pct_chg - market_pct_chg as market_relative_pct_chg
FROM(P
SELECT
  a.trade_date,
  a.ts_code,
  a.close,
  a.change,
  ABS(a.change) AS close_chg,
  GREATEST(
    a.high - a.low,
    ABS(a.change),
    ABS(a.high - a.pre_close),
    ABS(a.pre_close - a.low)
  ) AS value_chg,
  a.amount,
  LAG(a.amount) OVER (ORDER BY a.ts_code, a.trade_date) AS yesterday_amount,
  (a.amount - yesterday_amount) AS amount_chg,
  a.pct_chg,
  (amount_chg / yesterday_amount) * 100 AS amo_chg,
  sb.industry,
  sb.exchange,
LAST_VALUE(sbb.turnover_rate_f IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS turnover_rate_f,
LAST_VALUE(sbb.total_mv IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) * 10000 AS total_mount
FROM daily a
LEFT JOIN stock_basic sb
    ON a.ts_code = sb.ts_code
LEFT JOIN basic sbb
    ON a.ts_code = sbb.ts_code and
    a.trade_date = sbb.trade_date
) sel_list
LEFT JOIN index_daily idx 
    ON sel_list.trade_date = idx.trade_date
    AND (
        (sel_list.exchange = 'SSE' AND idx.ts_code = '000001.SH') -- 上海総合
        OR 
        (sel_list.exchange = 'SZSE' AND idx.ts_code = '399001.SZ') -- 深セン成分
        OR
        (sel_list.exchange = 'BSE' AND idx.ts_code = '899050.BJ')
    )
Order by sel_list.ts_code,sel_list.trade_date


SELECT 
    sel_list.trade_date,
    sel_list.ts_code,
    sel_list.pct_chg,
    IFNULL(sel_list.amount_chg,0) as amount_chg,
    IFNULL(sel_list.turnover_rate_f,0) as turnover_rate_f,
    AVG(sel_list.pct_chg) OVER (PARTITION BY sel_list.industry, sel_list.trade_date) AS industry_pct_chg,
    IFNULL(idx.pct_chg,sel_list.pct_chg) AS market_pct_chg,
    sel_list.pct_chg - industry_pct_chg as　industry_relative_pct_chg,
    sel_list.pct_chg - market_pct_chg as market_relative_pct_chg
FROM(
SELECT
  a.trade_date,
  a.ts_code,
  a.close,
  a.change,
  ABS(a.change) AS close_chg,
  GREATEST(
    a.high - a.low,
    ABS(a.change),
    ABS(a.high - a.pre_close),
    ABS(a.pre_close - a.low)
  ) AS value_chg,
  a.amount,
  LAG(a.amount) OVER (ORDER BY a.ts_code, a.trade_date) AS yesterday_amount,
  (a.amount - yesterday_amount),
  a.pct_chg,
  ((a.amount - yesterday_amount) / yesterday_amount) * 100 AS amount_chg,
  sb.industry,
  sb.exchange,
LAST_VALUE(sbb.turnover_rate_f IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS turnover_rate_f,
LAST_VALUE(sbb.total_mv IGNORE NULLS) OVER (
    PARTITION BY a.ts_code 
    ORDER BY a.trade_date 
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) * 10000 AS total_mount
FROM daily a
LEFT JOIN stock_basic sb
    ON a.ts_code = sb.ts_code
LEFT JOIN basic sbb
    ON a.ts_code = sbb.ts_code and
    a.trade_date = sbb.trade_date
) sel_list
LEFT JOIN index_daily idx 
    ON sel_list.trade_date = idx.trade_date
    AND (
        (sel_list.exchange = 'SSE' AND idx.ts_code = '000001.SH') -- 上海総合
        OR 
        (sel_list.exchange = 'SZSE' AND idx.ts_code = '399001.SZ') -- 深セン成分
        OR
        (sel_list.exchange = 'BSE' AND idx.ts_code = '899050.BJ')
    )
Order by sel_list.ts_code,sel_list.trade_date



SELECT 
    sel_list.trade_date,
    sel_list.ts_code,
    sel_list.pct_chg,
    IFNULL(sel_list.amount_chg, 0) AS amount_chg,
    IFNULL(sel_list.turnover_rate_f, 0) AS turnover_rate_f,
    AVG(sel_list.pct_chg) OVER (PARTITION BY sel_list.industry, sel_list.trade_date) AS industry_pct_chg,
    CASE 
            WHEN sel_list.trade_date < 20000101 THEN 100.1
            WHEN sel_list.exchange = 'BSE' THEN 30.1
            WHEN sel_list.exchange = 'SZSE' AND sel_list.ts_code LIKE '300%' THEN 20.1
            ELSE 10.1
    END AS price_limit,
    IFNULL(idx.pct_chg, sel_list.pct_chg) AS market_pct_chg,
    sel_list.pct_chg - industry_pct_chg AS industry_relative_pct_chg,
    sel_list.pct_chg - market_pct_chg AS market_relative_pct_chg
FROM (
    SELECT
      a.trade_date,
      a.ts_code,
      a.amount,
      a.pct_chg,
      sb.industry,
      sb.exchange,
      -- ★ 上場後経過日数のチェック（文字列の日付をDATE型に変換して差分を計算）
      -- 120「営業日」を考慮し、カレンダー日ベースなら約180日程度に設定するのも手です
      -- ここでは単純に日付の差が120日以上としています
      DATE_DIFF('day', 
          strptime(sb.list_date::VARCHAR, '%Y%m%d'), 
          strptime(a.trade_date::VARCHAR, '%Y%m%d')
      ) AS days_since_listing,
      LAG(a.amount) OVER (PARTITION BY a.ts_code ORDER BY a.trade_date) AS yesterday_amount,
      ((a.amount - yesterday_amount) / NULLIF(yesterday_amount, 0)) * 100 AS amount_chg,
      LAST_VALUE(sbb.turnover_rate_f IGNORE NULLS) OVER (
          PARTITION BY a.ts_code 
          ORDER BY a.trade_date 
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS turnover_rate_f
    FROM daily a
    LEFT JOIN stock_basic sb ON a.ts_code = sb.ts_code
    LEFT JOIN basic sbb ON a.ts_code = sbb.ts_code AND a.trade_date = sbb.trade_date
    WHERE a.amount > 0 
      AND sb.list_date IS NOT NULL
) sel_list
LEFT JOIN index_daily idx 
    ON sel_list.trade_date = idx.trade_date
    AND (
        (sel_list.exchange = 'SSE' AND idx.ts_code = '000001.SH')
        OR (sel_list.exchange = 'SZSE' AND idx.ts_code = '399001.SZ')
        OR (sel_list.exchange = 'BSE' AND idx.ts_code = '899050.BJ')
    )
WHERE 
    -- ★ 新規上場フィルタ（120日以上経過したもののみ）
    --sel_list.days_since_listing >= 120
    --AND
    -- 市場ごとの値幅制限フィルタ
    (
        (sel_list.exchange = 'SSE' AND ABS(sel_list.pct_chg) <= 10.1) OR
        (sel_list.exchange = 'SZSE' AND (
            (sel_list.ts_code LIKE '300%' AND ABS(sel_list.pct_chg) <= 20.1) OR
            (ABS(sel_list.pct_chg) <= 10.1)
        )) OR
        (sel_list.exchange = 'BSE' AND ABS(sel_list.pct_chg) <= 30.1) OR
        (sel_list.trade_date < '20000101' AND ABS(sel_list.pct_chg) <= 100)
    )
ORDER BY sel_list.ts_code, sel_list.trade_date;



SELECT 
    sel_list.trade_date,
    sel_list.ts_code,
    ROUND(sel_list.pct_chg,4)::DECIMAL(12, 4) as pct_chg,
    ROUND(IFNULL(sel_list.amount_chg, 0),4)::DECIMAL(18,4) AS amount_chg,
    ROUND(IFNULL(sel_list.turnover_rate, 0),4)::DECIMAL(12, 4) AS turnover_rate,
    ROUND(IFNULL(sel_list.turnover_rate_f, 0),4)::DECIMAL(12, 4) AS turnover_rate_f,
    ROUND(AVG(IFNULL(sel_list.pct_chg,0)) OVER (PARTITION BY sel_list.industry, sel_list.trade_date),4)::DECIMAL(12, 4) AS industry_pct_chg,
    ROUND(COALESCE(idx.pct_chg, AVG(IFNULL(sel_list.pct_chg, 0)) OVER (PARTITION BY sel_list.trade_date,sel_list.exchange)), 4)::DECIMAL(12, 4) AS market_pct_chg,
    ROUND(sel_list.pct_chg - industry_pct_chg,4)::DECIMAL(12, 4) AS industry_relative_pct_chg,
    ROUND(sel_list.pct_chg - market_pct_chg,4)::DECIMAL(12, 4) AS market_relative_pct_chg,
    CASE 
            WHEN sel_list.trade_date < 20000101 THEN 100.1
            WHEN sel_list.exchange = 'BSE' THEN 30.1
            WHEN sel_list.exchange = 'SZSE' AND sel_list.ts_code LIKE '300%' THEN 20.1
            ELSE 10.1
    END AS price_limit,
    days_since_listing
FROM (
    SELECT
      a.trade_date,
      a.ts_code,
      a.amount,
      a.pct_chg,
      sb.industry,
      sb.exchange,
      -- ★ 上場後経過日数のチェック（文字列の日付をDATE型に変換して差分を計算）
      -- 120「営業日」を考慮し、カレンダー日ベースなら約180日程度に設定するのも手です
      -- ここでは単純に日付の差が120日以上としています
      DATE_DIFF('day', 
          strptime(sb.list_date::VARCHAR, '%Y%m%d'), 
          strptime(a.trade_date::VARCHAR, '%Y%m%d')
      ) AS days_since_listing,
      LAG(a.amount) OVER (PARTITION BY a.ts_code ORDER BY a.trade_date) AS yesterday_amount,
      CASE 
        WHEN yesterday_amount = 0 THEN 0  -- 前日が0なら「変化なし」として扱う
        ELSE ((a.amount - yesterday_amount) / yesterday_amount) * 100 
      END AS amount_chg,
      LAST_VALUE(sbb.turnover_rate_f IGNORE NULLS) OVER (
          PARTITION BY a.ts_code 
          ORDER BY a.trade_date 
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS turnover_rate_f,
      LAST_VALUE(sbb.turnover_rate IGNORE NULLS) OVER (
          PARTITION BY a.ts_code 
          ORDER BY a.trade_date 
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS turnover_rate
    FROM daily a
    LEFT JOIN stock_basic sb ON a.ts_code = sb.ts_code
    LEFT JOIN basic sbb ON a.ts_code = sbb.ts_code AND a.trade_date = sbb.trade_date
    WHERE a.amount > 0 
      AND sb.list_date IS NOT NULL
) sel_list
LEFT JOIN index_daily idx 
    ON sel_list.trade_date = idx.trade_date
    AND (
        (sel_list.exchange = 'SSE' AND idx.ts_code = '000001.SH')
        OR (sel_list.exchange = 'SZSE' AND idx.ts_code = '399001.SZ')
        OR (sel_list.exchange = 'BSE' AND idx.ts_code = '899050.BJ')
    )
ORDER BY  sel_list.trade_date,sel_list.ts_code;



select 
trade_date,
ts_code,
pct_chg,
amount_chg,
turnover_rate,
turnover_rate_f,
industry_pct_chg,
market_pct_chg,
industry_relative_pct_chg,
market_relative_pct_chg
from 
(
SELECT 
    sel_list.trade_date,
    sel_list.ts_code,
    ROUND(sel_list.pct_chg,4)::DECIMAL(12, 4) as pct_chg,
    ROUND(IFNULL(sel_list.amount_chg, 0),4)::DECIMAL(18,4) AS amount_chg,
    ROUND(IFNULL(sel_list.turnover_rate, 0),4)::DECIMAL(12, 4) AS turnover_rate,
    ROUND(IFNULL(sel_list.turnover_rate_f, 0),4)::DECIMAL(12, 4) AS turnover_rate_f,
    ROUND(AVG(IFNULL(sel_list.pct_chg,0)) OVER (PARTITION BY sel_list.industry, sel_list.trade_date),4)::DECIMAL(12, 4) AS industry_pct_chg,
    ROUND(COALESCE(idx.pct_chg, AVG(IFNULL(sel_list.pct_chg, 0)) OVER (PARTITION BY sel_list.trade_date,sel_list.exchange)), 4)::DECIMAL(12, 4) AS market_pct_chg,
    ROUND(sel_list.pct_chg - industry_pct_chg,4)::DECIMAL(12, 4) AS industry_relative_pct_chg,
    ROUND(sel_list.pct_chg - market_pct_chg,4)::DECIMAL(12, 4) AS market_relative_pct_chg,
    CASE 
      WHEN sel_list.trade_date < 20000101 THEN 100.1
      WHEN sel_list.exchange = 'BSE' THEN 30.1
      WHEN sel_list.exchange = 'SZSE' AND sel_list.ts_code LIKE '300%' THEN 20.1
      ELSE 10.1
    END AS price_limit,
    days_since_listing,
    sel_list.amount,
    sel_list.yesterday_amount,
    sel_list.total_mv,
    sel_list.circ_mv
FROM (
    SELECT
      a.trade_date,
      a.ts_code,
      a.amount,
      a.pct_chg,
      sb.industry,
      sb.exchange,
      DATE_DIFF('day', 
          strptime(sb.list_date::VARCHAR, '%Y%m%d'), 
          strptime(a.trade_date::VARCHAR, '%Y%m%d')
      ) AS days_since_listing,
      CASE
        WHEN sb.exchange = 'SSE' THEN '000001.SH'
        WHEN sb.exchange = 'SZSE' THEN '399001.SZ'
        WHEN sb.exchange = 'BSE' THEN '899050.BJ'
        ELSE NULL
      END AS expected_idx_code,
      LAG(a.amount) OVER (PARTITION BY a.ts_code ORDER BY a.trade_date) AS yesterday_amount,
      CASE 
        WHEN yesterday_amount = 0 THEN 0  
        ELSE ((a.amount - yesterday_amount) / yesterday_amount) * 100 
      END AS amount_chg,
      LAST_VALUE(sbb.turnover_rate_f IGNORE NULLS) OVER (
          PARTITION BY a.ts_code 
          ORDER BY a.trade_date 
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS turnover_rate_f,
      LAST_VALUE(sbb.turnover_rate IGNORE NULLS) OVER (
          PARTITION BY a.ts_code 
          ORDER BY a.trade_date 
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS turnover_rate,
      LAST_VALUE(sbb.total_mv IGNORE NULLS) OVER (
          PARTITION BY a.ts_code 
          ORDER BY a.trade_date 
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS total_mv,
      LAST_VALUE(sbb.circ_mv IGNORE NULLS) OVER (
          PARTITION BY a.ts_code 
          ORDER BY a.trade_date 
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS circ_mv
    FROM daily a
    LEFT JOIN stock_basic sb ON a.ts_code = sb.ts_code
    LEFT JOIN basic sbb ON a.ts_code = sbb.ts_code AND a.trade_date = sbb.trade_date
    WHERE a.amount > 0 
      AND sb.list_date IS NOT NULL
) sel_list
LEFT JOIN index_daily idx 
    ON sel_list.trade_date = idx.trade_date
    AND sel_list.expected_idx_code = idx.ts_code
ORDER BY  sel_list.trade_date,sel_list.ts_code
)
where 
trade_date >= 19950101 and
days_since_listing >= 120 and
turnover_rate_f BETWEEN 0 AND 100 and
ABS(pct_chg) < price_limit



 